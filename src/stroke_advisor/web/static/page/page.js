// Phần tương tác của trang kể về dự án (docs/index.html và trang giới thiệu của ứng dụng). Mỗi phần chỉ nói một ý; mọi con
// số lấy từ khối dữ liệu trong trang và từ mô hình chạy tại chỗ. Cách tính đầy đủ nằm trong các mục gập lại.
{
  const $ = id => document.getElementById(id);
  const data = JSON.parse($('data').textContent);
  const {Model, actions, isReason, place, missing, expected} = window.StrokeModel;
  const {reach} = window.StrokeGoal;
  const model = new Model(data.model), {goal, fields, rules, names, chips} = data;
  const still = matchMedia('(prefers-reduced-motion: reduce)');

  const vi = (value, digits = 0) => value.toLocaleString('vi-VN', {minimumFractionDigits: digits, maximumFractionDigits: digits});
  const pct = (share, digits = 1) => vi(share * 100, digits) + '%';
  const points = part => (part >= 0 ? '+' : '−') + vi(Math.abs(part) * 100, 1);
  const safe = text => String(text).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const upper = text => text[0].toUpperCase() + text.slice(1);

  const mechanism = window.StrokeMechanism.mount(document.querySelector('.m3'));

  let state;

  // --- 1. Một trăm người từng đột quỵ: mỗi cách xếp tìm ra mấy người ------------------------------------------------
  const RANKINGS = ['model', 'risk_count', 'age_only'];
  for (const key of RANKINGS) $(`crowd-${key}`).innerHTML = Array.from({length: 100}, (_, k) => `<i style="--k:${k}"></i>`).join('');

  function lead(slots, found, seen) {
    const {model: ours, risk_count: count, age_only: age} = found, ratio = ours / age;
    if (ours - count < .025 && ours < count * 1.25) return `Mời tới ${vi(slots)} trong 1.000 người thì đếm yếu tố nguy cơ cũng gần đủ.`;
    const near = Math.round(ratio);
    const times = ratio >= 2.5 ? `${ratio < near ? 'gần ' : ''}gấp ${vi(near)} lần` : ratio >= 2.05 ? 'hơn gấp đôi' : ratio >= 1.95 ? 'gấp đôi'
      : ratio >= 1.8 ? 'gần gấp đôi' : ratio >= 1.55 ? 'hơn gấp rưỡi' : ratio >= 1.45 ? 'gấp rưỡi' : '';
    return `Cùng ${vi(slots)} suất, phần mềm tìm ra ${times || `thêm ${seen.model - seen.age_only} người`} so với xếp theo tuổi.`;
  }

  function showCrowds() {
    const slots = Math.round(state.share * 1000), found = {}, seen = {};
    for (const key of RANKINGS) {
      found[key] = reach(goal.curve[key], state.share) / goal.strokes;
      seen[key] = Math.round(found[key] * 100);
      $(`got-${key}`).textContent = seen[key];
      $(`crowd-${key}`).setAttribute('aria-label', `${seen[key]} trong 100 người`);
      [...$(`crowd-${key}`).children].forEach((man, i) => man.classList.toggle('on', i < seen[key]));
    }
    $('cut').value = state.share * 100;
    $('slots').textContent = vi(slots);
    $('cut').setAttribute('aria-valuetext', `${vi(slots)} suất cho 1.000 người`);
    $('lead').textContent = lead(slots, found, seen);
  }

  // --- Lý do: ba yếu tố đẩy con số lên nhiều nhất, và cách tính đầy đủ khi cần ---------------------------------------
  // Tên một yếu tố ở đúng mức của hồ sơ: "Tăng huyết áp", "61 tuổi", "Béo phì".
  function reasonName(name, value) {
    if (names[`${name}:${value}`]) return upper(names[`${name}:${value}`]);
    if (name === 'age') return `${value} tuổi`;
    if (name === 'bmi') return value >= 30 ? 'Béo phì' : value >= 25 ? 'Thừa cân' : `BMI ${vi(value, 1)}`;
    return fields[name].options ? `${fields[name].label}: ${fields[name].options[value]}` : fields[name].label;
  }
  const inside = (name, value) => name === 'age' ? 'tuổi tác' : reasonName(name, value).toLowerCase();
  const valueText = (name, value) => fields[name].options ? fields[name].options[value]
    : missing(value) ? 'Không rõ' : `${vi(value, fields[name].decimals)} ${fields[name].unit}`;

  // Yếu tố được nêu làm lý do, từ mạnh tới yếu: đẩy lên (up) và kéo xuống (down).
  function reasons(profile) {
    const {risk, base, parts} = model.explain(profile);
    const shown = Object.entries(parts).filter(([name, part]) => isReason(rules, name, profile[name], part)).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
    return {risk, base, up: shown.filter(([, part]) => part > 0), down: shown.filter(([, part]) => part < 0)};
  }
  // Mọi yếu tố cần bác sĩ xem, kể cả khi nó không nằm trong ba lý do lớn nhất. Trang của bệnh nhân nêu đúng các việc này.
  const toDo = profile => [...new Set(actions(data.actions, profile).map(([name]) => data.todo[name]))];

  // Bệnh của một hồ sơ có câu chuyện để xem trên cơ thể 3D: [khoá, phần góp vào con số], mạnh trước yếu sau (cùng luật với
  // mechanism.present_stories). Vài bệnh còn đi theo đường khác: xem mechanism.MORE.
  const order = Object.keys(mechanism.stories), OUTSIDE = ['prior_stroke', 'atrial_fibrillation'], [PRIOR, AFIB] = OUTSIDE;          // mô hình không biết hai điều này, nên không có phần góp và luôn đứng đầu (guidelines.OUTSIDE)
  function illnesses(profile) {
    const {parts} = model.explain(profile), weight = {};
    for (const [name, value] of Object.entries(profile)) {
      const key = mechanism.storyOf(name);
      if (key && expected(rules.features[name], value) > 0) weight[key] = (weight[key] || 0) + Math.max(0, parts[name] || 0);
    }
    const found = Object.entries(weight).sort((a, b) => b[1] - a[1] || order.indexOf(a[0]) - order.indexOf(b[0]));
    if ('hypertension' in weight) found.push(['bleeding', 0], ['lacunar', 0]);
    if ('hypertension' in weight || 'diabetes' in weight) found.push(['intracranial', 0]);
    return [...OUTSIDE.filter(key => profile[key]).map(key => [key, 0]), ...found];
  }
  const build = ({gender, bmi}) => ({female: gender === 'Female', bmi});          // vóc người, cùng cách tính với mechanism.build_of
  const calculation = profile => {
    const {risk, base, up, down} = reasons(profile);
    return `<details class="calc"><summary>Xem cách tính</summary>${steps(profile, {risk, base}, [...up.slice(0, 6), ...down.slice(0, 4)])}</details>`;
  };

  // Lý do của hồ sơ vừa nhập: mỗi dòng bấm được, mở trang của bệnh nhân ở đúng câu chuyện của bệnh đó.
  function why(profile) {
    const top = reasons(profile).up.slice(0, 3), todo = toDo(profile), first = actions(data.actions, profile).find(([name]) => name === state.first);
    const line = ([name, part]) => {
      const key = mechanism.storyOf(name), inner = `<span>${safe(reasonName(name, profile[name]))}</span><u style="--w:${(part / top[0][1] * 100).toFixed(1)}"></u>`;
      return `<li>${key ? `<button type="button" data-show="${key}">${inner}</button>` : inner}</li>`;
    };
    const lines = (profile[PRIOR] ? `<li><button type="button" data-show="${PRIOR}"><span>Đã từng đột quỵ, mời trước</span></button></li>` : '') + (profile[AFIB] ? `<li><button type="button" data-show="${AFIB}"><span>Rung nhĩ, mô hình không biết</span></button></li>` : '') + top.map(line).join('');
    return (lines ? `<div><h3>Vì sao</h3><ul class="why">${lines}</ul></div>` : '<p>Không có yếu tố nguy cơ nào nổi bật.</p>')
      + '<button type="button" class="btn btn--hot" data-show>Mở trang của bệnh nhân</button>'
      + (first ? `<div class="todo"><h3>Bệnh nhân chọn làm trước</h3><p>${safe(first[1])}. ${safe(data.steps[first[0]].do)}</p></div>` : '')
      + (todo.length ? `<div class="todo"><h3>Cần xử lý</h3><p>${upper(safe(todo.join(', ')))}.</p></div>` : '') + calculation(profile);
  }

  // Con số đi từ mức chung đến người này, từng bậc một.
  function steps(profile, {risk, base}, list) {
    const rest = risk - base - list.reduce((sum, [, part]) => sum + part, 0);
    let at = base;
    const bars = list.map(([name, part]) => { const from = at; at += part; return {name, part, from: Math.min(from, at), to: Math.max(from, at)}; });
    const top = Math.max(base, risk, at, ...bars.map(bar => bar.to)) * 1.02, wide = value => (value / top * 100).toFixed(2);
    const track = (from, to) => `<span class="track"><u style="left:${wide(from)}%;width:${wide(to - from)}%"></u></span>`;
    const source = name => rules.features[name].url ? ` <a href="${safe(rules.features[name].url)}">${safe(rules.features[name].source)}</a>` : '';
    return `<ul class="wf">
      <li class="is-end"><div class="row"><span>Mức chung</span>${track(0, base)}<data>${pct(base)}</data></div></li>
      ${bars.map(({name, part, from, to}) => `<li class="${part > 0 ? 'is-up' : 'is-down'}"><details><summary><span><b>${safe(fields[name].label)}</b><small>${safe(valueText(name, profile[name]))}</small></span>${track(from, to)}<data>${points(part)}</data></summary><p>${safe(rules.features[name].why)}${source(name)}</p></details></li>`).join('')}
      <li class="${rest >= 0 ? 'is-up' : 'is-down'}"><div class="row"><span>Phần còn lại</span>${track(Math.min(at, risk), Math.max(at, risk))}<data>${points(rest)}</data></div></li>
      <li class="is-end"><div class="row"><span>Người này</span>${track(0, risk)}<data>${pct(risk)}</data></div></li>
    </ul><p class="quiet">Con số chỉ để xếp thứ tự, không phải xác suất đột quỵ.</p>`;
  }

  // --- 2. Danh sách mẫu ------------------------------------------------------------------------------------------------
  const {slots: SLOTS} = data.start, ROWS = SLOTS + 3;
  const ranked = data.people.map(row => Object.fromEntries(data.model.features.map((name, i) => [name, row[i]]))).map((profile, index) => ({index, profile, risk: model.risk(profile), who: `${fields.gender.options[profile.gender]}, ${profile.age} tuổi`}))
    .sort((a, b) => b.risk - a.risk);

  $('people').innerHTML = ranked.slice(0, ROWS).map(({index, profile, risk, who}, i) => {
    const [first] = illnesses(profile);
    return `${i === SLOTS ? `<li class="line">Hết ${SLOTS} suất</li>` : ''}
    <li data-person="${index}" class="${i < SLOTS ? '' : 'is-out'}"><button type="button"><i>${i + 1}</i><span>${safe(who)}</span><small>${first ? safe(mechanism.stories[first[0]].name) : ''}</small><u style="--w:${(risk / ranked[0].risk * 100).toFixed(1)};--k:${i}"></u></button></li>`;
  }).join('');

  // --- 3. Cơ thể 3D: cơ quan có bệnh của người vừa chọn sáng lên, bệnh của họ thành các nút bấm ------------------------------
  // auto: người xem vừa bấm, nên sau vài giây tự kể bệnh góp nhiều nhất.
  function showBody(profile, title, place, auto) {
    const todo = toDo(profile);
    $('who').innerHTML = `<p class="who__name">${safe(title)}</p><p class="who__place">${safe(place)}</p>`;
    $('calc').innerHTML = (todo.length ? `<p class="who__todo"><b>Cần xử lý:</b> ${safe(todo.join(', '))}.</p>` : '') + calculation(profile);
    mechanism.person(illnesses(profile), auto, build(profile));
  }
  function showWho(auto = false) {
    const at = Math.max(0, ranked.findIndex(person => person.index === state.pick)), {profile, who, index} = ranked[at];
    document.querySelectorAll('[data-person]').forEach(row => {
      const on = Number(row.dataset.person) === index;
      row.classList.toggle('is-on', on);
      row.querySelector('button').setAttribute('aria-pressed', on);
    });
    showBody(profile, who, `${at < SLOTS ? 'Được mời' : 'Chưa có suất'}, thứ ${at + 1} trên ${ranked.length}`, auto);
  }
  $('people').addEventListener('click', event => {
    const row = event.target.closest('[data-person]');
    if (!row) return;
    state.pick = Number(row.dataset.person);
    showWho(true);
  });

  // --- Trang riêng của bệnh nhân vừa nhập ------------------------------------------------------------------------------------
  // Mở ra thì che cả trang này, để thấy đúng những gì bệnh nhân thấy. Địa chỉ đổi thành #benh-nhan nên nút Back đóng được trang.
  const body3d = document.querySelector('.m3'), credit = document.querySelector('.m3-credit'), OWN = '#benh-nhan';
  let wanted = '', film = null;                   // film: bác sĩ xem phim của một thẻ trong phiếu duyệt, {title, own: [khoá bệnh]}; khi đó "Quay lại" là về phiếu
  function openOwn() {
    const {profile, name} = state, found = film ? film.own.map(key => [key, 0]) : illnesses(profile), count = found.filter(([key]) => !/^(bleeding|lacunar|intracranial)$/.test(key)).length;
    const gender = fields.gender.options[profile.gender];
    $('mine-who').textContent = film ? 'Phim bệnh nhân sẽ xem' : `${name ? `${name}, ${gender.toLowerCase()}` : gender}, ${profile.age} tuổi`;
    $('mine-say').textContent = film ? `${film.title}.` : count ? `${count} điều làm bạn dễ bị đột quỵ${found[0][0] === 'prior_stroke' ? ' lần nữa' : ''}.` : 'Chưa thấy điều gì làm bạn dễ bị đột quỵ.';
    $('mine-one').textContent = film ? 'Xem xong, bấm Quay lại để về phiếu.' : count ? `Xem ${count > 1 ? 'chúng' : 'nó'} làm gì trong cơ thể bạn, và cách chặn lại.` : 'Bấm một bệnh để xem vì sao nên phòng từ sớm.';
    $('mine-back').setAttribute('href', film ? '#duyet' : '#ho-so');
    showTasks(); if (film) $('viec').hidden = true;
    $('mine-body').append(body3d); $('mine-body').after(credit);
    mechanism.person(found, false, build(profile));
    window.scrollTo({top: 0, behavior: 'instant'});
    $('mine-say').focus({preventScroll: true});
    if (wanted) mechanism.play(wanted);
    wanted = ''; film = null;
  }
  // Mỗi điều có một việc cụ thể cho tuần này. Bệnh nhân chọn một việc, bảy ngày sau có người hỏi lại; họ cũng tự báo được đã xong
  // hay cần giúp (trong ứng dụng: web/follow.py). state.done: việc đã làm, state.help: đang cần giúp việc đã chọn.
  const day = (ahead = 0) => new Date(Date.now() + ahead * 864e5).toLocaleDateString('vi-VN', {day: '2-digit', month: '2-digit', year: 'numeric'});
  // Sổ huyết áp (trong ứng dụng: web/pressure.py): lưu số ngay trên trang, đủ ngày thì có trung bình. state.log: các lần đã lưu.
  const BP = window.StrokePressure, iso = ago => new Date(Date.now() - ago * 864e5).toLocaleDateString('sv');
  const SAMPLE = [152, 94, 149, 92, 146, 90, 144, 88, 150, 93, 147, 90, 139, 86, 136, 84, 146, 91, 143, 89, 138, 85, 133, 82, 149, 92, 145, 90, 141, 87, 137, 84, 144, 90, 142, 88, 134, 83, 131, 80, 147, 91, 143, 89, 139, 86, 135, 84, 145, 90, 141, 88, 136, 84, 132, 81];
  function logBook() {
    const {words, sources} = data.pressure, found = BP.summary(state.log), alarm = BP.alarm(found, words), skip = new Date().getHours() < 12 ? 1 : 0;
    const slots = Array.from({length: 14}, (_, k) => { const ago = k + skip >> 1, evening = 1 - (k + skip) % 2; return `<option value="${iso(ago)}.${evening}">${evening ? 'Chiều tối' : 'Sáng'} ${['nay', 'qua'][ago] || day(-ago).slice(0, 5)}</option>`; }).join('');
    const box = (name, label) => `<label>${label}<input name="${name}" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="3" autocomplete="off" required></label>`;
    return `<div class="bp" id="so"><div>${alarm ? `<p class="bp__alarm" role="alert">${alarm}</p>` : ''}<p>${words.how}</p>
      <form class="bp__form">${box('tren', 'Số trên (SYS)')}${box('duoi', 'Số dưới (DIA)')}<label>Đo lúc<select name="luc">${slots}</select></label><button class="pick">Lưu số đo</button></form>
      ${state.wrong ? `<p class="bp__wrong" role="alert">${words.wrong}</p>` : ''}${found.count ? `<p class="bp__say">${BP.say(found, words)}</p><p><button type="button" class="link" data-log="undo">Bỏ số vừa lưu (${found.last.join('/')})</button></p>` : '<p><button type="button" class="link" data-log="fill">Điền thử 7 ngày</button></p>'}</div>
      ${found.count ? `<div data-bp>${BP.show(state.log, words.chart)}</div>` : ''}<p class="bp__from">Theo ${sources.map(([name, url]) => `<a href="${safe(url)}" target="_blank" rel="noopener noreferrer">${safe(name)}</a>`).join(', ')}</p></div>`;
  }
  function keepLog(log, wrong = false) {                              // số rất cao thì báo nhân viên ngay; bỏ số đó đi thì rút lại lời báo
    const {severe, top} = BP.summary(log);
    Object.assign(state, {log, wrong, help: severe ? 'log' : state.help === 'log' && !top.length ? false : state.help});
    showTasks(); showResult();
    $('mine-tasks').querySelector('[name="tren"]').focus();
  }
  $('mine-tasks').addEventListener('submit', event => {
    event.preventDefault();
    const {tren, duoi, luc} = event.target.elements, pair = BP.read(tren.value, duoi.value), [on, evening] = luc.value.split('.');
    keepLog(pair ? [...state.log, [on, +evening, ...pair]] : state.log, !pair);
  });
  function showTasks() {
    const place = ([name]) => name === state.first ? 0 : state.done[name] ? 2 : 1;                    // việc đang chọn lên đầu, việc đã làm xuống cuối
    const todo = actions(data.actions, state.profile).sort((a, b) => place(a) - place(b)), finished = todo.filter(([name]) => state.done[name]).length;
    $('viec').querySelector('h2').textContent = finished ? `Bạn đã làm được ${finished} việc.` : 'Bắt đầu từ một điều.';
    $('viec').querySelector('.one').textContent = `${finished === todo.length ? 'Giữ tiếp những việc này.' : 'Chọn một việc để làm trong tuần này.'} Đừng tự thêm, đổi hay ngưng thuốc.`;
    $('mine-tasks').innerHTML = todo.map(([name, what]) => {
      const {do: first, careful, source, url} = data.steps[name], mine = state.first === name, done = state.done[name];
      return `<li${mine ? ' class="is-mine"' : done ? ' class="is-done"' : ''}><b>${safe(what)}</b><span>${safe(first)}</span>${careful ? `<em>${safe(careful)}</em>` : ''}
        <p>${done ? `<strong class="tasks__done">Đã làm, ${done}</strong><button type="button" class="link" data-pick="${name}">Làm lại</button>` : `<button type="button" class="pick" data-pick="${name}" aria-pressed="${mine}">${mine ? 'Bạn chọn việc này' : 'Chọn việc này'}</button>`}<a href="${safe(url)}" target="_blank" rel="noopener noreferrer" title="${safe(source)}">Nguồn</a></p>${mine ? `<p class="tasks__told" role="status">${state.help ? 'Đã báo nhân viên y tế: bạn cần giúp việc này.' : `Nhân viên y tế sẽ hỏi thăm bạn về việc này, khoảng ${day(7)}.`}</p>
        ${name === 'hypertension' ? logBook() : ''}<p><button type="button" class="pick" data-say="xong">Tôi làm xong rồi</button>${state.help ? '' : '<button type="button" class="pick" data-say="can-giup">Tôi cần giúp</button>'}</p>` : ''}</li>`;
    }).join('');
    $('viec').hidden = !todo.length;
  }
  $('mine-tasks').addEventListener('click', event => {
    const pick = event.target.closest('[data-pick]'), say = event.target.closest('[data-say]'), log = event.target.closest('[data-log]');
    if (log) keepLog(log.dataset.log === 'undo' ? state.log.slice(0, -1) : Array.from({length: 28}, (_, k) => [iso(6 - (k >> 2)), k >> 1 & 1, SAMPLE[2 * k], SAMPLE[2 * k + 1]]));
    if (!pick && !say) return;
    const name = pick ? pick.dataset.pick : state.first;
    if (pick) { state.first = state.first === name ? '' : name; delete state.done[name]; state.log = []; state.wrong = false; }
    else if (say.dataset.say === 'xong') { state.done[name] = day(); state.first = ''; }
    state.help = !!say && say.dataset.say !== 'xong';
    showTasks(); showResult();
    if (state.first || say) $('viec').scrollIntoView();
    document.querySelector(`[data-pick="${name}"]`).focus({preventScroll: true});
  });
  // --- Phiếu duyệt cho bác sĩ: dựng một lần, lần sau mở lại đúng chỗ đang xem ----------------------------------------------------
  let sheet = null, left = 0;
  function openSheet() {
    document.title = 'Phiếu duyệt nội dung y khoa';                      // cũng là tên tệp khi in ra PDF
    window.scrollTo({top: left, behavior: 'instant'});
    if (!sheet) sheet = mechanism.review($('duyet'), data.steps, [BP.sheet(data.pressure)]).then(() => $('duyet').querySelector('h1').focus({preventScroll: true}));
  }
  // Trang của bệnh nhân và phiếu duyệt mở ra thì che cả trang này. to: chỗ cần mở, để trống là trở về.
  const PAGES = {[OWN]: ['mine', openOwn], '#duyet': ['duyet', openSheet]}, title = document.title;
  let opened = '';
  function turnPage(to) {
    if (opened === 'duyet') { left = window.scrollY; document.title = title; }
    if (opened === 'mine') { $('co-che').append(body3d); $('co-che').after(credit); }
    opened = to ? PAGES[to][0] : '';
    for (const part of ['mine', 'duyet']) $(part).hidden = part !== opened;
    for (const part of [$('dau-trang'), $('chay'), document.querySelector('main')]) part.hidden = !!opened;
    if (to) PAGES[to][1](); else { showWho(); ($(location.hash.slice(1)) || $('ho-so')).scrollIntoView({behavior: 'instant'}); }
  }
  const route = () => { const to = PAGES[location.hash] ? location.hash : ''; if ((to ? PAGES[to][0] : '') !== opened) turnPage(to); };
  window.addEventListener('hashchange', route);
  document.addEventListener('click', event => {
    const link = event.target.closest('[data-show], a[href="#duyet"]');
    if (!link) return;
    event.preventDefault();                       // không để trình duyệt cuộn về đầu phiếu: mở lại đúng chỗ đang xem
    const {show, own} = link.dataset, to = show === undefined ? '#duyet' : OWN;
    if (to === OWN) { wanted = show; film = own ? {title: link.closest('.rv-card').querySelector('h2').textContent, own: own.split(' ')} : null; }
    location.hash = to; route();                   // địa chỉ không đổi được (trang nhúng) hay đã đúng sẵn thì vẫn mở
    if (opened !== PAGES[to][0]) turnPage(to);
  });

  // --- 4. Đặt một hồ sơ vào danh sách 1.000 người đi làm ------------------------------------------------------------------
  const PLAIN = {age: 45, gender: 'Female', bmi: 23, ...Object.fromEntries(Object.entries(chips).map(([name, [, off]]) => [name, off])),
    pm25: null, ozone: null, no2: null, unhealthy_days: null, temperature: null};
  const PRESETS = [
    ['Nữ 42, bệnh thận', {age: 42, hypertension: 1, kidney_disease: 1, depression: 1}, {height: 160, weight: 79}],
    ['Nữ 63, khỏe', {age: 63}, {height: 158, weight: 56}],
    ['Nam 65, rung nhĩ', {age: 65, gender: 'Male', hypertension: 1, [AFIB]: 1}, {height: 166, weight: 61}],
    ['Nam 58, hút thuốc', {age: 58, gender: 'Male', hypertension: 1, diabetes: 'yes', high_cholesterol: 'yes', smoking_status: 'smokes'}, {height: 168, weight: 82}],
  ];
  const bmi = ({height, weight}) => Math.round(weight / (height / 100) ** 2 * 10) / 10;
  const preset = i => ({preset: i, name: '', first: '', done: {}, help: false, log: [], body: {...PRESETS[i][2]}, profile: {...PLAIN, ...PRESETS[i][1], bmi: bmi(PRESETS[i][2])}});

  $('presets').innerHTML = PRESETS.map(([label], i) => `<button type="button" data-preset="${i}">${label}</button>`).join('');

  function writeForm() {
    const {profile, body} = state;
    $('f-name').value = state.name || '';
    $('f-age').value = profile.age; $('f-height').value = body.height; $('f-weight').value = body.weight;
    $(profile.gender === 'Male' ? 'f-male' : 'f-female').checked = true;
    for (const [name, [on]] of Object.entries(chips)) $(`f-${name}`).checked = profile[name] === on;
    for (const id of ['f-age', 'f-height', 'f-weight']) $(id).removeAttribute('aria-invalid');
  }

  // Số ngoài khoảng thì đánh dấu ô và giữ giá trị cũ, để kết quả không nhảy lung tung khi đang gõ dở.
  function readForm() {
    const number = (id, old) => {
      const input = $(id), value = input.valueAsNumber, fine = value >= Number(input.min) && value <= Number(input.max);
      if (fine) input.removeAttribute('aria-invalid'); else input.setAttribute('aria-invalid', 'true');
      return fine ? value : old;
    };
    const body = {height: number('f-height', state.body.height), weight: number('f-weight', state.body.weight)};
    const profile = {...state.profile, age: number('f-age', state.profile.age), gender: $('f-male').checked ? 'Male' : 'Female', bmi: bmi(body)};
    for (const [name, [on, off]] of Object.entries(chips)) profile[name] = $(`f-${name}`).checked ? on : off;
    Object.assign(state, {preset: -1, name: $('f-name').value.trim(), body, profile});
  }

  function isRare(profile) {
    if (!data.support) return false;
    const {below, bands, counts, conditions} = data.support;
    const band = bands.findIndex(high => high === null || profile.age <= high);
    return counts[band][conditions.filter(name => profile[name] === 1 || profile[name] === 'yes').length] < below;
  }

  function showResult() {
    const {profile} = state, turn = place(data.places, model.risk(profile));
    $('result').innerHTML = `<p class="rank">Thứ <b>${vi(turn)}</b><small>trong 1.000 người đi làm</small></p>
      <div><div class="ruler"><i style="--at:${(turn / 10).toFixed(1)}"></i></div></div><p class="ends"><span>Mời trước</span><span>Mời sau</span></p>
      ${profile[PRIOR] || profile[AFIB] ? `<p class="warn">${profile[PRIOR] ? 'Đã từng đột quỵ' : 'Có rung nhĩ'}: mời trước, không xét theo thứ tự này.</p>` : ''}${isRare(profile) ? '<p class="warn">Hồ sơ hiếm gặp, thứ tự này kém tin cậy.</p>' : ''}${why(profile)}
      <p class="quiet">Đây là thứ tự mời khám, không phải chẩn đoán.</p>`;
    document.querySelectorAll('[data-preset]').forEach((button, i) => button.setAttribute('aria-pressed', i === state.preset));
  }

  $('presets').addEventListener('click', event => {
    const button = event.target.closest('[data-preset]');
    if (!button) return;
    Object.assign(state, preset(Number(button.dataset.preset)));
    writeForm(); showResult();
  });
  $('form').addEventListener('submit', event => event.preventDefault());
  $('form').addEventListener('input', () => { readForm(); showResult(); });
  $('cut').addEventListener('input', event => { state.share = Number(event.target.value) / 100; showCrowds(); });

  // --- Hình tự vẽ một lần khi vừa cuộn tới; người xem tắt chuyển động thì hình đứng yên -------------------------------------------
  if (!still.matches && 'IntersectionObserver' in window) {
    const watch = new IntersectionObserver(seen => seen.forEach(({isIntersecting, target}) => {
      if (isIntersecting) { target.classList.add('is-in'); watch.unobserve(target); }
    }));
    document.querySelectorAll('[data-draw]').forEach(target => watch.observe(target));
  }

  // --- Khởi động -------------------------------------------------------------------------------------------------------------
  function start(saved) {
    state = {share: data.start.share, pick: ranked[0].index, ...preset(0), ...saved};
    if (!saved.body) Object.assign(state, preset(0));                // trạng thái giữ từ bản trang cũ chưa có chiều cao, cân nặng
    document.querySelector('.hero').classList.toggle('is-counting', !still.matches);       // trăm người sáng lên lần lượt
    showCrowds(); writeForm(); showResult(); showWho(); route();
    setTimeout(() => document.querySelector('.hero').classList.remove('is-counting'), 1500);
  }

  // Trên claude.ai, bản mới của trang giữ lại những gì người xem đang nhập; nơi khác thì bắt đầu từ đầu.
  const hot = window.claude && window.claude.hot;
  if (hot && hot.snapshot) hot.snapshot(() => state);
  if (hot && hot.ready) hot.ready(saved => start(saved || {})); else start({});
}
