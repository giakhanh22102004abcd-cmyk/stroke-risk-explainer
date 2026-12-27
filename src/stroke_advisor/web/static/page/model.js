// Mô hình của dự án, chạy ngay trong trình duyệt: mã hoá hồ sơ, chấm điểm, rồi tách con số thành phần đóng góp của
// từng yếu tố. Không gọi máy chủ nào. Kết quả phải trùng với bản Python: tests/test_demo_page.py chạy tệp này bằng
// Node và so từng hồ sơ. Dữ liệu (cây, tham số mã hoá, hồ sơ nền, luật khuyến cáo) do demo_page/__init__.py xuất ra.
(function (root) {
  'use strict';

  function decode(text, Type) {
    const raw = atob(text), bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i += 1) bytes[i] = raw.charCodeAt(i);
    return new Type(bytes.buffer);
  }

  const chance = margin => 1 / (1 + Math.exp(-margin));
  const missing = value => value === null || value === undefined || value === 'Unknown' || Number.isNaN(value);

  // Trọng số Shapley của một lá: a yếu tố lấy từ hồ sơ đang xét, b yếu tố lấy từ hồ sơ nền.
  const factorial = [1];
  for (let i = 1; i <= 40; i += 1) factorial[i] = factorial[i - 1] * i;
  const weightUp = (a, b) => factorial[a - 1] * factorial[b] / factorial[a + b];
  const weightDown = (a, b) => factorial[a] * factorial[b - 1] / factorial[a + b];

  class Model {
    constructor(data) {
      this.features = data.features;                 // tên 19 yếu tố, đúng thứ tự
      this.scaling = data.scaling;                   // yếu tố số: [trung vị điền chỗ trống, trung bình, độ lệch, mức chặn]
      this.columns = data.columns;                   // cột sau mã hoá: [thứ tự yếu tố, lựa chọn] (lựa chọn null: cột số)
      const t = data.trees;
      this.count = t.count;
      this.splits = t.splits;                        // số nút tách của mỗi cây; số lá = số nút tách + 1
      this.feature = decode(t.feature, Uint8Array);
      this.cut = decode(t.cut, Uint16Array);
      this.left = decode(t.left, Int8Array);         // số âm là lá: ~chỉ số của lá
      this.right = decode(t.right, Int8Array);
      this.cuts = decode(t.cuts, Float64Array);      // bảng các mốc tách khác nhau
      this.leaf = decode(t.leaf, Float64Array);
      this.background = data.background.map(row => {
        const x = this.encode(Object.fromEntries(this.features.map((name, i) => [name, typeof row[i] === 'number' ? Math.fround(row[i]) : row[i]])));
        const margin = this.margin(x);
        return {x, margin, risk: chance(margin)};
      });
      this.base = this.background.reduce((sum, row) => sum + row.risk, 0) / this.background.length;
      this.side = new Uint8Array(this.columns.length);
      this.path = [];
    }

    encode(profile) {
      return Float64Array.from(this.columns, ([index, option]) => {
        const name = this.features[index], value = profile[name];
        if (option !== null) return value === option ? 1 : 0;
        const scaling = this.scaling[name];
        if (!scaling) return Number(value);                       // có/không: giữ nguyên 0 hoặc 1
        const [median, mean, scale, cap] = scaling;
        const number = missing(value) ? median : cap === null ? value : Math.min(value, cap);
        return (number - mean) / scale;
      });
    }

    margin(x) {
      let total = 0;
      for (let t = 0, split = 0, leaf = 0; t < this.count; t += 1) {
        let node = this.splits[t] ? 0 : -1;
        while (node >= 0) {
          const i = split + node;
          node = x[this.feature[i]] <= this.cuts[this.cut[i]] ? this.left[i] : this.right[i];
        }
        total += this.leaf[leaf + ~node];
        split += this.splits[t];
        leaf += this.splits[t] + 1;
      }
      return total;
    }

    risk(profile) { return chance(this.margin(this.encode(profile))); }

    // Đi xuống một cây với hai hồ sơ cùng lúc. Gặp nút mà hai hồ sơ rẽ khác nhau thì đi cả hai ngả và nhớ yếu tố đó đang
    // lấy từ hồ sơ nào (side: 1 = đang xét, 2 = nền); tới lá thì chia giá trị của lá cho các yếu tố đã rẽ.
    walk(split, leaf, node, x, r, a, b, part) {
      const {side, path} = this;
      while (node >= 0) {
        const i = split + node, column = this.feature[i], cut = this.cuts[this.cut[i]];
        const own = x[column] <= cut ? this.left[i] : this.right[i];
        const other = r[column] <= cut ? this.left[i] : this.right[i];
        if (own === other || side[column] === 1) { node = own; continue; }
        if (side[column] === 2) { node = other; continue; }
        path.push(column);
        side[column] = 1;
        this.walk(split, leaf, own, x, r, a + 1, b, part);
        side[column] = 2;
        this.walk(split, leaf, other, x, r, a, b + 1, part);
        side[column] = 0;
        path.pop();
        return;
      }
      const value = this.leaf[leaf + ~node];
      const up = a ? value * weightUp(a, b) : 0, down = b ? value * weightDown(a, b) : 0;
      for (const column of path) part[column] += side[column] === 1 ? up : -down;
    }

    // Con số = mức nền + tổng phần đóng góp của 19 yếu tố. So hồ sơ với từng hồ sơ nền rồi lấy trung bình.
    explain(profile) {
      const x = this.encode(profile), margin = this.margin(x), risk = chance(margin);
      const parts = Object.fromEntries(this.features.map(name => [name, 0]));
      const part = new Float64Array(this.columns.length);
      for (const row of this.background) {
        part.fill(0);
        for (let t = 0, split = 0, leaf = 0; t < this.count; t += 1) {
          this.walk(split, leaf, this.splits[t] ? 0 : -1, x, row.x, 0, 0, part);
          split += this.splits[t];
          leaf += this.splits[t] + 1;
        }
        const scale = margin === row.margin ? 1 : (risk - row.risk) / (margin - row.margin);
        for (let c = 0; c < part.length; c += 1) {
          parts[this.features[this.columns[c][0]]] += part[c] * scale / this.background.length;
        }
      }
      return {risk, base: this.base, parts};
    }
  }

  // --- Đối chiếu khuyến cáo (cùng luật với guidelines.py, xuất ra dạng bảng) ---------------------------------------
  // Chiều mà khuyến cáo y khoa cho là đúng với một giá trị: 1 làm tăng, -1 làm giảm, 0 không rõ.
  function expected(rule, value) {
    if (missing(value) || !rule) return 0;
    if (rule.options) return rule.options[value] || 0;
    let direction = 0;
    for (const [from, then] of rule.steps) if (value >= from) direction = then;
    return direction;
  }

  // Có nêu yếu tố này làm lý do không: đóng góp đủ lớn, không phải biến bối cảnh, và đúng chiều khuyến cáo.
  function isReason(rules, name, value, part) {
    const rule = rules.features[name];
    if (Math.abs(part) < rules.negligible || rule.context || missing(value)) return false;
    const says = expected(rule, value), seen = part > 0 ? 1 : -1;
    return says === seen || (!rule.strict && says === 0);
  }

  // Thứ tự của một điểm số trong danh sách 1.000 người đi làm. cutoffs: điểm của người thứ 1, 2, ..., 1.000. Bằng điểm
  // nhau thì xếp ngẫu nhiên, nên lấy vị trí ở giữa.
  function place(cutoffs, score) {
    const before = test => {
      let low = 0, high = cutoffs.length;
      while (low < high) {
        const middle = (low + high) >> 1;
        if (test(cutoffs[middle])) low = middle + 1; else high = middle;
      }
      return low;
    };
    const ahead = before(cutoff => cutoff > score), level = before(cutoff => cutoff >= score);
    return Math.min(Math.max(1, Math.round((ahead + level) / 2)), cutoffs.length);
  }

  // Việc nên làm của một hồ sơ, [[tên yếu tố, tình trạng, lời khuyên], ...]: cùng luật với guidelines.action_items, xuất ra
  // dạng bảng.
  function actions(table, profile) {
    const found = [];
    for (const {name, unless, options, steps, advice} of table) {
      const value = profile[name];
      if (missing(value) || (unless && profile[unless] === 1)) continue;
      const step = steps && steps.filter(([from]) => value >= from).pop();
      const state = options ? options[value] : step && `BMI ${String(Math.round(value * 10) / 10).replace('.', ',')}, ${step[1]}`;
      if (state) found.push([name, state, advice]);
    }
    return found;
  }

  root.StrokeModel = {Model, actions, expected, isReason, place, missing};
})(typeof module !== 'undefined' && module.exports ? module.exports : window);
