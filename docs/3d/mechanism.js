// Phần 3D "Bệnh này dẫn tới đột quỵ thế nào": cảnh. Cả cơ thể đang sống (tim đập, phổi thở, máu chảy); máy quay bay tới cơ
// quan bị bệnh, theo dòng máu tới động mạch cổ rồi lên não. Khối dựng hình ở vessel.js; nút bấm, lời kể và thứ tự cảnh ở
// player.js; chữ ở mechanism.py. Dùng chung cho ứng dụng web và trang xem thử (docs/index.html).
(function (root) {
  'use strict';
  const {cloudTexture, netTexture, tinted, glass, OpenVessel, Cells, Agents, Trail, Swirl, Nerves, Valve, refine, smooth, settle, girth, curve, pipe, rims, slices, easel, sac, section, uneven, heartline, limbs, limbOf, raised, figure, clot, Muscle, Wall, Arteriole, Alveoli, Fat, Glomerulus, Islet, Pouch, Bed, Neurons, Thrombus, StillBlood, Coronary, Tear, Perforator, Hepatocyte, clamp, mix, ease, span, rough} = root.StrokeMechanismParts;
  // Mặt phẳng bổ tim khi rung nhĩ: đi qua tiểu nhĩ trái, giữa van hai lá, giữa lòng thất trái và mỏm tim (mặt cắt hai buồng của siêu âm tim)
  // Lát cắt đứng ngang của não, đi qua nhân bèo; ổ máu của người tăng huyết áp nằm ở bờ ngoài nhân đó: [x, y, bán kính]
  const CORONAL = .04, BLEED = [.222, .330, 0], FLAT = {at: [0, 0, CORONAL], right: [1, 0, 0], up: [0, 1, 0], out: [0, 0, 1]};
  // Câu chuyện nào cần mặt cắt nào: [tên, hàm dựng]. Mặt cắt não thì câu chuyện nào cũng cần.
  const LUNG = ['bellows', 'lungSlice'], HEARTCUT = ['sliced', 'openHeart'], TISSUE = ['fibres', 'muscle'], LAYERS = ['layers3', 'wallUp'], PIPE = ['pipe3', 'smallArtery'], LOBE = ['lobe3', 'liverCell'], FOAM = ['foam3', 'lungSacs'], LARDS = ['lard3', 'fatCells'], SIEVE = ['sieve3', 'kidneyFilter'], MATTER = ['matter3', 'nerveCells'], KNOT = ['knot3', 'clotUp'], NOOKS = ['nook3', 'poolUp'], TWIGS = ['twig3', 'twigUp'], CROWN = ['crown3', 'crownUp'], ISLE = ['isle3', 'isletUp'], RIPS = ['rent3', 'rentUp'], SWELL = ['sac3', 'sacUp'], BED = ['bed3', 'bedUp'], CUTS = {waking: [BED], headache: [SWELL], balance: [RIPS], coronary_disease: [CROWN], bleeding: [TWIGS], lacunar: [TWIGS], hypertension: [PIPE, LAYERS], heavy_drinking: [PIPE, TWIGS], depression: [PIPE], age: [LAYERS], high_cholesterol: [LOBE, LAYERS], diabetes: [ISLE, TISSUE, LAYERS], physical_activity: [TISSUE], smoking: [LUNG, FOAM, LAYERS], copd: [LUNG, FOAM], air: [LUNG, FOAM, LAYERS], kidney_disease: [['nephros', 'kidneySlice'], SIEVE], bmi: [LARDS], atrial_fibrillation: [HEARTCUT, NOOKS], heart_attack: [HEARTCUT]};
  const GAN = [-.62, -3.95, .42], TUI = [-.50, -2.80, .02], BUNG = [-.12, -5.55, .62], LOC = [.62, -4.80, -.12], LEANING = .92, VO = [.60, .42, -.02], FACING = 82 * Math.PI / 180, KET = [.30, -.98, .02], TURNED = 40 * Math.PI / 180, NHI = [.50, -2.75, .38], TOWARD = -46 * Math.PI / 180, SAU = [.18, .26, .06], ASIDE = 24 * Math.PI / 180, VANH = [.36, -2.86, .30], TUY = [.40, -4.68, .12], GAY = [.235, -.585, -.175], ASTERN = 150 * Math.PI / 180, PHINH = [0, .115, .26], AHEAD = 14 * Math.PI / 180, ALONG = 14 * Math.PI / 180;          // trong gan, trong phổi phải, trong bụng, trong thận trái, trong vỏ não trái, trong động mạch cảnh trái, trong tiểu nhĩ trái, trong nhân bèo trái, trên mạch vành, trong thân tụy, động mạch đốt sống trái ngay dưới sọ, động mạch thông trước ở đáy não: nơi đặt các khối phóng to
  const ARM = [2, -3.75, -.1];          // giữa bắp tay trái, nơi đặt sợi cơ phóng to
  const REST_DOORS = 8 / 24;          // lúc đói, 8 trong 24 cửa cho đường nằm ở màng sợi cơ
  const OUT = .84;          // rescue tới mức này thì cục máu đã ra khỏi đoạn mạch đang nhìn, máu chảy lại
  // Mặt phẳng bổ đôi thận trái: đi qua cả bể thận và các đài thận (hướng lưới bể thận dẹt nhất). at: tâm; right, up: hai cạnh của mặt cắt; out: hướng ra trước.
  const HILUM = {at: [.609, -4.888, -.194], right: [.983, .005, -.183], up: [-.041, .980, -.194], out: [.179, .198, .964]}, onKidney = (...spot) => onPlane(HILUM, ...spot), onLung = (...spot) => onPlane(CARINA, ...spot);
  // Mặt phẳng bổ dọc phổi phải: khớp sát nhất với khí quản, phế quản chính phải và các phế quản thuỳ của lưới gốc.
  const CARINA = {at: [-.6, -3, -.2556], right: [.9998, 0, .0206], up: [-.0029, .9897, .1431], out: [-.0204, -.1431, .9895]};
  const BREATHE = 'vec3 hilum = vec3(sign(position.x) * .12, -2.45, -.12); transformed += (position - hilum) * vec3(.055, .075, .065) * uBreath * smoothstep(-1.7, -2.5, position.y);';
  // Các phế quản lớn nằm sát mặt cắt đó, đọc từ lưới gốc: [các điểm trên mặt cắt, bán kính ở đầu và ở cuối]. Phế quản chính, trung gian rồi thuỳ dưới; thuỳ trên; BI; BI nhánh trong; BII; thuỳ giữa; BVI; BVII; BVIII; BIX; BX.
  const BRONCHI = [[[[.58, .69], [.52, .60], [.44, .44], [.35, .30], [.28, .17], [.20, .04], [.15, -.05], [.125, -.14], [.11, -.25], [.085, -.36]], .068, .022], [[[.42, .51], [.32, .52], [.27, .55]], .040, .030], [[[.27, .55], [.25, .67], [.225, .80], [.21, .90], [.17, 1.04], [.15, 1.16]], .026, .008], [[[.232, .77], [.24, .88], [.245, 1.0], [.235, 1.10]], .016, .007],
    [[[.25, .545], [.14, .54], [.03, .52], [-.06, .52], [-.17, .49], [-.29, .48], [-.41, .50]], .025, .007], [[[.27, .16], [.20, .10], [.08, .078], [-.06, .080], [-.22, .084]], .020, .006], [[[.19, .05], [.08, .0], [-.03, -.05], [-.12, -.07], [-.21, -.08]], .021, .007], [[[.17, -.02], [.24, -.10], [.25, -.21], [.26, -.29], [.26, -.39], [.30, -.48]], .019, .008],
    [[[.125, -.14], [.05, -.16], [-.06, -.23], [-.19, -.25], [-.32, -.26], [-.44, -.28]], .020, .007], [[[.115, -.20], [-.02, -.30], [-.13, -.38], [-.24, -.45], [-.32, -.55], [-.38, -.64], [-.45, -.73], [-.49, -.83], [-.49, -.96], [-.505, -1.08]], .024, .007], [[[.085, -.36], [.10, -.46], [.145, -.56], [.20, -.68], [.24, -.80], [.26, -.93], [.27, -1.06]], .020, .007]];
  // Ổ não chết do tắc một mạch nhỏ, trên mặt cắt đứng ngang: hình ống dọc theo mạch đó, vắt qua bao trong, dài chừng 18 mm, rộng 7 mm. vessel: mạch nuôi nó; plug: chỗ tắc.
  const NICK = {path: [[.208, .342], [.170, .392], [.128, .424]], wide: .034, plug: [.226, .285], vessel: [[.198, .100], [.222, .190], [.226, .285], [.205, .350], [.165, .398], [.126, .428]]};
  const onPlane = ({at, right, up, out}, x, y, lift = 0) => at.map((c, k) => c + right[k] * x + up[k] * y + out[k] * lift);
  const keep = ({at, out}) => `step(${at.reduce((sum, x, k) => sum + x * out[k], 0).toFixed(4)}, dot(v_at, vec3(${out.map(x => x.toFixed(4)).join(', ')})))`;          // 1 ở phía trước mặt cắt, phần sẽ bỏ đi
  const TWO_ROOMS = {face: [-.8071, -.0630, .5871], level: .0112};
  const RAD = Math.PI / 180, TAU = Math.PI * 2, still = matchMedia('(prefers-reduced-motion: reduce)');

  // Cơ quan trong thân người (body.js). Mỗi cơ quan có ba mức: hiện, lùi thành bóng (Dim), sáng lên (Hot).
  const ORGANS = ['lung', 'airway', 'liver', 'pancreas', 'kidney', 'vein', 'belly'];
  // Mọi đại lượng của cảnh khi không bước nào nhắc tới.
  // trunk: lớp da hiện tới đâu (0 chỉ đầu và cổ, 1 cả thân người).
  const REST = {skin: 0, trunk: 0, skull: 0, cortex: 0, ghost: 0, brainHot: 0, stem: 0, heart: 0, heartGhost: 0, heartHot: 0, deep: 0, artery: 1, face: 0, twin: 0, quiet: 0, focus: 1,
    ...Object.fromEntries(ORGANS.flatMap(name => [[name, 0], [name + 'Dim', 0], [name + 'Hot', 0]])), adrenalHot: 0,
    rate: 1, force: 1, breath: 1, press: .02, harm: 0, hard: 0, dose: 0, tar: 0, swollen: 0, fatty: 0, worn: 0, fat: 0, dead: 0, coronary: 0, aged: 0, supple: 0,          // supple: động mạch lớn còn đàn hồi, giãn ra theo mỗi nhịp
    quiver: 0, uneven: 0, atrium: 0, pocket: 0, slice: 0, slab: 0, half: 0, lungHalf: 0, nick: 0, narrowed: 0, clotted: 1,                                          // rung nhĩ: tâm nhĩ rung, nhịp không đều, mở vỏ tâm nhĩ trái, cục máu đông trong tiểu nhĩ; slice: bổ dọc tâm thất trái; slab: bổ đôi não theo mặt phẳng đứng ngang; half: bổ đôi thận trái; lungHalf: bổ dọc phổi phải; nick: ổ não chết do tắc mạch nhỏ; narrowed: mảng xơ vữa ở động mạch não giữa; clotted: cục máu ở đó đông lại tới đâu; rescue: bác sĩ kéo cục máu ra tới bước nào; back: máu chảy lại đã đi tới đâu sau chỗ tắc
    fibre: 0, gate: REST_DOORS, sweet: 0, insulin: 0, squeeze: 0, deaf: 0,          // sợi cơ phóng to: phần cửa đã ra màng, đường trong máu, insulin đã bám, cơ đang co, cơ kém nghe lời insulin
    pipe: 0, narrow: 0, alarm: .2, speed: 1,          // động mạch nhỏ phóng to: lòng mạch đã hẹp lại, dây thần kinh giao cảm phát tín hiệu, máu chảy nhanh tới đâu
    lobe: 0, grip: 5 / 14,          // mặt tế bào gan phóng to: phần số hố còn thụ thể bắt mỡ xấu
    lard: 0, plump: 0, dying: 0, crowd: 0, sieve: 0, scar: 0,          // mô mỡ phóng to: tế bào đã phình to, một tế bào chết, bạch cầu kéo tới; cầu thận phóng to: phần đã xơ
    plug: 0, stuck: 0, woven: 0,          // cục máu đông phóng to: phần tiểu cầu đã bám, phần lưới sợi tơ đã dệt
    nook: 0, drift: 0, piled: 0,          // máu đứng yên trong tiểu nhĩ, phóng to: máu đã trôi được bao xa, hồng cầu dính thành chồng tới đâu
    isle: 0, waned: 0,          // đảo tụy phóng to: phần tế bào beta đã mất
    rent: 0, ripped: 0, peeled: 0, knotted: 0, freed: 0,          // rách thành động mạch đốt sống, bổ dọc: chỗ rách mở, máu tách thành mạch, cục máu đông mọc, mẩu vỡ trôi đi
    bag: 0, grown: 1, thinned: 0, burst: 0, spilt: 0, probed: 0, packed: 0,          // túi phình bổ dọc: túi lớn tới đâu, thành mỏng tới đâu, chỗ vỡ, máu tràn, ống thông, cuộn kim loại
    scar: 0, healed: 0, relearn: 0,          // vết đột quỵ cũ: rộng tới đâu (cùng thước với core), đã thành sẹo tới đâu, vùng quanh đó đang tập làm thay
    bed: 0, ward: 0, night: 0, scan: 9,          // nằm trên giường hay trên bàn máy chụp, trời tối tới đâu, vòng máy đang ở ngang chỗ nào (y)
    round: 0,          // lát cắt ngang của động mạch cảnh, đặt cạnh mặt cắt dọc
    bud: 0, flood: 0,          // túi phình nhỏ trên động mạch thông trước, máu loang quanh não tới đâu
    feed: 0,          // vỏ não và mạch não tô theo ba cặp động mạch nuôi
    apart: 0,         // nhấc nửa não trái lên, để thấy mặt trong của nửa phải
    jobs: 0, job: 0, lost: 0, blind: 0,          // bản đồ não: các vùng đã sáng tới đâu, đang nói tới nhóm nào (0 là tất cả), vùng đó chết tới đâu, nửa tầm nhìn đã mất
    hind: 0, chip: -1, roll: 0,          // tiểu não trái chết tới đâu, mẩu cục máu đi tới đâu trên đường lên đó, thân mình nghiêng mấy độ
    crown: 0, hurry: 0, ache: 0,          // mạch vành bổ dọc trên thành tim: đang nghỉ hay gắng sức, cơ tim đói máu lan tới đâu
    twig: 0, waste: 0, thick: 0, shut: 0, tear: 0, spill: 0, starve: 0, flown: 0,          // mạch nhỏ trong não, phóng to: cơ trơn teo, thành dày, lòng khép, thành rách, máu tràn, vùng não sau đó hết máu; máu đã đi được bao xa
    matter: 0, dry: 0, ran: 0, mute: 0, bead: 0, gone: 0,          // tế bào não phóng to: máu đã ngừng, máu đã chảy mấy giây, tín hiệu đã tắt, sợi nhánh nổi hạt, phần đã chết
    foam: 0, broken: 0, coarse: 1,          // túi phổi phóng to: vách đã vỡ tới đâu, hạt vẽ to gấp mấy lần cho dễ thấy từ xa
    lining: 0, fray: 0, injury: 0, load: .4, intake: 0, eaters: 0, swell: 0,          // thành mạch phóng to: lá đàn hồi đã đứt, lớp lót bị hại, mỡ xấu trong máu, mỡ đã chui vào, bạch cầu đã vào ăn, áo trong đã dày lên
    window: 0, grow: 0, crack: 0, thrombus: 0, embolus: -1, ride: -1, emboluslit: 0, m1: 0, front: 0, back: 0, rescue: 0, pen: 0, core: 0, bleed: 0, strain: 0, pool: 0,
    nerve: 0, cord: 0, cut: 0, block: 0, arms: 0, liftR: 0, liftL: 0, solid: 0, flesh: 0, droop: 0};          // đường vận động, tín hiệu mất từ đâu (block) tới đâu (cut), hai tay, mặt
  // Mỗi vùng não một việc. Tên phần lấy từ lưới giải phẫu; vùng nói và vùng hiểu lời ở phần lớn mọi người nằm bên trái. ZONES có màu trên bản đồ; TASKS là việc của từng phần, đọc lên khi bấm vào.
  const ZONES = [/^Hồi trước trung tâm/, /^Hồi sau trung tâm/, /vùng Broca\), trái/, /vùng Wernicke\), trái/, /^(Rãnh cựa|Hồi chêm|Hồi lưỡi|Cực chẩm) /];
  const TASKS = [[ZONES[0], 'cử động nửa người bên'], [ZONES[1], 'cảm giác nửa người bên'], [ZONES[2], 'nói'], [ZONES[3], 'hiểu lời nói'], [ZONES[4], 'nhìn về bên'], [/^Hồi thái dương ngang/, 'nghe'], [/^(Hồi trán (trên|giữa)|Cực trán)/, 'suy tính, tính nết'], [/^Hồi cạnh hải mã/, 'ghi nhớ'],
    [/tiểu não/, 'giữ thăng bằng'], [/^(Hành não|Cầu não|Trung não)/, 'thở, nuốt, tỉnh táo']];
  const task = text => { const [, what] = TASKS.find(([part]) => part.test(text)) || []; return what ? `${text}: ${what}${/ bên$/.test(what) ? / trái$/.test(text) ? ' phải' : ' trái' : ''}` : text; };
  // Ba cặp động mạch chia nhau nuôi vỏ não. FEEDS: nhánh nào của cây động mạch thuộc cặp nào (1 não trước, 2 não giữa, 3 não sau). LANDS: mỗi hồi não tô theo động mạch mà nó hay chết theo khi mạch tắc, theo bảng 3 của Liu 2023 (1.298 người đột quỵ) và Kim 2019 (1.160 người): 1 não trước, -1 não sau, -.5 là chỗ hai bên tranh nhau; còn lại là của não giữa.
  const FEEDS = [/^(Động mạch (não trước|viền thể chai|quanh thể chai|thông trước)|Các nhánh trán ổ mắt)/, /^(Động mạch (não giữa|đỉnh sau|rãnh|trước trán|trán nền)|Các động mạch đậu vân|Các nhánh (đỉnh|thái dương)|Nhánh (thái dương|tới hồi góc))/, /^Động mạch (não sau|đỉnh chẩm|chẩm (trong|ngoài))/];
  const LANDS = [[1, /^(Hồi trán trên|Tiểu thùy cạnh trung tâm|Hồi đai|Rãnh đai|Hồi thẳng|Rãnh khứu|Hồi trước chêm|Rãnh dưới đỉnh)/], [-1, /^(Rãnh cựa|Hồi chêm|Hồi lưỡi|Cực chẩm|Hồi chẩm thái dương|Hồi cạnh hải mã|Rãnh (bên phụ|đỉnh chẩm))/], [-.5, /^(Hồi chẩm (trên|dưới)|Rãnh chẩm thái dương)/]];
  // Mỗi đỉnh của vỏ não thuộc bao nhiêu phần của não trước, của não sau (rear); feed là hiệu hai số đó, phần còn lại là của não giữa. Làm mượt để ranh giới không gãy theo hồi não. Mặt trong phía sau: nửa trên của não trước, nửa dưới của não sau. Từ rãnh trung tâm ra trước, dải sát đường giữa ở đỉnh đầu, rộng chừng 2,4 cm, cũng của não trước.
  function supplied({position, index, parts, fields}) {
    const n = position.length / 3, home = new Int32Array(n), seen = new Map(), left = new Float32Array(n), near = (v, k) => position[v * 3 + k]; const share = new Float32Array(n * 2); let start = 0;
    for (let v = 0; v < n; v += 1) { const key = (Math.round((position[v * 3] + 2) * 500) * 8192 + Math.round((position[v * 3 + 1] + 2) * 500)) * 8192 + Math.round((position[v * 3 + 2] + 2) * 500), first = seen.get(key); if (first === undefined) seen.set(key, v); home[v] = first === undefined ? v : first; }          // ở mép, đỉnh của hai hồi não nằm trùng chỗ: coi là một, để màu loang qua được
    for (const [name, count] of parts) { const land = (LANDS.find(part => part[1].test(name)) || [0])[0], low = /^(Hồi trước chêm|Rãnh dưới đỉnh)/.test(name) ? .62 : /^Hồi đai/.test(name) ? .50 : -9, half = /trái$/.test(name) ? 1 : 0;
      for (let i = start * 3; i < (start + count) * 3; i += 1) { const v = index[i], y = near(v, 1), z = near(v, 2), own = y < low && z < -.30 ? -1 : land || (y > .62 && Math.abs(near(v, 0)) < .24 && z > -.42 ? 1 : 0); share[home[v] * 2] = Math.max(own, 0); share[home[v] * 2 + 1] = Math.max(-own, 0); left[v] = half; } start += count; }
    // Mỗi lượt, đỉnh nhích nửa đường về trung bình các đỉnh kề. Chỉ cạnh nào hai đầu khác nhau mới phải tính, nên máy yếu cũng nhanh
    const many = new Float32Array(n), sum = new Float32Array(n * 2), ends = new Int32Array(index.length); for (let i = 0; i < index.length; i += 1) { ends[i] = home[index[i]] * 2; many[ends[i] >> 1] += 2; }
    for (let round = 0; round < 10; round += 1) { sum.fill(0); for (let i = 0; i < ends.length; i += 1) { const a = ends[i], b = ends[i % 3 === 2 ? i - 2 : i + 1], fore = share[b] - share[a], rear = share[b + 1] - share[a + 1]; if (fore || rear) { sum[a] += fore; sum[b] -= fore; sum[a + 1] += rear; sum[b + 1] -= rear; } } for (let i = 0; i < sum.length; i += 1) if (sum[i]) share[i] += sum[i] / many[i >> 1] / 2; }
    fields.rear = left.map((_, v) => share[home[v] * 2 + 1]); fields.feed = left.map((_, v) => share[home[v] * 2] - fields.rear[v]); fields.left = left;
  }
  function branches({position, index, parts, fields}) { const feed = fields.feed = new Float32Array(position.length / 3); let start = 0; for (const [name, count] of parts) { const pair = FEEDS.findIndex(part => part.test(name)) + 1; if (pair) for (let i = start * 3; i < (start + count) * 3; i += 1) feed[index[i]] = pair; start += count; } }
  // Bản đồ não: mỗi đỉnh của vỏ não thuộc vùng nào (region) và thuộc bao nhiêu phần (own); ở thân não và tiểu não thì own là tiểu não. Vành đỉnh sát mép mang số của vùng
  // nhưng own bằng 0, để màu tan dần ở mép mà không lẫn sang màu của vùng khác.
  function mapped(cortex, stem) {
    const each = ({index, parts}, act) => { let start = 0; for (const [name, count] of parts) { for (let i = start * 3; i < (start + count) * 3; i += 1) act(name, index[i]); start += count; } };
    const {position, index, fields} = cortex, n = position.length / 3, id = new Float32Array(n), own = new Float32Array(n), known = {};
    each(cortex, (name, v) => { const zone = known[name] = known[name] ?? ZONES.findIndex(part => part.test(name)) + 1; if (!zone) return;
      id[v] = zone; own[v] = Math.max(own[v], name.startsWith('Hồi thái dương trên') ? clamp((-.10 - position[v * 3 + 2]) / .12) : 1); });          // vùng Wernicke chỉ là phần sau của hồi thái dương trên
    const wide = id.slice(); for (let i = 0; i < index.length; i += 3) { const near = [index[i], index[i + 1], index[i + 2]], zone = Math.max(...near.map(v => id[v])); if (zone) near.forEach(v => { wide[v] = wide[v] || zone; }); }
    Object.assign(fields, {region: wide, own}); stem.fields.own = new Float32Array(stem.position.length / 3); each(stem, (name, v) => { if (/tiểu não/.test(name)) stem.fields.own[v] = 1; });
  }
  const dressed = look => ({...REST, flesh: .88 * (look.trunk || 0), ...look});          // thấy cả thân thì mặt, vai, tay có da thật; cảnh nhìn vào trong tim hay mạch cổ thì để trong
  const EXACT = new Set(['embolus', 'ride', 'rescue', 'cut', 'block', 'liftR', 'liftL', 'droop', 'gate', 'chip', 'ward', 'scan', 'job']);          // không trộn với cảnh trước
  // Cả cơ thể: cơ quan được nhắc tới thì rõ và sáng lên, phần còn lại lùi thành bóng, mạch máu vẫn thấy.
  function body(focus = [], more = {}) {
    const look = {skin: .75, trunk: 1, cortex: 1, stem: 1, heart: 1, face: .35, heartHot: focus.includes('heart') ? 1 : 0, brainHot: focus.includes('brain') ? 1 : 0, adrenalHot: focus.includes('adrenal') ? 1 : 0};
    for (const name of ORGANS) {
      const on = focus.includes(name) || (name === 'kidney' && focus.includes('adrenal'));
      look[name] = 1; look[name + 'Hot'] = focus.includes(name) ? 1 : 0;
      look[name + 'Dim'] = !focus.length || on || name === 'belly' ? 0 : name === 'vein' ? .2 : 1;
    }
    return {...look, ...more};
  }

  // Lưới gốc nhìn sát thì lộ góc cạnh: chỗ nào lệch khỏi mặt cong quá mức này thì thêm đỉnh. [lệch, số lượt]; 1 đơn vị là 100 mm.
  const ROUND = {cortex: [.002, 1], skull: [.004, 1], artery: [.0006, 1], other: [.001, 2]};
  // Mặt, tai và bàn tay có nét nhỏ thì giữ nguyên lưới gốc; đỉnh đầu, cổ, vai và thân thì là cho phẳng.
  const FACE = (x, y, z) => Math.max(span(z, .30, .55) * span(y, -1.25, -1.05) * (1 - span(y, .22, .42)), span(Math.abs(x), .60, .70) * span(y, -.75, -.6) * (1 - span(y, .15, .3)), span(Math.abs(x), 1.7, 1.9) * (1 - span(y, -6.2, -5.9)));
  const HAND = [-2.5, -6.5, 0];          // cẳng tay phải, chỗ nhãn chỉ vào
  // Dấu vết của bệnh trên cơ quan. Người có nhiều bệnh thì mang đủ các dấu vết này trong suốt phim gộp.
  const MARKS = ['tar', 'swollen', 'fatty', 'worn', 'fat', 'dead', 'coronary', 'aged', 'quiver', 'uneven', 'scar', 'healed'];
  // Vừa hút thuốc vừa viêm phổi mạn: đang nói tới điều nào thì thấy rõ điều đó.
  const lungs = ({tar = 0, swollen = 0}, key = '') => tar > .5 && swollen ? key === 'copd' ? {tar: .5, swollen: .62} : {swollen: .12} : {};
  // Thứ trôi trong máu, gọi tên kèm màu của hạt.
  const NAMED = {fat: 'mỡ (vàng)', sugar: 'đường (trắng)', smoke: 'khói (sẫm)', inflame: 'chất viêm (cam)', salt: 'muối (xanh nhạt)', hormone: 'hormone (tím)', dust: 'bụi mịn (nâu)'};

  // Vị trí theo chiều dài trên một đường gấp khúc, kèm bán kính và giá trị "dòng máu" tại đó.
  function track(T, points, radii, flows) {
    const curve = new T.CatmullRomCurve3(points.map(p => new T.Vector3(...p)), false, 'centripetal');
    curve.arcLengthDivisions = 800;
    const at = [0];
    for (let i = 1; i < points.length; i += 1) at.push(at[i - 1] + Math.hypot(...points[i].map((v, k) => v - points[i - 1][k])));
    const scale = curve.getLength() / at[at.length - 1];
    const pick = values => s => {
      const x = s / scale;
      let i = 1;
      while (i < at.length - 1 && at[i] < x) i += 1;
      return mix(values[i - 1], values[i], clamp((x - at[i - 1]) / (at[i] - at[i - 1])));
    };
    return {curve, at: at.map(v => v * scale), radius: pick(radii), flow: pick(flows)};
  }

  class Mechanism {
    constructor(host, T, anatomy, options = {}, now = true) {
      this.work = this.construct(host, T, anatomy, options);
      if (now) for (const _ of this.work);
    }

    // Dựng hình mất gần một giây trên máy tính, vài giây trên điện thoại rẻ. Mở bằng hàm này thì dựng từng đoạn ngắn, giữa hai đoạn trả máy lại cho người xem,
    // nên trang vẫn cuộn và bấm được trong lúc chờ.
    static async open(host, T, anatomy, options = {}) {
      const it = new Mechanism(host, T, anatomy, options, false), {port1, port2} = new MessageChannel();
      for (const _ of it.work) await new Promise(done => { port1.onmessage = done; port2.postMessage(0); });
      port1.close(); return it;
    }

    * construct(host, T, anatomy, options) {
      Object.assign(this, {host, T, options, inset: 0});
      this.canvas = host.querySelector('canvas');
      this.renderer = new T.WebGLRenderer({canvas: this.canvas, antialias: true, alpha: true, powerPreference: 'high-performance', preserveDrawingBuffer: !!options.keep});
      this.renderer.toneMapping = T.ACESFilmicToneMapping;
      this.renderer.toneMappingExposure = 1.02;
      this.scene = new T.Scene();
      this.camera = new T.PerspectiveCamera(28, 1, .02, 40);
      this.scene.add(this.camera);
      yield;
      this.light();
      yield;
      yield* this.build(anatomy);
      this.state = {...REST};
      this.from = {...REST};
      this.pose = {x: 0, y: -2.3, z: 0, az: 34, el: 5, w: 4.7, h: 8.6};
      this.fromPose = {...this.pose};
      this.user = {az: 0, el: 0, zoom: 0};
      this.time = 0; this.entered = 0; this.beat = 0; this.fill = 0; this.air = 0; this.minutes = null; this.paused = false;
      this.trails = new Map(); this.agents = new Map();
      this.hand = new T.Vector3(...HAND); this.palm = this.hand.clone();
      this.steps = this.script();
      yield;
      this.labels = [];
      this.bind();
      this.resize();
      this.go('co-the', null, true);
    }

    light() {
      const {T, scene, camera} = this;
      // Phòng chụp nhỏ: vài tấm sáng quanh vật thể, để bề mặt ướt có phản chiếu thật.
      const room = new T.Scene(), panel = (w, h, x, y, z, power, tint) => {
        const m = new T.Mesh(new T.BoxGeometry(w, h, .1), new T.MeshBasicMaterial({color: new T.Color(tint).multiplyScalar(power)}));
        m.position.set(x, y, z); m.lookAt(0, 0, 0); room.add(m);
      };
      room.add(new T.Mesh(new T.SphereGeometry(20, 24, 16), new T.MeshBasicMaterial({color: '#24363b', side: T.BackSide})));
      panel(7, 5, -6, 8, 6, 9, '#ffffff'); panel(4, 8, 10, 2, 2, 4, '#dff3f5'); panel(9, 3, 0, -9, 3, 1.2, '#ffd9c8'); panel(5, 5, 2, 3, -10, 3.5, '#a8dfe6');
      const pmrem = new T.PMREMGenerator(this.renderer);
      scene.environment = pmrem.fromScene(room, .03).texture;
      scene.environmentIntensity = .46;
      const key = new T.DirectionalLight('#fff1e6', 2), rim = new T.DirectionalLight('#8fdbe6', 1.3);
      key.position.set(-2.2, 3, 3.5); rim.position.set(3, 1.5, -4);
      camera.add(key, rim, key.target, rim.target); Object.assign(this, {sun: key, moon: rim, day: [key.color.clone(), rim.color.clone()], dark: [new T.Color('#7f9fe0'), new T.Color('#a9c8ff')]});
      key.target.position.set(0, 0, -5); rim.target.position.set(0, 0, -5);
    }

    * build({groups, lines, stop}) {
      const {T, scene} = this, one = value => ({value});
      this.spreadFork(groups.artery, lines.eca);
      const seams = this.joinAorta(groups.artery);
      this.without(groups.artery, 'Các động mạch đậu vân trái');
      { let start = 0; const {index, parts, fields: {kind}} = groups.artery; for (const [name, count] of parts) { if (/^Động mạch (đốt sống|nền|tiểu não|não sau)/.test(name)) for (let i = start * 3; i < (start + count) * 3; i += 1) kind[index[i]] = name === 'Động mạch tiểu não sau dưới trái' ? 7 : 6; start += count; } }          // mạch nuôi phần sau của não: 6; nhánh bị tắc: 7
      groups.artery.fields.girth = girth(groups.artery);
      yield;
      this.renal(groups);
      yield;
      const geometry = ({position, index, fields}) => {
        const g = new T.BufferGeometry();
        g.setAttribute('position', new T.BufferAttribute(position, 3));
        g.setIndex(new T.BufferAttribute(index, 1));
        for (const [key, values] of Object.entries(fields)) g.setAttribute(key, new T.BufferAttribute(values, 1));
        g.computeVertexNormals();
        return g;
      };
      this.u = {uCloud: one(cloudTexture(T)), uNet: one(netTexture(T)), uTime: one(0), uBeat: one(0), uBreath: one(0), uPress: one(0), uHarm: one(0), uHard: one(0), uAged: one(0), uSupple: one(0), uWhole: one(0),
        uStop: one(stop), uFront: one(0), uBack: one(0), uOpen: one(new T.Vector4(9, 9, 9, 9)), uCutA: one(new T.Vector4()), uCutB: one(new T.Vector4()), uCutC: one(new T.Vector4()), uCutD: one(new T.Vector4()), uArtery: one(1), uQuiet: one(0), uFocus: one(0), uFace: one(1), uFork: one(new T.Vector4()), uStrain: one(0),
        uPen: one(0), uCore: one(0), uGhost: one(0), uCortex: one(1), uRegion: one(new T.Vector3()), uFeed: one(0), uApart: one(0), uBrainHot: one(0), uHind: one(0), uFlood: one(0), uDeep: one(1), uSlab: one(0), uScan: one(9), uScar: one(0), uHealed: one(0), uRelearn: one(0), uBleed: one(new T.Vector3(...BLEED)),
        uHeart: one(1), uHeartGhost: one(0), uHeartHot: one(0), uForce: one(1), uDead: one(0), uApex: one(new T.Vector3()), uCoronary: one(0), uPinch: one(new T.Vector3()), uQuiver: one(0), uShell: one(0), uSlice: one(0), uLung: one(0), uNick: one(0), uPlane: one(new T.Vector4(0, 0, 0, 9))};
      yield;
      const u = this.u, pick = (...names) => Object.fromEntries(names.map(name => [name, u[name]]));
      const facing = 'float face = abs(dot(normalize(normal), normalize(vViewPosition)));';
      const ghost = (strength, alpha, glass = '.05 + .75 * pow(1. - face, 2.4)') => `${facing} gl_FragColor.a *= ${alpha} * mix(1., ${glass}, ${strength});`;
      // Cơ quan đang mờ: ghi độ sâu của nó trước, để chỉ còn lớp vỏ ngoài cùng, không chồng nhiều lớp như kính vỡ.
      const only = {colorWrite: false, depthWrite: true, polygonOffset: true, polygonOffsetFactor: 1.5, polygonOffsetUnits: 2};
      const veil = (mesh, material) => { const first = new T.Mesh(mesh.geometry, material); first.renderOrder = mesh.renderOrder - .1; first.userData.skip = true; mesh.add(first); return first; };
      const coarse = clamp(900 / (this.host.clientWidth || 900), 1, 2.2);          // màn hình nhỏ thì cần ít đỉnh hơn mà nhìn vẫn tròn: điện thoại đỡ phải vẽ
      const heat = strength => `gl_FragColor.rgb += ${strength} * vec3(.90, .32, .09) * (pow(1. - face, 2.6) * .95 + .035) * (.8 + .2 * sin(uTime * 3.4));`;
      const blank = (mesh, ...keys) => { const none = new T.BufferAttribute(new Float32Array(mesh.geometry.attributes.position.count), 1); for (const key of keys) mesh.geometry.setAttribute(key, none); };          // chỗ dành cho bản đồ não, chart() điền sau
      const add = (name, material) => {
        const [gap, rounds] = ROUND[name] || ROUND.other;
        groups[name] = curve(groups[name], gap * coarse, rounds);
        const mesh = new T.Mesh(geometry(groups[name]), material);
        mesh.userData.parts = groups[name].parts; mesh.userData.layer = name;
        scene.add(mesh);
        return mesh;
      };

      const halved = `if (uSlab > .5 && v_at.z > ${CORONAL.toFixed(3)}) discard; gl_FragColor.a *= 1. - 2. * uSlab * step(${CORONAL.toFixed(3)}, v_at.z);`;          // bỏ nửa trước của não
      this.artery = add('artery', tinted(T, {color: '#ffffff', roughness: .38, clearcoat: .6, transparent: true,
        move: 'transformed += objectNormal * (uPress + uSupple * smoothstep(.05, .10, girth)) * girth * beatAt(flow) * (kind > .5 && kind < 1.5 ? .4 : 1.);',
        after: `float edge = 1. - abs(dot(normalize(normal), normalize(vViewPosition)));
          bool face = v_kind > .5 && v_kind < 1.5, trunk = v_kind > 1.5 && v_kind < 2.5, middle = v_kind > 2.5 && v_kind < 4.5;
          float quiet = uFocus > 4.5 ? uQuiet * smoothstep(.10, .24, distance(v_at, vec3(0., .09, .26))) : uFocus > 3.5 ? uQuiet * step(v_kind, 5.5) : (trunk || (middle && uFocus > 1.5)) ? (uFocus > 2.5 && v_kind > 3.5 ? uQuiet * .8 : 0.) : uQuiet * (1. - twin);       // mạch đang nói tới giữ nguyên, mạch khác lùi thành bóng; focus 3: chỉ nói tới thân mạch và các mạch nhỏ nằm sâu; focus 4: chỉ nói tới mạch nuôi phần sau của não; focus 5: chỉ nói tới mạch quanh động mạch thông trước
          // Tim mờ đi thì gốc động mạch chủ cũng mờ dần vào trong tim, không hiện mép hở của lưới
          float low = mix(v_kind > 4.5 && v_kind < 5.5 ? smoothstep(-3.05, -2.55, v_at.y) : smoothstep(-4.4, -3.3, v_at.y), 1., uWhole);
          gl_FragColor.a *= uArtery * low * mix(1., smoothstep(.35, 1.1, v_flow), uHeartGhost) * (face ? max(uFace, twin) : 1.) * mix(1., .035 + .42 * edge * edge, quiet);
          ${halved} gl_FragColor.a *= mix(1., smoothstep(-.42, -.22, v_at.y), uSlab);          // não bổ đôi thì chỉ còn mạch sát nền não
          if (gl_FragColor.a < .012) discard;`}, {flow: 1, kind: 1, root: 1, girth: 1, feed: 1},
      pick('uSlab', 'uCloud', 'uTime', 'uBeat', 'uPress', 'uSupple', 'uAged', 'uWhole', 'uStop', 'uFront', 'uBack', 'uOpen', 'uCutA', 'uCutB', 'uCutC', 'uCutD', 'uArtery', 'uQuiet', 'uFocus', 'uFace', 'uFork', 'uHeartGhost', 'uHind', 'uFeed', 'uApart'), `
        int kind = int(v_kind + .5);
        // Đoạn mạch đang mở thì lưới gốc nhường chỗ: cắt bằng hai mặt phẳng vuông góc với mạch, để chỗ nối là một vòng tròn, không hở hình chữ V
        if (kind == 2 && v_flow > uOpen.x && v_flow < uOpen.y && dot(v_at, uCutA.xyz) > uCutA.w && dot(v_at, uCutB.xyz) < uCutB.w) discard;
        if (kind == 3 && v_flow > uOpen.z && v_flow < uOpen.w && dot(v_at, uCutC.xyz) > uCutC.w && dot(v_at, uCutD.xyz) < uCutD.w) discard;
        if (kind == 1 && uFork.w > 0. && v_root < 0.) discard;       // gốc cảnh ngoài nằm trong thành mạch đang mở
        float after = (kind == 4 || (kind == 3 && v_flow > uStop)) ? (1. - smoothstep(uFront - .5, uFront, v_flow - uStop)) * smoothstep(uBack - .5, uBack, v_flow - uStop + .001) : kind == 7 ? smoothstep(0., .25, uHind) : 0.;
        // Động mạch cảnh ngoài ở ngay chỗ chia đôi: phải thấy rõ khi nói về chỗ đó
        float twin = kind == 1 && uFork.w > 0. ? 1. - smoothstep(uFork.w * .6, uFork.w, distance(v_at, uFork.xyz)) : 0.;
        vec3 red = kind == 1 ? mix(vec3(.30, .075, .065), vec3(.62, .035, .028), twin) : vec3(.62, .035, .028);
        red = mix(red, vec3(.60, .42, .27), uAged * smoothstep(.43, .57, cloud(v_at * 2.6)) * .85);       // thành mạch già: ngả vàng, có mảng vôi
        float beat = beatAt(v_flow);
        if (uApart > .04 && v_feed > .5 && v_at.x > .012) discard;
        if (uFeed > 0.) { int pair = int(v_feed + .5); red = mix(red, pair == 1 ? vec3(.06, .56, .48) : pair == 2 ? vec3(.86, .12, .16) : pair == 3 ? vec3(.92, .52, .04) : red * .55, uFeed); }
        red += vec3(.75, .20, .13) * beat * (1. - .7 * uFeed) * (kind == 1 ? .18 : .55) * (1. - after) * (1. + uPress * 9.);
                diffuseColor.rgb = mix(red, vec3(.115, .055, .10), after);`));
      blank(this.artery, 'feed'); this.artery.renderOrder = 1; this.weld(this.artery.geometry, seams);
      yield;

      this.cortex = add('cortex', tinted(T, {color: '#ffffff', roughness: .52, clearcoat: .32, clearcoatRoughness: .45, transparent: true,
        // Vết cũ: mô chết được dọn đi, để lại một hố có dịch. Các nếp não ở đó xẹp xuống thành một mặt trơn, thấp hơn chung quanh chừng 1 cm; mạch máu vẫn bắc ngang ở trên
        move: `transformed.y += left * uApart * 2.6; if (uHealed > 0.) { float gone = uHealed * smoothstep(1. - uScar, 1.075 - uScar, harm); vec3 mid = vec3(0., .32, 0.), way = position - mid, wide = vec3(.62, .62, .85); transformed = mix(transformed, mid + way / length(way / wide) * (.815 + .012 * sin(position.y * 31. + 2. * sin(position.z * 17.)) * sin(position.z * 27.)), gone);
          vNormal = normalize(mix(vNormal, normalMatrix * normalize(way / (wide * wide)), gone * .94)); }`,
        relief: '-uHealed * .085 * smoothstep(1. - uScar, 1.075 - uScar, v_harm)',
        after: ghost('uGhost', 'uCortex', '.07 + 1.35 * pow(1. - face, 2.)') + heat('uBrainHot') + halved}, {ao: 1, harm: 1, region: 1, own: 1, feed: 1, rear: 1, left: 1}, pick('uFeed', 'uApart', 'uSlab', 'uPen', 'uCore', 'uGhost', 'uCortex', 'uRegion', 'uTime', 'uBrainHot', 'uFlood', 'uScan', 'uScar', 'uHealed', 'uRelearn'), `
        float deep = smoothstep(.12, .8, v_ao); if (uApart > 0.) deep = mix(deep, smoothstep(.62, 1., v_ao) * .8, uApart * smoothstep(-.20, -.08, v_at.x) * (1. - v_left));          // nửa kia đã nhấc đi thì khe giữa hai bán cầu không còn tối
        vec3 skin = mix(vec3(.74, .43, .36), vec3(.21, .045, .042), deep);
        float shot = smoothstep(.02, -.02, v_at.y - uScan), pen = shot * smoothstep(1. - uPen, 1.03 - uPen, v_harm), core = shot * smoothstep(1. - uCore, 1.03 - uCore, v_harm);          // máy chụp quét tới đâu thì thấy tới đó
        if (uApart > .99 && v_left > .5) discard;
        if (uFeed > 0.) { vec3 part = pow(max(vec3(1. - v_feed - 2. * v_rear, v_feed + v_rear, v_rear), 0.), vec3(4.)); part /= part.x + part.y + part.z + .0001; skin = mix(skin, (part.x * vec3(.97, .25, .26) + part.y * vec3(.14, .68, .60) + part.z * vec3(.97, .68, .20)) * mix(1., .30, deep), uFeed * .74); }          // ai nuôi vùng nào: não trước xanh, não giữa đỏ, não sau vàng
        if (uRegion.x > 0.) { int zone = int(v_region + .5); float turn = v_region / 6., mine = uRegion.y < .5 ? 1. : uRegion.y < 1.5 ? step(v_region, 2.5) : uRegion.y < 2.5 ? step(2.5, v_region) * step(v_region, 4.5) : step(4.5, v_region), lit = v_own * smoothstep(turn - .14, turn, uRegion.x) * mix(.12, 1., mine);          // bản đồ não: các vùng sáng lên lần lượt; đang nói tới nhóm nào thì nhóm khác lùi đi
          vec3 tone = zone == 1 ? vec3(.98, .36, .16) : zone == 2 ? vec3(.98, .68, .16) : zone == 3 ? vec3(.16, .56, .92) : zone == 4 ? vec3(.14, .74, .62) : vec3(.62, .40, .96);
          skin = mix(mix(skin, vec3(dot(skin, vec3(.36))) * vec3(1.06, .98, .96), .34 * uRegion.x), tone * mix(1., .30, deep), lit * .84);
          float spread = uRegion.z * 1.36 - .36 * (.5 + .5 * grain(v_at * 12.)), rot = v_own * mine * step(0., v_at.x) * smoothstep(0., .16, spread) * (1. - smoothstep(.35, .65, v_feed + v_rear));          // phần lo chân ở đỉnh đầu do não trước nuôi: tắc não giữa thì phần đó còn
          skin = mix(skin, mix(vec3(.075, .05, .07), vec3(.02, .013, .022), deep), rot * .96) + vec3(.50, .24, .08) * pow(rot * (1. - rot) * 4., 3.) * .5; }
        skin = mix(skin, mix(vec3(.27, .235, .42), vec3(.07, .045, .13), deep), pen * .94);
        skin = mix(skin, mix(vec3(.075, .05, .07), vec3(.02, .013, .022), deep), core * .96);
        skin += vec3(.50, .24, .08) * pow(core * (1. - core) * 4., 3.) * .38;
        if (uScar > 0.) { float old = smoothstep(1. - uScar, 1.03 - uScar, v_harm), wall = old * (1. - smoothstep(1.02 - uScar, 1.11 - uScar, v_harm)), grit = grain(v_at * 9.) * .7 + grain(v_at * 27.) * .4;          // sẹo: vàng nâu nhạt, bóng ướt, thành hố tối hơn
          skin = mix(skin, mix(mix(vec3(.075, .05, .07), vec3(.02, .013, .022), deep), mix(vec3(.80, .54, .27), vec3(.46, .25, .11), clamp(grit, 0., 1.)) * (1. - .74 * wall), uHealed), old * .97);
          float ring = smoothstep(.76 - uScar, .90 - uScar, v_harm) * (1. - smoothstep(.985 - uScar, 1.01 - uScar, v_harm)), wave = .5 + .5 * sin(uTime * 2.6 - (1. - v_harm) * 26.); skin = mix(skin, vec3(.30, .86, .74), uRelearn * ring * (.14 + .46 * wave) * (1. - .55 * deep)); }
        if (uFlood > 0.) { float sunk_ = smoothstep(.10, .62, v_ao), far = length((v_at - vec3(0., .10, .24)) * vec3(1., .86, .80)) + .20 * grain(v_at * 5.) + .06 * grain(v_at * 17.), wet = smoothstep(0., .26, uFlood * 1.30 - far); skin = mix(skin, mix(vec3(.50, .028, .030), vec3(.17, .004, .010), sunk_), wet * mix(mix(.86, .30, smoothstep(.25, .95, far)), 1., sunk_)); }
        diffuseColor.rgb = skin + vec3(1., .20, .10) * 1.6 * exp(-pow((v_at.y - uScan) / .024, 2.));`));
      blank(this.cortex, 'region', 'own', 'feed', 'rear', 'left'); this.cortex.renderOrder = 3;
      yield;
      this.brainVeil = veil(this.cortex, new T.MeshBasicMaterial({...only, transparent: true}));
      yield;
      this.stem = add('stem', tinted(T, {color: '#ffffff', roughness: .55, clearcoat: .25, transparent: true, after: ghost('uGhost', 'uCortex') + halved}, {ao: 1, own: 1}, pick('uSlab', 'uGhost', 'uCortex', 'uHind', 'uFlood', 'uRegion', 'uApart'),
        `diffuseColor.rgb = mix(vec3(.66, .38, .31), vec3(.18, .04, .038), smoothstep(.1, .8, v_ao) * (1. - .8 * uApart * step(0., v_at.x)));
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.42, .78, .26) * mix(1., .30, smoothstep(.1, .8, v_ao)), v_own * smoothstep(.86, 1., uRegion.x) * mix(1., .12, step(.5, uRegion.y)) * .80);          // tiểu não trên bản đồ não
        // Vùng của động mạch tiểu não sau dưới trái: mặt sau dưới của bán cầu tiểu não. Tím là đang đói máu, đen là đã chết, lan từ giữa ra
        if (uHind > 0.) { float deep = smoothstep(.1, .8, v_ao), far = length((v_at - vec3(.24, -.31, -.50)) / vec3(.27, .20, .31)) + .13 * grain(v_at * 13.), own = smoothstep(1.02, .92, far) * smoothstep(.012, .030, v_at.x), pale = own * smoothstep(0., .35, uHind - .25 * far), core = own * smoothstep(0., .22, uHind * 1.25 - .28 - .72 * far);
          vec3 skin = mix(diffuseColor.rgb, mix(vec3(.27, .235, .42), vec3(.07, .045, .13), deep), pale * .94); diffuseColor.rgb = mix(skin, mix(vec3(.075, .05, .07), vec3(.02, .013, .022), deep), core * .96); }
        if (uFlood > 0.) { float sunk_ = smoothstep(.05, .6, v_ao), far = length((v_at - vec3(0., .10, .24)) * vec3(1., .86, .80)) + .20 * grain(v_at * 5.) + .06 * grain(v_at * 17.), wet = smoothstep(0., .26, uFlood * 1.30 - far); diffuseColor.rgb = mix(diffuseColor.rgb, mix(vec3(.50, .028, .030), vec3(.17, .004, .010), sunk_), wet * mix(mix(.86, .30, smoothstep(.25, .95, far)), 1., sunk_)); }`));
      blank(this.stem, 'own'); this.stem.renderOrder = 2;
      // Mất nửa tầm nhìn: người xem thấy đúng như người bệnh thấy, nửa bên phải của khung hình tối đen
      const whole = new T.BufferGeometry(); whole.setAttribute('position', new T.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
      this.blind = new T.Mesh(whole, new T.ShaderMaterial({transparent: true, depthTest: false, depthWrite: false, uniforms: {uGone: one(0)}, vertexShader: 'varying float vAt; void main() { vAt = position.x; gl_Position = vec4(position.xy, 0., 1.); }',
        fragmentShader: 'uniform float uGone; varying float vAt; void main() { gl_FragColor = vec4(.003, .010, .014, uGone * smoothstep(-.015, .045, vAt)); }'}));
      Object.assign(this.blind, {frustumCulled: false, renderOrder: 90, visible: false}); this.blind.userData.skip = true; scene.add(this.blind);
      yield;

      // Tim: tâm thất xoắn và bóp theo nhịp, trừ vùng cơ đã chết (vùng đó phình ra); mạch vành có thể có một chỗ hẹp. Tâm nhĩ bóp ngay
      // trước tâm thất; khi rung nhĩ thì thôi bóp, chỉ còn run và có sóng điện chạy loạn.
      this.bareHeart = groups.heart;          // lưới tim lúc chưa làm mịn, để dành cho openHeart
      groups.heart = this.lungArteries(smooth(groups.heart, name => /^(Tâm thất|Tâm nhĩ trái|Thân động mạch phổi)/.test(name)));
      yield;
      this.rooms(groups.heart); this.lard(groups.heart);
      yield;
      const HEART = {ao: 1, kind: 1, room: 1, fat: 1}, know = pick('uCloud', 'uLung', 'uHeart', 'uHeartGhost', 'uHeartHot', 'uTime', 'uBeat', 'uForce', 'uDead', 'uApex', 'uCoronary', 'uPinch', 'uQuiver', 'uShell', 'uSlice', 'uPlane'),
        hide = 'if (uShell > .5 && (v_room < -.5 || (v_room > .5 && v_room < 1.5))) discard;',           // tim trái đang vẽ riêng, bổ dọc
        move = `float gone = uDead * smoothstep(.38, .2, distance(position, uApex)), pull = squeeze() * uForce * smoothstep(-2.62, -3.05, position.y) * (kind > 1.5 ? .4 : 1.) * (1. - gone);
          vec3 mid = vec3(.3, -3.1, .28), d = transformed - mid; float turn = pull * .10;
          d.xz = mat2(cos(turn), -sin(turn), sin(turn), cos(turn)) * d.xz;
          transformed = mid + d * (1. - vec3(.085, .05, .085) * pull) + objectNormal * gone * squeeze() * .022;
          if (kind > 1.5) transformed.z -= .24 * uLung * smoothstep(-.20, -.44, position.x);          // phổi phải đang bổ: động mạch chìm vào mặt cắt
          if (kind < .5) transformed += objectNormal * .006 * fat * (1. - uHeartGhost);
          else if (kind < 1.5) transformed += normalize(position - mid) * .004 * (1. - uHeartGhost) - objectNormal * .0078 * uCoronary * fat;
          if (room > .5) transformed = mix(transformed, room < 1.5 ? vec3(.21, -2.91, -.03) : vec3(-.14, -3., .24), .07 * kick() * (1. - uQuiver)) + objectNormal * uQuiver * .010 * shiver(position);`;
      this.heart = add('heart', tinted(T, {color: '#ffffff', roughness: .42, clearcoat: .55, transparent: true, move, relief: 'lard * (.005 + lump * .010) + fibre * .0024 * (1. - lard)',
        after: ghost('uHeartGhost', 'uHeart') + 'if (v_kind > 1.5) gl_FragColor.a *= 1. - v_fat; else gl_FragColor.a *= 1. - uSlice * step(uPlane.w, dot(v_at, uPlane.xyz)); gl_FragColor.a *= 1. - uShell * step(uPlane.w, dot(v_at, uPlane.xyz));' + heat('uHeartHot')}, HEART, know, `${hide}
        float shade = smoothstep(.1, .8, v_ao), blot = cloud(v_at * 5.), away = 9., gone = 0.;
        if (uDead > .001) { away = distance(v_at, uApex) + (cloud(v_at * 3.) - .5) * .16; gone = uDead * smoothstep(.37, .27, away); }
        // Thớ cơ lớp ngoài chạy chếch từ đáy tim xuống mỏm, vòng dần sang trái; mỡ vàng phủ các rãnh, quanh mạch vành
        vec3 base = v_at - vec3(0., -2.7, .02), axle = normalize(uApex - vec3(0., -2.7, .02)), side = normalize(cross(axle, vec3(.6, 0., .8)));
        float down = dot(base, axle), turn = atan(dot(base, cross(side, axle)), dot(base, side)), fibre = texture2D(uCloud, vec2(turn * .95493 - down * 1.3, down * .19)).r, lump = cloud(v_at * 10.);
        float lard = v_kind > .5 ? 0. : smoothstep(.40, .66, v_fat + (blot - .5) * .26) * (1. - uHeartGhost) * (1. - uCoronary * smoothstep(.17, .07, distance(v_at, uPinch)));
        vec3 muscle = mix(vec3(.44, .055, .046), vec3(.12, .010, .010), shade) * (.86 + .28 * blot) * (v_kind > .5 ? 1. : .74 + .52 * fibre);
        if (v_kind > .5 && v_kind < 1.5) muscle = mix(vec3(.60, .07, .045), mix(vec3(.82, .10, .04), vec3(1., .72, .22), v_fat), uCoronary);
        if (v_kind > 1.5 && v_kind < 2.5) muscle = mix(vec3(.12, .16, .40), vec3(.03, .035, .12), shade);
        muscle = mix(muscle, mix(vec3(.37, .34, .33), vec3(.10, .085, .09), shade), gone * .95);
        muscle += vec3(.9, .30, .08) * uDead * smoothstep(.27, .34, away) * smoothstep(.42, .35, away) * .45;
        muscle = mix(muscle, mix(vec3(.72, .385, .135), vec3(.32, .12, .04), shade) * (.62 + .72 * lump), lard * .95);
        muscle += vec3(1., .62, .20) * uQuiver * smoothstep(.4, .7, v_room) * wander(v_at) * .85;
        diffuseColor.rgb = muscle;`));
      this.heart.renderOrder = 1.5;                                            // sau động mạch, để gốc động mạch chủ vẫn thấy qua quả tim mờ
      this.heartVeil = veil(this.heart, tinted(T, {...only, transparent: true, plain: true, move}, HEART, know, hide));
      yield;
      this.deep = add('deep', tinted(T, {color: '#ffffff', roughness: .6, clearcoat: .15, transparent: true, after: 'gl_FragColor.a *= uDeep;'}, {ao: 1}, pick('uDeep'),
        'diffuseColor.rgb = mix(vec3(.42, .27, .26), vec3(.14, .06, .06), smoothstep(.1, .8, v_ao));'));
      this.deep.renderOrder = 2; scene.add(this.midline = this.between());
      yield;

      // Cơ quan trong thân người. extra: đại lượng riêng của cơ quan đó (phổi ám khói, gan nhiễm mỡ, thận hỏng...).
      this.organ = {};
      const flesh = (name, order, light, dark, {kind = false, extra = [], move = '', paint = '', bumps = '', solid = '1.', before = '', shadow = '.02 + .34 * pow(1. - face, 2.2)', look = {}} = {}) => {
        const own = this.organ[name] = {uShow: one(1), uDim: one(0), uHot: one(0), ...Object.fromEntries(extra.map(key => [key, one(0)]))};
        this[name] = add(name, tinted(T, {color: '#ffffff', roughness: .46, clearcoat: .4, transparent: true, ...look, move, bumps,
          after: `${facing} ${before} gl_FragColor.a *= uShow * mix(${solid}, ${shadow}, uDim); if (gl_FragColor.a < .012) discard;` + heat('hot')},
        kind ? {ao: 1, kind: 1} : {ao: 1}, {...pick('uCloud', 'uTime', 'uBeat', 'uBreath', 'uLung'), ...(bumps ? pick('uNet') : {}), ...own}, `float shade = smoothstep(.08, .8, v_ao), hot = uHot;
          vec3 tone = mix(vec3(${light}), vec3(${dark}), shade); ${paint} diffuseColor.rgb = tone;`));
        this[name].renderOrder = order;
      };
      const breathe = BREATHE;
      const opened = side => `float front = ${side} * ${keep(CARINA)}; if (front * uHalf > .5) discard; gl_FragColor.a *= 1. - 2. * uHalf * front;`;
      flesh('lung', 4, '.82, .47, .44', '.40, .12, .12', {extra: ['uTar', 'uSwollen', 'uHalf'], move: breathe, look: {side: T.DoubleSide, forceSinglePass: true, roughness: .5},
        bumps: '(1. - net(v_at * 1.25).x) * mix(.0055, .0022, uHalf)',
        solid: 'mix(.34 + .46 * pow(1. - face, 1.5), mix(.96, .24 + .5 * pow(1. - face, 2.), open), max(uTar, uSwollen))',
        // Phổi tắc nghẽn: chỗ mặt phổi che ngang cây phế quản (nhìn từ đâu cũng vậy) thì mở ra, để thấy đường thở viêm và hẹp bên trong
        before: `if (!gl_FrontFacing) { if (max(uTar, uSwollen) < .5) discard; gl_FragColor.rgb *= .30; }          // khe giữa hai thuỳ: thấy vách trong tối, không thấy nền phía sau
          ${opened('step(v_at.x, .03)')} vec3 ray = normalize(v_at - cameraPosition); float reach = (-.2 - v_at.z) / ray.z; vec3 through = v_at + ray * reach;
          float open = (1. - uHalf) * smoothstep(.8, 1., uSwollen) * smoothstep(.15, .35, abs(ray.z)) * step(0., reach) * (1. - smoothstep(.62, 1., length((through.xy - (v_at.x > 0. ? vec2(.68, -2.95) : vec2(-.52, -2.92))) / vec2(.40, .66))));`,
        paint: `float big = cloud(v_at * 1.05), small = cloud(v_at * 4.2); vec2 lobule = net(v_at * 1.25);      // than bụi đọng nhiều nhất ở vách giữa các tiểu thùy
          float wall = smoothstep(.25, .95, lobule.x), heavy = smoothstep(.28, .74, big * .68 + lobule.y * .14 + small * .18);
          tone = mix(tone * (.92 + .10 * lobule.y + .06 * small), vec3(.42, .11, .10), wall * .22);
          tone = mix(tone, mix(vec3(.225, .105, .10), vec3(.062, .036, .040), heavy), uTar * .94);
          tone = mix(tone, vec3(.007, .006, .008), clamp(uTar * (wall * (.38 + .55 * heavy) + smoothstep(.52, .84, big * .55 + small * .55) * .80), 0., .97));
          tone = mix(tone, mix(vec3(.40, .12, .115), vec3(.47, .030, .024), smoothstep(.30, .70, big)) * (1. - wall * .40), uSwollen * .86);
          hot *= 1. - .62 * uTar;`});
      yield;
      this.lungVeil = veil(this.lung, tinted(T, {...only, transparent: true, plain: true, move: breathe, after: `if (uHalf * step(v_at.x, .03) * ${keep(CARINA)} > .012) discard;`}, {ao: 1}, {...pick('uBreath'), uHalf: this.organ.lung.uHalf}, ''));          // phổi bệnh gần như đặc: không để mặt trong của hai thuỳ lộ ra ở khe
      yield;
      flesh('airway', 2, '.84, .75, .58', '.36, .25, .17', {extra: ['uTar', 'uSwollen', 'uHalf'], before: `${opened('max(step(v_at.x, -.2), step(v_at.x, -.02) * step(.1, v_at.z) * step(v_at.y, -2.3))')} gl_FragColor.a *= smoothstep(-1.42, -1.74, v_at.y);`,          // lưới gốc cắt ngang khí quản ở cổ: cho mờ dần lên trên, không để lộ miệng cắt
        solid: '1. - max(uTar, uSwollen) * smoothstep(.36, .46, abs(v_at.x) - .55 * (1. - uHalf) * smoothstep(.8, 1., uSwollen))',          // phổi đặc thì đầu các phế quản nhỏ không được lòi ra
        move: breathe + 'transformed -= objectNormal * .012 * uSwollen;',
        paint: 'tone = mix(tone, vec3(.86, .10, .06) * (1. - shade * .6), uSwollen * .92); tone = mix(tone, vec3(.16, .13, .13), uTar * .6);'});
      yield;
      // Gan, tụy, thận vẽ sau mạch máu (1): khi chúng mờ đi thì mạch nằm sau vẫn liền một màu, không gãy khúc ở chỗ nối hai lưới
      flesh('liver', 1.2, '.40, .115, .082', '.11, .022, .018', {extra: ['uFatty'], move: 'transformed.y -= uBreath * .05;',
        paint: 'tone = mix(tone, vec3(.62, .36, .13) * (1. - shade * .6), uFatty * (.6 + .4 * cloud(v_at * 2.4))); tone *= .88 + .24 * cloud(v_at * 3.4);'});
      yield;
      groups.pancreas = settle(groups.pancreas, () => 0, 20);          // lưới gốc có một nếp gấp sâu chạy dọc thân tụy, nhìn như vết nứt: là cho phẳng
      yield;
      flesh('pancreas', 1.2, '.76, .45, .26', '.34, .15, .07', {move: 'transformed.y -= uBreath * .03;', bumps: 'smoothstep(1., 0., net(v_at * 3.2).x) * .0052 + smoothstep(1., 0., net(v_at * 1.3 + .4).x) * .006',          // mặt tụy chia thành nhiều thùy nhỏ
        paint: 'vec2 lobule = net(v_at * 3.2); tone *= (.88 + .20 * lobule.y) * (.80 + .40 * smoothstep(.3, .7, cloud(v_at * 6.5))) * (1. - .26 * smoothstep(.1, 1., lobule.x));'});
      yield;
      // Thận hỏng lâu ngày: nhỏ lại, nhạt màu, mặt lổn nhổn
      const {kind: sort} = groups.kidney.fields; groups.kidney = settle(groups.kidney, (x, y, z, i) => sort[i] > .5 ? 1 : 0, 3);
      flesh('kidney', 1.2, '.46, .125, .10', '.13, .025, .022', {kind: true, extra: ['uWorn', 'uAdrenal', 'uHalf'], before: `float front = step(.37, v_at.x) * step(.5, abs(v_kind - 1.)) * ${keep(HILUM)}; if (front * uHalf > .5) discard; gl_FragColor.a *= 1. - 2. * uHalf * front;`, bumps: 'uWorn * (cloud(v_at * 3.2) * .016 + cloud(v_at * 9.) * .0045)', move: `transformed.y -= uBreath * .03;
          if (kind < .5) { vec3 c = vec3(sign(position.x) * .6, -4.96, -.12); transformed = c + (transformed - c) * (1. - .09 * uWorn); }`,
        paint: `if (v_kind > 1.5) { tone = mix(vec3(.80, .58, .44), vec3(.36, .19, .13), shade); hot *= .4; }          // bể thận và niệu quản
          else if (v_kind > .5) { tone = mix(vec3(.88, .63, .24), vec3(.40, .22, .07), shade); hot = uAdrenal; }
          else tone = mix(tone, vec3(.40, .25, .19) * (1. - shade * .5), uWorn * (.45 + .55 * smoothstep(.20, .85, cloud(v_at * 4.4)))); tone *= .88 + .24 * cloud(v_at * 6.);`});
      yield;
      // Thận lùi thành bóng thì các nhánh mạch đi vào thận cũng lùi theo, không trơ ra giữa bụng
      const away = 'gl_FragColor.a *= 1. - .93 * uAway * smoothstep(.20, .30, abs(v_at.x)) * step(v_at.y, -4.68) * step(-5.4, v_at.y) * step(v_at.z, .12);';
      flesh('vein', 1, '.10, .15, .42', '.03, .04, .15', {kind: true, extra: ['uAway'], move: 'if (kind > .5) transformed.z -= .24 * uLung * smoothstep(-.20, -.42, position.x);', before: away, solid: '1.', shadow: '.05 + .5 * pow(1. - face, 2.)', paint: `if (v_kind > .5) tone = vec3(.62, .05, .04);
          float along = v_at.y > -3. ? -v_at.y : v_at.y; tone += (v_kind > .5 ? vec3(.7, .2, .13) : vec3(.12, .20, .52)) * pow(.5 + .5 * sin(along * 12. - uTime * 5.), 4.) * .5;`});
      yield;
      flesh('belly', 1, '.62, .035, .028', '.20, .01, .01', {extra: ['uDown', 'uAway'], before: away, shadow: '.05 + .5 * pow(1. - face, 2.)', paint: 'tone += vec3(.75, .20, .13) * beatAt(uDown - 3.9 - v_at.y) * .55;'});
      yield;

      const joint = [];          // quãng đường từ tim tới chỗ động mạch chủ xuống bụng, để nhịp đập nối liền giữa hai lưới
      const {flow: far, position: spots} = groups.artery.fields ? {flow: groups.artery.fields.flow, position: groups.artery.position} : {};
      for (let i = 0; i < far.length; i += 1) if (spots[i * 3 + 1] < -3.85) joint.push(far[i]);
      this.organ.belly.uDown.value = joint.reduce((sum, one) => sum + one, 0) / (joint.length || 1);

      this.lift = limbs(T);          // góc giơ hai tay, dùng chung cho lớp da và dây thần kinh
      const shell = (name, color, power, floor, order, lift) => {
        const mesh = add(name, glass(T, color, power, floor, lift)), depth = new T.Mesh(mesh.geometry, mesh.material.userData.depth);
        mesh.renderOrder = order + 1; depth.renderOrder = order; depth.userData.skip = true;
        mesh.add(depth);
        return mesh;
      };
      groups.skull = smooth(groups.skull, name => /^(Đốt sống cổ|Xương móng)/.test(name));          // xương cổ nằm ngay sau chỗ mạch được mở ra xem
      yield;
      this.skull = shell('skull', '#f3ead6', 1.7, .12, 5);
      yield;
      groups.skin = settle(groups.skin, FACE, 6);
      yield;
      this.skin = shell('skin', '#bfe4e8', 2.1, .035, 7, this.lift);
      const {position: skinAt} = groups.skin, limb = new Float32Array(skinAt.length / 3 * 2);
      for (let i = 0; i < limb.length / 2; i += 1) limb.set(limbOf(skinAt[i * 3], skinAt[i * 3 + 1]), i * 2);
      this.skin.geometry.setAttribute('limb', new T.BufferAttribute(limb, 2));
      yield;
      this.nerves = new Nerves(T, lines, this.lift); scene.add(this.nerves.group);
      yield;
      this.skull.material.uniforms.uLow.value = -2.6;

      // Trục động mạch cảnh trái: cảnh chung -> chỗ chia đôi -> cảnh trong
      const {ica, eca, m1} = lines, up = 11, {neck, fork, like} = this.neckAxis(lines, up), near = eca.p.map(p => new T.Vector3(...p));
      this.neck = neck; this.fork = fork; this.markRoot(neck, like.outer, fork);
      yield;
      const live = pick('uTime', 'uBeat', 'uPress', 'uHarm', 'uHard');
      this.neckLike = {...like, live, cloud: this.u.uCloud};
      this.carotid = new OpenVessel(T, this.neckLike);
      yield;
      this.neckFlow = neck.flow(fork);
      const rowAt = s => this.carotid.rows[Math.round((s - this.carotid.from) / (this.carotid.to - this.carotid.from) * this.carotid.NS)];
      for (const p of near) {
        let best = null;
        for (const row of this.carotid.rows) { const d = row.p.distanceTo(p); if (!best || d < best.d) best = {d, row}; }
        if (best.d > best.row.outer * .8) {
          const v = p.clone().sub(best.row.p);
          this.carotid.plaque.branch = {s: best.row.s - .012, size: .045, angle: Math.atan2(v.dot(best.row.e2), v.dot(best.row.e1))};
          break;
        }
      }
      this.carotid.grow = -1; this.carotid.shape(0, 0);
      scene.add(this.carotid.group);
      // Lát cắt ngang đặt cạnh mạch; một vòng trắng ôm quanh mạch và một nét nối cho biết cắt ở đâu
      const {p: hub, e1: near1, e2: side1, outer: girth1} = rowAt(this.carotid.plaque.crack), chalk = new T.MeshBasicMaterial({color: '#ffffff', transparent: true, opacity: .85, depthWrite: false});
      this.hoop = new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(Array.from({length: 24}, (_, i) => hub.clone().addScaledVector(near1, Math.cos(i / 24 * TAU) * girth1 * 1.06).addScaledVector(side1, Math.sin(i / 24 * TAU) * girth1 * 1.06)), true), 72, .0009, 6, true), chalk);
      this.lead = new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3([new T.Vector3(0, 0, 0), new T.Vector3(0, 1, 0)]), 1, .0007, 5), chalk); this.hub = {hub, side: side1, outer: girth1}; this.cutAt = hub.clone();
      this.hoop.renderOrder = this.lead.renderOrder = 4; scene.add(this.carotid.round, this.hoop, this.lead);
      this.cells = new Cells(T, this.carotid, 210, .0062, 7);
      scene.add(this.cells.mesh);
      yield;
      const cut = (value, {p, t}, into) => value.set(t.x, t.y, t.z, t.dot(p) + into);
      cut(u.uCutA.value, this.carotid.rows[0], .006); cut(u.uCutB.value, this.carotid.rows[this.carotid.NS], -.006);
      this.uOpenNeck = [neck.flow(this.carotid.from) - .08, neck.flow(this.carotid.to) + .08];

      // Cục máu đông trên mảng xơ vữa
      const q = this.carotid.plaque, seat = rowAt(q.crack + .02), spot = new T.Vector3();
      u.uFork.value.set(...eca.p[0], 0);
      this.twinAt = new T.Vector3(...eca.p.reduce((a, b) => Math.abs(b[1] - eca.p[0][1] - .2) < Math.abs(a[1] - eca.p[0][1] - .2) ? b : a));
      this.thrombus = new T.Group();
      for (const [ds, r, seed, k] of [[-.012, .0125, 1, 1.25], [.012, .015, 5, 1.1], [.034, .0105, 9, 1.3]]) {
        const lump = clot(T, r, seed, k);
        this.carotid.grow = 1; this.carotid.inside(spot, q.crack + .012 + ds, q.angle, .55); this.carotid.grow = 0;
        lump.position.copy(spot); lump.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), seat.t);
        this.thrombus.add(lump);
      }
      scene.add(this.thrombus);
      yield;

      // Đường trôi của mẩu vỡ: từ mảng xơ vữa, dọc cảnh trong, vào động mạch não giữa
      const m1Track = this.m1Track = track(T, [...ica.p.slice(-3, -1), ...m1.p], [...ica.r.slice(-3, -1), ...m1.r], [...ica.f.slice(-3, -1), ...m1.f]);
      let stopAt = 0;
      while (m1Track.flow(stopAt) < stop && stopAt < m1Track.curve.getLength()) stopAt += .002;
      this.stopAt = stopAt;
      const route = [];
      this.carotid.grow = 1;
      for (let s = q.crack + .03; s < this.carotid.to; s += .03) route.push(this.carotid.inside(new T.Vector3(), s, q.angle, .1).toArray());
      this.carotid.grow = 0;
      const beyond = ica.p.slice(up - 3, -2).filter(p => p[1] > route[route.length - 1][1] + .02);
      for (let s = 0; s <= 1.0001; s += .1) beyond.push(m1Track.curve.getPointAt(clamp(s * stopAt / m1Track.curve.getLength())).toArray());
      this.route = new T.CatmullRomCurve3([...route, ...beyond].map(p => new T.Vector3(...p)), false, 'centripetal');
      this.route.arcLengthDivisions = 600;
      this.embolus = clot(T, .0118, 3, 1.35);
      this.embolus.renderOrder = 9;
      scene.add(this.embolus);
      this.bud = this.berry(); this.bud.renderOrder = 2; this.bud.visible = false; scene.add(this.bud);
      this.shard = clot(T, .0135, 5, 1.25); this.shard.renderOrder = 13; this.shard.visible = false; scene.add(this.shard);
      yield;
      this.up = new T.Vector3(0, 1, 0); this.beside = new T.Vector3();

      // Đoạn M1 mở cửa sổ quanh chỗ tắc
      this.middle = new OpenVessel(T, {curve: m1Track.curve, from: Math.max(.02, stopAt - .17), to: stopAt + .11, outer: s => m1Track.radius(s) * 1.05, wall: () => .0042, view: [.1, -.35, 1], half: 86 * RAD,
        plaque: {at: stopAt - .040, length: .034, narrow: .62, angle: 100 * RAD, crack: stopAt - .040, branch: null},          // chỉ hiện ở cảnh hẹp mạch trong sọ
        flow: m1Track.flow, cloud: this.u.uCloud, live: {...live, uPress: one(0), uHarm: one(0), uHard: one(0)}});
      scene.add(this.middle.group);
      yield;
      this.queue = new Cells(T, this.middle, 130, .0031, 23);
      this.stream = new Cells(T, this.middle, 110, .0031, 37);          // máu còn chảy qua chỗ hẹp
      scene.add(this.queue.mesh, this.stream.mesh);
      yield;
      cut(u.uCutC.value, this.middle.rows[0], .004); cut(u.uCutD.value, this.middle.rows[this.middle.NS], -.004);
      this.uOpenM1 = [m1Track.flow(this.middle.from) - .06, m1Track.flow(this.middle.to) + .06];

      // Máu chảy trong não: khối sẫm quanh nhân đậu, chỗ các động mạch đậu vân đi vào
      this.hematoma = clot(T, .155, 12, .92);
      this.hematoma.material.color = new T.Color('#c9484a');
      this.hematoma.position.copy(this.centre('deep', 'Nhân bèo trái')).add(new T.Vector3(.02, -.01, .02));
      this.hematoma.renderOrder = 2;
      scene.add(this.hematoma);
      yield;
      this.lacune = clot(T, .036, 8, .9); this.lacune.material.color = new T.Color('#4b3558'); this.lacune.position.set(...NICK.path[1], CORONAL); this.lacune.renderOrder = 2.2; scene.add(this.lacune);          // ổ chết nhỏ ở bao trong
      this.striate = this.fan();
      scene.add(this.striate);
      yield;

      this.stopPoint = this.route.getPointAt(1);
      this.scratch = {m: new T.Matrix4(), v: new T.Vector3(), q: new T.Quaternion(), s: new T.Vector3()};
      this.plan(lines);
    }

    // Mỗi đỉnh của lưới tim thuộc buồng nào: 1 tâm nhĩ trái, 2 tâm nhĩ phải, 0 phần còn lại.
    rooms({position, index, fields, parts}) {
      const room = fields.room = new Float32Array(position.length / 3);
      let start = 0;
      for (const [name, count] of parts) {
        const kind = {'Tâm nhĩ trái': 1, 'Tâm nhĩ phải': 2, 'Tâm thất trái': -1}[name];
        if (kind) for (let i = start * 3; i < (start + count) * 3; i += 1) room[index[i]] = kind;
        start += count;
      }
    }

    // Mỡ trên mặt tim nằm trong các rãnh, quanh mạch vành, dày ở đáy tim và mỏng dần về mỏm: mỗi đỉnh cơ tim ghi độ gần mạch vành, 0 tới 1 (0,5 là mép lớp mỡ).
    lard({position, index, fields}) {
      const {kind, fat} = fields, count = kind.length, cell = .14, grid = new Map(), box = x => Math.floor(x / cell), key = (x, y, z) => (x + 64) * 16384 + (y + 64) * 128 + z + 64;
      for (let v = 0; v < count; v += 1) if (kind[v] > .5 && kind[v] < 1.5) {
        const [x, y, z] = position.subarray(v * 3, v * 3 + 3), id = key(box(x), box(y), box(z));
        if (!grid.has(id)) grid.set(id, []);
        grid.get(id).push(x, y, z);
      }
      for (let v = 0; v < count; v += 1) if (kind[v] < .5) {
        const x = position[v * 3], y = position[v * 3 + 1], z = position[v * 3 + 2], a = box(x), b = box(y), c = box(z); let near = cell * cell;
        for (let i = a - 1; i < a + 2; i += 1) for (let j = b - 1; j < b + 2; j += 1) for (let k = c - 1; k < c + 2; k += 1) {
          const own = grid.get(key(i, j, k)) || [];
          for (let m = 0; m < own.length; m += 3) { const d = (own[m] - x) ** 2 + (own[m + 1] - y) ** 2 + (own[m + 2] - z) ** 2; if (d < near) near = d; }
        }
        fat[v] = clamp(1 - Math.sqrt(near) / mix(.026, .070, clamp((y + 3.5) / .8)) / 2);
      }
      // San đều với các đỉnh kề bên, để chỗ hai dải mỡ gặp nhau không thành nếp gãy
      for (let round = 0; round < 3; round += 1) {
        const sum = new Float32Array(count), n = new Float32Array(count);
        for (let i = 0; i < index.length; i += 3) for (let k = 0; k < 3; k += 1) { const v = index[i + k]; if (kind[v] < .5) { sum[v] += fat[index[i + (k + 1) % 3]] + fat[index[i + (k + 2) % 3]]; n[v] += 2; } }
        for (let v = 0; v < count; v += 1) if (n[v]) fat[v] = sum[v] / n[v];
      }
    }

    // Chỗ hẹp ở đoạn gần của nhánh gian thất trước, nơi hay hẹp nhất: chỉ thân chính của mạch hẹp lại, các nhánh bên giữ nguyên. Ghi cho từng
    // đỉnh hẹp nhiều hay ít, rồi trả về tâm chỗ hẹp.
    stenosis() {
      const {T} = this, {index: {array: index}, attributes: {position, fat}} = this.heart.geometry, own = []; let start = 0;
      for (const [name, count] of this.heart.userData.parts) { if (name === 'Nhánh gian thất trước') for (let i = start * 3; i < (start + count) * 3; i += 3) own.push([index[i], index[i + 1], index[i + 2]]); start += count; }
      const height = v => position.getY(v), top = own.flat().reduce((best, v) => height(v) > height(best) ? v : best), trunk = new Set([top]);
      for (let size = 0; size < trunk.size;) { size = trunk.size; for (const face of own) if (face.some(v => trunk.has(v))) face.forEach(v => trunk.add(v)); }      // thân chính: khối liền chứa gốc mạch
      const all = [...trunk].map(v => [v, new T.Vector3().fromBufferAttribute(position, v)]), near = all.filter(([, p]) => Math.abs(p.y - height(top) + .33) < .02);
      const seat = near.reduce((sum, [, p]) => sum.add(p), new T.Vector3()).divideScalar(near.length || 1);
      for (const [v, p] of all) fat.setX(v, span(.085 - p.distanceTo(seat), 0, .06));
      return seat;
    }

    // Đại tràng ngang, chỗ mạc nối lớn bám vào: từ góc gan võng xuống giữa bụng rồi lên góc lách cao hơn. Ba dải cơ dọc kéo ruột thành từng
    // bướu. Hai đầu mờ dần, nơi ruột đi tiếp xuống hai bên.
    colon() {
      const {T} = this, sides = 42, spots = [], tones = [], faces = [], v = new T.Vector3(), fold = new T.Color('#7c3d36'), swell = new T.Color('#d79a86'), band = new T.Color('#e6bfac'), tone = new T.Color();
      const way = new T.CatmullRomCurve3([[-.99, -6.02, .10], [-1.02, -5.64, .14], [-.93, -5.31, .32], [-.64, -5.34, .67], [-.30, -5.45, .86], [.04, -5.50, .90], [.38, -5.39, .83], [.70, -5.13, .58], [.94, -4.86, .20], [1.05, -5.10, -.02], [1.06, -5.55, .02], [1.0, -6.02, .06]].map(p => new T.Vector3(...p)), false, 'centripetal');
      const long = way.getLength(), steps = 420, {normals, binormals} = way.computeFrenetFrames(steps);
      for (let i = 0; i <= steps; i += 1) {
        const s = i / steps * long, at = way.getPointAt(i / steps), seen = span(s, .05, .45) * span(long - s, .05, .45);
        for (let j = 0; j <= sides; j += 1) {
          const turn = j / sides * 3, third = Math.floor(turn) % 3, across = Math.sin(Math.PI * (turn % 1)) ** .6, sac = Math.abs(Math.sin(Math.PI * (s / .235 + third * .37 + .10 * Math.sin(s * 7 + third * 2)))) ** .55, r = .19 * (.76 + .26 * across * (.30 + .70 * sac)), a = j / sides * Math.PI * 2;
          v.copy(at).addScaledVector(normals[i], Math.cos(a) * r).addScaledVector(binormals[i], Math.sin(a) * r); spots.push(v.x, v.y, v.z);
          tone.copy(fold).lerp(swell, clamp(.25 + .85 * sac)).lerp(band, (1 - across) * .55); tones.push(tone.r, tone.g, tone.b, seen);
          if (i < steps && j < sides) { const p = i * (sides + 1) + j; faces.push(p, p + 1, p + sides + 1, p + 1, p + sides + 2, p + sides + 1); }
        }
      }
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(Float32Array.from(spots), 3)); g.setAttribute('color', new T.BufferAttribute(Float32Array.from(tones), 4)); g.setIndex(new T.BufferAttribute(Uint32Array.from(faces), 1)); g.computeVertexNormals();
      const mesh = new T.Mesh(g, new T.MeshPhysicalMaterial({vertexColors: true, roughness: .40, clearcoat: .6, clearcoatRoughness: .35, transparent: true}));
      mesh.renderOrder = 2.4;
      return mesh;
    }

    // Trục của mạch cổ, đoạn được mở ra xem, và chỗ mảng xơ vữa nằm: thành ngoài xoang cảnh, đối diện chỗ chia đôi.
    neckAxis({cca, ica}, up = 11) {
      const n = 9, low = cca.p.length - 1 - n, join = key => [...cca[key].slice(low, -1), ...ica[key].slice(1, up)], neck = track(this.T, join('p'), join('r'), join('f'));
      const fork = neck.at[n], bulb = s => 1 + .16 * Math.exp(-(((s - fork - .07) / .09) ** 2)), outer = s => neck.radius(s) * 1.03 * bulb(s);
      return {neck, fork, like: {curve: neck.curve, from: fork - .28, to: fork + .36, outer, wall: () => .0105, view: [1, .05, .42], half: 88 * RAD, flow: neck.flow,
        plaque: {at: fork + .085, length: .105, narrow: .7, angle: 100 * RAD, crack: fork + .055, branch: null}}};
    }

    // Lát cắt đứng ngang của não. Chất xám đi theo đúng chỗ mặt phẳng cắt qua các hồi não của lưới; chất trắng loang từ giữa mỗi bán cầu ra tới khi
    // chạm chất xám. Lưới gốc không có thuỳ đảo, bao trong và não thất nên vẽ thêm theo vị trí giải phẫu; nhân sâm bên phải soi gương từ bên trái.
    // Ổ máu do card đồ hoạ tính: mô não quanh nó dời ra cho vừa chỗ của máu, càng xa càng ít, nên não thất bên trái bẹp lại và đường giữa lệch sang phải.
    pushed(x, y, size) {          // [trước khi bị đẩy, bây giờ]: khoảng cách tới tâm ổ máu, tính theo hình bầu dục của nó
      const a = x - BLEED[0], b = y - BLEED[1], r = Math.hypot(a * 1.18 + b * .10, b * .86), k = clamp((r - .28) / .24);
      return [size < 1e-4 ? r : Math.sqrt(Math.max(r * r - size * size * (1 - k * k * (3 - 2 * k)), 0)), r];
    }
    brainSlice() {
      const {T, u} = this, X0 = -.74, Y1 = 1.04, WIDE = 1.48, TALL = 1.34, half = .5, SIDES = [1, -1], pen = easel(X0, Y1, WIDE, TALL, 1024), {W, H, X, Y, ink, board, shape, curve, line} = pen;
      const flesh = (...all) => pen.flesh(...all), named = (...all) => pen.named(...all), dot = (...all) => pen.dot(...all), side = flip => flip > 0 ? 'trái' : 'phải';
      const cut = mesh => { const {position, harm} = mesh.geometry.attributes, from = {position: position.array, index: mesh.geometry.index.array, note: harm && harm.array}, out = []; let start = 0; for (const [name, count, pro] of mesh.userData.parts) { const loops = slices(from, start, start + count, CORONAL); if (loops.length) out.push([name, loops, pro]); start += count; } return out; };
      const gray = cut(this.cortex), stem = cut(this.stem), {'Đồi thị trái': thalamus, 'Nhân đuôi trái': caudate, 'Nhân bèo trái': lentil} = Object.fromEntries(cut(this.deep));
      const INSULA = [[.383, .428], [.379, .392], [.398, .352], [.394, .312], [.412, .274], [.410, .234], [.424, .196], [.416, .158], [.428, .126], [.474, .100]];          // vỏ thuỳ đảo, nằm sâu trong rãnh bên
      const UNCUS = [[.172, .004], [.178, .040], [.158, .092], [.118, .132], [.086, .172]], ROOF = [[-.06, .556], [.06, .556]];
      const mask = board(W * half, H * half); mask.scale(half, half);
      // Chất trắng: loang từ giữa hai bán cầu, chất xám là bờ
      for (const [, loops] of [...gray, ...stem]) { const p = shape(loops); mask.fill(p, 'evenodd'); line(p, '#000', 5, mask); }
      line(curve(ROOF), '#000', 8, mask); for (const flip of SIDES) { line(curve(INSULA, flip), '#000', 20, mask); line(curve(UNCUS, flip), '#000', 8, mask); }
      const bits = mask.getImageData(0, 0, W * half, H * half), {data, width: w, height: h} = bits, stack = SIDES.map(flip => Math.round(Y(.56) * half) * w + Math.round(X(.25 * flip) * half)), seen = new Uint8Array(w * h);
      for (const i of stack) seen[i] = 1;
      while (stack.length) { const i = stack.pop(), x = i % w; for (const j of [x && i - 1, x < w - 1 && i + 1, i - w, i + w]) if (j > 0 && j < w * h && !seen[j] && data[j * 4 + 3] < 128) { seen[j] = 1; stack.push(j); } }
      for (let i = 0; i < w * h; i += 1) data.set([236, 218, 201, seen[i] * 255], i * 4);
      mask.putImageData(bits, 0, 0); const wide = board(w, h); for (let i = 0; i < 9; i += 1) wide.drawImage(mask.canvas, i ? 2.6 * Math.cos(i * TAU / 8) : 0, i ? 2.6 * Math.sin(i * TAU / 8) : 0); ink.imageSmoothingQuality = 'high'; ink.drawImage(wide.canvas, 0, 0, W, H);          // nới ra một chút cho sát chất xám
      // Sợi trục toả từ bao trong lên vỏ não, và những mạch nhỏ li ti bị cắt ngang
      ink.globalCompositeOperation = 'source-atop'; let seed = 7; const chance = () => { seed = seed * 16807 % 2147483647; return seed / 2147483647; };
      for (const flip of SIDES) for (let i = 0; i < 260; i += 1) {
        const a = -.35 + 3 * chance(), far = .30 + .32 * chance(), x = .15 + .02 * chance(), y = .36 + .10 * chance();
        line(curve([[x, y], [x + Math.sin(a) * .10 + .02, y + .12 + Math.cos(a) * .06], [.16 + Math.sin(a) * far, .40 + Math.cos(a) * far]], flip), i % 3 ? 'rgba(176, 134, 114, .11)' : 'rgba(255, 247, 238, .16)', 1 + 1.6 * chance());
      }
      for (let i = 0; i < 90; i += 1) dot(-.6 + 1.2 * chance(), -.1 + 1.05 * chance(), .8 + chance(), 'rgba(140, 30, 28, .45)');
      const cleft = SIDES.map(flip => curve([[.36, .43], [.45, .43], [.52, .31], [.575, .30], [.575, .19], [.49, .09], [.39, .11]], flip, true));          // đáy rãnh bên
      ink.globalCompositeOperation = 'destination-over'; for (const path of cleft) flesh(path, '#2a1513', null);
      ink.globalCompositeOperation = 'source-over';
      const GRAY = '#b47b6d', WHITE = '#ecdac9', FLUID = '#12242f', BRIDGE = '#d9b7a2';
      named('Thể chai', 'Corpus callosum', curve([[-.13, .53], [0, .514], [.13, .53], [.12, .560], [0, .566], [-.12, .560]], 1, true));
      for (const [name, loops, pro] of stem) {
        const p = named(name, pro, shape(loops)); flesh(p, BRIDGE); ink.save(); ink.clip(p, 'evenodd');
        for (let i = 0; i < 26; i += 1) { const y = -.115 + .145 * i / 25; line(curve([[-.15, y - .014], [-.07, y + .004 * chance()], [0, y], [.07, y + .004 * chance()], [.15, y - .014]]), i % 2 ? 'rgba(150, 100, 82, .22)' : 'rgba(255, 244, 232, .30)', 2.4); }          // sợi ngang của cầu não
        ink.restore();
      }
      for (const [name, loops, pro] of gray) flesh(named(name, pro, shape(loops)), GRAY, GRAY, 1.2);
      line(curve([[0, .566], [.001, .66], [0, .76]]), '#3b201c', 3);          // khe giữa hai bán cầu
      for (const flip of SIDES) {
        line(named(`Thuỳ đảo ${side(flip)}`, 'Insula', curve(INSULA, flip), 21), GRAY, 21); line(curve([[.556, .226], [.518, .190], [.492, .150]], flip), GRAY, 30); line(curve(UNCUS.slice(0, 3), flip), GRAY, 15);
        for (const [x, y] of [[.452, .300], [.452, .246], [.490, .236], [.455, .206]]) { dot(x * flip, y, 6, '#a5332b'); dot(x * flip, y, 3.6, '#4d0e0e'); }          // nhánh động mạch não giữa trong rãnh bên
        flesh(curve([[.014, .196], [.056, .218], [.106, .208], [.112, .168], [.060, .140], [.014, .160]], flip, true), '#d3ab98', null); line(curve([[.074, .172], [.046, .112], [.024, .066]], flip), '#5e4039', 6);          // dưới đồi thị; chất đen của trung não
        if (lentil) { flesh(named(`Nhân bèo ${side(flip)}`, 'Lentiform nucleus (putamen, globus pallidus)', shape(lentil, flip)), '#a26a5d', '#a26a5d', 20); ink.save(); ink.clip(shape(lentil, flip), 'evenodd'); flesh(curve([[.12, .15], [.12, .45], [.158, .43], [.182, .36], [.178, .27], [.17, .20], [.16, .15]], flip, true), '#cfa592', 'rgba(236, 219, 203, .8)', 2.4); ink.restore(); }          // cầu nhạt nằm trong, bèo sẫm nằm ngoài
        const fade = ink.createLinearGradient(0, Y(.54), 0, Y(.45)); fade.addColorStop(0, 'rgba(236, 218, 201, 0)'); fade.addColorStop(1, WHITE);
        line(named(`Bao trong ${side(flip)}: đường vận động đi qua đây`, 'Internal capsule', curve([[.180, .54], [.146, .455], [.128, .385], [.150, .315], [.140, .225], [.118, .160], [.090, .11]], flip), 14), fade, 14);          // bao trong
        if (thalamus) flesh(named(`Đồi thị ${side(flip)}`, 'Thalamus', shape(thalamus, flip)), '#bd8b7c'); if (caudate) flesh(named(`Nhân đuôi ${side(flip)}`, 'Caudate nucleus', shape(caudate, flip)), '#ab7567');
        line(named(`Nhân trước tường ${side(flip)}`, 'Claustrum', curve([[.312, .43], [.298, .35], [.290, .27], [.300, .19]], flip), 9), 'rgba(162, 106, 93, .9)', 6);          // nhân trước tường
        flesh(named(`Não thất bên ${side(flip)}`, 'Lateral ventricle', curve([[.006, .498], [.045, .514], [.100, .512], [.150, .498], [.128, .492], [.088, .488], [.052, .468], [.030, .430], [.014, .385], [.006, .40]], flip, true)), FLUID, undefined, 2);          // não thất bên
        line(curve([[.022, .402], [.034, .428], [.030, .446]], flip), '#a8453f', 5);          // đám rối mạch mạc
        flesh(named(`Hải mã ${side(flip)}: trí nhớ`, 'Hippocampus', curve([[.232, .030], [.258, .070], [.300, .078], [.335, .058], [.318, .040], [.285, .048], [.262, .026]], flip, true)), GRAY); flesh(named(`Sừng thái dương của não thất ${side(flip)}`, 'Temporal horn', curve([[.250, .088], [.300, .100], [.345, .070], [.350, .060], [.300, .086], [.260, .078]], flip, true)), FLUID, null);          // hải mã, sừng thái dương của não thất
        for (const [a, b, c] of [[.150, .185, .205], [.172, .208, .228], [.192, .228, .244]]) line(curve([[a, .115], [b - .018, .20], [b, .30], [c, .40]], flip), 'rgba(170, 34, 30, .8)', 1.8);          // động mạch đậu vân
      }
      const [low, high] = [NICK.vessel.slice(0, 4), NICK.vessel.slice(3)]; line(named('Động mạch đậu vân trái', 'Lenticulostriate artery', curve(NICK.vessel), 7), 'rgba(70, 14, 12, .7)', 5.6); line(curve(high), '#a5251f', 2.8); line(curve(low), '#b32a22', 4);
      flesh(named('Não thất ba', 'Third ventricle', curve([[-.018, .33], [0, .350], [.018, .33], [.021, .27], [.012, .20], [0, .180], [-.012, .20], [-.021, .27]], 1, true)), FLUID);          // não thất ba
      // Vùng do động mạch não giữa nuôi: lấy số đi kèm vỏ não ở đúng chỗ cắt, rồi trải vào trong theo khoảng cách. Các nhân sâm vẫn sống, vì mạch đậu
      // vân tách ra trước chỗ tắc. Cùng một số với mặt ngoài, nên màu ở mặt cắt khớp với màu ở mặt ngoài.
      const cells = [148, 134], marks = [...INSULA.map(([x, y]) => [x, y, .92]), [.282, .40, .05], [.274, .28, .05], [.150, .52, .05], ...[[.14, .30], [.26, .08], [.30, .06], [.10, .10], [.03, .10], [.03, -.05], [.12, -.05]].map(spot => [...spot, 0])], zone = new Uint8Array(cells[0] * cells[1] * 4); let turn = 0;
      for (const [, loops] of gray) for (const loop of loops) for (const spot of loop) if (spot[0] > .02 && !(turn++ % 6)) marks.push(spot);
      for (const loops of [thalamus, caudate, lentil]) for (const loop of loops || []) for (const [x, y] of loop) if (!(turn++ % 5)) marks.push([x, y, 0]);
      for (let j = 0; j < cells[1]; j += 1) for (let i = cells[0] >> 1; i < cells[0]; i += 1) {
        const x = X0 + WIDE * (i + .5) / cells[0], y = Y1 - TALL * (j + .5) / cells[1]; let sum = 0, all = 0;
        for (const [a, b, value] of marks) { const far = (a - x) ** 2 + (b - y) ** 2 + 1e-5, w = 1 / (far * far); sum += w * value; all += w; }
        zone[(j * cells[0] + i) * 4] = 255 * sum / all;
      }
      const picture = pen.texture(T, [180, 123, 109]), dying = new T.DataTexture(zone, ...cells); Object.assign(dying, {magFilter: T.LinearFilter, minFilter: T.LinearFilter, needsUpdate: true});
      const g = new T.BufferGeometry(), [a, b, c, d] = [X0, X0 + WIDE, Y1 - TALL, Y1], fill = (name, values) => g.setAttribute(name, new T.BufferAttribute(new Float32Array(values), 3)); const z = CORONAL + .002; fill('position', [a, c, z, b, c, z, b, d, z, a, d, z]); fill('normal', [0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1]); g.setIndex([0, 1, 2, 0, 2, 3]);
      const mesh = new T.Mesh(g, tinted(T, {color: '#ffffff', roughness: .46, clearcoat: .45, transparent: true, side: T.DoubleSide, relief: 'full * smoothstep(.004, -.03, rim) * mist(v_at.xy * 1.7) * .019', after: 'gl_FragColor.a *= uSlab * max(tissue.a, blood); if (gl_FragColor.a < .01) discard;'}, {}, {uCloud: u.uCloud, uSlab: u.uSlab, uBleed: u.uBleed, uPen: u.uPen, uCore: u.uCore, uNick: u.uNick, uPicture: {value: picture}, uZone: {value: dying}}, `
        // ổ máu bầu dục, dài theo chiều đứng; r: khoảng cách tính theo hình bầu dục đó, was: chỗ của điểm này trước khi bị đẩy
        vec2 away = v_at.xy - uBleed.xy; float r = length(vec2(away.x * 1.18 + away.y * .10, away.y * .86)), size = uBleed.z * uBleed.z * (1. + .7 * (mist(away * .8 + .2) - .5)), was = sqrt(max(r * r - size * (1. - smoothstep(.28, .52, r)), 0.));
        vec2 from = uBleed.xy + away * was / max(r, 1e-4), spot = vec2(from.x - (${a.toFixed(3)}), ${d.toFixed(3)} - from.y) / vec2(${WIDE.toFixed(3)}, ${TALL.toFixed(3)}); vec4 tissue = texture2D(uPicture, spot);
        // tắc mạch: tím là còn cứu được, đen là đã chết, như ở mặt ngoài vỏ não
        float harm = texture2D(uZone, spot).r, pen = smoothstep(1. - uPen, 1.03 - uPen, harm), core = smoothstep(1. - uCore, 1.03 - uCore, harm);
        // tắc một mạch nhỏ: ổ chết hình ống dọc theo mạch đó, và cục tắc ở đầu ổ
        vec2 la = from - vec2(${NICK.path[0]}), lb = vec2(${NICK.path[1]}) - vec2(${NICK.path[0]}), lc = from - vec2(${NICK.path[1]}), ld = vec2(${NICK.path[2]}) - vec2(${NICK.path[1]});
        float lane = min(length(la - lb * clamp(dot(la, lb) / dot(lb, lb), 0., 1.)), length(lc - ld * clamp(dot(lc, ld) / dot(ld, ld), 0., 1.))) + (mist(from * 2.3) - .5) * .014, reach = ${NICK.wide} * sqrt(uNick), hit = step(1e-4, uNick);
        pen = max(pen, hit * smoothstep(reach + .014, reach + .002, lane)); core = max(core, hit * smoothstep(reach, reach - .009, lane));
        tissue.rgb *= mix(mix(vec3(1.), vec3(.42, .38, .78), pen * .94), vec3(.10, .075, .11), core); tissue.rgb += vec3(.50, .24, .08) * pow(core * (1. - core) * 4., 3.) * .38;
        tissue.rgb = mix(tissue.rgb, vec3(.10, .008, .010), smoothstep(0., .04, uNick) * smoothstep(.0092, .0070, distance(from, vec2(${NICK.plug}))));
        float full = step(1e-4, uBleed.z), rim = (r * r - size) / max(2. * r, .02), soft = fwidth(rim) + .001, blood = full * smoothstep(soft, -soft, rim);
        tissue.rgb = mix(tissue.rgb, vec3(.86, .70, .46), full * .34 * smoothstep(.10, .01, rim)); tissue.rgb = mix(tissue.rgb, vec3(.42, .055, .045), full * .6 * smoothstep(.014, 0., rim));          // phù quanh ổ máu; mô thấm máu sát bờ
        diffuseColor.rgb = mix(tissue.rgb, mix(vec3(.21, .016, .014), vec3(.050, .005, .008), mist(v_at.xy * 1.3)), blood);`));
      mesh.renderOrder = 2.6; mesh.frustumCulled = false;
      // Bấm vào mặt cắt: chỗ đang bị máu đẩy thì tìm theo vị trí cũ của nó.
      mesh.userData.name = (x, y) => {
        const size = u.uBleed.value.z, [was, r] = this.pushed(x, y, size); if (size > 1e-4 && !was) return ['Khối máu tụ', 'Intracerebral haematoma'];
        const lane = NICK.path.slice(1).map((b, i) => { const a = NICK.path[i], d = [b[0] - a[0], b[1] - a[1]], t = clamp(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2)); return Math.hypot(a[0] + d[0] * t - x, a[1] + d[1] * t - y); }); if (u.uNick.value > .5 && Math.min(...lane) < NICK.wide - .004) return ['Ổ não chết do tắc mạch nhỏ', 'Lacunar infarct, left internal capsule'];
        const back = r ? was / r : 1, spot = [BLEED[0] + (x - BLEED[0]) * back, BLEED[1] + (y - BLEED[1]) * back], at = [X(spot[0]), Y(spot[1])], found = pen.find(...spot); if (found) return found;
        if (seen[Math.round(at[1] * half) * w + Math.round(at[0] * half)]) return ['Chất trắng: bó sợi thần kinh', 'Cerebral white matter'];
        const i = cleft.findIndex(path => ink.isPointInPath(path, ...at)); return i < 0 ? null : [`Rãnh bên ${side(SIDES[i])}`, 'Lateral (Sylvian) fissure'];
      };
      return mesh;
    }

    // Các đường viền mà một mặt cắt tạo ra trên từng bộ phận của một lớp lưới, theo toạ độ của chính mặt cắt đó.
    outlines(layer, {at, right, up, out}) {
      const {attributes: {position: {array}}, index} = this[layer].geometry, turned = new Float32Array(array.length);
      for (let i = 0; i < array.length; i += 3) [right, up, out].forEach((axis, k) => { turned[i + k] = axis.reduce((sum, x, j) => sum + x * (array[i + j] - at[j]), 0); });
      return name => { let start = 0; for (const [part, count] of this[layer].userData.parts) { if (part === name) return slices({position: turned, index: index.array}, start, start + count, 0); start += count; } return []; };
    }

    // Thận trái bổ đôi, của người bệnh thận mạn. Viền ngoài và bể thận là chỗ mặt phẳng cắt qua lưới giải phẫu; vỏ thận, tháp thận và mỡ xoang thận vẽ
    // thêm quanh đó. Vỏ còn khoảng 6 mm (đo trên người bệnh: Beland 2010), có sẹo và vài nang nhỏ.
    kidneySlice() {
      const {T} = this, pen = easel(-.34, .60, .68, 1.18, 600), {W, H, X, Y, ink, shape, curve} = pen, own = this.organ.kidney, {at, right, up, out} = HILUM, rings = this.outlines('kidney', HILUM);
      const [skin] = rings('Thận trái').sort((a, b) => b.length - a.length), halves = rings('Bể thận trái').sort((a, b) => b.length - a.length).slice(0, 2), basin = [...halves[0].slice().reverse(), ...halves[1]];          // bể thận hở miệng ở rốn thận: hai nửa đường viền, nối lại
      const n = skin.length, whole = shape([skin]), RIND = .065; let seed = 11; const chance = () => { seed = seed * 16807 % 2147483647; return seed / 2147483647; };
      // Từ một điểm đi theo một hướng tới viền ngoài thì bao xa
      const reach = ([x, y], [a, b]) => { let best = 9; for (let i = 0; i < n; i += 1) { const [p, q] = skin[i], [r, s] = skin[(i + 1) % n], d = a * (s - q) - b * (r - p); if (Math.abs(d) < 1e-9) continue; const far = ((p - x) * (s - q) - (q - y) * (r - p)) / d, w = ((p - x) * b - (q - y) * a) / d; if (far > 0 && w >= 0 && w <= 1) best = Math.min(best, far); } return best; };
      pen.flesh(pen.named('Vỏ thận: nơi lọc máu', 'Renal cortex', whole), '#a4705a', null); ink.save(); ink.clip(whole, 'evenodd');
      const inward = i => { const [a, b] = skin[(i + n - 2) % n], [c, d] = skin[(i + 2) % n], far = Math.hypot(c - a, d - b) || 1, one = [(b - d) / far, (c - a) / far], [x, y] = skin[i]; return ink.isPointInPath(whole, X(x + one[0] * .02), Y(y + one[1] * .02), 'evenodd') ? one : one.map(v => -v); };
      for (let i = 0; i < 900; i += 1) { const k = Math.floor(chance() * n), [x, y] = skin[k], [a, b] = inward(k), deep = .006 + RIND * 1.05 * chance(), jog = (chance() - .5) * .03; if (i < 420) pen.line(curve([[x + jog, y - jog], [x + jog + a * RIND, y - jog + b * RIND]]), i % 2 ? 'rgba(92, 40, 30, .12)' : 'rgba(236, 206, 184, .13)', 2); else pen.dot(x + a * deep + jog, y + b * deep - jog, 1.1 + chance(), i % 3 ? 'rgba(112, 30, 24, .75)' : 'rgba(226, 204, 188, .8)'); }          // cầu thận: chấm đỏ còn lọc, chấm nhạt đã hoá sẹo
      const PYRAMIDS = [[-.118, .300, -.72, .69, -.03, .22], [.008, .340, .06, 1, 0, .22], [.095, .262, .66, .75, .01, .19], [.158, .163, .98, .18, .02, .15], [.158, -.045, 1, -.06, .03, -.02], [.110, -.215, .88, -.48, .02, -.20], [.026, -.360, .22, -.98, .01, -.24], [-.092, -.318, -.72, -.69, -.01, -.24]];          // đỉnh tháp nằm trong đài thận; rồi hướng ra vỏ, rồi chỗ đài thận đó nối vào bể thận
      // Bể thận và các đài thận: lưới gốc vẽ rộng, thu vào 2,4 mm mỗi bên; quanh đó là mỡ xoang thận
      const pelvis = shape([basin]), hollow = pen.board(W, H); hollow.fill(pelvis); hollow.globalCompositeOperation = 'destination-out'; pen.line(pelvis, '#000', .048 * W / .68, hollow); hollow.globalCompositeOperation = 'source-over';
      for (const [x, y, a, b, p, q] of PYRAMIDS) { pen.line(curve([[p, q], [(p + x) / 2 + b * .008, (q + y) / 2 - a * .008], [x - a * .012, y - b * .012]]), '#000', 13, hollow); pen.line(curve([[x + a * .016 - b * .026, y + b * .016 + a * .026], [x - a * .008 - b * .014, y - b * .008 + a * .014], [x - a * .008 + b * .014, y - b * .008 - a * .014], [x + a * .016 + b * .026, y + b * .016 - a * .026]]), '#000', 9, hollow); }          // mỗi tháp thận có một đài ôm lấy đỉnh
      const grow = (wide, color) => { const c = pen.board(W, H); for (let i = 0; i < (wide ? 20 : 1); i += 1) c.drawImage(hollow.canvas, wide * Math.cos(i * TAU / 20), wide * Math.sin(i * TAU / 20)); c.globalCompositeOperation = 'source-in'; c.fillStyle = color; c.fillRect(0, 0, W, H); ink.drawImage(c.canvas, 0, 0); };
      grow(20, '#cfa75c'); grow(17, '#dcbb78'); grow(7, '#ecd6bd'); grow(1.5, '#7a4a3d'); pen.named('Bể thận: nước tiểu chảy ra', 'Renal pelvis and calyces', pelvis);
      for (const [k, [x, y, a, b]] of PYRAMIDS.entries()) {
        const far = reach([x, y], [a, b]) - RIND * (.92 + .22 * chance()), wide = Math.min(.088, .26 * far + .042), foot = (t, d = 0) => [x + a * (far * d) - b * wide * t, y + b * (far * d) + a * wide * t], path = curve([[x, y], foot(.42, .34), foot(.98, .88), foot(.6, 1.03), foot(0, 1.08), foot(-.6, 1.03), foot(-.98, .88), foot(-.42, .34)], 1, true);
        for (const [turn, color, thick] of [[1.16, '#a8241d', 3.4], [-1.16, '#46528c', 3.8]]) pen.line(curve([foot(turn * .5, .10), foot(turn * .92, .45), foot(turn, .84), foot(turn * .7, 1.08), foot(turn * .1, 1.15)]), color, thick);          // động mạch và tĩnh mạch gian thuỳ, rồi vòng cung ở đáy tháp
        pen.flesh(pen.named('Tháp thận: ống dẫn nước tiểu', 'Renal pyramid (medulla)', path), k % 3 ? '#7d4034' : '#86493b', 'rgba(74, 28, 22, .6)', 2);
        for (let i = 0; i < 17; i += 1) { const t = -.86 + i * .1075; pen.line(curve([[x, y], foot(t * .5, .4), foot(t, 1)]), i % 2 ? 'rgba(52, 16, 13, .30)' : 'rgba(228, 178, 156, .22)', 1.7); }
      }
      for (const [k, size] of [[.07, .034], [.36, .030], [.58, .040], [.80, .028]]) { const i = Math.floor(k * n), [x, y] = skin[i], [a, b] = inward(i); pen.flesh(pen.named('Sẹo: chỗ thận đã hỏng', 'Cortical scar', curve([[x - b * size - a * .02, y + a * size - b * .02], [x + a * RIND * .5 - b * size * .4, y + b * RIND * .5 + a * size * .4], [x + a * RIND * 1.7, y + b * RIND * 1.7], [x + a * RIND * .5 + b * size * .4, y + b * RIND * .5 - a * size * .4], [x + b * size - a * .02, y - a * size - b * .02]], 1, true)), 'rgba(222, 200, 184, .82)', null); }
      for (const [x, y, r] of [[.105, .435, .026], [.215, -.165, .019]]) { pen.flesh(pen.named('Nang nước nhỏ', 'Acquired cyst', curve(Array.from({length: 10}, (_, i) => [x + r * Math.cos(i * TAU / 10), y + r * Math.sin(i * TAU / 10)]), 1, true)), '#58717a', '#dcc6b4', 3); pen.dot(x - r * .3, y + r * .35, 4, 'rgba(255, 255, 255, .35)'); }
      ink.restore(); pen.line(whole, '#d8bba6', 5);
      const g = new T.BufferGeometry(), corners = [[-.34, .60 - 1.18], [.34, .60 - 1.18], [.34, .60], [-.34, .60]]; g.setAttribute('position', new T.BufferAttribute(new Float32Array(corners.flatMap(([x, y]) => onKidney(x, y, .002))), 3)); g.setAttribute('normal', new T.BufferAttribute(new Float32Array(corners.flatMap(() => out)), 3)); g.setAttribute('uv', new T.BufferAttribute(new Float32Array([0, 1, 1, 1, 1, 0, 0, 0]), 2)); g.setIndex([0, 1, 2, 0, 2, 3]);
      const mesh = new T.Mesh(g, tinted(T, {map: pen.texture(T, [164, 112, 90]), roughness: .42, clearcoat: .5, transparent: true, side: T.DoubleSide, move: 'transformed.y -= uBreath * .03; vec3 c = vec3(.6, -4.96, -.12); transformed = c + (transformed - c) * (1. - .09 * uWorn);', after: 'gl_FragColor.a *= uShow * uHalf * (1. - uDim); if (gl_FragColor.a < .01) discard;'}, {}, {uBreath: this.u.uBreath, uWorn: own.uWorn, uShow: own.uShow, uHalf: own.uHalf, uDim: own.uDim}, ''));
      mesh.renderOrder = 1.3; mesh.frustumCulled = false; mesh.userData.name = (x, y) => { const k = 1 / (1 - .09 * own.uWorn.value), [a, b] = [right, up].map(axis => axis.reduce((sum, v, i) => sum + v * ([.6, -4.96, -.12][i] - at[i]), 0)); return pen.find(a + (x - a) * k, b + (y - b) * k); };          // thận teo lại quanh điểm này
      return mesh;
    }

    // Mạc nối lớn: tấm mỡ rủ trước ruột như chiếc tạp dề, chỗ mỡ trong bụng đọng lại nhiều. Bộ lưới gốc không có, nên dựng tại đây: một
    // tấm cong theo mặt trong thành bụng, bám vào đại tràng ngang. Múi mỡ to nhỏ không đều, chen nhau theo nếp rủ; các mạch của mạc nối chạy từ
    // trên xuống, toả nhánh trên mặt mỡ.
    apron() {
      const {T} = this, wide = 200, tall = 130, spots = [], tones = [], faces = [], v = new T.Vector3(), crease = new T.Color('#b0702f'), top = new T.Color('#f2c777'), warm = new T.Color('#e09a4c'), tone = new T.Color();
      const seeds = new Map(), chance = (i, j, k) => .08 + .84 * (Math.abs(Math.sin(i * 127.1 + j * 311.7 + k * 74.7) * 43758.5453) % 1);
      const lobe = (x, y) => {          // độ phồng của múi mỡ gần nhất: 1 ở đỉnh múi, xuống dần tới khe
        const i = Math.floor(x), j = Math.floor(y); let near = 9, next = 9;
        for (let p = i - 1; p < i + 2; p += 1) for (let q = j - 1; q < j + 2; q += 1) {
          const id = (p + 500) * 1000 + q + 500; let seed = seeds.get(id);
          if (!seed) seeds.set(id, seed = [p + chance(p, q, 1), q + chance(p, q, 2)]);
          const far = Math.hypot(seed[0] - x, seed[1] - y); if (far < near) { next = near; near = far; } else if (far < next) next = far;
        }
        return ease((next - near) / .55);
      };
      const place = (a, y, side, down, lift = 0) => {          // độ phồng tại một chỗ trên tấm mỡ, và đặt v lên đó
        const u = a + .07 * rough(a * 4, y * 3, 2), w = y + .07 * rough(a * 4 + 9, y * 3, 7), many = clamp(.5 + .9 * rough(a * 1.7, y * 1.7, 11)), big = lobe(u / .20, w / .27), mid = lobe(u / .105 + 40, w / .13), fine = lobe(u / .05 + 90, w / .055);
        const rim = span(1 - Math.abs(side), 0, .10) * span(1 - down, 0, .10), fold = Math.sin(a * 8.5 + 2.4 * rough(a * 1.5, y * 1.2, 5)) * (.25 + .75 * down);
        const r = .96 + (.044 * big * (1 - .5 * many) + .032 * mid * (.4 + .6 * many) + .008 * fine + .030 * fold + .04 * rough(a * 2.6, y * 2.6, 1) + .06) * rim + lift;
        v.set(Math.sin(a) * r, y, Math.cos(a) * r * .95 + .03); return .42 * big + .38 * mid + .20 * fine;
      };
      const edge = side => -6.60 + .13 * rough(side * 4.4, 2, 5) + .05 * rough(side * 13, 6, 3) + .42 * Math.abs(side) ** 3, brim = side => -5.52 + (side < 0 ? .19 : .50) * Math.abs(side) ** 1.7;
      for (let j = 0; j <= tall; j += 1) for (let i = 0; i <= wide; i += 1) {
        const side = i / wide * 2 - 1, a = side * (1.06 + .05 * rough(1, j * .05, 4)), down = j / tall, y = mix(brim(side), edge(side), down), swell = place(a, y, side, down);
        spots.push(v.x, v.y, v.z);
        tone.copy(crease).lerp(top, clamp(.10 + swell * 1.05)).lerp(warm, .45 * clamp(.5 + rough(a * 3.1 + 4, y * 2.7, 9))); tones.push(tone.r, tone.g, tone.b, span(1 - Math.abs(side), 0, .12));
        if (i < wide && j < tall) { const p = j * (wide + 1) + i; faces.push(p, p + wide + 1, p + 1, p + 1, p + wide + 1, p + wide + 2); }
      }
      // Mạch của mạc nối: mỗi động mạch có một tĩnh mạch đi kèm
      const vessel = (from, to, start, stop, radius, color) => {
        const line = Array.from({length: 21}, (_, k) => { const t = k / 20, side = mix(from, to, t) + (.05 * Math.sin(t * 7 + from * 9) + .018 * Math.sin(t * 19 + from * 5)) * t, down = mix(start, stop, t); place(side * 1.06, mix(brim(side), edge(side), down), side, down, .0055); return v.toArray(); });
        const {position, index} = pipe(T, line, line.map((_, k) => radius * mix(1, .35, k / 20)), 6), first = spots.length / 3, c = new T.Color(color);
        for (const x of position) spots.push(x); for (const x of index) faces.push(x + first); for (let k = 0; k < position.length; k += 3) tones.push(c.r, c.g, c.b, 1);
      };
      for (const [k, side] of [-.74, -.46, -.17, .13, .41, .70].entries()) {
        const drift = .07 * Math.sin(k * 2.3), long = .74 + .16 * Math.abs(Math.sin(k * 1.9));
        for (const [shift, radius, color] of [[0, .0078, '#a83428'], [.020, .0092, '#4d5a8f']]) vessel(side + shift, side + drift + shift, .02, long, radius, color);
        vessel(side + drift * .3, side + drift * .3 + .13, .28, .62, .0052, '#a83428'); vessel(side + drift * .55, side + drift * .55 - .12, .46, .80, .0048, '#a83428');
      }
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(Float32Array.from(spots), 3)); g.setAttribute('color', new T.BufferAttribute(Float32Array.from(tones), 4)); g.setIndex(new T.BufferAttribute(Uint32Array.from(faces), 1)); g.computeVertexNormals();
      const mesh = new T.Mesh(g, new T.MeshPhysicalMaterial({vertexColors: true, roughness: .42, clearcoat: .55, clearcoatRoughness: .4, side: T.DoubleSide, transparent: true}));
      mesh.renderOrder = 2.5;
      return mesh;
    }

    // Tâm nhĩ trái vẽ riêng: thành dày chừng 2 mm dựng từ mặt ngoài của lưới giải phẫu, rồi bổ ra để nhìn thấy tiểu nhĩ trái, cái túi nhỏ nhô ra
    // trước, thông với buồng nhĩ qua một cổ hẹp. Mặt trong tiểu nhĩ có gờ cơ lược, phần còn lại của tâm nhĩ trái thì nhẵn.
    chamber({position, index, parts}) {
      const {T, u} = this, V = (...p) => new T.Vector3(...p), own = new Map(), spots = [], faces = [], group = new T.Group(), THICK = .022;
      let start = 0;
      for (const [name, count] of parts) {
        if (name === 'Tâm nhĩ trái') for (let i = start * 3; i < (start + count) * 3; i += 1) {
          const v = index[i];
          if (!own.has(v)) { own.set(v, own.size); spots.push(position[v * 3], position[v * 3 + 1], position[v * 3 + 2]); }
          faces.push(own.get(v));
        }
        start += count;
      }
      const bag = sac({position: spots, index: faces}), fine = refine(bag, 2), many = fine.position.length / 3, face = V(...TWO_ROOMS.face).normalize(), plane = new T.Vector4(...face, TWO_ROOMS.level);
      const shape = (spots, index, more = {}) => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(spots), 3)); g.setIndex(new T.BufferAttribute(new Uint32Array(index), 1)); for (const [key, [values, size]] of Object.entries(more)) g.setAttribute(key, new T.BufferAttribute(new Float32Array(values), size)); if (!more.normal) g.computeVertexNormals(); return g; };
      const away = shape(fine.position, fine.index).attributes.normal.array, inner = fine.position.map((x, i) => x - away[i] * THICK), skin = [], loops = rims(fine.index), twice = list => { const all = new Float32Array(many * 6); all.set(list); all.set(list, many * 3); return all; }, both = twice(inner); both.set(fine.position);
      for (let i = 0; i < fine.index.length; i += 3) { const a = fine.index[i], b = fine.index[i + 1], c = fine.index[i + 2]; skin.push(a, b, c, a + many, c + many, b + many); }
      for (const loop of loops) loop.forEach((a, i) => { const b = loop[(i + 1) % loop.length]; skin.push(a, b, a + many, b, b + many, a + many); });          // vòng van và miệng các tĩnh mạch phổi
      const know = {uCloud: u.uCloud, uTime: u.uTime, uQuiver: u.uQuiver, uShell: u.uShell, uPlane: {value: plane}}, move = 'transformed += away * uQuiver * .010 * shiver(position);', open = 'if (dot(v_at, uPlane.xyz) > uPlane.w) discard; gl_FragColor.a *= uShell;';
      const cutTone = 'float strand = cloud(v_at * vec3(9., 5., 9.)); vec3 flesh = mix(vec3(.60, .135, .105), vec3(.40, .060, .048), smoothstep(.15, .85, strand));', pouch = 'float pouch = smoothstep(.06, .20, v_at.z);';
      const wall = new T.Mesh(shape(both, skin, {deep: [new Float32Array(many * 2).fill(1, 0, many), 1], away: [twice(away), 3]}),
        tinted(T, {color: '#ffffff', roughness: .52, clearcoat: .3, transparent: true, move, after: open, relief: 'cloud(v_at * 7.) * .004'}, {deep: 1, away: 3}, know, `${pouch}
        float grain = cloud(v_at * 4.6); vec3 lining = mix(mix(vec3(.56, .185, .145), vec3(.44, .115, .088), grain), mix(vec3(.47, .085, .062), vec3(.33, .045, .036), grain), pouch);
        diffuseColor.rgb = mix(lining, mix(vec3(.46, .062, .050), vec3(.62, .33, .13), smoothstep(.52, .72, grain)), step(.5, v_deep));`));
      const cut = section(T, {position: fine.position, inner, away, index: fine.index}, plane);
      const slab = new T.Mesh(shape(cut.position, cut.index, {normal: [cut.normal, 3], deep: [cut.deep, 1], away: [cut.away, 3]}), tinted(T, {color: '#ffffff', roughness: .55, clearcoat: .35, transparent: true, side: T.DoubleSide, move, after: 'gl_FragColor.a *= uShell;'}, {deep: 1, away: 3}, know, `${cutTone}
        diffuseColor.rgb = mix(mix(flesh, vec3(.82, .56, .47), smoothstep(.24, .06, v_deep) * .85), vec3(.86, .62, .28), smoothstep(.76, .93, v_deep) * .85);`));
      // Cơ lược: từ điểm giữa lòng tiểu nhĩ bắn tia ra thành, nối các chỗ gặp thành những bó cơ vòng quanh túi, vài bó nhỏ bắc chéo từ bó nọ sang bó kia
      const near = []; for (let i = 0; i < fine.index.length; i += 3) { const a = fine.index[i] * 3, b = fine.index[i + 1] * 3, c = fine.index[i + 2] * 3; if (inner[a + 2] > .02) near.push(inner[a], inner[a + 1], inner[a + 2], inner[b] - inner[a], inner[b + 1] - inner[a + 1], inner[b + 2] - inner[a + 2], inner[c] - inner[a], inner[c + 1] - inner[a + 1], inner[c + 2] - inner[a + 2]); }
      const hit = ({x, y, z}, {x: dx, y: dy, z: dz}) => {
        let best = 9;
        for (let i = 0; i < near.length; i += 9) {
          const ex = near[i + 3], ey = near[i + 4], ez = near[i + 5], fx = near[i + 6], fy = near[i + 7], fz = near[i + 8], px = dy * fz - dz * fy, py = dz * fx - dx * fz, pz = dx * fy - dy * fx, det = ex * px + ey * py + ez * pz;
          if (det < 1e-12 && det > -1e-12) continue;
          const sx = x - near[i], sy = y - near[i + 1], sz = z - near[i + 2], u = (sx * px + sy * py + sz * pz) / det; if (u < 0 || u > 1) continue;
          const qx = sy * ez - sz * ey, qy = sz * ex - sx * ez, qz = sx * ey - sy * ex, w = (dx * qx + dy * qy + dz * qz) / det; if (w < 0 || u + w > 1) continue;
          const far = (fx * qx + fy * qy + fz * qz) / det; if (far > .004 && far < best) best = far;
        }
        return best;
      };
      const lane = new T.CatmullRomCurve3([V(.372, -2.768, .135), V(.420, -2.735, .215), V(.480, -2.733, .305), V(.533, -2.790, .375), V(.548, -2.850, .440)]), comb = {position: [], away: [], index: []}, RAYS = 15;
      const spoke = (t, turn) => { const from = lane.getPointAt(clamp(t)), axle = lane.getTangentAt(clamp(t)), one = axle.clone().cross(face).normalize(), two = one.clone().cross(axle), way = one.multiplyScalar(Math.cos(turn)).addScaledVector(two, Math.sin(turn)).addScaledVector(axle, .22 * Math.sin(turn * 2 + t * 40)).normalize(), far = hit(from, way); return far < .26 ? [from.addScaledVector(way, far * .985).toArray(), way] : null; };
      const bundle = (list, radii) => { const all = list.filter(Boolean); if (all.length < 4) return; const {position, index} = pipe(T, all.map(([at]) => at), radii(all.length), 7), first = comb.position.length / 3, each = position.length / 3 / (all.length * 5 + 1); for (const x of position) comb.position.push(x); for (let i = 0; i < position.length / 3; i += 1) comb.away.push(...all[Math.min(all.length - 1, Math.round(Math.floor(i / each) / 5))][1]); for (const i of index) comb.index.push(first + i); };
      for (let k = 0; k < 10; k += 1) bundle(Array.from({length: RAYS + 1}, (_, j) => spoke(k / 9.6 + .012 * Math.sin(k * 5.1), j / RAYS * TAU)), n => Array.from({length: n}, (_, j) => .0085 + .0035 * Math.abs(Math.sin(k * 2.3 + j * .9))));
      for (let k = 0; k < 14; k += 1) bundle(Array.from({length: 6}, (_, j) => spoke((k % 9 + j / 5) / 9.6, Math.PI + (k * 2.4) % 3.1 - 1.5 + j * .10 * (k % 2 ? 1 : -1))), n => Array.from({length: n}, () => .0062));
      const ridges = new T.Mesh(shape(comb.position, comb.index, {away: [comb.away, 3]}), tinted(T, {color: '#ffffff', roughness: .42, clearcoat: .6, transparent: true, side: T.DoubleSide, move, after: open.replace('> uPlane.w', '> uPlane.w - .004')}, {away: 3}, know, `${cutTone}
        diffuseColor.rgb = gl_FrontFacing ? mix(vec3(.60, .15, .115), vec3(.43, .075, .058), cloud(v_at * 6.)) : flesh;`));
      for (const [mesh, order] of [[wall, .2], [slab, .3], [ridges, .25]]) { mesh.renderOrder = order; mesh.frustumCulled = false; group.add(mesh); }
      const at = v => V().fromArray(fine.position, v * 3), ring = loops.find(loop => loop.includes(bag.ring)).map(at);
      this.mitral = new Valve(T, ring, V(.65, -.35, .67).normalize(), V(.13, -2.84, .24), tinted(T, {color: '#e6c3aa', roughness: .45, clearcoat: .4, side: T.DoubleSide, transparent: true, after: 'if (dot(v_at, uPlane.xyz) > uPlane.w) discard;'}, {}, {uPlane: u.uPlane}, ''));
      this.mitral.mesh.renderOrder = .5;
      this.mouths = loops.filter(loop => !loop.includes(bag.ring)).map(loop => loop.map(at).reduce((sum, p) => sum.add(p), V()).divideScalar(loop.length));          // miệng các tĩnh mạch phổi
      group.visible = false; group.userData = {fine, inner, cut, plane, comb};
      return group;
    }

    // Tâm thất trái bổ dọc theo trục của nó, nhìn thẳng vào lòng: nửa sau giữ nguyên, mặt cắt cho thấy thành cơ dày chừng 1 cm và chỗ đã chết ở mỏm.
    // Lưới giải phẫu có cả mặt ngoài lẫn mặt trong của thành, nên mặt cắt là chỗ mặt phẳng đi qua hai mặt đó.
    ventricle() {
      const {T, u} = this, V = (...p) => new T.Vector3(...p), own = new Map(), spots = [], faces = [], source = this.heart.geometry, from = source.attributes.position.array; let start = 0;
      for (const [name, count] of this.heart.userData.parts) {
        if (name === 'Tâm thất trái') for (let i = start * 3; i < (start + count) * 3; i += 1) { const v = source.index.array[i]; if (!own.has(v)) { own.set(v, own.size); spots.push(from[v * 3], from[v * 3 + 1], from[v * 3 + 2]); } faces.push(own.get(v)); }
        start += count;
      }
      const {position: P, index: I} = refine({position: spots, index: faces}, 1), g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(P, 3)); g.setIndex(new T.BufferAttribute(I, 1)); g.computeVertexNormals();
      const N = g.attributes.normal.array, many = P.length / 3, at = v => V().fromArray(P, v * 3), mid = V();
      const inside = v => (mid.x - P[v * 3]) * N[v * 3] + (mid.y - P[v * 3 + 1]) * N[v * 3 + 1] + (mid.z - P[v * 3 + 2]) * N[v * 3 + 2] > 0;
      for (let turn = 0; turn < 3; turn += 1) { const next = V(); let n = 0; for (let v = 0; v < many; v += 1) if (!turn || inside(v)) { next.add(at(v)); n += 1; } mid.copy(next.divideScalar(n)); }
      const down = this.apex.clone().sub(mid).normalize(), face = V(Math.sin(30 * RAD) * Math.cos(30 * RAD), Math.sin(30 * RAD), Math.cos(30 * RAD) * Math.cos(30 * RAD));
      face.addScaledVector(down, -face.dot(down)).normalize(); const across = face.clone().cross(down); this.cavity = {mid, down, across, face};
      // Máu quẩn chậm ngay phía trên chỗ đã chết, xoay trong mặt phẳng dọc của tâm thất, nằm gọn trong lòng và phía sau mặt cắt
      this.eddy = [mid.clone().addScaledVector(down, .185).addScaledVector(across, .018).addScaledVector(face, -.08), across.clone().multiplyScalar(.092), down.clone().multiplyScalar(.128), .11];
      // deep: 0 là mặt trong của thành, 1 là mặt ngoài. Cùng một hướng nhìn từ giữa lòng thất ra, mặt nào gần hơn là mặt trong.
      const first = new Map(), way = Array.from({length: many}, (_, v) => { const p = at(v).sub(mid), r = p.length(), key = p.divideScalar(r).toArray().map(x => Math.round(x * 7)).join(); first.set(key, Math.min(first.get(key) || 9, r)); return [key, r]; });
      let deep = Float32Array.from(way, ([key, r], v) => !inside(v) && r > first.get(key) + .055 ? 1 : 0);
      for (let turn = 0; turn < 6; turn += 1) { const sum = new Float32Array(many), n = new Float32Array(many); for (let t = 0; t < I.length; t += 1) { const v = I[t], w = I[t % 3 === 2 ? t - 2 : t + 1]; sum[v] += deep[w]; n[v] += 1; sum[w] += deep[v]; n[w] += 1; } deep = deep.map((old, v) => old * .4 + .6 * sum[v] / n[v]); }
      g.setAttribute('deep', new T.BufferAttribute(deep, 1));
      const know = Object.fromEntries(['uCloud', 'uTime', 'uBeat', 'uForce', 'uDead', 'uApex'].map(key => [key, u[key]]));
      const move = `float gone = uDead * smoothstep(.38, .2, distance(position, uApex)), pull = squeeze() * uForce * smoothstep(-2.62, -3.05, position.y) * (1. - gone);
          vec3 mid = vec3(.3, -3.1, .28), d = transformed - mid; float turn = pull * .10; d.xz = mat2(cos(turn), -sin(turn), sin(turn), cos(turn)) * d.xz;
          transformed = mid + d * (1. - vec3(.085, .05, .085) * pull); vec3 heart = vec3(${mid.toArray().map(x => x.toFixed(4)).join(', ')}); transformed += (heart - transformed) * .16 * pull * (1. - min(deep, 1.)) + normalize(position - heart) * .0634 * gone * (1. - min(deep, 1.));`;          // co bóp thì thành dày lên, lòng hẹp lại; chỗ đã chết thành sẹo thì mỏng đi
      const tone = `float grain = cloud(v_at * 6.), away = distance(v_at, uApex) + (cloud(v_at * 3.) - .5) * .12, gone = uDead * smoothstep(.40, .28, away);`;
      const cutBy = (face, level, fade, roof) => {
      const heart = mid.clone().addScaledVector(face, level - face.dot(mid)), axle = down.clone().addScaledVector(face, -face.dot(down)).normalize(), over = face.clone().cross(axle), plane = new T.Vector4(...face, level), seen = {...know, uFade: u[fade], uPlane: {value: plane}};
      // Mặt phẳng cắt lưới thành từng đoạn thẳng; từ giữa lòng thất bắn tia ra bốn phía: chỗ gặp đầu là mặt trong của thành, chỗ gặp sau là mặt ngoài
      const segments = [], slit = (a, b, c, list = segments) => { const ends = []; for (const [p, q] of [[a, b], [b, c], [c, a]]) { const x = p.dot(face) - level, y = q.dot(face) - level; if (x > 0 !== y > 0) { const at = p.clone().lerp(q, x / (x - y)).sub(heart); ends.push([at.dot(axle), at.dot(over)]); } } if (ends.length === 2) list.push(ends); };
      for (let t = 0; t < I.length; t += 3) slit(at(I[t]), at(I[t + 1]), at(I[t + 2]));
      let three = []; this.eachVertex('heart', 'Tâm thất phải', (x, y, z) => { three.push(V(x, y, z)); if (three.length === 3) { slit(...three); three = []; } });          // mặt bên kia của vách liên thất thuộc về tâm thất phải
      const RAYS = 220, shoot = (list, k) => {
        const c = Math.cos(k / RAYS * TAU), d = Math.sin(k / RAYS * TAU), hits = [];
        for (const [p, q] of list) { const x = q[0] - p[0], y = q[1] - p[1], det = c * y - d * x; if (Math.abs(det) < 1e-9) continue; const r = (p[0] * y - p[1] * x) / det, m = (p[0] * d - p[1] * c) / det; if (m >= 0 && m <= 1 && r > 0) hits.push(r); }
        return hits.sort((a, b) => a - b);
      }, found = Array.from({length: RAYS}, (_, k) => {
        const hits = shoot(segments, k); return hits.length > 1 && hits[1] - hits[0] > .02 && hits[1] - hits[0] < .26 ? [hits[0], Math.min(hits[1], hits[0] + .112)] : null;
      });
      const near = (k, j) => found[(k + j + RAYS) % RAYS], beam = Array.from({length: 11}, (_, i) => i - 5);          // mép hở ở đáy tâm thất thì tỉa bớt; chỗ thất phải bám vào thì nắn cho trơn
      const wall = Array.from({length: RAYS + 1}, (_, k) => [-3, -2, -1, 0, 1, 2, 3].every(j => near(k, j)) ? [0, 1].map(side => { const all = beam.map(j => near(k, j)).filter(Boolean); return all.reduce((sum, hits) => sum + hits[side], 0) / all.length; }) : null);
      const cut = {position: [], normal: [], deep: [], index: []}, STEPS = 6;
      wall.forEach((hits, k) => { for (let j = 0; j <= STEPS; j += 1) { const r = hits ? mix(hits[0], hits[1], j / STEPS) : 0, p = heart.clone().addScaledVector(axle, Math.cos(k / RAYS * TAU) * r).addScaledVector(over, Math.sin(k / RAYS * TAU) * r); cut.position.push(...p); cut.normal.push(...face); cut.deep.push(j / STEPS); } });
      for (let k = 0; k < RAYS; k += 1) if (wall[k] && wall[k + 1]) for (let j = 0; j < STEPS; j += 1) { const a = k * (STEPS + 1) + j, b = a + STEPS + 1; cut.index.push(a, a + 1, b, b, a + 1, b + 1); }
      if (roof) {          // chỗ thất trái bám vào vòng van: cơ mỏng dần; rãnh nhĩ thất đầy mỡ, trong đó có động mạch mũ, tĩnh mạch tim lớn và xoang vành
        const shell = [], spot = (k, r, lift = 0) => heart.clone().addScaledVector(axle, Math.cos(k / RAYS * TAU) * r).addScaledVector(over, Math.sin(k / RAYS * TAU) * r).addScaledVector(face, lift), push = (p, deep) => { cut.position.push(...p); cut.normal.push(...face); cut.deep.push(deep); };
        for (let t = 0; t < roof.index.length; t += 3) slit(...[0, 1, 2].map(k => V().fromArray(roof.position, roof.index[t + k] * 3)), shell);
        const strip = (list, tone, lift = 0) => (list[1][0] < list[0][0] ? list.reverse() : list).forEach(([k, lo, hi], n) => { const first = cut.deep.length; for (let j = 0; j <= STEPS; j += 1) push(spot(k, mix(lo, hi, j / STEPS), lift), tone(j / STEPS)); if (n) for (let j = 0; j < STEPS; j += 1) { const a = first - STEPS - 1 + j, b = first + j; cut.index.push(a, a + 1, b, b, a + 1, b + 1); } });
        const vessel = (k, r, wide, tone) => { const mid = spot(k, r); for (const [size, deep, lift] of [[wide, tone, .0015], [wide * .66, tone + 1, .003]]) { const first = cut.deep.length; push(mid.clone().addScaledVector(face, lift), deep); for (let j = 0; j <= 24; j += 1) push(mid.clone().addScaledVector(face, lift).addScaledVector(axle, Math.cos(j / 24 * TAU) * size).addScaledVector(over, Math.sin(j / 24 * TAU) * size * .86), deep); for (let j = 1; j <= 24; j += 1) cut.index.push(first, first + j, first + j + 1); } };
        const last = wall.findIndex((hits, k) => hits && !wall[k + 1]), next = wall.findIndex((hits, k) => hits && k > last), front = [], back = [];
        for (let k = last; k < next; k += 1) { const [lo] = shoot(segments, k), [up] = shoot(shell, k); if (!lo || !up || up - lo < .006) break; front.push([k, lo, up]); }
        for (let k = next; k > last; k -= 1) { const [lo, far] = shoot(segments, k), up = far || shoot(shell, k)[0] || (back.length && back[back.length - 1][2]); if (!lo || !up || up - lo < .006) break; back.push([k, lo, up]); }
        const taper = front.map(([k, lo, up], i) => [k, mix(wall[last][0], lo, ease(i / 3)), mix(wall[last][1], lo + (up - lo) * mix(.80, .30, i / front.length), ease(i / 3))]);
        strip(taper, t => t); strip(back.map(([k, lo, up], i) => [k, mix(wall[next][0], lo, ease(i / 3)), mix(wall[next][1], up, ease(i / 3))]), t => t);
        const under = []; for (let k = last - 34; k < last; k += 1) { const [up] = shoot(shell, k); if (up && up > wall[k][1]) under.push([k, wall[k][1], mix(wall[k][1], up, ease((k - last + 34) / 16))]); }
        strip([...under, ...taper.map(([k, , hi], i) => [k, hi, Math.max(hi, front[i][2])])], () => 2);
        const groove = Array.from({length: 27}, (_, i) => { const k = next + 11 - i, hits = shoot(shell, k); return [k, (wall[k] || [])[1] || shoot(segments, k)[1] || hits[hits.length - 1]]; }).filter(([, r]) => r), [low, high] = [groove[0][1], groove[groove.length - 1][1]];
        strip(groove.map(([k, r], i) => { const t = i / (groove.length - 1); return [k, r, Math.max(r, mix(low, high, t) + .026 * Math.sin(Math.PI * t))]; }), () => 2);
        const [k1, , up1] = front[Math.round(front.length * .42)], k2 = last - 7, k3 = next - 2, [, r3] = groove.find(([k]) => k === k3) || groove[0];
        vessel(k1, up1 - .019, .0135, 3); vessel(k2, (wall[k2][1] + shoot(shell, k2)[0]) / 2, .0145, 5); vessel(k3, r3 + .038, .030, 5);
      }
      const flat = new T.BufferGeometry(); for (const [key, size] of [['position', 3], ['normal', 3], ['deep', 1]]) flat.setAttribute(key, new T.BufferAttribute(Float32Array.from(cut[key]), size)); flat.setIndex(cut.index);
      const group = new T.Group();
      const bowl = new T.Mesh(g, tinted(T, {color: '#ffffff', roughness: .46, clearcoat: .5, transparent: true, side: T.DoubleSide, move, after: 'if (dot(v_at, uPlane.xyz) > uPlane.w) discard; gl_FragColor.a *= uFade;',
        relief: 'abs(sin(dot(v_at, vec3(21., 9., -13.)) + 2.2 * cloud(v_at * 2.6))) * .010 * smoothstep(.62, .2, distance(v_at, uApex)) + cloud(v_at * 8.) * .003'}, {deep: 1}, seen, `${tone}
        diffuseColor.rgb = mix(mix(vec3(.50, .105, .085), vec3(.27, .045, .040), grain), mix(vec3(.62, .55, .50), vec3(.40, .34, .32), grain), gone * .92);`));
      const slab = new T.Mesh(flat, tinted(T, {color: '#ffffff', roughness: .55, clearcoat: .35, transparent: true, side: T.DoubleSide, move, after: 'gl_FragColor.a *= uFade;'}, {deep: 1}, seen, `${tone}
        float strand = texture2D(uCloud, vec2(v_deep * 1.9 + cloud(v_at * 2.) * .5, dot(v_at, vec3(.9, .5, -.7)) * 1.1)).r;
        vec3 flesh = mix(vec3(.60, .115, .090), vec3(.36, .050, .042), smoothstep(.1, .9, strand)), scar = mix(vec3(.70, .63, .57), vec3(.52, .45, .41), smoothstep(.2, .8, strand));
        diffuseColor.rgb = mix(flesh, scar, gone * .95);
        diffuseColor.rgb += vec3(.45, .10, .03) * uDead * smoothstep(.27, .33, away) * smoothstep(.44, .37, away);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.80, .50, .42), smoothstep(.09, .02, v_deep) * .8);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.86, .62, .28), smoothstep(.93, .985, v_deep) * .85);
        if (v_deep > 1.5) diffuseColor.rgb = v_deep < 2.5 ? mix(vec3(.84, .56, .24), vec3(.62, .36, .12), cloud(v_at * 11.)) : v_deep < 3.5 ? vec3(.72, .22, .16) : v_deep < 4.5 ? vec3(.20, .010, .012) : v_deep < 5.5 ? vec3(.30, .36, .60) : vec3(.045, .040, .13);`));
      for (const [mesh, order] of [[bowl, .2], [slab, .3]]) { mesh.renderOrder = order; mesh.frustumCulled = false; group.add(mesh); }
      group.visible = false; group.userData = {wall, plane}; return group;
      };
      const long = cutBy(face, face.dot(mid), 'uSlice'), two = cutBy(V(...TWO_ROOMS.face).normalize(), TWO_ROOMS.level, 'uShell', this.atrium.userData.fine);
      this.pillars = this.muscles(P, deep, know, move); this.beyond = two;
      return long;
    }

    // Hai cơ nhú mọc từ thành tự do của tâm thất trái, ngay dưới hai mép van hai lá, mỗi cơ có vài đầu; dây chằng từ đó giữ mép van cho khỏi lật.
    // Đầu cơ nhú cách vòng van chừng 23,5 mm (Sakai 1999, đo trên 57 quả tim lành, 10.1016/S0022-5223(99)70008-5).
    muscles(P, deep, know, move) {
      const {T, u, mitral} = this, V = (...p) => new T.Vector3(...p), {down} = this.cavity, base = mitral.mid, long = this.apex.clone().sub(base), heads = [], spots = [], index = [], rel = V();
      const reach = (h, d) => {          // từ trục dọc của tâm thất, ở độ sâu h, đi theo hướng d thì tới mặt trong của thành là bao xa
        const c = base.clone().addScaledVector(long, h); let sum = 0, n = 0;
        for (let v = 0; v < deep.length; v += 1) if (deep[v] < .3) { rel.set(P[v * 3], P[v * 3 + 1], P[v * 3 + 2]).sub(c); const up = rel.dot(down); if (Math.abs(up) > .045) continue; const far = rel.addScaledVector(down, -up).length(); if (rel.dot(d) > .965 * far) { sum += far; n += 1; } }
        return n ? sum / n : .18;
      };
      for (const side of [-1, 1]) {
        const d = mitral.x.clone().multiplyScalar(Math.cos(112 * RAD)).addScaledVector(mitral.y, side * Math.sin(112 * RAD)); d.addScaledVector(down, -d.dot(down)).normalize();
        const twist = down.clone().cross(d), spot = (h, part, turn) => { const way = d.clone().addScaledVector(twist, turn).normalize(); return base.clone().addScaledVector(long, h).addScaledVector(way, reach(h, way) * part); };
        const finger = (line, radii) => { const {position, index: faces} = pipe(T, line.map(p => p.toArray()), radii, 16), first = spots.length / 3; for (const x of position) spots.push(x); for (const i of faces) index.push(first + i); };
        finger([spot(.80, 1.04, 0), spot(.68, .97, 0), spot(.56, .89, 0), spot(.45, .80, 0), spot(.36, .72, 0), spot(.33, .70, 0)], [.022, .068, .072, .060, .040, .004]);
        for (const [turn, top] of [[.02, .255], [.24, .285], [-.23, .295]]) {          // thân cơ to, chỉ chẻ thành vài đầu ở phần trên
          const line = [spot(.48, .83, turn * .25), spot(.39, .75, turn * .7), spot(top + .03, .67, turn), spot(top, .65, turn)];
          finger(line, [.050, .040, .026, .003]); heads.push({at: line[2].clone().lerp(line[3], .5), side});
        }
      }
      for (let i = 0; i < spots.length; i += 3) { const [x, y, z] = spots.slice(i, i + 3), bump = rough(x * 11, y * 11, z * 11) * .010; spots[i] += bump; spots[i + 1] += bump * .6; spots[i + 2] -= bump * .5; }
      mitral.tether(heads);
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(Float32Array.from(spots), 3)); g.setAttribute('deep', new T.BufferAttribute(new Float32Array(spots.length / 3), 1)); g.setIndex(index); g.computeVertexNormals();
      const mesh = new T.Mesh(g, tinted(T, {color: '#ffffff', roughness: .44, clearcoat: .55, transparent: true, side: T.DoubleSide, move, after: 'if (dot(v_at, uPlane.xyz) > uPlane.w) discard;', relief: 'cloud(v_at * vec3(7., 3., 7.)) * .006'}, {deep: 1}, {...know, uPlane: u.uPlane}, `float grain = cloud(v_at * 7.);
        diffuseColor.rgb = gl_FrontFacing ? mix(vec3(.55, .125, .098), vec3(.33, .060, .050), grain) : mix(vec3(.60, .115, .090), vec3(.42, .062, .050), grain);`));
      mesh.renderOrder = .22; mesh.frustumCulled = false; mesh.visible = false;
      return mesh;
    }

    // Một điểm trong lòng tâm thất trái đi theo nhịp bóp như thành tim trong hình (cùng phép dời với đoạn move của ventricle).
    beatOf(p, force) {
      const {mid} = this.cavity, pull = force * ease(clamp((-2.62 - p.y) / .43)), turn = pull * .10, x = p.x - .3, z = p.z - .28, c = Math.cos(turn), s = Math.sin(turn);
      p.set(.3 + (c * x + s * z) * (1 - .085 * pull), -3.1 + (p.y + 3.1) * (1 - .05 * pull), .28 + (c * z - s * x) * (1 - .085 * pull));
      return p.lerp(mid, .16 * pull);
    }

    // Một điểm nằm giữa bề dày vết sẹo ở mỏm tim, trên mặt cắt: chỗ đặt đầu mũi chỉ của nhãn.
    scar(angle) {
      const {wall} = this.sliced.userData, {mid, down, across} = this.cavity, [inner, outer] = wall[Math.round(((angle / TAU) + 1) % 1 * (wall.length - 1))], r = mix(inner, outer, .65);
      return mid.clone().addScaledVector(down, Math.cos(angle) * r).addScaledVector(across, Math.sin(angle) * r);
    }

    // Bỏ một bộ phận khỏi lưới gốc, để dựng lại bằng hình khác.
    without(group, name) {
      const kept = [], parts = []; let from = 0;
      for (const part of group.parts) { if (part[0] !== name) { kept.push(group.index.subarray(from * 3, (from + part[1]) * 3)); parts.push(part); } from += part[1]; }
      const index = new Uint32Array(kept.reduce((sum, own) => sum + own.length, 0)); let at = 0;
      for (const own of kept) { index.set(own, at); at += own.length; }
      group.index = index; group.parts = parts;
    }

    // Các động mạch đậu vân trái. Lưới gốc chỉ có những mẩu gốc cụt, nên bỏ đi và dựng lại cả nhánh: rời mặt trên của đoạn M1, chạy ngược
    // vào trong một quãng ngắn, qua chất thủng trước rồi xoè như nan quạt, nhỏ dần. Nhóm ngoài vòng quanh nhân bèo rồi hướng vào trong tới nhân
    // đuôi; nhóm trong ngắn hơn, đi gần thẳng lên cầu nhạt. Chín nhánh, là số trung bình trên 50 bán cầu (Marinković 1985, 3 đến 18); đường
    // kính không quá 0,84 mm (Marinković 1985, Stroke).
    fan() {
      const {T, u} = this, V = (...p) => new T.Vector3(...p), low = V(9, 9, 9), high = V(-9, -9, -9), m1 = this.m1Track, long = m1.curve.getLength(), stop = m1.flow(this.stopAt), all = {position: [], index: [], late: [], reach: []};
      this.eachVertex('deep', 'Nhân bèo trái', (x, y, z) => { low.min(V(x, y, z)); high.max(V(x, y, z)); });
      const size = high.clone().sub(low), sway = (i, k) => Math.sin(i * 7.3 + k * 2.1) * .6 + Math.sin(i * 3.1 + k * 4.7) * .4;
      const tube = (points, radii, far) => {          // far: quãng đường máu đã đi kể từ chỗ tắc; âm là nhánh nằm trước chỗ tắc
        const {position, index} = pipe(T, points.map(p => p.toArray()), radii, 7), first = all.position.length / 3, start = points[0];
        for (const v of position) all.position.push(v);
        for (const v of index) all.index.push(v + first);
        for (let i = 0; i < position.length; i += 3) { all.late.push(far > 0 ? 1 : 0); all.reach.push(Math.abs(far) + 1.7 * start.distanceTo(V(position[i], position[i + 1], position[i + 2]))); }
      };
      const branch = (i, from, marks, wide, twigs) => {
        const base = m1.curve.getPointAt(from), far = m1.flow(from * long) - stop, rough = new T.CatmullRomCurve3([base, ...marks(base)], false, 'centripetal');
        const points = Array.from({length: 11}, (_, k) => rough.getPointAt(k / 10).add(k > 1 && k < 10 ? V(sway(i, k), sway(i + 5, k) * .5, sway(i + 9, k)).multiplyScalar(.0045) : V(0, 0, 0)));
        tube(points, points.map((_, k) => wide * mix(1, .38, k / 10)), far);
        const way = new T.CatmullRomCurve3(points, false, 'centripetal');
        for (const [at, x, y, z] of twigs) {
          const p = way.getPointAt(at), away = V(x, y, z);
          tube([p, p.clone().addScaledVector(away, .35).add(V(0, .010, 0)), p.clone().addScaledVector(away, .7).add(V(0, .012, 0)), p.clone().add(away)], [wide * mix(1, .38, at) * .8, wide * .42, wide * .34, wide * .24], far);
        }
        return way;
      };
      for (let i = 0; i < 6; i += 1) {
        const w = i / 5, z = mix(high.z - size.z * .3, low.z + size.z * .38, w), side = [.34, .9, .62][i % 3], turn = i % 2 ? 1 : -1;
        const way = branch(i, mix(.34, .72, side * .7 + w * .3), base => [V(base.x - .006, base.y + .032, mix(base.z, z, .18)), V(base.x + .006, base.y + .055, mix(base.z, z, .42)), V(low.x + size.x * (side * .75 + .2), low.y + size.y * .28, mix(base.z, z, .85)),
          V(low.x + size.x * (side * .72 + .24), low.y + size.y * .62, z), V(low.x + size.x * (side * .5 + .22), high.y + .012, z - .01)], mix(.0042, .0034, (i * 5 % 6) / 5), [[mix(.46, .60, (i * 4 % 6) / 5), .006 * turn, .085, .036 * turn], [.68, -.012, .06, -.030 * turn], ...(i % 3 ? [[.82, -.022, .04, .02 * turn]] : [])]);
        if (i === 3) this.leak = way.getPointAt(.52);
      }
      for (let i = 0; i < 3; i += 1) {
        const w = i / 2, z = mix(high.z - size.z * .34, low.z + size.z * .5, w);
        branch(i + 20, mix(.27, .36, w), base => [V(base.x - .012, base.y + .034, mix(base.z, z, .3)), V(low.x + size.x * (.05 + .05 * (i % 2)), low.y + size.y * .20, mix(base.z, z, .8)), V(low.x + size.x * (.13 + .06 * (i % 2)), low.y + size.y * mix(.62, .48, w), z)], .0029, [[.55, .016, .05, .024 * (i % 2 ? 1 : -1)], [.75, -.010, .035, -.018 * (i % 2 ? 1 : -1)]]);
      }
      const g = new T.BufferGeometry();
      for (const [key, wide] of [['position', 3], ['late', 1], ['reach', 1]]) g.setAttribute(key, new T.BufferAttribute(Float32Array.from(all[key]), wide));
      g.setIndex(all.index); g.computeVertexNormals();
      return new T.Mesh(g, tinted(T, {color: '#ffffff', roughness: .35, clearcoat: .6}, {late: 1, reach: 1}, {uBeat: u.uBeat, uStrain: u.uStrain, uFront: u.uFront, uBack: u.uBack}, `float after = v_late * (1. - smoothstep(uFront - .5, uFront, v_reach)) * smoothstep(uBack - .5, uBack, v_reach + .001), beat = beatAt(5.2 + v_reach);
        diffuseColor.rgb = mix(vec3(.62, .035, .028) + vec3(.41, .11, .07) * beat + vec3(.95, .34, .10) * uStrain * (.35 + .65 * beat), vec3(.115, .055, .10), after);`));
    }

    // Các con đường trên cả cơ thể, đi đúng vòng tuần hoàn: cơ quan -> tĩnh mạch -> tim phải -> phổi -> tim trái -> động
    // mạch cảnh trái -> não. Đường, rượu ngấm từ ruột và mỡ quanh ruột đều theo tĩnh mạch mạc treo tràng trên và
    // tĩnh mạch cửa qua gan rồi mới về tim. Khói và bụi đi theo khí quản; hormone căng thẳng do não gọi tuyến thượng thận tiết ra.
    plan(lines) {
      const {T, u} = this, V = (...p) => new T.Vector3(...p), part = name => this.centre('heart', name), every = (list, step) => list.filter((_, i) => i % step === 0);
      const valve = V(...lines.aorta.p[0]), chamber = part('Tâm thất trái'), left = chamber.clone().lerp(valve, .4), atrium = part('Tâm nhĩ trái');
      const start = V(...lines.cca.p[0]), gaps = lines.aorta.p.map(p => start.distanceTo(V(...p))), branch = gaps.indexOf(Math.min(...gaps));
      const wide = (p, room) => Object.assign(p, {room}), along = ({p, r}, part = .62) => p.map((at, i) => wide(V(...at), r[i] * part));          // room: lòng mạch chỗ đó rộng bao nhiêu
      wide(left, .10); wide(valve, .055); wide(atrium, .10);
      const toBrain = [left, valve, ...every(along(lines.aorta, .72).slice(2, Math.max(3, branch - 1)), 3), ...every(along(lines.cca), 2), ...every(along(lines.ica), 2), ...along(lines.m1).slice(1)];
      const liver = V(-.6, -4.02, .22), lung = V(.8, -3.1, -.34);          // giữa gan và giữa phổi trái, nơi máu toả vào mao mạch rồi gom lại
      this.beds = [new T.Vector4(...liver, .62), new T.Vector4(...lung, .48)];
      const loop = [wide(part('Tâm nhĩ phải'), .10), wide(part('Tâm thất phải').lerp(V(...lines.lungartery[0]), .35), .10), ...every(lines.lungartery.slice(0, 12), 2).map((p, i) => wide(V(...p), mix(.075, .04, i / 5))), lung, ...every(lines.lungvein, 2), atrium];
      const fromLiver = [liver, V(...lines.hepatic[0]), V(...lines.hepatic[lines.hepatic.length - 1]), V(...lines.cava[lines.cava.length - 1]), ...loop, ...toBrain];
      const gut = [...this.spine('vein', 'Tĩnh mạch mạc treo tràng trên', -5.9, -4.52, 9), ...every(lines.portal.filter(p => p[0] < 0 && p[1] > -4.46), 2).map(p => V(...p))], rise = every(lines.cava.filter(p => p[1] > -4.9), 3), air = [[0, -.4, .98], [0, -.5, .5], [0, -.95, .2], [0, -1.4, .06], [0, -1.95, -.03], [0, -2.36, -.12]];
      const renal = every(lines.renal, 3);
      this.behind = new T.CatmullRomCurve3([...this.spine('artery', 'Động mạch đốt sống trái', -.64, -.30, 6), ...this.spine('artery', 'Động mạch tiểu não sau dưới trái', -.52, -.17, 6, 2).reverse()]);
      this.routes = {
        heart: toBrain, lung: [lung, ...every(lines.lungvein, 2), atrium, ...toBrain], liver: fromLiver,
        gut: [...gut, ...fromLiver], belly: [V(.36, -5.72, .84), V(.12, -5.62, .74), V(-.06, -5.48, .6), ...gut.filter(p => p.y > -5.36), ...fromLiver],
        kidney: [V(.62, -4.9, -.16), ...renal, ...rise, ...loop, ...toBrain], adrenal: [V(.5, -4.36, -.25), V(.47, -4.66, -.14), ...renal.slice(1), ...rise, ...loop, ...toBrain],
        // Tín hiệu căng thẳng: vùng dưới đồi, thân não, tuỷ sống tới ngang ngực, rồi dây thần kinh tạng tới tuyến thượng thận trái
        stress: [V(.02, .1, .1), V(0, -.2, -.05), ...lines.spine.slice(0, 10).map(p => V(...p)), V(.10, -3.55, -.58), V(.25, -3.9, -.44), V(.40, -4.2, -.32), V(.46, -4.3, -.26)],
        // Máu từ hai tĩnh mạch phổi trái đổ vào tâm nhĩ trái rồi qua van hai lá xuống tâm thất, chỉ chảy khi van mở
        'fill-high': [V(.445, -2.765, -.150), V(.404, -2.791, -.095), wide(V(.285, -2.915, -.085), .055), wide(V(.232, -3.130, -.055), .045), wide(V(.330, -3.255, .080), .060), wide(V(.465, -3.325, .260), .075), wide(V(.560, -3.395, .400), .070)],
        'fill-low': [V(.520, -3.085, -.290), V(.456, -3.070, -.232), wide(V(.315, -3.065, -.150), .055), wide(V(.215, -3.185, -.070), .045), wide(V(.300, -3.300, .050), .060), wide(V(.440, -3.380, .220), .070), wide(V(.540, -3.440, .370), .060)],
        'air-left': [...air, [.26, -2.6, -.16], [.5, -2.86, -.2], [.74, -3.25, -.22], [.86, -3.7, -.2]], 'air-right': [...air, [-.24, -2.52, -.15], [-.48, -2.8, -.14], [-.72, -3.2, -.1], [-.84, -3.65, -.05]],
      };

      // Vùng cơ tim chết ở mỏm; cục máu đông nằm trong buồng tim sát chỗ đó, rồi theo động mạch cảnh lên não.
      this.apex = this.tip('heart', 'Tâm thất trái', [.55, -.62, .5]);
      u.uApex.value.copy(this.apex);
      const bed = this.apex.clone().lerp(chamber, .26);          // cục máu bám vào vết sẹo ở mỏm
      // Chỗ hẹp ở đoạn gần của nhánh gian thất trước (LAD): cách đầu trên của nhánh khoảng 2 cm
      u.uPinch.value.copy(this.stenosis());
      this.heartClot = clot(T, .075, 31, 1);
      this.heartClot.position.copy(bed); this.heartClot.renderOrder = 9; this.heartClot.material.depthTest = false;
      this.scene.add(this.heartClot);
      // Rung nhĩ: cục máu đông nằm gần đáy tiểu nhĩ trái. Từ đó nó qua tâm nhĩ trái, van hai lá, tâm thất trái, van động mạch chủ rồi mới
      // lên động mạch cảnh, tức là phải đi vòng xuống trước khi đi lên.
      const pocket = V(.496, -2.750, .378), mitral = V(.225, -3.165, -.04);
      this.pocketEddy = [V(.436, -2.735, .228), V(.060, -.001, .081), V(-.004, -.048, -.008), .085, 80];
      this.pocketClot = clot(T, .046, 47);
      this.pocketClot.position.copy(pocket); this.pocketClot.renderOrder = .6;
      this.scene.add(this.pocketClot);
      const upward = [left, valve, ...every(lines.aorta.p.slice(2, Math.max(3, branch - 1)), 3).map(p => V(...p)), ...every(lines.cca.p.slice(0, -4), 2).map(p => V(...p)), ...[0, .06, .12, .17].map(w => this.route.getPointAt(w))];
      this.ways = Object.fromEntries(Object.entries({ventricle: [bed, ...upward], atrium: [pocket, V(.500, -2.745, .300), V(.430, -2.745, .200), V(.345, -2.800, .060), V(.250, -2.950, -.060), mitral, V(.37, -3.32, .12), ...upward]}).map(([key, points]) => {
        const way = new T.CatmullRomCurve3(points, false, 'centripetal'); way.arcLengthDivisions = 700; return [key, way];
      }));
      this.anchor = {
        brain: this.tip('cortex', 'Hồi trán giữa phải', [-.4, .2, 1]), heart: this.tip('heart', 'Tâm thất trái', [.5, 0, 1]), lung: this.tip('lung', 'Thùy dưới phổi trái', [1, .1, .3]),
        liver: this.tip('liver', 'Gan', [-.6, 0, 1]), pancreas: this.tip('pancreas', 'Tụy', [.4, .2, 1], [.35, -4.6, .3]), kidney: this.tip('kidney', 'Thận trái', [1, -.2, .2]),
        adrenal: this.tip('kidney', 'Tuyến thượng thận trái', [.4, 1, .2]), belly: V(-.45, -5.3, 1.28), artery: V(...lines.cca.p[8]), neck: V(...lines.cca.p[lines.cca.p.length - 1]),
      };
    }

    // Trong lưới gốc, động mạch cảnh ngoài lồng vào cảnh trong ngay trên chỗ chia đôi. Tách nó ra trước và vào trong, đúng
    // phía của nó trên người thật, để thấy rõ hai nhánh. Các nhánh nuôi mặt gắn vào nó dời theo cùng độ cao nên vẫn liền.
    spreadFork({position, fields: {kind}}, eca) {
      const base = eca.p[0][1], away = [-.058, 0, .062];
      const push = y => span(y - base, 0, .17) * (1 - span(y - base, .5, 1.1));
      for (let i = 0; i < kind.length; i += 1) {
        if (Math.round(kind[i]) !== 1 || position[i * 3] < 0) continue;
        const k = push(position[i * 3 + 1]);
        position[i * 3] += away[0] * k; position[i * 3 + 2] += away[2] * k;
      }
      eca.p = eca.p.map(p => { const k = push(p[1]); return [p[0] + away[0] * k, p[1], p[2] + away[2] * k]; });
    }

    // Mỗi đỉnh của động mạch cảnh ngoài cách mặt ngoài của trục cảnh bao xa (âm: nằm bên trong). Khi mở lòng mạch, phần âm bị
    // cắt đi, nên nhánh này mọc ra từ thành mạch thay vì che lòng mạch.
    markRoot(neck, outer, fork) {
      const {T} = this, {position, kind} = this.artery.geometry.attributes, root = new Float32Array(kind.count).fill(1), length = neck.curve.getLength();
      const axis = Array.from({length: 90}, (_, i) => { const s = clamp(fork - .2 + i * .006, 0, length); return {p: neck.curve.getPointAt(s / length), r: outer(s)}; });
      const low = axis[0].p.y, high = axis[axis.length - 1].p.y;
      for (let i = 0; i < kind.count; i += 1) {
        const x = position.getX(i), y = position.getY(i), z = position.getZ(i);
        if (Math.round(kind.getX(i)) !== 1 || x < 0 || y < low || y > high) continue;
        let gap = Infinity;
        for (const {p, r} of axis) gap = Math.min(gap, Math.hypot(x - p.x, y - p.y, z - p.z) - r);
        root[i] = gap;
      }
      this.artery.geometry.setAttribute('root', new T.BufferAttribute(root, 1));
    }

    // Lưới gốc tính quãng đường tới tim cho từng đoạn động mạch chủ riêng, nên chỗ giáp nhau lệch một chút và nhịp đập bị đứt quãng. Kéo giãn
    // đoạn lên và đoạn ngực cho khớp với cung động mạch chủ ở đúng chỗ nối.
    joinAorta({position, index, parts, fields: {flow}}) {
      const own = name => { let start = 0; for (const [part, count] of parts) { if (part === name) return [...new Set(index.subarray(start * 3, (start + count) * 3))]; start += count; } return []; };
      // Lưới gốc để động mạch chủ ngực lấn 8 mm vào tâm nhĩ trái: lùi nó ra sau, đúng chỗ của nó là sát lưng tâm nhĩ
      for (const v of own('Động mạch chủ ngực')) { const y = position[v * 3 + 1]; position[v * 3 + 2] -= .125 * ease(span(y, -3.75, -3.2)) * ease(span(-y, 2.5, 3)); }
      const arch = own('Cung động mạch chủ'), gap = (v, w) => Math.hypot(position[v * 3] - position[w * 3], position[v * 3 + 1] - position[w * 3 + 1], position[v * 3 + 2] - position[w * 3 + 2]);
      for (const [name, atEnd] of [['Động mạch chủ lên', true], ['Động mạch chủ ngực', false]]) {
        const mine = own(name), all = mine.map(v => flow[v]), low = Math.min(...all), high = Math.max(...all), near = mine.flatMap(v => arch.filter(w => gap(v, w) < .07).map(w => flow[w] - flow[v]));
        const miss = near.reduce((sum, one) => sum + one, 0) / (near.length || 1);
        for (const v of mine) flow[v] += miss * (atEnd ? flow[v] - low : high - flow[v]) / (high - low);
      }
      const edge = name => { let start = 0; for (const [part, count] of parts) { if (part === name) return rims(index.subarray(start * 3, (start + count) * 3)).flat(); start += count; } return []; }, seams = [];
      for (const name of ['Động mạch chủ lên', 'Động mạch chủ ngực']) for (const v of edge(name)) {
        const w = edge('Cung động mạch chủ').reduce((best, one) => gap(v, one) < gap(v, best) ? one : best);
        if (gap(v, w) < .02) { for (let k = 0; k < 3; k += 1) position[v * 3 + k] = position[w * 3 + k]; seams.push([v, w]); }
      }
      return seams;
    }

    // Hai lưới chạm nhau ở mép: cho chung một pháp tuyến để không còn vệt nối.
    weld({attributes: {normal}}, seams) {
      const {T} = this, a = new T.Vector3(), b = new T.Vector3();
      for (const [v, w] of seams) { a.fromBufferAttribute(normal, v).add(b.fromBufferAttribute(normal, w)).normalize(); for (const one of [v, w]) normal.setXYZ(one, a.x, a.y, a.z); }
    }

    // Phổi phải bổ dọc, của người hút thuốc hay mắc phổi tắc nghẽn mạn. Viền ba thuỳ là chỗ mặt phẳng cắt qua lưới giải phẫu, phế quản lớn đi theo cây phế quản
    // của lưới. Vẽ thêm: tiểu thuỳ (vách cách nhau 1 đến 3 cm), nhánh nhỏ kèm động mạch, tĩnh mạch chạy trong vách. Đốm than và hốc khí nằm giữa tiểu thuỳ,
    // cách vách 2,5 mm, dày ở thuỳ trên và phần trên thuỳ dưới, đúng như phổi mổ ra (Takahashi 2008).
    lungSlice() {
      const {T} = this, X0 = -.70, Y1 = 1.34, WIDE = 1.34, TALL = 2.70, pen = easel(X0, Y1, WIDE, TALL, 800), {W, H, X, Y, ink, shape, curve, line} = pen, k = W / WIDE, own = this.organ.lung;
      let seed = 23; const chance = () => { seed = seed * 16807 % 2147483647; return seed / 2147483647; }, rings = this.outlines('lung', CARINA), far = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]);
      // Lưới gốc hở ở rốn phổi, nên viền của một thuỳ ra nhiều đoạn rời: nối đầu nào gần nhau nhất.
      const lobes = ['Thùy trên phổi phải', 'Thùy giữa phổi phải', 'Thùy dưới phổi phải'].map(name => {
        const rest = rings(name).sort((a, b) => b.length - a.length), loop = rest.shift().slice();
        while (rest.length) { const end = loop[loop.length - 1], [, i, back] = rest.flatMap((l, i) => [[far(end, l[0]), i, false], [far(end, l[l.length - 1]), i, true]]).sort((a, b) => a[0] - b[0])[0], [next] = rest.splice(i, 1); loop.push(...(back ? next.slice().reverse() : next)); }
        return {name, loop, path: shape([loop])};
      });
      const whole = shape(lobes.map(({loop}) => loop)), edge = ([x, y], loop) => { let best = 9; for (let i = 0; i < loop.length; i += 1) { const a = loop[i], b = loop[(i + 1) % loop.length], u = b[0] - a[0], v = b[1] - a[1], t = clamp(((x - a[0]) * u + (y - a[1]) * v) / (u * u + v * v || 1)); best = Math.min(best, Math.hypot(a[0] + u * t - x, a[1] + v * t - y)); } return best; };

      const within = ([x, y], loop) => { let odd = false; for (let i = 0, j = loop.length - 1; i < loop.length; j = i, i += 1) { const [a, b] = loop[i], [c, d] = loop[j]; if (b > y !== d > y && x < (c - a) * (y - b) / (d - b) + a) odd = !odd; } return odd; };          // tự tính, để máy nào cũng ra cùng một hình

      // Tiểu thuỳ: mỗi hạt giống giữ phần phổi gần nó nhất, trong cùng một thuỳ.
      const GAP = .146, lobules = [];
      for (const [n, {loop}] of lobes.entries()) for (let row = 0, y = Y1; y > Y1 - TALL; y -= GAP * .87, row += 1) for (let x = X0 + row % 2 * GAP / 2; x < X0 + WIDE; x += GAP) {
        const at = [x + (chance() - .5) * GAP * .55, y + (chance() - .5) * GAP * .55]; if (within(at, loop) && edge(at, loop) > .040) lobules.push({at, lobe: n, seed: 7919 * (n + 1) + 613 * row + Math.round((x - X0) / GAP * 2) * 37 + 1});
      }
      for (const one of lobules) {
        let cell = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => [one.at[0] + a * GAP * 1.1, one.at[1] + b * GAP * 1.1]);
        for (const other of lobules) if (other !== one && other.lobe === one.lobe && far(one.at, other.at) < GAP * 2.4) {
          const n = [other.at[0] - one.at[0], other.at[1] - one.at[1]], c = (other.at[0] ** 2 + other.at[1] ** 2 - one.at[0] ** 2 - one.at[1] ** 2) / 2, side = p => p[0] * n[0] + p[1] * n[1] - c, cut = [];
          cell.forEach((p, i) => { const q = cell[(i + 1) % cell.length], a = side(p), b = side(q); if (a <= 0) cut.push(p); if (a < 0 !== b < 0) { const t = a / (a - b); cut.push([mix(p[0], q[0], t), mix(p[1], q[1], t)]); } });
          cell = cut;
        }
        one.cell = cell; one.room = Math.min(edge(one.at, cell), edge(one.at, lobes[one.lobe].loop));          // từ giữa tiểu thuỳ ra tới vách
        one.high = one.lobe === 0 ? mix(.55, 1, span(one.at[1], .2, 1)) : one.lobe === 1 ? .34 : .16 + .44 * span(one.at[1], -.55, -.10);          // bệnh nặng nhất ở thuỳ trên, rồi phần trên của thuỳ dưới
      }

      // Cây mạch và cây phế quản: thân cho trước, rồi mọc dần tới từng đích. Càng nhiều đích phía sau thì ống càng to.
      const curveOf = (list, step) => { const line = new T.CatmullRomCurve3(list.map(([x, y]) => new T.Vector3(x, y, 0)), false, 'centripetal'), n = Math.ceil(line.getLength() / step); return line.getSpacedPoints(n).map(p => [p.x, p.y]); };
      const tree = (stems, spots, thin, STEP = .022) => {
        const nodes = [], goals = spots.map(at => ({at, near: 0, d: 9})), look = from => { for (const goal of goals) for (let i = from; i < nodes.length; i += 1) { const d = far(goal.at, nodes[i].at); if (d < goal.d) { goal.d = d; goal.near = i; } } };
        for (const [list, from, to] of stems) { let last = -1; curveOf(list, STEP).forEach((at, i, all) => { if (last < 0) nodes.forEach((n, j) => { if (last < 0 || far(at, n.at) < far(at, nodes[last].at)) last = j; }); nodes.push({at, up: last, count: 0, wide: mix(from, to, i / (all.length - 1))}); last = nodes.length - 1; }); }
        look(0);
        for (let turn = 0; turn < 70; turn += 1) {
          const pull = new Map(), first = nodes.length;
          for (const goal of goals) if (goal.d > STEP) { const {at} = nodes[goal.near], sum = pull.get(goal.near) || [0, 0]; sum[0] += (goal.at[0] - at[0]) / goal.d; sum[1] += (goal.at[1] - at[1]) / goal.d; pull.set(goal.near, sum); }
          if (!pull.size) break;
          for (const [i, [a, b]] of pull) { const {at, turn: was = 0} = nodes[i], bend = was * .5 + (chance() - .5) * .8, size = Math.hypot(a - b * bend, b + a * bend) || 1; nodes.push({at: [at[0] + STEP * (a - b * bend) / size, at[1] + STEP * (b + a * bend) / size], up: i, count: 0, wide: 0, turn: bend}); }
          look(first);
        }
        for (const {near} of goals) nodes[near].count += 1;
        for (let i = nodes.length - 1; i > 0; i -= 1) if (nodes[i].up >= 0) nodes[nodes[i].up].count += nodes[i].count;
        for (const node of nodes) node.r = node.count ? Math.max(node.wide * Math.min(1, .55 + .06 * node.count), thin * node.count ** .42) : 0;
        return {nodes, goals};
      };
      const {nodes, goals} = tree(BRONCHI, lobules.map(({at}) => at), .0036), links = nodes => nodes.map((node, i) => ({node, from: nodes[node.up], i})).filter(({node, from}) => from && node.count && !node.gone);
      goals.forEach((goal, i) => { lobules[i].away = chance() < .30; goal.one = lobules[i]; });          // nhánh cuối đi khỏi mặt cắt: chỉ thấy đầu ống tròn
      for (const {one, near} of goals) if (one.away) for (let i = near, n = 0; n < 4 && i > 0 && nodes[i].count < 2 && !nodes[i].wide; i = nodes[i].up, n += 1) nodes[i].gone = true;
      const ring = ([x, y], r) => { const p = new Path2D(); p.arc(X(x), Y(y), r * k, 0, TAU); return p; };
      const pipes = links(nodes), draw = (color, wide, on = ink, off = 0, list = pipes) => {
        on.strokeStyle = color; for (const {node: {at, r}, from} of list) { const a = off && (at[1] - from.at[1]), b = off && (from.at[0] - at[0]), size = Math.hypot(a, b) || 1, s = off * (r + .002) / size; on.lineWidth = Math.max(.6, wide(r) * k); on.beginPath(); on.moveTo(X(from.at[0] + a * s), Y(from.at[1] + b * s)); on.lineTo(X(at[0] + a * s), Y(at[1] + b * s)); on.stroke(); }
      };

      // Nhu mô: xốp, hồng nâu, lấm tấm lỗ
      pen.named('Nhu mô phổi: hàng triệu túi khí nhỏ', 'Lung parenchyma', whole); ink.fillStyle = '#bd8a7b'; ink.fill(whole, 'nonzero'); ink.save(); ink.clip(whole, 'nonzero');
      for (const {at, cell} of lobules) { ink.fillStyle = `rgba(${chance() < .5 ? '96, 40, 34' : '244, 206, 190'}, ${(.05 + .10 * chance()).toFixed(3)})`; ink.fill(shape([cell])); }
      const crumb = pen.board(96, 96), grain = crumb.createImageData(96, 96); for (let i = 0; i < grain.data.length; i += 4) { const v = chance(); grain.data.set(v < .5 ? [92, 40, 34, 120 * (.5 - v) * 2] : [250, 218, 202, 105 * (v - .5) * 2], i); } crumb.putImageData(grain, 0, 0);
      for (const [size, a] of [[150, .75], [250, .6]]) { ink.globalAlpha = a; for (let x = 0; x < W; x += size) for (let y = 0; y < H; y += size) ink.drawImage(crumb.canvas, x, y, size, size); } ink.globalAlpha = 1;          // xốp: hạt mịn và hạt vừa
      for (let i = 0; i < 2600; i += 1) pen.dot(X0 + chance() * WIDE, Y1 - chance() * TALL, .8 + chance() * 1.3, i % 2 ? 'rgba(84, 34, 30, .42)' : 'rgba(244, 212, 196, .34)');
      for (const {at, room} of lobules) for (let i = 0; i < 5; i += 1) { const a = chance() * TAU, r = room * (.25 + .75 * chance()); pen.dot(at[0] + r * Math.cos(a), at[1] + r * Math.sin(a), 5 + chance() * 7, i % 2 ? 'rgba(226, 178, 160, .16)' : 'rgba(110, 54, 46, .13)'); }
      for (const {path} of lobes) { ink.save(); ink.clip(path); for (const {cell, lobe} of lobules) if (lobes[lobe].path === path) line(shape([cell]), 'rgba(240, 216, 202, .42)', 1.3); ink.restore(); }

      // Tĩnh mạch chạy trong vách, xa phế quản; động mạch phổi đi sát từng phế quản
      const corners = lobules.flatMap(({cell, lobe}) => cell.filter(p => within(p, lobes[lobe].loop) && edge(p, lobes[lobe].loop) > .02)).filter((p, i, all) => all.findIndex(q => far(p, q) < .03) === i);
      const veins = links(tree([[[[.47, -.04], [.36, -.05], [.27, -.10], [.17, -.22], [.05, -.42]], .028, .010], [[[.36, -.05], [.33, -.20], [.345, -.42]], .016, .007], [[[.42, .30], [.33, .32], [.20, .33], [.02, .37]], .023, .009], [[[.33, .32], [.20, .43], [.10, .64]], .015, .006]], corners, .0021).nodes);
      draw('rgba(66, 14, 13, .55)', r => 2 * r + .004, ink, 0, veins); draw('#8a2a25', r => 2 * r, ink, 0, veins); draw('rgba(196, 92, 80, .5)', r => .6 * r, ink, 0, veins.filter(({node}) => node.r > .006));
      for (const {node: {at, r}} of veins) if (r > .006) pen.named('Tĩnh mạch phổi: đưa máu về tim', 'Pulmonary vein', ring(at, r + .003));
      draw('rgba(34, 24, 50, .6)', r => 1.5 * r + .0045, ink, 1.6); draw('#54588f', r => 1.5 * r + .0010, ink, 1.6); draw('rgba(152, 156, 206, .5)', r => .4 * r, ink, 1.85, pipes.filter(({node}) => node.r > .006));
      // Phế quản cắt dọc: thành có sụn màu ngà, lòng ống sẫm
      draw('rgba(70, 34, 28, .65)', r => 2 * r + .0045 + Math.min(.009, .8 * r)); draw('#e0cbb0', r => 2 * r + .0015 + Math.min(.008, .75 * r)); draw('#52231f', r => 1.9 * r - .0005); draw('rgba(150, 84, 72, .5)', r => .9 * r, ink, 0, pipes.filter(({node}) => node.r > .008));
      for (const {node: {at, r}, from, i} of pipes) if (r > .014 && i % 2) { const a = (at[1] - from.at[1]), b = (from.at[0] - at[0]), size = Math.hypot(a, b) || 1; line(curve([[at[0] - a * r * .86 / size, at[1] - b * r * .86 / size], [at[0] + a * r * .86 / size, at[1] + b * r * .86 / size]]), 'rgba(214, 160, 138, .30)', 2.2); }          // nếp niêm mạc quanh các vòng sụn
      for (const {at, room, away} of lobules) if (away) { const [x, y] = [at[0] + room * .12, at[1]]; pen.dot(x, y, 4.2, '#e0cbb0'); pen.dot(x, y, 2.5, '#421a17'); pen.dot(x + .013, y + .005, 2.9, '#54588f'); }
      for (const {node: {at, r}} of pipes) if (r > .006) pen.named('Phế quản: ống dẫn khí', 'Bronchus', ring(at, r + .006));
      // Hạch ở rốn phổi, màng phổi và khe giữa các thuỳ
      const NODES = [[.405, .335, .030, .021, .5], [.215, .385, .027, .019, -.4], [.335, .115, .024, .017, .9], [.235, -.015, .021, .015, .2], [.375, .475, .020, .015, 0]], oval = ([x, y, a, b, turn], more = 0) => curve(Array.from({length: 12}, (_, i) => { const t = i * TAU / 12, p = (a + more) * Math.cos(t), q = (b + more) * Math.sin(t); return [x + p * Math.cos(turn) - q * Math.sin(turn), y + p * Math.sin(turn) + q * Math.cos(turn)]; }), 1, true);
      for (const node of NODES) pen.flesh(pen.named('Hạch bạch huyết ở rốn phổi', 'Hilar lymph node', oval(node)), '#a98577', 'rgba(74, 40, 34, .8)', 2.4);
      ink.restore(); for (const {path} of lobes) { line(path, 'rgba(64, 26, 24, .85)', 5.5); line(path, '#e2c4b4', 3); }

      // Dấu vết của bệnh, mỗi màu một thứ: đỏ là than, lục là chỗ phế nang vỡ, lam là thành phế quản dày lên (sáng nhất: đờm trong lòng ống)
      const marks = pen.board(W, H), blob = color => { const c = pen.board(64, 64), g = c.createRadialGradient(32, 32, 0, 32, 32, 32); g.addColorStop(0, color + ', 1)'); g.addColorStop(.42, color + ', .55)'); g.addColorStop(1, color + ', 0)'); c.fillStyle = g; c.fillRect(0, 0, 64, 64); return c.canvas; }, soot = blob('rgba(255, 0, 0'), hole = blob('rgba(0, 255, 0'), put = (what, x, y, r, a = 1) => { marks.globalAlpha = a; marks.drawImage(what, X(x) - r * k, Y(y) - r * k, 2 * r * k, 2 * r * k); marks.globalAlpha = 1; };
      marks.fillStyle = '#000'; marks.fillRect(0, 0, W, H); draw('rgb(0, 0, 128)', r => 2 * r + .006 + Math.min(.018, 1.3 * r), marks); draw('#000', r => 1.0 * r, marks);
      draw('rgb(0, 0, 255)', r => .9 * r, marks, 0, pipes.filter(({node, i}) => node.r > .005 && i % 23 < 3));
      marks.globalCompositeOperation = 'lighter'; const holes = [], spots = [];
      for (const {at, cell, lobe, high, seed: start} of lobules) {          // mỗi tiểu thuỳ có dãy số riêng: lưới thô trên điện thoại hay lưới mịn trên máy tính đều ra cùng những đốm này
        const own = [], many = 4 + Math.round(5 * high); seed = start; for (let i = 0; i < 6; i += 1) chance();
        for (let i = 0; i < many * 5; i += 1) {
          const [a, q, big, holed, ...rest] = Array.from({length: 16}, chance), r = GAP * .62 * Math.sqrt(q), p = [at[0] + r * Math.cos(a * TAU), at[1] + r * Math.sin(a * TAU)], size = mix(.007, .0135, high) * (.6 + .8 * big);
          const left = Math.min(edge(p, cell), edge(p, lobes[lobe].loop)) - .025;          // chừa 2,5 mm sát vách và sát màng phổi
          if (own.length >= many || left < size * .5 || !within(p, cell) || !within(p, lobes[lobe].loop) || own.some(q => far(p, q) < .020)) continue;
          own.push(p); put(soot, ...p, size * 2.1, .62 + .38 * high); spots.push([...p, size * 1.2]);
          for (let j = 0; j < 4; j += 1) { const b = rest[j * 3] * TAU, s = size * (.8 + 1.1 * rest[j * 3 + 1]); put(soot, p[0] + s * Math.cos(b), p[1] + s * Math.sin(b), size * (.5 + .7 * rest[j * 3 + 2]), .55); }
          if (holed < 1.25 * high - .1) { const wide = Math.min(left, size * mix(1, 1.9, high)); put(hole, ...p, wide * 2.3, mix(.34, .56, high)); holes.push([...p, wide]); }
        }
      }
      for (const {cell, high, lobe} of lobules) { marks.save(); marks.clip(lobes[lobe].path); line(shape([cell]), `rgba(255, 0, 0, ${(.10 + .26 * high).toFixed(2)})`, 2.2, marks); marks.restore(); }
      for (const {path} of lobes) line(path, 'rgba(255, 0, 0, .16)', 7, marks);
      for (const node of NODES) { marks.fillStyle = 'rgba(255, 0, 0, .9)'; marks.fill(oval(node, -.002)); }

      const g = new T.BufferGeometry(), COLS = 12, ROWS = 24, spots3 = [], map = [], faces = [];
      for (let j = 0; j <= ROWS; j += 1) for (let i = 0; i <= COLS; i += 1) { const u = i / COLS, v = j / ROWS; spots3.push(...onLung(X0 + u * WIDE, Y1 - v * TALL, .002)); map.push(u, v); if (i < COLS && j < ROWS) { const a = j * (COLS + 1) + i, b = a + COLS + 1; faces.push(a, b, a + 1, a + 1, b, b + 1); } }
      g.setAttribute('position', new T.BufferAttribute(new Float32Array(spots3), 3)); g.setAttribute('normal', new T.BufferAttribute(new Float32Array(spots3.map((_, i) => CARINA.out[i % 3])), 3)); g.setAttribute('uv', new T.BufferAttribute(new Float32Array(map), 2)); g.setIndex(faces);
      const signs = Object.assign(new T.DataTexture(new Uint8Array(marks.getImageData(0, 0, W, H).data.buffer), W, H), {magFilter: T.LinearFilter, minFilter: T.LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true});
      const mesh = new T.Mesh(g, tinted(T, {map: pen.texture(T, [150, 98, 86]), roughness: .5, clearcoat: .45, transparent: true, side: T.DoubleSide, move: BREATHE, relief: '-.012 * open * smoothstep(bar, bar + .4, mark.g)', after: 'gl_FragColor.a *= uShow * uHalf * (1. - uDim); if (gl_FragColor.a < .01) discard;'}, {}, {uBreath: this.u.uBreath, uTar: own.uTar, uSwollen: own.uSwollen, uShow: own.uShow, uHalf: own.uHalf, uDim: own.uDim, uCloud: this.u.uCloud, uMarks: {value: signs}},
        `vec4 mark = texture2D(uMarks, vMapUv); float bar = mix(1.06, .26, uSwollen), open = smoothstep(bar, bar + .10, mark.g); vec3 tone = diffuseColor.rgb;
        tone *= .84 + .32 * cloud(v_at * 2.3);
        tone = mix(tone, vec3(.40, .085, .070), uSwollen * smoothstep(.22, .42, mark.b) * (1. - smoothstep(.60, .85, mark.b)) * .82); tone = mix(tone, vec3(.56, .47, .22), uSwollen * smoothstep(.70, .95, mark.b));
        tone = mix(tone, tone * vec3(.52, .46, .48), uTar * .8); tone = mix(tone, vec3(.010, .008, .010), clamp(uTar * 1.25 * smoothstep(.06, .85, mark.r), 0., .97));
        tone = mix(tone, tone * .55, smoothstep(bar - .24, bar, mark.g) * (1. - open)); tone = mix(tone, mix(vec3(.40, .165, .135), vec3(.050, .013, .012), smoothstep(bar, bar + .30, mark.g)), open); diffuseColor.rgb = tone;`));
      mesh.renderOrder = 4.05; mesh.frustumCulled = false; mesh.userData.plan = {lobes, lobules, spots, holes, pipes};
      mesh.userData.name = (x, y) => { const [text, pro] = pen.find(x, y) || [], in_ = list => list.some(([a, b, r]) => Math.hypot(a - x, b - y) < r); if (!text || !text.startsWith('Nhu mô')) return text ? [text, pro] : null;
        return own.uSwollen.value > .5 && in_(holes) ? ['Hốc khí: chỗ phế nang đã vỡ', 'Centrilobular emphysema'] : own.uTar.value > .2 && in_(spots) ? ['Đốm than: bụi khói đọng lại', 'Anthracotic pigment'] : [text, pro]; };
      return mesh;
    }

    // Lưới gốc dừng ở hai gốc động mạch phổi. Dựng tiếp tới rốn phổi: bên phải đi ngang sau động mạch chủ lên, trước phế quản chính phải;
    // bên trái vắt qua phía trên phế quản chính trái. Mỗi bên chia một nhánh lên thuỳ trên, một nhánh xuống.
    lungArteries({position, index, fields, parts}) {
      const spots = [...position], faces = [...index], notes = {...Object.fromEntries(Object.entries(fields).map(([key, all]) => [key, [...all]])), fat: Array(position.length / 3).fill(0)}, more = [...parts];
      const add = (name, latin, points, radii) => {
        const made = pipe(this.T, points, radii), first = spots.length / 3, count = made.position.length / 3;
        for (const v of made.position) spots.push(v);
        for (const v of made.index) faces.push(v + first);
        for (const [key, all] of Object.entries(notes)) for (let i = 0; i < count; i += 1) all.push({kind: 2, ao: .22, fat: span(i / count, .62, .98)}[key] || 0);          // fat của động mạch: mờ dần khi đã vào sâu trong phổi
        more.push([name, made.index.length / 3, latin]);
      };
      add('Động mạch phổi phải', 'Right pulmonary artery', [[.15, -2.58, .03], [.09, -2.592, .005], [-.03, -2.60, -.02], [-.19, -2.63, -.04], [-.33, -2.69, -.06], [-.43, -2.81, -.12], [-.49, -2.98, -.18], [-.53, -3.14, -.23]], [.096, .111, .094, .082, .068, .052, .038, .022]);
      add('Động mạch phổi phải', 'Right pulmonary artery, truncus anterior', [[-.06, -2.605, -.01], [-.18, -2.605, -.02], [-.30, -2.56, -.04], [-.40, -2.46, -.06], [-.49, -2.35, -.08]], [.078, .062, .046, .032, .018]);
      add('Động mạch phổi trái', 'Left pulmonary artery', [[.325, -2.55, .02], [.345, -2.536, -.055], [.39, -2.508, -.12], [.47, -2.512, -.20], [.55, -2.63, -.27], [.60, -2.79, -.29], [.65, -2.96, -.28], [.70, -3.12, -.26]], [.104, .121, .108, .087, .066, .050, .036, .022]);
      add('Động mạch phổi trái', 'Left pulmonary artery, upper lobe branch', [[.36, -2.53, -.08], [.46, -2.505, -.165], [.56, -2.44, -.185], [.65, -2.35, -.17], [.72, -2.25, -.14]], [.090, .066, .046, .032, .018]);
      return {position: Float32Array.from(spots), index: Uint32Array.from(faces), fields: Object.fromEntries(Object.entries(notes).map(([key, all]) => [key, Float32Array.from(all)])), parts: more};
    }

    // Nối thêm ống vào một nhóm lưới. list: [tên, tên Latin, các điểm, bán kính ở từng điểm]; own: giá trị riêng của các đỉnh mới.
    lengthen({position, index, fields, parts}, list, own = {}) {
      const spots = [...position], faces = [...index], notes = Object.fromEntries(Object.entries(fields).map(([key, all]) => [key, [...all]])), more = [...parts];
      for (const [name, latin, points, radii] of list) {
        const made = pipe(this.T, points, radii, 14), first = spots.length / 3, count = made.position.length / 3;
        for (const v of made.position) spots.push(v);
        for (const v of made.index) faces.push(v + first);
        for (const [key, all] of Object.entries(notes)) for (let i = 0; i < count; i += 1) all.push({ao: .18, ...own}[key] || 0);
        more.push([name, made.index.length / 3, latin]);
      }
      return {position: Float32Array.from(spots), index: Uint32Array.from(faces), fields: Object.fromEntries(Object.entries(notes).map(([key, all]) => [key, Float32Array.from(all)])), parts: more};
    }

    // Lưới gốc cắt cụt mạch thận ở giữa đường và để hở miệng bể thận. Nối tiếp tới rốn thận, chia nhánh ngay ngoài rốn; niệu quản đi từ bể
    // thận xuống, sát phía trong cực dưới của thận.
    renal(groups) {
      const {position, index, parts, fields: {kind}} = groups.kidney; let start = 0;
      for (const [name, count] of parts) {
        if (name.startsWith('Bể thận')) {
          const own = index.subarray(start * 3, (start + count) * 3), [mouth] = rims(own), mid = [0, 1, 2].map(k => mouth.reduce((sum, v) => sum + position[v * 3 + k], 0) / mouth.length);
          for (const v of own) kind[v] = 2;
          for (const v of mouth) { const off = mid.map((m, k) => position[v * 3 + k] - m), pull = Math.min(1, .045 / Math.hypot(...off)); off.forEach((x, k) => { position[v * 3 + k] = mid[k] + x * pull; }); }          // mép lởm chởm: gom lại thành miệng tròn
        }
        start += count;
      }
      const LA = ['Động mạch thận trái', 'Left renal artery'], RA = ['Động mạch thận phải', 'Right renal artery'], LV = ['Tĩnh mạch thận trái', 'Left renal vein'], RV = ['Tĩnh mạch thận phải', 'Right renal vein'], thin = [.021, .017, .009];
      groups.belly = this.lengthen(groups.belly, [
        [...LA, [[.285, -4.844, .085], [.31, -4.846, .05], [.36, -4.86, -.02], [.415, -4.875, -.09], [.47, -4.885, -.14], [.54, -4.87, -.17]], [.035, .036, .034, .030, .024, .014]],
        [...LA, [[.385, -4.866, -.055], [.455, -4.80, -.12], [.53, -4.73, -.16]], thin], [...LA, [[.40, -4.872, -.075], [.46, -4.965, -.10], [.53, -5.06, -.13]], thin],
        [...RA, [[-.285, -4.93, .055], [-.31, -4.936, .04], [-.36, -4.945, 0], [-.41, -4.957, -.04], [-.47, -4.968, -.07], [-.54, -4.965, -.09]], [.030, .031, .030, .027, .022, .013]],
        [...RA, [[-.38, -4.95, -.015], [-.45, -4.875, -.05], [-.53, -4.80, -.08]], thin], [...RA, [[-.40, -4.955, -.03], [-.46, -5.045, -.045], [-.53, -5.14, -.06]], thin]]);
      groups.vein = this.lengthen(groups.vein, [
        [...LV, [[.235, -4.90, .02], [.262, -4.90, -.008], [.32, -4.905, -.02], [.39, -4.918, -.045], [.46, -4.93, -.085], [.54, -4.935, -.13]], [.026, .029, .034, .034, .028, .015]],
        [...LV, [[.385, -4.916, -.04], [.45, -4.845, -.075], [.53, -4.775, -.13]], thin], [...LV, [[.395, -4.92, -.045], [.46, -5.01, -.065], [.53, -5.10, -.10]], thin],
        [...RV, [[-.255, -5.01, 0], [-.283, -5.007, -.02], [-.33, -5.012, -.015], [-.40, -5.03, -.005], [-.47, -5.045, -.025], [-.55, -5.05, -.06]], [.026, .029, .034, .034, .028, .015]],
        [...RV, [[-.40, -5.03, 0], [-.46, -5.12, .02], [-.53, -5.22, .01]], thin]]);
      const drain = [.052, .046, .032, .022, .019, .019, .019];          // niệu quản rộng 3 đến 4 mm
      groups.kidney = this.lengthen(groups.kidney, [
        ['Niệu quản trái', 'Left ureter', [[.46, -4.95, -.16], [.405, -4.97, -.148], [.368, -5.07, -.115], [.352, -5.30, -.04], [.34, -5.62, .06], [.315, -5.95, .13], [.29, -6.21, .16]], drain],
        ['Niệu quản phải', 'Right ureter', [[-.40, -5.11, -.055], [-.338, -5.14, -.040], [-.300, -5.25, -.01], [-.288, -5.45, .05], [-.29, -5.72, .11], [-.295, -5.98, .14], [-.285, -6.21, .16]], drain]], {kind: 2});
    }

    // Các tam giác của một bộ phận theo tên.
    eachVertex(layer, name, visit) {
      const {index, attributes} = this[layer].geometry, at = attributes.position;
      let start = 0;
      for (const [part, count] of this[layer].userData.parts) {
        if (part === name) for (let i = start * 3; i < (start + count) * 3; i += 1) visit(at.getX(index.array[i]), at.getY(index.array[i]), at.getZ(index.array[i]));
        start += count;
      }
    }

    centre(layer, name) {
      const v = new this.T.Vector3();
      let n = 0;
      this.eachVertex(layer, name, (x, y, z) => { v.x += x; v.y += y; v.z += z; n += 1; });
      return v.divideScalar(n || 1);
    }

    // Đường giữa của một mạch chạy dọc: tâm của từng lát cắt ngang, từ độ cao low lên high.
    spine(layer, name, low, high, slices, axis = 1) {
      const rows = Array.from({length: slices}, () => ({n: 0, v: new this.T.Vector3()}));
      this.eachVertex(layer, name, (x, y, z) => {
        const row = rows[Math.floor(([x, y, z][axis] - low) / (high - low) * slices)];
        if (row) { row.v.x += x; row.v.y += y; row.v.z += z; row.n += 1; }
      });
      return rows.filter(row => row.n).map(row => row.v.divideScalar(row.n));
    }

    // Điểm nhô ra xa nhất của một bộ phận về một phía: chỗ đặt đầu đường dẫn của nhãn.
    tip(layer, name, dir, near) {
      const v = new this.T.Vector3();
      let best = -Infinity;
      this.eachVertex(layer, name, (x, y, z) => {
        const score = x * dir[0] + y * dir[1] + z * dir[2] - (near ? 3 * Math.hypot(x - near[0], y - near[1], z - near[2]) : 0);
        if (score > best) { best = score; v.set(x, y, z); }
      });
      return v;
    }
  }

  Object.assign(Mechanism.prototype, {
    // Bản đồ não: ai nuôi vùng nào, vùng nào lo việc gì. Chỉ tính khi phim cần tới, để người xem phim khác khỏi phải đợi
    chart() {
      if (this.charted) return; this.charted = true;
      const meshes = [this.cortex, this.stem, this.artery], [cortex, stem, artery] = meshes.map(({geometry: {attributes, index}, userData: {parts}}) => ({position: attributes.position.array, index: index.array, parts, fields: {}}));
      mapped(cortex, stem); supplied(cortex); branches(artery);
      [cortex, stem, artery].forEach(({fields}, i) => { for (const [key, values] of Object.entries(fields)) meshes[i].geometry.setAttribute(key, new this.T.BufferAttribute(values, 1)); });
    },
    // Mặt trong của nửa não phải: chỗ lưới gốc để trống là thể chai, vách mỏng giữa hai não thất, vòm não và vùng dưới đồi. Mép trên của thể chai đi ngay dưới động mạch quanh thể chai của lưới. Mỗi cặp số là (z, y).
    between() {
      const T = this.T, spots = [], tones = [], round = [], faces = [], parts = [], band = (name, pro, outer, inner, tone, x) => { const n = 28;
        parts.push([name, n * 2, pro]); const first = spots.length / 3, line = list => new T.CatmullRomCurve3(list.map(([z, y]) => new T.Vector3(0, y, z)), false, 'centripetal').getSpacedPoints(n), [a, b] = [line(outer), line(inner)], color = new T.Color(tone);
        a.forEach((p, i) => { const out = p.clone().sub(b[i]).normalize(); [p, b[i]].forEach((q, side) => { spots.push(x, q.y, q.z); tones.push(color.r, color.g, color.b); round.push(.9, out.y * (side ? -.42 : .42), out.z * (side ? -.42 : .42)); }); if (i) { const k = first + i * 2; faces.push(k - 2, k - 1, k, k, k - 1, k + 1); } }); };
      const ROOF = [[.20, .245], [.30, .265], [.385, .345], [.36, .435], [.28, .485], [.17, .515], [.05, .525], [-.05, .515], [-.15, .485], [-.23, .445], [-.29, .395], [-.30, .345], [-.26, .315]];
      band('Chất trắng của não phải', 'White matter, right', [[.19, .19], [.33, .20], [.47, .31], [.46, .47], [.33, .57], [.18, .61], [.05, .62], [-.07, .61], [-.19, .57], [-.30, .51], [-.38, .42], [-.39, .32], [-.29, .25]], ROOF, '#c39a8b', -.075);          // chất trắng ở phía sau, thấy qua khe giữa hồi đai và thể chai
      band('Thể chai', 'Corpus callosum', ROOF, [[.21, .262], [.255, .305], [.285, .355], [.27, .40], [.22, .432], [.15, .455], [.05, .465], [-.05, .455], [-.13, .428], [-.185, .392], [-.205, .36], [-.215, .340], [-.24, .322]], '#efe0d0', -.006);
      band('Vách trong suốt', 'Septum pellucidum', [[.215, .27], [.255, .305], [.285, .355], [.27, .40], [.22, .432], [.15, .455], [.05, .465], [-.05, .455], [-.13, .428], [-.185, .392]], [[.19, .25], [.18, .27], [.165, .295], [.145, .32], [.115, .345], [.075, .365], [.03, .378], [-.03, .384], [-.10, .384], [-.165, .376]], '#a98f88', -.012);
      band('Vòm não', 'Fornix', [[.175, .235], [.165, .29], [.115, .345], [.03, .378], [-.10, .384], [-.20, .365]], [[.155, .225], [.145, .28], [.10, .325], [.03, .358], [-.10, .366], [-.19, .345]], '#ead9c8', -.004);
      band('Vùng dưới đồi', 'Hypothalamus', [[.19, .25], [.21, .20], [.17, .145], [.10, .115], [.03, .13]], [[.14, .28], [.10, .28], [.08, .25], [.04, .20], [0, .17]], '#c08f80', -.014);
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(spots), 3)); g.setAttribute('color', new T.BufferAttribute(new Float32Array(tones), 3)); g.setAttribute('normal', new T.BufferAttribute(new Float32Array(round), 3)); g.setIndex(faces);
      const mesh = new T.Mesh(g, new T.MeshStandardMaterial({vertexColors: true, roughness: .55, side: T.DoubleSide})); mesh.renderOrder = 2; Object.assign(mesh.userData, {skip: true, parts}); mesh.visible = false; return mesh;
    },
    // Các cảnh. pose: góc nhìn; keys: góc nhìn đổi theo giây; look: lớp nào hiện; play: diễn biến theo giây; trails: vệt chạy
    // theo dòng máu [đường, thứ trôi, giây bắt đầu, giây kết thúc]; labels: [chữ, điểm chỉ, phía, tên chuyên môn, giây hiện, giây tắt];
    // seconds: cảnh kéo dài bao lâu khi tự chạy; by: phần riêng của từng bệnh; pair: cảnh chia đôi (xem "Chặn lại").
    script() {
      const at = (layer, name, dir, near) => this.tip(layer, name, dir, near), V = (...p) => new this.T.Vector3(...p), {anchor: a, apex} = this;
      const line = (track, s) => track.curve.getPointAt(clamp(s / track.curve.getLength())), within = () => { this.opened(...HEARTCUT); return this; };          // within: nhãn chỉ vào trong tim thì tim phải mở ra đã
      const tissue = () => { this.opened(...TISSUE); return this.tissue; }, onArm = p => p.add(V(...ARM)), onGan = p => p.add(V(...GAN)), inSacs = p => p.add(V(...TUI)), inFat = p => p.add(V(...BUNG)), inIsle = p => p.add(V(...TUY)), inRent = p => p.applyAxisAngle(V(0, 1, 0), ASTERN).add(V(...GAY)), rent = {x: GAY[0], y: GAY[1] - .01, z: GAY[2], az: 150, el: 3, w: 2.1, h: 1.8}, inBag = p => p.applyAxisAngle(V(0, 1, 0), AHEAD).add(V(...PHINH)), swell = {x: PHINH[0], y: PHINH[1] + .60, z: PHINH[2], az: 14, el: 4, w: 2.8, h: 3.6}, bulge = t => { const on = 1 - span(t, .5, 1.1); return {skin: .2 * on, cortex: .34 * on, ghost: 1, artery: on, bud: on, bag: span(t, .7, 1.5)}; }, rend = t => { const on = 1 - span(t, .5, 1.1); return {skin: .3 * on, skull: .8 * on, cortex: on, artery: on, rent: span(t, .7, 1.5)}; },          // rend: chui vào động mạch đốt sống trái, chỗ uốn vòng dưới sọ
         inKnot = p => p.applyAxisAngle(V(0, 1, 0), TURNED).add(V(...KET)), inNook = p => p.applyAxisAngle(V(0, 1, 0), TOWARD).add(V(...NHI)), inCrown = p => p.applyAxisAngle(V(0, 1, 0), ALONG).add(V(...VANH)), inTwig = p => p.applyAxisAngle(V(0, 1, 0), ASIDE).add(V(...SAU)), inBrain = p => p.applyAxisAngle(V(0, 1, 0), FACING).add(V(...VO)), inSieve = p => p.applyAxisAngle(V(0, 0, 1), LEANING).add(V(...LOC)), sacs = {x: TUI[0], y: TUI[1] + .10, z: TUI[2] - .1, az: 10, el: 6, w: 1.75, h: 1.45}, pit = i => { this.opened(...LOBE); return onGan(this.hepato.pit(i)); }, gan = {x: GAN[0], y: GAN[1] - .045, z: GAN[2] - .05, az: 18, el: 17, w: .46, h: .40}, onWall = p => { const it = this.opened(...LAYERS); return p.applyQuaternion(it.quaternion).add(it.position); }, born = (hurt, fat) => t => ({flesh: .88 * (1 - span(t, .5, 1.2)), skin: .6 * (1 - span(t, .6, 1.3)), artery: 1 - span(t, 1.2, 1.9), lining: span(t, .9, 1.9), injury: span(t, hurt, hurt + 2.2), intake: span(t, fat, 8.6), eaters: span(t, 4.6, 11.2), swell: span(t, 4.6, 11.6)}),          // born: mảng xơ vữa ra đời; lớp lót bị hại từ giây hurt, mỡ chui vào từ giây fat
        crowned = {x: VANH[0] + .10, y: VANH[1] - .22, z: VANH[2], az: 32, el: 9, w: 4.3, h: 3.9}, deep6 = t => { const on = 1 - span(t, .4, 1.1); return {heart: on, artery: on, crown: span(t, .6, 1.4)}; },          // deep6: chui vào đúng chỗ hẹp của mạch vành
        twigged = {x: SAU[0] + .24, y: SAU[1] + .04, z: SAU[2] - .10, az: 34, el: 5, w: 2.9, h: 2.4}, deep5 = t => { const on = 1 - span(t, .4, 1); return {ghost: 1, cortex: .42 * on, stem: .8 * on, artery: on, deep: .5 * on, twig: span(t, .6, 1.4)}; },          // deep5: chui vào nhân bèo, tới một mạch nhỏ gần chỗ chia nhánh
        nooked = {x: NHI[0] + .07, y: NHI[1], z: NHI[2] + .07, az: -46, el: 6, w: 3.1, h: 2.5}, slowing = t => 2.2 * (1 - (1 - clamp(t / 3.8)) ** 2.2), deep4 = t => { const on = 1 - span(t, .4, 1.1); return {heart: on, atrium: on, artery: on, heartGhost: .84, nook: span(t, .6, 1.4), drift: slowing(t)}; },          // deep4: từ tiểu nhĩ chui vào chỗ máu đọng; máu chảy chậm dần rồi đứng lại
        knotted = {x: KET[0] + .19, y: KET[1], z: KET[2] - .16, az: 40, el: 6, w: 3.1, h: 2.5}, deep3 = t => ({artery: 1 - span(t, .5, 1.1), plug: span(t, .6, 1.4)}),          // deep3: từ động mạch cổ chui vào chỗ mảng xơ vữa vừa nứt
        cells = {x: VO[0] + .02, y: VO[1] + .06, z: VO[2] - .20, az: 82, el: 4, w: 2.75, h: 2.25}, within2 = {skin: 0, cortex: 0, stem: 0}, deep2 = t => ({skin: .5 * (1 - span(t, .6, 1.3)), cortex: 1 - span(t, .8, 1.5), stem: 1 - span(t, .8, 1.5), artery: 1 - span(t, .8, 1.5), m1: t < 1.4 ? 1 : 0, matter: span(t, .9, 1.7)}),          // deep2: từ mặt não chui vào giữa các tế bào
        cell = {x: ARM[0] + .02, y: ARM[1], z: ARM[2] - .02, az: 25, el: 7, w: .40, h: .36}, dive = t => ({flesh: .88 * (1 - span(t, .7, 1.4)), skin: .7 * (1 - span(t, .7, 1.4))}),
        enter = t => ({...dive(t), liver: 1 - span(t, .8, 1.5), lobe: span(t, .9, 1.7)}), breathe = t => ({...dive(t), lung: 1 - span(t, .8, 1.5), airway: 1 - span(t, .8, 1.5), foam: span(t, .9, 1.7)});          // dive: thấy cánh tay cho tới lúc máy quay chui vào; enter: chui vào gan; breathe: chui vào phổi
      const q = this.carotid.plaque, full = pick => { this.carotid.grow = 1; const p = pick(this.carotid); this.carotid.grow = this.grown || 0; return p; }, inside = (s, angle, part) => full(it => it.inside(V(), s, angle, part));
      const fork = line(this.neck, this.fork + .05), stop = this.stopPoint.clone(), nucleus = this.hematoma.position;
      const whole = {x: .04, y: -2.3, z: 0, az: 22, el: 4, w: 4.5, h: 8.3}, rise = {x: .05, y: -1.55, z: .1, az: 26, el: 4, w: 3.2, h: 6.2}, trunk = {x: .04, y: -3.05, z: .05, az: 22, el: 4, w: 3.8, h: 5.6};
      const NECK = ['Động mạch cảnh trái, lên não', a.artery, 'r', 'Left common carotid artery', 4.6], HEART = ['Tim', a.heart, 'r', 'Heart', 4.2];
      const pinch = this.u.uPinch.value.clone(), chest = {x: 0, y: -2.95, z: .1, az: 24, el: 4, w: 3.1, h: 3.5}, arch = at('artery', 'Cung động mạch chủ', [-.2, 1, .4]), lungs2 = {x: -.44, y: -2.74, z: -.15, az: 4, el: 3, w: 1.75, h: 2.3};
      const organ = (key, focus, near, more) => ({key, seconds: 8.4, rest: 3.3, keys: [[0, near], [3.4, rise]], ...more,          // khung đứng yên dừng khi cơ quan còn ở giữa hình
        origin: focus, own: more.look || {}, look: body(focus, more.look)});
      const NEAR = {lung: 0, airway: 0, skin: .3, liver: 0};          // nhìn sát tim: bỏ những lớp che ngang
      const hoop = V(-3.48, 0, .2);          // nhãn "Máy chụp não" chỉ vào vòng máy và đi theo nó
      const dying = minutes => { this.shown = this.minutes === null ? minutes : this.minutes; return this.shown ? mix(.16, .86, (this.shown / 600) ** .75) : 0; };          // vùng đã chết rộng dần theo số phút; người xem có thể tự kéo thời gian
      const {stopAt, middle} = this, tight = line(this.m1Track, stopAt - .030), skullbase = {x: tight.x, y: tight.y + .005, z: tight.z, az: 16, el: -12, w: .34, h: .32};          // đoạn đầu của động mạch não giữa, nơi hẹp mạch trong sọ
      middle.grow = 1; const fatty = middle.core(V(), stopAt - .040); middle.grow = 0;
      const small = {x: .17, y: .335, z: CORONAL, az: 18, el: 7, w: .92, h: .92};
      const deep = {x: nucleus.x + .02, y: nucleus.y - .02, z: nucleus.z + .06, az: 34, el: 2, w: .82, h: .82};
      const atrial = {x: .385, y: -2.935, z: .185, az: -46, el: 9, w: 1.12, h: .92}, FLOW = [['pocket', 'blood', .2, 1.4], ['fill-high', 'blood', .8, 2.4], ['fill-low', 'blood', .8, 2.4]], inAtrium = {skin: .3, flesh: 0, trunk: 1, heart: 1, heartGhost: .84, atrium: 1, quiver: 1, uneven: 1, rate: 1.45, artery: 1, quiet: 1, focus: 1};
      const steps = [
        {key: 'co-the', seconds: 6, pose: whole, look: body(), labels: [['Não', a.brain, 'l', 'Brain'], ['Động mạch cảnh trái', a.artery, 'r', 'Left common carotid artery'], ['Phổi', a.lung, 'r', 'Left lung'], ['Tim', at('heart', 'Tâm thất phải', [-.3, .1, 1]), 'l', 'Heart'],
          ['Gan', a.liver, 'l', 'Liver'], ['Tụy', a.pancreas, 'r', 'Pancreas'], ['Thận', at('kidney', 'Thận phải', [-1, -.3, .2]), 'l', 'Right kidney']]},

        // --- Khởi đầu: cơ quan của từng bệnh ---
        organ('hypertension', ['heart'], {x: .16, y: -2.72, z: .2, az: 20, el: 5, w: 2.1, h: 2.5}, {look: {force: 1.5, press: .10, rate: 1.25}, trails: [['heart', 'blood', .9, 6.4]],
          labels: [['Tim phải bơm mạnh hơn', a.heart, 'r', 'Left ventricle'], ['Động mạch chủ căng lên mỗi nhịp', arch, 'l', 'Aortic arch'], NECK]}),
        organ('high_cholesterol', ['liver'], {x: -.1, y: -4.1, z: .2, az: 16, el: 5, w: 2.7, h: 2.7}, {trails: [['liver', 'fat', 1.4, 7.4]],
          labels: [['Gan: nơi dọn mỡ trong máu', a.liver, 'l', 'Liver'], ['Mỡ xấu (LDL)', this.centre('heart', 'Tâm nhĩ phải'), 'l', 'LDL-cholesterol', 2], HEART, NECK]}),
        organ('diabetes', ['pancreas'], {x: .12, y: -4.75, z: .2, az: 18, el: 4, w: 2.1, h: 2.1}, {look: {liverDim: .6}, trails: [['gut', 'sugar', 1.4, 7.4]],
          labels: [['Tụy: nơi làm ra insulin', a.pancreas, 'r', 'Pancreas'], ['Đường ở lại trong máu', V(-.05, -4.2, .32), 'l', 'Hyperglycaemia', 2], HEART, NECK]}),
        // Đảo tụy phóng to 1.000 lần: tế bào beta làm insulin; đái tháo đường típ 2 thì mất dần, sau 15 năm còn khoảng một nửa (Rahier 2008)
        {key: 'dao-tuy', seconds: 12.4, rest: 11.2, pose: {x: TUY[0] + .03, y: TUY[1] - .02, z: TUY[2], az: 12, el: 6, w: 1.52, h: 1.24}, look: {trunk: 1, artery: 0, liverDim: .6}, play: t => ({...dive(t), pancreas: 1 - span(t, .8, 1.5), belly: 1 - span(t, .8, 1.5), isle: span(t, .9, 1.7), waned: span(t, 5, 9)}),
          labels: [['Típ 2: sau 15 năm còn khoảng một nửa', inIsle(V(-.22, .16, .42)), 'l', 'Type 2: beta-cell mass falls with duration', 6.8], ['Tế bào xanh: làm ra insulin', inIsle(V(-.30, .02, .40)), 'l', 'Beta cells', 2.2, 6], ['Đường ở lại trong máu', inIsle(V(.55, .32, .22)), 'r', 'Hyperglycaemia', 9.2], ['Insulin vào máu', inIsle(V(.14, .02, .46)), 'r', 'Insulin secretion', 3.2, 6.8], ['Mô tụy làm dịch tiêu hoá', inIsle(V(.78, -.36, .0)), 'r', 'Exocrine pancreas', 1.8, 5]]},
        // Bắp tay phóng to 1.000 lần. Người khoẻ: insulin gọi thêm cửa ra màng, 2,8 lần lúc đói (8 thành 22 cửa); người đái tháo đường: chỉ 1,5 lần, 12 cửa (Garvey 1998)
        {key: 'cua-duong', seconds: 13, rest: 11.6, pose: cell, look: {trunk: 1, artery: 0, fibre: 1},
          play: t => ({...dive(t), insulin: Math.min(span(t, 1.4, 3.2), 1 - span(t, 6.2, 6.8)) + span(t, 7.4, 9.2), gate: t < 2.7 ? REST_DOORS : t < 6.5 ? 22 / 24 : t < 8.8 ? REST_DOORS : 12 / 24, sweet: mix(mix(.62, .36, span(t, 3.6, 6)), 1, span(t, 7, 11)), deaf: span(t, 6.4, 7.4)}),
          get labels() { const it = tissue(); return [['Đái tháo đường: ít cửa ra, đường kẹt trong máu', onArm(V(-.012, .075, .022)), 'l', 'Hyperglycaemia', 7.4], ['Cửa còn nằm bên trong', onArm(it.door(3, 0)), 'r', 'Intracellular GLUT4 vesicle', 9],
            ['Bình thường: insulin gọi cửa ra, đường vào cơ', onArm(it.door(4)), 'r', 'Insulin-stimulated GLUT4 translocation', 2.6, 6.5], ['Insulin: hạt xanh lá', onArm(it.hold(2, .018)), 'l', 'Insulin on its receptor', 2.2, 6.2], ['Mao mạch', onArm(V(-.030, -.05, .012)), 'l', 'Capillary', .3, 2.1], ['Sợi cơ ở cánh tay', onArm(V(.19, .05, .12)), 'r', 'Skeletal muscle fibre', .3, 2.5]]; }},
        organ('smoking', ['lung', 'airway'], chest, {seconds: 10.4, rest: 5, clear: [-1.66, -4.34], near: lungs2, keys: [[0, chest], [1.5, lungs2], [6.8, rise]], look: {tar: .95, lungHalf: 1}, trails: [['air-left', 'smoke', .3, 2.4], ['air-right', 'smoke', .3, 2.4], ['lung', 'smoke', 3, 7.6]],
          labels: [['Đốm đen: than và nhựa thuốc đọng lại', V(...onLung(-.34, .731)), 'l', 'Anthracosis, centrilobular', 2.6], ['Khí quản', at('airway', 'Khí quản', [-.6, 0, 1], [0, -1.86, 0]), 'l', 'Trachea', 0, 2.6], ['Chất độc ngấm vào máu', V(.42, -2.82, -.08), 'r', 'Pulmonary veins', 3.4], NECK]}),
        organ('copd', ['lung', 'airway'], lungs2, {seconds: 9.4, rest: 4.2, clear: [-1.66, -4.34], keys: [[0, lungs2], [4.6, rise]], look: {swollen: 1, breath: .55, lungHalf: 1}, trails: [['lung', 'inflame', 1, 7]],
          labels: [['Hốc khí: chỗ phế nang đã vỡ', V(...onLung(-.34, .731)), 'l', 'Centrilobular emphysema'], ['Đường thở viêm, dày và hẹp', V(...onLung(-.20, -.42)), 'l', 'Bronchial wall thickening'], ['Chất gây viêm vào máu', V(.42, -2.82, -.08), 'r', 'Pulmonary veins', 3], NECK]}),
        organ('kidney_disease', ['kidney'], {x: .36, y: -4.88, z: -.08, az: 12, el: 9, w: 1.8, h: 1.46}, {seconds: 9.4, rest: 4.2, clear: [-4.12, -5.46], keys: [[0, {x: .36, y: -4.88, z: -.08, az: 12, el: 9, w: 1.8, h: 1.46}], [4.4, {...rise, y: -1.95, h: 7}]], look: {worn: 1, half: 1, press: .06}, trails: [['kidney', 'salt', 1.4, 7.4]],
          labels: [['Vỏ thận, nơi lọc máu: mỏng dần', V(...onKidney(.262, .06)), 'r', 'Renal cortex: thinning, scarring'], ['Thận phải', at('kidney', 'Thận phải', [-1, -.2, .2]), 'l', 'Right kidney'], ['Muối và nước ở lại trong máu', V(-.05, -4.3, .2), 'l', 'Inferior vena cava', 2.2], ...[HEART, NECK].map(label => [...label.slice(0, 4), label[4] + 1])]}),
        {key: 'heart_attack', seconds: 6.5, pose: {x: .3, y: -3.1, z: .3, az: 34, el: 0, w: 1.55, h: 1.6}, origin: ['heart'], own: {dead: 1}, look: body(['heart'], {...NEAR, dead: 1, heartHot: 0}),
          labels: [['Vùng cơ tim đã chết', apex, 'r', 'Old myocardial infarction, LAD territory'], ['Phần còn lại vẫn đập', at('heart', 'Tâm thất phải', [-.4, .1, 1]), 'l', 'Right ventricle'], ['Mạch nuôi tim', pinch, 'l', 'Left anterior descending artery (LAD)']]},
        {key: 'atrial_fibrillation', seconds: 9.5, ecg: true, pose: {x: .17, y: -2.98, z: .14, az: 40, el: 14, w: 1.6, h: 1.6}, origin: ['heart'], own: {quiver: 1, uneven: 1}, look: body(['heart'], {...NEAR, heartHot: 0, quiver: 1, uneven: 1, rate: 1.45, force: .85, veinDim: .75}),
          labels: [['Vệt vàng: sóng điện chạy loạn', V(.56, -2.72, .42), 'r', 'Left atrium, fibrillatory wavelets'], ['Tâm nhĩ phải cũng rung', at('heart', 'Tâm nhĩ phải', [-1, .1, .5]), 'l', 'Right atrium'], ['Tâm thất đập lúc nhanh lúc chậm', at('heart', 'Tâm thất trái', [.7, -.3, .5]), 'r', 'Irregularly irregular rhythm', 2.4]]},
        {key: 'coronary_disease', seconds: 7, pose: {x: .3, y: -2.95, z: .4, az: 26, el: 8, w: 1.2, h: 1.25}, origin: ['heart'], own: {coronary: 1}, look: body(['heart'], {...NEAR, coronary: 1, heartHot: 0}),
          labels: [['Chỗ hẹp vì mảng xơ vữa', pinch, 'r', 'Proximal LAD stenosis'], ['Mạch vành: mạch nuôi tim', at('heart', 'Nhánh gian thất trước', [0, -1, .4]), 'r', 'Left anterior descending artery (LAD)'], ['Mạch vành phải', at('heart', 'Động mạch vành phải', [-1, 0, .4]), 'l', 'Right coronary artery (RCA)']]},
        // --- Nhìn gần chỗ hẹp của mạch vành: nghỉ thì máu qua còn đủ, gắng sức thì cơ tim phía sau thiếu máu ---
        {key: 'mach-vanh', seconds: 10.5, rest: 10, pose: crowned, look: {}, play: t => ({...deep6(t), hurry: span(t, 4.2, 5.2), rate: 1 + .75 * span(t, 4.2, 5.2), ache: .70 * span(t, 5.6, 9.2)}),
          labels: [['Cơ tim thiếu máu, đau ngực', inCrown(V(1.42, -1.62, .02)), 'r', 'Subendocardial ischaemia, angina', 6.6], ['Nghỉ: máu qua vẫn đủ', inCrown(V(1.10, .66, .02)), 'r', 'Basal flow preserved', 1.6, 4.4], ['Mảng xơ vữa', inCrown(V(-.50, .48, .02)), 'l', 'Atheroma, LAD', 1.6], ['Gắng sức: mạch lành mở rộng thêm', inCrown(V(-1.68, -.62, .02)), 'l', 'Exercise hyperaemia', 5]]},
        organ('depression', ['brain', 'adrenal'], {x: .08, y: -1.9, z: .05, az: 24, el: 3, w: 3.2, h: 6.6}, {look: {ghost: .9, brainHot: .5, cord: 1}, trails: [['stress', 'hormone', .8, 3], ['adrenal', 'hormone', 3.4, 7.6]],
          labels: [['Não phát tín hiệu căng thẳng', V(.02, .09, .1), 'l', 'Hypothalamus'], ['Tuyến thượng thận tiết hormone', a.adrenal, 'r', 'Adrenal gland', 2.6], ['Tim', a.heart, 'r', 'Heart', 5]]}),
        organ('bmi', ['liver', 'pancreas'], {x: 0, y: -4.62, z: .1, az: 30, el: 4, w: 3.6, h: 4.2}, {look: {fat: 1, press: .05, liverHot: .5, pancreasHot: .5}, trails: [['belly', 'fat', 1.6, 7.4], ['gut', 'sugar', 2, 7.6]],
          labels: [['Mỡ trong bụng', V(-.34, -6.02, 1.09), 'l', 'Greater omentum, visceral fat'], ['Ruột già', V(.46, -5.36, .98), 'r', 'Transverse colon'], ['Gan', at('liver', 'Gan', [-1, 0, .3]), 'l', 'Liver'], ['Tụy', a.pancreas, 'r', 'Pancreas'], NECK]}),
        {key: 'physical_activity', seconds: 8, pose: trunk, near: trunk, origin: [], own: {force: .7, rate: .95, press: .03}, look: body([], {force: .7, rate: .95, press: .03}), trails: [['liver', 'fat', 1, 7], ['gut', 'sugar', 1.4, 7.4]],
          labels: [['Đường và mỡ ít được dùng tới', V(-.1, -4.2, .3), 'l', 'Glucose, lipids'], ['Tim', a.heart, 'r', 'Heart'], ['Động mạch cảnh trái, lên não', a.artery, 'r', 'Left common carotid artery', 3.6]]},
        organ('heavy_drinking', ['liver', 'heart'], {x: 0, y: -3.7, z: .2, az: 18, el: 4, w: 2.8, h: 3.4}, {look: {fatty: .5, press: .08, force: 1.3, rate: 1.2}, trails: [['gut', 'alcohol', 1.2, 7.2]],
          labels: [['Gan: nơi xử lý rượu', a.liver, 'l', 'Liver'], ['Huyết áp tăng', a.heart, 'r', 'Arterial hypertension', 2.6], NECK]}),
        // Bốn mươi năm trong vài giây: động mạch chủ lúc trẻ giãn 15% bề ngang mỗi nhịp, sau 60 tuổi chỉ còn hơn 4% (Redheuil 2010)
        {key: 'age', seconds: 9.6, rest: 5.9, keys: [[0, {x: .10, y: -2.3, z: .15, az: 22, el: 6, w: 1.9, h: 2.5}], [6.4, {x: .04, y: -1.25, z: .05, az: 24, el: 4, w: 2.9, h: 5.6}]], origin: ['heart'], own: {aged: 1, press: .07},
          look: body(['heart'], {heartHot: 0, press: .07, vein: 0}), play: t => { const old = span(t, 3, 5.2); return {aged: old, supple: .2 * (1 - old)}; },
          labels: [['Lúc trẻ: giãn ra theo mỗi nhịp', arch, 'l', 'Aortic area strain 33%, age 20-29', .6, 3.4], ['Về già: cứng, giãn được rất ít', arch, 'l', 'Aortic area strain 9%, age 60-69', 4.4], ['Động mạch cảnh trái, lên não', a.artery, 'r', 'Left common carotid artery'],
            ['Mạch não', at('artery', 'Động mạch não giữa, đoạn M2 trái', [.6, .3, .6]), 'r', 'Middle cerebral artery (MCA)', 7.6]]},
        // Phổi người thành phố không hút thuốc cũng có đốm than, ít hơn người hút (Takano 2019)
        organ('air', ['lung', 'airway'], chest, {seconds: 10.4, rest: 5, clear: [-1.66, -4.34], near: lungs2, keys: [[0, chest], [1.5, lungs2], [6.8, rise]], look: {tar: .48, swollen: .12, lungHalf: 1}, trails: [['air-left', 'dust', .3, 2.4], ['air-right', 'dust', .3, 2.4], ['lung', 'dust', 3, 7.6]],
          labels: [['Bụi mịn đọng lại thành đốm', V(...onLung(-.34, .731)), 'l', 'PM2.5, anthracotic pigment', 2.6], ['Khí quản', at('airway', 'Khí quản', [-.6, 0, 1], [0, -1.86, 0]), 'l', 'Trachea', 0, 2.6], ['Gây viêm, theo máu lan đi', V(.42, -2.82, -.08), 'r', 'Pulmonary veins', 3.4], NECK]}),

        // --- Nhiều bệnh cùng lúc: mọi thứ theo máu về tim rồi cùng lên động mạch cổ (phần riêng của từng người: xem together) ---
        {key: 'hop-luu', seconds: 8, keys: [[0, trunk], [3, {x: fork.x - .06, y: fork.y - .3, z: fork.z, az: 46, el: 3, w: 1.35, h: 2.1}]], look: body(),
          play: t => ({quiet: .6 * span(t, 3.4, 5.4), focus: 2, flesh: .88 * (1 - span(t, .4, 2.2))}), labels: [['Động mạch cảnh trái, lên não', line(this.neck, this.fork - .12), 'r', 'Left common carotid artery', 5]]},

        // --- Mô mỡ phóng to: béo lên là tế bào phình to, chết, gây viêm ---
        {key: 'mo-phinh', seconds: 12, rest: 10.8, pose: {x: BUNG[0] + .06, y: BUNG[1] - .06, z: BUNG[2], az: 12, el: 7, w: 1.36, h: 1.14}, look: {trunk: 1, artery: 0}, play: t => ({...dive(t), belly: 1 - span(t, .8, 1.5), fat: 1 - span(t, .8, 1.5), lard: span(t, .9, 1.7), plump: span(t, 3, 6), dying: span(t, 5.4, 7), crowd: span(t, 6, 9.4)}),
          labels: [['Chất gây viêm và mỡ vào máu', inFat(V(.50, -.36, .30)), 'r', 'Cytokines, free fatty acids', 8.2], ['Tế bào chết, bạch cầu vây quanh', inFat(V(-.09, .18, .22)), 'l', 'Crown-like structure', 6.8], ['Tích thêm mỡ, tế bào phình to', inFat(V(.62, .30, .28)), 'r', 'Adipocyte hypertrophy', 3.6, 7.6], ['Tế bào mỡ', inFat(V(-.36, .05, .22)), 'l', 'Adipocyte', 1.8, 5.6]]},

        // --- Cầu thận phóng to: chỗ lọc máu xơ lại ---
        {key: 'cau-than', seconds: 12, rest: 10.8, pose: {x: LOC[0] + .08, y: LOC[1] - .10, z: LOC[2], az: 8, el: 6, w: 1.52, h: 1.42}, look: {trunk: 1, artery: 0, half: 1}, play: t => ({...dive(t), kidney: 1 - span(t, .8, 1.5), sieve: span(t, .9, 1.7), scar: span(t, 4.6, 8.4)}),
          labels: [['Muối và nước ở lại trong máu', inSieve(V(.26, -.06, .24)), 'r', 'Sodium and water retention', 8], ['Mạch lọc xơ lại dần', inSieve(V(-.22, -.20, .28)), 'l', 'Glomerulosclerosis', 5.8], ['Nước và muối xuống ống thận', inSieve(V(.02, -.74, .06)), 'r', 'Glomerular filtrate, proximal tubule', 2.8, 7.4], ['Búi mạch lọc máu', inSieve(V(-.16, .22, .28)), 'l', 'Glomerulus', 1.8, 5]]},

        // --- Túi phổi phóng to: khói và bụi qua vách phổi vào máu; phổi tắc nghẽn mạn thì vách vỡ ---
        {key: 'phe-nang', seconds: 12, rest: 10.8, keys: [[0, sacs], [3.8, {...sacs, x: TUI[0] + .004, y: TUI[1] + .035, z: TUI[2] - .02, az: 15, el: 9, w: .46, h: .40}]], look: {trunk: 1, artery: 0, lungHalf: 1}, labels: [], play: t => ({...breathe(t), coarse: mix(3, 1, span(t, 3.8, 5.6))}),
          by: (() => {
            const near = (text, pro) => ({get labels() { return [[text, inSacs(V(.005, .175, .01)), 'r', pro, 7.6], ['Vách dày 2 phần nghìn mm', inSacs(V(-.028, .045, .004)), 'l', 'Air-blood barrier, about 2 µm', 6], ['Mao mạch trong vách', inSacs(V(.004, -.03, .01)), 'r', 'Alveolar capillary', 6], ['Túi phổi: nơi máu nhận oxy', inSacs(V(-.55, .02, -.42)), 'l', 'Alveolus', 1.7, 4]]; }});
            return {smoking: {agents: ['smoke'], look: {tar: .95}, ...near('Chất độc lọt vào máu', 'Nicotine, oxidants crossing into blood')}, air: {agents: ['dust'], look: {tar: .5}, ...near('Hạt nhỏ nhất lọt vào máu', 'Translocation of ultrafine particles')},
              copd: {agents: ['inflame'], look: {tar: .35, swollen: 1}, keys: [[0, sacs]], play: t => ({...breathe(t), coarse: 2.2, broken: span(t, 3.6, 7.2)}),
                get labels() { return [['Vách vỡ: nhiều túi thành một hốc to', inSacs(V(-.02, .42, -.30)), 'r', 'Emphysema: loss of alveolar walls', 5.6], ['Chất gây viêm vào máu', inSacs(V(.0, -.06, .01)), 'l', 'Systemic inflammation', 7.4], ['Túi phổi: nơi máu nhận oxy', inSacs(V(-.55, .02, -.42)), 'l', 'Alveolus', 1.7, 4.6]]; }}};
          })()},

        // --- Tế bào gan: vì sao mỡ xấu ở lại trong máu ---
        {key: 'gan-don', seconds: 11.8, rest: 10.6, pose: gan, look: {trunk: 1, artery: 0}, play: t => ({...enter(t), grip: mix(11, 5, span(t, 4.8, 6.8)) / 14, load: mix(.30, 1, span(t, 5.6, 9.8))}),
          get labels() { return [['Mỡ xấu ở lại trong máu', onGan(V(.06, .13, -.05)), 'r', 'Raised plasma LDL', 7.4], ['Ít tay bắt mỡ hơn', pit(10), 'l', 'Fewer LDL receptors', 6.4], ['Tay bắt mỡ xấu trong máu', pit(5), 'l', 'LDL receptors in a coated pit', 1.8, 5.2], ['Mỡ chìm vào trong, gan đem dùng', onGan(V(.018, -.150, 0)), 'r', 'Endocytosis, then the lysosome', 2.8, 6.4]]; }},

        // --- Phóng to một động mạch nhỏ: vì sao huyết áp lên cao ---
        {key: 'mach-co', seconds: 11.6, rest: 10.2, pose: {x: ARM[0], y: ARM[1] + .03, z: ARM[2], az: 16, el: 21, w: .62, h: .52}, look: {trunk: 1, artery: 0},
          play: t => ({...dive(t), pipe: span(t, .9, 1.7), narrow: span(t, 3.4, 5.6), speed: mix(mix(1, .56, span(t, 3.4, 5.6)), 1, span(t, 7.4, 8.8)), press: mix(.02, .14, span(t, 7.4, 8.8))}),
          labels: [['Tim phải đẩy mạnh hơn mới đủ máu', onArm(V(-.08, .28, -.09)), 'l', 'Raised perfusion pressure', 7.8], ['Máu khó đi gần gấp đôi', onArm(V(.05, .16, -.10)), 'r', 'Resistance rises with 1/r⁴, about 1.8-fold', 6], ['Lòng mạch hẹp đi hơn 1/10', onArm(V(.10, -.03, .13)), 'r', 'Inward remodelling, wall-to-lumen ratio 0.28 to 0.36', 4.4],
            ['Mạch nhỏ lúc khoẻ', onArm(V(.10, .10, -.12)), 'r', 'Normal small artery', 1.8, 4], ['Cơ trơn quấn quanh mạch', onArm(V(-.12, -.16, .19)), 'l', 'Vascular smooth muscle', 1.8]],
          by: (() => {          // rượu bia, trầm cảm: dây thần kinh giao cảm phát nhiều hơn, mạch co lại; chưa có số đo riêng nên không ghi số
            const tense = (alarm, text, pro) => ({play: t => ({...dive(t), pipe: span(t, .9, 1.7), alarm: mix(.12, alarm, span(t, 2.2, 3.6)), narrow: span(t, 3.6, 6.2), speed: mix(1, .56, span(t, 3.6, 6.2)), press: mix(.02, .12, span(t, 7.4, 8.8))}), keep: 0,
              labels: [['Huyết áp tăng', onArm(V(-.08, .28, -.09)), 'l', 'Raised blood pressure', 7.8], ['Mạch hẹp lại, máu khó đi hơn', onArm(V(.05, .16, -.10)), 'r', 'Increased vascular resistance', 5.8], [text, onArm(V(.21, -.02, .08)), 'r', pro, 2.4], ['Cơ trơn quấn quanh mạch', onArm(V(-.12, -.16, .19)), 'l', 'Vascular smooth muscle', 1.8]]});
            return {depression: tense(1, 'Dây thần kinh phát nhiều chất co mạch', 'Sympathetic noradrenaline release'), heavy_drinking: tense(.7, 'Dây thần kinh phát nhiều chất co mạch', 'Sympathetic noradrenaline release')};
          })()},

        // --- Phóng to thành động mạch cảnh, đúng chỗ mảng xơ vữa hay mọc ---
        {key: 'trong-thanh', seconds: 13, rest: 11.6, pose: {x: .325, y: -.985, z: .02, az: 40, el: 5, w: .42, h: .37}, look: {trunk: 1, press: .02}, play: born(2, 3),
          get labels() { return [['Mảng xơ vữa bắt đầu', onWall(V(-.03, .06, .004)), 'r', 'Early atheroma', 9.6], ['Bạch cầu ăn mỡ, phình ra rồi mắc lại', onWall(V(.062, .11, .03)), 'l', 'Macrophage foam cell', 7.4], ['Mỡ xấu chui vào thành mạch', onWall(V(-.05, .03, .004)), 'r', 'LDL transcytosis and retention', 4, 8.6], ['Lớp lót trong lòng mạch', onWall(V(.03, .062, -.05)), 'l', 'Endothelium', 1.6, 4]]; },
          by: (() => {
            const harm = (text, pro, from = 2.6, to = 6.4) => ({get labels() { return [[text, onWall(V(-.10, .062, -.05)), 'l', pro, from, to]]; }});
            return {hypertension: {look: {press: .17, rate: 1.25}, ...harm('Áp lực cao làm hại lớp lót', 'Haemodynamic endothelial injury')}, diabetes: {agents: ['sugar'], ...harm('Đường cao làm hại lớp lót', 'Hyperglycaemia, endothelial dysfunction')},
              smoking: {agents: ['smoke'], ...harm('Chất độc trong khói làm hại lớp lót', 'Oxidants, endothelial dysfunction')}, air: {agents: ['inflame'], ...harm('Chất gây viêm làm hại lớp lót', 'Circulating cytokines, endothelial dysfunction')},
              high_cholesterol: {look: {load: 1}, play: born(4, 2), ...harm('Mỡ mắc lại làm lớp lót viêm', 'Endothelial activation by retained LDL', 4.4, 7.4)}};          // mỡ xấu nhiều thì chui vào trước, rồi mới làm lớp lót viêm
          })()},

        // --- Thành động mạch già đi: lá đàn hồi đứt dần ---
        {key: 'dan-hoi', seconds: 11, rest: 9.6, pose: {x: .392, y: -.976, z: -.075, az: 50, el: 4, w: .42, h: .35}, look: {trunk: 1, press: .13}, play: t => ({...born(2, 3)(Math.min(t, 2)), fray: .66 * span(t, 3.4, 8.2)}),
          get labels() { return [['Lá đàn hồi: giãn ra, co về theo nhịp tim', onWall(V(.06, -.095, .002)), 'r', 'Elastic lamellae', 1.8, 4.8], ['Lá đàn hồi đứt dần', onWall(V(.03, -.145, .002)), 'r', 'Elastin fragmentation', 5.4], ['Mạch cứng lại, giãn ít theo nhịp tim', onWall(V(-.06, .05, -.03)), 'l', 'Arterial stiffening', 7.4], ['Lòng mạch', onWall(V(.05, .12, -.04)), 'l', 'Lumen', 1.8, 6.6]]; }},

        // --- Trong lòng động mạch cảnh ---
        {key: 'xo-vua', seconds: 8, pose: {x: fork.x, y: fork.y + .02, z: fork.z, az: 68, el: 4, w: .36, h: .56}, look: {skull: .2, window: 1, quiet: 1, twin: 1},
          play: t => ({grow: span(t, 1.4, 6.8), round: span(t, .5, 1.5)}),
          labels: [['Mảng xơ vữa trong thành mạch', full(it => it.core(V(), q.at + .02)), 'r', 'Atheroma, outer wall of the carotid sinus'], ['Lòng mạch hẹp dần', inside(q.at - .01, q.angle, -.35), 'l', 'Lumen'],
            ['Động mạch cảnh trong, lên não', line(this.neck, this.fork + .27), 'r', 'Internal carotid artery (ICA)'], ['Động mạch cảnh ngoài, nuôi mặt', this.twinAt, 'l', 'External carotid artery (ECA)'], ['Động mạch cảnh chung', line(this.neck, this.fork - .2), 'r', 'Common carotid artery (CCA)'], ['Cắt ngang chỗ hẹp', this.cutAt, 'r', 'Cross-section at the plaque', 1.8]],
          by: (() => {
            this.lumen = inside(this.fork - .15, 2.4, .25);
            const seen = (text, pro) => [[text, this.lumen, 'l', pro]];
            return {
              hypertension: {look: {press: .10, harm: .75, dose: .3, rate: 1.25}, agents: ['fat'], labels: seen('Máu ép mạnh vào thành mạch', 'Arterial hypertension')},
              high_cholesterol: {look: {dose: 1, harm: .2}, agents: ['fat'], labels: seen('Mỡ trong máu (hạt vàng)', 'LDL-cholesterol')},
              diabetes: {look: {dose: .9, harm: 1}, agents: ['sugar'], labels: seen('Đường trong máu (hạt trắng)', 'Hyperglycaemia')},
              smoking: {look: {dose: .9, harm: .95}, agents: ['smoke'], labels: seen('Chất độc trong khói (hạt sẫm)', 'Oxidants, nicotine, CO')},
              copd: {look: {dose: .7, harm: .65}, agents: ['inflame'], labels: seen('Chất gây viêm (hạt cam)', 'Cytokines, CRP')},
              kidney_disease: {look: {press: .08, harm: .4, hard: 1, dose: .6}, agents: ['salt'], labels: [['Vôi đọng, thành mạch cứng lại', full(it => it.core(V(), q.at - .062, .4)), 'r', 'Calcified atheroma, vascular calcification', 4]]},
              coronary_disease: {look: {dose: .6, harm: .3}, agents: ['fat'], labels: seen('Cùng một bệnh, ở mạch cổ', 'Atherosclerosis')},
              depression: {look: {dose: .5, press: .05, harm: .4}, agents: ['hormone'], labels: seen('Hormone căng thẳng (hạt tím)', 'Cortisol, catecholamines')},
              bmi: {look: {dose: .75, press: .06, harm: .4}, agents: ['fat', 'sugar'], labels: seen('Mỡ (vàng) và đường (trắng)', 'LDL, glucose')},
              physical_activity: {look: {dose: .55, press: .03}, agents: ['fat', 'sugar'], labels: seen('Mỡ (vàng) và đường (trắng)', 'LDL, glucose')},
              age: {look: {dose: .35, press: .06, hard: .7}, agents: ['fat'], labels: [['Thành mạch cứng dần', full(it => it.rim(V(), this.fork - .13, .22)), 'l', 'Arteriosclerosis']]},
              air: {look: {dose: .85, harm: .6}, agents: ['dust'], labels: seen('Bụi siêu mịn và chất gây viêm', 'Ultrafine particles, cytokines')},
            };
          })()},
        {key: 'cuc-mau', seconds: 7.4, pose: {x: fork.x, y: fork.y + .05, z: fork.z, az: 62, el: 2, w: .32, h: .5}, look: {skull: .2, window: 1, grow: 1, quiet: 1, twin: 1},
          play: t => ({round: 1, crack: span(t, .5, 1.5), thrombus: span(t, 1.4, 4.2), embolus: t < 4.6 ? -1 : mix(0, .17, span(t, 4.6, 7.2))}),
          labels: [['Lớp vỏ nứt, máu đông lại', this.thrombus.children[1].position.clone(), 'l', 'Thrombus'], ['Mảng xơ vữa', full(it => it.core(V(), q.at + .03)), 'r', 'Atheroma'],
            ['Một mẩu vỡ ra, trôi lên não', this.route.getPointAt(.15), 'l', 'Embolus', 4.6], ['Cắt ngang: máu đông bịt gần kín', this.cutAt, 'r', 'Occlusive thrombus, cross-section', 3.6]]},

        // --- Cục máu đông từ tim ---
        {key: 'buong-tim', seconds: 7.5, pose: {x: .44, y: -3.20, z: .28, az: 30, el: 26, w: 1.12, h: 1.12}, look: {skin: .3, flesh: 0, trunk: 1, heart: 1, heartGhost: .84, slice: 1, dead: 1, artery: 1, quiet: 1, focus: 1},
          play: t => ({pool: span(t, 1.6, 6)}), trails: [['swirl', 'blood', .2, 1.4]],
          get labels() { const it = within(); return [['Máu xoáy chậm trong tâm thất trái', it.eddy[0].clone().addScaledVector(it.cavity.across, -.05), 'l', 'Left ventricle'], ['Cục máu đông', it.heartClot.position.clone(), 'r', 'Left ventricular thrombus', 2.6], ['Cơ tim đã chết: mỏng, không bóp', it.scar(-.18), 'l', 'Transmural apical scar', 1.2]]; }},
        {key: 'tu-tim', seconds: 7.6, rest: 5.9, pose: {x: fork.x, y: fork.y + .1, z: fork.z, az: 46, el: 3, w: 1, h: 1.5}, look: {skin: .6, flesh: 0, trunk: 1, cortex: 1, ghost: .9, stem: 1, heart: 1, heartGhost: .82, slice: 1, dead: 1, quiet: .55, focus: 2, emboluslit: 1},
          play: t => ({ride: ease(clamp((t - .6) / 6.6)), pool: 1 - .45 * span(t, .4, 1), slice: 1 - span(t, 2.4, 3.6)}), follow: t => { const w = this.state.ride < 0 ? 0 : this.state.ride; return {at: this.ways.ventricle.getPointAt(clamp(w)), h: mix(2.1, 1.15, w), az: mix(28, 50, w)}; },
          labels: [['Cục máu đông', this.beside, 'r', 'Cardiac embolus', .9], ['Động mạch cảnh chung trái', a.neck, 'l', 'Left common carotid artery', 4.6]]},

        // --- Nhìn gần chỗ nứt: tiểu cầu bám vào, sợi tơ dệt thành lưới, hồng cầu mắc lại ---
        {key: 'dong-mau', seconds: 10, rest: 9.2, pose: knotted, look: {}, play: t => ({...deep3(t), stuck: span(t, 1.5, 6.2), woven: span(t, 3.2, 8.2)}),
          labels: [['Sợi tơ dệt thành lưới', inKnot(V(-.30, .34, .10)), 'l', 'Fibrin network', 5.4], ['Hồng cầu mắc lại', inKnot(V(-.12, -.42, .20)), 'l', 'Trapped red blood cells', 7], ['Vỏ mảng xơ vữa bị nứt', inKnot(V(1.0, -.78, .37)), 'r', 'Ruptured fibrous cap', 1.4], ['Tiểu cầu bám vào', inKnot(V(.50, -.10, .30)), 'l', 'Activated platelets', 2.2, 5.2], ['Lõi mỡ', inKnot(V(1.55, .62, .37)), 'r', 'Lipid core', 1.4, 5]]},

        // --- Cục máu đông từ tiểu nhĩ trái, khi rung nhĩ ---
        {key: 'tieu-nhi', seconds: 8.5, pose: atrial, look: {...inAtrium}, play: t => ({pocket: span(t, 2.4, 7)}), trails: FLOW,
          labels: [['Tiểu nhĩ trái: túi nhỏ, máu đọng', V(.455, -2.690, .235), 'r', 'Left atrial appendage (LAA)'], ['Cục máu đông', this.pocketClot.position.clone(), 'r', 'LAA thrombus', 3], ['Tâm nhĩ trái', V(.17, -2.90, -.14), 'l', 'Left atrium']]},
        // --- Nhìn gần trong tiểu nhĩ: máu đứng lại, hồng cầu dính thành chồng, sợi tơ dệt lưới giữ chúng ---
        {key: 'mau-dung', seconds: 10, rest: 9.4, pose: nooked, look: {}, play: t => ({...deep4(t), piled: span(t, 2, 4.4), woven: span(t, 4.2, 8.6)}),
          labels: [['Sợi tơ dệt lưới, giữ máu lại', inNook(V(-.44, -.34, .20)), 'l', 'Fibrin-rich thrombus', 5.8], ['Hồng cầu dính thành chồng', inNook(V(-.50, .20, .10)), 'l', 'Rouleaux at low shear', 3.2, 5.6], ['Lớp lót trong tim', inNook(V(.80, .62, .36)), 'r', 'Endocardium', 1.4], ['Cơ tâm nhĩ', inNook(V(1.36, -.30, .36)), 'r', 'Atrial myocardium', 1.4]]},
        {key: 'tu-nhi', seconds: 8.4, rest: 6.6, way: 'atrium', pose: {x: fork.x, y: fork.y + .1, z: fork.z, az: 46, el: 3, w: 1, h: 1.5}, look: {skin: .6, flesh: 0, trunk: 1, cortex: 1, ghost: .9, stem: 1, heart: 1, heartGhost: .82, atrium: 1, quiver: 1, uneven: 1, quiet: .55, focus: 2, emboluslit: 1},
          play: t => ({ride: ease(clamp((t - .6) / 7.4)), pocket: 1 - span(t, .4, .8), atrium: 1 - .75 * span(t, 2.6, 3.8)}), follow: t => { const w = this.state.ride < 0 ? 0 : this.state.ride; return {at: this.ways.atrium.getPointAt(clamp(w)), h: mix(1.35, 1.15, w), az: mix(-46, 50, ease(clamp((w - .12) / .5)))}; },
          labels: [['Cục máu đông', this.beside, 'r', 'Cardiac embolus', .9], ['Van hai lá', V(.225, -3.165, -.04), 'l', 'Mitral valve', 1.2, 3.4], ['Động mạch cảnh chung trái', a.neck, 'l', 'Left common carotid artery', 5.4]]},
        {key: 'tac-mach', seconds: 8, pose: {x: .165, y: .075, z: .17, az: 18, el: -10, w: .74, h: .66}, look: {ghost: 1, cortex: .34, grow: 1, crack: 1, thrombus: 1, focus: 2},
          play: t => ({embolus: t < 3.6 ? mix(.17, 1, ease(t / 3.6)) : 1, emboluslit: 1 - span(t, 3.4, 4), m1: span(t, 3.3, 3.8), window: 1 - span(t, .8, 1.6), front: 4.2 * span(t, 4, 7.5), quiet: .72 * span(t, 1.2, 2.8)}),
          follow: t => { const w = ease(clamp(1 - t / 3.9)); return {at: this.route.getPointAt(clamp(this.state.embolus)), h: 1, az: 58, part: w}; },
          labels: [['Cục máu đông kẹt lại', stop, 'r', 'Embolus, M1 occlusion', 3.9], ['Động mạch não giữa trái', at('artery', 'Động mạch não giữa, đoạn M2 trái', [.4, .6, .6]), 'r', 'Middle cerebral artery (MCA)', 3.9], ['Động mạch não trước trái', at('artery', 'Động mạch não trước trái', [0, .4, 1]), 'l', 'Anterior cerebral artery (ACA)', 3.9],
            ['Động mạch cảnh trong trái', at('artery', 'Động mạch cảnh trong trái', [1, 0, 0], [.13, -.12, .16]), 'r', 'Internal carotid artery (ICA)', 3.9], ['Động mạch nền', at('artery', 'Động mạch nền', [0, -.4, 1]), 'l', 'Basilar artery', 3.9], ['Động mạch não sau phải', at('artery', 'Động mạch não sau phải', [-1, 0, .6], [-.2, .05, .02]), 'l', 'Posterior cerebral artery (PCA)', 3.9]],
          by: Object.fromEntries(['heart_attack', 'atrial_fibrillation'].map(key => [key, {look: {grow: 0, crack: 0, thrombus: 0}, play: t => ({embolus: t < 3.6 ? mix(.17, 1, ease(t / 3.6)) : 1, emboluslit: 1 - span(t, 3.4, 4), m1: span(t, 3.3, 3.8), window: 0, front: 4.2 * span(t, 4, 7.5), quiet: mix(1, .72, span(t, 0, 1))})}]))},
        {key: 'thieu-mau', seconds: 9.6, clear: [1.02, -.16], pose: {x: .1, y: .36, z: -.04, az: 82, el: 9, w: 2.35, h: 2.3}, look: {skin: .5, cortex: 1, stem: 1, front: 4.2, embolus: 1, m1: 1}, by: {prior_stroke: {look: {scar: .28, healed: 1}}},
          play: t => ({pen: mix(.0, .93, span(t, .5, 2.4)), core: dying(mix(0, 270, span(t, 2.2, 7.6)))}),
          labels: [['Vỏ vận động: méo miệng, yếu tay chân bên phải', at('cortex', 'Hồi trước trung tâm (vỏ vận động), trái', [1, .3, 0]), 'l', 'Precentral gyrus'],
            ['Vùng Broca: nói khó', at('cortex', 'Hồi trán dưới, phần tam giác (vùng Broca), trái', [1, 0, .3]), 'l', 'Inferior frontal gyrus, BA 44/45'],
            ['Vùng Wernicke: nghe mà không hiểu', at('cortex', 'Hồi thái dương trên (có vùng Wernicke), trái', [1, 0, -.9]), 'r', 'Posterior superior temporal gyrus, BA 22'],
            ['Tím: còn cứu được nếu thông mạch kịp', at('cortex', 'Hồi góc trái', [1, 0, -.3]), 'r', 'Ischaemic penumbra']]},

        // --- Vẫn lúc đó, nhìn vào tế bào não: hết máu thì tắt tín hiệu, rồi chết dần ---
        {key: 'te-bao', seconds: 12, rest: 10.9, pose: cells, look: {...within2, front: 4.2, pen: .93, core: dying(270)}, play: t => ({...deep2(t), embolus: t < 1.3 ? 1 : -1, ran: Math.min(t, 3) + 1.5 * (clamp((t - 3) / 1.5) - .5 * clamp((t - 3) / 1.5) ** 2), dry: span(t, 3, 4.5), mute: span(t, 4.4, 5.8), bead: span(t, 5.4, 7.8), gone: .62 * span(t, 6.6, 9.8)}),
          labels: [['Đen: đã chết', inBrain(V(-.44, .02, .24)), 'l', 'Ischaemic core: neuronal death', 8.4], ['Tím: còn sống, nhưng đã im lặng', inBrain(V(.86, .34, -.02)), 'r', 'Penumbra: silent but viable', 6.6], ['Mao mạch: máu ngừng tới', inBrain(V(.38, -.12, .32)), 'r', 'Capillary, no flow', 3.4], ['Tín hiệu', inBrain(V(-.33, .62, .10)), 'l', 'Electrical signalling', 1.8, 4.8], ['Oxy từ máu', inBrain(V(-.02, -.22, .34)), 'r', 'Oxygen leaving the capillary', 1.8, 3.3]]},

        // Bổ đôi não ở cùng lúc đó: vùng chết ăn từ vỏ não vào tới sát nhân bèo
        {key: 'vung-chet', seconds: 8.5, clear: [1, -.2], pose: {x: .06, y: .34, z: 0, az: 24, el: 9, w: 1.72, h: 1.72}, look: {skin: .5, cortex: 1, stem: 1, slab: 1, front: 4.2, pen: .93},
          play: t => ({core: dying(mix(270, 480, span(t, 1.8, 6.5)))}),
          labels: [['Đen: đã chết, ăn sâu vào trong', V(.462, .345, CORONAL), 'r', 'Infarct core: insula, operculum, white matter'], ['Tím: còn cứu được nếu thông mạch kịp', V(.262, .800, CORONAL), 'r', 'Ischaemic penumbra'],
            ['Phần sâu này còn máu nuôi', V(.215, .330, CORONAL), 'l', 'Putamen spared: its arteries leave M1 before the clot', 2.6]]},

        // --- Mảng xơ vữa mọc ngay trong sọ, ở động mạch não giữa ---
        {key: 'noi-so', seconds: 8.5, clear: [tight.y + .055, tight.y - .058], pose: skullbase, look: {ghost: 1, cortex: .34, quiet: .72, focus: 2, m1: 1}, play: t => ({narrowed: span(t, 1.4, 6)}),
          labels: [['Mảng xơ vữa trong thành mạch', fatty, 'r', 'Intracranial atheroma, M1', 4], ['Lòng mạch hẹp lại', line(this.m1Track, stopAt - .040), 'l', 'Stenotic lumen', 5], ['Động mạch não giữa trái', line(this.m1Track, stopAt - .120), 'l', 'Middle cerebral artery, M1 segment']]},
        {key: 'noi-tac', seconds: 7.5, clear: [tight.y + .055, tight.y - .058], pose: skullbase, look: {ghost: 1, cortex: .34, quiet: .72, focus: 2, m1: 1, narrowed: 1, embolus: 1}, play: t => ({clotted: span(t, .8, 3.4), front: 4.2 * span(t, 3.6, 7)}),
          labels: [['Cục máu đông bám vào chỗ hẹp', stop, 'r', 'In situ thrombosis', 2.6], ['Phía sau không còn máu tới', line(this.m1Track, stopAt + .085), 'r', 'Distal hypoperfusion', 5]]},

        // --- Đột quỵ phía sau não: hai động mạch đốt sống chui qua xương cổ; lớp lót rách ở chỗ uốn vòng (đoạn V3); mẩu cục máu lên tiểu não; miệng không méo mà người ngã ---
        {key: 'mach-gay', seconds: 10, rest: 8.6, keys: [[0, {x: .02, y: -.42, z: -.1, az: 112, el: 6, w: 2.5, h: 2.7}], [5.6, {x: .08, y: -.70, z: -.18, az: 150, el: 4, w: 1.5, h: 1.75}]], look: {skin: .5, skull: 1, cortex: 1, stem: 1, quiet: .92, focus: 4},
          labels: [['Hai động mạch đốt sống', V(.175, -1.02, -.13), 'l', 'Vertebral artery, V2 segment', 1.2], ['Chỗ uốn vòng, hay rách nhất', V(.25, -.50, -.24), 'l', 'V3 segment, C1-C2', 5], ['Tiểu não: giữ thăng bằng', V(-.26, -.26, -.70), 'r', 'Cerebellum', 3.2], ['Mạch chui qua lỗ trong xương cổ', V(-.19, -1.10, -.13), 'r', 'Transverse foramina, C6 to C1', 2.2]]},
        {key: 'rach-mach', seconds: 14, rest: 10.6, pose: rent, look: {}, play: t => ({...rend(t), ripped: span(t, 2.8, 4), peeled: span(t, 3.8, 7.8), knotted: span(t, 7.2, 10.2), freed: clamp((t - 10.8) / 2.8)}),
          labels: [['Lớp lót bị rách', inRent(V(.35, -.46, .02)), 'r', 'Intimal tear', 3.3, 6.4], ['Máu chui vào giữa thành mạch', inRent(V(.27, .10, .02)), 'r', 'Intramural haematoma (false lumen)', 5.6], ['Cục máu đông mọc ở đó', inRent(V(-.20, -.27, .08)), 'l', 'Luminal thrombus', 8.6], ['Đường máu bị ép hẹp', inRent(V(-.27, .22, .0)), 'l', 'Narrowed true lumen', 6.8]]},
        {key: 'tieu-nao', seconds: 9.5, rest: 8.8, keys: [[0, {x: .15, y: -.44, z: -.24, az: 150, el: -2, w: .86, h: .84}], [3.6, {x: .10, y: -.24, z: -.42, az: 152, el: -8, w: 1.5, h: 1.3}]], look: {skin: .4, skull: .34, cortex: 1, stem: 1, quiet: .92, focus: 4}, play: t => ({chip: ease(.12 + .88 * clamp((t - .4) / 3.2)), hind: span(t, 3.6, 8.6)}),
          labels: [['Mẩu cục máu trôi lên', this.shard.position, 'l', 'Artery-to-artery embolism', .5, 3.5], ['Tiểu não trái hết máu, chết dần', V(.27, -.30, -.76), 'l', 'Left PICA territory infarction', 4.6], ['Bên này vẫn khoẻ', V(-.27, -.28, -.74), 'r', 'Right cerebellar hemisphere', 5.4]]},
        {key: 'nga-nghieng', seconds: 9, rest: 7.4, keys: [[0, {x: .06, y: -2.2, z: 0, az: 8, el: 2, w: 9.8, h: 9.3}]], look: {skin: .62, trunk: 1, cortex: 1, stem: 1, artery: 0, arms: 1, liftL: 1, liftR: 1, solid: 1, flesh: 1, hind: 1},
          play: t => ({roll: 3.4 * Math.sin(t * 2.2) * span(t, .8, 2) * (1 - .5 * span(t, 4.6, 6.4)) + 12 * span(t, 4.4, 6.8), liftL: 1 - .05 * Math.sin(t * 2.2 + 1) ** 2, liftR: 1 - .05 * Math.sin(t * 2.2) ** 2}),
          labels: [['Đi không vững, ngã về một bên', V(.9, -4.6, .9), 'r', 'Truncal ataxia, ipsilateral lateropulsion', 4.4], ['Miệng không méo', V(-.05, -.74, .90), 'l', 'No facial palsy', 1.6], ['Hai tay vẫn giơ được', this.palm, 'l', 'No arm drift', 2.6], ['Nhìn đôi, chóng mặt', V(.32, -.27, .84), 'r', 'Diplopia, vertigo', 3.4]]},

        // --- Ngủ dậy mới thấy: tắc mạch trong đêm, rồi chụp não xem còn cứu được không ---
        // Máy thật thì bàn trượt qua vòng; ở đây máy quay đứng yên so với bàn nên thấy vòng trượt
        {key: 'ngu-dem', seconds: 11, rest: 8.6, pose: {x: .1, y: -.95, z: .05, az: 60, el: 0, w: 5.6, h: 3.7}, look: {skin: .62, trunk: 1, cortex: 1, stem: 1, front: 4.2, solid: 1, flesh: 1, roll: 90, bed: 1, night: 1},
          play: t => ({embolus: t < 4 ? mix(.17, 1, ease(t / 4)) : 1, pen: .93 * span(t, 4.4, 7.6), core: dying(mix(0, 45, span(t, 6.6, 10.4)))}),
          labels: [['Đang ngủ, không ai hay', V(0, -.3, .98), 'l', 'Onset during sleep, unwitnessed', 1], ['Mạch não bị tắc', stop, 'l', 'M1 occlusion', 4.2], ['Vùng thiếu máu lan dần', at('cortex', 'Hồi góc trái', [1, 0, -.3]), 'r', 'Ischaemic penumbra', 6]]},
        {key: 'chup-nao', seconds: 11.5, rest: 10.4, pose: {x: .1, y: -.35, z: 0, az: 62, el: 0, w: 5.2, h: 3.9}, look: {skin: .62, trunk: 1, cortex: 1, stem: 1, front: 4.2, embolus: 1, pen: .93, solid: 1, flesh: 1, roll: 90, bed: 1, ward: 1},
          play: t => { const scan = mix(-2.7, 2.7, span(t, 1.4, 7.4)); hoop.y = scan; return {scan, core: dying(60)}; },
          labels: [['Máy chụp não', hoop, 'l', 'CT gantry; the table slides through it', 2.2, 7], ['Đen: đã chết', V(.56, .285, .07), 'l', 'Infarct core', 7.4], ['Tím: còn cứu được', at('cortex', 'Hồi góc trái', [1, 0, -.3]), 'r', 'Penumbra: perfusion mismatch', 7.4]]},

        // --- Đã từng đột quỵ: chỗ chết thành sẹo, vùng quanh đó tập làm thay; rồi hai con đường khi ngưng thuốc và khi uống đều ---
        {key: 'prior_stroke', seconds: 12, rest: 11, clear: [.86, -.10], pose: {x: .1, y: .34, z: .02, az: 76, el: 6, w: 1.86, h: 1.80}, origin: ['brain'], own: {scar: .28, healed: 1}, look: {skin: .5, cortex: 1, stem: 1, scar: .28},
          play: t => ({healed: span(t, 1.8, 5.4), relearn: span(t, 6.6, 8.4)}),
          labels: [['Chỗ não đã chết', V(.56, .285, .07), 'l', 'Old infarct', .6, 3.2], ['Giờ là vết sẹo, lõm xuống', V(.50, .285, .07), 'l', 'Chronic infarct: cavitation, gliosis', 4.4], ['Vùng quanh đó tập làm thay', V(.689, .246, -.236), 'r', 'Perilesional reorganisation', 7]]},
        {key: 'lan-nua', seconds: 12.5, rest: 11.6, clear: [1.02, -.16], pose: {x: .1, y: .36, z: -.04, az: 82, el: 9, w: 2.35, h: 2.3}, look: {skin: .5, cortex: 1, stem: 1, scar: .28, healed: 1},
          pair: {w: 1.5, look: t => ({scar: .28, healed: 1, embolus: t < 3.2 ? -1 : mix(.17, 1, ease(span(t, 3.2, 4.6))), front: 4.2 * span(t, 4.6, 5.8), pen: .93 * span(t, 5.2, 7.2), core: span(t, 6.6, 6.9) * dying(mix(60, 520, span(t, 6.6, 10.8)))})},
          labels: [['Đột quỵ lần nữa, ngay cạnh vết cũ', V(.658, .438, -.396), 'l', 'Recurrent infarct', 7.8], ['Chỉ còn vết cũ', V(.50, .285, .07), 'r', 'Old infarct only', 7.8]]},

        // --- Bản đồ não: mỗi vùng một việc, mạch nào tắc thì mất việc ở vùng đó ---
        {key: 'ba-mach', map: 1, seconds: 10.5, rest: 9.6, clear: [1.02, -.16], keys: [[0, {x: .02, y: .24, z: .02, az: 48, el: 6, w: 2.35, h: 2.1}], [8, {x: .06, y: .30, z: -.10, az: 134, el: 24, w: 2.35, h: 2.2}]], look: {skin: .4, stem: 1},
          play: t => ({feed: span(t, .5, 2), ghost: 1 - span(t, 4, 5.6), cortex: mix(.30, 1, span(t, 3.8, 5.6))}),
          labels: [['Động mạch não giữa', at('cortex', 'Hồi trên viền trái', [1, -.2, .4]), 'l', 'Middle cerebral artery territory', 2], ['Động mạch não trước', at('cortex', 'Hồi trán trên trái', [.2, 1, -.2]), 'r', 'Anterior cerebral artery territory', 4.6], ['Động mạch não sau', at('cortex', 'Cực chẩm trái', [.6, .1, -.8]), 'r', 'Posterior cerebral artery territory', 5.8]]},
        {key: 'mat-trong', map: 1, seconds: 7, rest: 6.4, clear: [1.02, -.16], keys: [[0, {x: .06, y: .30, z: -.10, az: 134, el: 24, w: 2.35, h: 2.2}], [3, {x: 0, y: .32, z: -.10, az: 97, el: 9, w: 2.35, h: 2.2}]], look: {skin: .4, stem: 1, cortex: 1, feed: 1, deep: 1},
          play: t => ({apart: span(t, .4, 2.2)}),
          labels: [['Động mạch não trước', at('cortex', 'Hồi đai phải', [.6, .7, .5]), 'l', 'Anterior cerebral artery territory', 2.4], ['Động mạch não sau', at('cortex', 'Rãnh cựa phải', [1, .4, -.4]), 'r', 'Posterior cerebral artery territory', 3.2]]},
        {key: 'ban-do', map: 1, seconds: 11.5, rest: 10.6, many: 6, clear: [1.02, -.16], keys: [[0, {x: .06, y: .30, z: -.02, az: 74, el: 10, w: 2.35, h: 2.2}], [7, {x: .02, y: .28, z: -.10, az: 112, el: 12, w: 2.35, h: 2.2}]], look: {skin: .4, cortex: 1, stem: 1, artery: 0, deep: 1}, play: t => ({jobs: span(t, .3, 7.2)}),
          labels: [['Cử động', at('cortex', 'Hồi trước trung tâm (vỏ vận động), trái', [.4, 1, .1]), 'l', 'Primary motor cortex, precentral gyrus', 1.2], ['Cảm giác', at('cortex', 'Hồi sau trung tâm (vỏ cảm giác), trái', [.6, 1, -.3]), 'r', 'Primary somatosensory cortex, postcentral gyrus', 2.4], ['Nói', at('cortex', 'Hồi trán dưới, phần tam giác (vùng Broca), trái', [1, 0, .3]), 'l', "Broca's area, BA 44/45", 3.6],
            ['Hiểu lời', at('cortex', 'Hồi thái dương trên (có vùng Wernicke), trái', [1, 0, -.9]), 'r', "Wernicke's area, posterior BA 22", 4.8], ['Nhìn', at('cortex', 'Cực chẩm trái', [.4, .2, -1]), 'r', 'Visual cortex: calcarine sulcus, cuneus, lingual gyrus', 6], ['Thăng bằng', V(.40, -.26, -.62), 'r', 'Cerebellum', 7]]},
        {key: 'vung-cu-dong', map: 1, seconds: 9.5, rest: 8.6, clear: [1.02, -.10], pose: {x: .16, y: .44, z: -.02, az: 66, el: 24, w: 1.9, h: 1.8}, look: {skin: .4, cortex: 1, stem: 1, artery: 0, jobs: 1, job: 1}, play: t => ({lost: span(t, 2, 6.4)}),
          labels: [['Mặt và tay phải: yếu', at('cortex', 'Hồi trước trung tâm (vỏ vận động), trái', [1, .5, .1]), 'l', 'Left lateral precentral gyrus (MCA): right faciobrachial weakness', 1.4], ['Chân phải: ít bị hơn', at('cortex', 'Hồi trước trung tâm (vỏ vận động), trái', [-.2, 1, 0]), 'l', 'Leg area of the motor cortex (ACA territory)', 3], ['Mặt và tay phải: tê', at('cortex', 'Hồi sau trung tâm (vỏ cảm giác), trái', [1, .5, -.2]), 'r', 'Left lateral postcentral gyrus (MCA): right faciobrachial sensory loss', 4.6]]},
        {key: 'vung-noi', map: 1, seconds: 9.5, rest: 8.6, clear: [1.02, -.16], pose: {x: .1, y: .30, z: .02, az: 86, el: 2, w: 2.0, h: 1.9}, look: {skin: .4, cortex: 1, stem: 1, artery: 0, jobs: 1, job: 2}, play: t => ({lost: span(t, 2, 6.4)}),
          labels: [['Nói khó', at('cortex', 'Hồi trán dưới, phần tam giác (vùng Broca), trái', [1, 0, .3]), 'l', "Broca's area: non-fluent aphasia", 1.4], ['Nghe mà không hiểu', at('cortex', 'Hồi thái dương trên (có vùng Wernicke), trái', [1, 0, -.9]), 'r', "Wernicke's area: fluent aphasia", 3.4]]},
        {key: 'vung-nhin', map: 1, seconds: 11.5, rest: 10.4, clear: [1.02, -.16], keys: [[0, {x: .04, y: .22, z: -.3, az: 158, el: 8, w: 1.9, h: 1.8}], [5.2, {x: .04, y: .22, z: -.3, az: 158, el: 8, w: 1.9, h: 1.8}], [7.2, {x: -.38, y: .22, z: -.47, az: 158, el: 8, w: 2.1, h: 1.9}]], look: {skin: .4, cortex: 1, stem: 1, artery: 0, jobs: 1, job: 3}, play: t => ({lost: span(t, 1.6, 5), blind: span(t, 6.2, 7.8)}),
          labels: [['Vùng nhìn bên trái đã chết', at('cortex', 'Cực chẩm trái', [.4, .2, -1]), 'l', 'Left occipital infarct, posterior cerebral artery', 3.4], ['Mất nửa bên phải, ở cả hai mắt', V(-.62, .40, -.62), 'r', 'Right homonymous hemianopia', 7.6]]},

        // --- Gọi 115 sớm: bác sĩ kéo cục máu ra, máu về kịp thì vùng tím sống lại ---
        {key: 'lay-cuc-mau', seconds: 12, rest: 6.7, pose: skullbase, clear: [tight.y + .055, tight.y - .058], look: {ghost: 1, cortex: .34, quiet: .72, focus: 2, m1: 1, embolus: 1, front: 4.2}, play: t => ({rescue: clamp((t - .6) / 11), back: 4.6 * span(t, 9.9, 11.9)}),
          labels: [['Cục máu đang bít mạch', stop, 'r', 'M1 occlusion', .8, 3.6], ['Ống thông nhỏ, luồn từ bẹn lên', line(this.m1Track, stopAt - .15), 'l', 'Microcatheter', 1.6, 7.4], ['Lưới thép ôm lấy cục máu', stop, 'r', 'Stent retriever', 5.4, 7.6], ['Máu chảy lại', line(this.m1Track, stopAt + .03), 'r', 'Reperfusion', 10.2]]},
        {key: 'te-bao-ve', seconds: 12.5, rest: 11.2, pose: {...cells, x: VO[0] + .02, z: VO[2] + .28, w: 2.0}, look: within2, play: t => ({...deep2(t), ran: 1.8 * clamp((t - 3.2) / 1.8) ** 2 * .5 + Math.max(0, t - 5), dry: 1 - span(t, 3.2, 5), mute: 1 - span(t, 5.4, 7.6), bead: 1 - span(t, 5, 9), gone: .36}),
          pair: {w: 1.5, look: t => ({...deep2(t), ran: 0, dry: 1, mute: 1, bead: 1, gone: mix(.36, 1.1, span(t, 3.6, 9.8))})},
          labels: [['Đen: đã chết', inBrain(V(-.44, .02, .24)), 'l', 'Neuronal death', 8.4], ['Tín hiệu chạy lại', inBrain(V(-.33, .62, .10)), 'r', 'Signalling restored', 8]]},
        {key: 'song-lai', seconds: 12.5, clear: [1.02, -.16], pose: {x: .1, y: .36, z: -.04, az: 82, el: 9, w: 2.35, h: 2.3}, look: {skin: .5, cortex: 1, stem: 1, front: 4.2, m1: 1},
          play: t => ({embolus: t < 3.4 ? 1 : -1, back: 4.6 * span(t, 3.4, 5.8), pen: .93 * (1 - span(t, 4.8, 9.6)), core: dying(60)}),
          pair: {w: 1.5, look: t => ({embolus: 1, back: 0, pen: .93, core: dying(mix(60, 480, span(t, 3.4, 10.4)))})},
          labels: [['Đen: đã chết', at('cortex', 'Hồi trước trung tâm (vỏ vận động), trái', [1, .3, 0]), 'l', 'Infarct', 8.4], ['Vùng tím đã sống lại', at('cortex', 'Hồi sau trung tâm (vỏ cảm giác), trái', [1, .5, -.5]), 'r', 'Salvaged penumbra', 8.4]]},

        // --- Mạch nhỏ trong não bị vỡ ---
        {key: 'mach-nho', seconds: 7.5, pose: deep, look: {skin: .4, cortex: .42, ghost: 1, stem: .8, deep: .5, quiet: .85, focus: 3, strain: 1, press: .10, rate: 1.25},
          labels: [['Động mạch não giữa trái', at('artery', 'Động mạch não giữa, đoạn M1 trái', [0, -1, .4]), 'r', 'MCA, M1 segment'], ['Nhân bèo: điều khiển vận động', nucleus.clone(), 'r', 'Lentiform nucleus (putamen, globus pallidus)'], ['Mạch nhỏ nằm sâu, chịu áp lực cao', this.leak.clone(), 'l', 'Lenticulostriate arteries']],
          by: {lacunar: {look: {strain: .6}, keep: 2, labels: [['Mạch nhỏ: thành dày, lòng hẹp dần', this.leak.clone(), 'l', 'Lenticulostriate arteriopathy (lipohyalinosis)']]}}},
        // --- Nhìn gần một mạch nhỏ: cơ trơn mục dần, thành rách, máu tràn vào mô não ---
        {key: 'nho-vo', seconds: 10, rest: 9.2, pose: twigged, look: {}, play: t => ({...deep5(t), flown: .15 * t, waste: span(t, 1.4, 4.8), tear: span(t, 5, 5.7), spill: span(t, 5.3, 9.2)}),
          labels: [['Máu tràn vào mô não', inTwig(V(1.30, .10, .10)), 'r', 'Intracerebral haemorrhage', 6.6], ['Cơ trơn mục dần, thành yếu đi', inTwig(V(-.50, -.30, .02)), 'l', 'Smooth muscle loss, hyalinosis', 2.2], ['Mạch nhỏ, gần chỗ chia nhánh', inTwig(V(0, .30, -.10)), 'l', 'Lenticulostriate artery, bifurcation', 1.4, 4.8], ['Tế bào thần kinh', inTwig(V(.93, -.62, .02)), 'r', 'Neuron', 1.4, 5]]},
        {key: 'vo-mach', seconds: 7.5, pose: {...deep, h: 1.3, w: 1.3}, look: {skin: .5, cortex: .5, ghost: 1, stem: .8, deep: .5, quiet: .8, focus: 3, press: .06},
          play: t => ({bleed: span(t, .8, 6), strain: 1 - span(t, .6, 2)}),
          labels: [['Mạch vỡ, máu tràn vào mô não', nucleus.clone().add(V(.1, .07, .08)), 'r', 'Putaminal haemorrhage', 1.6], ['Mạch nhỏ nằm sâu', this.leak.clone().add(V(-.03, .05, 0)), 'l', 'Lenticulostriate arteries']]},
        {key: 'chen-ep', seconds: 9, pose: {x: .06, y: .34, z: 0, az: 24, el: 9, w: 1.72, h: 1.72}, look: {skin: .5, cortex: 1, stem: 1, slab: 1}, clear: [1, -.2],
          play: t => ({bleed: mix(1, 1.5, span(t, .5, 6))}),
          labels: [['Khối máu chèn ép não', V(BLEED[0] + .07, BLEED[1] + .05, CORONAL), 'r', 'Haematoma, mass effect'], ['Yếu nửa người bên phải', V(.042, .345, CORONAL), 'l', 'Internal capsule: hemiparesis'], ['Não bị đẩy lệch', V(-.046, .255, CORONAL), 'l', 'Midline shift', 4.5]]},

        // --- Nhìn gần một mạch nhỏ: thành dày lên, lòng hẹp dần rồi tắc hẳn ---
        {key: 'nho-tac', seconds: 10, rest: 9.4, pose: {...twigged, x: SAU[0] + .10, z: SAU[2] - .04}, look: {}, play: t => ({...deep5(t), flown: 1.05 * (1 - (1 - clamp(t / 7.2)) ** 1.8), waste: span(t, 1.4, 5), thick: span(t, 1.6, 5.4), shut: .60 * span(t, 2, 5.8) + .20 * span(t, 6.2, 7.2), starve: span(t, 7, 9.4)}),
          labels: [['Mạch tắc, vùng phía sau chết dần', inTwig(V(-.62, .66, .02)), 'l', 'Occlusion, lacunar infarct', 7.4], ['Thành dày lên, lòng hẹp dần', inTwig(V(.40, -.62, .02)), 'r', 'Arteriolosclerosis, lipohyalinosis', 2.6], ['Tế bào thần kinh', inTwig(V(.93, -.02, .02)), 'r', 'Neuron', 1.4, 6]]},
        // --- Mạch nhỏ trong não bị tắc: ổ chết nhỏ, nhưng nằm đúng bao trong, nơi mọi sợi vận động chụm lại (Wardlaw 2013) ---
        {key: 'o-khuyet', seconds: 9, clear: [.74, -.06], pose: small, look: {skin: .5, cortex: 1, stem: 1, slab: 1}, play: t => ({nick: span(t, 1.6, 6)}),
          labels: [['Chỗ mạch nhỏ bị tắc', V(...NICK.plug, CORONAL), 'r', 'Occluded lenticulostriate artery', 1.2], ['Ổ não chết, dưới 2\u00a0cm', V(.176, .386, CORONAL), 'r', 'Lacunar infarct', 3], ['Bao trong: đường vận động', V(.142, .235, CORONAL), 'l', 'Internal capsule, posterior limb']]},

        // --- Não trái điều khiển nửa người bên phải: tín hiệu mất thì miệng méo, tay phải rơi xuống ---
        {key: 'yeu-liet', seconds: 11.5, keys: [[0, {x: 0, y: -.32, z: 0, az: 17, el: 3, w: 2.9, h: 3.2}], [4.6, {x: .06, y: -2.4, z: 0, az: 8, el: 2, w: 9.8, h: 9.3}], [7.2, {x: .42, y: -2.4, z: 0, az: 8, el: 2, w: 9.6, h: 9.3}]],
          look: {skin: .62, trunk: 1, cortex: 1, stem: 1, front: 4.2, embolus: 1, pen: .93, core: .55, nerve: 1, arms: 1, liftL: 1},
          play: t => ({artery: .16 * (1 - span(t, .6, 1.6)), cut: 14 * span(t, .8, 5.2) ** 1.7, solid: span(t, 1.8, 3), flesh: mix(.88, 1, span(t, 1.8, 3)), droop: span(t, 2.6, 4), liftR: 1 - ease(span(t, 7, 8.5)) * .97, liftL: 1 - .03 * Math.sin(t * 1.7) ** 2}),
          labels: [['Dây thần kinh bắt chéo ở đây', V(0, -.55, -.2), 'r', 'Pyramidal decussation', 1], ['Miệng méo: khoé phải trễ xuống', V(-.3, -.8, .86), 'l', 'Right central facial palsy', 3.2], ['Tay phải rơi xuống', this.palm, 'l', 'Right arm drift (hemiparesis)', 7.6],
            ['Vỏ vận động trái đã hỏng', at('cortex', 'Hồi trước trung tâm (vỏ vận động), trái', [1, .3, .4]), 'r', 'Left precentral gyrus', 1]],
          by: {prior_stroke: {look: {scar: .28, healed: 1}}, ...Object.fromEntries([['rescue', .2], ['waking', .26]].map(([key, core]) => [key, {look: {core}, keep: 3, labels: [['Vỏ vận động trái đang thiếu máu', at('cortex', 'Hồi trước trung tâm (vỏ vận động), trái', [1, .3, .4]), 'r', 'Left precentral gyrus, ischaemic', 1]]}])),
            lacunar: {look: {pen: 0, core: 0, front: 0, embolus: -1, nick: 1, cortex: .62, ghost: .9, deep: .5, block: .5}, keep: 3, labels: [['Ổ chết nhỏ chặn đường thần kinh', V(...NICK.path[1], CORONAL), 'r', 'Left internal capsule lacunar infarct', 1]]},
            ...Object.fromEntries(['bleeding', 'heavy_drinking'].map(key => [key, {look: {pen: 0, core: 0, front: 0, embolus: -1, bleed: 1.5, cortex: .62, ghost: .9, deep: .5, block: .5}, keep: 3,
            labels: [['Khối máu chặn đường thần kinh', nucleus.clone().add(V(.06, .04, .06)), 'r', 'Haematoma compressing the left internal capsule', 1]]}]))}},

        // --- Thiếu máu não thoáng qua: cục máu nhỏ kẹt lại rồi tự tan, tín hiệu chạy lại từ não xuống, miệng và tay trở lại như cũ. Không để lại vùng đen ---
        {key: 'thoang-qua', seconds: 14.5, rest: 7.6, keys: [[0, {x: 0, y: -.32, z: 0, az: 17, el: 3, w: 2.9, h: 3.2}], [3.8, {x: .06, y: -2.4, z: 0, az: 8, el: 2, w: 9.8, h: 9.3}], [6, {x: .42, y: -2.4, z: 0, az: 8, el: 2, w: 9.6, h: 9.3}]],
          look: {skin: .62, trunk: 1, cortex: 1, stem: 1, front: 4.2, nerve: 1, arms: 1, liftL: 1},
          play: t => ({artery: .16 * (1 - span(t, .6, 1.6)), embolus: t < 8.2 ? 1 : -1, back: 4.6 * span(t, 8.2, 9.4), pen: .93 * span(t, .2, 1.4) * (1 - span(t, 8.8, 10.6)), cut: 14 * span(t, .8, 4.4) ** 1.7, block: 14 * span(t, 9.4, 11.6), solid: span(t, 1.8, 3), flesh: mix(.88, 1, span(t, 1.8, 3)),
            droop: span(t, 2.2, 3.4) * (1 - span(t, 10.2, 11.6)), liftR: 1 - .97 * (ease(span(t, 5.6, 7)) - ease(span(t, 11, 12.8))), liftL: 1 - .03 * Math.sin(t * 1.7) ** 2}),
          labels: [['Miệng méo: khoé phải trễ xuống', V(-.3, -.8, .86), 'l', 'Right central facial palsy', 2.8, 10.4], ['Tay phải rơi xuống', this.palm, 'l', 'Right arm drift (hemiparesis)', 6.2, 11], ['Cục máu tan, máu chảy lại', at('cortex', 'Hồi trước trung tâm (vỏ vận động), trái', [1, .3, .4]), 'r', 'Spontaneous recanalisation', 8.8],
            ['Vỏ vận động trái thiếu máu', at('cortex', 'Hồi trước trung tâm (vỏ vận động), trái', [1, .3, .4]), 'r', 'Left precentral gyrus, ischaemic', 1, 8.4], ['Tay giơ lên lại được', this.palm, 'l', 'Right arm strength restored', 12.2]]},

        // --- Chặn lại: khung hình chia đôi, cùng một chỗ. Trái là khi để yên, phải là khi đã chặn; hai bên bắt đầu giống nhau rồi khác
        // dần. pair.look: diễn biến của nửa trái; like: nửa trái mang thêm dấu vết bệnh của người đó như ở cảnh nào; w: bề ngang nhìn thấy ---
        {key: 'chan-lai', seconds: 12.5, pose: {x: fork.x, y: fork.y + .02, z: fork.z, az: 68, el: 4, w: .36, h: .56}, look: {skull: .2, window: 1, quiet: 1, twin: 1, press: .02}, play: t => ({grow: mix(.4, .45, span(t, 3, 9)), round: span(t, .3, 1.2)}),
          pair: {w: .25, like: 'xo-vua', look: t => ({grow: mix(.4, 1, span(t, 3, 8.6)), round: span(t, .3, 1.2), crack: span(t, 8.7, 9.5), thrombus: span(t, 9.3, 11.6)})},
          labels: [['Mảng xơ vữa lớn dần', full(it => it.core(V(), q.at + .02)), 'l', 'Atheroma, luminal stenosis', 4.6], ['Dễ sinh cục máu đông', this.thrombus.children[1].position.clone(), 'l', 'Thrombus', 9.6],
            ['Mảng xơ vữa chậm lớn', full(it => it.core(V(), q.at + .06)), 'r', 'Atheroma', 4.6]]},
        // Cơ co thì tự gọi thêm cửa ra màng, không cần thêm insulin: tăng khoảng 74% (8 thành 14 cửa) sau 45-60 phút đạp xe, ở cả người đái tháo đường (Kennedy 1999)
        {key: 'dong-mau-it', seconds: 11, rest: 10, pose: {...knotted, w: 2.6}, look: {}, play: t => ({...deep3(t), stuck: .34 * span(t, 3, 7.5), woven: .26 * span(t, 4.4, 9)}),
          pair: {w: 2.5, look: t => ({...deep3(t), stuck: span(t, 3, 7.5), woven: span(t, 4.4, 9.4)})},
          labels: [['Cục máu lớn dần', inKnot(V(-.16, .30, .20)), 'l', 'Growing thrombus', 7], ['Tiểu cầu ít dính vào nhau', inKnot(V(.72, .04, .20)), 'r', 'Less platelet aggregation', 7]]},
        // --- Đau đầu dữ dội đột ngột: túi phình ở chỗ mạch não chia nhánh vỡ ra, máu tràn quanh não (đột quỵ dạng thứ ba) ---
        {key: 'tui-phinh', seconds: 9, rest: 7.8, keys: [[0, {x: 0, y: .16, z: .05, az: 34, el: 2, w: 1.7, h: 1.6}], [4.4, {x: 0, y: .10, z: .26, az: 4, el: 8, w: .36, h: .36}]], look: {skin: .3, ghost: 1, cortex: .34, focus: 5}, play: t => ({quiet: .94 * span(t, 2.6, 4.6), bud: .10 + .90 * span(t, 4.4, 7.4)}),
          labels: [['Vòng mạch ở đáy não', V(-.09, .05, .22), 'l', 'Circle of Willis', 3.4], ['Túi phình ở chỗ chia nhánh', V(.008, .135, .285), 'r', 'Aneurysm, anterior communicating artery', 6]]},
        {key: 'tui-mong', seconds: 13, rest: 11.4, pose: swell, look: {}, play: t => ({...bulge(t), grown: .10 + .90 * span(t, 2.2, 6), thinned: span(t, 7, 10.6)}),
          labels: [['Thành mạch có lớp cơ', inBag(V(-.37, -1.0, .01)), 'l', 'Tunica media', 1.8], ['Thành túi không có lớp cơ', inBag(V(.77, .98, .01)), 'r', 'Aneurysm wall, media absent', 6.4], ['Máu quẩn trong túi', inBag(V(.05, .85, .0)), 'l', 'Recirculating flow', 7.6], ['Chỗ này mỏng nhất', inBag(V(-.33, 1.74, .01)), 'l', 'Daughter sac', 10.2]]},
        {key: 'vo-tui', seconds: 10, rest: 9.2, pose: {...swell, y: PHINH[1] + .70, h: 3.5}, look: {}, play: t => ({...bulge(t + 9), thinned: 1, burst: span(t, 1.6, 2), spilt: clamp((t - 1.7) / 6.6)}),
          labels: [['Túi vỡ', inBag(V(-.35, 1.76, .02)), 'l', 'Rupture', 2], ['Máu phun ra quanh não', inBag(V(-1.02, 1.30, .02)), 'l', 'Subarachnoid haemorrhage', 4.4], ['Vỏ não', inBag(V(1.30, 1.45, .01)), 'r', 'Cerebral cortex', 3.2]]},
        {key: 'mau-quanh-nao', seconds: 9.5, rest: 8.6, keys: [[0, {x: 0, y: .02, z: .1, az: 24, el: -6, w: 1.5, h: 1.4}], [4.2, {x: 0, y: -.04, z: 0, az: 30, el: -7, w: 2.1, h: 2.35}]], look: {skin: .55, cortex: 1, stem: 1, bud: 1}, play: t => ({flood: ease(clamp((t - .4) / 7))}),
          labels: [['Máu tràn khắp quanh não', V(.40, .30, .34), 'r', 'Subarachnoid blood in cisterns and sulci', 4], ['Đau dữ dội ngay lập tức', V(-.12, .74, .30), 'l', 'Thunderclap headache', 2], ['Miệng không méo', V(-.05, -.74, .90), 'l', 'No facial palsy', 5.4]]},

        {key: 'dat-cuon', seconds: 12.5, rest: 10.6, pose: {...swell, w: 2.9}, look: {}, play: t => ({...bulge(t + 9), thinned: 1, spilt: .42, probed: span(t, .8, 3.4) * (1 - span(t, 10.9, 12.3)), packed: span(t, 3.6, 10)}),
          pair: {w: 1.5, look: t => ({...bulge(t + 9), thinned: 1, burst: span(t, 3.4, 3.8), spilt: mix(.42, 1.5, clamp((t - 3.5) / 7))})},
          labels: [['Vỡ lần nữa', inBag(V(-.35, 1.76, .02)), 'l', 'Rebleeding', 4], ['Ống nhỏ luồn trong lòng mạch', inBag(V(.02, -.7, .0)), 'r', 'Microcatheter', 2.4, 10.9], ['Cuộn kim loại lấp kín túi', inBag(V(.30, 1.05, .0)), 'r', 'Coil embolisation', 7]]},
        {key: 'rach-lanh', seconds: 12.5, rest: 11.4, pose: {...rent, w: 2.2}, look: {}, play: t => ({...rend(t), ripped: 1 - .8 * span(t, 7, 11), peeled: mix(1, .30, ease(span(t, 4.4, 11))), knotted: mix(.55, 0, span(t, 3, 6.4))}),
          pair: {w: 1.25, look: t => ({...rend(t), ripped: 1, peeled: 1, knotted: mix(.55, 1, span(t, 3, 6.4)), freed: clamp((t - 7) / 2.8)})},
          labels: [['Cục máu lớn lên, vỡ ra', inRent(V(.02, -.26, .06)), 'l', 'Thrombus, embolism', 5.8], ['Thuốc chặn cục máu đông', inRent(V(.02, -.26, .06)), 'r', 'Antithrombotic therapy', 4], ['Máu tụ tan dần', inRent(V(.30, .12, .02)), 'r', 'Haematoma resorption', 8.2]]},
        {key: 'gan-mo', seconds: 10.5, rest: 9.2, pose: gan, look: {trunk: 1, artery: 0}, play: t => ({...enter(t), grip: mix(5, 14, span(t, 3, 5.4)) / 14, load: mix(1, .61, span(t, 4.4, 8.4))}),
          pair: {w: .30, look: t => ({...enter(t), grip: 5 / 14, load: 1})},
          get labels() { return [['Ít tay bắt, mỡ xấu còn nhiều', onGan(V(-.02, .13, -.05)), 'l', 'LDL receptors before treatment', 3], ['Có thuốc: tay bắt nhiều gần gấp 3, mỡ xấu giảm 4 phần 10', pit(2), 'r', 'Statin: hepatic LDL-receptor binding +180%, LDL-C −39%', 4.4]]; }},
        {key: 'co-chay', seconds: 10, rest: 8.6, pose: cell, look: {trunk: 1, artery: 0, fibre: 1, sweet: .8}, play: t => ({...dive(t), squeeze: span(t, 3, 4.2), gate: t < 3.8 ? REST_DOORS : 14 / 24, sweet: mix(.8, .36, span(t, 4.4, 8.4)), insulin: .3}),
          pair: {w: .29, look: t => ({...dive(t), sweet: mix(.8, 1, span(t, 4.4, 8.4)), insulin: .3})},
          get labels() { const it = tissue(); return [['Cơ nghỉ: ít cửa, đường ở lại trong máu', onArm(V(-.012, .075, .022)), 'l', 'Resting muscle', 3], ['Cơ co: thêm cửa ra, đường vào cơ', onArm(it.door(4)), 'r', 'Contraction-stimulated GLUT4 translocation', 4.4]]; }},
        {key: 'tim-khoe', seconds: 12.5, pose: {x: .47, y: -3.24, z: .30, az: 30, el: 26, w: 1.05, h: 1.12}, look: {skin: .3, flesh: 0, trunk: 1, heart: 1, heartGhost: .84, slice: 1, dead: 1, artery: 1, quiet: 1, focus: 1}, trails: [['swirl', 'blood', .2, 1.4], ['heart', 'blood', 2.6, 5]],          // chỗ đã chết vẫn không bóp, máu vẫn quẩn; uống thuốc thì khác ở chỗ không đông lại
          pair: {w: .72, look: t => ({pool: span(t, 3.4, 9)}), trails: [['swirl', 'blood', .2, 1.4]]},
          get labels() { const it = within(); return [['Máu dễ đông thành cục', it.heartClot.position.clone(), 'l', 'Left ventricular thrombus', 5.6], ['Máu không đông lại', it.eddy[0].clone(), 'r', 'Left ventricle', 3.4]]; }},
        {key: 'noi-yen', seconds: 12.5, pose: {...skullbase, w: .30, h: .30}, look: {ghost: 1, cortex: .34, quiet: .72, focus: 2, m1: 1, narrowed: .8},
          pair: {w: .22, look: t => ({embolus: 1, clotted: span(t, 5, 8.4), front: 4.2 * span(t, 8.6, 11.8)})},          // thuốc không làm mất mảng xơ vữa: hai bên hẹp như nhau, chỉ khác là máu không đông lại
          labels: [['Máu đông lại, tắc mạch', stop, 'l', 'In situ thrombosis', 7.4], ['Còn hẹp, nhưng máu vẫn qua', line(this.m1Track, stopAt + .02), 'r', 'Patent stenotic M1', 3.4]]},
        {key: 'chong-dong', seconds: 11, rest: 10, pose: {...nooked, w: 2.6}, look: {}, play: t => ({...deep4(t), drift: slowing(t) + .06 * Math.max(0, t - 3.8), piled: span(t, 2, 4.4), woven: .12 * span(t, 4.4, 9)}),
          pair: {w: 2.5, look: t => ({...deep4(t), piled: span(t, 2, 4.4), woven: span(t, 4.4, 9)})},          // thuốc không làm hồng cầu hết dính nhau (Fatkin 1997), chỉ làm sợi tơ khó dệt
          labels: [['Lưới dệt kín, máu đông lại', inNook(V(-.40, -.30, .20)), 'l', 'Fibrin-rich thrombus', 7], ['Sợi tơ khó dệt, máu vẫn lỏng', inNook(V(-.20, .30, .10)), 'r', 'Less thrombin, less fibrin', 7]]},
        {key: 'nhi-yen', seconds: 12.5, pose: {...atrial, x: .435, y: -2.86, z: .255}, look: {...inAtrium}, trails: FLOW,
          pair: {w: .58, look: t => ({pocket: span(t, 3.4, 9)}), trails: FLOW},          // thuốc chống đông không làm tim hết rung: hai bên vẫn rung, máu vẫn quẩn, chỉ khác là không đông lại
          labels: [['Máu đọng, đông thành cục', this.pocketClot.position.clone(), 'l', 'LAA thrombus', 5.6], ['Tim vẫn rung, máu không đông lại', V(.455, -2.690, .235), 'r', 'Anticoagulated, no thrombus', 3.4]]},
        {key: 'mach-yen', seconds: 12.5, pose: deep, look: {skin: .4, cortex: .42, ghost: 1, stem: .8, deep: .5, quiet: .85, focus: 3, press: .015},
          pair: {w: .56, look: t => ({strain: span(t, 1.6, 3.6), press: .10, bleed: .62 * span(t, 8, 11.4)})},
          labels: [['Áp lực cao, dễ vỡ', this.leak.clone(), 'l', 'Lenticulostriate arteries', 3.4], ['Áp lực giảm, được nghỉ', this.leak.clone(), 'r', 'Lenticulostriate arteries', 3.4]],
          by: {lacunar: {pose: small, look: {skin: .5, cortex: 1, ghost: 0, stem: 1, deep: 0, quiet: 0, focus: 1, slab: 1}, pair: {w: .56, look: t => ({nick: span(t, 4.6, 9.6)})}, keep: 0,
            labels: [['Mạch nhỏ tắc, một ổ não chết', V(...NICK.path[1], CORONAL), 'l', 'Lacunar infarct', 6], ['Mạch nhỏ còn thông', V(...NICK.plug, CORONAL), 'r', 'Patent lenticulostriate artery', 3.4]]}}},
        {key: 'kham-pha', seconds: 1e9, pose: {...whole}, look: body(), labels: [], free: true},
      ];
      return Object.fromEntries(steps.map(step => [step.key, step]));
    },

    // Dấu vết bệnh trên cơ quan của một người. items: [{key, organ, text}, ...] mạnh trước yếu sau.
    marks(items) {
      const all = {};
      for (const {own = {}} of items.map(({key}) => this.steps[key] || {})) for (const name of MARKS) if (own[name]) all[name] = Math.max(all[name] || 0, own[name]);
      return all;
    },
    // Toàn thân của người đó: cơ quan có bệnh sáng lên và mang dấu vết của bệnh. glow: sáng tới đâu, nhìn càng xa càng phải sáng.
    whole(items, glow) {
      const marks = this.marks(items), lit = items.map(({organ}) => organ), look = body(lit.map(organ => organ === 'belly' || organ === 'artery' ? 'none' : organ),
        {...marks, ...lungs(marks), ...(lit.includes('heart') && lit.includes('lung') ? {lungDim: .5} : {})});          // phổi mờ bớt để thấy tim phía sau
      for (const name of Object.keys(look)) if (/Hot$/.test(name)) look[name] *= glow;
      return look;
    },

    // Phim gộp cho người có nhiều bệnh: đi qua từng cơ quan của họ, rồi thấy mọi thứ gặp nhau ở động mạch cổ. Cảnh nào cơ thể cũng
    // mang đủ dấu vết của các bệnh đó.
    together(items) {
      const {steps} = this, marks = this.marks(items), mine = items.map(({key}) => steps[key]).filter(step => step && step.origin), most = {}, neck = steps['xo-vua'];
      const inside = items.map(({key}) => neck.by[key]).filter(Boolean), kinds = [...new Set(inside.flatMap(it => it.agents))].slice(0, 4), legend = kinds.map(kind => NAMED[kind]).join(', ');
      for (const {look} of inside) for (const [name, value] of Object.entries(look)) most[name] = Math.max(most[name] || 0, value);
      const flows = new Map(mine.flatMap(step => step.trails || [['heart', 'blood']]).filter(([route]) => !/^(air|stress)/.test(route)).map(([route, kind]) => [`${route}:${kind}`, [route, kind, .3, 6]]));
      const wall = steps['trong-thanh'], late = t => t && (t < 2 ? t : 2 + (t - 2) / 1.25);          // cảnh trong thành mạch, chạy nhanh hơn một chút vì phim gộp đã dài
      this.mix = {
        'trong-thanh': {key: 'trong-thanh', seconds: 10.8, rest: 9.7, pose: wall.pose, look: {...wall.look, press: most.press ? .14 : .02}, agents: kinds.filter(kind => kind !== 'fat'), play: t => wall.play(t < 2 ? t : 2 + (t - 2) * 1.25),
          get labels() { return wall.labels.map(([text, spot, side, pro, from, to]) => [text, spot, side, pro, late(from), late(to)]); }},
        ...Object.fromEntries(mine.map(step => [step.key, {...step, seconds: 5.6, keys: undefined, pose: step.near || (step.keys ? step.keys[0][1] : step.pose), look: {...step.look, ...marks, ...lungs(marks, step.key)}, labels: step.labels.filter(([, , , , from = 0]) => from < 3)}])),
        ...(marks.scar ? Object.fromEntries(['thieu-mau', 'yeu-liet'].map(key => [key, {...steps[key], look: {...steps[key].look, scar: marks.scar, healed: 1}}])) : {}),          // vết đột quỵ cũ đi theo tới cuối phim
        'hop-luu': {...steps['hop-luu'], look: {...this.whole(items, 1.6), press: .07}, trails: [...flows.values()], labels: [...steps['hop-luu'].labels, ...this.signs(items.filter(({organ}) => organ !== 'brain'), .5, 3.2)]},
        'xo-vua': {...neck, seconds: 7.4, look: {...neck.look, ...most, dose: .95}, agents: kinds.length ? kinds : ['fat'], labels: [...(legend ? [[legend[0].toUpperCase() + legend.slice(1), this.lumen, 'l', '']] : []), ...neck.labels]},
      };
    },

    // Cảnh của một bệnh: phần chung, cộng phần riêng của bệnh đó.
    stepOf(key, disease) {
      if (disease === 'together' && this.mix && this.mix[key]) return this.mix[key];
      const step = this.steps[key], own = step.by && step.by[disease];
      return own ? {...step, ...own, look: {...step.look, ...own.look}, labels: [...(own.labels || []), ...step.labels.slice(0, own.keep)]} : step;          // keep: giữ mấy nhãn chung
    },

    // Dụng cụ lấy huyết khối: ống thông nhỏ luồn qua cục máu, lưới thép nở ra ôm lấy cục máu, rồi cả hai được kéo ngược về. Cỡ như thật: ống ngoài 0,8 mm, lưới dài
    // 20 mm và nở bằng lòng mạch. Mỗi thanh lưới là một que nhỏ, đặt lại theo từng khung hình.
    snare() {
      const {T, middle} = this, RODS = 12, STEPS = 26, PIPE = 48, LONG = .20, group = new T.Group(), V = () => new T.Vector3(), stick = sides => new T.LatheGeometry([new T.Vector2(1, -.5), new T.Vector2(1, .5)], sides);
      const shiny = new T.MeshPhysicalMaterial({color: '#dfe6ea', metalness: .8, roughness: .28}), soft = new T.MeshPhysicalMaterial({color: '#eef3f4', roughness: .38, clearcoat: .7});
      const net = new T.InstancedMesh(stick(6), shiny, RODS * STEPS + PIPE), pipe = new T.InstancedMesh(stick(16), soft, PIPE);
      const a = V(), b = V(), way = V(), size = V(), up = new T.Vector3(0, 1, 0), m = new T.Matrix4(), q = new T.Quaternion();
      const lay = (mesh, i, thick, s, to, spot) => {          // một que từ s tới to; que nào ra khỏi đoạn mạch đang mở, hay còn nằm trong ống, thì cất đi
        const on = thick && Math.min(s, to) > middle.from + .003; if (on) { spot(a, s); spot(b, to); way.subVectors(b, a); }
        const long = on ? way.length() : 0; if (long) m.compose(a.add(b).multiplyScalar(.5), q.setFromUnitVectors(up, way.divideScalar(long)), size.set(thick, long * 1.06, thick)); else m.makeScale(0, 0, 0);
        mesh.setMatrixAt(i, m);
      };
      const axis = (at, s) => middle.inside(at, s, 0, 0);
      group.step = (tip, sheath, open, bare) => {          // bare: lưới đã bắt đầu lộ ra khỏi ống
        const back = tip - LONG;
        for (let k = 0; k < RODS; k += 1) for (let j = 0; j < STEPS; j += 1) {
          const s = tip - LONG * j / STEPS, to = tip - LONG * (j + 1) / STEPS, turn = k % 2 ? 1 : -1, base = Math.floor(k / 2) / (RODS / 2) * TAU;
          lay(net, k * STEPS + j, bare && to > sheath ? .00085 : 0, s, to, (at, x) => middle.inside(at, x, base + turn * (tip - x) / LONG * TAU * .72, mix(.2, .97, open) * mix(.12, 1, span(x - back, 0, .034))));
        }
        for (let j = 0; j < PIPE; j += 1) {
          const cut = (from, to) => [mix(from, to, j / PIPE), mix(from, to, (j + 1) / PIPE)];
          lay(net, RODS * STEPS + j, bare && sheath < back ? .0014 : 0, ...cut(sheath, back + .004), axis); lay(pipe, j, sheath > middle.from + .004 ? .0040 : 0, ...cut(middle.from + .004, sheath), axis);
        }
        net.instanceMatrix.needsUpdate = pipe.instanceMatrix.needsUpdate = true;
      };
      for (const mesh of [net, pipe]) { mesh.frustumCulled = false; mesh.renderOrder = 3; group.add(mesh); }
      return group;
    },

    // Sợi cơ và mao mạch phóng to 1.000 lần, đặt trong bắp tay trái.
    muscle() { this.tissue = new Muscle(this.T); this.tissue.group.position.set(...ARM); return this.tissue.group; },

    fatCells() { this.adipose = new Fat(this.T); this.adipose.group.position.set(...BUNG); return this.adipose.group; },
    isletUp() { this.islet = new Islet(this.T); this.islet.group.position.set(...TUY); return this.islet.group; },
    // Túi phình nhỏ trên động mạch thông trước, chỗ hay vỡ nhất (Morita 2012): cổ túi dính vào mạch, đáy túi hướng ra trước và lên trên, có một múi nhỏ
    berry() {
      const {T} = this, g = new T.SphereGeometry(1, 48, 36), p = g.attributes.position; for (let i = 0; i < p.count; i += 1) { const u = [p.getX(i), p.getY(i), p.getZ(i)], neck = 1 - .52 * span(-u[1], .30, 1), lump = .22 * Math.exp(-((u[0] + .45) ** 2 + (u[1] - .80) ** 2 + (u[2] - .30) ** 2) / .16), k = 1 + lump + .03 * Math.sin(u[0] * 5 + 1) * Math.sin(u[1] * 6) * Math.cos(u[2] * 5); p.setXYZ(i, u[0] * neck * k, u[1] * 1.12 * k + 1, u[2] * neck * k); }
      g.scale(.034, .034, .034); g.computeVertexNormals();
      const mesh = new T.Mesh(g, tinted(T, {roughness: .30, clearcoat: .8}, {}, {}, 'diffuseColor.rgb = mix(mix(vec3(.66, .05, .04), vec3(.40, .02, .03), smoothstep(.02, .075, v_at.y)), vec3(.86, .30, .24), .20 * smoothstep(.2, .7, grain(v_at * 120.)));')); mesh.position.set(0, .098, .234); mesh.rotation.set(.62, 0, .12); return mesh;
    },
    bedUp() { this.bed = new Bed(this.T, this.u); return this.bed.group; },
    sacUp() { this.pouch = new Pouch(this.T); this.pouch.group.position.set(...PHINH); this.pouch.group.rotation.y = AHEAD; return this.pouch.group; },
    rentUp() { this.torn = new Tear(this.T); this.torn.group.position.set(...GAY); this.torn.group.rotation.y = ASTERN; return this.torn.group; },
    crownUp() { this.crown = new Coronary(this.T); this.crown.group.position.set(...VANH); this.crown.group.rotation.y = ALONG; return this.crown.group; },
    twigUp() { this.twig = new Perforator(this.T); this.twig.group.position.set(...SAU); this.twig.group.rotation.y = ASIDE; return this.twig.group; },
    poolUp() { this.pool = new StillBlood(this.T); this.pool.group.position.set(...NHI); this.pool.group.rotation.y = TOWARD; return this.pool.group; },
    clotUp() { this.lump = new Thrombus(this.T); this.lump.group.position.set(...KET); this.lump.group.rotation.y = TURNED; return this.lump.group; },
    nerveCells() { this.neurons = new Neurons(this.T, this.u.uTime); this.neurons.group.position.set(...VO); this.neurons.group.rotation.y = FACING; return this.neurons.group; },
    kidneyFilter() { this.tuft = new Glomerulus(this.T, this.u.uTime); this.tuft.group.position.set(...LOC); this.tuft.group.rotation.z = LEANING; return this.tuft.group; },
    lungSacs() { this.alveoli = new Alveoli(this.T, {uNet: this.u.uNet, uTime: this.u.uTime}); this.alveoli.group.position.set(...TUI); return this.alveoli.group; },
    liverCell() { this.hepato = new Hepatocyte(this.T); this.hepato.group.position.set(...GAN); return this.hepato.group; },
    smallArtery() { this.arteriole = new Arteriole(this.T); this.arteriole.group.position.set(...ARM); return this.arteriole.group; },

    // Thành động mạch cảnh phóng to 500 lần, đặt đúng chỗ và đúng hướng nơi mảng xơ vữa sẽ mọc: x theo dòng máu lên não, y vào lòng mạch.
    wallUp() {
      const {T, carotid, neck: {curve}} = this, it = this.wall = new Wall(T, this.u.uCloud), {at} = carotid.plaque, s = at / curve.getLength(), flow = curve.getTangentAt(s), root = new T.Vector3();
      carotid.grow = 1; carotid.core(root, at); carotid.grow = this.grown || 0; const lumen = curve.getPointAt(s).sub(root); lumen.addScaledVector(flow, -lumen.dot(flow)).normalize();
      it.group.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(flow, lumen, flow.clone().cross(lumen))); it.group.position.copy(root); return it.group;
    },

    // Tim trái bổ dọc: chỉ rung nhĩ và nhồi máu cơ tim mới cần. Trả về tâm thất trái; tâm nhĩ trái, nửa đối diện, cơ nhú và van hai lá dựng kèm.
    openHeart() {
      this.atrium = this.chamber(this.bareHeart); const room = this.ventricle();
      for (const part of [this.atrium, this.beyond, this.pillars, this.mitral.mesh]) { part.visible = false; this.scene.add(part); }
      return room;
    },

    // Mỗi mặt cắt dựng mất 0,2 giây, điện thoại rẻ thì hơn nửa giây. Dựng sẵn những mặt mà các câu chuyện này cần, từng mặt một, lúc người xem
    // còn đang đọc: đợi tới khi họ bấm mới dựng thì hình khựng lại.
    ready(stories) {
      const jobs = new Map([...stories.flatMap(key => CUTS[key] || []), ...(stories.length > 1 ? [LAYERS] : []), ['slab', 'brainSlice'], MATTER, KNOT, ['retriever', 'snare']]), later = run => root.requestIdleCallback ? root.requestIdleCallback(run, {timeout: 2000}) : setTimeout(run, 400);
      let rest = null;          // rồi tới những thứ đã dựng nhưng chưa hiện: dịch mã bóng của từng thứ, để tới cảnh có nó thì hình không khựng
      const next = () => {
        const [job] = jobs; if (job) { jobs.delete(job[0]); this.translate([this.opened(...job)]); return later(next); }
        if (!rest) { const known = new Set(); rest = []; this.scene.traverse(({isMesh, material}) => isMesh && !known.has(material) && known.add(material)); this.scene.traverse(it => { if (it.isMesh && known.delete(it.material)) rest.push(it); }); }
        if (rest.length) { this.translate(rest.splice(0, 2)); later(next); }
      };
      later(next);
    },

    // Nhờ card đồ hoạ dịch mã bóng của những vật này mà không đứng chờ nó.
    translate(list) { return this.renderer.compileAsync({traverse: run => list.forEach(it => it.traverse(run)), traverseVisible() {}}, this.camera, this.scene); },

    // Trước khung hình đầu tiên: đợi mã bóng của những gì sẽ thấy, nhưng không quá ba giây. Trong lúc đó trang vẫn cuộn được, ảnh bìa vẫn còn.
    warm() { const seen = []; this.advance(0); this.scene.traverseVisible(it => { if (it.isMesh) seen.push(it); }); return Promise.race([this.translate(seen.map(it => ({traverse: run => run(it)}))), new Promise(done => setTimeout(done, 3000))]); },

    opened(name, make) { if (!this[name]) { this[name] = this[make](); this[name].visible = false; this.scene.add(this[name]); } return this[name]; },

    // Mở một cảnh. people: cơ quan cần sáng lên ở cảnh cả cơ thể, kèm chữ của nó.
    go(key, disease = null, now = false) {
      this.step = this.stepOf(key, disease); if (this.step.map) this.chart();
      this.disease = disease;
      const near = Math.exp(this.user.zoom), pose = this.poseAt(0);
      this.from = {...this.state};
      this.fromPose = {...this.pose, az: this.pose.az + this.user.az + (this.swayed || 0), el: this.pose.el + this.user.el, w: this.pose.w * near, h: this.pose.h * near};
      while (this.fromPose.az - pose.az > 180) this.fromPose.az -= 360;
      while (this.fromPose.az - pose.az < -180) this.fromPose.az += 360;
      this.user = {az: 0, el: 0, zoom: 0};
      this.entered = this.time; this.minutes = null; this.touched = false; this.onPick = null;
      this.jump = now || still.matches || this.calm;
      for (const kind of this.step.agents || []) this.agent(kind);
      const {pair} = this.step, like = pair && pair.like ? this.stepOf(pair.like, disease) : null;
      this.left = pair ? {trails: [], ...pair, base: {...this.step.look, ...(like ? like.look : {})}, agents: like && like.agents || [], state: {...REST}} : null;
      if (like) { this.mirror(); for (const kind of this.left.agents) this.agent(kind, this.second); }
      for (const [route, kind] of [...this.step.trails || [], ...pair && pair.trails || []]) this.trail(route, kind);
      this.setLabels(this.step.labels);
      this.host.dataset.step = key;
      this.dirty = true;
    },

    // Tên bệnh đặt cạnh cơ quan của nó, gom theo cơ quan. items: [{organ, text}, ...]
    signs(items, ...when) {
      const place = {brain: 'l', heart: 'r', lung: 'r', liver: 'l', pancreas: 'r', kidney: 'r', adrenal: 'r', belly: 'l', artery: 'l'}, by = new Map();
      for (const {organ, text} of items) by.set(organ, [...(by.get(organ) || []), text]);
      return [...by].map(([organ, texts]) => [texts.join(', '), this.anchor[organ], place[organ], '', ...when]);
    },

    // Cả cơ thể của một người: cơ quan có bệnh sáng lên, ghi tên bệnh ngay cạnh.
    overview(items) {
      const step = this.steps['co-the'], known = step.plain || (step.plain = {look: step.look, labels: step.labels});
      step.look = items.length ? this.whole(items, 2) : known.look;
      step.labels = items.length ? this.signs(items) : known.labels;
      this.go('co-the');
    },

    // Hỏi "ở đâu": bốn nhãn trên cơ thể (names: đầu, cổ, tim, bụng) là bốn chỗ bấm được; bấm lên thân người thì tính cho chỗ gần nhất. pick(n): chỗ thứ n được bấm.
    ask(names, pick) {
      this.overview([]);
      this.setLabels(names.map((text, n) => [text, [this.anchor.brain, this.anchor.artery, this.anchor.heart, this.anchor.belly][n], n % 2 ? 'r' : 'l', '', 0]), 9);
      this.labels.forEach(({el}, n) => { el.dataset.pick = n; });
      this.onPick = pick;
    },

    // Khoác lớp da theo giới tính và BMI của người đang xem; không biết thì giữ vóc trung bình.
    wear(who = null) {
      const g = this.skin.geometry, spots = g.getAttribute('position'), bend = who ? figure(who) : null;
      this.bare = this.bare || {skin: Float32Array.from(spots.array), belly: this.anchor.belly.clone()};
      const {skin, belly} = this.bare;
      for (let i = 0; i < skin.length; i += 3) spots.array.set(bend ? bend(skin[i], skin[i + 1], skin[i + 2]) : skin.subarray(i, i + 3), i);
      this.anchor.belly.set(...(bend ? bend(belly.x, belly.y, belly.z) : belly.toArray()));
      spots.needsUpdate = true; g.computeVertexNormals();
      this.nerves.wear(bend);
      const plain = limbs(this.T);
      for (const joint of ['uShoulder', 'uElbow']) { const v = plain[joint].value; this.lift[joint].value.set(...(bend ? bend(v.x, v.y, v.z) : v.toArray())); }
      this.hand.set(...(bend ? bend(...HAND) : HAND)); this.dirty = true;
    },

    secondsOf(key, disease) {          // hỏi mỗi khung hình, nên không đụng tới nhãn: có nhãn phải dựng cả mặt cắt mới biết đặt đâu
      const step = disease === 'together' && this.mix && this.mix[key] || this.steps[key], own = step.by && step.by[disease]; return own && own.seconds || step.seconds;
    },
    trail(route, kind) {
      const key = `${route}:${kind}`;
      if (!this.trails.has(key)) {
        const trail = route === 'swirl' || route === 'pocket' ? new Swirl(this.T, ...route === 'pocket' ? this.pocketEddy : (this.opened(...HEARTCUT), this.eddy)) : new Trail(this.T, this.routes[route], kind, this.u.uCloud, route.startsWith('air') ? {air: true} : route.startsWith('fill') ? {thin: 46} : {beds: this.beds});
        trail.alpha = 0; this.trails.set(key, trail); this.scene.add(trail.group);
      }
      return this.trails.get(key);
    },
    agent(kind, {vessel, agents} = {vessel: this.carotid, agents: this.agents}) {
      if (!agents.has(kind)) { const made = new Agents(this.T, vessel, kind); agents.set(kind, made); this.scene.add(made.mesh); }
    },
    // Mạch cổ thứ hai, y hệt mạch thứ nhất, cho nửa bên trái: mỗi mạch giữ mảng xơ vữa của mình, khỏi phải nặn lại lưới hai lần mỗi khung.
    mirror() {
      if (this.second) return;
      const vessel = new OpenVessel(this.T, {...this.neckLike, plaque: {...this.carotid.plaque}}), cells = new Cells(this.T, vessel, 210, .0062, 7);
      this.scene.add(vessel.group, vessel.round, cells.mesh);
      this.second = {vessel, cells, agents: new Map()};
    },

    // Góc nhìn của cảnh sau t giây: đứng yên ở mỗi khung rồi lướt sang khung kế tiếp trong 2,6 giây.
    poseAt(t) {
      const {keys, pose} = this.step;
      if (!keys) return {...pose};
      const now = {...keys[0][1]};
      for (const [start, next] of keys.slice(1)) { const k = ease((t - start) / 2.6); for (const key of Object.keys(now)) now[key] = key === 'w' || key === 'h' ? Math.exp(mix(Math.log(now[key]), Math.log(next[key]), k)) : mix(now[key], next[key], k); }
      return now;
    },

    // Trạng thái muốn có của cảnh hiện tại sau t giây.
    wanted(t) {
      return {...dressed(this.step.look), ...(this.layers && this.step.free ? this.layers : {}), ...(this.step.play ? this.step.play(t) : {})};
    },

    // rest: cảnh nào kết thúc khi vật chính đã đi khuất thì khung đứng yên dừng ở giây này.
    seconds() { return this.jump ? this.step.rest || 1e3 : this.time - this.entered; },

    advance(dt) {
      if (this.paused) dt = 0;
      this.time += dt;
      const t = this.seconds(), k = this.jump ? 1 : ease(t / 1.7), want = this.wanted(t), {state, from} = this;
      for (const key of Object.keys(REST)) state[key] = EXACT.has(key) || k >= 1 ? want[key] : mix(from[key], want[key], k);
      const to = this.poseAt(t), {left} = this;
      this.split = left ? span(t, 1.8, 3) : 0;
      if (left) {
        const bad = {...dressed(left.base), ...left.look(t)};
        for (const key of Object.keys(REST)) left.state[key] = EXACT.has(key) || k >= 1 ? bad[key] : mix(from[key], bad[key], k);
        to.w = mix(to.w, left.w, this.split);
      }
      if (this.step.follow && !this.jump) {          // máy quay bám theo mẩu máu đông
        const {at, h, az, part = 1} = this.step.follow(t);
        to.x = mix(to.x, at.x, part); to.y = mix(to.y, at.y, part); to.z = mix(to.z, at.z, part); to.w = mix(to.w, h * .9, part); to.h = mix(to.h, h, part); to.az = mix(to.az, az, part);
      }
      for (const key of Object.keys(to)) this.pose[key] = key === 'w' || key === 'h' ? Math.exp(mix(Math.log(this.fromPose[key]), Math.log(to[key]), k)) : mix(this.fromPose[key], to[key], k);
      this.swayed = this.jump || this.touched ? this.swayed || 0 : 4 * Math.sin(t * .45) * ease(t / 3);      // đung đưa rất nhẹ để thấy chiều sâu
      if (left) this.apply(dt, 0);
      this.apply(dt, 1);
    },

    // side: 0 là nửa trái của khung chia đôi, 1 là nửa phải hoặc cả khung.
    apply(dt, side) {
      const {u, T, left} = this, s = side ? this.state : left.state, flowing = dt > 0 && !still.matches && !this.calm && !this.paused;
      if (flowing && side) { u.uTime.value += dt; this.beat += dt * s.rate * mix(1, uneven(Math.floor(this.beat)), s.uneven); this.air += dt * (s.swollen > .8 ? .36 : .24); }
      const breath = (.5 - .5 * Math.cos(this.air * Math.PI * 2)) * s.breath, whole = clamp(s.trunk);
      u.uBeat.value = this.beat; u.uBreath.value = breath; u.uPress.value = s.press; u.uHarm.value = s.harm; u.uHard.value = s.hard; u.uAged.value = s.aged; u.uSupple.value = s.supple; u.uWhole.value = whole; u.uStrain.value = s.strain;
      u.uArtery.value = s.artery; u.uFront.value = s.front; u.uBack.value = s.back; u.uPen.value = s.pen; u.uCore.value = s.core; u.uScar.value = s.scar; u.uHealed.value = s.healed; u.uRelearn.value = s.relearn; u.uGhost.value = s.ghost; u.uCortex.value = s.cortex; u.uBrainHot.value = s.brainHot;
      u.uHeart.value = s.heart; u.uHeartGhost.value = s.heartGhost; u.uHeartHot.value = s.heartHot; u.uForce.value = s.force; u.uDead.value = s.dead; u.uCoronary.value = s.coronary; u.uDeep.value = s.deep;
      u.uQuiver.value = s.quiver; u.uShell.value = s.atrium; u.uSlice.value = s.slice; const open = Math.max(s.atrium, s.slice); if (open > .012) this.opened(...HEARTCUT);
      if (this.sliced) { this.atrium.visible = this.beyond.visible = s.atrium > .012; this.sliced.visible = s.slice > .012; u.uPlane.value.copy((s.atrium > s.slice ? this.atrium : this.sliced).userData.plane); this.mitral.mesh.visible = this.pillars.visible = open > .012; this.pillars.material.opacity = open; }
      if (open > .012) { const p = this.beat % 1; const wide = ease(span(p, .4, .52)) * (1 - ease(span(p, .92, 1))) * (1 - .4 * ease(span(p, .56, .74))), pull = (p < .4 ? Math.sin(Math.PI * p / .4) ** 1.4 : 0) * s.force; this.mitral.turn(wide, spot => this.beatOf(spot, pull), u.uPlane.value); this.mitral.skin.opacity = open; if (flowing && side) this.fill += dt * wide * 2.2; }
      u.uQuiet.value = s.quiet; u.uFocus.value = s.focus; u.uFace.value = s.face; u.uFork.value.w = .5 * s.twin;
      const show = (mesh, value) => { mesh.visible = value > .012; };
      show(this.cortex, s.cortex); show(this.stem, s.cortex * s.stem); show(this.heart, s.heart); show(this.deep, s.deep); show(this.artery, s.artery);
      this.midline.visible = s.apart > .02; this.deep.scale.x = s.apart > .02 ? -1 : 1; this.striate.visible = (s.deep > .3 && s.apart < .02) || (s.ghost > .5 && s.cortex > .2 && s.focus < 5); this.deep.material.depthWrite = s.deep > .9; this.artery.material.depthWrite = s.artery > .5;
      this.organ.vein.uAway.value = this.organ.belly.uAway.value = s.kidneyDim;
      for (const name of ORGANS) {
        const own = this.organ[name];
        show(this[name], s[name]); own.uShow.value = s[name]; own.uDim.value = s[name + 'Dim']; own.uHot.value = s[name + 'Hot'];
        this[name].material.depthWrite = name !== 'lung' && s[name + 'Dim'] < .5 && s[name] > .5;
      }
      this.lungVeil.visible = Math.max(s.tar, s.swollen) > .5 && s.lungDim < .5;
      this.organ.lung.uTar.value = this.organ.airway.uTar.value = s.tar; this.organ.lung.uSwollen.value = this.organ.airway.uSwollen.value = s.swollen;
      if (s.slab > .012) this.opened('slab', 'brainSlice');
      if (this.slab) show(this.slab, s.slab); u.uSlab.value = s.slab; u.uBleed.value.z = .125 * s.bleed; u.uNick.value = s.nick;
      if (s.fat > .012 && !this.omentum) { this.omentum = [this.apron(), this.colon()]; this.scene.add(...this.omentum); }          // chỉ dựng khi có người cần tới
      for (const it of this.omentum || []) { show(it, s.fat); it.material.opacity = s.fat; }
      this.organ.liver.uFatty.value = s.fatty; this.organ.kidney.uWorn.value = s.worn; this.organ.kidney.uHalf.value = s.half; if (s.half > .012) this.opened('nephros', 'kidneySlice'); if (this.nephros) show(this.nephros, s.half * s.kidney);
      this.u.uLung.value = this.organ.lung.uHalf.value = this.organ.airway.uHalf.value = s.lungHalf; if (s.lungHalf > .012) this.opened('bellows', 'lungSlice'); if (this.bellows) show(this.bellows, s.lungHalf * s.lung); this.organ.kidney.uAdrenal.value = s.adrenalHot;
      this.cortex.material.depthWrite = s.ghost < .5; this.stem.material.depthWrite = s.ghost < .5; this.heart.material.depthWrite = s.heartGhost < .5;
      this.brainVeil.visible = s.ghost >= .5; this.heartVeil.visible = s.heartGhost >= .5 && s.atrium < .012 && s.slice < .012;
      for (const [name, value] of [['skin', s.skin], ['skull', s.skull]]) { show(this[name], value); const own = this[name].material.uniforms; own.uAlpha.value = value; own.uBreath.value = breath; own.uBelly.value = s.fat; }
      if (s.fibre > .012) this.opened(...TISSUE); if (this.fibres) { show(this.fibres, s.fibre); if (s.fibre > .012) this.tissue.step(u.uTime.value, dt, side, s, this.jump); }
      const w = this.beat - Math.floor(this.beat), thud = 1.3 * Math.exp(-w * 4.6) * span(w, 0, .17);          // một nhịp mạch, như beatAt trong vessel.js
      if (s.pipe > .012) this.opened(...PIPE); if (this.pipe3) { show(this.pipe3, s.pipe); this.pipe3.scale.setScalar(Math.max(.02, ease(s.pipe) ** 2)); if (s.pipe > .012) this.arteriole.step(u.uTime.value, dt, s, (.0012 + s.press * .05) * thud); }
      if (s.foam > .012) this.opened(...FOAM); if (this.foam3) { show(this.foam3, s.foam); this.foam3.scale.setScalar(Math.max(.02, ease(s.foam) ** 2) * (1 + .02 * breath)); if (s.foam > .012) this.alveoli.step(u.uTime.value, s, this.step.agents || []); }
      for (const [on, cut, own] of [[s.lard, LARDS, 'adipose'], [s.sieve, SIEVE, 'tuft'], [s.matter, MATTER, 'neurons'], [s.plug, KNOT, 'lump'], [s.nook, NOOKS, 'pool'], [s.twig, TWIGS, 'twig'], [s.crown, CROWN, 'crown'], [s.isle, ISLE, 'islet'], [s.rent, RIPS, 'torn'], [s.bag, SWELL, 'pouch']]) { if (on > .012) this.opened(...cut); const it = this[cut[0]]; if (it) { show(it, on); it.scale.setScalar(Math.max(.02, ease(on) ** 2)); if (on > .012) this[own].step(u.uTime.value, s, this.beat); } }
      if (s.lobe > .012) this.opened(...LOBE); if (this.lobe3) { show(this.lobe3, s.lobe); this.lobe3.scale.setScalar(Math.max(.02, ease(s.lobe) ** 2)); if (s.lobe > .012) this.hepato.step(u.uTime.value, s); }
      if (s.lining > .012) this.opened(...LAYERS);
      if (this.layers3) { show(this.layers3, s.lining); if (s.lining > .012) { this.layers3.scale.setScalar(Math.max(.02, ease(s.lining) ** 2)); this.wall.step(u.uTime.value, s, (.0035 + s.press * .12) * (1 - .78 * s.fray) * thud, this.step.agents); } }
      // Người nằm: giường ngủ hay bàn máy chụp. Trời tối thì đèn yếu đi và ngả xanh, não vẫn đủ sáng để nhìn
      if (s.bed > .012) this.opened(...BED); if (this.bed3) { show(this.bed3, s.bed); if (s.bed > .012) this.bed.step(u.uTime.value, s); } u.uScan.value = s.scan;
      this.sun.intensity = mix(2, .62, s.night); this.moon.intensity = mix(1.3, 2.3, s.night); this.scene.environmentIntensity = mix(.46, .24, s.night); this.sun.color.lerpColors(this.day[0], this.dark[0], s.night); this.moon.color.lerpColors(this.day[1], this.dark[1], s.night);
      const {uLow, uArms, uSolid, uFlesh, uDroop, uNight, uScan} = this.skin.material.uniforms; uNight.value = s.night; uScan.value = s.scan;
      uArms.value = s.arms; uSolid.value = s.solid; uFlesh.value = s.flesh; uDroop.value = s.droop; this.lift.uLift.value.set(s.liftR, s.liftL);
      this.nerves.step(u.uTime.value, s.nerve, s.block, s.cut, s.cord);
      raised(this.palm.copy(this.hand), s.liftR, this.lift);
      uLow.value = mix(-3.2, -6.9, whole);

      // Lòng mạch mở ra khi máy quay đã tới gần; máu chạy nhanh lên ở mỗi nhịp tim
      const neckOpen = s.window > .5, midOpen = s.m1 > .5, wave = this.beat - this.neckFlow * .3, surge = .55 + 1.1 * Math.exp(-(wave - Math.floor(wave)) * 3.4);
      const mine = {vessel: this.carotid, cells: this.cells, agents: this.agents, used: this.step.agents || []}, other = this.second && {...this.second, used: left ? left.agents : []}, two = left && left.like;
      for (const [one, on] of [[mine, side || !two], [other, !side && two]]) {
        if (!one) continue;
        const open = neckOpen && !!on, {vessel, cells, agents, used} = one;
        vessel.group.visible = cells.mesh.visible = open;
        if (open) {
          const grow = Math.round(s.grow * 80) / 80;
          vessel.shape(grow, Math.round(s.crack * 12) / 12); if (one === mine) this.grown = grow;
          if (flowing || !cells.placed) { cells.step(flowing ? dt : 0, .2 * surge * s.rate); cells.placed = true; }
        }
        for (const [kind, it] of agents) {
          it.mesh.visible = open && used.includes(kind) && s.dose > .01;
          if (it.mesh.visible && (flowing || !it.placed)) { it.step(flowing ? dt : 0, .17 * surge, s.dose / used.length ** .5); it.placed = true; }
        }
      }
      const free = midOpen && (s.narrowed > .01 && (s.embolus < 0 || s.clotted < .6) || s.rescue > OUT), gone = .32 * ease(span(s.rescue, .56, OUT));          // gone: cục máu đã được kéo lùi bao xa
      this.middle.group.visible = midOpen; this.queue.mesh.visible = midOpen && !free; this.stream.mesh.visible = free;
      const {vessel: cutOpen} = !side && two && other ? other : mine, cutOut = cutOpen.round, shown = neckOpen ? ease(s.round) : 0; if (other) other.vessel.round.visible = false; this.carotid.round.visible = false; cutOut.visible = this.hoop.visible = this.lead.visible = shown > .02;
      if (cutOut.visible) {
        // Khung rộng thì lát cắt to và xa mạch hơn; khung hẹp thì nhỏ lại cho vừa phần trống bên phải
        const {hub, side: right, outer} = this.hub, aspect = mix(this.width, this.width / 2, this.split || 0) / Math.max(120, this.height - this.inset), wide = clamp((aspect - .8) / .5), slim = clamp((.72 - aspect) / .22), size = mix(mix(1.42, .98, slim), 2.15, wide) * shown, away = mix(mix(.104, .080, slim), .150, wide), {v} = this.scratch;
        cutOut.position.copy(hub).addScaledVector(right, away); cutOut.position.y -= mix(.062, .026, wide); cutOut.rotation.set(-.50, 66 * RAD, 0, 'YXZ'); this.cutAt.copy(cutOut.position).addScaledVector(right, outer * size * .45); this.cutAt.y -= outer * size * .78; cutOut.scale.setScalar(size); cutOpen.uPlug.value = s.thrombus;
        v.copy(right).multiplyScalar(-outer * size).add(cutOut.position); this.lead.position.copy(hub).addScaledVector(right, outer * 1.06); v.sub(this.lead.position); this.lead.scale.set(1, Math.max(1e-4, v.length()), 1); this.lead.quaternion.setFromUnitVectors(this.up, v.normalize());
      }
      if (midOpen) this.middle.shape(Math.round(s.narrowed * 60) / 60, 0);
      if (free) this.stream.mesh.count = Math.round(110 * (s.rescue ? span(s.rescue, OUT, OUT + .09) : 1));
      if (free && (flowing || !this.streamPlaced)) { this.stream.step(flowing ? dt : 0, .1 * surge); this.streamPlaced = true; }
      u.uOpen.value.set(neckOpen ? this.uOpenNeck[0] : 99, neckOpen ? this.uOpenNeck[1] : 99, midOpen ? this.uOpenM1[0] : 99, midOpen ? this.uOpenM1[1] : 99);
      if (midOpen && !free && (flowing || !this.queuePlaced)) { this.queue.step(flowing ? dt : 0, .1, this.stopAt - .02 - gone); this.queuePlaced = true; }

      // Vệt chạy theo dòng máu
      const t = this.seconds(), here = side ? this.step.trails : left.trails, live = new Map((here || []).map(([route, kind, from, to]) => [`${route}:${kind}`, span(t, from, to)]));
      for (const [key, trail] of this.trails) {
        const on = live.has(key) ? 1 : 0, away = left && !on && (side ? left.trails : this.step.trails || []).some(([route, kind]) => key === `${route}:${kind}`);
        if (!away) trail.alpha = this.jump ? on : clamp(trail.alpha + (on ? 1 : -1) * dt * 2.4);          // away: vệt của nửa bên kia
        if (on) trail.front = live.get(key);
        trail.step(key.startsWith('fill') ? this.fill : u.uTime.value, trail.front || 0, away ? 0 : trail.alpha, clamp(.2 + this.pose.h * .16, .5, 1));
      }

      this.thrombus.visible = neckOpen && s.thrombus > .02;
      this.thrombus.children.forEach((lump, i) => lump.scale.setScalar(Math.max(.001, ease(s.thrombus * 1.5 - i * .25))));
      this.shard.visible = s.chip >= 0 && s.chip < 1; if (this.shard.visible) { this.behind.getPointAt(clamp(s.chip), this.shard.position); this.behind.getTangentAt(clamp(s.chip), this.scratch.v); this.shard.quaternion.setFromUnitVectors(this.up, this.scratch.v); this.shard.material.depthTest = false; } u.uHind.value = s.hind; u.uFlood.value = s.flood; u.uRegion.value.set(s.jobs, s.job, s.lost); u.uFeed.value = s.feed; u.uApart.value = s.apart; this.blind.visible = s.blind > .01; this.blind.material.uniforms.uGone.value = s.blind;
      this.bud.visible = s.bud > .02; this.bud.scale.setScalar(Math.max(.02, s.bud) * (1 + .02 * Math.max(0, Math.sin(this.beat * TAU))));
      const e = this.embolus, riding = s.ride >= 0, way = riding ? this.ways[this.step.way || 'ventricle'] : this.route, there = riding ? s.ride : s.embolus < 1 ? s.embolus : 1 - gone / way.getLength(), held = s.rescue > 0;
      e.visible = there >= 0 && s.clotted > .02 && s.rescue < OUT;
      if (e.visible) {
        way.getPointAt(clamp(there), e.position);
        way.getTangentAt(clamp(there), this.scratch.v);
        e.quaternion.setFromUnitVectors(this.up, this.scratch.v);
        if (riding || s.embolus < 1) e.rotateY(this.time * 2);
        const glow = s.emboluslit;
        e.material.depthTest = glow < .05; e.renderOrder = glow < .05 ? 2 : 13;      // còn trong mạch kín thì vẽ đè lên để thấy nó đang trôi
        e.material.emissive.set('#5a0c10').multiplyScalar(glow * .5);
        e.scale.setScalar(riding ? mix(3.2, 1.85, there) : 1 + glow * mix(1, .35, there) + (s.embolus >= 1 ? .2 : 0)); if (s.clotted < 1) e.scale.multiplyScalar(s.clotted); if (held) e.scale.multiplyScalar(mix(1, .74, ease(span(s.rescue, .36, .50))));
        this.beside.copy(e.position).addScaledVector(this.scratch.v.setFromMatrixColumn(this.camera.matrixWorld, 0), .014 * e.scale.x);          // nhãn chỉ vào mép cục máu, không che nó
      }
      if (held) this.opened('retriever', 'snare'); if (this.retriever) this.retriever.visible = held && midOpen && s.rescue < OUT + .04;
      if (held) { const r = s.rescue, tip = this.stopAt + .075; this.retriever.step(tip - gone, mix(mix(this.stopAt - .17, tip + .004, ease(span(r, .03, .27))), this.stopAt - .135, ease(span(r, .31, .46))) - gone, ease(span(r, .36, .50)), r > .30); }
      this.hematoma.visible = s.bleed > .01 && s.slab < .5; this.lacune.visible = s.nick > .01 && s.slab < .5; this.lacune.scale.setScalar(Math.max(.001, s.nick));
      this.hematoma.scale.setScalar(Math.max(.001, s.bleed));
      this.pocketClot.visible = s.pocket > .02; this.pocketClot.scale.setScalar(Math.max(.001, s.pocket));
      this.heartClot.visible = s.pool > .02;
      this.heartClot.scale.setScalar(Math.max(.001, s.pool));
      this.lens(side);
    },

    // Ống kính của cả khung, hay của một nửa khi khung chia đôi. Trả về [mép trái, bề ngang] của nửa đó. Đường chia trượt từ mép phải
    // vào giữa: nửa trái hẹp dần, nửa phải giữ nguyên bề ngang và trượt vào.
    lens(side = 1) {
      const {width, height, inset, camera, split = 0} = this, half = width / 2, across = !split ? width : side ? half : mix(width, half, split), free = Math.max(120, height - inset);
      camera.aspect = across / free; camera.setViewOffset(across, free, 0, 0, across, height);
      this.look();
      return [split && side ? mix(width, half, split) : 0, across];
    },

    look() {
      const {pose, user, camera} = this, az = (pose.az + user.az + (this.swayed || 0)) * RAD, el = clamp(pose.el + user.el, -80, 85) * RAD, open = 2 * Math.tan(camera.fov * RAD / 2);
      const dist = Math.max(pose.h / open, pose.w / (open * camera.aspect)) * Math.exp(user.zoom);
      camera.position.set(pose.x + dist * Math.sin(az) * Math.cos(el), pose.y + dist * Math.sin(el), pose.z + dist * Math.cos(az) * Math.cos(el));
      camera.near = Math.max(.01, dist * .08); camera.far = dist + 14;
      camera.lookAt(pose.x, pose.y, pose.z); if (this.state && this.state.roll) camera.rotateZ(this.state.roll * RAD);          // máy quay nghiêng: người trong hình như đang ngã
      camera.updateProjectionMatrix();
    },

    render() {
      const {renderer, scene, camera, split, height} = this;
      renderer.setScissorTest(!!split);
      for (const side of split ? [0, 1] : [1]) {
        if (split) this.apply(0, side);
        const [x, across] = this.lens(side);
        renderer.setViewport(x, 0, across, height); renderer.setScissor(x, 0, across, height);
        renderer.render(scene, camera);
      }
      if (split !== this.shownSplit) { this.shownSplit = split; this.host.style.setProperty('--split', split.toFixed(3)); this.host.classList.toggle('is-split', split > .02); }
      this.placeLabels();
    },

    // --- Nhãn kiểu tập bản đồ giải phẫu: chữ ở hai bên, đường dẫn tới đúng chỗ; tên chuyên môn nằm dưới, bật khi cần ------
    setLabels(items, room = this.width < 560 ? this.left ? 0 : (this.step || {}).many || 3 : 9) {          // điện thoại: cùng một lúc nhiều nhất ba nhãn; many: cảnh có nhãn chỉ một, hai chữ thì được nhiều hơn
      const box = this.host.querySelector('.m3__labels'), svg = this.host.querySelector('.m3__lines');
      box.textContent = ''; svg.textContent = '';
      const when = ([, , , , from = 1.1, until = Infinity]) => [from, until];
      const fits = (item, i) => { const [from, until] = when(item); return items.slice(0, i).filter(other => { const [a, b] = when(other); return a < until && from < b; }).length < room; };
      this.labels = items.filter(fits).map(([text, at, side, pro = '', from = 1.1, until = Infinity]) => {
        const el = document.createElement('span'), line = document.createElementNS('http://www.w3.org/2000/svg', 'g'), path = document.createElementNS('http://www.w3.org/2000/svg', 'path'), dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
        el.textContent = text; el.className = side === 'l' ? 'is-left' : 'is-right'; dot.setAttribute('r', 3);
        if (pro) { const small = document.createElement('i'); small.textContent = pro; small.lang = 'en'; el.append(small); }
        line.append(path, dot); box.append(el); svg.append(line);
        return {el, line, path, dot, at, side, seen: t => t >= from && t < until};
      });
    },

    placeLabels() {
      const {width, inset} = this, height = this.height - inset, t = this.seconds(), v = this.scratch.v, pad = 12;
      // Màn hình hẹp: cảnh nào có khoảng phải để trống (clear: từ độ cao nào tới độ cao nào) thì nhãn lên hẳn trên hoặc xuống hẳn dưới khoảng đó
      const keep = width < 560 && this.step.clear && this.step.clear.map(y => (1 - v.set(this.pose.x, y, this.pose.z).project(this.camera).y) / 2 * this.height);
      for (const side of ['l', 'r']) {
        const list = this.labels.filter(label => label.side === side && (keep || label.seen(t)));          // nhãn sắp hiện cũng được giữ chỗ sẵn, để nhãn đang đọc không nhảy
        for (const label of this.labels) if (label.side === side) for (const part of [label.el, label.line]) part.classList.toggle('is-shown', label.seen(t));
        const [edge, across] = this.lens(this.split && side === 'l' ? 0 : 1);
        for (const label of list) {
          v.copy(label.at).project(this.camera); label.x = edge + (v.x + 1) / 2 * across; label.y = (1 - v.y) / 2 * this.height; label.w = label.w || label.el.offsetWidth; label.h = label.h || label.el.offsetHeight;
          label.left = side === 'l' ? pad : width - pad - label.w; label.edge = side === 'l' ? label.left + label.w + 6 : label.left - 6;
          label.over = side === 'l' ? label.x < label.edge + 6 : label.x > label.edge - 6; label.keep = keep;
        }
        list.sort((a, b) => a.y - b.y);
        this.stack(list, this.split ? 112 : side === 'r' || width < 560 ? 64 : 12, height);        // chừa chỗ cho hàng nút ở góc trên bên phải, và cho tên hai nửa khung
        for (const label of list) {
          const y = label.top + label.h / 2, bend = mix(label.edge, label.x, .35), below = label.y > label.top + label.h, hidden = label.over && !below && label.y > label.top;
          label.el.style.transform = `translate(${label.left.toFixed(1)}px, ${label.top.toFixed(1)}px)`;
          label.path.setAttribute('d', hidden ? '' : label.over ? `M${label.x.toFixed(1)} ${(below ? label.top + label.h : label.top).toFixed(1)}V${label.y.toFixed(1)}`
            : `M${label.edge.toFixed(1)} ${y.toFixed(1)}L${bend.toFixed(1)} ${y.toFixed(1)}L${label.x.toFixed(1)} ${label.y.toFixed(1)}`);
          label.dot.setAttribute('cx', hidden ? -9 : label.x.toFixed(1)); label.dot.setAttribute('cy', label.y.toFixed(1));
        }
      }
    },

    // Xếp các nhãn của một bên. Nhãn đứng ngang chỗ nó chỉ; màn hình hẹp khiến nhãn đè lên chính chỗ đó thì nhãn dời lên trên hoặc
    // xuống dưới. Thử mọi cách dời (nhiều nhất vài nhãn), lấy cách không che chấm nào; đang đứng yên thì không nhảy qua lại.
    stack(list, roof, height) {
      const loose = list.filter(label => label.over || label.keep), moved = label => loose.includes(label);
      let best = null;
      for (let way = 0; way < 1 << loose.length; way++) {
        const up = label => way >> loose.indexOf(label) & 1, wish = label => {
          if (label.keep) return up(label) ? Math.min(label.y, label.keep[0]) - label.h - 6 : Math.max(label.y, label.keep[1]) + 6;
          return label.y + (!label.over ? -label.h / 2 - 8 : up(label) ? -label.h - 16 : 16);
        };
        let floor = roof, ceiling = height - 4, cost = 0;
        const tops = list.map(label => { const top = Math.max(floor, clamp(wish(label), roof, Math.max(roof, height - label.h - 6))); floor = top + label.h + 8; return top; });
        for (let i = list.length - 1; i >= 0; i--) { tops[i] = Math.min(tops[i], ceiling - list[i].h); ceiling = tops[i] - 8; }
        list.forEach((label, i) => {
          cost += Math.abs(tops[i] - wish(label)) + (label.keep ? .1 * Math.abs(tops[i] - label.y) : 0) + (moved(label) && label.up !== undefined && label.up !== up(label) ? 30 : 0);
          for (const {x, y} of list) if (x > label.left - 5 && x < label.left + label.w + 5 && y > tops[i] - 5 && y < tops[i] + label.h + 5) cost += 1000;
        });
        if (!best || cost < best.cost) best = {cost, tops, ups: list.map(label => moved(label) ? up(label) : undefined)};
      }
      list.forEach((label, i) => { label.top = best.tops[i]; label.up = best.ups[i]; });
    },
    measure() { this.labels.forEach(label => { label.w = label.h = 0; }); this.dirty = true; },

    // Bấm vào một phần để xem tên
    name(x, y) {
      const ray = this.ray || (this.ray = new this.T.Raycaster()), s = this.state, [edge, across] = this.lens(this.split && x < this.width / 2 ? 0 : 1);
      ray.setFromCamera(new this.T.Vector2((x - edge) / across * 2 - 1, 1 - y / this.height * 2), this.camera);
      if (s.fibre > .5) return this.tissue.name(ray); if (s.lining > .5) return this.wall.name(ray); if (s.pipe > .5) return this.arteriole.name(ray); if (s.lobe > .5) return this.hepato.name(ray); if (s.foam > .5) return this.alveoli.name(ray); if (s.lard > .5) return this.adipose.name(ray); if (s.sieve > .5) return this.tuft.name(ray); if (s.matter > .5) return this.neurons.name(ray); if (s.plug > .5) return this.lump.name(ray); if (s.nook > .5) return this.pool.name(ray); if (s.twig > .5) return this.twig.name(ray); if (s.crown > .5) return this.crown.name(ray); if (s.isle > .5) return this.islet.name(ray); if (s.rent > .5) return this.torn.name(ray);
      const seen = [[this.artery, s.artery], [this.cortex, s.cortex * (s.ghost < .5)], [this.stem, s.cortex * s.stem * (s.ghost < .5)], [this.heart, s.heart * (s.heartGhost < .5)], [this.deep, s.deep], [this.midline, s.apart], [this.skull, s.skull > .8 ? 1 : 0],
        ...ORGANS.map(name => [this[name], s[name] * (s[name + 'Dim'] < .5)])].filter(([, on]) => on > .3).map(([mesh]) => mesh);
      // Cơ quan đang bổ đôi: phần đã bỏ đi thì không tính, bấm trúng mặt cắt thì đọc tên trên mặt cắt
      const part = ({object, faceIndex: left}) => { for (const [text, count, pro] of object.userData.parts) { if (left < count) return {text, pro}; left -= count; } return null; }, dot = (a, b) => a.reduce((sum, v, k) => sum + v * b[k], 0);
      const cuts = [[this.slab, s.slab, FLAT, () => true], [this.nephros, s.half * s.kidney, HILUM, hit => hit.object === this.kidney && /^(Thận|Bể thận) trái/.test((part(hit) || {}).text)],
        [this.bellows, s.lungHalf * s.lung, CARINA, ({object, point}) => object === this.lung && point.x < .03 || object === this.airway && (point.x < -.2 || point.x < -.02 && point.z > .1 && point.y < -2.3)]].filter(([mesh, on]) => mesh && on > .5);
      const gone = it => s.apart > .5 && (it.object === this.cortex ? / ?trái$/.test((part(it) || {}).text) : it.object === this.artery && it.point.x > .012 && it.point.y > -.05);          // nửa não trái đã nhấc đi thì không tính
      const hit = ray.intersectObjects(seen, false).find(it => !gone(it) && !cuts.some(([, , {at, out}, mine]) => mine(it) && dot(it.point.toArray().map((v, k) => v - at[k]), out) > 0)), from = ray.ray.origin.toArray(), way = ray.ray.direction.toArray();
      for (const [mesh, , {at, right, up, out}] of cuts) {
        const far = (dot(at, out) - dot(from, out)) / dot(way, out), spot = from.map((v, k) => v + way[k] * far), off = spot.map((v, k) => v - at[k]), found = far > 0 && (!hit || far < hit.distance + .01) && mesh.userData.name(dot(off, right), dot(off, up));
        if (found) return {text: found[0], pro: found[1], at: new this.T.Vector3(...spot)};
      }
      const cutOut = [this.carotid, this.second && this.second.vessel].find(it => it && it.round.visible), slice = cutOut && ray.intersectObjects(cutOut.round.children, false)[0]; if (slice) { const [text, pro] = cutOut.layerAt(slice.point); return {text, pro, at: slice.point.clone()}; }
      const inner = this.inside(ray); if (inner && (!hit || inner.far < hit.distance)) return inner;
      const found = hit && part(hit); if (found && hit.object === this.deep && s.apart > .02) Object.assign(found, {text: found.text.replace('trái', 'phải'), pro: found.pro.replace('left', 'right')});          // nhân sâu trong não đang soi gương sang bên phải
      return found && {...found, text: s.feed > .5 && hit.object === this.cortex ? this.fedBy(hit, found.text) : task(found.text), at: hit.point.clone()};
    },

    // Đang nói chuyện ai nuôi vùng nào thì bấm vào não để biết hồi đó do động mạch nào nuôi; hai bên gần ngang nhau là vùng giáp ranh
    fedBy({face: {a, b, c}}, name) {
      const mean = key => { const {array} = this.cortex.geometry.attributes[key]; return (array[a] + array[b] + array[c]) / 3; }, back = mean('rear'), front = mean('feed') + back, [[first, who], [second, other]] = [[front, 'não trước'], [1 - front - back, 'não giữa'], [back, 'não sau']].sort((x, y) => y[0] - x[0]);
      return first - second < .3 ? `${name}: giáp ranh ${who} và ${other}` : `${name}: động mạch ${who} nuôi`;
    },

    // Tim đang bổ dọc: tên của những phần chỉ thấy khi mở tim ra. Phần nằm trước mặt cắt đã bỏ đi nên không tính.
    inside(ray) {
      const s = this.state, {x, y, z, w} = this.u.uPlane.value; if (Math.max(s.atrium, s.slice) < .5) return null;
      const muscle = p => s.dead > .5 && p.distanceTo(this.apex) < .30 ? ['Cơ tim đã chết, thành sẹo', 'Infarcted myocardium (scar)'] : ['Cơ tâm thất trái', 'Left ventricular myocardium'], TEXT = new Map([
        [this.mitral.mesh, () => ['Van hai lá và dây chằng', 'Mitral valve, chordae tendineae']], [this.pillars, () => ['Cơ nhú', 'Papillary muscles']], ...[this.heartClot, this.pocketClot, this.embolus].map(clot => [clot, () => ['Cục máu đông', 'Thrombus']]), [this.sliced, muscle], [this.beyond, muscle],
        [this.atrium, p => p.z > .15 && p.y > -2.95 ? ['Tiểu nhĩ trái: cái túi nơi máu đọng', 'Left atrial appendage'] : ['Tâm nhĩ trái', 'Left atrium']]]);
      const clots = [this.heartClot, this.pocketClot, this.embolus], root = mesh => { while (!TEXT.has(mesh)) mesh = mesh.parent; return mesh; };
      const hit = ray.intersectObjects([...TEXT.keys()].filter(mesh => mesh && mesh.visible), true).find(({object, point: p}) => clots.includes(root(object)) || p.x * x + p.y * y + p.z * z < w + .004); if (!hit) return null;
      const [text, pro] = TEXT.get(root(hit.object))(hit.point); return {text, pro, at: hit.point.clone(), far: hit.distance};
    },

    bind() {
      const {canvas} = this, held = new Map();
      let moved = 0, gap = 0;
      const spot = event => { const box = canvas.getBoundingClientRect(); return {x: event.clientX - box.left, y: event.clientY - box.top}; };
      canvas.addEventListener('pointerdown', event => { held.set(event.pointerId, spot(event)); moved = 0; canvas.setPointerCapture(event.pointerId); gap = 0; });
      canvas.addEventListener('pointermove', event => {
        if (!held.has(event.pointerId)) return;
        const was = held.get(event.pointerId), now = spot(event);
        held.set(event.pointerId, now);
        moved += Math.abs(now.x - was.x) + Math.abs(now.y - was.y);
        if (moved > 6) this.touched = true;
        if (held.size === 1) { this.user.az -= (now.x - was.x) * .4; this.user.el = clamp(this.user.el + (now.y - was.y) * .3, -80 - this.pose.el, 85 - this.pose.el); }
        else { const [a, b] = [...held.values()], d = Math.hypot(a.x - b.x, a.y - b.y); if (gap) this.zoom(Math.log(gap / d)); gap = d; }
        this.dirty = true;
      });
      const drop = event => {
        if (!held.delete(event.pointerId) || event.type === 'pointercancel') return;
        if (moved < 6 && this.onPick) { const p = spot(event), far = this.labels.map(({x, y}) => Math.hypot(x - p.x, y - p.y)), least = Math.min(...far); if (least < this.height * .2) this.onPick(far.indexOf(least)); } else if (moved < 6) {
          const p = spot(event), found = this.name(p.x, p.y);
          if (found) this.setLabels([...(this.step.free ? [] : this.step.labels), [found.text, found.at, p.x < this.width / 2 ? 'l' : 'r', found.pro, 0]]);
          else if (this.step.free) this.setLabels([]);
          this.dirty = true;
        }
      };
      canvas.addEventListener('pointerup', drop); canvas.addEventListener('pointercancel', drop);
      canvas.addEventListener('wheel', event => { if (!event.ctrlKey && !this.step.free) return; event.preventDefault(); this.zoom(event.deltaY * .0016); }, {passive: false});
      canvas.addEventListener('keydown', event => {
        const turn = {ArrowLeft: [-8, 0], ArrowRight: [8, 0], ArrowUp: [0, 6], ArrowDown: [0, -6]}[event.key];
        if (turn) { this.user.az += turn[0]; this.user.el += turn[1]; this.touched = true; } else if (event.key === '+' || event.key === '=') this.zoom(-.15); else if (event.key === '-') this.zoom(.15); else return;
        event.preventDefault(); this.dirty = true;
      });
      new ResizeObserver(() => { this.resize(); this.dirty = true; }).observe(this.canvas.parentElement);
    },

    zoom(by) { this.user.zoom = clamp(this.user.zoom + by, -1.3, 1); this.dirty = true; },
    home() { this.user = {az: 0, el: 0, zoom: 0}; this.touched = false; this.dirty = true; },

    // inset: phần dưới khung hình bị lời kể che; hình được căn giữa phần còn lại.
    resize(inset = this.inset) {
      const box = this.canvas.parentElement.getBoundingClientRect(), width = Math.max(1, Math.round(box.width)), height = Math.max(1, Math.round(box.height));
      if (width === this.width && height === this.height && inset === this.inset) return;
      Object.assign(this, {width, height, inset});
      this.renderer.setPixelRatio(this.options.ratio || Math.min(devicePixelRatio || 1, 2, this.sharp || 2));
      this.renderer.setSize(width, height, false);
      this.measure();
    },

    // Máy yếu: giảm dần độ nét cho tới khi đủ mượt; vẫn quá chậm thì thôi chạy diễn biến, chỉ vẽ khung cuối của mỗi cảnh.
    pace(gap) {
      if (this.options.keep || gap > 1500) return;
      this.slow = mix(this.slow || 16, gap, .12);
      this.frames = (this.frames || 0) + 1;
      if (this.frames < 24 || this.slow < 34) return;
      const now = this.renderer.getPixelRatio();
      if (now > .75) { this.sharp = Math.max(.75, now * .75); this.width = 0; this.resize(); this.frames = 0; this.slow = 20; }
      else if (this.slow > 170 && !this.calm) { this.calm = true; this.jump = true; }
    },

    // Chỉ vẽ khi phần 3D đang ở trên màn hình; người chọn giảm chuyển động thì chỉ vẽ khi có thay đổi.
    run() {
      let last = 0, seen = false, frame = 0;
      const tick = now => {
        frame = seen && !document.hidden ? requestAnimationFrame(tick) : 0;
        const gap = now - last, dt = Math.min(gap / 1000, .1);
        last = now;
        if ((still.matches || this.calm || this.paused) && !this.dirty) return;
        this.pace(gap);
        this.dirty = false;
        this.advance(dt); this.render();
        if (this.options.onFrame) this.options.onFrame(this);
      };
      const wake = () => { if (seen && !document.hidden && !frame) { last = performance.now(); frame = requestAnimationFrame(tick); } };
      new IntersectionObserver(entries => { seen = entries[entries.length - 1].isIntersecting; wake(); }, {rootMargin: '80px'}).observe(this.canvas);
      document.addEventListener('visibilitychange', wake);
    },
  });

  root.StrokeMechanism = {FACE, Mechanism, still, track, mapped, supplied, branches, task};
})(window);
