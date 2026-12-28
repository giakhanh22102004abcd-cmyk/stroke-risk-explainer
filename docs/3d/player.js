// Phần 3D "Bệnh này dẫn tới đột quỵ thế nào": nút bấm, lời kể và thứ tự cảnh. Chữ do mechanism.py viết sẵn trong khối
// .m3__data; cảnh do mechanism.js dựng. Máy không chạy được 3D thì vẫn bấm từng bệnh và đọc được từng đoạn.
(function (root) {
  'use strict';
  const {unpack, clamp, heartline} = root.StrokeMechanismParts, {Mechanism, still} = root.StrokeMechanism;
  const load = src => new Promise((done, fail) => {
    const css = src.endsWith('.css'), el = document.createElement(css ? 'link' : 'script');
    if (css) { el.rel = 'stylesheet'; el.href = src; } else el.src = src;
    el.onload = done; el.onerror = () => fail(new Error(src));
    document.head.append(el);
  });
  const vi = value => Math.round(value).toLocaleString('vi-VN');
  const safe = text => String(text).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));

  // Nạp thư viện và lưới giải phẫu (một lần), rồi mở nén; mỗi khung hình 3D cần một bản lưới riêng vì khi dựng nó nắn lại lưới.
  async function anatomy(base) {
    await Promise.all([['THREE', 'three.slim.min.js'], ['STROKE_ANATOMY', 'anatomy.js'], ['STROKE_BODY', 'body.js']].map(([name, file]) => root[name] || load(base + file)));
    const [head, trunk] = await Promise.all([unpack(root.STROKE_ANATOMY), unpack(root.STROKE_BODY)]);
    return {groups: {...head.groups, ...trunk.groups}, lines: {...head.lines, ...trunk.lines}, stop: head.stop};
  }

  const span = minutes => { const h = Math.floor(minutes / 60), m = Math.round(minutes % 60 / 5) * 5; return `${h ? `${h} giờ ` : ''}${m || !h ? `${m} phút` : ''}`.trim(); };
  const clockText = minutes => minutes < 1 ? 'Vừa tắc mạch.' : `Sau ${span(minutes)}: mất khoảng ${vi(Math.round(minutes * 1.9 / 10) * 10)} triệu tế bào não${minutes > 270 ? '. Quá 4,5 giờ, thuốc tan máu đông thường không còn dùng được.' : '.'}`;

  // Đọc khối .m3__data. Đoạn phim có ở nhiều câu chuyện chỉ được ghi một lần, trong `again`; chỗ khác ghi số thứ tự của nó. Nguồn ghi gọn: [tên bài, mã DOI, nội dung].
  function read(text) {
    const data = JSON.parse(text);
    for (const film of [...Object.values(data.stories), data.together, ...Object.values(data.extra)]) film.beats = film.beats.map(it => typeof it === 'number' ? data.again[it] : it);
    const whole = ([cite, url, what]) => ({cite, what, url: url.startsWith('10.') ? 'https://doi.org/' + url : url}); data.sources = Object.fromEntries(Object.entries(data.sources).map(([key, it]) => [key, whole(it)])); data.common = data.common.map(whole);
    return data;
  }

  // Phim gộp của người có từ hai điều trở lên: đoạn đầu đi qua từng điều của họ, các đoạn sau dùng chung. mine: [{key, organ, text}, ...]
  // mạnh trước yếu sau; {n} trong câu chữ là số điều. Ai đã từng đột quỵ thì đoạn chung không hợp ("chưa thấy khó chịu gì", con số đo trên người chưa
  // bị): lời ở mạch cổ, đoạn não, cách chặn và nguồn lấy từ câu chuyện của chính điều đó.
  const AGAIN = 'prior_stroke';
  function compose(mine, together, stories) {
    if (mine.length < 2) return null;
    const again = mine.some(({key}) => key === AGAIN) && stories[AGAIN], [, still, brain, stop] = again ? again.beats : [], [body, neck, clot, ...end] = together.beats;
    const beats = again ? [body, {...neck, say: still.say, note: still.note, then: ''}, clot, brain, stop] : [body, neck, clot, ...end], sources = again ? [...new Set([...together.sources, ...again.sources])] : together.sources;
    const counted = line => line.replace('{n}', mine.length);
    const all = mine.map(({key}) => stories[key].asks).join(' '), asks = ['co', 'goi', ...['thuoc', 'hut'].filter(it => all.includes(it)).slice(0, 1)].join(' ');
    return {...together, asks, sources, name: counted(together.name), beats: beats.map((it, i) => i ? {...it, say: counted(it.say)}
      : {...it, scenes: mine.map(({key}) => key), says: mine.map(({key}) => stories[key].beats[0].say), names: mine.map(({text}) => text)})};
  }

  // Bản ngắn: bỏ những cảnh nhìn gần (closer). Ở đoạn cuối, cảnh còn lại vốn có lời dặn riêng ("đừng tự ngưng thuốc") thì lời dặn ấy xuống dòng ghi chú chứ không mất.
  const shorter = (beats, closer) => beats.map((it, i) => { const scenes = it.scenes.filter(name => !closer.includes(name)); return it.says || !scenes.length ? it : {...it, scenes, note: it.note || i + 1 === beats.length && scenes.length < 2 && scenes[0] === it.scenes[it.scenes.length - 1] && it.then || ''}; });

  // Một người cho tờ mang về. list: [[khoá, phần góp vào con số], ...], mạnh trước yếu sau; look: vóc người; page: trang có tên, việc cần làm của họ.
  function cast(list, look, page, {stories, together}) {
    const own = list.filter(([key]) => stories[key] && !/^(bleeding|lacunar|intracranial)$/.test(key)).map(([key]) => ({key, organ: stories[key].organ, text: stories[key].name})), whole = compose(own, together, stories), [lead] = own;
    return {page, look, own, film: whole || lead && stories[lead.key], key: whole ? 'together' : lead && lead.key};
  }
  const kit = async base => { if (!root.StrokeTake) await Promise.all(['take.js', 'take.css'].map(name => load(base + name))); };
  // Vài hình 3D thành ảnh, cho trang gửi công ty (company.js). list: [{scene, disease}, ...]
  const shots = async (base, list, told) => { await kit(base); return root.StrokeTake.draw({base, anatomy, Mechanism, THREE: () => root.THREE}, list, told); };
  // Vẽ tờ mang về cho từng người rồi mở hộp in một lần (take.js, chỉ nạp khi cần). Bấm tiếp vào trang thì lần in sau lại là trang như thường.
  async function papers(base, data, people, told) {
    document.body.classList.remove('has-take', 'is-shown');                          // tờ lần trước còn hiện thì khung vẽ bị ẩn theo
    await kit(base);
    const count = await root.StrokeTake({data, base, anatomy, Mechanism, THREE: () => root.THREE}, people, told);
    if (count) {
      let open = false;
      root.addEventListener('beforeprint', () => { open = true; }, {once: true});
      document.body.classList.add('has-take');
      document.addEventListener('click', () => document.body.classList.remove('has-take', 'is-shown'), {capture: true, once: true});
      root.print();
      await new Promise(done => setTimeout(done, 1500));
      if (!open) { document.body.classList.add('is-shown'); root.scrollTo(0, 0); }               // trang nhúng không mở được hộp in: hiện tờ giấy ngay trên màn hình
    }
    return count;
  }

  // host: khối do mechanism.section_html (Python) dựng. Trả về {person(danh sách bệnh, tự chạy, vóc người), play(khoá bệnh), overview()}.
  function mount(host) {
    const $ = selector => host.querySelector(selector), $$ = selector => [...host.querySelectorAll(selector)];
    const data = read($('.m3__data').textContent), {stories} = data, base = host.dataset.assets;
    // Danh sách nguồn y khoa ở dưới hình: có người mở ra mới dựng, từ chính dữ liệu của phần 3D
    for (const list of document.querySelectorAll('[data-sources]')) list.parentElement.addEventListener('toggle', () => list.prepend(...[...Object.values(data.sources), ...data.common].map(({cite, url, what}) => { const row = document.createElement('li'), link = document.createElement('a'); link.href = url; link.textContent = cite; row.append(`${what}: `, link); return row; })), {once: true});
    for (const story of [...Object.values(stories), data.together, ...Object.values(data.extra)]) story.sources = story.sources.map(key => data.sources[key]);          // mỗi nguồn ghi một lần, dùng ở nhiều bệnh
    const film = $('.m3__film'), say = $('.m3__say'), tag = $('.m3__tag'), proof = $('.m3__proof'), after = $('.m3__next'), check = $('.m3__check'), box = $('.m3__ask'), time = $('.m3__time'), slider = time.querySelector('input'), clock = $('.m3__clock'), button = $('.m3__play'), go = $('.m3__go'), quick = $('.m3__quick'), source = $('.m3__source'), pair = $('.m3__pair'), todo = $('.m3__todo'), trace = $('.m3__ecg'), paper = trace.firstChild, ink = paper.getContext('2d');
    Object.assign(ink, {lineWidth: 3.2, lineJoin: 'round', strokeStyle: '#8ff0c0'}); trace.lastChild.textContent = data.trace;
    let scene = null, disease = null, beat = 0, part = 0, running = false, done = false, free = false, own = [], look = null, timer = 0, bars = [], spoken = '', whole = null, brief = false, told = [], quiz = null, paired = false, tried = new Set();

    // Máy yếu, máy không có 3D, hoặc người xem đã tắt chuyển động: không chạy phim, mỗi lần bấm nút là sang hình (hay câu) kế tiếp.
    const stepwise = () => still.matches || host.classList.contains('is-flat') || !!(scene && scene.calm);

    // Nghe: máy đọc lời kể. Chỉ dùng giọng tiếng Việt chạy ngay trên máy (localService), nên lời kể về bệnh của người xem không bị gửi đi đâu.
    const synth = root.speechSynthesis, listen = $('.m3__voice'), aloud = () => listen.getAttribute('aria-pressed') === 'true';
    let voice = null, reading = null;
    function findVoice() { voice = synth.getVoices().find(it => /^vi/i.test(it.lang) && it.localService) || null; listen.hidden = !voice; }
    function hush() { if (synth && reading) { reading = null; synth.cancel(); } }
    function speak() {
      hush();
      if (!voice || !aloud() || (disease && !running && !stepwise() && !quiz)) return;
      const words = new root.SpeechSynthesisUtterance([spoken, tag.hidden ? '' : tag.textContent, proof.hidden ? '' : proof.querySelector('p').textContent].join(' ').trim()
        .replace(/mmHg/g, 'mi li mét thủy ngân').replace(/mmol\/L/g, 'mi li mon trên lít').replace(/%/g, ' phần trăm'));
      Object.assign(words, {voice, lang: voice.lang, rate: .95});
      words.onend = words.onerror = () => { if (reading === words) reading = null; };
      reading = words; synth.speak(words);
    }
    if (synth) {
      findVoice();
      if (synth.addEventListener) synth.addEventListener('voiceschanged', findVoice);
      listen.addEventListener('click', () => { listen.setAttribute('aria-pressed', !aloud()); speak(); });
      root.addEventListener('pagehide', hush);
    }

    const tale = key => key === 'together' ? whole : data.extra[key] || stories[key], beatsOf = () => told, lineOf = (it, p) => it.says ? it.says[p] : p && p + 1 === it.scenes.length && it.then ? it.then : it.say;
    // it: {say, exact, dots}: chặn được bao nhiêu. 100 chấm cam là 100 ca đột quỵ; ca tránh được thì tắt dần, chỉ còn vòng xanh.
    // name: tên bệnh đang nói tới, chỉ có trong phim gộp.
    function text(line, note = '', it = null, name = '') {
      say.innerHTML = `${name ? `<b>${safe(name)}</b> ` : ''}${safe(line)}`; spoken = `${name ? `${name}. ` : ''}${line}`; tag.textContent = note; tag.hidden = !note; proof.hidden = !it;
      const [dots, words, exact] = proof.children, count = it && it.dots;
      dots.toggleAttribute('hidden', !count);
      dots.innerHTML = count ? Array.from({length: 100}, (_, i) => `<circle cx="${5 + i % 25 * 10}" cy="${5 + Math.floor(i / 25) * 10}" r="3.6"${i < count ? ` class="off" style="--i:${i}"` : ''}/>`).join('') : '';
      words.innerHTML = it ? safe(it.say).replace(count ? new RegExp(`\\b${count}\\b%?`) : /[\d,]+ mmHg(?=\.$)|thêm \d+ trong 100 người/, '<b>$&</b>') : ''; exact.textContent = it ? it.exact : '';
    }
    // Lời kể nằm đè lên phần dưới khung hình, nên báo cho cảnh biết nó cao bao nhiêu để căn giữa phần còn lại.
    function fit() { if (scene) scene.resize(film.offsetHeight - 26); }
    function mark() {
      const now = disease === 'together' && beatsOf()[beat].says ? beatsOf()[beat].scenes[part] : null;
      $$('[data-disease]').forEach(el => { el.setAttribute('aria-pressed', el.dataset.disease === disease); el.classList.toggle('is-now', el.dataset.disease === now); });
      bars.forEach((el, i) => { el.classList.toggle('is-on', i === beat); el.style.setProperty('--p', i < beat ? 1 : 0); el.firstChild.setAttribute('aria-current', i === beat ? 'step' : 'false'); });
      host.classList.toggle('is-running', running); host.classList.toggle('is-asking', !!quiz); host.classList.toggle('is-ahead', !!(quiz && quiz.ahead));
      button.setAttribute('aria-label', !disease ? 'Xem' : done ? 'Xem lại' : running ? 'Dừng' : 'Xem tiếp');
      go.hidden = !!disease || free || !!quiz; quick.hidden = go.hidden || !quick.textContent;
      // Phim gộp đi đường mảng xơ vữa ở cổ. Người đó còn đường khác (cục máu đông từ tim, mạch máu trong não bị vỡ) thì mời xem tiếp.
      const at = own.findIndex(([key]) => key === disease), rest = disease === 'together' ? own.filter(([key]) => key !== AGAIN && stories[key].beats[1].title !== 'Mạch cổ') : at < 0 ? [] : own.slice(at + 1), more = Object.keys(data.extra), next = !done ? null : rest.length ? rest[0][0] : more[more.indexOf(disease) + 1];          // sau cùng, cho mọi người: đột quỵ vẫn xảy ra thì làm gì, tự hết rồi thì sao
      const ready = done && !quiz && !data.extra[disease] && !tried.has(disease);          // hết phim: hỏi lại trước, rồi mới mời chọn việc
      check.hidden = !ready && (!quiz || quiz.open && !quiz.ahead); if (!check.hidden) check.textContent = quiz && quiz.ahead ? 'Bỏ qua, xem phim' : !quiz ? data.check[0].replace('{n}', questions().length) : quiz.at + 1 < questions().length ? 'Câu tiếp' : 'Xong';
      todo.hidden = !done || !!quiz || !duty(); todo.textContent = data.choose;
      after.hidden = !next || !!quiz || ready; if (next) { after.dataset.disease = next; after.textContent = `Tiếp theo: ${tale(next).name}`; }
    }

    // Phim dài bao lâu: cộng độ dài thật của từng cảnh, làm tròn tới nửa phút. Phần 3D chưa mở xong thì chưa biết.
    function lasts(key, beats = tale(key).beats) {
      const half = scene ? Math.max(2, Math.round(beats.flatMap(it => it.scenes).reduce((all, name) => all + scene.secondsOf(name, key), 0) / 30)) : 0;
      return half ? `khoảng ${half >> 1} phút${half % 2 ? ' rưỡi' : ''}` : '';
    }

    // Cả cơ thể; cơ quan có bệnh của người đang xem thì sáng lên, ghi tên bệnh ngay cạnh.
    function overview() {
      clearTimeout(timer);
      disease = null; beat = part = 0; running = done = free = brief = false; hide();
      $('.m3__beats').textContent = ''; bars = []; time.hidden = true; source.hidden = pair.hidden = true;
      const lead = first(), long = lasts(lead), less = lasts(lead, shorter(tale(lead).beats, data.closer));
      go.innerHTML = `${safe(whole ? `Xem ${whole.name}` : stories[lead].name)} <small>${long}</small>`; quick.innerHTML = less === long ? '' : `Bản ngắn <small>${less.replace('khoảng ', '')}</small>`;
      text(whole ? data.startMany : own.length ? data.startOne : data.start); mark(); fit(); speak();
      if (scene) { scene.paused = false; scene.overview(each()); }
    }

    const halves = it => { pair.hidden = !it.pair; pair.firstChild.textContent = it.leave || data.leave; pair.lastChild.textContent = it.pair || ''; };          // tên hai nửa khung

    // --- Hỏi lại sau phim. Không chấm điểm người bệnh: câu nào họ còn phân vân thì nơi khám biết để nói lại câu đó ---
    // quiz: {at: câu thứ mấy, open: đang chờ trả lời, marks: {khoá câu: đúng ngay từ lần đầu}, ahead: hỏi trước khi xem}
    const questions = () => quiz && quiz.ahead ? quiz.ahead.list : (tale(disease).asks || '').split(' '), hide = () => { quiz = null; box.hidden = true; }, form = () => document.querySelector('[data-recall]');
    // Nơi khám đang đo phim có giúp không (data-before): hỏi trước đúng những câu sẽ hỏi lại, trừ câu về phim, và không nói đúng sai.
    function ahead(key, b) {
      const paper = form(), list = paper && 'before' in paper.dataset && !quiz ? (tale(key).asks || 'goi').split(' ').filter(it => data.asks[it][1]) : [];
      if (paper) delete paper.dataset.before;
      if (list.length) { free = $('.m3__free').open = false; question(0, {key, list, then: () => play(key, b)}); }
      return list.length;
    }
    function keep(when) {
      const paper = form();
      if (paper) { paper.elements.cau.value = JSON.stringify(quiz.marks); paper.elements.luc.value = when; fetch(paper.action, {method: 'POST', body: new URLSearchParams(new FormData(paper))}).catch(() => {}); }          // chỉ trang riêng của bệnh nhân mới có chỗ gửi
    }
    function question(at, first = quiz && quiz.ahead) {
      quiz = {at, open: true, marks: quiz ? quiz.marks : {}, ahead: first};
      const [line, picks, , , view] = data.asks[questions()[at]], names = picks || data.places;
      text(line, at ? '' : first ? data.check[4] : form() ? data.check[1] : ''); spoken = [line, ...names].join('. ').replace('?.', '?'); time.hidden = true; pair.hidden = true;
      box.innerHTML = names.map((name, n) => `<button type="button" data-pick="${n}">${safe(name)}</button>`).join(''); box.classList.toggle('is-spots', !picks); box.hidden = false;
      if (scene) { scene.paused = false; if (!picks) scene.ask(names, answer); else if (view) scene.go(view, first ? first.key : disease); else scene.overview(each()); }
      mark(); fit(); speak();
    }
    function answer(n) {
      if (!quiz || !quiz.open) return;
      const key = questions()[quiz.at], [, , right, why, , back] = data.asks[key];
      quiz.open = false; quiz.marks[key] = Number(n === right);
      if (quiz.ahead) {
        if (quiz.at + 1 < questions().length) return question(quiz.at + 1);
        const {then} = quiz.ahead; keep('truoc'); paired = true; return then();
      }
      const beats = tale(disease).beats, [end] = shorter(beats, data.closer).slice(-1), view = back || end.scenes[end.scenes.length - 1];
      [...box.children].forEach((el, i) => { el.disabled = true; el.className = i === right ? 'is-good' : i === n ? 'is-bad' : ''; el.hidden = !el.className; });
      text(`${n === right ? 'Đúng rồi.' : 'Chưa đúng.'} ${why}`); halves([...beats, ...data.extra.rescue.beats].find(it => it.scenes.includes(view)));
      if (scene) scene.go(view, disease);
      mark(); fit(); speak(); check.focus({preventScroll: true});
    }
    function finish() {
      const left = Object.values(quiz.marks).filter(ok => !ok).length;
      keep(''); paired = false; tried.add(disease); hide(); text(left ? data.check[3].replace('{n}', left) : data.check[2]); mark(); fit(); speak();
    }

    function show(b, p) {
      beat = b; part = p; hide();
      const it = beatsOf()[b];
      done = stepwise() && b + 1 === beatsOf().length && p + 1 === it.scenes.length;
      text(lineOf(it, p), it.first && p && p + 1 === it.scenes.length ? '' : it.note, it.proof, it.names && it.names[p]); time.hidden = it.scenes[p] !== 'thieu-mau'; mark();
      if (done) bars[b].style.setProperty('--p', 1);
      halves(it);
      if (scene) { scene.paused = false; scene.go(it.scenes[p], disease); }
      centre(); fit(); if (!p || it.then || it.says) speak();
    }

    // Bấm ở đâu thì khung hình cũng phải nằm trọn trong màn hình, để thấy cả hình lẫn lời kể.
    function reveal() {
      const stage = $('.m3__stage'), box = stage.getBoundingClientRect();
      if (box.top < 0 || box.bottom > innerHeight) stage.scrollIntoView({block: box.height > innerHeight ? 'start' : 'nearest', behavior: still.matches ? 'auto' : 'smooth'});
    }

    function play(key, b = 0) {
      clearTimeout(timer);
      if (!tale(key) || ahead(key, b)) return;
      hide(); disease = key; done = free = false; running = !stepwise(); told = brief ? shorter(tale(key).beats, data.closer) : tale(key).beats;
      $('.m3__free').open = false;
      $('.m3__beats').innerHTML = beatsOf().map((it, i) => `<li><button type="button" data-beat="${i}">${safe(it.title)}</button></li>`).join('');
      bars = $$('.m3__beats li');
      source.innerHTML = 'Nguồn: ' + tale(key).sources.map(({cite, url}) => `<a href="${safe(url)}">${safe(cite)}</a>`).join('; ');
      source.hidden = false;
      show(b, 0);
    }
    // Điện thoại: các bệnh nằm trên một hàng cuộn ngang, đưa bệnh đang nói tới vào giữa để thấy trọn tên.
    function centre() {
      const row = $('.m3__own'), chip = row.querySelector('.is-now') || row.querySelector('[aria-pressed="true"]');
      if (chip && row.scrollWidth > row.clientWidth) row.scrollBy({left: chip.getBoundingClientRect().left - row.getBoundingClientRect().left - (row.clientWidth - chip.offsetWidth) / 2, behavior: still.matches ? 'auto' : 'smooth'});
    }

    function next() {
      const list = beatsOf();
      if (part + 1 < list[beat].scenes.length) show(beat, part + 1);
      else if (beat + 1 < list.length) show(beat + 1, 0);
      else { running = false; done = true; mark(); bars[beat].style.setProperty('--p', 1); fit(); if (paired && !data.extra[disease]) timer = setTimeout(() => { if (done && !quiz) question(0); }, 1800); }          // đang đo thì hỏi lại luôn
    }

    function frame(it) {
      if (it.step.key === 'thieu-mau' && it.minutes === null && it.shown !== undefined) { slider.value = it.shown; tell(it.shown); }
      const beating = !!(disease && it.step.ecg);
      if (trace.hidden === beating) trace.hidden = !beating;
      if (beating) heartline(ink, paper.width, paper.height, {beat: it.beat, rate: it.state.rate, wild: it.state.uneven, time: it.u.uTime.value});
      if (!disease || done) return;
      if (running && it.calm) { running = false; mark(); }
      const {scenes} = beatsOf()[beat], t = it.seconds(), long = it.secondsOf(scenes[part], disease), sum = list => list.reduce((all, key) => all + it.secondsOf(key, disease), 0);
      bars[beat].style.setProperty('--p', clamp((sum(scenes.slice(0, part)) + Math.min(t, long)) / sum(scenes)).toFixed(3));
      if (running && !it.jump && t >= long && !(reading && t < long + 15)) next();          // đang đọc dở thì chờ đọc hết câu
    }

    function tell(minutes) { clock.textContent = clockText(minutes); slider.setAttribute('aria-valuetext', span(minutes)); }

    const each = () => cast(own, look, null, data).own, prepare = () => scene.ready(own.length ? own.map(([key]) => key) : Object.keys(stories));

    // Bệnh của người đang xem: [[khoá, phần góp vào con số], ...], mạnh trước yếu sau. who: {female, bmi} để vẽ thân người giống họ.
    function person(list, auto = false, who = null) {
      own = list.filter(([key]) => stories[key]); look = who; tried.clear(); whole = compose(each(), data.together, stories);
      if (scene) { scene.wear(look); if (whole) scene.together(each()); prepare(); }
      const top = Math.max(0, ...own.map(([, weight]) => weight));
      $('.m3__own').innerHTML = (whole ? `<li class="m3__whole"><button type="button" data-disease="together" aria-pressed="false"><span>Xem ${safe(whole.name)}</span></button></li>` : '') + own.map(([key, weight]) => `<li><button type="button" data-disease="${key}" aria-pressed="false"><span>${safe(stories[key].name)}</span>${weight > 0 ? `<u style="--w:${(weight / top * 100).toFixed(1)}"></u>` : ''}</button></li>`).join('');
      $('.m3__mine').hidden = !own.length;
      $('.m3__more > summary').textContent = own.length ? 'Xem điều khác' : 'Bấm để xem';
      $('.m3__more').open = !own.length;
      overview();
      if (auto) reveal();
      if (auto && own.length && !still.matches) timer = setTimeout(() => play(first()), 3200);
    }

    // Phần "Bắt đầu từ một điều" của trang bệnh nhân, nếu trang này có và đang hiện: hết phim thì mời xuống chọn.
    const duty = () => [...document.querySelectorAll('[data-then]')].find(el => el.offsetParent);
    const first = () => whole ? 'together' : own.length ? own[0][0] : 'hypertension';
    const begin = (key, short = false) => { brief = short; play(key); reveal(); };
    host.addEventListener('click', event => {
      const pick = event.target.closest('[data-disease]'), step = event.target.closest('[data-beat]');
      if (pick) begin(pick.dataset.disease, brief && pick === after);          // "Tiếp theo" giữ nguyên bản ngắn hay bản đủ
      else if (step) { done = false; running = !stepwise(); show(Number(step.dataset.beat), 0); }
    });
    go.addEventListener('click', () => begin(first())); quick.addEventListener('click', () => begin(first(), true));
    document.addEventListener('click', event => { const link = event.target.closest('[data-film]'); if (link) begin(link.dataset.film); });
    check.addEventListener('click', () => { if (!quiz) question(0); else if (quiz.ahead) quiz.ahead.then(); else if (quiz.at + 1 < questions().length) question(quiz.at + 1); else finish(); });
    host.addEventListener('click', event => { const pick = event.target.closest('[data-pick]'); if (pick) answer(Number(pick.dataset.pick)); });
    todo.addEventListener('click', () => duty().scrollIntoView({behavior: still.matches ? 'auto' : 'smooth'}));
    button.addEventListener('click', () => {
      if (!disease) play(first());
      else if (done) play(disease);
      else if (stepwise()) next();
      else { running = !running; if (scene) { scene.paused = !running; scene.dirty = true; } mark(); if (running) speak(); else hush(); }
    });
    slider.addEventListener('input', () => { running = false; hush(); if (scene) { scene.paused = false; scene.minutes = Number(slider.value); scene.dirty = true; } tell(Number(slider.value)); mark(); });

    // Tự xem: bật tắt từng lớp, bấm vào một chỗ để xem tên
    const layers = () => {
      const on = Object.fromEntries($$('.m3__layers input').map(box => [box.value, box.checked ? 1 : 0])), inner = Object.fromEntries(['liver', 'pancreas', 'kidney', 'vein', 'belly'].map(name => [name, on.belly]));
      return {skin: on.skin * .75, skull: on.skull, cortex: on.cortex, stem: on.cortex, artery: on.artery, face: on.artery, heart: on.heart, lung: on.lung, airway: on.lung, ...inner};
    };
    $('.m3__free').addEventListener('toggle', event => {
      if (event.target.open) { overview(); free = true; mark(); text('Bật tắt từng lớp, bấm vào một chỗ để xem tên.'); fit(); if (scene) { scene.layers = layers(); scene.go('kham-pha'); } } else if (free) overview();
    });
    $$('.m3__layers input').forEach(input => input.addEventListener('change', () => { if (scene) { scene.layers = layers(); scene.setLabels([]); scene.from = {...scene.state}; scene.dirty = true; } }));
    const views = {in: () => scene.zoom(-.22), out: () => scene.zoom(.22), home: () => scene.home()};
    $$('[data-m3-view]').forEach(el => el.addEventListener('click', () => { if (scene) views[el.dataset.m3View](); }));
    $('.m3__pro input').addEventListener('change', event => { host.classList.toggle('is-pro', event.target.checked); if (scene) scene.measure(); });

    async function start() {
      try {
        if (!root.WebGLRenderingContext) throw new Error('thiếu WebGL');
        const parts = await anatomy(base);
        scene = await Mechanism.open(host, root.THREE, parts, {onFrame: frame});
        host.scene = scene;
        if (look) scene.wear(look);
        if (whole) scene.together(each());
        if (disease) show(beat, part); else if (free) { scene.layers = layers(); scene.go('kham-pha'); } else overview();
        await scene.warm();
        host.classList.add('is-ready');
        scene.run(); prepare();
        new ResizeObserver(fit).observe(film);
      } catch (error) {
        host.classList.add('is-flat'); running = false;
        $('.m3__note').textContent = 'Trình duyệt này chưa chạy được hình 3D. Bạn vẫn đọc được từng đoạn bên dưới.';
      }
    }
    new IntersectionObserver((entries, watcher) => {
      if (entries.some(entry => entry.isIntersecting)) { watcher.disconnect(); start(); }
    }, {rootMargin: '700px'}).observe(host);

    person(JSON.parse(host.dataset.own || '[]'), false, JSON.parse(host.dataset.body || 'null'));
    // review: mở phiếu duyệt trong một chỗ trống của trang; mã và kiểu dáng của phiếu chỉ nạp khi cần.
    const review = async (box, steps, more) => { if (!root.StrokeReview) await Promise.all(['review.js', 'review.css'].map(name => load(base + name))); return root.StrokeReview.mount(box, {data, base, anatomy, clock: clockText, Mechanism, THREE: () => root.THREE}, steps, more); };
    // Màn hình phòng chờ (lobby.js): bấm "Chiếu ở phòng chờ", hoặc mở địa chỉ kết thúc bằng #phong-cho. Chỉ có ở trang không gắn với ai.
    const tv = $('.m3__tv a'), lobby = async event => {
      if (event.type === 'click') event.preventDefault(); else if (location.hash !== '#phong-cho') return;          // trang nhúng không đổi được địa chỉ: bấm là mở luôn
      if (!root.StrokeLobby) await Promise.all(['lobby.js', 'lobby.css'].map(name => load(base + name)));
      root.StrokeLobby(host, {start: key => { brief = true; play(key); }, next, home: overview, name: key => tale(key).name, now: () => ({key: disease, done, still: stepwise()})});
    };
    if (tv) { tv.addEventListener('click', lobby); root.addEventListener('hashchange', lobby); lobby({}); }
    // Áp phích treo tường: năm hình 3D và khối gọi 115 của trang, một tờ A4 (take.js)
    const wall = $('.m3__tv [href="#ap-phich"]'); let printing = false;
    if (wall) wall.addEventListener('click', async event => {
      event.preventDefault(); if (printing) return; printing = true; const words = wall.textContent;
      const done = await papers(base, data, [() => ({wall: true, own: [1]})], line => { wall.textContent = line; }).catch(() => 0); wall.textContent = done ? words : 'Máy này chưa vẽ được áp phích'; printing = false;
    });
    // Tờ mang về của người đang xem. Chưa có điều nào để vẽ, hay máy không vẽ được 3D, thì in trang như thường.
    async function take(button) {
      const words = button.textContent, who = cast(own, look, host.closest('.mine') || document, data);
      button.disabled = true;
      const done = await papers(base, data, [() => who], line => { button.textContent = line; }).catch(() => 0);
      button.textContent = words; button.disabled = false;
      if (!done) root.print();
    }
    // Cùng hình và câu ấy, thành một ảnh để gửi người nhà.
    async function send(button) {
      const words = button.textContent, who = cast(own, look, host.closest('.mine') || document, data), tell = line => { button.textContent = line; };
      button.disabled = true;
      const done = await kit(base).then(() => root.StrokeTake({data, base, anatomy, Mechanism, THREE: () => root.THREE}, [() => who], tell, true)).catch(() => 0);
      tell(done ? words : 'Máy này chưa vẽ được ảnh. Bạn chụp màn hình giúp nhé.'); button.disabled = false;
    }
    document.addEventListener('click', event => { const paper = event.target.closest('[data-take]'), shot = event.target.closest('[data-send]'); if (paper) take(paper); if (shot) send(shot); });
    return {person, play, overview, review, take, storyOf: name => data.of[name] || null, stories};
  }

  // Tờ mang về cho nhiều người: mỗi ô đang đánh dấu là địa chỉ trang bệnh nhân của một người; tới lượt ai thì tải ngầm trang của người đó.
  function batch(box) {
    const button = box.querySelector('button'), line = box.querySelector('[role="status"]'), rows = [...box.querySelectorAll('li')], base = box.dataset.papers;
    const chosen = () => rows.filter(row => row.querySelector('input').checked), note = (row, text, kind) => { row.querySelector('i').textContent = text; row.className = kind; };
    const count = () => { const n = chosen().length; button.textContent = `Vẽ và in ${n} tờ`; button.disabled = !n; };
    async function open(row) {
      const answer = await fetch(row.querySelector('input').value), page = answer.ok && new DOMParser().parseFromString(await answer.text(), 'text/html'), host = page && page.querySelector('.m3');
      if (!host) throw new Error('không mở được trang');
      return {row, page, host};
    }
    async function find(row, data) {
      const {page, host} = await open(row), who = cast(JSON.parse(host.dataset.own), JSON.parse(host.dataset.body), page, data);
      note(row, who.own.length ? 'đã vẽ' : 'không có điều nào để vẽ', who.own.length ? 'is-done' : 'is-none');
      return who;
    }
    button.addEventListener('click', async () => {
      const list = chosen(), began = Date.now();
      button.disabled = true; rows.forEach(row => note(row, '', ''));
      try {
        const data = read((await open(list[0])).host.querySelector('.m3__data').textContent);
        const done = await papers(base, data, list.map(row => () => find(row, data)), text => { line.textContent = text; });
        line.textContent = `Đã vẽ ${done} tờ trong ${Math.max(1, Math.round((Date.now() - began) / 1000))} giây.`;
      } catch (error) { line.textContent = error.message === 'thiếu WebGL' ? 'Trình duyệt này không vẽ được hình 3D. Hãy mở bằng Chrome hoặc Edge bản mới.' : 'Dừng giữa chừng: không tải được trang của người kế tiếp. Hãy tải lại trang này rồi thử lại.'; }
      count();
    });
    box.addEventListener('change', count); count();
  }

  Object.assign(root.StrokeMechanism, {mount, compose, cast, read, shorter, shots});
  // Trang của ứng dụng: thẻ script có data-auto thì tự gắn vào mọi khối 3D (trang không có mã nội tuyến).
  if (document.currentScript && document.currentScript.dataset.auto !== undefined) {
    document.querySelectorAll('.m3').forEach(host => { host.mechanism = mount(host); });
    const box = document.querySelector('[data-papers]'), ask = document.querySelector('[data-take]');
    if (box) batch(box);
    if (ask && location.hash === '#in') ask.click();                                 // nhân viên bấm "In tờ mang về" ở trang hồ sơ
  }
})(window);
