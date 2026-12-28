// Phiếu duyệt cho bác sĩ: mọi câu và hình bệnh nhân sẽ thấy, mỗi câu một lần, để đánh dấu "Đúng" hay "Cần sửa", rồi in ra hoặc chép kết quả
// gửi lại. Chữ lấy từ chính dữ liệu của phần 3D, hình chụp từ chính cảnh 3D, nên phiếu luôn khớp với trang của bệnh nhân.
(function (root) {
  'use strict';
  const safe = text => String(text).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const MANY = ['hypertension', 'high_cholesterol', 'smoking'];      // ba điều làm ví dụ cho phim gộp
  const VARIES = ['xo-vua', 'chan-lai'], SMALL = ['mach-nho', 'yeu-liet', 'mach-yen'], faceOf = (scene, key, it) => `${scene}|${VARIES.includes(scene) || key === 'lacunar' && SMALL.includes(scene) ? key : it.pair || ''}`;          // cảnh trông khác nhau theo từng bệnh; SMALL: chỉ khác khi tắc mạch nhỏ
  const SIZE = {width: 600, height: 400, ratio: 1.6}, BADGE = 17, EDGE = 24;      // EDGE: bản in cắt bớt mép trên và mép dưới của hình

  // data: dữ liệu của phần 3D (mechanism.stories_json); steps: việc cho tuần này theo từng thông tin của hồ sơ. Câu và hình nào đã nằm ở
  // thẻ trước thì thẻ sau không hỏi lại, nên thẻ đầu kể trọn con đường, các thẻ sau chỉ còn phần riêng.
  // call: những ô chỉ trang mới có của thẻ "Gọi 115", [đứng trước phim, đứng sau phim].
  function cards({stories, together, extra: films, of, asks, places, common}, steps, extra = [], call = [[], []]) {
    const said = new Set(), shown = new Set(), once = (set, key) => !set.has(key) && !!set.add(key);
    const told = (key, story, many = 1) => story.beats.flatMap(it => {
      const parts = it.then ? [[it.say, it.scenes.slice(0, -1)], [it.then, it.scenes.slice(-1)]] : [[it.say, it.scenes]];
      return parts.flatMap(([line, scenes], i) => {
        const say = line.replace('{n}', many), proof = i + 1 === parts.length ? it.proof : null;
        const fresh = scenes.filter(scene => !shown.has(faceOf(scene, key, it)));
        const units = say && once(said, say) ? [{where: it.title, say, note: !i && it.note && once(said, it.note) ? it.note : '', pair: it.pair || '', leave: it.leave, scenes: (fresh.length ? fresh : scenes).map(scene => [scene, key])}] : [];
        if (units.length) for (const scene of scenes) shown.add(faceOf(scene, key, it));
        return proof && once(said, proof.say) ? [...units, {where: {rescue: 'Cứu được bao nhiêu', passing: 'Bao nhiêu người', map: 'Bao nhiêu người', balance: it.pair ? 'Chữa rồi thì sao' : 'Bao nhiêu người', headache: it.pair ? 'Đi sớm được gì' : 'Bao nhiêu người', waking: it.pair || it.scenes[0] === 'chup-nao' ? 'Cứu được bao nhiêu' : 'Bao nhiêu người'}[key] || 'Chặn được bao nhiêu', say: proof.say, exact: proof.exact, scenes: [], stack: true}] : units;
      });
    });
    const weekly = key => Object.keys(of).filter(name => of[name] === key && steps[name] && once(said, steps[name].do)).map(name =>
      ({where: 'Việc cho tuần này', say: steps[name].do, note: steps[name].careful, sources: [{cite: steps[name].source, url: steps[name].url}], scenes: [], stack: true}));
    // Câu hỏi sau phim: đọc liền câu hỏi, câu đúng, các câu sai và lời nói lại
    const recall = Object.values(asks).map(([line, picks, right, why, , , exact, cite]) => ({where: 'Câu hỏi sau phim', say: `${line} ${(picks || places)[right]}.`, note: `${picks ? `Sai: ${picks.filter((_, n) => n !== right).join('; ')}. ` : ''}${why}`, exact, sources: common.filter(it => it.cite === cite), scenes: []}));
    const first = ['hypertension', 'bleeding', 'lacunar', 'intracranial'], order = [...first, ...Object.keys(stories).filter(key => !first.includes(key))];
    return [...order.map(key => ({key, title: stories[key].name, units: [...told(key, stories[key]), ...weekly(key)], sources: stories[key].sources})),
      {key: 'together', title: 'Khi có nhiều điều cùng lúc', units: told('together', together, MANY.length), sources: together.sources}, {key: 'recall', title: 'Hỏi lại sau phim', units: recall, sources: common.filter(({cite}) => /^Talevski/.test(cite))}, ...extra, {key: 'rescue', title: 'Gọi 115', units: [...call[0], ...told('rescue', films.rescue), ...call[1]], sources: films.rescue.sources}, {key: 'passing', title: 'Méo miệng rồi tự hết', units: told('passing', films.passing), sources: films.passing.sources},
      {key: 'map', title: films.map.name, units: told('map', films.map), sources: films.map.sources},
      {key: 'waking', title: 'Ngủ dậy mới thấy', units: told('waking', films.waking), sources: films.waking.sources},
      {key: 'balance', title: 'Đột ngột mất thăng bằng', units: told('balance', films.balance), sources: films.balance.sources},
      {key: 'headache', title: 'Đột ngột đau đầu dữ dội', units: told('headache', films.headache), sources: films.headache.sources}].filter(card => card.units.length);
  }
  // Câu mà sai thì có thể hại người: dấu hiệu gọi 115, thuốc đừng tự ngưng, ngưỡng huyết áp. Bác sĩ chỉ có mười phút thì đọc những câu này trước.
  const DANGER = /115|khám ngay|đi khám|bệnh viện ngay|ngưng|chụp phim|ít natri|aspirin|chống đông|huyết áp dưới|đột ngột/i;
  const vital = (card, unit) => !card.key || card.key === 'rescue' || DANGER.test(`${unit.say} ${unit.note || ''}`);          // thẻ "Gọi 115" và "Sổ huyết áp": tính cả thẻ
  // Dấu của bác sĩ đi theo câu chữ: câu đã sửa thì dấu cũ không còn tính cho câu mới.
  const idOf = unit => [unit.say, unit.note, unit.exact && `(${unit.exact})`].filter(Boolean).join(' ');

  function tally(list, marks) {
    const all = list.flatMap(card => card.units.map(unit => ({card, unit, mark: marks[idOf(unit)] || {}})));
    return {all, good: all.filter(({mark}) => mark.ok === true), fix: all.filter(({mark}) => mark.ok === false), left: all.filter(({mark}) => mark.ok === undefined)};
  }
  // Kết quả dạng chữ, để dán vào Zalo hay email.
  // Ứng dụng đọc lại được (doctor.py, hàm ``read``): đổi chữ ở đây thì sửa cả ở đó.
  function report(list, marks, {who = '', field = '', day = '', general = '', named = false} = {}, version = '', content = '') {
    const {all, good, fix, left} = tally(list, marks), line = ({card, unit}) => `${card.title}, ${unit.where}: "${idOf(unit)}"`, first = all.filter(it => vital(it.card, it.unit));
    return [`PHIẾU DUYỆT NỘI DUNG Y KHOA, Stroke Risk Explainer bản ${version}`, `Mã nội dung: ${content}`, `Người duyệt: ${who || '(chưa ghi tên)'}`,
      ...field ? [`Chuyên khoa, nơi làm việc: ${field}`] : [], ...day ? [`Ngày: ${day}`] : [], `Cho ghi tên trên trang của bệnh nhân: ${who && named ? 'có' : 'không'}`,
      `Đúng: ${good.length} câu. Cần sửa: ${fix.length} câu. Chưa xem: ${left.length} câu.`,
      `Riêng ${first.length} câu mà sai thì nguy hiểm: đã xem ${first.filter(({mark}) => mark.ok !== undefined).length} câu.`,
      ...fix.length ? ['', 'CẦN SỬA', ...fix.map((it, i) => `${i + 1}. ${line(it)}\n   Nên sửa: ${it.mark.fix || '(chưa ghi)'}`)] : [],
      ...general ? ['', 'Ý KIẾN CHUNG', general] : [],
      ...left.length && good.length + fix.length ? ['', 'CHƯA XEM', ...list.map(card => [card.title, left.filter(it => it.card === card).length]).filter(([, count]) => count).map(([title, count]) => `- ${title}: ${count} câu`)] : []].join('\n');
  }

  // Đánh số chỗ được chỉ: số nằm cạnh chấm, đẩy nhau ra cho khỏi chồng.
  function badges(points, roof = 0) {
    const list = points.map(({x, y, side}) => ({x: x + (side === 'l' ? -46 : 46), y: y - 14}));
    for (let round = 0; round < 80; round++) {
      list.forEach((a, i) => list.forEach((b, j) => {
        const dx = a.x - b.x, dy = a.y - b.y || (i - j) * .01, gap = Math.hypot(dx, dy), short = BADGE * 2 + 8 - gap;
        if (i !== j && short > 0) { a.x += dx / (gap || 1) * short * .3; a.y += dy / (gap || 1) * short * .5; }
      }));
      for (const a of list) { a.x = Math.min(SIZE.width - BADGE - 4, Math.max(BADGE + 4, a.x)); a.y = Math.min(SIZE.height - BADGE - EDGE, Math.max(BADGE + EDGE + roof, a.y)); }
    }
    return list;
  }

  const shot = ([scene, key], n) => `<figure class="rv-shot" data-scene="${scene}" data-disease="${key}" data-from="${n}"><div class="rv-shot__wait"></div></figure>`;
  const from = list => list.length ? `<p class="rv-from">Nguồn: ${list.map(({cite, url}) => `<a href="${safe(url)}" target="_blank" rel="noopener noreferrer">${safe(cite)}</a>`).join('; ')}</p>` : '';
  function tile(unit, n, urgent) {
    const {where, say, note, exact, scenes, sources = [], icon} = unit;
    return `<div class="rv-tile${scenes.length ? '' : ' is-text'}${urgent ? ' is-vital' : ''}" data-unit="${n}">
      ${scenes.length ? `<div class="rv-shots">${scenes.map(shot).join('')}</div>` : icon ? `<div class="rv-icons">${icon}</div>` : ''}
      <div class="rv-words"><h3>${safe(where)}</h3><p class="rv-say">${safe(say)}</p>${note ? `<p class="rv-note">${safe(note)}</p>` : ''}${exact ? `<p class="rv-exact">${safe(exact)}</p>` : ''}
      ${from(sources)}
      <ol class="rv-names" hidden></ol></div>
      <fieldset class="rv-mark"><legend>Câu ${n + 1}</legend>
        <label><input type="radio" name="cau-${n}" value="dung"><span>Đúng</span></label><label><input type="radio" name="cau-${n}" value="sua"><span>Cần sửa</span></label>
        <textarea rows="2" aria-label="Câu ${n + 1} nên sửa thế nào" placeholder="Nên sửa thế nào?" hidden></textarea></fieldset></div>`;
  }
  // Các ô của một thẻ: mỗi hình một cột, phần chỉ có chữ (con số, việc cho tuần này) chồng lên nhau ở cột cuối.
  function row(card, n) {
    const columns = [], {units} = card, urgent = i => vital(card, units[i]);
    units.forEach((unit, i) => { const last = columns[columns.length - 1]; if (unit.stack && last && last.stack) last.push(i); else columns.push(Object.assign([i], {stack: unit.stack})); });
    const wide = columns.map(([i]) => Math.max(1, units[i].scenes.length)), all = wide.reduce((sum, one) => sum + one, 0), tail = all === 5 && columns[columns.length - 1].stack;
    return `<ol class="rv-tiles${all > 5 ? ' is-long' : tail ? ' has-tail' : ''}" style="--n:${Math.max(4, all > 5 ? Math.ceil(all / 2) : all)}">${columns.map((ids, k) => `<li class="${wide[k] > 1 ? 'is-wide ' : ''}${ids.some(urgent) ? 'has-vital' : ''}">${ids.map(i => tile(units[i], n + i, urgent(i))).join('')}</li>`).join('')}</ol>`;
  }

  const KEY = 'phieu-duyet', today = () => new Date().toLocaleDateString('vi-VN');
  const saved = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (error) { return {}; } };

  // box: chỗ trống của phiếu trong trang; tools: phần 3D đã gắn vào trang (player.js), để lấy dữ liệu và nạp hình giải phẫu; more: thẻ chỉ có
  // chữ do trang thêm vào, như sổ huyết áp (pressure.js).
  function mount(box, {data, base, anatomy, clock, Mechanism, THREE}, steps, more = []) {
    // Thẻ "Gọi 115": bốn dấu hiệu, phim, rồi những câu chỉ có chữ. Bốn dấu hiệu là một ô, ba dòng cho lúc chờ xe là một ô: đọc liền một mạch như bệnh nhân.
    const signs = [...document.querySelectorAll('.signs li')], worst = document.querySelector('.signs__more b'), of = (li, part) => li.querySelector(part).textContent;
    const list = cards(data, steps, more, [[{where: 'Bốn dấu hiệu', say: signs.map(li => `${of(li, 'b')}: ${of(li, 'span').toLowerCase()}.`).join(' ') + (worst ? ` ${worst.textContent}` : ''), icon: signs.map(li => li.querySelector('svg').outerHTML).join(''), scenes: []}],
      [{where: document.querySelector('.wait h3').textContent, say: [...document.querySelectorAll('.wait li')].map(li => li.textContent).join(' '), scenes: [], stack: true},
        {where: 'Thanh thời gian ở cảnh não', say: clock(300), scenes: [], stack: true}]]);
    const units = list.flatMap(card => card.units), old = saved(), marks = old.marks || {}, begun = !!Object.keys(marks).length || !!(old.person && old.person.who), person = {who: '', field: '', general: '', named: false, ...old.person, day: begun ? today() : ''}, {version, content} = box.dataset;
    const urgent = list.flatMap(card => card.units.filter(unit => vital(card, unit))), pictures = units.reduce((sum, unit) => sum + unit.scenes.length, 0);
    let n = 0, making = null, drawn = false, brief = person.brief ?? !begun;            // người đang duyệt dở từ bản trước thì mở tiếp cả phiếu
    box.innerHTML = `<p class="mine__staff"><span>Phiếu dành cho bác sĩ</span><a href="#tieu-chi">Quay lại</a></p>
      <div class="wrap rv-top"><h1 tabindex="-1">Nhờ bác sĩ đọc và sửa giúp.</h1>
      <p class="one">Đây là những câu và hình bệnh nhân sẽ thấy. Mỗi câu, xin đánh dấu đúng hay cần sửa.</p>
      <div class="rv-size" role="group" aria-label="Đọc bao nhiêu"><button type="button" data-size="brief"><b>Có 10 phút</b>${urgent.length} câu mà sai thì nguy hiểm</button><button type="button" data-size="full"><b>Cả phiếu</b>${units.length} câu, ${pictures} hình</button></div>
      <form class="rv-who" autocomplete="off"><label>Họ tên<input name="who" maxlength="80"></label><label>Chuyên khoa, nơi làm việc<input name="field" maxlength="120"></label><label>Ngày<input name="day" maxlength="20"></label><label class="rv-named"><input type="checkbox" name="named"><span>Cho ghi tên tôi trên trang của bệnh nhân</span></label></form></div>
      <div class="wrap rv-cards">${list.map((card, i) => `<article class="rv-card${['', ' has-vital', ' has-vital is-tall'][Math.min(2, Math.ceil(card.units.filter(unit => vital(card, unit)).length / 4))]}" data-card="${i}"><header><h2>${safe(card.title)}</h2>${stories(card)}<button type="button" class="rv-all">Cả phần này đúng</button>${from(card.sources)}</header>
        ${row(card, (n += card.units.length) - card.units.length)}</article>`).join('')}
        <div class="rv-more"><label>Ý kiến chung, điều còn thiếu<textarea rows="4" data-general></textarea></label><p>Mô hình không biết rung nhĩ, vì dữ liệu nó học không hỏi. Phần mềm hỏi riêng, và mời người có rung nhĩ trước.</p><p class="rv-sign">Chữ ký</p></div>
        <p class="rv-end">Stroke Risk Explainer, bản ${safe(version)}. Hình dựng từ mô hình giải phẫu Z-Anatomy, là khung cuối của mỗi cảnh; bệnh nhân thấy hình chuyển động.</p></div>
      <div class="rv-bar"><div class="wrap"><p role="status"></p><button type="button" class="btn btn--line" data-do="copy">Chép kết quả</button><button type="button" class="btn btn--hot" data-do="print">In phiếu</button></div>
        <div class="wrap rv-out" hidden><label>Kết quả<textarea rows="8" readonly></textarea></label></div></div>`;
    // Mở trang của bệnh nhân với đúng phim của thẻ này; data-own là các bệnh có trong phim.
    function stories({key}) { return key && key !== 'recall' ? `<button type="button" class="rv-film" data-show="${key}" data-own="${key === 'together' ? MANY.join(' ') : /^(rescue|map|passing|waking|balance|headache)$/.test(key) ? 'hypertension' : key}">Xem phim 3D</button>` : ''; }
    const $ = selector => box.querySelector(selector), form = $('.rv-who'), told = $('.rv-bar p'), out = $('.rv-out');
    for (const name of ['who', 'field', 'day']) form.elements[name].value = person[name];
    form.elements.named.checked = person.named;
    $('[data-general]').value = person.general;

    let dated = begun;                                 // ngày chỉ điền khi bác sĩ bắt đầu ghi: phiếu in ra giấy thì để trống cho họ viết
    const keep = () => { if (!dated) { dated = true; form.elements.day.value = person.day = today(); } try { localStorage.setItem(KEY, JSON.stringify({marks, person: {who: person.who, field: person.field, general: person.general, named: person.named, brief}})); } catch (error) { /* trình duyệt chặn lưu: phiếu vẫn dùng được tới khi đóng trang */ } };
    function show(message = '') {
      const {all, good, fix, left} = tally(list, marks), read = unit => (marks[idOf(unit)] || {}).ok !== undefined, seen = list.map(card => card.units.filter(unit => !brief || vital(card, unit)).every(read)), rest = seen.filter(done => !done).length;
      const wrong = fix.length ? `, <b>${fix.length}</b> câu cần sửa` : '', wait = urgent.filter(unit => !read(unit)).length;
      told.innerHTML = message ? safe(message) : brief ? wait ? `Còn <b>${wait}</b> trên ${urgent.length} câu${wrong}` : `Đã xem đủ ${urgent.length} câu${wrong}. Còn giờ thì bấm Cả phiếu.`
        : !rest ? `Đã xem đủ ${list.length} phần${wrong}` : left.length === all.length ? `<b>${list.length}</b> phần cần xem` : `Còn <b>${rest}</b> trên ${list.length} phần${wrong}`;
      box.style.setProperty('--done', brief ? 1 - wait / urgent.length : (good.length + fix.length) / all.length);
      box.querySelectorAll('.rv-card').forEach(card => card.classList.toggle('is-done', seen[card.dataset.card]));
    }
    // Đưa dấu đã có lên một câu.
    function draw(el) {
      const mark = marks[idOf(units[el.dataset.unit])] || {}, note = el.querySelector('textarea');
      el.querySelector('[value=dung]').checked = mark.ok === true; el.querySelector('[value=sua]').checked = mark.ok === false;
      note.hidden = mark.ok !== false; note.value = mark.fix || ''; el.classList.toggle('is-fix', mark.ok === false); el.classList.toggle('is-ok', mark.ok === true);
    }
    box.querySelectorAll('[data-unit]').forEach(draw);
    // Bản mười phút chỉ có chữ, nên chưa phải vẽ hình nào: mở là đọc được ngay, kể cả trên điện thoại.
    function resize(size) {
      brief = size; box.classList.toggle('is-brief', brief);
      box.querySelectorAll('[data-size]').forEach(button => button.setAttribute('aria-pressed', String((button.dataset.size === 'brief') === brief)));
      if (!brief && !drawn) { drawn = true; making = film(); }
      show();
    }

    form.addEventListener('submit', event => event.preventDefault());
    form.addEventListener('input', event => { person[event.target.name] = event.target.type === 'checkbox' ? event.target.checked : event.target.value.trim(); dated = dated || event.target.name === 'day'; keep(); });
    box.addEventListener('change', event => {
      const el = event.target.closest('[data-unit]');
      if (!el || event.target.type !== 'radio') return;
      const id = idOf(units[el.dataset.unit]);
      marks[id] = {...marks[id], ok: event.target.value === 'dung'};
      draw(el); show(); keep();
      if (event.target.value === 'sua') el.querySelector('textarea').focus();
    });
    box.addEventListener('input', event => {
      if (event.target.matches('[data-general]')) { person.general = event.target.value.trim(); keep(); }
      const el = event.target.closest('[data-unit]');
      if (el && event.target.localName === 'textarea') { marks[idOf(units[el.dataset.unit])].fix = event.target.value.trim(); keep(); }
    });
    box.addEventListener('click', async event => {
      const all = event.target.closest('.rv-all'), act = event.target.closest('[data-do]'), size = event.target.closest('[data-size]');
      if (size) { resize(size.dataset.size === 'brief'); keep(); }
      else if (all) {
        const card = all.closest('.rv-card');
        const part = list[card.dataset.card];                                            // câu đang ẩn thì không tính; câu đã đánh dấu cần sửa thì giữ nguyên
        for (const unit of part.units) if ((!brief || vital(part, unit)) && (marks[idOf(unit)] || {}).ok === undefined) marks[idOf(unit)] = {...marks[idOf(unit)], ok: true};
        card.querySelectorAll('[data-unit]').forEach(draw); show(); keep();
      } else if (act && act.dataset.do === 'print') {
        if (making) { show('Đang vẽ nốt hình, xong sẽ in.'); await making; }
        let opened = root.top === root;                                                // nằm trong khung của trang khác thì trình duyệt có thể chặn in mà không báo gì
        const seen = () => { opened = true; };
        show(); root.addEventListener('beforeprint', seen); root.print(); root.removeEventListener('beforeprint', seen);
        if (!opened) show('Ở đây không in được. Đánh dấu trên màn hình rồi bấm Chép kết quả.');
      } else if (act) {
        const words = report(list, marks, person, version, content), area = out.querySelector('textarea');
        const done = await (navigator.clipboard ? navigator.clipboard.writeText(words).then(() => true, () => false) : Promise.resolve(false));
        area.value = words; out.hidden = done;
        if (!done) { area.focus(); area.select(); }
        show(done ? 'Đã chép. Dán vào Zalo hoặc email để gửi lại.' : 'Hãy chép phần chữ bên dưới rồi gửi lại.');
      }
    });

    // Chụp lần lượt mọi cảnh bằng một sân khấu riêng nằm ngoài màn hình; xong thì trả lại bộ nhớ của card đồ hoạ.
    const named = new Set();
    async function film() {
      const stage = document.createElement('div');
      try {
        if (!root.WebGLRenderingContext) throw new Error('thiếu WebGL');
        const parts = await anatomy(base);
        stage.className = 'm3 rv-studio'; stage.setAttribute('aria-hidden', 'true');
        stage.innerHTML = '<div class="m3__stage"><canvas></canvas><svg class="m3__lines"></svg><div class="m3__labels"></div></div>';
        document.body.append(stage);
        const studio = await Mechanism.open(stage, THREE(), parts, {ratio: SIZE.ratio}), paper = document.createElement('canvas'), ink = paper.getContext('2d');
        paper.width = SIZE.width * SIZE.ratio; paper.height = SIZE.height * SIZE.ratio;
        studio.together(MANY.map(key => ({key, organ: data.stories[key].organ, text: data.stories[key].name})));
        studio.u.uTime.value = 7.3; studio.beat = .1; studio.air = .3;                 // giữa một nhịp tim, giữa một hơi thở
        const back = ink.createRadialGradient(paper.width / 2, paper.height * .42, 0, paper.width / 2, paper.height * .42, paper.width * .62);
        back.addColorStop(0, '#15434d'); back.addColorStop(.68, '#0b252d'); back.addColorStop(1, '#081a20');
        for (const el of box.querySelectorAll('[data-scene]')) {
          studio.go(el.dataset.scene, el.dataset.disease, true); studio.advance(0); studio.render();
          ink.fillStyle = back; ink.fillRect(0, 0, paper.width, paper.height); ink.drawImage(studio.canvas, 0, 0, paper.width, paper.height);
          develop(el, paper.toDataURL('image/jpeg', .86), studio);
          await new Promise(done => setTimeout(done));
        }
        studio.renderer.dispose(); studio.renderer.forceContextLoss();
      } catch (error) {
        box.classList.add('is-flat'); show('Trình duyệt này chưa chạy được hình 3D; phần chữ vẫn duyệt được.');
      }
      stage.remove(); making = null;
    }
    // Đặt hình vào ô, đánh số từng chỗ được chỉ, và ghi tên của từng số ở dưới. Tên đã ghi ở hình trước thì không ghi lại.
    function develop(el, src, studio) {
      const unit = el.closest('[data-unit]'), names = unit.querySelector('.rv-names'), pair = units[unit.dataset.unit].pair, from = names.children.length;
      const labels = studio.labels.filter(label => label.seen(studio.seconds())).map(({el: tag, x, y, side}) => ({x, y, side, text: tag.firstChild.textContent, pro: tag.children.length ? tag.lastChild.textContent : ''}))
        .filter(({text}) => !named.has(text) && named.add(text));
      const spots = badges(labels, studio.left ? 40 : 0);
      el.innerHTML = `<img src="${src}" width="${SIZE.width}" height="${SIZE.height}" alt="Hình 3D: ${safe(labels.map(({text}) => text).join(', ') || units[unit.dataset.unit].say)}">
        <svg viewBox="0 0 ${SIZE.width} ${SIZE.height}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">${studio.left ? `<path class="rv-split" d="M${SIZE.width / 2} 0V${SIZE.height}"/>` : ''}${labels.map(({x, y}, i) => {
          const {x: bx, y: by} = spots[i];
          return `<path d="M${bx.toFixed(1)} ${by.toFixed(1)}L${x.toFixed(1)} ${y.toFixed(1)}"/><circle class="rv-dot" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5"/><circle cx="${bx.toFixed(1)}" cy="${by.toFixed(1)}" r="${BADGE}"/><text x="${bx.toFixed(1)}" y="${(by + 7.5).toFixed(1)}">${from + i + 1}</text>`;
        }).join('')}</svg>${studio.left && pair ? `<figcaption><span>${safe(units[unit.dataset.unit].leave || data.leave)}</span><span>${safe(pair)}</span></figcaption>` : ''}`;
      names.insertAdjacentHTML('beforeend', labels.map(({text, pro}) => `<li>${safe(text)}${pro ? ` <i lang="en">${safe(pro)}</i>` : ''}</li>`).join(''));
      names.hidden = !names.children.length;
    }
    resize(brief);
    return {list, ready: making};
  }

  root.StrokeReview = {cards, report, tally, idOf, vital, badges, mount};
})(typeof window === 'undefined' ? globalThis : window);
