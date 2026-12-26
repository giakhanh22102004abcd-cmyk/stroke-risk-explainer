// Các thao tác nhỏ của trang ứng dụng. Tệp riêng (không viết thẳng trong HTML) vì chính sách bảo mật CSP.
(function () {
  'use strict';

  // Bảng người trong đợt khám: chọn tất cả, đếm số đã chọn, bật nút cập nhật hàng loạt.
  document.querySelectorAll('[data-bulk]').forEach(function (form) {
    var all = form.querySelector('[data-check-all]');
    var boxes = function () { return Array.prototype.slice.call(form.querySelectorAll('input[name="ids"]')); };
    var count = form.querySelector('[data-selected]');
    var submit = form.querySelector('[data-bulk-submit]');
    var status = form.querySelector('select[name="status"]');
    var refresh = function () {
      var picked = boxes().filter(function (box) { return box.checked; }).length;
      if (count) count.textContent = picked;
      if (submit) submit.disabled = picked === 0 || !status || !status.value;
      if (all) {
        var total = boxes().filter(function (box) { return box.offsetParent !== null; }).length;
        all.checked = total > 0 && picked === total;
        all.indeterminate = picked > 0 && picked < total;
      }
    };
    if (all) all.addEventListener('change', function () {
      // Chỉ những người đang hiện: phần "Xem thêm" chưa mở thì không bị chọn lây.
      boxes().forEach(function (box) { box.checked = all.checked && box.offsetParent !== null; });
      refresh();
    });
    form.addEventListener('change', function (event) {
      if (event.target.name === 'ids' || event.target === status) refresh();
    });
    refresh();
  });

  // Số suất khám: gõ số hay kéo thanh thì thấy ngay mức mời đó đáng giá tới đâu, trước khi bấm nút. Phép tính nằm ở
  // goal.js; ở đây chỉ vẽ lại. Tắt JavaScript thì ô số vẫn dùng được.
  document.querySelectorAll('[data-planner]').forEach(function (box) {
    var number = box.querySelector('[data-slots]'), range = box.querySelector('[data-slots-range]');
    if (!number || !range) return;
    var read = function (name) { return Number(box.getAttribute('data-' + name)) || 0; };
    var parse = function (name) { return box.hasAttribute('data-' + name) ? JSON.parse(box.getAttribute('data-' + name)) : null; };
    var curve = parse('curve'), verdicts = parse('verdicts') || [];
    var scored = read('scored'), available = read('available'), prior = read('prior'), pool = read('pool');
    var saved = Number(number.value), button = box.querySelector('[data-slots-submit]'), label = button.textContent;
    var show = function (selector, text) { var node = box.querySelector(selector); if (node) node.textContent = text; };
    var percent = window.StrokeGoal.percent, so = function (count) { return String(count).replace(/\B(?=(\d{3})+$)/g, '.'); };   // 1889 -> 1.889
    var draw = function (slots) {
      var draft = slots !== saved, invited = Math.min(slots, available);
      box.classList.toggle('is-draft', draft);
      button.textContent = draft ? 'Lập danh sách mời ' + so(invited) + ' người' : label;
      show('[data-plan-text]', so(invited) + ' trong ' + so(scored) + ' người được mời (' + percent(invited / scored) + ')');
      if (!curve || pool <= 0) return;
      var share = Math.max(0, invited - prior) / pool, found = {};
      box.querySelectorAll('[data-reach]').forEach(function (row) {
        var key = row.getAttribute('data-reach');
        found[key] = window.StrokeGoal.reach(curve[key], share);
        row.querySelector('.versus__bar > span').style.width = (found[key] * 100).toFixed(1) + '%';
        row.querySelector('[data-reach-text]').textContent = percent(found[key]);
      });
      show('[data-share-text]', percent(share));
      show('[data-verdict]', window.StrokeGoal.verdict(verdicts, found));
    };
    range.hidden = false;
    range.addEventListener('input', function () { number.value = range.value; draw(Number(range.value)); });
    number.addEventListener('input', function () {
      var slots = Math.floor(Number(number.value));
      if (!(slots >= 1)) return;
      range.value = Math.min(slots, scored);
      draw(slots);
    });
  });

  // Điện thoại: nút "Mục khác" mở phần còn lại của thực đơn (app.css quyết định khi nào có nút này).
  document.querySelectorAll('[data-menu]').forEach(function (button) {
    var bar = button.closest('.topbar'), open = function (yes) { bar.classList.toggle('is-open', yes); button.setAttribute('aria-expanded', String(yes)); };
    button.addEventListener('click', function () { open(!bar.classList.contains('is-open')); });
    bar.addEventListener('keydown', function (event) { if (event.key === 'Escape' && bar.classList.contains('is-open')) { open(false); button.focus(); } });
  });

  // Bảng nhỏ "Thêm": bấm ra ngoài hoặc phím Esc thì đóng.
  document.querySelectorAll('details.more').forEach(function (menu) {
    document.addEventListener('click', function (event) { if (!menu.contains(event.target)) menu.open = false; });
    menu.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') { menu.open = false; menu.querySelector('summary').focus(); }
    });
  });

  // Bộ lọc: đổi lựa chọn là lọc ngay (vẫn có nút "Lọc" khi tắt JavaScript).
  document.querySelectorAll('[data-autosubmit]').forEach(function (form) {
    form.querySelectorAll('select').forEach(function (select) {
      select.addEventListener('change', function () { form.submit(); });
    });
    var button = form.querySelector('[data-js-hide]');
    if (button) button.hidden = true;
  });

  // Chép khoá API, mật khẩu tạm.
  document.querySelectorAll('[data-copy]').forEach(function (button) {
    button.addEventListener('click', function () {
      var target = document.getElementById(button.getAttribute('data-copy'));
      if (!target || !navigator.clipboard) return;
      navigator.clipboard.writeText(target.textContent.trim()).then(function () {
        var label = button.textContent;
        button.textContent = 'Đã chép';
        setTimeout(function () { button.textContent = label; }, 1600);
      });
    });
  });

  // Tải tệp lên: hiện tên tệp đã chọn; nút "Dùng 50 hồ sơ mẫu" bỏ yêu cầu chọn tệp.
  var file = document.querySelector('input[type="file"][data-file]');
  var fileName = document.querySelector('[data-file-name]');
  if (file && fileName) {
    file.addEventListener('change', function () {
      var count = file.files ? file.files.length : 0;
      fileName.textContent = count > 1 ? count + ' tệp đã chọn' : count ? file.files[0].name : '';
    });
  }

  // Biểu mẫu chạy lâu (đọc tệp, chấm cả danh sách): báo đang làm và chặn bấm lần hai.
  document.querySelectorAll('form[data-busy]').forEach(function (form) {
    form.addEventListener('submit', function (event) {
      var button = event.submitter || form.querySelector('button[type="submit"]');
      if (!button || button.getAttribute('aria-busy') === 'true') return;
      var text = button.getAttribute('data-busy-text');
      button.setAttribute('aria-busy', 'true');
      if (text) button.textContent = text;
      // Tắt nút sau khi trình duyệt đã gom dữ liệu biểu mẫu, để giá trị của nút không bị mất.
      setTimeout(function () { button.disabled = true; }, 0);
    });
  });
  // Quay lại bằng nút Back: trả nút về trạng thái bấm được.
  window.addEventListener('pageshow', function () {
    document.querySelectorAll('form[data-busy] button[aria-busy="true"]').forEach(function (button) {
      button.removeAttribute('aria-busy');
      button.disabled = false;
    });
  });

  // Phiếu khám của bác sĩ: phím 1, 2, 3 chọn nhanh kết quả khi con trỏ không nằm trong ô chữ.
  var exam = document.querySelector('form[data-exam]');
  if (exam) {
    var outcomes = Array.prototype.slice.call(exam.querySelectorAll('input[name="outcome"]'));
    document.addEventListener('keydown', function (event) {
      if (event.ctrlKey || event.altKey || event.metaKey) return;
      var target = event.target || {};
      var tag = (target.tagName || '').toLowerCase();
      if (tag === 'textarea' || tag === 'select' || (tag === 'input' && target.type !== 'radio')) return;
      var index = ['1', '2', '3'].indexOf(event.key);
      if (index < 0 || !outcomes[index]) return;
      outcomes[index].checked = true;
      outcomes[index].focus();
      event.preventDefault();
    });
  }

  // Liên kết tới một phần đang gập (/tieu-chi#nguong) thì mở phần đó ra.
  var reveal = function () {
    var target = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (!target) return;
    for (var fold = target.closest('details'); fold; fold = fold.parentElement.closest('details')) fold.open = true;
    target.scrollIntoView();
  };
  window.addEventListener('hashchange', reveal);
  reveal();

  // Nút in.
  document.querySelectorAll('[data-print]').forEach(function (button) {
    button.addEventListener('click', function () { window.print(); });
  });
})();
