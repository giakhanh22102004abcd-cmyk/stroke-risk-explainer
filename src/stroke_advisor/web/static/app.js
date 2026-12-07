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

  // Chấm một người: đổi đơn vị đường huyết thì đổi gợi ý khoảng giá trị.
  var unit = document.querySelectorAll('input[name="glucose_unit"]');
  var hint = document.querySelector('[data-glucose-hint]');
  if (unit.length && hint) {
    var update = function () {
      var mmol = document.querySelector('input[name="glucose_unit"]:checked');
      hint.textContent = mmol && mmol.value === 'mmol' ? hint.getAttribute('data-mmol') : hint.getAttribute('data-mg');
    };
    unit.forEach(function (input) { input.addEventListener('change', update); });
    update();
  }

  // Tải tệp lên: hiện tên tệp đã chọn; nút "Dùng 50 hồ sơ mẫu" bỏ yêu cầu chọn tệp.
  var file = document.querySelector('input[type="file"][data-file]');
  var fileName = document.querySelector('[data-file-name]');
  if (file && fileName) {
    file.addEventListener('change', function () {
      fileName.textContent = file.files && file.files.length ? file.files[0].name : '';
    });
  }

  // Nút in.
  document.querySelectorAll('[data-print]').forEach(function (button) {
    button.addEventListener('click', function () { window.print(); });
  });
})();
