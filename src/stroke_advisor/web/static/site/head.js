// Chạy trước lần vẽ đầu (không defer): chữ ở ảnh đầu trang chờ motion.js, khoảnh khắc chờ moments.js.
// Tách khỏi HTML vì chính sách bảo mật (CSP) không cho script viết thẳng trong trang.
(function () {
  var root = document.documentElement;
  root.classList.add('m-enter', 'mo-js');
  setTimeout(function () { root.classList.add('m-enter-done'); }, 700);
  setTimeout(function () { root.classList.add('mo-safe'); }, 2500);
})();
