// Tờ mang về: một trang A4 có hình 3D của chính người xem, cho ai không dùng điện thoại. Câu chữ lấy nguyên từ phim và từ trang của họ, nên
// không có câu y khoa nào mà phiếu duyệt của bác sĩ chưa hỏi. Mã này chỉ nạp khi có người bấm in (player.js).
(function (root) {
  'use strict';
  const safe = text => String(text).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const MOST = 3, RATIO = 2.6, TALLEST = 274 / 25.4 * 96, SIZE = {big: [380, 272], small: [290, 208], wall: [560, 300]};         // khung nhỏ như điện thoại, để chữ trên hình in ra vẫn đọc được
  // Mỗi hình một nhãn, thường là nhãn đầu của cảnh. Ở đây ghi cảnh nào nên lấy nhãn khác; null: hình tự nói đủ.
  const POINT = {high_cholesterol: /^Mỡ xấu/, kidney_disease: /^Muối/, 'xo-vua': /^Mảng xơ vữa/, 'thieu-mau': null, 'yeu-liet': /^Tay phải/, 'tieu-nhi': /^Cục máu đông/, 'buong-tim': /^Cục máu đông/};

  // Có nhiều điều thì phim chung đi theo mảng xơ vữa ở mạch cổ. Hai bệnh này đẩy cục máu đông thẳng từ tim, nên lấy hình và câu ở đoạn máu đọng trong
  // tim: tờ giấy phải nói được vì sao chính bệnh đó dẫn tới đột quỵ. Số là thứ tự các đoạn lấy câu, đoạn cuối cho hình.
  const again = own => own.some(({key}) => key === 'prior_stroke') ? ' lần nữa' : '';
  const FROM_HEART = {atrial_fibrillation: [1], heart_attack: [0, 1]};

  // film: phim của người này; own: các điều họ có, mạnh trước yếu sau. Mỗi điều một hình; mỗi chặng chung một hình, một câu; rồi tới cách chặn.
  function board(film, own, stories) {
    const rest = film.beats.slice(1), stop = rest.pop(), last = it => it.scenes.filter(name => name !== 'mau-dung').pop();          // cảnh nhìn gần đứng cuối đoạn thì lấy cảnh trước nó: trên giấy cần thấy cục máu nằm trong tim
    const told = key => { const {beats} = stories[key], take = own.length > 1 && FROM_HEART[key] || [0]; return {scene: beats[take[take.length - 1]].scenes[0], say: take.map(i => beats[i].say).join(' ')}; };
    return {now: own.slice(0, MOST).map(({key, text}) => ({...told(key), disease: key, title: text})), more: own.slice(MOST).map(({text}) => text),
      // Bốn chặng, bốn hình. Câu chuyện chỉ có một đoạn trước đoạn não (đã từng đột quỵ) thì đoạn đó chia đôi theo hai câu của nó.
      road: rest.flatMap(it => last(it) === 'yeu-liet' ? [{scene: it.scenes[0], title: it.title, say: it.say}, {scene: last(it), title: 'Cơ thể', say: it.then}]
        : rest.length < 3 && it.then ? [{scene: it.scenes[0], title: it.title, say: it.say}, {scene: last(it), title: 'Cục máu đông', say: it.then}] : [{scene: last(it), title: it.title, say: it.say}]),
      stop: {scene: stop.scenes[0], title: stop.title, say: stop.say, pair: stop.pair, leave: stop.leave}};
  }

  // Áp phích treo tường: bốn dấu hiệu theo đúng thứ tự trên trang, rồi cơn đau đầu dữ dội. Không của riêng ai. [cảnh, bệnh, giây (0: khung cuối), [mép trái, mép trên, phần khung lấy lại gần]]
  const WALL = [['yeu-liet', 'hypertension', 3.8, [.17, .22, .70]], ['yeu-liet', 'hypertension', 0, [.12, .10, .88]], ['thieu-mau', 'hypertension', 0, [.14, .06, .80]], ['nga-nghieng', 'balance', 0, [.15, .08, .76]], ['mau-quanh-nao', 'headache', 0, [.16, .0, .68]]];

  // Khung cuối của một cảnh, nhãn vẽ luôn vào ảnh. Nhãn không nhắc tới màu, vì tờ này hay được in đen trắng.
  function shoot(studio, {scene, disease, pair, at = 0, crop}, leave) {
    const {width, height} = studio, paper = document.createElement('canvas'), ink = paper.getContext('2d');
    paper.width = width * RATIO; paper.height = height * RATIO;
    studio.go(scene, disease, true);
    if (at) { studio.jump = false; studio.fromPose = {...studio.poseAt(0)}; for (let left = at; left > 1e-6; left -= .05) studio.advance(.05); }          // dừng giữa cảnh
    const t = studio.seconds(), wish = crop ? null : POINT[scene], seen = studio.step.labels.filter(([, , , , from = 1.1, until = Infinity]) => t >= from && t < until);
    studio.setLabels(pair || wish === null ? [] : [wish && seen.find(([text]) => wish.test(text)) || seen[0]].filter(Boolean).map(([text, at, side, ...rest]) => [text.replace(/ trong thành mạch$/, '').replace(/^Vệt vàng: s/, 'S'), at, scene === 'xo-vua' ? 'l' : side, ...rest]));          // bên phải là lát cắt ngang
    studio.advance(0); studio.render();
    const back = ink.createRadialGradient(paper.width / 2, paper.height * .42, 0, paper.width / 2, paper.height * .42, paper.width * .62);
    back.addColorStop(0, '#15434d'); back.addColorStop(.68, '#0b252d'); back.addColorStop(1, '#081a20');
    const [left, top, part] = crop || [0, 0, 1], {width: w, height: h} = studio.canvas; ink.fillStyle = back; ink.fillRect(0, 0, paper.width, paper.height); ink.drawImage(studio.canvas, left * w, top * h, part * w, part * h, 0, 0, paper.width, paper.height);
    ink.scale(RATIO, RATIO); ink.textBaseline = 'middle';
    const tag = (text, x, y, w, h) => { ink.fillStyle = 'rgba(5, 22, 27, .88)'; ink.beginPath(); ink[ink.roundRect ? 'roundRect' : 'rect'](x, y, w, h, 6); ink.fill(); ink.fillStyle = '#f1f8f7'; ink.fillText(text, x + (w - ink.measureText(text).width) / 2, y + h / 2 + 1); };
    for (const label of studio.labels) {
      ink.strokeStyle = '#f1f8f7'; ink.lineWidth = 1.4; ink.stroke(new Path2D(label.path.getAttribute('d')));
      ink.fillStyle = '#ff9b76'; ink.beginPath(); ink.arc(label.x, label.y, 4, 0, 7); ink.fill();
      ink.font = getComputedStyle(label.el).font; tag(label.el.firstChild.textContent, label.left, label.top, label.w, label.h);
    }
    if (pair) {
      ink.fillStyle = 'rgba(241, 248, 247, .8)'; ink.fillRect(width / 2 - .75, 0, 1.5, height); ink.font = `600 17px ${getComputedStyle(document.body).fontFamily}`;
      [leave, pair].forEach((text, i) => { const w = ink.measureText(text).width + 20; tag(text, width * (i ? .75 : .25) - w / 2, 10, w, 30); });
    }
    return paper.toDataURL('image/jpeg', .88);
  }

  const card = ({src, title, say}) => `<li><img src="${src}" alt=""><b>${safe(title)}</b><p>${safe(say)}</p></li>`;

  // Một tờ, chữ lấy từ trang của chính người đó (page: trang đang mở, hoặc trang vừa tải ngầm về). Đo rồi bớt cho vừa một trang giấy.
  async function sheet({page, own}, {now, more, road, stop}) {
    const text = (el, selector) => ((el && el.querySelector(selector)) || {textContent: ''}).textContent.trim(), signs = page.querySelector('.signs'), wait = page.querySelector('.wait ul'), worst = text(page, '.signs__more b');
    const item = (title, what, careful) => `<li><b>${safe(title)}</b><span>${safe(what)}</span>${careful ? `<em>${safe(careful)}</em>` : ''}</li>`, [invited, how] = text(page, '.invited').replace('. ', '.\n').split('\n');
    const tasks = [...invited ? [item(invited.slice(0, -1), how)] : [], ...[...page.querySelectorAll('.tasks > li:not(.is-done)')].slice(0, 3).map(li => item(text(li, 'b'), text(li, 'span'), text(li, 'em')))].join('');
    const paper = document.createElement('div');
    paper.className = 'take is-measured';
    paper.innerHTML = `<header><h1${again(own) ? ' class="is-long"' : ''}>Vì sao bạn dễ bị đột quỵ${again(own)}</h1><p>${safe(text(page, '.mine__who'))}<br>In ngày ${new Date().toLocaleDateString('vi-VN')}</p></header>
      <h2>${own.length < 2 && again(own) ? 'Vết cũ' : `Bạn đang có${own.length > 1 ? ` ${own.length} điều` : ''}`}</h2><ol class="take__row is-${now.length}">${now.map(card).join('')}</ol>${more.length ? `<p class="take__more">Và: ${safe(more.join(', '))}.</p>` : ''}
      <h2>Nếu để yên</h2><ol class="take__row take__road">${road.map(card).join('')}</ol>
      <div class="take__act"><div><h2>${safe(stop.title)}</h2><img src="${stop.src}" alt=""><p>${safe(stop.say)}</p></div>${tasks ? `<div><h2>Bắt đầu từ một điều</h2><ul>${tasks}</ul><p>Đừng tự thêm, đổi hay ngưng thuốc.</p></div>` : ''}</div>
      ${signs ? `<div class="take__call"><h2>${safe(text(signs.closest('section'), 'h2'))}</h2><ul class="signs">${signs.innerHTML}</ul>${worst ? `<p class="take__worst">${safe(worst)}</p>` : ''}${wait ? `<ul class="take__wait">${wait.innerHTML}</ul>` : ''}</div>` : ''}
      <footer>Tờ này giúp bạn hiểu bệnh của mình. Nó không phải chẩn đoán, và hình 3D không phải ảnh chụp cơ thể bạn.</footer>`;
    document.body.append(paper);
    await Promise.all([...paper.querySelectorAll('img')].map(img => img.decode().catch(() => {})));
    // Dài quá một trang: thu hình trước, rồi bớt việc ở cuối danh sách, rồi mới thu chữ. Không bao giờ bớt lời mời khám và phần gọi 115.
    const over = () => paper.offsetHeight > TALLEST, list = paper.querySelector('.take__act ul'), cut = [];
    const trim = least => { while (list && list.children.length > least && over()) { const before = paper.offsetHeight, last = list.lastElementChild; last.remove(); if (paper.offsetHeight === before) { list.append(last); break; } cut.unshift(last); } };
    if (over()) paper.classList.add('is-snug');
    trim(2);
    if (over()) paper.classList.add('is-tight');
    trim(1);
    if (over()) paper.classList.add('is-least');          // vẫn dài: thu mọi hình thêm một nấc, chữ giữ nguyên
    for (const last of cut) { list.append(last); if (over()) { last.remove(); break; } }          // thu chữ xong mà còn chỗ thì trả lại việc đã bớt
    paper.classList.remove('is-measured');
  }

  // Tờ áp phích. Chữ lấy nguyên từ khối "gọi 115" của trang, là những câu bác sĩ đọc trong phiếu 10 phút.
  async function wall(shots) {
    const text = el => (el ? el.textContent.trim() : ''), li = [...document.querySelectorAll('.signs li')], wait = document.querySelector('.wait ul'), paper = document.createElement('div'), [cry, ...rest] = shots.slice().reverse();
    rest.reverse(); paper.className = 'take wall is-measured';
    paper.innerHTML = `<header><h1>Gọi 115 ngay</h1><p>khi đột ngột có một trong bốn dấu hiệu này</p></header>
      <ol>${li.map((el, i) => `<li><div><img src="${rest[i].src}" alt=""><i>${el.querySelector('svg').outerHTML}</i></div><b>${safe(text(el.querySelector('b')))}</b><span>${safe(text(el.querySelector('span')))}</span></li>`).join('')}</ol>
      <div class="wall__cry"><img src="${cry.src}" alt=""><p>${safe(text(document.querySelector('.signs__more b')))}</p></div>
      <h2>${safe(text(wait.parentNode.querySelector('h3')))}</h2><ul class="take__wait">${wait.innerHTML}</ul>
      <p class="wall__last">${safe(text(document.querySelector('.signs__go span')))} ${safe(text(document.querySelector('.signs__go ~ .signs__gone b')))}</p>
      <footer>Hình 3D là hình minh hoạ. Nhờ bác sĩ nơi bạn đọc lại trước khi treo.</footer>`;
    document.body.append(paper);
    await Promise.all([...paper.querySelectorAll('img')].map(img => img.decode().catch(() => {})));
    for (const less of ['is-snug', 'is-tight']) if (paper.offsetHeight > TALLEST) paper.classList.add(less);          // máy thiếu phông chữ thì chữ rộng hơn: hạ hình, rồi mới hạ chữ
    paper.classList.remove('is-measured');
  }

  // Ảnh dọc để gửi người nhà qua Zalo: cùng hình, cùng câu với tờ giấy, thêm việc cần làm lúc chờ xe vì người nhà mới là người gọi 115. Không ghi tên, tuổi: ảnh có thể đi xa hơn người đó muốn.
  const WIDE = 1080, SIDE = 56, TALL = 2300, INK = '#10343b', DEEP = '#0b2f38', WARN = '#b23a0a';
  async function picture({page, own}, {now, more, road}) {
    const text = (el, selector) => ((el && el.querySelector(selector)) || {textContent: ''}).textContent.trim(), paper = document.createElement('canvas'), ink = paper.getContext('2d'), face = getComputedStyle(document.body).fontFamily, inner = WIDE - 2 * SIDE;
    const load = src => new Promise((done, fail) => { const img = new Image(); img.onload = () => done(img); img.onerror = fail; img.src = src; }), seen = new Map(await Promise.all([...now, ...road].map(async it => [it, await load(it.src)])));
    const tasks = [...page.querySelectorAll('.tasks > li:not(.is-done)')], picked = tasks.filter(li => li.classList.contains('is-mine')), mine = picked.length ? picked : tasks, box = page.querySelector('.signs'), worst = text(page, '.signs__more b'), wait = [...page.querySelectorAll('.wait li')];
    // Viết một đoạn, tự xuống dòng; trả về chỗ viết tiếp
    const say = (words, x, y, width, size, weight = 400, color = INK, lead = 1.28) => {
      ink.font = `${weight} ${size}px ${face}`; ink.fillStyle = color; const rows = [''];
      for (const word of words.split(/\s+/)) { const last = rows.length - 1, next = `${rows[last]} ${word}`.trim(); if (rows[last] && ink.measureText(next).width > width) rows.push(word); else rows[last] = next; }
      for (const row of rows) { ink.fillText(row, x, y + size * .94); y += size * lead; } return y;
    };
    const image = (it, x, y, w) => { const img = seen.get(it), h = w * img.height / img.width; ink.save(); ink.beginPath(); ink[ink.roundRect ? 'roundRect' : 'rect'](x, y, w, h, 14); ink.clip(); ink.drawImage(img, x, y, w, h); ink.restore(); return y + h + 12; };
    const row = (list, y, gap, big, small) => { const w = (inner - gap * (list.length - 1)) / list.length; return Math.max(...list.map((it, i) => { const x = SIDE + i * (w + gap), at = say(it.title, x, image(it, x, y, w), w, big, 650); return small ? say(it.say, x, at + 2, w, small) : at; })); };
    const draw = most => {
      ink.fillStyle = '#f7faf9'; ink.fillRect(0, 0, WIDE, paper.height); ink.fillStyle = DEEP; ink.fillRect(0, 0, WIDE, 160); say(`Vì sao tôi dễ bị đột quỵ${again(own)}`, SIDE, 46, inner, 64, 700, '#fff', 1);
      let y = say(`Tôi đang có${own.length > 1 ? ` ${own.length} điều` : ''}`, SIDE, 192, inner, 42, 700) + 10;
      if (now.length > 1) y = row(now, y, 26, 36, 33); else { const [it] = now, x = SIDE + 480; y = Math.max(image(it, SIDE, y, 450), say(it.say, x, say(it.title, x, y, inner - 480, 44, 650) + 6, inner - 480, 38)); }
      if (more.length) y = say(`Và: ${more.join(', ')}.`, SIDE, y + 8, inner, 33);
      y = row(road, say('Nếu để yên', SIDE, y + 30, inner, 42, 700) + 10, 40, 32); const h = (inner - 40 * (road.length - 1)) / road.length;
      if (mine.length) { y = say(text(mine[0].closest('section'), 'h2').replace(/\.$/, ''), SIDE, y + 30, inner, 42, 700); for (const li of mine.slice(0, most)) { y = say(text(li, 'span'), SIDE, say(text(li, 'b'), SIDE, y + 10, inner, 36, 650), inner, 33); if (text(li, 'em')) y = say(text(li, 'em'), SIDE, y + 2, inner, 33, 500, WARN); } }
      const top = y + 34, inside = call => { let at = say(text(box.closest('section'), 'h2'), SIDE, top + 34, inner, 46, 700, '#fff', 1.2); at = say([...box.querySelectorAll('b')].map(el => el.textContent.trim()).join(' · '), SIDE, at + 6, inner, 42, 650, '#fff'); if (worst) at = say(worst, SIDE, at + 8, inner, 36, 650, '#fff'); for (const li of wait) { say(li.classList.contains('is-dont') ? '✕' : '✓', SIDE, at + 10, 60, 33, 700, '#fff'); at = say(li.textContent.trim(), SIDE + 50, at + 10, inner - 50, 33, 500, '#fff'); } return at + 34; };
      const end = inside(); ink.fillStyle = '#b5380b'; ink.fillRect(0, top, WIDE, end - top); inside();          // đo trước, tô nền, rồi viết lên
      return say('Ảnh này giúp hiểu bệnh, không phải chẩn đoán. Hình 3D không phải ảnh chụp cơ thể.', SIDE, end + 18, inner, 24, 400, '#4c676d') + 18;
    };
    paper.width = WIDE; let most = 2; while (draw(most) > TALL && most > 1) most -= 1;
    paper.height = Math.ceil(draw(most)); draw(most); return paper;
  }

  // Hiện ảnh vừa vẽ: máy nào gửi được thì có nút gửi, máy nào cũng tải được hoặc nhấn giữ để lưu.
  async function show(paper) {
    const box = document.createElement('dialog'), src = paper.toDataURL('image/jpeg', .9), name = 'vi-sao-toi-de-bi-dot-quy.jpg', blob = await new Promise(done => paper.toBlob(done, 'image/jpeg', .9)), file = blob && root.File ? new File([blob], name, {type: 'image/jpeg'}) : null;
    box.className = 'take-shot'; box.setAttribute('aria-label', 'Ảnh để gửi người nhà');
    box.innerHTML = `<div><button type="button" class="take-shot__send" hidden>Gửi cho người nhà</button><a href="${src}" download="${name}">Tải ảnh về</a><button type="button" class="take-shot__close">Đóng</button></div><p>Ảnh không ghi tên bạn. Nhấn giữ vào ảnh cũng lưu được.</p><img src="${src}" width="${paper.width}" height="${paper.height}" alt="Tóm tắt: vì sao dễ bị đột quỵ, việc cần làm, và khi nào gọi 115">`;
    const [send, close] = box.querySelectorAll('button'), files = {files: [file]};
    if (file && navigator.canShare && navigator.canShare(files)) { send.hidden = false; send.addEventListener('click', () => navigator.share(files).catch(() => {})); }
    close.addEventListener('click', () => box.remove()); box.addEventListener('close', () => box.remove()); box.addEventListener('click', event => { if (event.target === box) box.remove(); });
    document.querySelectorAll('.take-shot').forEach(old => old.remove()); document.body.append(box); if (box.showModal) box.showModal(); else box.setAttribute('open', '');
  }

  // Dựng một khung vẽ nằm ngoài màn hình, giao cho work, xong thì dọn.
  async function open({base, anatomy, Mechanism, THREE}, told, work) {
    if (!root.WebGLRenderingContext) throw new Error('thiếu WebGL');
    const stage = document.createElement('div');
    stage.className = 'm3 take-studio'; stage.setAttribute('aria-hidden', 'true');
    stage.innerHTML = '<div class="m3__stage"><canvas></canvas><svg class="m3__lines"></svg><div class="m3__labels"></div></div>';
    told('Đang chuẩn bị hình…');
    const parts = await anatomy(base), frame = ([width, height]) => Object.assign(stage.firstChild.style, {width: `${width}px`, height: `${height}px`});
    frame(SIZE.big); document.body.append(stage);
    try {
      const studio = await Mechanism.open(stage, THREE(), parts, {ratio: RATIO});
      studio.u.uTime.value = 7.3; studio.beat = .1; studio.air = .3;               // giữa một nhịp tim, giữa một hơi thở
      const made = await work(studio, frame);
      studio.renderer.dispose(); studio.renderer.forceContextLoss();
      return made;
    } finally { stage.remove(); }
  }
  // Chỉ vẽ hình, không lập tờ (trang gửi công ty). list: [{scene, disease}, ...]; trả về ảnh theo đúng thứ tự.
  const draw = (kit, list, told) => open(kit, told, async studio => {
    const made = [];
    for (const shot of list) { told(`Đang vẽ hình ${made.length + 1} trên ${list.length}`); made.push(shoot(studio, shot)); await new Promise(done => setTimeout(done)); }
    return made;
  });

  // people: mỗi phần tử là một hàm trả về một người (player.js: cast), để trang của người sau chỉ tải khi tới lượt. told(câu): đang làm tới
  // đâu. Mỗi người có điều để vẽ được một tờ, nằm ở cuối trang và chỉ hiện khi in. Trả về số tờ.
  root.StrokeTake = async function (kit, people, told, sending = false) {
    const {data} = kit, many = people.length > 1;
    let count = 0;
    document.querySelectorAll('.take').forEach(old => old.remove());
    await open(kit, told, async (studio, frame) => {
      for (const [at, find] of people.entries()) {
        if (many) told(`Đang vẽ tờ ${at + 1} trên ${people.length}`);
        const who = await find();
        if (!who || !who.own.length) continue;
        if (who.wall) {
          const shots = WALL.map(([scene, disease, at, crop]) => ({scene, disease, at, crop})); frame(SIZE.wall); studio.resize();
          for (const [n, shot] of shots.entries()) { told(`Đang vẽ hình ${n + 1} trên ${shots.length}`); shot.src = shoot(studio, shot, data.leave); await new Promise(done => setTimeout(done)); }
          await wall(shots); count += 1; continue;
        }
        const plan = board(who.film, who.own, data.stories), shots = [...plan.now, plan.stop, ...plan.road];
        studio.wear(who.look); if (who.own.length > 1) studio.together(who.own);
        frame(SIZE.big); studio.resize();
        for (const [n, shot] of shots.entries()) {
          if (!many) told(`Đang vẽ hình ${n + 1} trên ${shots.length}`);
          if (shot === plan.road[0]) { frame(SIZE.small); studio.resize(); }
          shot.src = shoot(studio, {disease: who.key, ...shot}, shot.leave || data.leave); await new Promise(done => setTimeout(done));
        }
        if (sending) await show(await picture(who, plan)); else await sheet(who, plan); count += 1;
      }
    });
    return count;
  };
  Object.assign(root.StrokeTake, {board, draw, WALL});
})(window);
