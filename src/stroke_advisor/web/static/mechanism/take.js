// Tờ mang về: một trang A4 có hình 3D của chính người xem, cho ai không dùng điện thoại. Câu chữ lấy nguyên từ phim và từ trang của họ, nên
// không có câu y khoa nào mà phiếu duyệt của bác sĩ chưa hỏi. Mã này chỉ nạp khi có người bấm in (player.js).
(function (root) {
  'use strict';
  const safe = text => String(text).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const MOST = 3, RATIO = 2.6, SIZE = {big: [380, 272], small: [290, 208]};         // khung nhỏ như điện thoại, để chữ trên hình in ra vẫn đọc được
  // Mỗi hình một nhãn, thường là nhãn đầu của cảnh. Ở đây ghi cảnh nào nên lấy nhãn khác; null: hình tự nói đủ.
  const POINT = {high_cholesterol: /^Mỡ xấu/, kidney_disease: /^Muối/, 'xo-vua': /^Mảng xơ vữa/, 'thieu-mau': null, 'yeu-liet': /^Tay phải/, 'tieu-nhi': /^Cục máu đông/, 'buong-tim': /^Cục máu đông/};

  // Có nhiều điều thì phim chung đi theo mảng xơ vữa ở mạch cổ. Hai bệnh này đẩy cục máu đông thẳng từ tim, nên lấy hình và câu ở đoạn máu đọng trong
  // tim: tờ giấy phải nói được vì sao chính bệnh đó dẫn tới đột quỵ. Số là thứ tự các đoạn lấy câu, đoạn cuối cho hình.
  const FROM_HEART = {atrial_fibrillation: [1], heart_attack: [0, 1]};

  // film: phim của người này; own: các điều họ có, mạnh trước yếu sau. Mỗi điều một hình; mỗi chặng chung một hình, một câu; rồi tới cách chặn.
  function board(film, own, stories) {
    const rest = film.beats.slice(1), stop = rest.pop(), last = it => it.scenes.filter(name => name !== 'mau-dung').pop();          // cảnh nhìn gần đứng cuối đoạn thì lấy cảnh trước nó: trên giấy cần thấy cục máu nằm trong tim
    const told = key => { const {beats} = stories[key], take = own.length > 1 && FROM_HEART[key] || [0]; return {scene: beats[take[take.length - 1]].scenes[0], say: take.map(i => beats[i].say).join(' ')}; };
    return {now: own.slice(0, MOST).map(({key, text}) => ({...told(key), disease: key, title: text})), more: own.slice(MOST).map(({text}) => text),
      road: rest.flatMap(it => last(it) === 'yeu-liet' ? [{scene: it.scenes[0], title: it.title, say: it.say}, {scene: last(it), title: 'Cơ thể', say: it.then}] : [{scene: last(it), title: it.title, say: it.say}]),
      stop: {scene: stop.scenes[0], title: stop.title, say: stop.say, pair: stop.pair}};
  }

  // Khung cuối của một cảnh, nhãn vẽ luôn vào ảnh. Nhãn không nhắc tới màu, vì tờ này hay được in đen trắng.
  function shoot(studio, {scene, disease, pair}, leave) {
    const {width, height} = studio, paper = document.createElement('canvas'), ink = paper.getContext('2d');
    paper.width = width * RATIO; paper.height = height * RATIO;
    studio.go(scene, disease, true);
    const t = studio.seconds(), wish = POINT[scene], seen = studio.step.labels.filter(([, , , , from = 1.1, until = Infinity]) => t >= from && t < until);
    studio.setLabels(pair || wish === null ? [] : [wish && seen.find(([text]) => wish.test(text)) || seen[0]].filter(Boolean).map(([text, ...rest]) => [text.replace(/ trong thành mạch$/, '').replace(/^Vệt vàng: s/, 'S'), ...rest]));
    studio.advance(0); studio.render();
    const back = ink.createRadialGradient(paper.width / 2, paper.height * .42, 0, paper.width / 2, paper.height * .42, paper.width * .62);
    back.addColorStop(0, '#15434d'); back.addColorStop(.68, '#0b252d'); back.addColorStop(1, '#081a20');
    ink.fillStyle = back; ink.fillRect(0, 0, paper.width, paper.height); ink.drawImage(studio.canvas, 0, 0, paper.width, paper.height);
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
    const text = (el, selector) => ((el && el.querySelector(selector)) || {textContent: ''}).textContent.trim(), signs = page.querySelector('.signs'), wait = page.querySelector('.wait ul');
    const item = (title, what, careful) => `<li><b>${safe(title)}</b><span>${safe(what)}</span>${careful ? `<em>${safe(careful)}</em>` : ''}</li>`, [invited, how] = text(page, '.invited').split(/(?<=\.) /);
    const tasks = [...invited ? [item(invited.slice(0, -1), how)] : [], ...[...page.querySelectorAll('.tasks > li:not(.is-done)')].slice(0, 3).map(li => item(text(li, 'b'), text(li, 'span'), text(li, 'em')))].join('');
    const paper = document.createElement('div');
    paper.className = 'take is-measured';
    paper.innerHTML = `<header><h1>Vì sao bạn dễ bị đột quỵ</h1><p>${safe(text(page, '.mine__who'))}<br>In ngày ${new Date().toLocaleDateString('vi-VN')}</p></header>
      <h2>Bạn đang có${own.length > 1 ? ` ${own.length} điều` : ''}</h2><ol class="take__row is-${now.length}">${now.map(card).join('')}</ol>${more.length ? `<p class="take__more">Và: ${safe(more.join(', '))}.</p>` : ''}
      <h2>Nếu để yên</h2><ol class="take__row take__road">${road.map(card).join('')}</ol>
      <div class="take__act"><div><h2>${safe(stop.title)}</h2><img src="${stop.src}" alt=""><p>${safe(stop.say)}</p></div>${tasks ? `<div><h2>Bắt đầu từ một điều</h2><ul>${tasks}</ul><p>Đừng tự thêm, đổi hay ngưng thuốc.</p></div>` : ''}</div>
      ${signs ? `<div class="take__call"><h2>${safe(text(signs.closest('section'), 'h2'))}</h2><ul class="signs">${signs.innerHTML}</ul>${wait ? `<ul class="take__wait">${wait.innerHTML}</ul>` : ''}</div>` : ''}
      <footer>Tờ này giúp bạn hiểu bệnh của mình. Nó không phải chẩn đoán, và hình 3D không phải ảnh chụp cơ thể bạn.</footer>`;
    document.body.append(paper);
    await Promise.all([...paper.querySelectorAll('img')].map(img => img.decode().catch(() => {})));
    // Dài quá một trang: thu hình trước, rồi bớt việc ở cuối danh sách, rồi mới thu chữ. Không bao giờ bớt lời mời khám và phần gọi 115.
    const over = () => paper.offsetHeight > 274 / 25.4 * 96, list = paper.querySelector('.take__act ul'), cut = [];
    const trim = least => { while (list && list.children.length > least && over()) { const before = paper.offsetHeight, last = list.lastElementChild; last.remove(); if (paper.offsetHeight === before) { list.append(last); break; } cut.unshift(last); } };
    if (over()) paper.classList.add('is-snug');
    trim(2);
    if (over()) paper.classList.add('is-tight');
    trim(1);
    for (const last of cut) { list.append(last); if (over()) { last.remove(); break; } }          // thu chữ xong mà còn chỗ thì trả lại việc đã bớt
    paper.classList.remove('is-measured');
  }

  // people: mỗi phần tử là một hàm trả về một người (player.js: cast), để trang của người sau chỉ tải khi tới lượt. told(câu): đang làm tới
  // đâu. Mỗi người có điều để vẽ được một tờ, nằm ở cuối trang và chỉ hiện khi in. Trả về số tờ.
  root.StrokeTake = async function ({data, base, anatomy, Mechanism, THREE}, people, told) {
    if (!root.WebGLRenderingContext || !root.DecompressionStream) throw new Error('thiếu WebGL');
    const stage = document.createElement('div'), many = people.length > 1;
    let count = 0;
    stage.className = 'm3 take-studio'; stage.setAttribute('aria-hidden', 'true');
    stage.innerHTML = '<div class="m3__stage"><canvas></canvas><svg class="m3__lines"></svg><div class="m3__labels"></div></div>';
    document.querySelectorAll('.take').forEach(old => old.remove());
    told('Đang chuẩn bị hình…');
    const parts = await anatomy(base), frame = ([width, height]) => Object.assign(stage.firstChild.style, {width: `${width}px`, height: `${height}px`});
    frame(SIZE.big); document.body.append(stage);
    try {
      const studio = await Mechanism.open(stage, THREE(), parts, {ratio: RATIO});
      studio.u.uTime.value = 7.3; studio.beat = .1; studio.air = .3;               // giữa một nhịp tim, giữa một hơi thở
      for (const [at, find] of people.entries()) {
        if (many) told(`Đang vẽ tờ ${at + 1} trên ${people.length}`);
        const who = await find();
        if (!who || !who.own.length) continue;
        const plan = board(who.film, who.own, data.stories), shots = [...plan.now, plan.stop, ...plan.road];
        studio.wear(who.look); if (who.own.length > 1) studio.together(who.own);
        frame(SIZE.big); studio.resize();
        for (const [n, shot] of shots.entries()) {
          if (!many) told(`Đang vẽ hình ${n + 1} trên ${shots.length}`);
          if (shot === plan.road[0]) { frame(SIZE.small); studio.resize(); }
          shot.src = shoot(studio, {disease: who.key, ...shot}, data.leave); await new Promise(done => setTimeout(done));
        }
        await sheet(who, plan); count += 1;
      }
      studio.renderer.dispose(); studio.renderer.forceContextLoss();
    } finally { stage.remove(); }
    return count;
  };
  root.StrokeTake.board = board;
})(window);
