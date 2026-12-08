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
        var total = boxes().length;
        all.checked = total > 0 && picked === total;
        all.indeterminate = picked > 0 && picked < total;
      }
    };
    if (all) all.addEventListener('change', function () {
      boxes().forEach(function (box) { box.checked = all.checked; });
      refresh();
    });
    form.addEventListener('change', function (event) {
      if (event.target.name === 'ids' || event.target === status) refresh();
    });
    refresh();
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

  // Nút in.
  document.querySelectorAll('[data-print]').forEach(function (button) {
    button.addEventListener('click', function () { window.print(); });
  });
})();
