/* Sổ huyết áp: vẽ bảng bảy ngày từ data-bp (trang của bệnh nhân, trang của nhân viên) và tính trung bình cho trang xem thử.
   Cùng phép tính với home_pressure.py. Mỗi dòng: [ngày 'YYYY-MM-DD', 0 sáng hoặc 1 chiều tối, số trên, số dưới], theo thứ tự ghi. */
window.StrokePressure = (() => {
  const HIGH = [135, 85], LOW = [90, 60], SEVERE = [180, 120], MIN_DAYS = 3, MIN_COUNT = 12, LIMITS = [[60, 300], [30, 200]], SHOWN = 7, DAY = 864e5;
  const over = (pair, cut) => pair[0] >= cut[0] || pair[1] >= cut[1], time = day => Date.parse(`${day}T00:00:00Z`);
  const short = ms => new Date(ms).toISOString().slice(5, 10).split('-').reverse().join('/'), daysOf = rows => [...new Set(rows.map(row => row[0]))].sort();

  // Hai số người ta gõ; null khi không phải số, ngoài khoảng máy đo được, hoặc gõ ngược.
  function read(top, low) {
    const pair = [top, low].map(text => /^\d+$/.test(text.trim()) ? +text : NaN);
    return pair[0] > pair[1] && pair.every((value, k) => value >= LIMITS[k][0] && value <= LIMITS[k][1]) ? pair : null;
  }

  function summary(rows) {
    const pairs = rows.map(row => [row[2], row[3]]), days = daysOf(rows);
    const counted = days.length >= MIN_DAYS && rows.length >= MIN_COUNT ? pairs.filter((_, k) => rows[k][0] !== days[0]) : [];
    const mean = counted.length ? [0, 1].map(k => Math.floor(counted.reduce((sum, pair) => sum + pair[k], 0) / counted.length + .5)) : null;
    const level = !mean ? 'left' : over(mean, HIGH) ? 'high' : mean[0] < LOW[0] || mean[1] < LOW[1] ? 'low' : 'fine';
    const tail = pairs.slice(-2).map(pair => over(pair, SEVERE));
    return {days: days.length, count: rows.length, mean, level, last: pairs.slice(-1)[0] || null, severe: tail.slice(-1)[0] ? tail.filter(Boolean).length : 0, top: pairs.filter(pair => over(pair, SEVERE))};
  }

  const put = (text, parts) => text.replace(/\{(\w+)\}/g, (_, name) => parts[name]);
  const say = (found, words) => found.count ? put(words[found.level], {mean: (found.mean || []).join('/'), days: found.days, count: found.count}) : '';
  const alarm = (found, words) => found.severe ? `${put(words[found.severe > 1 ? 'again' : 'severe'], {last: found.last.join('/')})} ${words.danger}` : '';

  // Thẻ của sổ này trên phiếu duyệt: mọi câu ở trên, với số làm ví dụ, để bác sĩ đọc và sửa.
  const sheet = ({words, sources}) => ({key: '', title: 'Sổ huyết áp', sources: sources.map(([cite, url]) => ({cite, url})), units: [
    ['Cách đo', 'how'], ['Chưa đủ số', 'left', {days: 2, count: 8}], ['Trung bình cao', 'high', {mean: '141/87'}], ['Trung bình thấp', 'low', {mean: '88/57'}], ['Trung bình tốt', 'fine', {mean: '128/79'}],
    ['Một lần rất cao', 'severe', {last: '192/112'}], ['Hai lần liền', 'again', {last: '188/110'}], ['Dấu hiệu nguy hiểm', 'danger']].map(([where, name, parts]) => ({where, say: put(words[name], parts), scenes: []}))});

  // Mỗi vạch là một lần đo, từ số dưới lên số trên; hai vạch ngang là mức nên giữ. Hiện bảy ngày gần nhất.
  function chart(rows) {
    const times = rows.map(row => time(row[0])), from = Math.max(Math.min(...times), Math.max(...times) - (SHOWN - 1) * DAY);
    const high = Math.max(160, ...rows.map(row => row[2] + 5)), low = Math.min(70, ...rows.map(row => row[3] - 5));
    const left = 34, step = (320 - left) / SHOWN, y = value => +(6 + (high - value) / (high - low) * 170).toFixed(1), seen = {};
    const lines = HIGH.map(value => `<line class="bp__cut" x1="${left}" x2="320" y1="${y(value)}" y2="${y(value)}"/><text x="${left - 6}" y="${y(value) + 5}" text-anchor="end">${value}</text>`).join('');
    const marks = rows.filter((_, k) => times[k] >= from).map(([day, evening, top, low]) => {
      const nth = seen[day + evening] = (seen[day + evening] ?? -1) + 1, x = left + ((time(day) - from) / DAY + .5) * step + (evening ? 9 : -9) + (nth % 3 - .5) * 6.5;
      return `<line class="bp__mark${over([top, low], HIGH) ? ' is-high' : ''}" x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${y(top)}" y2="${y(low)}"/>`;
    }).join('');
    const names = Array.from({length: SHOWN}, (_, k) => {
      const name = short(from + k * DAY);                                 // chỉ ngày đầu và ngày đổi tháng mới kèm tháng, cho khỏi chồng chữ
      return `<text x="${(left + (k + .5) * step).toFixed(1)}" y="198" text-anchor="middle">${k && !name.startsWith('01') ? name.slice(0, 2) : name}</text>`;
    }).join('');
    return `<svg viewBox="0 0 320 204" aria-hidden="true">${lines}${marks}${names}</svg>`;
  }

  // Từng con số, mỗi ngày một dòng: bác sĩ đọc bảng này, và máy đọc màn hình đọc thay cho hình.
  function table(rows) {
    const cell = (day, evening) => rows.filter(row => row[0] === day && row[1] === evening).map(row => over([row[2], row[3]], HIGH) ? `<b>${row[2]}/${row[3]}</b>` : `${row[2]}/${row[3]}`).join(', ') || '–';
    return `<table><thead><tr><th scope="col">Ngày</th><th scope="col">Sáng</th><th scope="col">Chiều tối</th></tr></thead><tbody>${daysOf(rows).map(day => `<tr><th scope="row">${short(time(day))}</th><td>${cell(day, 0)}</td><td>${cell(day, 1)}</td></tr>`).join('')}</tbody></table>`;
  }

  const show = (rows, text, open) => `<figure>${chart(rows)}<figcaption>${text}</figcaption></figure>${open ? table(rows) : `<details><summary>Xem từng số</summary>${table(rows)}</details>`}`;
  document.querySelectorAll('[data-bp]').forEach(box => { box.innerHTML = show(JSON.parse(box.dataset.bp), box.dataset.say, 'open' in box.dataset); });
  return {read, summary, say, alarm, sheet, show};
})();
