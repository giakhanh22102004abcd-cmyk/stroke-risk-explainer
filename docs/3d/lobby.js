// Màn hình phòng chờ: phim 3D tự chạy vòng, chữ to đọc được từ xa, giữa hai phim là bốn dấu hiệu gọi 115. Chỉ có kiến thức chung, không có hồ sơ của ai.
(function (root) {
  'use strict';
  const FILMS = ['rescue', 'hypertension', 'passing', 'smoking', 'high_cholesterol', 'balance', 'map', 'bleeding', 'headache', 'diabetes', 'waking', 'atrial_fibrillation'];
  const REST = 3, CALL = 11, SLIDE = 9, IDLE = 3000;          // giây: nghỉ sau câu cuối, bảng gọi 115, mỗi hình khi máy không chạy được phim; mili giây: chuột nằm yên bao lâu thì ẩn nút

  // Mỗi nhịp hỏi một lần: đang ở đâu thì làm gì tiếp. calling: đang hiện bảng gọi 115; mark: lúc phim hết hay lúc bảng hiện ra; it: phim đang ra sao; want: phim đáng lẽ đang chạy.
  function decide({calling, mark, slide}, it, want, t) {
    if (calling) return t - mark > CALL ? 'skip' : '';
    if (it.key !== want) return 'start';                    // trang vừa mở xong, hay ai đó vừa chọn thứ khác
    if (it.done) return !mark ? 'rest' : t - mark > REST ? 'call' : '';
    return it.still && t - slide > SLIDE ? 'slide' : '';
  }

  // host: khối 3D (.m3); film: {start, next, name, now, home} của player.js
  root.StrokeLobby = (host, film) => {
    if (host.classList.contains('is-lobby')) return;
    const box = document.createElement('div'), name = document.createElement('p'), signs = [...document.querySelectorAll('.signs li')].map(li => li.outerHTML).join(''), worst = document.querySelector('.signs__more b'), say = host.querySelector('.m3__say');
    box.className = 'lb'; name.className = 'lb__name';
    box.innerHTML = `<div class="lb__call" hidden><h2>Đột ngột có một trong bốn dấu hiệu này: gọi 115 ngay</h2><ul>${signs}</ul>${worst ? `<p>${worst.innerHTML}</p>` : ''}</div>
      <div class="lb__bar"><button type="button" data-lb="hold">Dừng</button><button type="button" data-lb="skip">Phim kế tiếp</button><button type="button" data-lb="full">Toàn màn hình</button><button type="button" data-lb="out">Thoát</button></div>`;
    const [call] = box.children, clock = () => performance.now() / 1000, button = what => box.querySelector(`[data-lb=${what}]`);
    let at = 0, mark = 0, slide = 0, held = false, lock = null, idle = 0;

    function start(n) {
      at = n % FILMS.length; mark = 0; slide = clock(); call.hidden = true; name.textContent = film.name(FILMS[at]);
      const time = host.scene && host.scene.u.uTime; if (time && time.value > 600) time.value %= 60;          // chạy cả ngày thì số giây lớn dần, card đồ hoạ tính kém mịn: quay lại số nhỏ lúc đổi phim
      film.start(FILMS[at]);
    }
    const acts = {skip: () => start(at + 1), start: () => start(at), rest: t => { mark = t; }, call: t => { mark = t; call.hidden = false; }, slide: t => { slide = t; film.next(); }};
    function tick() {
      if (held || document.hidden) return;
      const t = clock(), what = decide({calling: !call.hidden, mark, slide}, film.now(), FILMS[at], t);
      if (what) acts[what](t);
    }
    // Giữ màn hình sáng. Trình duyệt chỉ cho khi mở bằng localhost hoặc HTTPS; không được thì người dùng tự tắt chế độ ngủ của máy.
    const awake = () => { if (navigator.wakeLock && document.visibilityState === 'visible') navigator.wakeLock.request('screen').then(it => { lock = it; }, () => {}); };
    const full = () => { if (document.fullscreenElement) document.exitFullscreen(); else if (host.requestFullscreen) host.requestFullscreen().catch(() => {}); };
    const shown = () => { button('full').textContent = document.fullscreenElement ? 'Thu nhỏ lại' : 'Toàn màn hình'; };
    const moved = () => { host.classList.remove('is-idle'); clearTimeout(idle); idle = setTimeout(() => host.classList.add('is-idle'), IDLE); };
    const key = event => { if (event.key === 'Escape' && !document.fullscreenElement) out(); };
    const beat = setInterval(tick, 250);
    function hold() {
      const it = film.now();
      held = !held; button('hold').textContent = held ? 'Chạy tiếp' : 'Dừng';
      if (call.hidden && !it.done && !it.still) host.querySelector('.m3__play').click();
      else mark = slide = clock();
    }
    function out() {
      clearInterval(beat); clearTimeout(idle); box.remove(); name.remove(); host.classList.remove('is-lobby', 'is-idle'); say.setAttribute('aria-live', 'polite');
      document.removeEventListener('visibilitychange', awake); document.removeEventListener('fullscreenchange', shown); document.removeEventListener('keydown', key); host.removeEventListener('pointermove', moved);
      if (lock) lock.release().catch(() => {});
      if (document.fullscreenElement) document.exitFullscreen();
      if (location.hash) try { history.replaceState(null, '', location.pathname + location.search); } catch (error) { /* trang nhúng */ }
      film.home(); host.scrollIntoView({block: 'nearest'});
    }
    box.addEventListener('click', event => { const what = event.target.dataset.lb; if (what) ({hold, skip: () => { if (held) hold(); start(at + 1); }, full, out})[what](); });
    document.addEventListener('visibilitychange', awake); document.addEventListener('fullscreenchange', shown); document.addEventListener('keydown', key); host.addEventListener('pointermove', moved);
    say.setAttribute('aria-live', 'off');          // phim chạy vòng không ngừng: máy đọc màn hình đừng đọc mãi
    host.classList.add('is-lobby'); host.querySelector('.m3__stage').append(box); host.querySelector('.m3__film').prepend(name);
    awake(); moved(); full(); start(0);
  };
  Object.assign(root.StrokeLobby, {FILMS, decide});
})(window);
