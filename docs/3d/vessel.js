// Phần 3D "Bệnh này dẫn tới đột quỵ thế nào": các khối dựng hình. Cảnh ở mechanism.js, nút bấm và lời kể ở player.js.
// Lưới giải phẫu nằm trong anatomy.js và body.js (dựng bằng scripts/09_anatomy.py từ bộ Z-Anatomy, giấy phép CC BY-SA 4.0).
// Lòng mạch mở, mảng xơ vữa, hồng cầu, thứ trôi trong máu và cục máu đông được dựng tại chỗ, đúng theo đường tâm và bán
// kính của mạch thật.
// Đơn vị của cảnh: 1 = 10 cm; x sang trái của người, y lên trên, z ra trước.
(function (root) {
  'use strict';

  const TAU = Math.PI * 2;
  const clamp = (v, a = 0, b = 1) => Math.min(Math.max(v, a), b);
  const mix = (a, b, t) => a + (b - a) * t;
  const ease = t => { t = clamp(t); return t * t * (3 - 2 * t); };
  const span = (t, from, to) => ease((t - from) / (to - from));
  const lots = seed => { let r = seed; return () => { r = (r * 16807) % 2147483647; return r / 2147483647; }; };      // số ngẫu nhiên lặp lại được

  // --- Giải nén lưới ---------------------------------------------------------------------------------------------------
  // iPhone 6s, 7, SE đời đầu (dừng ở iOS 15) và WebView cũ không có DecompressionStream: tự mở nén gzip theo RFC 1951, mỗi mã tra một lần trong bảng.
  function inflate(src) {
    const out = new Uint8Array(new DataView(src.buffer).getUint32(src.length - 4, true));          // bốn byte cuối ghi cỡ thật
    let at = 10, bits = 0, have = 0, to = 0;
    const grab = n => { while (have < n) { bits |= src[at++] << have; have += 8; } const v = bits & (1 << n) - 1; bits >>>= n; have -= n; return v; };
    const table = lengths => {
      const top = Math.max(1, ...lengths), count = new Uint16Array(17), next = new Uint16Array(17), codes = new Uint16Array(1 << top);
      for (const n of lengths) if (n) count[n] += 1;
      for (let n = 1; n <= top; n += 1) next[n] = next[n - 1] + count[n - 1] << 1;
      lengths.forEach((n, symbol) => { if (!n) return; let code = next[n]++, back = 0; for (let i = 0; i < n; i += 1) { back = back << 1 | code & 1; code >>= 1; } for (; back < codes.length; back += 1 << n) codes[back] = symbol << 4 | n; });
      return codes;
    };
    const read = codes => { while (have < 15) { bits |= src[at++] << have; have += 8; } const it = codes[bits & codes.length - 1]; bits >>>= it & 15; have -= it & 15; return it >> 4; };
    const long = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0], far = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
    const from = (extra, first) => extra.map(n => { const here = first; first += 1 << n; return here; }), longs = from(long, 3), fars = from(far, 1); longs[28] = 258;
    for (let last = 0; !last;) {
      last = grab(1); const kind = grab(2); let words, spans;
      if (!kind) { at -= have >> 3; bits = have = 0; const n = src[at] | src[at + 1] << 8; at += 4; out.set(src.subarray(at, at + n), to); at += n; to += n; continue; }
      if (kind === 1) { words = table(Array.from({length: 288}, (_, i) => i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : 8)); spans = table(Array(30).fill(5)); } else {
        const nw = grab(5) + 257, ns = grab(5) + 1, nc = grab(4) + 4, small = Array(19).fill(0), all = [];
        for (const place of [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15].slice(0, nc)) small[place] = grab(3);
        for (const codes = table(small); all.length < nw + ns;) { const s = read(codes), n = s < 16 ? 1 : s === 16 ? 3 + grab(2) : s === 17 ? 3 + grab(3) : 11 + grab(7), v = s < 16 ? s : s === 16 ? all[all.length - 1] : 0; for (let i = 0; i < n; i += 1) all.push(v); }
        words = table(all.slice(0, nw)); spans = table(all.slice(nw));
      }
      for (let s; (s = read(words)) !== 256;) {
        if (s < 256) { out[to++] = s; continue; }
        const n = longs[s - 257] + grab(long[s - 257]), d = read(spans), back = fars[d] + grab(far[d]);
        for (const end = to + n; to < end; to += 1) out[to] = out[to - back];
      }
    }
    return out;
  }
  // Mỗi lần gọi trả một bản hoàn toàn riêng: dựng cảnh có nắn lại lưới và đường tâm, nên hai khung hình trên cùng một trang không được dùng chung gì.
  async function unpack(packed) {
    const meta = JSON.parse(JSON.stringify(packed.meta));
    const raw = atob(packed.data), zipped = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i += 1) zipped[i] = raw.charCodeAt(i);
    const bytes = root.DecompressionStream ? new Uint8Array(await new Response(new Blob([zipped]).stream().pipeThrough(new root.DecompressionStream('gzip'))).arrayBuffer()) : inflate(zipped), groups = {};
    let at = 0;
    const take = count => bytes.subarray(at, at += count);
    for (const [name, info] of Object.entries(meta.groups)) {
      const position = new Float32Array(info.v * 3), index = new Uint32Array(info.t * 3), step = info.size / (2 ** info.bits - 1), fields = {};
      for (let axis = 0; axis < 3; axis += 1) {
        const high = take(info.v), low = take(info.v);
        for (let i = 0, value = 0; i < info.v; i += 1) {
          const code = high[i] << 8 | low[i];
          value += (code >>> 1) ^ -(code & 1);
          position[i * 3 + axis] = info.lo[axis] + value * step;
        }
      }
      const a = take(index.length), b = take(index.length), c = take(index.length);
      for (let i = 0, top = 0; i < index.length; i += 1) {
        index[i] = top - (a[i] << 16 | b[i] << 8 | c[i]);
        if (index[i] === top) top += 1;
      }
      for (const [key, scale] of info.fields) {
        const codes = take(info.v), values = new Float32Array(info.v);
        for (let i = 0, value = 0; i < info.v; i += 1) { value = value + codes[i] & 255; values[i] = value / 255 * scale; }
        fields[key] = values;
      }
      groups[name] = info.mirror ? mirrored(position, index) : {position, index, fields, parts: info.parts};
    }
    return {groups, lines: meta.lines, stop: meta.stop};
  }

  // Tệp chỉ giữ nửa trái của lớp da; nửa phải là ảnh gương. Đỉnh trên đường giữa (x = 0) dùng chung.
  function mirrored(position, index) {
    const count = position.length / 3, twin = new Uint32Array(count), extra = [];
    for (let i = 0; i < count; i += 1) { twin[i] = i; if (position[i * 3] > 0) { twin[i] = count + extra.length / 3; extra.push(-position[i * 3], position[i * 3 + 1], position[i * 3 + 2]); } }
    const whole = new Float32Array(position.length + extra.length), both = new Uint32Array(index.length * 2);
    whole.set(position); whole.set(extra, position.length); both.set(index);
    for (let i = 0; i < index.length; i += 3) both.set([twin[index[i]], twin[index[i + 2]], twin[index[i + 1]]], index.length + i);
    return {position: whole, index: both, fields: {}, parts: undefined};
  }

  // Nhiễu mượt, dùng cho bề mặt cục máu đông và lõi mỡ của mảng xơ vữa.
  function noise(x, y, z) {
    const s = Math.sin, v = s(x * 1.7 + s(y * 2.3) * 1.3) + s(y * 1.9 + s(z * 2.1) * 1.2) + s(z * 2.2 + s(x * 1.6) * 1.4);
    return v / 3;
  }
  const rough = (x, y, z) => noise(x, y, z) * .6 + noise(x * 2.3 + 4, y * 2.3, z * 2.3) * .28 + noise(x * 5.1, y * 5.1 + 7, z * 5.1) * .12;

  // Ảnh nhiễu mây lặp được, để bề mặt cơ quan lốm đốm tự nhiên (phổi ám khói, thận xơ, sẹo cơ tim) thay vì hoa văn đều.
  function cloudTexture(T, size = 128) {
    const random = lots(20261), levels = [4, 8, 16, 32].map(n => ({n, v: Float32Array.from({length: n * n}, random)})), data = new Uint8Array(size * size * 4).fill(255), value = new Float32Array(size * size);
    for (let y = 0; y < size; y += 1) for (let x = 0; x < size; x += 1) {
      let sum = 0, weight = .53;
      const u = x / size * TAU, w = y / size * TAU, bent = x / size + .055 * Math.sin(w * 2 + 1.3 * Math.sin(u)) + .03 * Math.sin(u + w * 3), slid = y / size + .055 * Math.sin(u * 2 + 1.7 * Math.cos(w)) + .03 * Math.cos(w - u * 3);          // uốn lưới nhiễu, nếu không đốm màu xếp thành ô vuông
      for (const {n, v} of levels) {
        const a = (bent + 1) * n, b = (slid + 1) * n, i = Math.floor(a), j = Math.floor(b), p = ease(a - i), q = ease(b - j), at = (m, k) => v[(k % n) * n + m % n];
        sum += weight * mix(mix(at(i, j), at(i + 1, j), p), mix(at(i, j + 1), at(i + 1, j + 1), p), q); weight *= .5;
      }
      value[y * size + x] = sum;
    }
    const mean = value.reduce((a, b) => a + b) / value.length, spread = Math.sqrt(value.reduce((a, b) => a + (b - mean) ** 2, 0) / value.length);
    value.forEach((v, i) => data.fill(Math.round(clamp(.5 + (v - mean) / spread * .2) * 255), i * 4, i * 4 + 3));
    const texture = new T.DataTexture(data, size, size);
    texture.wrapS = texture.wrapT = T.RepeatWrapping; texture.magFilter = T.LinearFilter; texture.minFilter = T.LinearMipmapLinearFilter;
    texture.generateMipmaps = true; texture.needsUpdate = true;
    return texture;
  }

  // Ảnh lưới tiểu thùy lặp được: chia ô ngẫu nhiên, ghi khoảng cách tới vách (r) và độ đậm riêng của từng ô (g).
  function netTexture(T, size = 256, cells = 9) {
    const random = lots(4177), seeds = Array.from({length: cells * cells}, () => [random(), random(), random()]), data = new Uint8Array(size * size * 4).fill(255);
    for (let y = 0; y < size; y += 1) for (let x = 0; x < size; x += 1) {
      const a = x / size * cells, b = y / size * cells, i = Math.floor(a), j = Math.floor(b); let one = 9, two = 9, own = 0;
      for (let q = -1; q <= 1; q += 1) for (let p = -1; p <= 1; p += 1) {
        const [sx, sy, shade] = seeds[(j + q + cells) % cells * cells + (i + p + cells) % cells], far = Math.hypot(i + p + sx - a, j + q + sy - b);
        if (far < one) { two = one; one = far; own = shade; } else if (far < two) two = far;
      }
      data[(y * size + x) * 4] = Math.round(clamp(1 - (two - one) / .34) * 255); data[(y * size + x) * 4 + 1] = Math.round(own * 255);
    }
    const texture = new T.DataTexture(data, size, size);
    texture.wrapS = texture.wrapT = T.RepeatWrapping; texture.magFilter = T.LinearFilter; texture.minFilter = T.LinearMipmapLinearFilter;
    texture.generateMipmaps = true; texture.needsUpdate = true;
    return texture;
  }

  // --- Vật liệu --------------------------------------------------------------------------------------------------------
  // Một nhịp tim, dùng chung cho mọi vật liệu: uBeat đếm nhịp (tăng 1 mỗi nhịp). beatAt(xa) là sức ép của sóng mạch khi nó
  // tới một chỗ cách tim một quãng `xa`; squeeze() là mức co của tâm thất.
  const GRAIN = 'float grain(vec3 p) { return (sin(p.x * 1.7 + sin(p.y * 2.3) * 1.3) + sin(p.y * 1.9 + sin(p.z * 2.1) * 1.2) + sin(p.z * 2.2 + sin(p.x * 1.6) * 1.4)) / 3.; }';
  const CLOUD = `float cloud(vec3 p) { float v = texture2D(uCloud, p.xy * .5).r + texture2D(uCloud, p.yz * .5 + .37).r + texture2D(uCloud, p.zx * .5 + .71).r;
    return clamp((v / 3. - .5) * 1.75 + .5, 0., 1.); }
    float mist(vec2 p) { return clamp((texture2D(uCloud, p).r * .65 + texture2D(uCloud, p * 2.7 + .31).r * .35 - .5) * 1.3 + .5, 0., 1.); }
    vec3 chance(vec2 p) { return fract(sin(vec3(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)), dot(p, vec2(419.2, 371.9)))) * 43758.5453); }`;
  const BEAT = `float beatAt(float far) { float w = fract(uBeat - far * .3); return 1.3 * exp(-w * 4.6) * smoothstep(0., .17, w); }
    float squeeze() { float p = fract(uBeat); return p < .4 ? pow(sin(3.14159 * p / .4), 1.4) : 0.; }
    float kick() { float p = fract(uBeat); return p > .76 ? pow(sin(3.14159 * (p - .76) / .24), 2.) : 0.; }`;      // tâm nhĩ bóp ngay trước tâm thất
  // Rung nhĩ: nhiều sóng điện nhỏ chạy loạn trên thành tâm nhĩ. shiver() là độ run của thành; wander() là vệt sáng của các sóng đó,
  // trôi chậm chứ không nhấp nháy.
  const FIBRILLATE = `float shiver(vec3 p) { float t = uTime * 44.; return (sin(dot(p, vec3(31., 19., -14.)) - t + sin(p.y * 11. + uTime * 3.1) * 2.) + sin(dot(p, vec3(-17., 33., 21.)) + t * .83 + sin(p.z * 9. - uTime * 2.3) * 2.)) * .5; }
    float wander(vec3 p) { float t = uTime * 2.2; float w = sin(dot(p, vec3(15., 9., -7.)) - t * 1.7 + sin(p.y * 7. + t * .6) * 2.) + sin(dot(p, vec3(-8., 17., 11.)) + t * 1.3 + sin(p.z * 8. - t * .5) * 2.2) + sin(dot(p, vec3(11., -6., 18.)) - t * 1.9 + sin(p.x * 9. + t * .4) * 1.8);
      return exp(-pow((w - 1.15) / .26, 2.)) + .35 * smoothstep(1.3, 2.4, w); }`;

  // Lưới vách giữa các tiểu thùy phổi, chiếu từ ba phía để không bị kéo giãn. .r: gần vách tới đâu; .g: mỗi tiểu thùy đậm nhạt một khác.
  const NET = `vec2 net(vec3 p) { vec3 w = pow(abs(v_out), vec3(4.)); w /= w.x + w.y + w.z + 1e-4; return texture2D(uNet, p.yz).rg * w.x + texture2D(uNet, p.zx).rg * w.y + texture2D(uNet, p.xy).rg * w.z; }`;
  // Mặt gồ ghề: nghiêng pháp tuyến theo độ dốc của HEIGHT, cùng cách three.js làm với ảnh độ cao.
  const RELIEF = `{ float high = HEIGHT; vec3 a = dFdx(-vViewPosition), b = dFdy(-vViewPosition), c = cross(b, normal), d = cross(normal, a); float area = dot(a, c);
    normal = normalize(abs(area) * normal - sign(area) * (dFdx(high) * c + dFdy(high) * d)); }`;
  // Cũng là mặt gồ ghề, nhưng đo độ dốc bằng cách nhích từng chút trên bề mặt: tốn hơn mà mịn, không lộ ô vuông của điểm ảnh. HEIGHT chỉ được dùng v_at.
  const BUMPS = `{ vec3 up = normalize(v_out), one = normalize(cross(up, abs(up.y) < .9 ? vec3(0., 1., 0.) : vec3(1., 0., 0.))), two = cross(up, one); float here = tall(v_at);
    normal = normalize(normal - normalMatrix * (one * (tall(v_at + one * .004) - here) + two * (tall(v_at + two * .004) - here)) / .004); }`;

  // Chèn thêm biến, một đoạn dời đỉnh (move), một đoạn tô màu và mặt gồ ghề (relief) vào vật liệu chuẩn, để vẫn dùng ánh sáng và phản chiếu của three.js.
  // plain: chỉ cần hình dáng (lượt ghi độ sâu của cơ quan đang mờ), nên bỏ phần tính ánh sáng cho nhẹ.
  function tinted(T, options, attributes, uniforms, paint) {
    const {after = '', move = '', relief = '', bumps = '', help = '', both = '', plain = false, ...look} = options, material = plain ? new T.MeshBasicMaterial(look) : new T.MeshPhysicalMaterial({roughness: .5, clearcoat: .35, clearcoatRoughness: .35, ...look});
    material.onBeforeCompile = shader => {
      Object.assign(shader.uniforms, uniforms);
      const sizes = {1: 'float', 3: 'vec3', 4: 'vec4'}, all = Object.entries(attributes), kind = u => typeof u.value === 'number' ? 'float' : u.value.isTexture ? 'sampler2D' : u.value.isColor || u.value.isVector3 ? 'vec3' : 'vec4';
      const declare = Object.entries(uniforms).map(([n, u]) => `uniform ${kind(u)} ${n}${Array.isArray(u.value) ? `[${u.value.length}]` : ''};`).join('\n') + '\n' + GRAIN + (uniforms.uBeat ? BEAT : '') + (uniforms.uCloud ? CLOUD : '') + (uniforms.uQuiver ? FIBRILLATE : '') + '\n' + both;
      const pass = all.map(([n, size]) => `varying ${sizes[size]} v_${n};`).join('\n') + '\nvarying vec3 v_at, v_out;\n' + (uniforms.uNet ? NET + '\n' : '');
      shader.vertexShader = declare + all.map(([n, size]) => `attribute ${sizes[size]} ${n};`).join('\n') + '\n' + pass + shader.vertexShader
        .replace('#include <begin_vertex>', `${plain ? 'vec3 objectNormal = normal;' : ''}\n#include <begin_vertex>\n${all.map(([n]) => `v_${n} = ${n};`).join(' ')} v_at = position; v_out = normal;\n${move}`);
      shader.fragmentShader = declare + pass + help + (bumps && `uniform mat3 normalMatrix; float tall(vec3 v_at) { return ${bumps}; }\n`) + shader.fragmentShader
        .replace('#include <color_fragment>', `#include <color_fragment>\n${paint}`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>\n${relief && RELIEF.replace('HEIGHT', relief)}${bumps && BUMPS}`)
        .replace('#include <opaque_fragment>', `#include <opaque_fragment>\n${after}`);
    };
    material.customProgramCacheKey = () => both + move + paint + relief + bumps + after;      // mỗi đoạn tô màu là một chương trình riêng
    return material;
  }

  // Lớp vỏ "kính": chỉ rõ ở viền, để thấy hình dáng đầu, sọ mà vẫn nhìn được mạch máu bên trong.
  function glass(T, color, power, floor, lift = limbs(T)) {
    const uniforms = {...lift, uColor: {value: new T.Color(color)}, uAlpha: {value: 0}, uPower: {value: power}, uFloor: {value: floor}, uLow: {value: -3.2}, uBreath: {value: 0}, uBelly: {value: 0}, uArms: {value: 0}, uSolid: {value: 0}, uFlesh: {value: 0}, uDroop: {value: 0}, uNight: {value: 0}, uScan: {value: 9}};
    // Yếu mặt do não: chỉ nửa dưới mặt bên phải trễ xuống, trán vẫn cử động; khoé miệng bên lành bị kéo lên.
    const vertexShader = `${LIMB} attribute float ao; uniform float uBreath, uBelly, uDroop; varying vec3 vN, vV, vAt; varying float vAo, vBelly, vArm;
      float around(vec2 c, float r) { vec2 d = position.xy - c; return exp(-dot(d, d) / (r * r)) * smoothstep(.35, .70, position.z); }
      void main() { vec3 at = position, n = normal; float front = smoothstep(-.7, .7, position.z), near = 1. - smoothstep(1.3, 1.75, abs(position.x));
        vBelly = exp(-pow((position.y + 5.25) / .95, 2.)) * smoothstep(-.5, .9, position.z) * near;
        at += normal * (uBreath * .055 * exp(-pow((position.y + 3.) / 1.1, 2.)) * front * near + uBelly * .34 * vBelly);
        if (uDroop > 0.) { at.xy += uDroop * (vec2(.045, -.15) * around(vec2(-.30, -.73), .17) + vec2(.01, -.06) * around(vec2(-.40, -.55), .24) + vec2(.04, .06) * around(vec2(.31, -.72), .16)); }
        raise(at, n);
        vec4 p = modelViewMatrix * vec4(at, 1.); vN = normalMatrix * n; vV = -p.xyz; vAt = position; vAo = ao; vArm = limb.x; gl_Position = projectionMatrix * p; }`;
    const skin = new T.ShaderMaterial({transparent: true, depthWrite: false, side: T.FrontSide, uniforms, vertexShader,
      fragmentShader: `uniform vec3 uColor; uniform float uAlpha, uPower, uFloor, uLow, uBelly, uArms, uSolid, uFlesh, uNight, uScan; varying vec3 vN, vV, vAt; varying float vAo, vBelly, vArm;
        void main() { vec3 n = normalize(vN), v = normalize(vV); float face = abs(dot(n, v)), rim = pow(1. - face, uPower), key = dot(n, normalize(vec3(-.35, .7, .6)));
          float light = .55 + .45 * clamp(key, 0., 1.), fat = uBelly * vBelly, low = mix(smoothstep(uLow, uLow + .9, vAt.y), 1., uArms * smoothstep(.5, .9, vArm));
          float a = (uFloor + (1. - uFloor) * rim) * uAlpha * low + fat * .3 * uAlpha;
          vec3 tone = mix(uColor, vec3(1., .74, .3), fat * .85) * light * (1. - .55 * vAo);
          // Nửa dưới khuôn mặt đặc lại như tượng, mờ dần lên phía mắt để vẫn thấy não
          float clay = uSolid * smoothstep(-.02, -.34, vAt.y) * smoothstep(-1.75, -1.15, vAt.y) * smoothstep(-.35, .5, vAt.z);
          vec3 stone = uColor * (.10 + .62 * clamp(key * .75 + .25, 0., 1.) + .20 * pow(1. - face, 3.)) * (1. - .5 * vAo);
          // Da thật: nửa dưới mặt, vai và hai cánh tay có màu da; đỉnh đầu, cổ và thân để trong, thấy não, mạch và cơ quan. uFlesh = 1 thì cổ cũng có da.
          float neck = smoothstep(.9, 1., uFlesh), chin = max(smoothstep(-1.65, -1.15, vAt.y), neck * smoothstep(-2.3, -1.5, vAt.y)), warm = clamp(key * .8 + .3, 0., 1.);
          float top = smoothstep(.75, 1.3, abs(vAt.x) + (vAt.y + 2.3) * .9) * smoothstep(-3.2, -2.6, vAt.y) * smoothstep(-1.35, -1.6, vAt.y);
          float skin = uFlesh * max(max(smoothstep(-.02, -.34, vAt.y) * chin * smoothstep(-.95, -.35, vAt.z), top), max(smoothstep(.02, .40, vArm), low * pow(1. - face, 1.6)));
          vec3 real = mix(mix(vec3(.17, .07, .055), vec3(.60, .345, .25), smoothstep(0., .55, warm)), vec3(.85, .645, .53), smoothstep(.35, 1., warm)) * (1. - .45 * vAo)
            + vec3(.40, .19, .14) * pow(1. - face, 3.) * .4 + vec3(.9, .85, .8) * pow(clamp(dot(n, normalize(vec3(-.35, .7, .6) + v)), 0., 1.), 36.) * .07;
          real = mix(real, real * vec3(.94, .70, .68), exp(-pow(vAt.x / .25, 4.) - pow((vAt.y + .735) / .05, 2.)) * smoothstep(.55, .8, vAt.z));      // môi
          tone = mix(mix(tone, stone, clay), real, skin);
          tone = mix(tone, vec3(.17, .075, .06), .88 * smoothstep(0., .03, vArm) * smoothstep(.34, .20, vArm) * smoothstep(-3.05, -3.4, vAt.y) * smoothstep(-4.1, -3.75, vAt.y) * smoothstep(.06, -.10, vAt.z));      // khe hẹp giữa cánh tay và thân: khuất sáng
          tone = tone * mix(vec3(1.), vec3(.40, .50, .78), uNight) + vec3(1., .16, .08) * 1.3 * exp(-pow((vAt.y - uScan) / .022, 2.));          // ánh đêm; vạch sáng của máy chụp chạy qua da
          gl_FragColor = vec4(tone, mix(mix(a, .94, clay), mix(.80, .96, 1. - vArm), skin)); }`});
    // Ghi độ sâu trước, để chỉ thấy lớp da ngoài cùng
    skin.userData.depth = new T.ShaderMaterial({uniforms, vertexShader, fragmentShader: 'void main() { gl_FragColor = vec4(0.); }', colorWrite: false, transparent: true, polygonOffset: true, polygonOffsetFactor: 1.5, polygonOffsetUnits: 4});
    return skin;
  }

  // --- Cánh tay và đường thần kinh vận động ----------------------------------------------------------------------------------
  // Giơ tay: gập khuỷu rồi dang vai, quay quanh trục trước sau. limb của mỗi đỉnh: quay theo vai bao nhiêu (x), theo khuỷu bao nhiêu (y).
  const JOINT = {shoulder: [1.72, -2.52, -.25], elbow: [2.33, -5.15, -.2], spread: .30, bend: 2.36};
  const LIMB = `attribute vec2 limb; uniform vec2 uLift; uniform vec3 uShoulder, uElbow;
    vec2 spin(vec2 p, float a) { float c = cos(a), s = sin(a); return vec2(c * p.x - s * p.y, s * p.x + c * p.y); }
    void raise(inout vec3 p, inout vec3 n) { float side = p.x < 0. ? -1. : 1., up = side < 0. ? uLift.x : uLift.y, a = up * ${JOINT.bend} * limb.y, b = up * ${JOINT.spread} * limb.x;
      if (b == 0.) return;
      p.x *= side; n.x *= side; p.xy = uElbow.xy + spin(p.xy - uElbow.xy, a); p.xy = uShoulder.xy + spin(p.xy - uShoulder.xy, b); n.xy = spin(n.xy, a + b); p.x *= side; n.x *= side; }`;
  const limbs = T => ({uLift: {value: new T.Vector2()}, uShoulder: {value: new T.Vector3(...JOINT.shoulder)}, uElbow: {value: new T.Vector3(...JOINT.elbow)}});
  // Phần cánh tay của một điểm trên người vóc trung bình: [theo vai, theo khuỷu]
  function limbOf(x, y) {
    const far = Math.abs(x), soft = mix(.34, .10, ease((-2.4 - y) / 1.2)), arm = ease((far - SHAPE.side(y) + soft) / (2 * soft)) * ease((-1.7 - y) / .9), {elbow: [ex, ey]} = JOINT;
    return [arm, arm * ease(((far - ex) * .17 - (y - ey) * .985 + .26) / .52)];
  }
  // Cùng phép quay ở phía JavaScript, để nhãn đi theo bàn tay
  function raised(p, up, {uShoulder: {value: s}, uElbow: {value: e}}) {
    const side = p.x < 0 ? -1 : 1, spin = (c, a) => { const x = p.x * side - c.x, y = p.y - c.y; p.x = side * (c.x + Math.cos(a) * x - Math.sin(a) * y); p.y = c.y + Math.sin(a) * x + Math.cos(a) * y; };
    spin(e, up * JOINT.bend); spin(s, up * JOINT.spread);
    return p;
  }

  // Tín hiệu vận động: vỏ não -> bao trong -> cuống não -> bắt chéo ở hành não -> tuỷ cổ -> đám rối cánh tay -> ngón tay; và tới khoé miệng.
  // lines là đường của tay TRÁI, do não PHẢI điều khiển; tay phải là ảnh gương. Tín hiệu mất từ block tới cut, tính theo chiều dài từ vỏ não.
  class Nerves {
    constructor(T, lines, lift) {
      const {drive, median, ulnar, radial, smile, spine} = lines, size = line => line.slice(1).reduce((sum, p, i) => sum + Math.hypot(...p.map((v, k) => v - line[i][k])), 0), last = drive[drive.length - 1], long = size(drive);
      this.T = T; this.group = new T.Group(); this.group.visible = false;
      this.routes = [{points: [...drive, ...median], from: 0, r: .021}, {points: [last, ...ulnar], from: long, r: .016}, {points: [drive[drive.length - 4], ...radial], from: long - .4, r: .016}, {points: smile, from: 0, r: .013}];
      this.sides = [-1, 1].map(side => {          // -1: tay phải, bên bị yếu
        const uniforms = {...lift, uAlpha: {value: 0}, uTime: {value: 0}, uBlock: {value: 0}, uCut: {value: -1}};
        const material = new T.ShaderMaterial({transparent: true, depthTest: false, depthWrite: false, uniforms,
          vertexShader: `${LIMB} attribute float along; varying float vAlong; varying vec3 vN, vV; void main() { vec3 at = position, n = normal; raise(at, n); vec4 p = modelViewMatrix * vec4(at, 1.); vN = normalMatrix * n; vV = -p.xyz; vAlong = along; gl_Position = projectionMatrix * p; }`,
          fragmentShader: `uniform float uAlpha, uTime, uBlock, uCut; varying float vAlong; varying vec3 vN, vV;
            void main() { float edge = abs(dot(normalize(vN), normalize(vV))), alive = max(smoothstep(uCut - .02, uCut + .22, vAlong), 1. - smoothstep(uBlock - .06, uBlock, vAlong)), pulse = exp(-pow((fract(vAlong * .5 - uTime * 1.5) - .5) * 6.5, 2.));
              vec3 live = vec3(1., .74, .26) * (.42 + .75 * pulse) + vec3(.75, .72, .6) * pow(pulse, 3.), dead = vec3(.23, .24, .30);
              gl_FragColor = vec4(mix(dead, live, alive) * (.55 + .45 * edge), uAlpha * smoothstep(.05, .5, edge) * mix(.80, .72 + .28 * pulse, alive)); }`});
        const meshes = this.routes.map(() => { const mesh = new T.Mesh(new T.BufferGeometry(), material); mesh.renderOrder = 12; mesh.frustumCulled = false; this.group.add(mesh); return mesh; });
        return {side, uniforms, meshes};
      });
      this.cord = new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(spine.map(p => new T.Vector3(...p))), 70, .062, 14), new T.MeshPhysicalMaterial({color: '#cdb29c', roughness: .6, clearcoat: .2, transparent: true}));
      const g = this.cord.geometry, at = g.getAttribute('position'), axis = g.parameters.path;          // thon lại thành nón tuỷ ở ngang thắt lưng
      for (let i = 0; i <= 70; i += 1) { const c = axis.getPointAt(i / 70), k = i > 60 ? 1 - ((i - 60) / 10) ** 1.5 * .94 : 1; for (let j = 0; j < 15; j += 1) { const q = i * 15 + j; at.setXYZ(q, c.x + (at.getX(q) - c.x) * k, c.y + (at.getY(q) - c.y) * k, c.z + (at.getZ(q) - c.z) * k); } }
      this.cord.renderOrder = 2; this.group.add(this.cord);
      this.wear(null);
    }

    // Dựng ống theo dáng người: bend là phép nắn của figure(), để dây luôn nằm trong cánh tay.
    wear(bend) {
      const {T} = this, curve = points => new T.CatmullRomCurve3(points.map(p => new T.Vector3(...p)), false, 'centripetal');
      for (const {side, meshes} of this.sides) this.routes.forEach(({points, from, r}, k) => {
        const plain = points.map(([x, y, z]) => [x * side, y, z]), rest = curve(plain), way = curve(bend ? plain.map(p => bend(...p)) : plain), length = way.getLength(), n = Math.round(length * 26), g = new T.TubeGeometry(way, n, r, 7), at = new T.Vector3();
        const along = new Float32Array((n + 1) * 8), limb = new Float32Array((n + 1) * 16);
        for (let i = 0; i <= n; i += 1) { rest.getPointAt(i / n, at); const [a, b] = limbOf(at.x, at.y); for (let j = 0; j < 8; j += 1) { along[i * 8 + j] = from + length * i / n; limb.set([a, b], (i * 8 + j) * 2); } }
        g.setAttribute('along', new T.BufferAttribute(along, 1)); g.setAttribute('limb', new T.BufferAttribute(limb, 2));
        meshes[k].geometry.dispose(); meshes[k].geometry = g;
      });
    }

    // cord: chỉ cho thấy tuỷ sống, không có đường vận động (tín hiệu căng thẳng đi theo tuỷ sống xuống tuyến thượng thận)
    step(time, alpha, block, cut, cord = 0) {
      this.group.visible = Math.max(alpha, cord) > .01;
      if (!this.group.visible) return;
      this.cord.material.opacity = Math.max(alpha, cord);
      for (const {side, uniforms: u, meshes} of this.sides) { for (const mesh of meshes) mesh.visible = alpha > .01; u.uAlpha.value = alpha; u.uTime.value = time; u.uBlock.value = block; u.uCut.value = side < 0 && cut > block ? cut : -1; }
    }
  }

  // --- Thân người của chính bệnh nhân -------------------------------------------------------------------------------------
  // Lưới da gốc là một người nam vóc trung bình. figure() trả về phép nắn theo giới tính và BMI: nữ thì vai, cổ, eo hẹp hơn, hông
  // rộng hơn và có ngực; càng thừa cân thì bụng, hông, cổ, cánh tay càng đầy. Chỉ nắn lớp da để người xem nhận ra mình, nội tạng giữ nguyên.
  const table = (...rows) => y => {          // tra theo chiều cao y, nối mềm giữa các mốc
    if (y >= rows[0][0]) return rows[0][1];
    for (let i = 1; i < rows.length; i += 1) if (y >= rows[i][0]) return mix(rows[i][1], rows[i - 1][1], ease((y - rows[i][0]) / (rows[i - 1][0] - rows[i][0])));
    return rows[rows.length - 1][1];
  };
  const SHAPE = {
    side: table([-2.2, 1.95], [-3, 1.74], [-3.8, 1.68], [-5, 1.64], [-6, 1.76], [-7, 1.95], [-7.4, 2.02]),          // ranh giới thân và cánh tay
    arm: table([-2, 1.78], [-2.6, 1.9], [-3.4, 2], [-4.4, 2.1], [-5.2, 2.28], [-6.2, 2.4], [-7.4, 2.63], [-8.2, 2.8], [-9, 2.86]),            // trục cánh tay
    her: {wide: table([-.2, 1], [-.75, .94], [-1.15, .85], [-1.7, .89], [-2.4, .90], [-3.4, .935], [-4.35, .935], [-5.15, .87], [-5.9, .95], [-6.5, 1.05], [-7.4, 1.08]),
      deep: table([-.2, 1], [-1.15, .88], [-2.4, .94], [-3.4, .955], [-4.35, .95], [-5.15, .90], [-5.9, .95], [-6.6, 1.03], [-7.4, 1.05])},
    fat: {wide: table([-.1, 0], [-.7, .11], [-1.15, .22], [-1.7, .12], [-2.4, .12], [-3.4, .19], [-4.3, .33], [-5.2, .44], [-6.2, .36], [-7.4, .31]),
      front: table([-.2, 0], [-1.15, .20], [-2.4, .10], [-3.4, .20], [-4.3, .42], [-5.3, .70], [-6, .60], [-6.8, .34], [-7.4, .28]), back: table([-.7, 0], [-1.15, .16], [-3, .12], [-5, .20], [-6.8, .24])},
  };
  function figure({female = false, bmi = null} = {}) {
    const heavy = bmi ? clamp((bmi - 22.5) / 17.5, female ? -.10 : -.18, 1.1) : 0, {side, arm, her, fat} = SHAPE, reach = 1 + (female ? -.16 : 0) + .34 * heavy;
    return (x, y, z) => {
      const left = x < 0 ? -1 : 1, far = Math.abs(x), edge = side(y), soft = mix(.34, .10, ease((-2.4 - y) / 1.2)), isArm = ease((far - edge + soft) / (2 * soft)) * ease((-1.7 - y) / .9);
      const wide = (female ? her.wide(y) : 1) + fat.wide(y) * heavy * (female && y < -5.6 ? 1.15 : 1), deep = (female ? her.deep(y) : 1) + (z > 0 ? fat.front(y) * (female ? .86 : 1) : fat.back(y)) * heavy;
      let tx = far * wide, ty = y, tz = z * deep;
      const swell = female ? .29 * (1 + .6 * Math.max(heavy, -.2)) : .20 * Math.max(heavy - .3, 0);          // ngực: đầy ở phần dưới, thoải dần lên trên
      if (swell && z > 0) {
        const cx = .80 * wide, cy = -3.52, u = (tx - cx) / .68, v = (y - cy) / (y > cy ? 1.02 : .60), r = u * u + v * v;
        if (r < 1) { const lift = swell * (1 - r) ** 1.05 * ease(z / .5); tx += lift * .16 * Math.sign(u); ty -= lift * .16; tz += lift; }
      }
      const axis = arm(y), out = (female ? -.16 : 0) + heavy * mix(.24, .52, ease((-3 - y) / 2.4));          // tay dạt ra theo thân
      const ax = axis + out + (far - axis) * reach, az = -.35 + (z + .35) * reach;
      return [left * mix(tx, ax, isArm), ty, mix(tz, az, isArm)];
    };
  }

  // --- Mạch máu mở một cửa sổ trên thành, thấy lòng mạch và các lớp ------------------------------------------------------
  // Mặt cắt của thành mạch, vẽ theo từng điểm ảnh. v_cut: x lớp của thành (0 nội mạc tới 1 mép ngoài, âm là mảng xơ vữa), y cách lòng mạch bao
  // xa, z quãng dọc theo mạch, w cách tâm bao xa. Mảng xơ vữa có vỏ xơ, lõi mỡ lổn nhổn và khe tinh thể cholesterol hình kim, như trên tiêu bản.
  // Vỏ xơ dày khoảng 0,5 mm, chỗ nứt mỏng còn khoảng 0,3 mm (Redgrave và cộng sự 2008, 526 mảng ở động mạch cảnh; 1 đơn vị là 100 mm).
  const CUT = `float layer = v_cut.x, deep = v_cut.y, dot1 = length(vec2(dFdx(deep), dFdy(deep))) + 1e-5, edge = fwidth(layer) + 1e-4, near = clamp(1.6 - dot1 * 900., 0., 1.);
    vec2 at = v_cut.zw; float big = mist(at * 6.), fine = mist(at * 27. + .4), wave = (mist(vec2(at.x * 5., at.y * 1.5 + .7)) - .5) * .14;
    vec3 wall = mix(uIntima, uMedia * (1. - .16 * near * (.5 + .5 * sin(layer * 44. + wave * 20.))) * (.9 + .2 * fine), smoothstep(.16 - edge, .16 + edge, layer + wave * .3));
    wall = mix(wall, uAdventitia * (.86 + .28 * fine), smoothstep(.64 - edge * 2., .70 + edge * 2., layer + wave));
    wall *= 1. - .34 * near * (1. - smoothstep(.0, .035 + edge, abs(layer + wave * .3 - .16)));
    float thick = (.0052 + .0034 * (big - .5)) * (1. - .45 * uTear * (1. - smoothstep(.01, .035, abs(at.x - uTearAt)))), below = deep - thick, crystal = 0., foam = 0.;
    vec3 core = mix(uFat, uFatDark, smoothstep(.40, .80, big) * .8) * (.86 + .28 * fine); core = mix(core, uCap, smoothstep(.62, .86, mist(at * 13. + .2)) * .55);
    for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) {
      vec2 near1 = vec2(float(i), float(j)), g = at / .0105, o = floor(g) + near1; vec3 h = chance(o);
      vec2 d = (g - o - h.xy) * .0105, e = vec2(cos(h.z * 6.283), sin(h.z * 6.283)); float along = dot(d, e), size = .0036 + .0044 * h.x, wide = .0010 * sqrt(max(0., 1. - along * along / (size * size)));
      crystal = max(crystal, step(.42, h.y) * step(abs(along), size) * (1. - smoothstep(wide - dot1 * .5, wide + dot1, abs(dot(d, vec2(-e.y, e.x))))));
      g = at / .0056; o = floor(g) + near1; h = chance(o + 40.); float far = length((g - o - h.xy * .8 - .1) * .0056), round = .0013 + .0010 * h.z;          // tế bào bọt: đọng ngay dưới vỏ xơ
      foam = max(foam, step(.35, h.x) * (1. - smoothstep(round - dot1, round + dot1, far)) * (.55 + .45 * smoothstep(round * .35, round, far)));
    }
    core = mix(core, uLime, crystal * .92 * smoothstep(.36, .52, mist(at * 4. + .6)) * smoothstep(.0, .005, below));
    core = mix(core, mix(uCap, uFat, .35), foam * near * .8 * (1. - smoothstep(.004, .013, below)));
    vec3 cap = uCap * (1. - .13 * near * (.5 + .5 * sin(deep * 2300. + big * 7.)));
    vec3 tone = mix(wall, mix(core, cap, 1. - smoothstep(-dot1, dot1 + .0008, below)), 1. - smoothstep(-edge, edge, layer));
    tone = mix(tone, uLining, .8 * (1. - smoothstep(.0007, .0007 + dot1 * 1.5, deep)));
    float rip = at.x - uTearAt + (mist(at * 9.) - .5) * .014, wide = .0075 * max(0., 1. - deep / .026);
    float torn = max((1. - smoothstep(wide, wide + dot1 * 1.5 + .0004, abs(rip))) * step(deep, .026), .85 * (1. - smoothstep(.006, .026, length(vec2(rip, (deep - .013) * .8)) + (fine - .5) * .018)));
    // Vôi nằm chủ yếu trong mảng xơ vữa, sát đáy: khoảng 7% mặt cắt của mảng ở người thận khoẻ, 17% ở người bệnh thận mạn (Pelisek và cộng sự 2010).
    // Trong áo giữa chỉ có vài phiến mỏng chạy dọc màng đàn hồi trong (Lanzer và cộng sự 2014).
    float lump = mist(at * 7. + .55) + .1 * max(0., 1. + layer / .8), limit = mix(.665, .565, uHard), bone = smoothstep(limit, limit + .03, lump) * smoothstep(.004, .009, below) * step(layer, 0.);
    float plate = mist(vec2(at.x * 2.4, at.y * .5 + v_at.x * 1.4) + .13), chalk = max(bone, uHard * smoothstep(.53, .57, plate) * smoothstep(.13, .17, layer) * (1. - smoothstep(.28, .34, layer)));
    tone *= 1. - .4 * smoothstep(limit - .05, limit, lump) * smoothstep(.002, .008, below) * step(layer, 0.);          // viền sẫm quanh cục vôi, để tách khỏi lõi mỡ
    tone = mix(tone, uLime * (.74 + .34 * fine), chalk * .95);
    diffuseColor.rgb = mix(tone, uBlood, uTear * torn * step(layer, .02));`;

  class OpenVessel {
    // live: {uBeat, uTime, uPress, uHarm, uHard} dùng chung với cảnh: nhịp tim, sức ép, lớp lót bị hại, thành mạch bị cứng.
    constructor(T, {curve, from, to, outer, wall, view, half, plaque, flow = () => 0, live, cloud}) {
      Object.assign(this, {T, curve, from, to, outer, wall, half, plaque});
      this.length = curve.getLength();
      const NS = this.NS = 150, NP = this.NP = 64, NK = this.NK = 16;
      const viewDir = new T.Vector3(...view).normalize();
      this.rows = Array.from({length: NS + 1}, (_, i) => {
        const s = mix(from, to, i / NS), u = clamp(s / this.length), p = curve.getPointAt(u), t = curve.getTangentAt(u);
        const e1 = viewDir.clone().addScaledVector(t, -viewDir.dot(t)).normalize(), e2 = new T.Vector3().crossVectors(t, e1);
        const edge = Math.min(i, NS - i) / NS;
        return {s, p, t, e1, e2, half: half * Math.sqrt(clamp(edge / .3)) * (edge > 0 ? 1 : 0), outer: outer(s), wall: wall(s)};
      });
      const grid = (a, b, flip) => {
        const index = [];
        for (let i = 0; i < a; i += 1) for (let j = 0; j < b; j += 1) {
          const p = i * (b + 1) + j, q = p + b + 1;
          index.push(...(flip ? [p, p + 1, q, q, p + 1, q + 1] : [p, q, p + 1, q, q + 1, p + 1]));
        }
        return index;
      };
      const make = (across, flip, options, more = {}, own = {}) => {
        const g = new T.BufferGeometry(), n = (NS + 1) * (across + 1);
        g.setAttribute('position', new T.BufferAttribute(new Float32Array(n * 3), 3));
        g.setAttribute('color', new T.BufferAttribute(new Float32Array(n * 3), 3));
        const axis = new Float32Array(n * 4);                                    // tâm của mạch tại đó, và quãng đường tới tim
        this.rows.forEach(({s, p}, i) => { for (let j = 0; j <= across; j += 1) axis.set([p.x, p.y, p.z, flow(s)], (i * (across + 1) + j) * 4); });
        g.setAttribute('axis', new T.BufferAttribute(axis, 4));
        for (const [name, size] of Object.entries(more)) g.setAttribute(name, new T.BufferAttribute(new Float32Array(n * size), size));
        g.setIndex(grid(NS, across, flip));
        const {paint = '', ...look} = options;
        return new T.Mesh(g, tinted(T, {vertexColors: true, side: T.DoubleSide, roughness: .42, clearcoat: .5, clearcoatRoughness: .3,
          move: 'float swell = uPress * (1. - .85 * min(1., uHard * 1.3)) * beatAt(axis.w); transformed = axis.xyz + (transformed - axis.xyz) * (1. + swell);', ...look}, {axis: 4, ...more}, {...live, ...own}, paint));
      };
      const hard = `float lime = uHard * smoothstep(.15, .6, sin(v_at.y * 61. + sin(v_at.x * 90.) * 2.) * sin(v_at.z * 74. + v_at.y * 33.));
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.93, .90, .80), lime * .85);`;
      const press = 'diffuseColor.rgb += vec3(.55, .16, .05) * uPress * 7. * beatAt(v_axis.w);';
      this.shell = make(NP, false, {paint: press});
      this.lining = make(NP, true, {roughness: .35, paint: `float torn = smoothstep(.2, .75, sin(v_at.y * 47. + sin(v_at.z * 71.) * 2.2) * sin(v_at.x * 83. + v_at.y * 29.) + uHarm * .55 - .2) * uHarm;
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.42, .035, .03), torn * .75);${hard}${press}`});
      this.color = {};
      for (const [key, hex] of Object.entries({red: '#c5281f', adventitia: '#dba793', media: '#b4483c', intima: '#f1d5c4', lining: '#dc8d7f', cap: '#f4e4cf',
        fat: '#e9c45c', fatDark: '#b98431', lime: '#fbf7ea', blood: '#7d1014'})) this.color[key] = new T.Color(hex);
      const own = {uCloud: cloud, uTearAt: {value: plaque ? plaque.crack : 0}, uTear: this.tear = {value: 0}};
      for (const key of ['intima', 'media', 'adventitia', 'lining', 'cap', 'fat', 'fatDark', 'lime', 'blood']) own['u' + key[0].toUpperCase() + key.slice(1)] = {value: this.color[key]};
      const cut = {vertexColors: false, roughness: .55, clearcoat: .3, relief: '.0016 * mist(v_cut.zw * 20.) * (1. - smoothstep(-.1, .1, v_cut.x))', paint: CUT};
      this.faces = [true, false].map(flip => make(NK, flip, cut, {cut: 4}, own));
      this.group = new T.Group();
      this.group.add(this.shell, this.lining, ...this.faces);
      // Hai đầu đoạn mở: một đĩa màu máu sẫm, như lòng mạch đi tiếp vào chỗ tối, để không nhìn xuyên ra phía sau
      const ends = [], disc = [];
      for (const {p, e1, e2, outer} of [this.rows[0], this.rows[NS]]) {
        const middle = ends.length / 3; ends.push(...p.toArray());
        for (let j = 0; j < 32; j += 1) { const a = j / 32 * TAU; ends.push(...p.clone().addScaledVector(e1, Math.cos(a) * outer * .97).addScaledVector(e2, Math.sin(a) * outer * .97).toArray()); disc.push(middle, middle + 1 + j, middle + 1 + (j + 1) % 32); }
      }
      const cap = new T.BufferGeometry(); cap.setAttribute('position', new T.BufferAttribute(Float32Array.from(ends), 3)); cap.setIndex(disc);
      this.shell.add(new T.Mesh(cap, new T.MeshBasicMaterial({color: '#3f0c0d', side: T.DoubleSide})));
      if (plaque) this.round = this.slice({...live, ...own});
      this.grow = -1;
      this.shape(0, 0);
    }

    // Lát cắt ngang ngay chỗ mảng xơ vữa sẽ nứt, cũng là chỗ hẹp nhất, tách ra bên cạnh để thấy lòng mạch còn lại bao nhiêu. Cùng số đo, cùng cách tô với mặt cắt dọc.
    // Nhìn từ trên xuống: bên phải của lát là bên phải của mặt cắt dọc, phía dưới của lát là phía gần người xem.
    slice(uniforms) {
      const {T, plaque} = this, NA = 120, NR = 16, group = new T.Group(), plain = (n, size) => new T.BufferAttribute(new Float32Array(n * size), size);
      const face = new T.BufferGeometry(), index = [], n = (NA + 1) * (NR + 1); face.setAttribute('position', plain(n, 3)); face.setAttribute('normal', plain(n, 3)); face.setAttribute('cut', plain(n, 4));
      for (let i = 0; i < NA; i += 1) for (let j = 0; j < NR; j += 1) { const k = i * (NR + 1) + j, q = k + NR + 1; index.push(k, k + 1, q, q, k + 1, q + 1); } face.setIndex(index);
      const pool = new T.BufferGeometry(), fan = [], m = NA + 2; pool.setAttribute('position', plain(m, 3)); pool.setAttribute('normal', plain(m, 3)); pool.setAttribute('spot', plain(m, 3)); for (let i = 0; i < NA; i += 1) fan.push(0, i + 1, i + 2); pool.setIndex(fan);
      for (const g of [face, pool]) { const at = g.attributes.normal; for (let i = 0; i < at.count; i += 1) at.setXYZ(i, 0, 0, 1); }
      const band = new T.BufferGeometry(), strip = []; band.setAttribute('position', plain((NA + 1) * 2, 3)); band.setAttribute('normal', plain((NA + 1) * 2, 3)); for (let i = 0; i < NA; i += 1) strip.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 2, i * 2 + 1, i * 2 + 3); band.setIndex(strip);
      this.uPlug = {value: 0};
      const wall = new T.Mesh(face, tinted(T, {side: T.DoubleSide, roughness: .5, clearcoat: .4, relief: '.0012 * mist(v_cut.zw * 20.)'}, {cut: 4}, uniforms, CUT));
      const blood = new T.Mesh(pool, tinted(T, {side: T.DoubleSide, roughness: .32, clearcoat: .8}, {spot: 3}, {uTime: uniforms.uTime, uCloud: uniforms.uCloud, uPlug: this.uPlug}, `
        // Máu chảy xuyên qua lát cắt: hồng cầu hiện ra rồi đi qua. spot: vị trí trong lát, và cách miệng chỗ nứt bao xa
        vec2 g = v_spot.xy / .0050; float cells = 0.; for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) { vec2 o = floor(g) + vec2(float(i), float(j)); vec3 h = chance(o); float far = length(g - o - .2 - .6 * h.xy), on = .5 + .5 * sin(uTime * (2.2 + 2. * h.z) + h.x * 40.); cells = max(cells, (1. - smoothstep(.40, .52, far)) * on * (.62 + .38 * smoothstep(.0, .30, far))); }
        diffuseColor.rgb = mix(vec3(.30, .018, .022), vec3(.80, .13, .09), cells);
        float clot = smoothstep(.0, .16, uPlug * 1.12 - v_spot.z + .22 * (mist(v_spot.xy * 21.) - .5)); diffuseColor.rgb = mix(diffuseColor.rgb, mix(vec3(.085, .006, .010), vec3(.34, .11, .09), .8 * smoothstep(.58, .74, mist(v_spot.xy * vec2(46., 17.)))), clot);`));
      const side = new T.Mesh(band, new T.MeshPhysicalMaterial({color: '#c2543f', roughness: .45, clearcoat: .5, side: T.DoubleSide}));
      group.add(wall, blood, side); Object.assign(this, {NA, NR, disc: {face, pool, band}}); return group;
    }

    across(grow) {
      const {NA, NR, plaque, disc: {face, pool, band}} = this, s = plaque.crack, outer = this.outer(s), {free, radius, shift} = this.bore(s, grow), at = plaque.angle, cx = -shift * Math.cos(at), cy = -shift * Math.sin(at), {position: p, cut} = face.attributes, thick = outer * .42;
      const lip = [(free - 2 * shift) * Math.cos(at), (free - 2 * shift) * Math.sin(at)], flat = (a, b) => [b, -a, 0];          // chỗ mảng xơ vữa dày nhất chạm lòng mạch: máu đông mọc từ đây
      pool.attributes.position.setXYZ(0, ...flat(cx, cy)); pool.attributes.spot.setXYZ(0, cy, -cx, Math.hypot(cx - lip[0], cy - lip[1]) / (2 * radius));
      for (let i = 0; i <= NA; i += 1) {
        const angle = i / NA * TAU, c = Math.cos(angle), d = Math.sin(angle), a0 = cx + radius * c, b0 = cy + radius * d;
        for (let j = 0; j <= NR; j += 1) { const t = j / NR, a = mix(a0, outer * c, t), b = mix(b0, outer * d, t), k = i * (NR + 1) + j; p.setXYZ(k, ...flat(a, b)); cut.setXYZW(k, (Math.hypot(a, b) - free) / (outer - free), Math.hypot(a - a0, b - b0), plaque.crack - a * Math.sin(at) + b * Math.cos(at), a * Math.cos(at) + b * Math.sin(at)); }
        pool.attributes.position.setXYZ(i + 1, ...flat(a0, b0)); pool.attributes.spot.setXYZ(i + 1, b0, -a0, Math.hypot(a0 - lip[0], b0 - lip[1]) / (2 * radius));
        const x = outer * d, y = -outer * c; band.attributes.position.setXYZ(i * 2, x, y, 0); band.attributes.position.setXYZ(i * 2 + 1, x, y, -thick); for (const k of [0, 1]) band.attributes.normal.setXYZ(i * 2 + k, d, -c, 0);
      }
      for (const g of [face, pool, band]) for (const name of Object.keys(g.attributes)) g.attributes[name].needsUpdate = true;
      for (const g of [face, pool, band]) g.computeBoundingSphere();
    }

    // Bấm vào lát cắt: đang chỉ vào lớp nào
    layerAt(point) {
      const {x, y} = this.round.worldToLocal(point.clone()), a = -y, b = x, {plaque} = this, outer = this.outer(plaque.crack), {free, radius, shift} = this.bore(plaque.crack), r = Math.hypot(a, b), deep = Math.hypot(a + shift * Math.cos(plaque.angle), b + shift * Math.sin(plaque.angle)) - radius;
      if (deep < 0) return this.uPlug.value > .6 ? ['Cục máu đông trong lòng mạch', 'Occlusive thrombus'] : ['Lòng mạch còn lại', 'Residual lumen'];
      if (r < free) return deep < .0055 ? ['Vỏ xơ của mảng xơ vữa', 'Fibrous cap'] : ['Lõi mỡ của mảng xơ vữa', 'Lipid-rich necrotic core'];
      const layer = (r - free) / (outer - free); return layer < .16 ? ['Lớp lót lòng mạch', 'Intima'] : layer < .67 ? ['Lớp cơ trơn', 'Tunica media'] : ['Lớp áo ngoài', 'Adventitia'];
    }

    // Lòng mạch tại một vị trí: bán kính và độ lệch tâm (mảng xơ vữa đẩy lòng mạch sang phía đối diện).
    bore(s, grow = this.grow) {
      const free = this.outer(s) - this.wall(s), plaque = this.plaque;
      if (!plaque || !grow) return {free, radius: free, shift: 0};
      const x = (s - plaque.at) / plaque.length, bump = Math.exp(-(x ** 4)) * (1 - .18 * Math.sin(x * 5 + 1) * (Math.abs(x) < 1.2 ? 1 : 0));
      const radius = free * (1 - plaque.narrow * grow * clamp(bump));
      return {free, radius, shift: free - radius};
    }

    shape(grow, crack) {
      if (grow === this.grow && crack === this.crack) return;
      this.grow = grow; this.crack = crack; this.tear.value = crack;
      const {rows, NS, NP, NK, color, plaque} = this, at = plaque ? plaque.angle : 0, tone = new this.T.Color();
      const set = (mesh, k, x, y, z, c) => { const g = mesh.geometry.attributes, i = k * 3; g.position.array[i] = x; g.position.array[i + 1] = y; g.position.array[i + 2] = z; g.color.array[i] = c.r; g.color.array[i + 1] = c.g; g.color.array[i + 2] = c.b; };
      for (let i = 0; i <= NS; i += 1) {
        const {s, p, e1, e2, half, outer} = rows[i], {free, radius, shift} = this.bore(s, grow);
        const cx = -shift * Math.cos(at), cy = -shift * Math.sin(at);
        const spot = (r, angle, ox, oy) => { const a = ox + r * Math.cos(angle), b = oy + r * Math.sin(angle); return [p.x + e1.x * a + e2.x * b, p.y + e1.y * a + e2.y * b, p.z + e1.z * a + e2.z * b, a, b]; };
        for (let j = 0; j <= NP; j += 1) {
          const angle = mix(half, TAU - half, j / NP), k = i * (NP + 1) + j;
          const [x, y, z] = spot(outer, angle, 0, 0);
          set(this.shell, k, x, y, z, color.red);
          const [u, v, w, a, b] = spot(radius, angle, cx, cy), gap = free - Math.hypot(a, b);
          tone.copy(color.lining).lerp(color.cap, clamp(gap / (free * .5)) * .75);
          if (gap > free * .25) tone.lerp(color.fat, .35 * clamp(noise(s * 90, angle * 3, 2) + .4));
          if (crack && plaque) {
            const d = Math.hypot((s - plaque.crack) / .055, Math.atan2(Math.sin(angle - at), Math.cos(angle - at)) / .5) + rough(s * 60, angle * 4, 1) * .5;
            tone.lerp(color.blood, clamp((1 - d) * 3) * crack);
          }
          if (plaque && plaque.branch) {     // miệng động mạch cảnh ngoài: một lỗ sẫm trên thành
            const d = Math.hypot((s - plaque.branch.s) / plaque.branch.size, Math.atan2(Math.sin(angle - plaque.branch.angle), Math.cos(angle - plaque.branch.angle)) / .8);
            tone.lerp(color.blood, clamp((1.05 - d) * 5) * .85);
          }
          set(this.lining, k, u, v, w, tone);
        }
        [half, TAU - half].forEach((angle, side) => {
          const inner = spot(radius, angle, cx, cy), rim = spot(outer, angle, 0, 0);
          for (let j = 0; j <= NK; j += 1) {
            const t = j / NK, a = mix(inner[3], rim[3], t), b = mix(inner[4], rim[4], t), r = Math.hypot(a, b), {position: at, cut} = this.faces[side].geometry.attributes, k = i * (NK + 1) + j;
            at.setXYZ(k, mix(inner[0], rim[0], t), mix(inner[1], rim[1], t), mix(inner[2], rim[2], t));
            cut.setXYZW(k, (r - free) / (outer - free), Math.hypot(a - inner[3], b - inner[4]), s, r); cut.needsUpdate = true;
          }
        });
      }
      if (this.round) this.across(grow);
      for (const mesh of this.group.children) {
        mesh.geometry.attributes.position.needsUpdate = mesh.geometry.attributes.color.needsUpdate = true;
        mesh.geometry.computeVertexNormals();
        mesh.geometry.computeBoundingSphere();
      }
    }

    // Một điểm trong lòng mạch: s dọc theo mạch, góc, và phần bán kính (0 tâm, 1 sát thành).
    inside(target, s, angle, part) {
      const f = clamp((s - this.from) / (this.to - this.from)) * this.NS, i = Math.min(Math.floor(f), this.NS - 1), k = f - i, A = this.rows[i], B = this.rows[i + 1];
      const {radius, shift} = this.bore(s), at = this.plaque ? this.plaque.angle : 0;
      const a = -shift * Math.cos(at) + radius * part * Math.cos(angle), b = -shift * Math.sin(at) + radius * part * Math.sin(angle);
      return target.set(mix(A.p.x, B.p.x, k) + mix(A.e1.x, B.e1.x, k) * a + mix(A.e2.x, B.e2.x, k) * b, mix(A.p.y, B.p.y, k) + mix(A.e1.y, B.e1.y, k) * a + mix(A.e2.y, B.e2.y, k) * b,
        mix(A.p.z, B.p.z, k) + mix(A.e1.z, B.e1.z, k) * a + mix(A.e2.z, B.e2.z, k) * b);
    }

    // Một điểm trên mặt cắt của mảng xơ vữa: part chạy từ mép lòng mạch (0) tới đáy mảng (1). Nhãn chỉ vào đây.
    core(target, s, part = .5) {
      const {half} = this.row(s), {free, radius, shift} = this.bore(s), at = this.plaque.angle, angle = Math.cos(at - half) > Math.cos(at + half) ? half : TAU - half;
      return this.put(target, s, mix(radius * Math.cos(angle) - shift * Math.cos(at), free * Math.cos(angle), part), mix(radius * Math.sin(angle) - shift * Math.sin(at), free * Math.sin(angle), part));
    }

    // Một điểm trong bề dày thành mạch, ở mặt cắt đối diện mảng xơ vữa: 0 là nội mạc, 1 là mép ngoài.
    rim(target, s, deep) {
      const {half, outer, wall} = this.row(s), at = this.plaque.angle, angle = Math.cos(at - half) > Math.cos(at + half) ? TAU - half : half, r = outer - wall * (1 - deep);
      return this.put(target, s, r * Math.cos(angle), r * Math.sin(angle));
    }

    row(s) { return this.rows[Math.round(clamp((s - this.from) / (this.to - this.from)) * this.NS)]; }

    put(target, s, a, b) { const {p, e1, e2} = this.row(s); return target.copy(p).addScaledVector(e1, a).addScaledVector(e2, b); }
  }

  // Hồng cầu: đĩa lõm hai mặt, theo công thức Evans và Fung.
  function redcell(T, size) {
    const profile = [];
    for (let i = 0; i <= 10; i += 1) { const r = i / 10; profile.push(new T.Vector2(r * size, .5 * size * Math.sqrt(1 - r * r) * (.21 + 2 * r * r - 1.12 * r ** 4))); }
    for (let i = 9; i >= 0; i -= 1) profile.push(new T.Vector2(profile[i].x, -profile[i].y));
    return new T.LatheGeometry(profile, 16);
  }

  // Hồng cầu: đĩa lõm hai mặt, trôi theo lòng mạch; chỗ hẹp thì chạy nhanh hơn vì cùng một lượng máu phải đi qua.
  class Cells {
    constructor(T, vessel, count, size, seed) {
      this.T = T; this.vessel = vessel; this.count = count;
      this.mesh = new T.InstancedMesh(redcell(T, size), new T.MeshPhysicalMaterial({color: '#d2201c', roughness: .38, clearcoat: .4, transparent: true}), count);
      this.mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
      this.mesh.frustumCulled = false;
      let r = seed;
      const random = () => { r = (r * 16807) % 2147483647; return r / 2147483647; };
      this.cells = Array.from({length: count}, () => ({s: mix(vessel.from, vessel.to, random()), angle: random() * TAU, part: Math.sqrt(random()) * .82, spin: random() * TAU, turn: random() * 2 - 1, pace: .8 + random() * .5, rest: random()}));
      this.at = new T.Vector3(); this.m = new T.Matrix4(); this.q = new T.Quaternion(); this.axis = new T.Vector3(); this.one = new T.Vector3(1, 1, 1);
    }

    // stop: vị trí bị tắc (hồng cầu dồn lại phía trước); speed: đơn vị/giây ở chỗ lòng mạch bình thường.
    step(dt, speed, stop = Infinity) {
      const {vessel} = this, wide = vessel.outer(vessel.from) - vessel.wall(vessel.from), end = Math.min(vessel.to, stop);
      this.cells.forEach((cell, i) => {
        const narrow = vessel.bore(cell.s).radius / wide, jam = stop - cell.rest * .16 - .02;
        const pull = stop === Infinity ? 1 : clamp((jam - cell.s) / .05);
        cell.s += dt * speed * cell.pace * clamp(1 / (narrow * narrow), 1, 3.6) * (1 - .45 * cell.part) * pull;
        if (cell.s > end) cell.s = vessel.from + (cell.s - end) % (end - vessel.from);          // mạch vừa tắc: hạt nào đang ở quá chỗ tắc thì rải lại phía trước, không dồn về một hàng
        cell.spin += dt * cell.turn * (1.5 + 2 / narrow) * (.15 + .85 * pull);
        const edge = Math.min(cell.s - vessel.from, vessel.to - cell.s) / .06;
        vessel.inside(this.at, cell.s, cell.angle + Math.sin(cell.spin) * .12, cell.part);
        this.axis.set(Math.sin(cell.spin), Math.cos(cell.spin * .7), Math.sin(cell.spin * 1.3 + 1)).normalize();
        this.q.setFromAxisAngle(this.axis, cell.spin);
        this.one.setScalar(clamp(edge) || .001);
        this.mesh.setMatrixAt(i, this.m.compose(this.at, this.q, this.one));
      });
      this.mesh.instanceMatrix.needsUpdate = true;
    }
  }

  // Thứ có hại trôi trong máu: màu và hình khối trong lòng mạch, và màu khi nhìn cả cơ thể.
  const AGENTS = {
    fat: {glow: '#ffd35c', color: '#ffc928', size: .0058, shape: 'drop'}, sugar: {glow: '#eef7ff', color: '#ffffff', size: .0076, shape: 'crystal'},
    smoke: {glow: '#b6afbf', color: '#1b181f', size: .0068, shape: 'soot'}, dust: {glow: '#d9c08f', color: '#6e5a3d', size: .0062, shape: 'soot'},
    inflame: {glow: '#ff8f52', color: '#ff7a33', size: .0060, shape: 'drop'}, salt: {glow: '#9fdcff', color: '#a9e2ff', size: .0062, shape: 'crystal'},
    hormone: {glow: '#e79bff', color: '#d86bff', size: .0060, shape: 'drop'}, blood: {glow: '#e8392c', color: '#d2201c', size: .007, shape: 'drop'},
    clot: {glow: '#ff9b6a', color: '#7d1014', size: .01, shape: 'soot'}, alcohol: {glow: '#d8ecff', color: '#cfe6ff', size: .0060, shape: 'drop'},
  };
  const own = (seed, kind) => lots(seed + 13 * Object.keys(AGENTS).indexOf(kind));          // mỗi thứ rải một kiểu, nếu không thì hạt thứ này nằm đúng trong hạt thứ kia
  // drop: giọt mỡ, hormone; crystal: tinh thể đường, muối; soot: muội than lởm chởm.
  function speck(T, shape, size) {
    if (shape === 'crystal') return new T.BoxGeometry(size, size * .84, size * .66);
    const g = new T.SphereGeometry(size * .58, 14, 10);
    if (shape === 'soot') {
      const spots = g.getAttribute('position');
      for (let i = 0; i < spots.count; i += 1) { const [x, y, z] = [spots.getX(i), spots.getY(i), spots.getZ(i)], k = 1 + .55 * noise(x / size * 6 + 1, y / size * 6 + 3, z / size * 6); spots.setXYZ(i, x * k, y * k, z * k); }
      g.computeVertexNormals();
    }
    return g;
  }
  // Trôi cùng hồng cầu trong đoạn mạch đang mở; một phần tấp vào chỗ mảng xơ vữa rồi chui vào thành mạch.
  class Agents {
    constructor(T, vessel, kind, count = 170) {
      const {color, size, shape} = AGENTS[kind], random = own(41, kind);
      Object.assign(this, {vessel, count});
      this.mesh = new T.InstancedMesh(speck(T, shape, size), new T.MeshPhysicalMaterial({color, roughness: .3, clearcoat: .6, emissive: color, emissiveIntensity: .22}), count);
      this.mesh.instanceMatrix.setUsage(T.DynamicDrawUsage); this.mesh.frustumCulled = false;
      this.items = Array.from({length: count}, () => ({s: mix(vessel.from, vessel.to, random()), angle: random() * TAU, part: Math.sqrt(random()) * .85, spin: random() * TAU, pace: .75 + random() * .5, stays: random() < .5, sunk: 0, rank: random(), rest: random(), size: .55 + random() * .7}));
      this.tools = {at: new T.Vector3(), m: new T.Matrix4(), q: new T.Quaternion(), axis: new T.Vector3(.6, .7, .4).normalize(), one: new T.Vector3()};
    }

    // dose: 0 không có, 1 rất nhiều.
    step(dt, speed, dose) {
      const {vessel, tools: {at, m, q, axis, one}} = this, {plaque} = vessel, home = plaque ? plaque.at : 0, reachOf = plaque ? plaque.length * 1.5 : 0;
      this.items.forEach((it, i) => {
        const gap = Math.abs(it.s - home - (it.rest - .5) * plaque.length), sticking = it.stays && gap < reachOf;
        if (sticking) {
          const turn = Math.atan2(Math.sin(plaque.angle + (it.rest - .5) * 1.3 - it.angle), Math.cos(plaque.angle + (it.rest - .5) * 1.3 - it.angle));
          it.angle += turn * Math.min(1, dt * 1.6); it.part += (1.02 - it.part) * Math.min(1, dt * 1.5);
          if (gap < .02 || it.part > .97) it.sunk += dt / 1.6;
        }
        it.s += dt * speed * it.pace * (sticking ? clamp(1 - it.part * .98, .04, 1) : 1); it.spin += dt * (sticking ? .4 : 1.6);
        if (it.s > vessel.to || it.sunk >= 1) { it.s = vessel.from; it.angle = it.rest * TAU; it.part = .2 + it.rank * .6; it.sunk = 0; }
        vessel.inside(at, it.s, it.angle, it.part);
        const edge = clamp(Math.min(it.s - vessel.from, vessel.to - it.s) / .05);
        one.setScalar((it.rank < dose ? it.size * edge * (1 - ease(it.sunk)) : 0) || .0001);
        this.mesh.setMatrixAt(i, m.compose(at, q.setFromAxisAngle(axis, it.spin), one));
      });
      this.mesh.instanceMatrix.needsUpdate = true;
    }
  }

  // Hạt nhỏ vẽ như ảnh luôn quay về phía người xem, nên trăm hạt vẫn nhẹ: puff là cuộn khói mềm, cell là hồng cầu lõm giữa,
  // drop là giọt có khối. Ma trận của mỗi hạt chỉ mang vị trí, cỡ (cột 1) và độ rõ (cột 2).
  const LOOKS = {
    puff: `float r = length(vP), turn = vSeed.x * 6.28 + uTime * (vSeed.y - .5) * .9; vec2 q = mat2(cos(turn), -sin(turn), sin(turn), cos(turn)) * vP;
      float big = texture2D(uCloud, q * .30 + vSeed * 3.).r, fine = texture2D(uCloud, q * .85 + vSeed.yx * 5.).r, thick = smoothstep(1., .1, r + (big - .5) * 1.1) * (.30 + .95 * fine);
      gl_FragColor = vec4(mix(uColor * .42, uColor, clamp(big * .7 + fine * .5, 0., 1.)), clamp(thick, 0., 1.) * vRise * .62);`,
    cell: `float turn = vSeed.x * 6.28 + uTime * (.4 + vSeed.y), tilt = .34 + .66 * abs(cos(vSeed.y * 6.28 + uTime * 1.7)); vec2 q = mat2(cos(turn), -sin(turn), sin(turn), cos(turn)) * vP; q.y /= tilt;
      float r = length(q); if (r > 1.) discard;
      float rim = smoothstep(.12, .62, r) * (1. - smoothstep(.80, 1., r) * .55), lit = .72 + .40 * dot(vP, vec2(-.55, .75));
      gl_FragColor = vec4(uColor * (.46 + .66 * rim) * lit + vec3(.24, .10, .08) * smoothstep(.66, .80, r) * smoothstep(.95, .82, r) * lit, smoothstep(1., .90, r) * vRise);`,
    drop: `float r = length(vP) / .56, halo = exp(-dot(vP, vP) * 5.5) * .34; vec3 tint = uColor; float solid = 0.;
      if (r < 1.) { vec3 n = vec3(vP / .56, sqrt(1. - r * r)); float lit = .38 + .72 * max(dot(n, normalize(vec3(-.5, .72, .62))), 0.); solid = smoothstep(1., .84, r);
        tint = uColor * lit + vec3(.75) * pow(max(dot(n, normalize(vec3(-.3, .45, .9))), 0.), 34.); }
      gl_FragColor = vec4(tint, max(solid, halo) * vRise);`,
  };
  function motes(T, look, color, count, cloud, random) {
    const quad = new T.BufferGeometry(), material = new T.ShaderMaterial({transparent: true, depthTest: false, depthWrite: false,
      uniforms: {uColor: {value: new T.Color(color).convertLinearToSRGB()}, uTime: {value: 0}, uCloud: cloud},
      vertexShader: `attribute vec2 seed; varying vec2 vP, vSeed; varying float vRise;
        void main() { vP = position.xy; vSeed = seed; vRise = instanceMatrix[1].y; vec4 at = modelViewMatrix * vec4(instanceMatrix[3].xyz, 1.); at.xy += position.xy * instanceMatrix[0].x; gl_Position = projectionMatrix * at; }`,
      fragmentShader: `uniform vec3 uColor; uniform float uTime; uniform sampler2D uCloud; varying vec2 vP, vSeed; varying float vRise; void main() { ${LOOKS[look]} }`});
    quad.setAttribute('position', new T.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); quad.setIndex([0, 1, 2, 0, 2, 3]);
    quad.setAttribute('seed', new T.InstancedBufferAttribute(Float32Array.from({length: count * 2}, random), 2));
    const mesh = new T.InstancedMesh(quad, material, count);
    mesh.renderOrder = 12; mesh.frustumCulled = false;
    return mesh;
  }

  // Đường đi trên cả cơ thể, từ cơ quan bị bệnh theo dòng máu: tới đâu thì hạt trôi theo tới đó. Trong đường thở là khói, đi tới đáy phổi thì loãng dần.
  const BITS = 460, ROOM = .036;                                         // mỗi đường chia làm bấy nhiêu đoạn; lòng một tĩnh mạch vừa
  class Trail {
    constructor(T, points, kind, cloud, {air = false, beds = [], thin = 0} = {}) {          // thin: chỉ chừng ấy hồng cầu, không có vệt sáng
      const {glow} = AGENTS[kind], random = own(97, kind), look = air ? 'puff' : kind === 'blood' ? 'cell' : 'drop', count = thin || {puff: 90, cell: 220, drop: 220}[look], radius = air ? .055 : .017;
      Object.assign(this, {front: 0, alpha: 0, air, beds});
      const marks = points.map(p => p.isVector3 ? p : new T.Vector3(...p));
      this.curve = new T.CatmullRomCurve3(marks, false, 'centripetal');
      this.curve.arcLengthDivisions = 700;
      this.length = this.curve.getLength();
      // Lòng mạch ở mỗi chỗ rộng bao nhiêu: buồng tim và động mạch chủ rộng gấp mấy lần động mạch cảnh. Chỗ rộng thì hạt toả ra và trôi chậm lại.
      const spot = new T.Vector3(), raw = Array.from({length: BITS + 1}, (_, i) => { this.curve.getPointAt(i / BITS, spot); let best = marks[0], gap = Infinity; for (const p of marks) { const d = p.distanceToSquared(spot); if (d < gap) { gap = d; best = p; } } return best.room || ROOM; });
      this.rooms = raw.map((_, i) => { let sum = 0, n = 0; for (let k = Math.max(0, i - 9); k <= Math.min(BITS, i + 9); k += 1) { sum += raw[k]; n += 1; } return Math.min(sum / n, raw[i] * 1.3); });
      const slow = this.rooms.map(r => clamp(r / ROOM, .7, 3)), whole = slow.reduce((a, b) => a + b, 0);
      this.places = []; let run = 0, k = 0;                                // places[k]: hạt đi được k phần thời gian thì đang ở đâu trên đường
      for (let i = 0; i <= BITS; i += 1) { run += slow[i] / whole; while (k <= BITS && k / BITS <= run + 1e-9) { this.places[k] = i / BITS; k += 1; } }
      while (k <= BITS) { this.places[k] = 1; k += 1; }
      this.uniforms = {uColor: {value: new T.Color(glow)}, uFront: {value: 0}, uAlpha: {value: 0}, uTime: {value: 0}, uLength: {value: this.length}, uBeds: {value: [0, 1].map(i => beds[i] || new T.Vector4(0, 99, 0, 1))}};
      const tube = new T.TubeGeometry(this.curve, BITS, radius, 8, false);
      tube.setAttribute('room', new T.BufferAttribute(Float32Array.from({length: (BITS + 1) * 9}, (_, i) => this.rooms[Math.floor(i / 9)]), 1));
      this.line = new T.Mesh(tube, new T.ShaderMaterial({
        transparent: true, depthTest: false, depthWrite: false, uniforms: this.uniforms,
        vertexShader: 'attribute float room; varying float vU, vRoom; varying vec3 vN, vV, vP; void main() { vec4 p = modelViewMatrix * vec4(position, 1.); vU = uv.x; vRoom = room; vP = position; vN = normalMatrix * normal; vV = -p.xyz; gl_Position = projectionMatrix * p; }',
        fragmentShader: `uniform vec3 uColor; uniform vec4 uBeds[2]; uniform float uFront, uAlpha, uTime, uLength; varying float vU, vRoom; varying vec3 vN, vV, vP;
          void main() { float soft = pow(abs(dot(normalize(vN), normalize(vV))), 1.6), here = vU * uLength, tip = uFront * uLength;
            float on = 1. - smoothstep(tip - .04, tip, here), head = exp(-max(tip - here, 0.) * 3.5) * step(uFront, .999), run = .5 + .5 * sin(here * 9. - uTime * 6.);
            float bed = 1. - smoothstep(.034, .055, vRoom); for (int i = 0; i < 2; i++) bed *= smoothstep(.3, 1., distance(vP, uBeds[i].xyz) / uBeds[i].w);
            gl_FragColor = vec4(uColor * (1. + head * .5), uAlpha * on * soft * bed * (.16 + .20 * run + .55 * head)); }`,
      }));
      this.line.renderOrder = 11; this.line.frustumCulled = false; this.line.visible = !air && !thin;
      this.motes = motes(T, look, glow, count, cloud, random);
      const cell = look === 'cell'; this.most = cell ? 1 : .68;
      this.items = Array.from({length: count}, (_, i) => ({at: (i + random()) / count, size: cell ? .017 + random() * .010 : .022 + random() ** 2 * .026, pace: .82 + random() * .36, side: new T.Vector3(random() - .5, random() - .5, random() - .5)}));
      for (const {side} of this.items) air ? side.multiplyScalar(.10) : side.setLength(random() ** .45);
      this.at = new T.Vector3(); this.m = new T.Matrix4();
      this.group = new T.Group(); this.group.add(this.line, this.motes); this.group.visible = false;
    }

    // front: đã chạy tới đâu (0 tới 1); alpha: độ rõ; near: máy quay lại gần thì hạt nhỏ đi, để nằm lọt trong lòng mạch chứ không như chuỗi hạt đeo ngoài.
    step(time, front, alpha, near = 1) {
      this.group.visible = alpha > .01 && front > .001;
      if (!this.group.visible) return;
      const {at, m, uniforms: u, length, air} = this;
      u.uFront.value = front; u.uAlpha.value = alpha; u.uTime.value = this.motes.material.uniforms.uTime.value = time;
      this.items.forEach((it, i) => {
        const turn = (it.at + time * (air ? .34 : .55) * it.pace / length) % 1, bit = Math.floor(turn * BITS), w = air ? turn : mix(this.places[bit], this.places[Math.min(BITS, bit + 1)], turn * BITS - bit), gone = Math.max(0, w - .55) / .45;
        this.curve.getPointAt(w, at);
        const wide = this.beds.reduce((sum, b) => sum + 20 * b.w * ease(1 - Math.hypot(at.x - b.x, at.y - b.y, at.z - b.z) / b.w), 0), room = this.rooms[Math.round(w * BITS)];
        const shrink = mix(near, Math.max(near, this.most), clamp(room / ROOM - 1));                // trong tim và động mạch chủ thì rộng chỗ, hạt không cần nhỏ đi
        at.addScaledVector(it.side, air ? .6 + 3.4 * gone : wide * .042 + room * shrink);
        const size = air ? mix(.055, .115, clamp(w * 3)) * (.7 + it.size * 12) * (1 + 1.1 * gone) : it.size * shrink, seen = w < front ? alpha * clamp(w * length / .15) * (air ? 1 - gone * gone : clamp((1 - w) * length / .12)) : 0;
        this.motes.setMatrixAt(i, m.set(size, 0, 0, at.x, 0, seen, 0, at.y, 0, 0, 1, at.z, 0, 0, 0, 1));
      });
      this.motes.instanceMatrix.needsUpdate = true;
    }
  }

  // Chia nhỏ và làm mịn một mảnh lưới thô (phép chia Loop): mỗi tam giác thành bốn, mép hở giữ nguyên đường mép. fields: số đi kèm từng
  // đỉnh (độ tối, loại...), đỉnh mới lấy trung bình hai đầu cạnh của nó.
  function refine({position, index, fields = {}}, rounds) {
    fields = {...fields};
    for (; rounds > 0; rounds -= 1) {
      const n = position.length / 3, edges = new Map(), near = Array.from({length: n}, () => new Set()), rim = Array.from({length: n}, () => []), made = [], faces = [];
      const key = (a, b) => a < b ? a * n + b : b * n + a, at = (i, k) => position[i * 3 + k];
      for (let i = 0; i < index.length; i += 3) for (let k = 0; k < 3; k += 1) {
        const a = index[i + k], b = index[i + (k + 1) % 3], c = index[i + (k + 2) % 3], id = key(a, b);
        near[a].add(b); near[b].add(a);
        if (!edges.has(id)) edges.set(id, {a, b, far: []});
        edges.get(id).far.push(c);
      }
      for (const {a, b, far} of edges.values()) if (far.length === 1) { rim[a].push(b); rim[b].push(a); }
      for (let i = 0; i < n; i += 1) {
        const [ring, own] = rim[i].length === 2 ? [rim[i], 1 / 8] : rim[i].length ? [[], 0] : [[...near[i]], near[i].size === 3 ? 3 / 16 : 3 / (8 * (near[i].size || 1))];
        for (let k = 0; k < 3; k += 1) made.push(at(i, k) * (1 - own * ring.length) + own * ring.reduce((sum, j) => sum + at(j, k), 0));
      }
      let next = n;
      for (const edge of edges.values()) {
        const {a, b, far} = edge; edge.id = next; next += 1;
        for (let k = 0; k < 3; k += 1) made.push(far.length === 2 ? (at(a, k) + at(b, k)) * 3 / 8 + (at(far[0], k) + at(far[1], k)) / 8 : (at(a, k) + at(b, k)) / 2);
      }
      for (let i = 0; i < index.length; i += 3) {
        const [a, b, c] = [index[i], index[i + 1], index[i + 2]], [p, q, r] = [key(a, b), key(b, c), key(c, a)].map(id => edges.get(id).id);
        faces.push(a, p, r, p, b, q, r, q, c, p, q, r);
      }
      for (const [key, old] of Object.entries(fields)) { const all = fields[key] = new Float32Array(next); all.set(old); for (const {a, b, id} of edges.values()) all[id] = (old[a] + old[b]) / 2; }
      position = Float32Array.from(made); index = Uint32Array.from(faces);
    }
    return {position, index, fields};
  }

  // Làm mịn vài mảnh của một nhóm lưới, như xương cổ hay quả tim: nhìn sát thì lưới gốc lộ góc cạnh. parts: [tên, số tam giác, ...] nối tiếp nhau.
  function smooth({position, index, fields, parts, ...rest}, wanted, rounds = 1) {
    const out = {position: [], index: []}, notes = Object.fromEntries(Object.keys(fields).map(key => [key, []])); let from = 0;
    const kept = parts.map(([name, count, ...more]) => {
      const own = new Map(), local = Uint32Array.from(index.subarray(from * 3, (from + count) * 3), v => own.has(v) ? own.get(v) : (own.set(v, own.size), own.size - 1)), ids = [...own.keys()];
      const old = {position: Float32Array.from(ids.flatMap(v => [position[v * 3], position[v * 3 + 1], position[v * 3 + 2]])), index: local, fields: Object.fromEntries(Object.entries(fields).map(([key, all]) => [key, Float32Array.from(ids, v => all[v])]))};
      const fine = wanted(name) ? refine(old, rounds) : old, first = out.position.length / 3;
      for (const v of fine.position) out.position.push(v);
      for (const v of fine.index) out.index.push(v + first);
      for (const [key, all] of Object.entries(fine.fields)) for (const v of all) notes[key].push(v);
      from += count;
      return [name, fine.index.length / 3, ...more];
    });
    return {...rest, position: Float32Array.from(out.position), index: Uint32Array.from(out.index), fields: Object.fromEntries(Object.entries(notes).map(([key, all]) => [key, Float32Array.from(all)])), parts: kept};
  }

  // Pháp tuyến của từng đỉnh, tam giác to thì góp nhiều.
  function facing(position, index) {
    const normal = new Float32Array(position.length);
    for (let i = 0; i < index.length; i += 3) {
      const a = index[i] * 3, b = index[i + 1] * 3, c = index[i + 2] * 3, ux = position[b] - position[a], uy = position[b + 1] - position[a + 1], uz = position[b + 2] - position[a + 2], vx = position[c] - position[a], vy = position[c + 1] - position[a + 1], vz = position[c + 2] - position[a + 2];
      const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
      for (const v of [a, b, c]) { normal[v] += x; normal[v + 1] += y; normal[v + 2] += z; }
    }
    for (let i = 0; i < normal.length; i += 3) { const size = Math.hypot(normal[i], normal[i + 1], normal[i + 2]) || 1; normal[i] /= size; normal[i + 1] /= size; normal[i + 2] /= size; }
    return normal;
  }

  // Là phẳng những chỗ gồ ghề của lưới gốc (đỉnh đầu, vai, eo) mà cả hình không co lại (phép Taubin). keep(x, y, z): 1 là giữ nguyên.
  function settle({position, index, ...rest}, keep, rounds) {
    const n = position.length / 3, held = Float32Array.from({length: n}, (_, i) => 1 - keep(position[i * 3], position[i * 3 + 1], position[i * 3 + 2], i)), sum = new Float32Array(n * 3), near = new Float32Array(n);
    position = position.slice();
    for (let turn = 0; turn < rounds * 2; turn += 1) {
      sum.fill(0); near.fill(0);
      for (let i = 0; i < index.length; i += 1) { const a = index[i], b = index[i % 3 === 2 ? i - 2 : i + 1]; for (let k = 0; k < 3; k += 1) { sum[a * 3 + k] += position[b * 3 + k]; sum[b * 3 + k] += position[a * 3 + k]; } near[a] += 1; near[b] += 1; }
      for (let i = 0; i < n; i += 1) for (let k = 0; k < 3; k += 1) position[i * 3 + k] += (turn % 2 ? -.53 : .5) * held[i] * (sum[i * 3 + k] / (near[i] || 1) - position[i * 3 + k]);
    }
    return {position, index, ...rest};
  }

  // Bán kính của mạch tại từng đỉnh, suy ra từ độ cong của lưới: máu ép thì mạch phồng theo bề to của chính nó, mạch nhỏ không phình như mạch lớn.
  function girth({position, index}, most = .12) {
    const n = position.length / 3, normal = facing(position, index), bend = new Float32Array(n).fill(1 / most);
    for (let i = 0; i < index.length; i += 1) for (const [a, b] of [[index[i], index[i % 3 === 2 ? i - 2 : i + 1]], [index[i % 3 === 2 ? i - 2 : i + 1], index[i]]]) {
      const x = position[b * 3] - position[a * 3], y = position[b * 3 + 1] - position[a * 3 + 1], z = position[b * 3 + 2] - position[a * 3 + 2], long = x * x + y * y + z * z;
      if (long > 0) bend[a] = Math.max(bend[a], Math.abs(2 * (x * normal[a * 3] + y * normal[a * 3 + 1] + z * normal[a * 3 + 2])) / long);
    }
    let wide = bend.map(v => 1 / v);
    for (let turn = 0; turn < 3; turn += 1) {
      const sum = wide.slice(), many = new Float32Array(n).fill(1);
      for (let i = 0; i < index.length; i += 1) { const a = index[i], b = index[i % 3 === 2 ? i - 2 : i + 1]; sum[a] += wide[b]; sum[b] += wide[a]; many[a] += 1; many[b] += 1; }
      wide = sum.map((v, i) => v / many[i]);
    }
    return wide;
  }

  // Bẻ cong một lưới thô mà không dời đỉnh nào: từ pháp tuyến hai đầu tính xem giữa cạnh phải phồng ra bao nhiêu (tam giác PN), chỗ nào lệch
  // quá gap thì thêm một đỉnh đúng trên mặt cong. Hai tam giác chung cạnh luôn thêm chung một đỉnh, mép hở giữ nguyên, nên lưới không rách.
  function curve({position, index, fields = {}, parts, ...rest}, gap, rounds = 1) {
    for (; rounds > 0; rounds -= 1) {
      const n = position.length / 3, m = index.length, normal = facing(position, index), head = new Int32Array(n).fill(-1), next = new Int32Array(m), end = new Int32Array(m), uses = new Uint8Array(m), own = new Int32Array(m), added = new Int32Array(m).fill(-1);
      let edges = 0, more = 0, top = 0;
      for (let i = 0; i < m; i += 1) {          // mỗi cạnh một số, và có mấy tam giác dùng nó
        const a = index[i], b = index[i % 3 === 2 ? i - 2 : i + 1], low = a < b ? a : b, high = a < b ? b : a;
        let e = head[low];
        while (e >= 0 && end[e] !== high) e = next[e];
        if (e < 0) { e = edges; edges += 1; end[e] = high; next[e] = head[low]; head[low] = e; }
        uses[e] += 1; own[i] = e;
      }
      const spots = new Float32Array(edges * 3), pairs = new Uint32Array(edges * 2);
      for (let low = 0; low < n; low += 1) for (let e = head[low]; e >= 0; e = next[e]) {
        if (uses[e] < 2) continue;
        const a = low * 3, b = end[e] * 3, dx = position[b] - position[a], dy = position[b + 1] - position[a + 1], dz = position[b + 2] - position[a + 2];
        const p = (dx * normal[a] + dy * normal[a + 1] + dz * normal[a + 2]) / 8, q = (dx * normal[b] + dy * normal[b + 1] + dz * normal[b + 2]) / 8;
        const x = q * normal[b] - p * normal[a], y = q * normal[b + 1] - p * normal[a + 1], z = q * normal[b + 2] - p * normal[a + 2], off = Math.sqrt(x * x + y * y + z * z);
        if (off < gap) continue;
        const k = Math.min(1, .2 * Math.sqrt(dx * dx + dy * dy + dz * dz) / off);          // nếp gấp gắt thì chỉ phồng vừa phải
        spots[more * 3] = (position[a] + position[b]) / 2 + x * k; spots[more * 3 + 1] = (position[a + 1] + position[b + 1]) / 2 + y * k; spots[more * 3 + 2] = (position[a + 2] + position[b + 2]) / 2 + z * k;
        pairs[more * 2] = low; pairs[more * 2 + 1] = end[e]; added[e] = n + more; more += 1;
      }
      const all = new Float32Array((n + more) * 3), faces = new Uint32Array(m * 4), from = new Uint32Array(m / 3 + 1);
      all.set(position); all.set(spots.subarray(0, more * 3), n * 3);
      const apart = (a, b) => (all[a * 3] - all[b * 3]) ** 2 + (all[a * 3 + 1] - all[b * 3 + 1]) ** 2 + (all[a * 3 + 2] - all[b * 3 + 2]) ** 2, face = (a, b, c) => { faces[top] = a; faces[top + 1] = b; faces[top + 2] = c; top += 3; };
      const one = (a, b, c, p) => { face(a, p, c); face(p, b, c); }, two = (a, b, c, p, q) => { face(p, b, q); if (apart(a, q) < apart(p, c)) { face(a, p, q); face(a, q, c); } else { face(a, p, c); face(p, q, c); } };
      for (let i = 0; i < m; i += 3) {          // p, q, r: đỉnh mới giữa cạnh ab, bc, ca
        const a = index[i], b = index[i + 1], c = index[i + 2], p = added[own[i]], q = added[own[i + 1]], r = added[own[i + 2]];
        if (p >= 0) { if (q >= 0) { if (r >= 0) { face(a, p, r); face(p, b, q); face(r, q, c); face(p, q, r); } else two(a, b, c, p, q); } else if (r >= 0) two(c, a, b, r, p); else one(a, b, c, p); }
        else if (q >= 0) { if (r >= 0) two(b, c, a, q, r); else one(b, c, a, q); }
        else if (r >= 0) one(c, a, b, r);
        else face(a, b, c);
        from[i / 3 + 1] = top / 3;
      }
      fields = Object.fromEntries(Object.entries(fields).map(([key, old]) => { const wide = new Float32Array(n + more); wide.set(old); for (let i = 0; i < more; i += 1) wide[n + i] = (old[pairs[i * 2]] + old[pairs[i * 2 + 1]]) / 2; return [key, wide]; }));
      let at = 0;
      parts = parts && parts.map(([name, count, ...more]) => { const first = from[at]; at += count; return [name, from[at] - first, ...more]; });
      position = all; index = faces.slice(0, top);
    }
    return {...rest, position, index, fields, parts};
  }

  // Một ống theo đường tâm points, bán kính radii đổi dần: dựng thêm đoạn mạch mà lưới gốc thiếu. Trả {position, index}.
  function pipe(T, points, radii, sides = 16) {
    const curve = new T.CatmullRomCurve3(points.map(p => new T.Vector3(...p)), false, 'centripetal'), steps = points.length * 5, {normals, binormals} = curve.computeFrenetFrames(steps), position = [], index = [], v = new T.Vector3();
    for (let i = 0; i <= steps; i += 1) {
      const t = i / steps, along = curve.getUtoTmapping(t) * (points.length - 1), k = Math.min(Math.floor(along), points.length - 2), r = mix(radii[k], radii[k + 1], ease(along - k)), at = curve.getPointAt(t);
      for (let j = 0; j < sides; j += 1) { const a = j / sides * TAU; v.copy(at).addScaledVector(normals[i], Math.cos(a) * r).addScaledVector(binormals[i], Math.sin(a) * r); position.push(v.x, v.y, v.z); }
      if (i) for (let j = 0; j < sides; j += 1) { const a = (i - 1) * sides + j, b = (i - 1) * sides + (j + 1) % sides; index.push(a, b, a + sides, b, b + sides, a + sides); }
    }
    return {position, index};
  }

  // Các mép hở của một mảnh lưới, mép dài đứng trước.
  function rims(index) {
    const SIZE = 1 << 24, seen = new Set(), open = new Map(), loops = [];          // cạnh a > b ghi thành một số
    for (let i = 0; i < index.length; i += 1) seen.add(index[i] * SIZE + index[i % 3 === 2 ? i - 2 : i + 1]);
    for (let i = 0; i < index.length; i += 1) { const a = index[i], b = index[i % 3 === 2 ? i - 2 : i + 1]; if (!seen.has(b * SIZE + a)) open.set(a, b); }
    while (open.size) { const loop = []; let at = open.keys().next().value; while (open.has(at)) { loop.push(at); const to = open.get(at); open.delete(at); at = to; } loops.push(loop); }
    return loops.sort((a, b) => b.length - a.length);
  }

  // Mặt phẳng z = level cắt một đoạn lưới (tam giác thứ from tới to) thành các vòng kín [x, y, note]: mỗi cạnh bị cắt cho một điểm, hai điểm của
  // cùng một tam giác nối với nhau. note: số đi kèm từng đỉnh, nếu có.
  function slices({position, index, note}, from, to, level) {
    const SIZE = 1 << 24, spots = new Map(), next = new Map(), all = [], seen = new Set(), link = (a, b) => next.has(a) ? next.get(a).push(b) : next.set(a, [b]);
    for (let t = from * 3; t < to * 3; t += 3) {
      const ends = [], up = (position[index[t] * 3 + 2] > level) + (position[index[t + 1] * 3 + 2] > level) + (position[index[t + 2] * 3 + 2] > level);
      if (!up || up === 3) continue;
      for (let j = 0; j < 3; j += 1) {
        const a = index[t + j], b = index[t + (j + 1) % 3], p = position[a * 3 + 2] - level, q = position[b * 3 + 2] - level;
        if (p > 0 === q > 0) continue;
        const key = Math.min(a, b) * SIZE + Math.max(a, b);
        if (!spots.has(key)) spots.set(key, [...[0, 1].map(k => mix(position[a * 3 + k], position[b * 3 + k], p / (p - q))), note ? mix(note[a], note[b], p / (p - q)) : 0]);
        ends.push(key);
      }
      link(...ends); link(ends[1], ends[0]);
    }
    for (const start of next.keys()) { const loop = []; for (let at = start; at !== undefined && !seen.has(at); at = next.get(at).find(x => !seen.has(x))) { seen.add(at); loop.push(spots.get(at)); } if (loop.length > 2) all.push(loop); }
    return all;
  }

  // Giá vẽ cho một lát cắt: vẽ lên canvas theo toạ độ của chính lát cắt (một đơn vị là 100 mm; x0, y1 là góc trên bên trái, W là bề ngang tính bằng điểm
  // ảnh), và nhớ tên từng nét, để bấm vào thì đọc được. flip = -1: soi gương qua đường giữa.
  function easel(x0, y1, wide, tall, W) {
    const k = W / wide, H = Math.round(tall * k), X = x => (x - x0) * k, Y = y => (y1 - y) * k, names = [];
    const board = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const ink = c.getContext('2d', {willReadFrequently: true}); ink.lineJoin = ink.lineCap = 'round'; return ink; };
    const ink = board(W, H), probe = board(1, 1);
    return {
      W, H, X, Y, board, ink,
      shape(loops, flip = 1) { const p = new Path2D(); for (const loop of loops) { loop.forEach(([x, y], i) => p[i ? 'lineTo' : 'moveTo'](X(x * flip), Y(y))); p.closePath(); } return p; },
      curve(points, flip = 1, closed = false) {
        const p = new Path2D(), q = points.map(([x, y]) => [X(x * flip), Y(y)]), n = q.length, at = i => closed ? q[(i + n) % n] : q[clamp(i, 0, n - 1)]; p.moveTo(...q[0]);
        for (let i = 0; i < n - !closed; i += 1) { const [a, b, c, d] = [-1, 0, 1, 2].map(j => at(i + j)); p.bezierCurveTo(b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6, c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6, c[0], c[1]); }
        if (closed) p.closePath(); return p;
      },
      line(path, color, wide, on = ink) { on.strokeStyle = color; on.lineWidth = wide; on.stroke(path); },
      flesh(path, color, edge = 'rgba(96, 48, 42, .55)', wide = 1.6) { ink.fillStyle = color; ink.fill(path, 'evenodd'); if (edge) this.line(path, edge, wide); },
      dot(x, y, r, color) { ink.fillStyle = color; ink.beginPath(); ink.arc(X(x), Y(y), r, 0, Math.PI * 2); ink.fill(); },
      named(text, pro, path, wide = 0) { names.push([text, pro, path, wide]); return path; },
      find(x, y) { const at = [X(x), Y(y)]; for (const [text, pro, path, wide] of names.slice().reverse()) { probe.lineWidth = wide || 1; if (wide ? probe.isPointInStroke(path, ...at) : probe.isPointInPath(path, ...at, 'evenodd')) return [text, pro]; } return null; },          // nét vẽ sau nằm trên
      // Ảnh cho card đồ hoạ. Chỗ trong suốt mang màu blank, để viền không bị sẫm.
      texture(T, blank) {
        const map = ink.getImageData(0, 0, W, H).data; for (let i = 0; i < map.length; i += 4) if (!map[i + 3]) [map[i], map[i + 1], map[i + 2]] = blank;
        return Object.assign(new T.DataTexture(new Uint8Array(map.buffer), W, H), {colorSpace: T.SRGBColorSpace, magFilter: T.LinearFilter, minFilter: T.LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true});
      },
    };
  }

  // Lưới gốc của tâm nhĩ trái có hai lớp, mặt ngoài và mặt trong, nối nhau ở miệng các tĩnh mạch phổi. Giữ mặt ngoài (đỉnh nào đi theo
  // mặt lưới tới mép ngoài gần hơn tới mép trong), rồi nối mép ngoài với vòng van hai lá bằng một dải tam giác: được một cái túi rỗng.
  function sac({position, index}) {
    const [outer, ring] = rims(index), far = (a, b) => Math.hypot(...[0, 1, 2].map(k => position[a * 3 + k] - position[b * 3 + k])), made = [];
    const reach = loop => {
      const away = new Float32Array(position.length / 3).fill(1e9);
      for (const v of loop) away[v] = 0;
      for (let moved = true; moved;) {
        moved = false;
        for (let i = 0; i < index.length; i += 3) for (let k = 0; k < 3; k += 1) { const a = index[i + k], b = index[i + (k + 1) % 3], long = far(a, b); if (away[a] + long < away[b] - 1e-6) { away[b] = away[a] + long; moved = true; } if (away[b] + long < away[a] - 1e-6) { away[a] = away[b] + long; moved = true; } }
      }
      return away;
    };
    const out = reach(outer), into = reach(ring);
    for (let i = 0; i < index.length; i += 3) if ([0, 1, 2].every(k => out[index[i + k]] <= into[index[i + k]])) made.push(index[i], index[i + 1], index[i + 2]);
    const p = [...outer].reverse(), from = ring.reduce((best, v, i) => far(v, p[0]) < far(ring[best], p[0]) ? i : best, 0), q = [...ring.slice(from), ...ring.slice(0, from)];
    for (let i = 0, j = 0; i < p.length || j < q.length;) {
      const a = p[i % p.length], b = q[j % q.length], a2 = p[(i + 1) % p.length], b2 = q[(j + 1) % q.length];
      if (j >= q.length || (i < p.length && i / p.length <= j / q.length)) { made.push(a, a2, b); i += 1; } else { made.push(b2, b, a); j += 1; }
    }
    return {position, index: made, ring: ring[0]};
  }

  // Mặt cắt của một cái vỏ dày: mỗi tam giác ở mặt ngoài cùng tam giác cùng số ở mặt trong (inner) kẹp thành một lăng trụ, mặt phẳng cắt lăng trụ
  // thành một đa giác nhỏ. deep: 0 là mép trong của vết cắt, 1 là mép ngoài; away: hướng ra ngoài của thành ở chỗ đó.
  const PRISM = [[0, 1], [1, 2], [2, 0], [3, 4], [4, 5], [5, 3], [0, 3], [1, 4], [2, 5]];
  function section(T, {position, inner, away, index}, plane) {
    const made = {position: [], deep: [], away: [], normal: [], index: []}, normal = new T.Vector3(plane.x, plane.y, plane.z), u = new T.Vector3(plane.y, plane.z, plane.x).cross(normal).normalize(), w = normal.clone().cross(u);
    const [out, into] = [position, inner].map(from => Float32Array.from({length: from.length / 3}, (_, i) => from[i * 3] * plane.x + from[i * 3 + 1] * plane.y + from[i * 3 + 2] * plane.z - plane.w));
    for (let t = 0; t < index.length; t += 3) {
      const i = index[t], j = index[t + 1], k = index[t + 2], ahead = (out[i] > 0) + (out[j] > 0) + (out[k] > 0) + (into[i] > 0) + (into[j] > 0) + (into[k] > 0);
      if (!ahead || ahead === 6) continue;
      const own = [i, j, k], far = [...own.map(i => out[i]), ...own.map(i => into[i])], ring = [];
      for (const [a, b] of PRISM) if (far[a] > 0 !== far[b] > 0) {
        const k = far[a] / (far[a] - far[b]), i = own[a % 3] * 3, j = own[b % 3] * 3, from = a < 3 ? position : inner, to = b < 3 ? position : inner;
        ring.push({at: [0, 1, 2].map(c => mix(from[i + c], to[j + c], k)), deep: mix(a < 3 ? 1 : 0, b < 3 ? 1 : 0, k), away: [0, 1, 2].map(c => mix(away[i + c], away[j + c], k))});
      }
      if (ring.length < 3) continue;
      const mid = ring.reduce((sum, {at}) => sum.add(new T.Vector3(...at)), new T.Vector3()).divideScalar(ring.length), first = made.deep.length;
      for (const it of ring) { const d = new T.Vector3(...it.at).sub(mid); it.turn = Math.atan2(d.dot(w), d.dot(u)); }
      ring.sort((a, b) => a.turn - b.turn);
      for (const it of ring) { made.position.push(...it.at); made.deep.push(it.deep); made.away.push(...it.away); made.normal.push(plane.x, plane.y, plane.z); }
      for (let i = 1; i < ring.length - 1; i += 1) made.index.push(first, first + i, first + i + 1);
    }
    return made;
  }

  // Van hai lá trên một vòng van cho trước: lá trước (phía van động mạch chủ, front) cao, lá sau thấp, có ba vạt và ôm phần vòng còn lại. Mỗi
  // lá dày hơn 1 mm. tether() buộc mép van và thân lá trước xuống đầu các cơ nhú bằng dây chằng, mỗi dây chẻ đôi trước khi bám.
  // turn(0) là khép, turn(1) là mở vào tâm thất theo hướng down.
  class Valve {
    constructor(T, ring, down, front, skin) {
      const mid = ring.reduce((sum, p) => sum.add(p), new T.Vector3()).divideScalar(ring.length), x = front.clone().sub(mid); x.addScaledVector(down, -x.dot(down)).normalize();
      const y = down.clone().cross(x), around = ring.map(p => { const d = p.clone().sub(mid); return [Math.atan2(d.dot(y), d.dot(x)), p]; }).sort((a, b) => a[0] - b[0]), size = ring.reduce((sum, p) => sum + p.distanceTo(mid), 0) / ring.length;
      const on = angle => { const w = Math.atan2(Math.sin(angle), Math.cos(angle)), i = around.findIndex(([a]) => a > w), [b, q] = around[(i < 0 ? 0 : i)], [a, p] = around[(i <= 0 ? around.length : i) - 1], turn = v => (v + Math.PI * 4) % (Math.PI * 2); return p.clone().lerp(q, clamp(turn(w - a) / (turn(b - a) || 1))); };
      const horn = 62 * Math.PI / 180, K = [on(-horn), on(horn)].map(p => p.clone().sub(mid));
      const meet = s => { const end = K[s < 0 ? 0 : 1], w = 1 - s * s; return mid.clone().addScaledVector(x, mix(end.dot(x), -.34 * size, w)).addScaledVector(y, mix(0, end.dot(y), Math.abs(s))).addScaledVector(down, mix(end.dot(down), .2 * size, w)); };
      const cleft = t => 1 - .30 * Math.exp(-(((t - 1 / 3) / .05) ** 2)) - .30 * Math.exp(-(((t - 2 / 3) / .05) ** 2));          // lá sau có hai khe, chia thành ba vạt
      this.leaves = [[t => mix(-horn, horn, t), t => mix(-1, 1, t), 24, () => 1], [t => mix(horn, Math.PI * 2 - horn, t), t => mix(1, -1, t), 40, cleft]].map(([angle, s, many, lobe]) => Array.from({length: many + 1}, (_, i) => {
        const root = on(angle(i / many)), shut = meet(s(i / many)).sub(root), tall = shut.length(), inward = mid.clone().sub(root).normalize();
        return {root, tall, inward, lobe: lobe(i / many), shut: shut.divideScalar(tall || 1), wide: down.clone().addScaledVector(inward, .22).normalize()};
      }));
      Object.assign(this, {T, mid, down, x, y, rows: 8, cords: [], point: new T.Vector3()});
      this.first = [0, this.leaves[0].length * (this.rows + 1)]; this.count = this.first[1] + this.leaves[1].length * (this.rows + 1);
      const {rows, count} = this, faces = [], quad = (a, b, c, d) => faces.push(a, b, c, b, d, c);
      this.leaves.forEach((leaf, n) => { const base = this.first[n], last = leaf.length - 1;          // hai mặt của lá, rồi dải nối ở mép tự do
        for (let i = 0; i < last; i += 1) { for (let j = 0; j < rows; j += 1) { const a = base + i * (rows + 1) + j, b = a + rows + 1; quad(a, b, a + 1, b + 1); quad(b + count, a + count, b + 1 + count, a + 1 + count); } const e = base + i * (rows + 1) + rows; quad(e, e + rows + 1, e + count, e + rows + 1 + count); } });
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(count * 6), 3)); g.setIndex(faces);
      this.skin = skin || new T.MeshPhysicalMaterial({color: '#e9c8ae', roughness: .45, clearcoat: .4, side: T.DoubleSide, transparent: true});
      this.mesh = new T.Mesh(g, this.skin); this.mesh.frustumCulled = false; this.grid = new Float32Array(count * 3); this.turn(0);
    }

    // heads: đầu các cơ nhú, side -1 là phía mép van trước ngoài, 1 là phía mép van sau trong
    tether(heads) {
      const {T, leaves, rows} = this, spot = (n, i, j = rows) => this.first[n] + i * (rows + 1) + j, load = new Map(), near = (id, side) => heads.filter(it => it.side === side).reduce((best, it) => { const d = it.at.distanceTo(this.point.fromArray(this.grid, id * 3)) + .014 * (load.get(it) || 0); return d < best[0] ? [d, it] : best; }, [1e9])[1];          // đầu cơ gần nhất, nhưng chia đều dây cho các đầu
      const add = (n, i, j) => { const last = leaves[n].length - 1, side = (n ? i < last / 2 : i > last / 2) ? 1 : -1, id = spot(n, i, j), head = near(id, side); load.set(head, (load.get(head) || 0) + 1); if (head) this.cords.push({head, ends: j === undefined ? [spot(n, i - 1), spot(n, i + 1)] : [id, spot(n, i + 1, j)]}); };
      for (const i of [2, 5, 8, 11, 13, 16, 19, 22]) add(0, i);
      for (const i of [2, 6, 10, 15, 18, 22, 25, 30, 34, 38]) add(1, i);
      add(0, 7, 4); add(0, 16, 4);          // hai dây to bám vào thân lá trước
      const faces = [], SIDES = 5; for (let k = 0; k < this.cords.length * 3; k += 1) for (let j = 0; j < SIDES; j += 1) { const a = k * SIDES * 2 + j, b = k * SIDES * 2 + (j + 1) % SIDES; faces.push(a, b, a + SIDES, b, b + SIDES, a + SIDES); }
      const g = new T.BufferGeometry(); for (const key of ['position', 'normal']) g.setAttribute(key, new T.BufferAttribute(new Float32Array(this.cords.length * 3 * SIDES * 6), 3)); g.setIndex(faces);
      this.ropes = new T.Mesh(g, this.skin); this.ropes.frustumCulled = false; this.mesh.add(this.ropes); this.turn(0);
    }

    // sway: đầu cơ nhú đi theo thành tâm thất khi tim bóp; plane: phần van ở trước mặt phẳng này đã cắt bỏ, dây chằng của nó cũng bỏ theo
    turn(open, sway = p => p, plane = null) {
      const {grid, count, rows, down, first} = this, spots = this.mesh.geometry.attributes.position, p = this.point, at = spots.array; let i = 0;
      for (const leaf of this.leaves) for (const {root, tall, inward, shut, wide, lobe} of leaf) for (let j = 0; j <= rows; j += 1) {
        const r = j / rows, belly = Math.sin(Math.PI * r) * tall;
        p.copy(shut).lerp(wide, open).normalize().multiplyScalar(r * tall * mix(1, lobe, open)).add(root).addScaledVector(down, -.12 * belly * (1 - open)).addScaledVector(inward, -.10 * belly * open).toArray(grid, i * 3); i += 1;
      }
      this.leaves.forEach((leaf, n) => { for (let i = 0; i < leaf.length; i += 1) for (let j = 0; j <= rows; j += 1) {
        const id = (first[n] + i * (rows + 1) + j) * 3, a = id + (j < rows ? 3 : 0), b = id - (j ? 3 : 0), c = id + (i < leaf.length - 1 ? (rows + 1) * 3 : 0), d = id - (i ? (rows + 1) * 3 : 0);
        const ax = grid[a] - grid[b], ay = grid[a + 1] - grid[b + 1], az = grid[a + 2] - grid[b + 2], bx = grid[c] - grid[d], by = grid[c + 1] - grid[d + 1], bz = grid[c + 2] - grid[d + 2];
        const nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx, long = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1, half = (.0052 + .0028 * (j / rows) ** 3) / long;
        at[id] = grid[id] + nx * half; at[id + 1] = grid[id + 1] + ny * half; at[id + 2] = grid[id + 2] + nz * half; at[id + count * 3] = grid[id] - nx * half; at[id + count * 3 + 1] = grid[id + 1] - ny * half; at[id + count * 3 + 2] = grid[id + 2] - nz * half;
      } });
      spots.needsUpdate = true; this.mesh.geometry.computeVertexNormals();
      if (!this.cords.length) return;
      const {position, normal} = this.ropes.geometry.attributes, T = this.T, from = new T.Vector3(), fork = new T.Vector3(), one = new T.Vector3(), two = new T.Vector3(), way = new T.Vector3(), u = new T.Vector3(), w = new T.Vector3(), out = new T.Vector3(); let k = 0;
      const rope = (a, b, r, q) => { way.copy(b).sub(a).normalize(); u.set(way.y, way.z, way.x).cross(way).normalize(); w.copy(way).cross(u); for (const [end, wide] of [[a, r], [b, q]]) for (let j = 0; j < 5; j += 1) { const t = j / 5 * TAU; out.copy(u).multiplyScalar(Math.cos(t)).addScaledVector(w, Math.sin(t)); position.setXYZ(k, end.x + out.x * wide, end.y + out.y * wide, end.z + out.z * wide); normal.setXYZ(k, out.x, out.y, out.z); k += 1; } };
      for (const {head, ends} of this.cords) { sway(from.copy(head.at)); one.fromArray(grid, ends[0] * 3); two.fromArray(grid, ends[1] * 3); fork.copy(one).add(two).multiplyScalar(.5).lerp(from, .34);
        const [a, b] = [one, two].map(p => !plane || p.x * plane.x + p.y * plane.y + p.z * plane.z < plane.w ? 1 : 0), all = Math.max(a, b); rope(from, fork, .0062 * all, .0046 * all); rope(fork, one, .0040 * a, .0030 * a); rope(fork, two, .0040 * b, .0030 * b); }
      position.needsUpdate = normal.needsUpdate = true;
    }
  }

  // Rung nhĩ làm tâm thất đập không đều: nhịp thứ i dài ngắn khác nhau, nhưng lần nào xem cũng như nhau. 1 là nhịp thường.
  const uneven = i => .62 + .95 * Math.abs(Math.sin(i * 12.9898 + 4.1) * 43758.5453 % 1);
  // Đường điện tim đi đúng theo nhịp của quả tim trong hình. beat: số nhịp đã qua; rate: nhịp mỗi giây; wild: 0 đều, 1 rung nhĩ
  // (không còn sóng P, đường nền lăn tăn, khoảng cách giữa các nhịp dài ngắn khác nhau).
  function heartline(ink, width, height, {beat, rate, wild, time, seconds = 5.2}) {
    const wave = (x, at, wide) => Math.exp(-(((x - at) / wide) ** 2)), length = i => mix(1, 1 / uneven(i), wild) / rate, spots = [];
    let i = Math.floor(beat), when = (beat - i) * length(i);                                     // giây đã trôi từ đầu mỗi nhịp tới bây giờ
    for (; when < seconds + 1.2; i -= 1, when += length(i)) spots.push(when);
    ink.clearRect(0, 0, width, height); ink.beginPath();
    for (let x = 0; x <= width; x += 1) {
      const ago = (1 - x / width) * seconds, base = wild * (.055 * Math.sin((time - ago) * 41) + .045 * Math.sin((time - ago) * 57 + 1.3) + .03 * Math.sin((time - ago) * 33 + 4));
      let y = base;
      for (const w of spots) { const t = w - ago; if (t > -.3 && t < .62) y += (1 - wild) * .13 * wave(t, -.16, .034) - .10 * wave(t, -.022, .011) + wave(t, 0, .013) - .22 * wave(t, .026, .012) + .20 * wave(t, .27, .058); }
      ink.lineTo(x, height * (.72 - .60 * y));
    }
    ink.stroke();
  }

  // Máu quẩn trong buồng tim cạnh vùng cơ đã chết: hồng cầu xoay chậm, càng vào giữa càng gần như đứng yên.
  class Swirl {
    constructor(T, centre, across, along, deep = .15, count = 190) {
      const random = lots(53);
      Object.assign(this, {front: 0, alpha: 0, centre, across, along, over: across.clone().cross(along).normalize()});
      this.group = new T.InstancedMesh(redcell(T, .0135), new T.MeshPhysicalMaterial({color: '#d2201c', roughness: .38, clearcoat: .4, emissive: '#6a120c'}), count);
      this.group.frustumCulled = false; this.group.visible = false;
      this.items = Array.from({length: count}, () => ({angle: random() * TAU, ring: Math.sqrt(.04 + .96 * random()) * 1.12, lift: (random() - .5) * deep, spin: random() * TAU, turn: random() * 2 - 1, pace: .7 + random() * .6}));
      this.tools = {at: new T.Vector3(), m: new T.Matrix4(), q: new T.Quaternion(), axis: new T.Vector3(), one: new T.Vector3()};
    }
    step(time, front, alpha) {
      this.group.visible = alpha > .01 && front > .001;
      if (!this.group.visible) return;
      const {at, m, q, axis, one} = this.tools;
      this.items.forEach((it, i) => {
        const a = it.angle + time * .55 * it.pace * it.ring, spin = it.spin + time * it.turn;
        at.copy(this.centre).addScaledVector(this.across, Math.cos(a) * it.ring).addScaledVector(this.along, Math.sin(a) * it.ring).addScaledVector(this.over, it.lift);
        axis.set(Math.sin(spin), Math.cos(spin * .7), Math.sin(spin * 1.3 + 1)).normalize();
        this.group.setMatrixAt(i, m.compose(at, q.setFromAxisAngle(axis, spin), one.setScalar(ease(alpha * front) || .001)));
      });
      this.group.instanceMatrix.needsUpdate = true;
    }
  }

  // Gộp nhiều khối đã đặt sẵn chỗ thành một lưới.
  function joined(T, parts, extra = []) {
    const g = new T.BufferGeometry(), index = []; let from = 0;
    for (const part of parts) { for (const i of part.index.array) index.push(i + from); from += part.attributes.position.count; }
    for (const name of ['position', 'normal', ...extra]) { const size = parts[0].attributes[name].itemSize, all = new Float32Array(from * size); let at = 0; for (const {attributes: {[name]: {array}}} of parts) { all.set(array, at); at += array.length; } g.setAttribute(name, new T.BufferAttribute(all, size)); }
    g.setIndex(index); return g;
  }

  // Một mặt lưới nx × ny ô; spot(i, j) cho toạ độ, value là số (hay bốn số) ghi vào từng đỉnh: dùng chung, hoặc một hàm của i, j
  function sheet(T, nx, ny, spot, name, value) {
    const g = new T.BufferGeometry(), at = [], tag = [], index = []; for (let i = 0; i <= nx; i += 1) for (let j = 0; j <= ny; j += 1) { at.push(...spot(i / nx, j / ny)); tag.push(...[typeof value === 'function' ? value(i / nx, j / ny) : value].flat()); if (i < nx && j < ny) { const k = i * (ny + 1) + j, q = k + ny + 1; index.push(k, q, k + 1, k + 1, q, q + 1); } }
    g.setAttribute('position', new T.BufferAttribute(Float32Array.from(at), 3)); if (name) g.setAttribute(name, new T.BufferAttribute(Float32Array.from(tag), tag.length * 3 / at.length)); g.setIndex(index); g.computeVertexNormals(); return g;
  }

  // Bấm trúng gì: vật mờ như màng và túi thì nhường cho vật ở sau nó.
  function named(names, ray) {
    const hits = ray.intersectObjects(names.map(([mesh]) => mesh).filter(mesh => mesh.visible), false), hit = hits.find(({object}) => !object.material.transparent) || hits[0]; if (!hit) return null;
    const [, text, pro] = names.find(([mesh]) => mesh === hit.object); return {text, pro, at: hit.point.clone()};
  }

  // Một mao mạch nằm giữa hai sợi cơ, phóng to 1.000 lần: ở đây 1 đơn vị là 100 µm. Mao mạch rộng 6 µm nên hồng cầu đi hàng một, bị ép thành hình dù; sợi cơ dày 50 µm, bên trong là
  // các bó sợi có vân sáng tối, mỗi đốt 2,9 µm (Llewellyn 2008). Cửa cho đường vào (GLUT4, 12 vòng xoắn) nằm trên những túi nhỏ bên trong, có tín hiệu thì túi ra dính vào màng.
  // Cửa, đường và insulin vẽ to hơn thật; hồng cầu trôi chậm hơn thật.
  const DOORS = 24, GRAINS = 280 + 7 * 24, FACE = 155 * Math.PI / 180, FIBRE = .25, LUMEN = .031, APART = FIBRE + .022 + LUMEN + .0045;
  class Muscle {
    constructor(T) {
      const random = lots(23), P = (x, y) => new T.Vector2(x, y), V = (...p) => new T.Vector3(...p), skin = more => new T.MeshPhysicalMaterial({roughness: .42, clearcoat: .5, clearcoatRoughness: .3, ...more});
      const pill = (r, h, sides = 7) => new T.LatheGeometry([P(0, -h / 2), P(r * .7, r * .3 - h / 2), P(r, r - h / 2), P(r, h / 2 - r), P(r * .7, h / 2 - r * .3), P(0, h / 2)], sides), ball = (x, y, z, r, [a, b, c] = [1, 1, 1]) => new T.SphereGeometry(r, 16, 12).scale(a, b, c).translate(x, y, z);
      const ring = (r, a, y = 0) => [r * Math.cos(a), y, r * Math.sin(a)], many = (count, make) => joined(T, Array.from({length: count}, (_, i) => make(i)));
      this.T = T; this.group = new T.Group(); this.names = [];
      const add = (mesh, text, pro, home = this.group) => { mesh.frustumCulled = false; home.add(mesh); if (text) this.names.push([mesh, text, pro]); return mesh; };
      const swarm = (geometry, material, count, text, pro) => { const mesh = add(new T.InstancedMesh(geometry, material, count), text, pro); mesh.instanceMatrix.setUsage(T.DynamicDrawUsage); return mesh; };

      // Hai sợi cơ: bó sợi có vân, nhân và ty thể nằm sát màng, màng trong như kính
      const at = [], normal = [], rod = [], index = [];
      for (const [r, count] of [[.198, 57], [.177, 51], [.155, 45]]) for (let i = 0; i < count; i += 1) {
        const a = (i + .4 * random()) / count * TAU, [x, , z] = ring(r + (random() - .5) * .006, a), fat = .0098 + .0014 * random(), off = .12 * Math.sin(a * 5) + .2 * random(), base = at.length / 3;
        for (let k = 0; k <= 8; k += 1) { const [c, , s] = ring(1, k / 8 * TAU); for (const y of [-.5, .5]) { at.push(x + c * fat, y, z + s * fat); normal.push(c, 0, s); rod.push(off); } if (k < 8) index.push(...[0, 1, 2, 2, 1, 3].map(j => base + k * 2 + j)); }
      }
      const rods = new T.BufferGeometry(); rods.setAttribute('position', new T.BufferAttribute(Float32Array.from(at), 3)); rods.setAttribute('normal', new T.BufferAttribute(Float32Array.from(normal), 3)); rods.setAttribute('rod', new T.BufferAttribute(Float32Array.from(rod), 1)); rods.setIndex(index);
      const banded = tinted(T, {roughness: .5, clearcoat: .3}, {rod: 1}, {}, `float turns = v_at.y / .029 + v_rod, s = fract(turns), z = min(s, 1. - s), clear = smoothstep(.7, .3, fwidth(turns)), dark = smoothstep(.22, .28, z) * (1. - .30 * smoothstep(.10, .03, abs(s - .5)));
        diffuseColor.rgb = mix(mix(vec3(.88, .47, .41), vec3(.47, .10, .09), dark * clear + .55 * (1. - clear)), vec3(.30, .06, .06), smoothstep(.055, .015, z) * clear);`);
      const film = tinted(T, {color: '#f7c9b4', transparent: true, depthWrite: false, roughness: .3, after: 'float rim = 1. - abs(dot(normalize(vViewPosition), normal)); gl_FragColor = vec4(mix(vec3(.86, .40, .33), vec3(1., .84, .75), pow(rim, 7.)), .05 + .20 * pow(rim, 1.6) + .70 * pow(rim, 9.));'}, {}, {}, '');
      const power = skin({color: '#6f2a1e'}), core = skin({color: '#6a5470', roughness: .6, clearcoat: .2});
      this.fibres = [-1, 1].map(side => {          // sợi bên phải (cửa thấy rõ nhất), rồi sợi bên trái
        const home = new T.Group(), face = side < 0 ? FACE : FACE + Math.PI, lean = side < 0 ? -1 : 1; home.position.set(side * APART * Math.cos(FACE), 0, side * APART * Math.sin(FACE)); this.group.add(home);
        add(new T.Mesh(rods, banded), 'Bó sợi cơ, có vân sáng tối', 'Myofibrils', home);
        add(new T.Mesh(many(34, () => ball(...ring(.216 + .008 * random(), face + lean * (.1 + 1.7 * random()), random() - .5), .0062, [1, 2.1 + random(), 1])), power), 'Ty thể: nơi đốt đường lấy sức', 'Mitochondria', home);
        add(new T.Mesh(joined(T, [[.62, .125], [1.05, -.09], [.30, -.24]].map(([turn, y]) => new T.SphereGeometry(1, 20, 14).scale(.007, .033, .016).rotateY(-face - lean * turn).translate(...ring(.228, face + lean * turn, y)))), core), 'Nhân của sợi cơ', 'Myonucleus', home);
        const round = new T.LatheGeometry([P(FIBRE, -.5), P(FIBRE, .5)], 96), wall = add(new T.Mesh(round, film), 'Màng sợi cơ', 'Sarcolemma', home); wall.renderOrder = 4;
        add(new T.Mesh(round, skin({color: '#6b2a25', roughness: .8, clearcoat: 0, side: T.BackSide})), '', '', home);          // mặt trong của màng ở phía xa: lòng sợi cơ màu đỏ sẫm, không nhìn xuyên ra sau
        return {home, face, lean};
      });

      // Mao mạch mở về phía người xem: một lớp tế bào mỏng, nhân phồng vào trong
      const from = (25 + 66) * Math.PI / 180, open = 228 * Math.PI / 180, tube = (r, side, color) => add(new T.Mesh(new T.LatheGeometry([P(r, -.5), P(r, .5)], 48, from, open), skin({color, side})), 'Thành mao mạch', 'Capillary endothelium');
      tube(LUMEN + .0045, T.DoubleSide, '#e39a8b'); tube(LUMEN, T.DoubleSide, '#b9493f');
      const edge = new T.BufferGeometry(), lips = [from, from + open].flatMap(a => [[LUMEN, -.5], [LUMEN + .0045, -.5], [LUMEN + .0045, .5], [LUMEN, .5]].flatMap(([r, y]) => [r * Math.sin(a), y, r * Math.cos(a)]));
      edge.setAttribute('position', new T.BufferAttribute(Float32Array.from(lips), 3)); edge.setIndex([0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7]); edge.computeVertexNormals(); add(new T.Mesh(edge, skin({color: '#f6cdbd', side: T.DoubleSide})));
      add(new T.Mesh(joined(T, [[200, .070], [292, -.095], [128, -.205]].map(([a, y]) => { const w = a * Math.PI / 180; return new T.SphereGeometry(1, 18, 12).scale(.0095, .030, .0042).rotateY(w).translate((LUMEN - .001) * Math.sin(w), y, (LUMEN - .001) * Math.cos(w)); })), core), 'Nhân của tế bào thành mạch', 'Endothelial nucleus');
      const cap = [[0, .46], [.40, .40], [.72, .22], [.90, -.06], [.96, -.34], [.90, -.50], [.78, -.44], [.62, -.16], [.36, .06], [0, .12]].map(([x, y]) => P(x * .0285, y * .072)).reverse();
      this.reds = swarm(new T.LatheGeometry(cap, 22), skin({color: '#bf1d1a', roughness: .5, clearcoat: .22, side: T.DoubleSide}), 9, 'Hồng cầu, ép hình dù để lọt qua', 'Red blood cell');

      // Cửa, túi chở cửa, chỗ nhận insulin, insulin và đường
      this.gates = swarm(many(12, i => pill(.0024, .0175).rotateZ(.16).rotateY(-i / 12 * TAU).translate(...ring(.0067, i / 12 * TAU))), skin({color: '#ffffff', emissive: '#1b3a55', emissiveIntensity: .5}), DOORS, 'Cửa cho đường vào', 'GLUT4 glucose transporter');
      this.sacks = swarm(new T.SphereGeometry(.0140, 20, 14), skin({color: '#f3dcae', transparent: true, opacity: .38, depthWrite: false}), DOORS); this.sacks.renderOrder = 3;
      this.ears = swarm(joined(T, [pill(.0021, .020).translate(0, -.004, 0), pill(.0021, .012).rotateZ(.75).translate(-.0040, .0085, 0), pill(.0021, .012).rotateZ(-.75).translate(.0040, .0085, 0)]), skin({color: '#cdb7a0'}), 9, 'Chỗ nhận insulin', 'Insulin receptor');
      this.keys = swarm(joined(T, [ball(-.0026, 0, 0, .0048), ball(.0030, .0012, 0, .0042)]), skin({color: '#46d484', emissive: '#1f8f52', emissiveIntensity: .7}), 9, 'Insulin', 'Insulin');
      this.sugar = swarm(speck(T, 'crystal', .0070), skin({color: '#ffffff', emissive: '#ffffff', emissiveIntensity: .32}), GRAINS, 'Đường trong máu', 'Glucose');

      const spare = Array.from({length: DOORS}, (_, i) => i); for (let i = DOORS - 1; i > 0; i -= 1) { const j = Math.floor(random() * (i + 1)); [spare[i], spare[j]] = [spare[j], spare[i]]; }
      const put = (i, rank) => { const j = spare.indexOf(rank); [spare[i], spare[j]] = [spare[j], spare[i]]; }; put(4, 0); put(3, 15);          // cửa số 4 lúc nào cũng ở màng, cửa số 3 thì người đái tháo đường không gọi ra được: nhãn chỉ vào hai cửa này
      this.doors = Array.from({length: DOORS}, (_, i) => { const row = Math.floor(i / 8), fibre = this.fibres[row < 2 ? 0 : 1]; return {fibre, turn: fibre.face + fibre.lean * (row === 1 ? .60 : 0), y: -.160 + .0452 * (i % 8) + (row === 1 ? .0226 : 0), rank: spare[i], deep: .034 + .010 * random(), slide: (random() - .5) * .16, drop: (random() - .5) * .014}; });
      this.holds = Array.from({length: 9}, (_, i) => { const fibre = this.fibres[i < 6 ? 0 : 1]; return {fibre, turn: fibre.face + fibre.lean * (i < 6 && i % 2 ? .30 : 0), y: i < 6 ? -.137 + .0565 * i : -.10 + .10 * (i - 6), late: random() * .35}; });
      this.grains = Array.from({length: GRAINS}, (_, i) => ({cross: i >= 280, door: i % DOORS, phase: random(), pace: .9 + .2 * random(), part: Math.sqrt(random()) * .80, turn: random() * TAU, rank: random(), size: .7 + random() * .6}));
      this.now = [0, 1].map(() => new Float32Array(DOORS).fill(-1));
      Object.assign(this, {V, at: V(), to: V(), axis: V(), size: V(), up: V(0, 1, 0), m: new T.Matrix4(), q: new T.Quaternion(), blue: new T.Color('#5cb8f2'), stuck: new T.Color('#ff8a55'), tone: new T.Color()});
    }

    // Một điểm trên hay trong sợi cơ: góc, bán kính, độ cao; kể cả khi sợi cơ đang co (ngắn lại, phình ra).
    spot(target, fibre, turn, r, y) { const [wide, tall] = this.shape || [1, 1]; return target.set(fibre.home.position.x + r * wide * Math.cos(turn), y * tall, fibre.home.position.z + r * wide * Math.sin(turn)); }
    door(i, out = 1) { const it = this.doors[i]; return this.spot(this.V(), it.fibre, it.turn + it.slide * (1 - out), FIBRE - it.deep * (1 - out), it.y + it.drop * (1 - out)); }
    hold(i, far = .012) { const it = this.holds[i]; return this.spot(this.V(), it.fibre, it.turn, FIBRE + far, it.y); }

    // gate: phần cửa đã ra màng; sweet: đường trong máu nhiều tới đâu; insulin: 0 còn trong máu, 1 đã bám vào chỗ nhận; squeeze: cơ đang co; deaf: cơ kém nghe lời insulin.
    step(time, dt, side, {gate, sweet, insulin, squeeze, deaf}, jump) {
      const {at, to, axis, size, m, q, up, tone, doors} = this, pull = squeeze * (.5 - .5 * Math.cos(time * TAU * .8)), now = this.now[side], flow = time * .055, ready = Math.round(gate * DOORS);
      this.shape = [1 + .045 * pull, 1 - .09 * pull]; for (const {home} of this.fibres) home.scale.set(this.shape[0], this.shape[1], this.shape[0]);
      const lay = (mesh, i, scale) => mesh.setMatrixAt(i, m.compose(at, q, size.setScalar(scale || 1e-5)));
      doors.forEach((it, i) => {
        const want = it.rank < ready ? 1 : 0; now[i] = jump || now[i] < 0 ? want : now[i] + clamp(want - now[i], -dt / 1.1, dt / 1.1);
        const out = ease(now[i]), turn = it.turn + it.slide * (1 - out); axis.set(Math.cos(turn), 0, Math.sin(turn)); q.setFromUnitVectors(up, axis);
        this.spot(at, it.fibre, turn, FIBRE - it.deep * (1 - out), it.y + it.drop * (1 - out)); lay(this.gates, i, 1); this.gates.setColorAt(i, tone.copy(this.blue).lerp(this.stuck, deaf * (1 - out)));
        this.spot(at, it.fibre, turn, FIBRE - it.deep * (1 - out) - .011, it.y + it.drop * (1 - out)); lay(this.sacks, i, 1 - span(out, .70, 1));
      });
      this.holds.forEach((it, i) => {
        axis.set(Math.cos(it.turn), 0, Math.sin(it.turn)); q.setFromUnitVectors(up, axis); this.spot(at, it.fibre, it.turn, FIBRE + .004, it.y); lay(this.ears, i, 1);
        const come = ease(clamp((insulin - it.late) / (1 - .35))); this.spot(to, it.fibre, it.turn, FIBRE + .0175, it.y); at.set(-axis.x * .008, it.y - .16 * (1 - come), -axis.z * .008).lerp(to, ease(clamp(come * 1.6 - .6))); q.setFromAxisAngle(up, it.late * 9 + time * .4); lay(this.keys, i, span(insulin, 0, .2) * span(come, 0, .15));
      });
      for (let i = 0; i < 9; i += 1) { const lean = Math.sin(i * 2.4 + time * .7); at.set(.0014 * lean, ((i / 9 + flow) % 1) * 1.08 - .54, .0014 * Math.cos(i * 1.7 + time * .6)); q.setFromAxisAngle(axis.set(Math.cos(i * 1.9), 0, Math.sin(i * 1.9)), .13 * lean); lay(this.reds, i, .97 + .04 * Math.sin(time * 1.3 + i * 2)); }
      this.grains.forEach((it, i) => {
        q.setFromAxisAngle(axis.set(.6, .7, .4).normalize(), it.turn + time * it.pace);
        if (!it.cross) { const r = it.part * LUMEN; at.set(r * Math.cos(it.turn), ((it.phase + flow * it.pace) % 1) - .5, r * Math.sin(it.turn)); return lay(this.sugar, i, it.rank < sweet ? it.size : 0); }
        const door = doors[it.door], out = now[it.door], u = (it.phase + time * .15 * it.pace) % 1, cx = Math.cos(door.turn), cz = Math.sin(door.turn), high = door.y * this.shape[1];          // theo máu tới ngang cửa, qua kẽ thành mạch, qua cửa, rồi tan vào trong sợi cơ
        const depth = u < .62 ? mix(FIBRE + .022 + LUMEN, FIBRE + .010, ease(clamp((u - .34) / .28))) : mix(FIBRE + .010, FIBRE - .062, clamp((u - .62) / .38));
        this.spot(at, door.fibre, door.turn, depth, 0); if (u < .34) at.set(-cx * .010 * it.part, 0, -cz * .010 * it.part).lerp(to.copy(at), ease(u / .34)); at.y = high - .12 * (1 - ease(clamp(u / .42))) + (it.part - .4) * .006 * (u < .5 ? 1 : 0) + .016 * span(u, .74, 1) * (it.part - .3);
        lay(this.sugar, i, out > .97 ? it.size * .9 * span(u, 0, .08) * (1 - span(u, .84, 1)) : 0);
      });
      for (const mesh of [this.gates, this.sacks, this.ears, this.keys, this.reds, this.sugar]) mesh.instanceMatrix.needsUpdate = true; this.gates.instanceColor.needsUpdate = true;
    }

    name(ray) { return named(this.names, ray); }
  }

  // Thành động mạch cảnh phóng to 500 lần: ở đây 1 đơn vị là 200 µm. x chạy theo dòng máu, y hướng vào lòng mạch (0 là lá đàn hồi trong), z hướng về người xem; mặt cắt ở z = 0.
  // Từ trong ra ngoài: lớp lót một tầng tế bào, áo trong, lá đàn hồi trong, áo giữa. Các bước theo Borén 2020: mỡ xấu chui xuyên qua tế bào lót rồi mắc lại, lắng ở phần sâu của áo
  // trong (Nakashima 2007); lớp lót bị hại mọc móc giữ bạch cầu; bạch cầu lách qua kẽ, ăn mỡ, phình thành tế bào bọt; áo trong dày lên. Hạt mỡ vẽ to hơn thật chừng 100 lần.
  const TILE = [.17, .062], FOES = {sugar: ['Đường trong máu', 'Glucose'], smoke: ['Chất độc trong khói', 'Oxidants, nicotine'], dust: ['Bụi siêu mịn', 'Ultrafine particle'], inflame: ['Chất gây viêm', 'Cytokine'], salt: ['Muối', 'Sodium'], hormone: ['Hormone căng thẳng', 'Cortisol, catecholamines']},
    INTIMA = .05, SWELL = .15, MEDIA = .78, SIDE = .62, DEEP = .36, EATERS = 7, FATS = 250;
  const tileOf = (x, z) => { const r = -z / TILE[1] + .13 * Math.sin(x * 36), row = Math.floor(r), u = x / TILE[0] + .5 * (((row % 2) + 2) % 2) + .13 * Math.sin(row * 2.4) + .07 * Math.sin(r * TAU); return [u - Math.floor(u) - .5, r - row - .5]; };
  class Wall {
    constructor(T, cloud) {
      const random = lots(77), skin = more => new T.MeshPhysicalMaterial({roughness: .42, clearcoat: .5, clearcoatRoughness: .3, ...more}), one = () => ({value: 0});
      this.T = T; this.group = new T.Group(); this.body = new T.Group(); this.group.add(this.body); this.names = []; this.foes = new Map(); this.random = random; this.u = {uHurt: one(), uFat: one(), uSwell: one(), uFray: one()};
      const add = (mesh, text, pro, home = this.body) => { mesh.frustumCulled = false; home.add(mesh); if (text) this.names.push([mesh, text, pro]); return mesh; };
      this.swarm = (geometry, material, count, text, pro, home) => { const mesh = add(new T.InstancedMesh(geometry, material, count), text, pro, home); mesh.instanceMatrix.setUsage(T.DynamicDrawUsage); return mesh; };
      const sheet = (nx, ny, more = {}) => { const g = new T.BufferGeometry(), n = (nx + 1) * (ny + 1), index = []; g.setAttribute('position', new T.BufferAttribute(new Float32Array(n * 3), 3)); for (const [name, size] of Object.entries(more)) g.setAttribute(name, new T.BufferAttribute(new Float32Array(n * size), size));
        for (let i = 0; i < nx; i += 1) for (let j = 0; j < ny; j += 1) { const p = i * (ny + 1) + j, q = p + ny + 1; index.push(p, q, p + 1, p + 1, q, q + 1); } g.setIndex(index); return g; };

      // Mặt cắt: áo giữa có lá đàn hồi và tế bào cơ trơn cắt ngang, lá đàn hồi trong lượn sóng, áo trong sáng màu
      this.face = [160, 26]; this.cut = add(new T.Mesh(sheet(...this.face, {lay: 1}), tinted(T, {roughness: .55, clearcoat: .3, relief: '.0009 * mist(v_at.xy * 60.)'}, {lay: 1}, {uCloud: cloud, ...this.u}, `
        float wave = .5 * sin(v_at.x * 62.) + .5 * sin(v_at.x * 27. + 1.3), haze = mist(v_at.xy * 9.); vec3 tone;
        if (v_at.y < 0.) { float rows = -v_at.y / .048 + .15 * wave, id = floor(rows), f = rows - id, along = v_at.x * 20. + id * .41 + .3 * sin(id * 4.); vec3 luck = chance(vec2(floor(along), id));
          vec2 g = vec2(fract(along) - .5 + (luck.x - .5) * .2, f - .5 + (luck.y - .5) * .1); float cell = smoothstep(.45, .37, length(g * vec2(1., 1.18)) / (.82 + .3 * luck.z));
          tone = mix(mix(vec3(.80, .52, .44), vec3(.70, .38, .32), haze), mix(vec3(.62, .22, .19), vec3(.72, .30, .24), luck.x) * (.86 + .3 * haze), cell); tone = mix(tone, vec3(.25, .14, .26), smoothstep(.155, .115, length((g - (luck.zy - .5) * .1) * vec2(.8, 1.25))));
          float near = min(f, 1. - f), sheet = floor(rows + .5), piece = v_at.x * 12. + sheet * 3.7, bit = fract(piece) - .5, torn = smoothstep(0., .10, uFray * 1.1 - chance(vec2(floor(piece), sheet + 11.)).x), frayed = near + torn * (.05 + .30 * smoothstep(.40, .22, abs(bit)));          // lá đứt từng đoạn, sợi cứng xám trắng lấp vào chỗ đứt
          tone = mix(tone, mix(vec3(.80, .74, .68), vec3(.92, .87, .80), mist(vec2(v_at.x * 14., v_at.y * 90.))), uFray * .55 * smoothstep(.30, .05, near)); tone = mix(tone, vec3(.99, .84, .50), smoothstep(.10, .055, frayed) * .9); }
        else { float strand = sin(v_at.y * 260. + 5. * sin(v_at.x * 23.) + 3. * sin(v_at.x * 51. + v_at.y * 40.)); tone = mix(vec3(.93, .75, .66), vec3(.98, .87, .79), smoothstep(-.2, .9, strand) * .7 + haze * .5);
          tone = mix(tone, vec3(.94, .74, .30), uFat * smoothstep(.62, .10, v_lay) * smoothstep(.32, .10, abs(v_at.x)) * (.55 + .7 * haze)); }
        float rim = abs(v_at.y + .0021 * sin(v_at.x * 91.) + .0016 * sin(v_at.x * 38.)); tone *= 1. - .35 * smoothstep(.0105, .006, rim); tone = mix(tone, vec3(1., .87, .55), smoothstep(.0062, .0044, rim));
        diffuseColor.rgb = tone;`)), 'Thành mạch, cắt dọc', 'Arterial wall');

      // Lớp lót: tế bào dài theo dòng máu, giữa gồ lên vì có nhân; hàng đầu gấp xuống mặt cắt để thấy nó chỉ dày một tế bào
      this.rug = [250, 72]; this.lining = add(new T.Mesh(sheet(...this.rug), tinted(T, {roughness: .38, clearcoat: .6, side: T.DoubleSide}, {}, this.u, `
        float r = -v_at.z / ${TILE[1]} + .13 * sin(v_at.x * 36.), row = floor(r), b = r - row - .5, u = v_at.x / ${TILE[0]} + .5 * mod(row, 2.) + .13 * sin(row * 2.4) + .07 * sin(r * 6.28319), a = fract(u) - .5, near = smoothstep(.32, .08, abs(v_at.x));
        float edge = max(smoothstep(.40, .49, abs(b)), smoothstep(.465, .495, abs(a))), core = smoothstep(1., .55, length(vec2(a / .17, b / .26))), patchy = .5 + .5 * sin(floor(u) * 5.3 + row * 3.1);
        vec3 tone = mix(vec3(.90, .56, .49), vec3(.80, .28, .20), uHurt * near * (.45 + .55 * patchy)); tone = mix(tone, vec3(.56, .33, .42), core * .55); diffuseColor.rgb = mix(tone, vec3(.46, .13, .11), edge * .8 * step(v_at.z, .001));`)), 'Lớp lót trong lòng mạch', 'Endothelium');
      const [mx, mz] = this.rug; this.humps = new Float32Array((mx + 1) * (mz + 1)); for (let i = 0; i <= mx; i += 1) for (let j = 1; j <= mz; j += 1) { const [a, b] = tileOf(mix(-SIDE, SIDE, i / mx), this.rowAt(j)); this.humps[i * (mz + 1) + j] = .004 + .0045 * (1 - (2 * a) ** 6) * (1 - (2 * b) ** 4) + .0085 * Math.exp(-((a / .15) ** 2) - (b / .24) ** 2); }

      const hook = (r, h) => new T.LatheGeometry([[0, -h / 2], [r, -h / 2], [r * .8, h * .1], [r * 2, h * .24], [r * 2.1, h * .42], [0, h / 2]].map(([x, y]) => new T.Vector2(x, y)), 7), ball = (r, bump = 0) => { const g = new T.SphereGeometry(r, 28, 20), p = g.attributes.position; for (let i = 0; bump && i < p.count; i += 1) { const k = 1 + bump * rough(p.getX(i) / r * 1.7 + 3, p.getY(i) / r * 1.7, p.getZ(i) / r * 1.7); p.setXYZ(i, p.getX(i) * k, p.getY(i) * k, p.getZ(i) * k); } g.computeVertexNormals(); return g; };
      this.hooks = this.swarm(hook(.0016, .021), skin({color: '#ff9b6a', emissive: '#b3471c', emissiveIntensity: .5}), 90, 'Móc giữ bạch cầu, mọc ra khi lớp lót bị hại', 'Adhesion molecules (VCAM-1, selectins)');
      this.reds = this.swarm(redcell(T, .0195), skin({color: '#c41f1b', roughness: .45, clearcoat: .3}), 34, 'Hồng cầu', 'Red blood cell', this.group);
      this.fats = this.swarm(new T.SphereGeometry(.0052, 12, 9), skin({color: '#ffc928', emissive: '#a86a00', emissiveIntensity: .3}), FATS, 'Hạt mỡ xấu', 'LDL particle', this.group);
      this.cells = this.swarm(ball(1, .16), skin({color: '#ffffff', roughness: .5}), EATERS, 'Bạch cầu ăn mỡ', 'Monocyte, macrophage, foam cell', this.group);
      const bean = ball(1, .1), spots = bean.attributes.position; for (let i = 0; i < spots.count; i += 1) { const x = spots.getX(i); spots.setY(i, spots.getY(i) * .72 + .62 * x * x - .22); } bean.computeVertexNormals();          // nhân bạch cầu đơn nhân cong như hạt đậu
      this.cores = this.swarm(bean, skin({color: '#6b4f78', roughness: .6}), EATERS, 'Nhân của bạch cầu', 'Macrophage nucleus', this.group);
      this.drops = this.swarm(new T.SphereGeometry(1, 14, 10), skin({color: '#ffd35c', emissive: '#a86a00', emissiveIntensity: .22}), EATERS * 18, 'Mỡ đã bị nuốt', 'Lipid droplets', this.group);

      this.spikes = Array.from({length: 90}, () => ({x: (random() + random() + random() - 1.5) * .20, z: -.006 - DEEP * .8 * random() ** 1.5, late: random() * .5, lean: (random() - .5) * .7}));
      this.flow = Array.from({length: 34}, () => ({at: random(), high: .045 + .24 * random(), z: -.30 + .30 * random(), pace: .8 + .5 * random(), spin: random() * TAU, tilt: random()}));
      this.specks = Array.from({length: FATS}, (_, i) => ({at: random(), high: .016 + .13 * random() ** 1.6, z: -.24 * random() + .004, pace: .8 + .4 * random(), stay: i < 130, late: random(), x: (random() + random() - 1) * .21, q: .10 + .42 * random() ** 1.3, size: .75 + .6 * random(), shown: random()}));
      this.eaters = [[-.028, .62], [.062, .60], [-.108, .56], [.128, .52], [.018, .34], [-.066, .30], [.094, .28]].map(([x, q], i) => ({x, q, big: .046 + .012 * random(), turn: random() * TAU, late: i / (EATERS + 1.4),
        beads: Array.from({length: 18}, () => { const h = .15 + .85 * random(), a = random() * TAU, r = Math.sqrt(1 - h * h); return [r * Math.cos(a), r * Math.sin(a), h, .16 + .12 * random()]; })}));
      Object.assign(this, {at: new T.Vector3(), to: new T.Vector3(), axis: new T.Vector3(), size: new T.Vector3(), up: new T.Vector3(0, 1, 0), m: new T.Matrix4(), q: new T.Quaternion(), tone: new T.Color(), pale: new T.Color('#eadfe8'), full: new T.Color('#f2d08a'), swell: -1});
      this.shape(0);
    }

    rowAt(j) { return j < 2 ? .0016 : -DEEP * ((j - 2) / (this.rug[1] - 2)) ** 1.25; }
    // Bề dày áo trong tại một chỗ, khi mảng xơ vữa đã lớn tới mức swell.
    thick(x, z, swell = this.swell) { return INTIMA + SWELL * swell * Math.exp(-((Math.abs(x) / .19) ** 3)) * (1 - .45 * ease(-z / DEEP)); }
    shape(swell) {
      if (swell === this.swell) return; this.swell = swell; this.u.uSwell.value = swell;
      const [nx, ny] = this.face, cut = this.cut.geometry.attributes, [mx, mz] = this.rug, rug = this.lining.geometry.attributes.position;
      for (let i = 0; i <= nx; i += 1) { const x = mix(-SIDE, SIDE, i / nx), top = this.thick(x, 0); for (let j = 0; j <= ny; j += 1) { const lay = j < 13 ? j / 12 - 1 : (j - 13) / (ny - 13), k = i * (ny + 1) + j; cut.position.setXYZ(k, x, lay < 0 || j < 13 ? lay * MEDIA : lay * top, 0); cut.lay.setX(k, j < 13 ? Math.min(lay, -.0001) : lay); } }
      for (let i = 0; i <= mx; i += 1) for (let j = 0; j <= mz; j += 1) { const x = mix(-SIDE, SIDE, i / mx), z = this.rowAt(j); rug.setXYZ(i * (mz + 1) + j, x, this.thick(x, z) + this.humps[i * (mz + 1) + j], z); }
      for (const {geometry} of [this.cut, this.lining]) { geometry.attributes.position.needsUpdate = true; geometry.computeVertexNormals(); geometry.computeBoundingSphere(); } cut.lay.needsUpdate = true;
    }

    // fray: lá đàn hồi đã đứt tới đâu; injury: lớp lót bị hại tới đâu; load: mỡ xấu trong máu nhiều tới đâu; intake: phần mỡ đã chui vào; eaters: bạch cầu đã vào ăn; swell: áo trong đã dày lên; push: nhịp máu ép vào thành; foes: những thứ có hại trong máu.
    step(time, {fray, injury, load, intake, eaters, swell}, push, foes = []) {
      const {at, to, axis, size, m, q, up, tone, u} = this, lay = (mesh, i, x, y = x, z = x) => mesh.setMatrixAt(i, m.compose(at, q, size.set(x || 1e-5, y || 1e-5, z || 1e-5))), top = (x, z) => this.thick(x, z) + .008;
      this.shape(Math.round(swell * 48) / 48); u.uHurt.value = injury; u.uFray.value = fray; u.uFat.value = span(intake, .3, 1); this.group.children.forEach(it => { it.position.y = -push; });
      this.spikes.forEach((it, i) => { at.set(it.x, top(it.x, it.z) + .006, it.z); q.setFromAxisAngle(axis.set(0, 0, 1), it.lean); lay(this.hooks, i, span(injury, it.late, it.late + .5)); });
      const ride = (it, speed) => ((it.at + time * speed * it.pace) % 1) * 2 * (SIDE + .02) - SIDE - .02, fade = x => span(SIDE + .02 - Math.abs(x), 0, .05);
      this.flow.forEach((it, i) => { const x = ride(it, .085); at.set(x, top(x, it.z) + it.high, it.z); q.setFromAxisAngle(axis.set(Math.sin(it.spin), .4, Math.cos(it.spin)).normalize(), it.spin + time * (it.tilt - .3)); lay(this.reds, i, fade(x)); });
      q.identity(); this.specks.forEach((it, i) => {          // hạt nào ở lại thì ghé vào lớp lót, chui xuyên qua tế bào, rồi lắng xuống phần sâu
        const x = ride(it, .06), high = top(x, it.z) + it.high, go = it.stay ? clamp((intake * 1.15 - it.late) / .15) : 0; at.set(x, high, it.z);
        if (go) { const gate = it.x - .012, sill = top(gate, 0) + .010, home = .008 + it.q * (this.thick(it.x, 0) - .012); if (go < .35) at.lerp(to.set(gate, sill, .003), ease(go / .35)); else at.set(mix(gate, it.x, (go - .35) / .65), mix(sill, home, ease((go - .35) / .65)), .003 + .002 * Math.sin(i)); }
        lay(this.fats, i, it.shown < load || go ? it.size * (go ? 1 : fade(x)) : 0);
      });
      this.eaters.forEach((it, i) => {          // lăn trên lớp lót, vướng vào móc, lách qua kẽ, rồi ăn mỡ và phình ra
        const go = clamp((eaters - it.late) * 2.6), roll = ease(clamp(go / .34)), dive = ease(clamp((go - .34) / .22)), fed = ease(clamp((go - .52) / .48)), small = .022, r = mix(small, it.big, fed), x = mix(-SIDE + .02, it.x, roll), hover = top(x, 0) + small * .92, home = Math.max(r * .72, it.q * this.thick(it.x, 0));
        const thin = 1 - .52 * Math.sin(Math.PI * dive), seen = span(go, 0, .06); at.set(x, mix(hover, home, dive), mix(.004, -.004, dive)); q.setFromAxisAngle(axis.set(0, 0, 1), it.turn - roll * 7 * (1 - dive)); if (dive > 0) q.setFromAxisAngle(axis.set(0, 0, 1), (it.turn - 7) * 0);
        lay(this.cells, i, r * thin * seen, r / thin * seen, r * .82 * seen); this.cells.setColorAt(i, tone.copy(this.pale).lerp(this.full, fed));
        to.copy(at); at.set(to.x - r * .28 * thin, to.y + r * .24 / thin, to.z + r * .56); lay(this.cores, i, r * .40 * thin * seen, r * .30 / thin * seen, r * .24 * seen);
        it.beads.forEach(([a, b, c, fat], k) => { at.set(to.x + a * r * .80, to.y + b * r * .80, to.z + c * r * .70); lay(this.drops, i * 18 + k, r * fat * span(fed, k / 24, k / 24 + .3)); });
      });
      foes = foes.filter(kind => FOES[kind]); for (const [kind, mesh] of this.foes) mesh.visible = foes.includes(kind); for (const foe of foes) {          // mỡ đã có hạt riêng, không tính là thứ gây hại
        if (!this.foes.has(foe)) { const {color, size: big, shape} = AGENTS[foe], mesh = this.swarm(speck(this.T, shape, big), new this.T.MeshPhysicalMaterial({color, roughness: .35, clearcoat: .6, emissive: color, emissiveIntensity: .2}), 90, ...FOES[foe], this.group); mesh.userData.items = Array.from({length: 90}, () => ({at: this.random(), high: .012 + .12 * this.random() ** 1.8, z: -.28 * this.random(), pace: .7 + .5 * this.random(), stick: this.random() < .4, x: (this.random() + this.random() - 1) * .24, late: this.random(), spin: this.random() * TAU})); this.foes.set(foe, mesh); }
        const mesh = this.foes.get(foe); mesh.count = Math.round(90 / foes.length); mesh.userData.items.slice(0, mesh.count).forEach((it, i) => { const x = ride(it, .07), on = it.stick ? ease(clamp((injury * 1.2 - it.late) / .2)) : 0; at.set(x, top(x, it.z) + it.high, it.z).lerp(to.set(it.x, top(it.x, it.z) + .006, it.z), on); q.setFromAxisAngle(axis.set(.6, .7, .4).normalize(), it.spin + time * (1 - on)); lay(mesh, i, on ? .9 : fade(x) * .9); }); mesh.instanceMatrix.needsUpdate = true;
      }
      for (const mesh of [this.hooks, this.reds, this.fats, this.cells, this.cores, this.drops]) mesh.instanceMatrix.needsUpdate = true; this.cells.instanceColor.needsUpdate = true;
    }
    name(ray) {          // bấm vào mặt cắt thì nói đang ở lớp nào
      const got = named(this.names, ray); if (!got || got.pro !== 'Arterial wall') return got;
      const y = this.body.worldToLocal(got.at.clone()).y, [text, pro] = y > .006 ? ['Áo trong: nơi mỡ xấu mắc lại', 'Tunica intima'] : y > -.006 ? ['Lá đàn hồi trong', 'Internal elastic lamina'] : ['Áo giữa: cơ trơn và lá đàn hồi', 'Tunica media']; return {...got, text, pro};
    }
  }

  // Một động mạch nhỏ ở cẳng tay, phóng to 500 lần (1 đơn vị là 200 µm), nửa trên mở ra. Bề dày thành so với lòng mạch đúng như đo trên người (Ritt 2008): 0,28 lúc khoẻ, 0,36 khi tăng huyết áp,
  // còn lượng thành mạch không đổi (Korsgaard 1993). Vậy lòng mạch hẹp đi 13%, và theo định luật Poiseuille máu khó đi hơn 1,8 lần. Cơ trơn quấn vòng quanh lòng mạch, mỗi tế bào là một con thoi nằm so le với tế bào bên cạnh.
  const BORE = .175, STOUT = [.28, .36], TIGHT = BORE * Math.sqrt(((1 + STOUT[0]) ** 2 - 1) / ((1 + STOUT[1]) ** 2 - 1)), GAPE = 1.22, LEDGE = -.03, REACH = .8, BEADS = 17, PUFFS = 90;
  const SPINDLE = `vec4 spindle(float turn, float y) { float u = turn * 3. / 6.28319, t = y / .031, c = .25 * cos(6.28319 * u), k = floor(t), s = mod(k, 2.) < .5 ? 1. : -1.;
    if (t < k + s * c) { k -= 1.; s = -s; } else if (t > k + 1. - s * c) { k += 1.; s = -s; } float low = k + s * c, high = k + 1. - s * c;
    return vec4(fract(u + (s > 0. ? 0. : .5)) - .5, 2. * (t - low) / (high - low) - 1., min(t - low, high - t), k * 7. + floor(u + (s > 0. ? 0. : .5))); }
    float swelling(vec3 p) { vec4 s = spindle(atan(p.x, p.z), p.y); return .0105 * sqrt(max(0., 1. - s.y * s.y)) * (1. - .5 * pow(2. * abs(s.x), 4.)) + .0045 * exp(-s.x * s.x / .008 - s.y * s.y / .3); }\n`;
  class Arteriole {
    constructor(T) {
      const random = lots(41), one = value => ({value}), skin = more => new T.MeshPhysicalMaterial({roughness: .42, clearcoat: .5, clearcoatRoughness: .3, ...more}), OUT = BORE * (1 + STOUT[0]), dir = a => [Math.sin(a), Math.cos(a)];
      this.T = T; this.group = new T.Group(); this.names = []; this.u = {uIn: one(BORE), uOut: one(OUT)}; this.run = 0;
      const add = (mesh, text, pro) => { mesh.frustumCulled = false; this.group.add(mesh); if (text) this.names.push([mesh, text, pro]); return mesh; };
      const swarm = (geometry, material, count, text, pro) => { const mesh = add(new T.InstancedMesh(geometry, material, count), text, pro); mesh.instanceMatrix.setUsage(T.DynamicDrawUsage); return mesh; };
      const move = `float deep = (length(position.xz) - ${BORE}) / ${(BORE * STOUT[0]).toFixed(6)}; transformed.xz = normalize(position.xz) * mix(uIn, uOut, deep);`, open = `float turn = atan(v_at.x, v_at.z); if (abs(turn) < ${GAPE} && v_at.y > ${LEDGE}) discard;`;

      // Mặt ngoài: cơ trơn quấn vòng quanh. Mặt trong: lớp lót, tế bào dài theo dòng máu
      const shell = r => sheet(T, 72, 2, (i, j) => { const [x, z] = dir(i * TAU); return [x * r, mix(-REACH, REACH, j), z * r]; });
      const coat = add(new T.Mesh(shell(OUT), tinted(T, {roughness: .46, clearcoat: .45, move, help: SPINDLE, bumps: 'swelling(v_at)'}, {}, this.u, `${open} vec4 s = spindle(turn, v_at.y);
        vec3 tone = mix(vec3(.80, .37, .32), vec3(.66, .25, .22), .5 + .5 * sin(s.w * 2.3) * smoothstep(.5, .3, abs(s.x))); tone = mix(tone, vec3(.40, .22, .33), smoothstep(1., .45, length(vec2(s.x / .10, s.y / .62)))); diffuseColor.rgb = mix(vec3(.30, .07, .07), tone, smoothstep(0., .16, s.z));`)), 'Cơ trơn quấn quanh mạch', 'Vascular smooth muscle cell');
      const lining = add(new T.Mesh(shell(BORE), tinted(T, {roughness: .4, clearcoat: .5, side: T.DoubleSide, move}, {}, this.u, `${open} float c = turn * 18. / 6.28319 + .13 * sin(v_at.y * 36.), col = floor(c), b = c - col - .5, a = fract(v_at.y / .17 + fract(col * .618) + .16 * sin(b * 5.)) - .5;
        float edge = max(smoothstep(.41, .49, abs(b)), smoothstep(.47, .497, abs(a))), core = smoothstep(1., .55, length(vec2(a / .17, b / .26))); diffuseColor.rgb = mix(mix(vec3(.93, .60, .53), vec3(.62, .36, .44), core * .5), vec3(.50, .16, .14), edge * .7);`)), 'Lớp lót trong lòng mạch', 'Endothelium');
      for (const it of [coat, lining]) it.userData.shell = true;
      // Mặt cắt: lớp lót, lá đàn hồi trong, ba lớp cơ trơn. Cắt dọc thì thấy cơ trơn bị cắt ngang, cắt ngang thì thấy cơ trơn chạy vòng
      const side = a => sheet(T, 1, 1, (i, j) => { const [x, z] = dir(a), r = mix(BORE, OUT, i); return [x * r, mix(LEDGE, REACH, j), z * r]; }, 'across', 0);
      const ledge = sheet(T, 40, 1, (i, j) => { const [x, z] = dir(mix(-GAPE, GAPE, i)), r = mix(BORE, OUT, j); return [x * r, LEDGE, z * r]; }, 'across', 1);
      const paint = `float turn = atan(v_at.x, v_at.z), deep = (length(v_at.xz) - ${BORE}) / ${(BORE * STOUT[0]).toFixed(6)}, q = (deep - .17) / .83 * 3., row = floor(q); vec3 tone = vec3(.86, .46, .40);
        vec2 g = v_across < .5 ? vec2(fract(v_at.y / .036 + .5 * mod(row, 2.)) - .5, fract(q) - .5) : vec2(fract(turn * 3. / 6.28319 + .37 * row) - .5, fract(q) - .5);
        float cell = v_across < .5 ? smoothstep(.50, .42, length(g)) : smoothstep(.5, .40, abs(g.y)) * smoothstep(.5, .485, abs(g.x)), core = v_across < .5 ? smoothstep(.20, .13, length(g)) * step(.4, fract(floor(v_at.y / .036 + .5 * mod(row, 2.)) * .37 + row * .61)) : smoothstep(1., .7, length(g / vec2(.10, .24)));
        tone = mix(vec3(.96, .76, .68), mix(vec3(.72, .27, .23), vec3(.80, .36, .30), fract(row * .5) * 2.), cell); tone = mix(tone, vec3(.33, .18, .30), core); tone = mix(tone, vec3(1., .91, .70), smoothstep(.17, .155, deep)); diffuseColor.rgb = mix(tone, vec3(.90, .52, .46), smoothstep(.105, .09, deep));`;
      const face = tinted(T, {roughness: .55, clearcoat: .3, side: T.DoubleSide, move}, {across: 1}, this.u, paint); for (const g of [side(-GAPE), side(GAPE), ledge]) add(new T.Mesh(g, face), 'Thành mạch nhỏ, cắt ra', 'Arteriolar wall');

      // Vạch trắng: lòng mạch lúc khoẻ rộng tới đâu
      this.mark = add(new T.Mesh(joined(T, Array.from({length: 13}, (_, i) => { const a = mix(-GAPE, GAPE, (i + .5) / 13); return new T.BoxGeometry(.020, .0016, .0034).rotateY(a).translate(dir(a)[0] * BORE, LEDGE + .0022, dir(a)[1] * BORE); })), new T.MeshBasicMaterial({color: '#ffffff'})), 'Lòng mạch lúc khoẻ', 'Normal lumen');
      // Dây thần kinh giao cảm: những chỗ phình nhả chất làm cơ trơn co lại
      const path = new T.CatmullRomCurve3([[-2.9, -.46], [-2.2, -.46], [-1.6, -.43], [-1.05, -.38], [-.45, -.27], [.15, -.225], [.75, -.17], [1.25, -.04], [1.48, .20], [1.42, .48], [1.6, .80]].map(([a, y]) => new T.Vector3(dir(a)[0] * (OUT + .016), y, dir(a)[1] * (OUT + .016)))); this.path = path;
      this.nerve = add(new T.Mesh(new T.TubeGeometry(path, 140, .0042, 8), skin({color: '#e8c35a', emissive: '#7a5410', emissiveIntensity: .35})), 'Dây thần kinh giao cảm', 'Sympathetic nerve fibre');
      this.beads = swarm(new T.SphereGeometry(.0092, 16, 12), skin({color: '#ffffff', emissive: '#5a3c08', emissiveIntensity: .4}), BEADS, 'Chỗ dây thần kinh nhả chất co mạch', 'Varicosity');
      this.puffs = swarm(new T.SphereGeometry(.0040, 10, 8), skin({color: '#d86bff', emissive: '#8a2fb5', emissiveIntensity: .5}), PUFFS, 'Chất làm mạch co lại', 'Noradrenaline');
      this.reds = swarm(redcell(T, .0195), skin({color: '#c41f1b', roughness: .45, clearcoat: .3}), 64, 'Hồng cầu', 'Red blood cell');
      this.flow = Array.from({length: 64}, () => ({at: random(), a: random() * TAU, r: Math.sqrt(random()), spin: random() * TAU, tilt: random()})); this.dust = Array.from({length: PUFFS}, () => ({bead: Math.floor(random() * BEADS), late: random(), a: (random() - .5) * .22, y: (random() - .5) * .07, shown: random()}));
      Object.assign(this, {at: new T.Vector3(), to: new T.Vector3(), axis: new T.Vector3(), size: new T.Vector3(), m: new T.Matrix4(), q: new T.Quaternion(), tone: new T.Color(), dim: new T.Color('#e8c35a'), lit: new T.Color('#fff6c8')});
    }

    // Lòng mạch rộng tới đâu khi đã hẹp tới mức narrow; ngoài ra còn bao nhiêu phần sức cản: tỉ lệ nghịch với luỹ thừa bốn của bán kính.
    bore(narrow) { return mix(BORE, TIGHT, narrow); }
    // narrow: thành mạch đã dày lên, lòng hẹp lại tới đâu; alarm: dây thần kinh phát nhiều hay ít; push: nhịp mạch đẩy thành mạch; speed: máu chảy nhanh tới đâu.
    step(time, dt, {narrow, alarm, speed}, push) {
      const {at, to, axis, size, m, q, tone, u} = this, bore = this.bore(narrow), out = Math.sqrt(bore * bore + (BORE * (1 + STOUT[0])) ** 2 - BORE * BORE), k = out / (BORE * (1 + STOUT[0])), lay = (mesh, i, s) => mesh.setMatrixAt(i, m.compose(at, q, size.setScalar(s || 1e-5)));
      u.uIn.value = bore + push; u.uOut.value = out + push * .8; this.mark.visible = narrow > .06; this.nerve.scale.set(k, 1, k); this.run += dt * speed;
      this.flow.forEach((it, i) => { const y = ((it.at + this.run * .13 * (1.25 - .5 * it.r * it.r)) % 1) * 2 * REACH - REACH, r = it.r * (bore - .021); at.set(Math.sin(it.a) * r, y, Math.cos(it.a) * r); q.setFromAxisAngle(axis.set(Math.sin(it.spin), .35, Math.cos(it.spin)).normalize(), it.spin + time * (it.tilt - .4)); lay(this.reds, i, 1); });
      q.identity(); for (let i = 0; i < BEADS; i += 1) { this.path.getPointAt((i + .6) / BEADS, at); at.x *= k; at.z *= k; const wave = Math.exp(-(((time * .55 - i / BEADS) % 1 + 1) % 1) * 7) * alarm; lay(this.beads, i, 1 + .45 * wave); this.beads.setColorAt(i, tone.copy(this.dim).lerp(this.lit, wave)); }
      this.dust.forEach((it, i) => { this.path.getPointAt((it.bead + .6) / BEADS, at); const t = (time * .55 + it.late) % 1, a = Math.atan2(at.x, at.z) + it.a, y = at.y + it.y; to.set(Math.sin(a) * (OUT_OF(k) + .006), y, Math.cos(a) * (OUT_OF(k) + .006)); at.x *= k; at.z *= k; at.lerp(to, ease(t)); lay(this.puffs, i, it.shown < alarm ? span(t, 0, .15) * (1 - span(t, .75, 1)) : 0); });
      for (const mesh of [this.reds, this.beads, this.puffs]) mesh.instanceMatrix.needsUpdate = true; this.beads.instanceColor.needsUpdate = true;
    }
    name(ray) {          // phần thành mạch đã mở ra thì tia đi xuyên qua
      const gone = ({object, point}) => { if (!object.userData.shell) return false; const p = this.group.worldToLocal(point.clone()); return p.y > LEDGE && Math.abs(Math.atan2(p.x, p.z)) < GAPE; };
      return named(this.names, {intersectObjects: (...list) => ray.intersectObjects(...list).filter(hit => !gone(hit))});
    }
  }
  const OUT_OF = k => BORE * (1 + STOUT[0]) * k;

  // Phần dùng chung của các khối phóng to: thêm hình, thêm bầy hạt, đọc tên khi bấm vào.
  class Block {
    constructor(T, seed) {
      Object.assign(this, {T, group: new T.Group(), names: [], random: lots(seed), at: new T.Vector3(), to: new T.Vector3(), axis: new T.Vector3(), size: new T.Vector3(), m: new T.Matrix4(), q: new T.Quaternion(), up: new T.Vector3(0, 1, 0), swarms: []});
      this.skin = more => new T.MeshPhysicalMaterial({roughness: .42, clearcoat: .5, clearcoatRoughness: .3, ...more});
    }
    add(mesh, text, pro) { mesh.frustumCulled = false; this.group.add(mesh); if (text) this.names.push([mesh, text, pro]); return mesh; }
    swarm(geometry, material, count, text, pro) { const mesh = this.add(new this.T.InstancedMesh(geometry, material, count), text, pro); mesh.instanceMatrix.setUsage(this.T.DynamicDrawUsage); this.swarms.push(mesh); return mesh; }
    motes(kind, count, name = FOES[kind]) { const {color, size, shape} = AGENTS[kind]; return this.swarm(speck(this.T, shape, size), new this.T.MeshPhysicalMaterial({color, roughness: .35, clearcoat: .6, emissive: color, emissiveIntensity: .35}), count, ...name); }
    lay(mesh, i, at, scale) { mesh.setMatrixAt(i, this.m.compose(at, this.q, this.size.setScalar(scale > 1e-3 ? scale : 1e-5))); }
    curve(points) { return new this.T.CatmullRomCurve3(points.map(p => new this.T.Vector3(...p))); }
    done() { for (const mesh of this.swarms) mesh.instanceMatrix.needsUpdate = true; }
    // Chỗ đã cắt bỏ (gone) thì tia đi xuyên qua
    name(ray) { const open = ({object, point}) => object.userData.gone && object.userData.gone(this.group.worldToLocal(point.clone())); return named(this.names, {intersectObjects: (...list) => ray.intersectObjects(...list).filter(hit => !open(hit))}); }
  }

  // Túi phổi (phế nang) cắt ngang, phóng to 500 lần (1 đơn vị là 200 µm). Mỗi túi rộng khoảng 200 µm (Ochs 2004); mao mạch nằm trong vách chung của hai túi; lớp ngăn không khí với máu dày chừng 2 µm (Knudsen 2018).
  // CUPS: tâm các túi. Vách nằm trên đường trung trực giữa hai tâm; những tâm từ SACS trở đi chỉ để giới hạn các túi ngoài rìa. Vách giữa túi 0 và túi 1 có một mao mạch chạy dọc theo mặt cắt.
  const SACS = 10, CUPS = [[-.50, -.02], [.50, .03], [.08, .86], [-.89, .93], [1.08, .79], [-1.45, .06], [1.50, -.09], [-.10, -.87], [-1.08, -.81], [.90, -.95], [-1.5, 1.72], [-.47, 1.76], [.52, 1.74], [1.5, 1.7], [-1.52, -1.74], [-.5, -1.76], [.48, -1.72], [1.5, -1.75], [-2.0, .86], [2.0, .9], [-2.5, 0], [2.5, 0], [-2.0, -.88], [2.0, -.86]];
  const SEPTUM = .066, BLOOD = .0215, CUP = .52, FRAIL = ['0-2', '1-2', '2-3', '0-7'], CELLS = 14, MOTES = 96;
  class Alveoli extends Block {
    constructor(T, cloud) {
      super(T, 77); const {random, skin} = this, one = value => ({value}); this.foes = new Map(); this.u = {...cloud, uTar: one(0), uBroken: one(0)};
      const walls = CUPS.slice(0, SACS).map(([x, y], me) => CUPS.map(([a, b], other) => ({other, far: Math.hypot(a - x, b - y) / 2, turn: Math.atan2(b - y, a - x), pair: [me, other].sort((p, q) => p - q).join('-')})).filter(it => it.other !== me && it.far < .85));
      // Từ tâm nhìn theo hướng a: vách gần nhất, đường giữa vách cách bao xa, mép trong (đã bo góc) cách bao xa
      const look = (me, a) => { let best = null, sum = 0; for (const wall of walls[me]) { const c = Math.cos(a - wall.turn); if (c < .15) continue; const mid = wall.far / c; if (!best || mid < best.mid) best = {wall, mid, along: mid * Math.sin(a - wall.turn)}; sum += ((wall.far - SEPTUM / 2) / c) ** -18; } return {...best, rim: sum ** (-1 / 18)}; };
      const TURNS = 132, rounds = walls.map((_, me) => Array.from({length: TURNS + 1}, (_, i) => look(me, i / TURNS * TAU))), reach = new Map(); for (const round of rounds) for (const {wall, along} of round) { const [from, to] = reach.get(wall) || [9, -9]; reach.set(wall, [Math.min(from, along), Math.max(to, along)]); }
      const room = ({wall, along}) => Math.min(along - reach.get(wall)[0], reach.get(wall)[1] - along), flag = it => it.wall.pair === '0-1' ? -1 : FRAIL.includes(it.wall.pair) ? span(room(it), .03, .13) : 0, at = (me, i, r, z) => { const a = i * TAU; return [CUPS[me][0] + r * Math.cos(a), CUPS[me][1] + r * Math.sin(a), z]; }, cell = me => i => rounds[me][Math.round(i * TURNS)];
      const move = 'transformed.z = min(transformed.z, -.46 * max(0., cut.w) * uBroken * (.88 + .16 * sin(cut.y * 41.) * sin(cut.y * 17. + 1.))); v_at = transformed;';
      // Lòng túi: mao mạch đan thành lưới ngay dưới lớp lót
      const cup = me => sheet(T, TURNS, 15, (i, j) => { const it = cell(me)(i), a = j * TAU / 4; return at(me, i, it.rim * Math.cos(a) ** .55, -CUP * Math.sin(a) ** .9); }, 'cut', (i, j) => { const it = cell(me)(i); return [0, it.along, 0, Math.max(0, flag(it))]; });
      this.add(new T.Mesh(joined(T, walls.map((_, me) => cup(me)), ['cut']), tinted(T, {roughness: .5, clearcoat: .22, emissive: '#5a1a12', emissiveIntensity: .5, side: T.DoubleSide, move, relief: 'smoothstep(0., .9, net(v_at * 1.4).r) * .010'}, {cut: 4}, this.u, `vec2 mesh = net(v_at * 1.4); float vein = smoothstep(.02, .34, mesh.r), run = .5 + .5 * sin(dot(v_at, vec3(63., 88., 51.)) - uTime * 6. + mesh.g * 6.3);
        vec3 tone = mix(vec3(.90, .55, .47), mix(vec3(.54, .085, .08), vec3(.80, .17, .13), run), vein * .9); tone = mix(tone, vec3(.055, .045, .055), uTar * .85 * smoothstep(.18, .55, grain(v_at * 19.) + .25 * grain(v_at * 61.)));
        diffuseColor.rgb = tone * mix(.40, 1., smoothstep(-.52, -.01, v_at.z));`)), 'Lòng túi phổi, mao mạch đan như lưới', 'Alveolar surface with capillary network');
      // Mặt cắt của vách: mao mạch bị cắt ngang, có hồng cầu bên trong
      const strip = me => sheet(T, TURNS, 1, (i, j) => { const it = cell(me)(i); return at(me, i, j ? it.rim : it.mid + .007, j ? 0 : -.0004 * me); }, 'cut', (i, j) => { const it = cell(me)(i); return [(j ? it.mid - it.rim : -.007) * Math.cos(i * TAU - it.wall.turn) / (SEPTUM / 2), it.along, room(it), flag(it)]; });
      const face = this.add(new T.Mesh(joined(T, walls.map((_, me) => strip(me)), ['cut']), tinted(T, {roughness: .55, clearcoat: .3, side: T.DoubleSide, move}, {cut: 4}, this.u, `float c = abs(v_cut.x) * ${(SEPTUM / 2).toFixed(4)}, spot = v_cut.y / .098 + .5; if (v_cut.w < -.5 && c < ${BLOOD.toFixed(4)} && v_cut.z > .05) discard;
        float slot = floor(spot), fate = fract(sin(slot * 12.9898 + v_cut.w * 3.) * 43758.5453), oval = length(vec2((fract(spot) - .5) * .098 / (.026 + .012 * fate), c / .0205)), gone = smoothstep(.10, .55, max(0., v_cut.w) * uBroken), shown = step(-.5, v_cut.w) * smoothstep(.075, .095, v_cut.z) * (1. - gone);
        vec3 tone = mix(vec3(.90, .60, .54), vec3(.80, .46, .42), .5 + .5 * grain(vec3(v_at.xy * 70., 2.))); tone = mix(tone, vec3(.56, .20, .20), shown * smoothstep(1.22, 1.08, oval)); tone = mix(tone, vec3(.33, .045, .05), shown * smoothstep(1.02, .94, oval));
        tone = mix(tone, vec3(.74, .12, .10), shown * step(.22, fate) * smoothstep(.76, .68, oval)); tone = mix(tone, vec3(.52, .06, .06), shown * step(.22, fate) * smoothstep(.34, .10, oval)); diffuseColor.rgb = mix(mix(tone, vec3(.52, .19, .19), smoothstep(.0296, .0318, c)), mix(vec3(.90, .55, .47), vec3(.66, .12, .10), smoothstep(.02, .34, net(v_at * 1.4).r) * .9) * .44, gone);`)), 'Vách phổi, cắt ngang', 'Alveolar septum'); face.userData.gone = p => Math.abs((p.x - mid[0]) * N[0] + (p.y - mid[1]) * N[1]) < BLOOD && Math.abs((p.y - mid[1]) * N[0] - (p.x - mid[0]) * N[1]) < half;
      // Mao mạch nằm dọc trong vách giữa hai túi
      const [[ax, ay], [bx, by]] = CUPS, far = Math.hypot(bx - ax, by - ay), N = [(bx - ax) / far, (by - ay) / far], [from, to] = reach.get(walls[0].find(it => it.pair === '0-1')), own = (from + to) / 2, mid = [(ax + bx) / 2 - N[1] * own, (ay + by) / 2 + N[0] * own], half = (to - from) / 2 - .05; this.half = half;
      this.spot = (out, along, off = 0, z = 0) => out.set(mid[0] - N[1] * along + N[0] * off, mid[1] + N[0] * along + N[1] * off, z); const p = new T.Vector3();
      this.add(new T.Mesh(sheet(T, 60, 14, (i, j) => { const a = j * TAU / 2; this.spot(p, mix(-half, half, i), BLOOD * Math.cos(a), -BLOOD * Math.sin(a)); return [p.x, p.y, p.z]; }), skin({color: '#7d1c1a', side: T.DoubleSide})), 'Mao mạch trong vách phổi', 'Alveolar capillary');
      this.reds = this.swarm(redcell(T, .0185), skin({color: '#d2281f', emissive: '#4a0806', emissiveIntensity: .35}), CELLS, 'Hồng cầu', 'Red blood cell');
      this.eaters = this.add(new T.Mesh(joined(T, [[-.098, .150, -.050, .046], [.112, -.105, -.060, .050], [-.36, -.34, -.27, .052], [.16, .62, -.26, .05], [.80, .33, -.27, .052]].map(([x, y, z, r]) => { const g = new T.SphereGeometry(1, 30, 22), at = g.getAttribute('position'); for (let i = 0; i < at.count; i += 1) { const [a, b, c] = [at.getX(i), at.getY(i), at.getZ(i)], k = r * (.80 + .42 * noise(a * 1.7 + x * 9, b * 1.7, c * 1.7 + y * 9) + .12 * noise(a * 5 + 3, b * 5 + x, c * 5)); at.setXYZ(i, a * k, b * k, c * k * .8); } g.computeVertexNormals(); return g.translate(x, y, z); })),
        tinted(T, {roughness: .5, clearcoat: .4, bumps: '.0040 * grain(v_at * 120.)'}, {}, this.u, `vec3 p = v_at * 118., f = floor(p), lot = fract(sin(vec3(dot(f, vec3(12.9, 78.2, 37.7)), dot(f, vec3(39.3, 11.1, 83.2)), dot(f, vec3(73.2, 52.2, 9.2)))) * 43758.5453);
          float speck = smoothstep(.16 + .26 * lot.y, .10 + .22 * lot.y, length(fract(p) - .3 - .4 * lot)) * step(1. - uTar * .62, lot.x + .12 * grain(v_at * 40.)); diffuseColor.rgb = mix(mix(vec3(.40, .20, .16), vec3(.60, .37, .29), .5 + .5 * grain(v_at * 60.)), vec3(.05, .04, .05), speck);`)), 'Bạch cầu dọn bụi trong phổi', 'Alveolar macrophage');
      this.flow = Array.from({length: CELLS}, (_, i) => ({at: (i + .5 * random()) / CELLS, tilt: .15 + random() * .75, spin: random() * TAU})); this.home = me => ({cx: CUPS[me][0], cy: CUPS[me][1], round: rounds[me]});
      Object.assign(this, {a: new T.Vector3(), b: new T.Vector3()});
    }

    // Mỗi thứ hít vào: phần lớn đậu lại trong túi, phần nhỏ nhất qua vách vào mao mạch rồi trôi theo máu. inflame không từ ngoài vào mà do bạch cầu trong phổi tiết ra.
    foe(kind) {
      if (!this.foes.has(kind)) {
        const {random} = this, mesh = this.motes(kind, MOTES);
        mesh.userData.items = Array.from({length: MOTES}, (_, i) => { const enter = i % 5 < 3, {cx, cy, round} = this.home(Math.floor(random() * 5)), {rim} = round[Math.floor(random() * 132)], deep = .15 + random() * 1.2, a = random() * TAU, inside = kind === 'inflame', side = random() < .78 ? -1 : 1, far = rim * .94 * Math.cos(deep) ** .55, land = [cx + far * Math.cos(a), cy + far * Math.sin(a), -CUP * Math.sin(deep) ** .9 + .012];
          return {enter, late: random(), pace: .85 + random() * .4, along: (random() * 1.3 - .85) * this.half, side, size: enter ? .62 : inside ? .8 : .9 + random() * .5, spin: random() * TAU, land,          // vào từ phía trước, thẳng trên chỗ sẽ đậu, nên không bay xuyên vách
            start: !enter ? [cx + (land[0] - cx) * .7, cy + (land[1] - cy) * .7, .14 + random() * .2] : inside ? [-.09 + random() * .05, .12 + random() * .06, -.02] : [side * (.08 + random() * .6), .1 + random() * .7, .08 + random() * .22]}; }); this.foes.set(kind, mesh);
      }
      return this.foes.get(kind);
    }
    step(time, {tar, broken, coarse}, foes) {          // coarse: hạt vẽ to lên khi nhìn từ xa
      const {a, b, axis, q, half} = this, lay = (...it) => this.lay(...it), speed = .11; this.u.uTar.value = tar; this.u.uBroken.value = broken;
      this.flow.forEach((it, i) => { const t = (it.at + time * speed / 1) % 1, along = mix(-half, half, t); this.spot(a, along, .0025 * Math.sin(i * 2.4 + time), -.004); q.setFromUnitVectors(this.up, axis.set(Math.sin(it.spin) * it.tilt, Math.cos(it.spin) * it.tilt, 1).normalize()); lay(this.reds, i, a, span(t, 0, .05) * (1 - span(t, .95, 1))); });
      foes = foes.filter(kind => FOES[kind]); for (const [kind, mesh] of this.foes) mesh.visible = foes.includes(kind);
      for (const kind of foes) {
        const mesh = this.foe(kind); mesh.visible = true;
        mesh.userData.items.forEach((it, i) => {
          const u = (time * .10 * it.pace + it.late) % 1, sway = .02 * Math.sin(time * 1.1 + it.spin); q.setFromAxisAngle(axis.set(.6, .7, .4).normalize(), it.spin + time * .8); a.set(...it.start).x += sway;
          if (!it.enter) { a.lerp(b.set(...it.land), ease(u / .5)); return lay(mesh, i, a, it.size * coarse * span(u, 0, .08) * (1 - span(u, .90, 1))); }
          this.spot(b, it.along, it.side * (SEPTUM / 2 + .004), .002); a.lerp(b, ease(u / .42)); if (u > .46) a.lerp(this.spot(b, it.along, it.side * -.004, .004), ease((u - .46) / .10));          // tới vách, rồi qua vách
          const along = it.along + Math.max(0, u - .56) / (.10 * it.pace) * speed * 2 * half; if (u > .56) this.spot(a, along, it.side * -.004 + .006 * Math.sin(it.spin + time), .012); lay(mesh, i, a, it.size * coarse * span(u, 0, .08) * (1 - span(along, half - .05, half)) * (1 - span(u, .96, 1)));
        });
      }
      this.done();
    }
  }

  // Mô mỡ phóng to 500 lần (1 đơn vị là 200 µm). Ở người lớn số tế bào mỡ gần như không đổi (Spalding 2008), nên béo lên là từng tế bào phình to. Tế bào to dễ chết; bạch cầu kéo tới vây quanh (Cinti 2005), tiết chất gây viêm.
  const LARD = {lean: .225, full: .31, gap: 1.27}, HEART = [.10, .02, 0], CROWN = 13;
  class Fat extends Block {
    constructor(T) {
      super(T, 59); const {random} = this, one = value => ({value}), cells = [], step = LARD.lean * 2.03;
      for (let layer = 0; layer < 2; layer += 1) for (let j = -2; j <= 2; j += 1) for (let i = -4; i <= 3; i += 1) cells.push({at: [(i + .5 * (((j + layer) % 2 + 2) % 2)) * step + (random() - .5) * .07, j * step * .87 + layer * step * .29 + (random() - .5) * .07, -layer * step * .82 + (random() - .5) * .06], r: LARD.lean * (.88 + .24 * random())});
      const near = cells.reduce((best, it) => Math.hypot(it.at[0] - HEART[0], it.at[1] - HEART[1], it.at[2] * 3) < Math.hypot(best.at[0] - HEART[0], best.at[1] - HEART[1], best.at[2] * 3) ? it : best); near.r = LARD.lean * 1.08; this.heart = near.at.map(x => x * LARD.gap); this.heartLean = near.at;
      // Một tế bào: quả cầu, chỗ nào chạm tế bào bên cạnh thì bị ép phẳng. Tính hai lần: lúc gầy và lúc đã phình to
      const body = (cell, wide, spread) => { const [cx, cy, cz] = cell.at.map(x => x * spread), R = cell.r * wide / LARD.lean, sides = cells.filter(it => it !== cell).map(it => { const d = it.at.map((x, k) => x * spread - [cx, cy, cz][k]), far = Math.hypot(...d); return {n: d.map(x => x / far), h: .985 * far * R / (R + it.r * wide / LARD.lean)}; }).filter(it => it.h < R * 1.2);
        const g = new T.SphereGeometry(1, 24, 16), p = g.getAttribute('position'); for (let i = 0; i < p.count; i += 1) { const u = [p.getX(i), p.getY(i), p.getZ(i)]; let sum = R ** -12; for (const {n, h} of sides) { const c = u[0] * n[0] + u[1] * n[1] + u[2] * n[2]; if (c > .2) { const k = (c / h) ** 2, kk = k * k; sum += kk * kk * kk; } } const r = sum ** (-1 / 12); p.setXYZ(i, cx + u[0] * r, cy + u[1] * r, cz + u[2] * r); } g.computeVertexNormals(); return g; };
      this.u = {uGrow: one(0), uDying: one(0), uHeart: one(new T.Vector3())};
      const parts = cells.map(cell => { const lean = body(cell, LARD.lean, 1), full = body(cell, LARD.full, LARD.gap); lean.setAttribute('full', full.getAttribute('position')); lean.setAttribute('slant', full.getAttribute('normal')); lean.setAttribute('who', new T.BufferAttribute(new Float32Array(lean.getAttribute('position').count).fill(cell === near ? 1 : 0), 1)); return lean; });
      this.add(new T.Mesh(joined(T, parts, ['full', 'slant', 'who']), tinted(T, {roughness: .26, clearcoat: .85, emissive: '#7a3c00', emissiveIntensity: .35,
        move: 'transformed = mix(position, full, uGrow); vec3 lean = mix(normal, slant, uGrow); if (who > .5) { vec3 away = transformed - uHeart; vec3 at = position * 21.; float fold = grain(at); vec3 slope = vec3(grain(at + vec3(.35, 0., 0.)), grain(at + vec3(0., .35, 0.)), grain(at + vec3(0., 0., .35))) - fold; transformed = uHeart + away * (1. - uDying * (.17 - .10 * fold)); lean = normalize(lean - uDying * 1.5 * slope); } vNormal = normalize(normalMatrix * lean); v_at = transformed;'},
        {full: 3, slant: 3, who: 1}, this.u, `float rim = pow(1. - abs(dot(normalize(vViewPosition), normalize(vNormal))), 2.2); vec3 tone = mix(vec3(.86, .47, .07), vec3(1., .80, .40), rim + .16 * grain(v_at * 7.)); diffuseColor.rgb = mix(tone, mix(vec3(.46, .34, .19), vec3(.80, .70, .52), rim + .25 * grain(v_at * 40.)), v_who * uDying * .9);`)), 'Tế bào mỡ', 'Adipocyte');
      this.seeds = this.swarm(new T.SphereGeometry(.032, 14, 10).scale(1, 1, .4), this.skin({color: '#7d4a86'}), cells.length, 'Nhân tế bào mỡ', 'Adipocyte nucleus'); this.cells = cells.map(it => { const a = random() * TAU, z = .1 + .3 * random(), k = Math.sqrt(1 - z * z); return {at: it.at, r: it.r, d: [k * Math.cos(a), k * Math.sin(a), z]}; });
      // Hai mao mạch luồn phía trước, trong suốt để thấy hồng cầu
      const lines = [[[-1.7, -.62, .02], [-1.1, -.44, .20], [-.62, -.30, .14], [-.18, -.33, .22], [.30, -.36, .20], [.72, -.18, .15], [1.15, .06, .21], [1.7, .12, .04]], [[-1.7, .74, .0], [-1.0, .52, .17], [-.52, .50, .15], [-.05, .60, .18], [.45, .62, .13], [1.0, .86, .12], [1.6, 1.0, .0]]].map(points => this.curve(points)); this.lines = lines;
      this.pipes = this.add(new T.Mesh(joined(T, lines.map(line => new T.TubeGeometry(line, 120, .0245, 10))), new T.MeshPhysicalMaterial({color: '#f3a596', roughness: .2, clearcoat: 1, transparent: true, opacity: .40, side: T.DoubleSide, depthWrite: false})), 'Mao mạch trong mô mỡ', 'Capillary');
      this.reds = this.swarm(redcell(T, .0175), this.skin({color: '#cf2a20', emissive: '#4a0806', emissiveIntensity: .35}), 84, 'Hồng cầu', 'Red blood cell'); this.flow = Array.from({length: 84}, (_, i) => ({line: i % 2, t: (i + random() * .6) / 84, spin: random() * TAU, tilt: random()}));
      const lump = new T.SphereGeometry(1, 22, 16), p = lump.getAttribute('position'); for (let i = 0; i < p.count; i += 1) { const [a, b, c] = [p.getX(i), p.getY(i), p.getZ(i)], k = .047 * (.84 + .30 * noise(a * 2.2 + 2, b * 2.2, c * 2.2) + .14 * noise(a * 6, b * 6 + 3, c * 6)); p.setXYZ(i, a * k, b * k, c * k * .8); } lump.computeVertexNormals();
      this.eaters = this.swarm(lump, this.skin({color: '#cbb0d6', roughness: .55}), CROWN, 'Bạch cầu vây quanh tế bào chết', 'Macrophages, crown-like structure'); this.crowd = Array.from({length: CROWN}, (_, i) => { const a = (i + .3 * random()) / CROWN * TAU, z = .22 + .26 * random(), k = Math.sqrt(1 - z * z); return {d: [k * Math.cos(a), k * Math.sin(a), z], late: random() * .45, from: [.75 * Math.cos(a) + (random() - .5) * .3, .62 * Math.sin(a), .42], spin: random() * TAU}; });
      this.fire = this.motes('inflame', 70); this.oil = this.motes('fat', 46, ['Mỡ thoát vào máu', 'Free fatty acids']); this.sparks = Array.from({length: 116}, (_, i) => ({who: Math.floor(random() * CROWN), late: random(), t: .36 + .22 * random(), off: [(random() - .5) * .03, (random() - .5) * .03, (random() - .5) * .02], spin: random() * TAU, big: 1.3 + .7 * random(), oil: i >= 70}));
    }

    // plump: tế bào đã phình to; dying: một tế bào đã chết; crowd: bạch cầu đã kéo tới
    step(time, {plump, dying, crowd}) {
      const {at, to, axis, q, up, lines, heart, heartLean} = this, spread = mix(1, LARD.gap, plump), ahead = .10 * plump, R = LARD.lean * 1.08 * mix(1, LARD.full / LARD.lean, plump) * (1 - .17 * dying), on = (line, t) => { line.getPointAt(clamp(t), at); at.x *= spread; at.y *= spread; at.z += ahead; return at; };
      this.u.uGrow.value = plump; this.u.uDying.value = dying; this.u.uHeart.value.set(...heartLean.map((x, k) => mix(x, heart[k], plump))); this.pipes.scale.set(spread, spread, 1); this.pipes.position.z = ahead;
      this.cells.forEach((it, i) => { const r = it.r * mix(1, LARD.full / LARD.lean, plump) * .985; q.setFromUnitVectors(axis.set(0, 0, 1), to.set(...it.d)); at.set(...it.at).multiplyScalar(spread).addScaledVector(to, r); this.lay(this.seeds, i, at, 1); });
      this.flow.forEach((it, i) => { on(lines[it.line], (it.t + time * .035) % 1); q.setFromAxisAngle(axis.set(Math.cos(it.spin), .5, Math.sin(it.spin)).normalize(), it.spin + time * (.4 + it.tilt)); this.lay(this.reds, i, at, 1); });
      const ring = it => to.set(...it.d).multiplyScalar(R + .034).add(this.u.uHeart.value);
      this.crowd.forEach((it, i) => { const come = ease((crowd - it.late) / .5); at.set(...it.from).add(this.u.uHeart.value).lerp(ring(it), come); q.setFromAxisAngle(up, it.spin + time * .12); this.lay(this.eaters, i, at, span(crowd, it.late - .02, it.late + .08) * (1 + .05 * Math.sin(time * 1.6 + it.spin))); });
      this.sparks.forEach((it, i) => { const u = (time * .16 + it.late) % 1, mesh = it.oil ? this.oil : this.fire, k = it.oil ? i - 70 : i, start = ring(this.crowd[it.who]).clone(); on(lines[0], it.t + Math.max(0, u - .42) * .42); if (u < .42) at.lerpVectors(start, at.clone(), ease(u / .42)); at.x += it.off[0]; at.y += it.off[1] * .8; at.z += it.off[2]; q.setFromAxisAngle(axis.set(.6, .7, .4).normalize(), it.spin + time); this.lay(mesh, k, at, it.big * span(crowd, .45, .9) * span(u, 0, .06) * (1 - span(u, .92, 1))); });
      this.done();
    }
  }

  // Cầu thận phóng to 500 lần (1 đơn vị là 200 µm): búi mao mạch rộng khoảng 175 µm (Keller 2003) nằm trong một cái bọc. Nước và muối thấm qua thành mạch, gom vào bọc rồi xuống ống thận.
  // Bệnh thận mạn: từng quai mạch xơ lại, máu không qua được nữa, lượng lọc giảm.
  const TUFT = .44, SHELL = .60, LOOPS = 48, DROPS = 150;
  class Glomerulus extends Block {
    constructor(T, time) {
      super(T, 83); const {random} = this, one = value => ({value}), V3 = (...p) => new T.Vector3(...p); this.u = {uTime: time, uScar: one(0)};
      // Búi mạch gồm tám thuỳ, mỗi thuỳ sáu quai mao mạch cuộn quanh nhau
      const lobes = [[0, .72, .12], [.62, .38, .50], [-.66, .34, .42], [.02, .05, .92], [.70, -.35, .30], [-.60, -.42, .45], [.05, -.78, .38], [-.02, -.05, -.80]].map(p => V3(...p).normalize().multiplyScalar(.215));
      this.loops = Array.from({length: LOOPS}, (_, k) => { const mid = lobes[k % 8], e1 = V3(random() - .5, random() - .5, random() - .5).normalize(), e3 = V3(random() - .5, random() - .5, random() - .5).cross(e1).normalize(), e2 = e3.clone().cross(e1), s0 = random() * TAU, wide = .136 + .045 * random();
        return {curve: new T.CatmullRomCurve3(Array.from({length: 12}, (_, j) => { const s = j / 12 * TAU; return e1.clone().multiplyScalar(Math.cos(s)).addScaledVector(e2, Math.sin(s)).addScaledVector(e3, .55 * Math.sin(2 * s + s0)).normalize().multiplyScalar(wide * (1 + .16 * Math.sin(3 * s + s0))).add(mid); }), true), scar: k % 5 < 3 ? .25 + .75 * random() : 0}; });
      const vessel = ({curve, scar}) => { const g = new T.TubeGeometry(curve, 58, .0265, 8, true), long = curve.getLength(), way = new Float32Array(g.getAttribute('position').count), frail = new Float32Array(way.length).fill(scar); for (let i = 0; i < way.length; i += 1) way[i] = Math.floor(i / 9) / 58 * long; g.setAttribute('way', new T.BufferAttribute(way, 1)); g.setAttribute('frail', new T.BufferAttribute(frail, 1)); return g; };
      this.add(new T.Mesh(joined(T, this.loops.map(vessel), ['way', 'frail']), tinted(T, {roughness: .36, clearcoat: .6, move: 'float gone = smoothstep(0., 1., uScar * 1.6 * frail); transformed -= normal * .009 * gone;'}, {way: 1, frail: 1}, this.u, `float gone = smoothstep(0., 1., uScar * 1.6 * v_frail), rim = pow(1. - abs(dot(normalize(vViewPosition), normalize(vNormal))), 2.), cell = abs(fract(v_way * 21. - uTime * 1.2) - .5);
        vec3 tone = mix(mix(vec3(.66, .12, .10), vec3(.84, .20, .15), smoothstep(.36, .20, cell)), vec3(.97, .60, .50), rim * .75); diffuseColor.rgb = mix(tone, mix(vec3(.62, .52, .42), vec3(.84, .77, .66), rim + .3 * grain(v_at * 40.)), gone);`)), 'Quai mao mạch của cầu thận', 'Glomerular capillary loop');
      // Tế bào chân bám ngoài mao mạch, mỗi cái có mấy nhánh ôm quanh
      const arms = Array.from({length: 6}, (_, i) => { const a = i / 6 * TAU + .3 * Math.sin(i * 5), far = .052 + .014 * Math.sin(i * 3.3); return new T.TubeGeometry(this.curve([[.010 * Math.cos(a), .010, .010 * Math.sin(a)], [far * .6 * Math.cos(a), .008, far * .6 * Math.sin(a)], [far * Math.cos(a + .3), -.016, far * Math.sin(a + .3)]]), 7, .0050, 6); });
      this.feet = this.swarm(joined(T, [new T.SphereGeometry(.026, 16, 12).scale(1, .72, .9).translate(0, .008, 0), ...arms]), this.skin({color: '#cdb0dc', roughness: .5}), 44, 'Tế bào chân: lưới lọc', 'Podocyte'); this.grips = Array.from({length: 44}, (_, i) => { const loop = this.loops[i], best = Array.from({length: 24}, (_, j) => loop.curve.getPointAt(j / 24)).reduce((a, b) => b.length() + .5 * b.z > a.length() + .5 * a.z ? b : a), out = best.clone().normalize(); return {at: best.addScaledVector(out, .020), out, scar: loop.scar}; });
      // Cái bọc, mở mặt trước; ống thận đi ra ở dưới, hai mạch máu vào và ra ở trên
      const wall = (r, tone, inside) => new T.Mesh(new T.SphereGeometry(r, 64, 44), tinted(T, {roughness: .5, clearcoat: .3, side: inside ? T.BackSide : T.FrontSide}, {}, this.u, `if (v_at.z > .13 || (v_at.y < -.50 && length(v_at.xz) < .135)) discard; vec3 p = v_at * 15.; float seam = smoothstep(.10, .0, abs(grain(p))); diffuseColor.rgb = mix(${tone}, vec3(.50, .24, .22), seam * .5);`));
      for (const it of [wall(SHELL, 'vec3(.86, .56, .47)', true), wall(SHELL + .03, 'vec3(.72, .40, .34)', false)]) this.add(it, 'Bọc quanh cầu thận', "Bowman's capsule").userData.gone = p => p.z > .13;
      const edge = Math.sqrt(SHELL ** 2 - .13 ** 2), lip = this.skin({color: '#e2a08d', side: T.DoubleSide}); this.add(new T.Mesh(sheet(T, 90, 1, (i, j) => { const a = i * TAU, r = mix(edge, edge + .032, 1 - j); return [r * Math.cos(a), r * Math.sin(a), .13]; }), lip), 'Bọc quanh cầu thận, cắt ra', "Bowman's capsule");
      const drain = this.curve([[0, -.52, 0], [.01, -.70, 0], [.05, -.90, -.02], [.16, -1.12, -.06], [.36, -1.30, -.10]]); this.drain = drain;
      const cut = 'if (v_at.z > .035) discard;', brush = tinted(T, {roughness: .55, clearcoat: .25, side: T.BackSide}, {}, this.u, `${cut} diffuseColor.rgb = mix(vec3(.93, .74, .60), vec3(.80, .52, .44), .5 + .5 * grain(v_at * 70.));`), coat = tinted(T, {roughness: .5, clearcoat: .3}, {}, this.u, `${cut} diffuseColor.rgb = mix(vec3(.74, .42, .36), vec3(.84, .55, .46), .5 + .5 * grain(v_at * 26.));`);
      for (const [r, look] of [[.128, brush], [.185, coat]]) this.add(new T.Mesh(new T.TubeGeometry(drain, 60, r, 26), look), 'Ống thận', 'Proximal tubule').userData.gone = p => p.z > .035;
      for (const side of [-1, 1]) { const p = V3(), n = V3(); this.add(new T.Mesh(sheet(T, 70, 1, (i, j) => { drain.getPointAt(i, p); drain.getTangentAt(i, n); const off = side * (side > 0 ? [.1231, .1816] : [.1816, .1231])[j], k = Math.hypot(n.x, n.y); return [p.x + n.y / k * off, p.y - n.x / k * off, .0352]; }, 'spot', (i, j) => [i * 1.05, side > 0 ? j : 1 - j, 0]), tinted(T, {roughness: .6, clearcoat: .2, side: T.DoubleSide}, {spot: 3}, this.u, `float u = v_spot.x / .078, b = fract(u) - .5; vec3 tone = mix(vec3(.93, .66, .58), vec3(.86, .54, .48), .5 + .5 * grain(v_at * 60.)); tone = mix(tone, vec3(.45, .24, .50), smoothstep(1., .75, length(vec2(b / .21, (v_spot.y - .60) / .24)))); tone = mix(tone, vec3(.66, .36, .34), smoothstep(.45, .49, abs(b)));
          diffuseColor.rgb = mix(tone, vec3(.99, .86, .74), smoothstep(.17, .10, v_spot.y) * (.6 + .4 * sin(v_spot.x * 900.)));`)), 'Ống thận, cắt ra', 'Proximal tubule epithelium'); }
      const trunk = (points, r, text, pro) => this.add(new T.Mesh(new T.TubeGeometry(this.curve(points), 50, r, 16), tinted(T, {roughness: .4, clearcoat: .5}, {}, this.u, `float ring = .5 + .5 * sin(v_at.y * 95. + 3. * sin(v_at.x * 20.)); diffuseColor.rgb = mix(vec3(.66, .20, .17), vec3(.84, .38, .32), ring);`)), text, pro);
      trunk([[-.46, 1.12, .0], [-.30, .92, .02], [-.12, .72, .03], [-.055, .52, .02], [-.03, .36, .0]], .078, 'Mạch đưa máu vào', 'Afferent arteriole'); trunk([[.05, .36, -.02], [.09, .54, -.01], [.20, .74, .0], [.42, .90, -.03], [.66, 1.0, -.06]], .052, 'Mạch đưa máu ra', 'Efferent arteriole');
      const water = () => [new T.SphereGeometry(.0098, 12, 9), this.skin({color: '#49b4f5', emissive: '#1a6fc0', emissiveIntensity: .55, roughness: .15})]; this.drops = this.swarm(...water(), DROPS, 'Nước và muối được lọc ra', 'Glomerular filtrate'); this.path = Array.from({length: DROPS}, (_, i) => { const p = this.loops[Math.floor(random() * LOOPS)].curve.getPointAt(.15 + .7 * random()), d = p.clone().normalize(); if (d.z < -.2) d.z *= -1; return {from: p.addScaledVector(d, .04), d, late: random(), rank: i / DROPS, big: .8 + random() * .6, x: (random() - .5) * .16, z: (random() - .5) * .05, spin: random() * TAU}; });
      this.kept = this.swarm(...water(), 90, 'Muối và nước còn lại trong máu', 'Retained sodium'); this.stay = Array.from({length: 90}, () => ({loop: Math.floor(random() * LOOPS), t: random(), a: random() * TAU, late: random()}));
    }

    // scar: phần quai mạch đã xơ; mỗi quai xơ vào một lúc khác nhau
    step(time, {scar}) {
      const {at, to, axis, q, up} = this; this.u.uScar.value = scar; const through = 1 - .66 * scar;
      this.grips.forEach((it, i) => { q.setFromUnitVectors(up, it.out); at.copy(it.at); this.lay(this.feet, i, at, 1 - .9 * span(scar * 1.6 * it.scar, .2, .9)); });
      q.identity(); this.path.forEach((it, i) => { const u = (time * .115 + it.late) % 1, down = ease((u - .22) / .40); at.copy(it.from).lerp(to.copy(it.d).multiplyScalar(TUFT + .085), ease(u / .22)); if (u > .22) { at.copy(it.d).lerp(to.set(it.x * .5, -1, .06), down).normalize().multiplyScalar(mix(TUFT + .085, .53, down)); } if (u > .62) { this.drain.getPointAt(clamp((u - .62) / .38), at); at.x += it.x; at.z += .01 + it.z; }
        q.setFromAxisAngle(axis.set(.6, .7, .4).normalize(), it.spin + time * .7); this.lay(this.drops, i, at, it.big * clamp((through - it.rank) * 12) * span(u, 0, .06) * (1 - span(u, .94, 1))); });
      this.stay.forEach((it, i) => { const {curve, scar: own} = this.loops[it.loop], t = (it.t + time * .05) % 1; curve.getPointAt(t, at); at.addScaledVector(to.copy(at).normalize(), .031); at.x += .012 * Math.cos(it.a); at.y += .012 * Math.sin(it.a); this.lay(this.kept, i, at, own ? 0 : span(scar, .35 + .5 * it.late, .45 + .5 * it.late)); });
      this.done();
    }
  }

  // Sợi tơ (fibrin) mọc dần. knit: lúc sợi bắt đầu mọc, đã đi được bao xa trên sợi.
  const thread = (T, line, r, when) => { const n = line.points.length > 3 ? 40 : 8, m = 5; line.arcLengthDivisions = 2 * n; const g = new T.TubeGeometry(line, n, r, m), tag = new Float32Array((n + 1) * (m + 1) * 3); for (let i = 0; i < tag.length / 3; i += 1) tag.set([when, Math.floor(i / (m + 1)) / n, 0], i * 3); g.setAttribute('knit', new T.BufferAttribute(tag, 3)); return g; };
  const web = (T, strands, u) => new T.Mesh(joined(T, strands, ['knit']), tinted(T, {roughness: .4, clearcoat: .5, emissive: '#6b5a34', emissiveIntensity: .30}, {knit: 3}, u, `if (v_knit.y > (uWoven - v_knit.x) * 5.) discard; diffuseColor.rgb = mix(vec3(.86, .78, .60), vec3(1., .97, .88), .5 + .5 * grain(v_at * 34.));`));

  // Đảo tụy phóng to 1.000 lần (1 đơn vị là 100 µm). Ở người, tế bào beta (làm insulin) chiếm khoảng 55%, alpha 38%, nằm xen lẫn, phần lớn sát mao mạch (Cabrera 2006).
  // Đái tháo đường típ 2: lượng tế bào beta ít hơn 41% ở người gầy, 63% ở người béo, vì chết nhiều hơn (Butler 2003); bệnh trên 15 năm thì ít hơn 54% (Rahier 2008): LOST.
  const ISLET = {wide: [.62, .53, .46], cell: .060, beta: .55, alpha: .37}, LOST = .54, DROPS2 = 130, SWEETS = 64, ACINI = 96;
  class Islet extends Block {
    constructor(T) {
      super(T, 101); const {random} = this, one = value => ({value}), W = ISLET.wide, onto = (p, k = 1) => { const far = Math.hypot(p[0] / W[0], p[1] / W[1], p[2] / W[2]) / k; return p.map(x => x / far); }; this.u = {uWaned: one(0)};
      // Mao mạch vào từ dưới bên trái, chia nhánh, ôm mặt trước của đảo rồi gom lại ở trên bên phải
      const ride = list => list.map(([x, y]) => [x, y, W[2] * Math.sqrt(Math.max(.06, 1 - (x / W[0]) ** 2 - (y / W[1]) ** 2)) + .052]), out = [[.80, .40, .06], [1.25, .56, -.02], [1.9, .62, -.08]], into = [[-1.9, -.70, -.06], [-1.2, -.52, .0], [-.78, -.38, .08]];
      const lines = [[...into, ...ride([[-.46, -.26], [-.20, -.14], [.06, -.04], [.30, .12], [.50, .26]]), ...out], [...into, ...ride([[-.47, -.20], [-.42, .06], [-.26, .28], [0, .38], [.30, .36], [.50, .30]]), ...out], [...into, ...ride([[-.42, -.30], [-.18, -.38], [.12, -.38], [.36, -.24], [.52, .04]]), ...out]].map(points => this.curve(points)); this.lines = lines;
      const bed = lines.flatMap(line => line.getSpacedPoints(60)).filter(p => Math.abs(p.x) < .7);
      // Tế bào rải trên mặt đảo, đẩy nhau ra cho vừa khít, và chừa chỗ cho mao mạch
      const cells = []; for (let i = 0; i < 288; i += 1) { const z = 1 - 2 * (i + .5) / 288, a = i * 2.399963 + .6 * random(), k = Math.sqrt(1 - z * z); if (z > -.32) cells.push({at: [W[0] * k * Math.cos(a), W[1] * k * Math.sin(a), W[2] * z], r: ISLET.cell * (.90 + .20 * random())}); }
      const part = (a, x, y, z, want, k) => { const dx = a[0] - x, dy = a[1] - y, dz = a[2] - z; if (Math.abs(dx) > want || Math.abs(dy) > want) return; const far = Math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6; if (far < want) { const f = (want - far) / far * k; a[0] += dx * f; a[1] += dy * f; a[2] += dz * f; } };
      for (let round = 0; round < 26; round += 1) {
        for (let i = 0; i < cells.length; i += 1) for (let j = i + 1; j < cells.length; j += 1) { const a = cells[i].at, b = cells[j].at, want = (cells[i].r + cells[j].r) * .93, x = a[0], y = a[1], z = a[2]; if (Math.abs(x - b[0]) < want && Math.abs(y - b[1]) < want) { part(a, b[0], b[1], b[2], want, .25); part(b, x, y, z, want, .25); } }
        for (const it of cells) { for (const p of bed) part(it.at, p.x, p.y, p.z, it.r * 1.62, .3); it.at = onto(it.at); }
      }
      for (let i = cells.length - 1; i >= 0; i -= 1) if (bed.some(p => Math.hypot(p.x - cells[i].at[0], p.y - cells[i].at[1], p.z - cells[i].at[2]) < cells[i].r * 1.1)) cells.splice(i, 1);      // kẹt giữa hai mạch thì bỏ
      // Mặt tế bào áp vào mao mạch thì phẳng ra, không lấn vào lòng mạch
      const beds = lines.map(line => line.getSpacedPoints(110).filter(p => Math.abs(p.x) < .85)); for (const it of cells) it.walls = beds.map(list => { let best = 9, wall = list[0]; for (const p of list) { const far = Math.hypot(p.x - it.at[0], p.y - it.at[1], p.z - it.at[2]); if (far < best) { best = far; wall = p; } } return {n: [(wall.x - it.at[0]) / best, (wall.y - it.at[1]) / best, (wall.z - it.at[2]) / best], h: Math.max(it.r * .42, best - .045)}; });
      const order = cells.map((_, i) => i); for (let i = order.length - 1; i > 0; i -= 1) { const j = Math.floor(random() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; }
      const betas = Math.round(cells.length * ISLET.beta), alphas = Math.round(cells.length * ISLET.alpha), dying = Math.round(betas * LOST);
      order.forEach((who, rank) => { const it = cells[who]; it.kind = rank < betas ? 0 : rank < betas + alphas ? 1 : 2; it.fate = rank < dying ? .02 + .74 * rank / dying : 9; }); this.cells = cells;
      const ball = {}, clump = (list, wide, rings) => list.map(cell => { const R = cell.r * wide, full = R ** -10, away = cell.away || onto(cell.at).map((x, c) => x / W[c] ** 2), long = Math.hypot(...away), eye = cell.at.map((x, c) => x + away[c] / long * R * .90), sides = list.filter(it => it !== cell && Math.abs(it.at[0] - cell.at[0]) < .2 && Math.abs(it.at[1] - cell.at[1]) < .2).map(it => { const d = it.at.map((x, c) => x - cell.at[c]), far = Math.hypot(...d); return {n: d.map(x => x / far), h: .97 * far * cell.r / (cell.r + it.r)}; }).concat(cell.walls || []).filter(it => it.h < R * 1.15);
        const g = new T.BufferGeometry().copy(ball[rings] = ball[rings] || new T.SphereGeometry(1, rings * 2, rings)), p = g.getAttribute('position'), spot = new Float32Array(p.count * 3), u = [0, 0, 0]; for (let i = 0; i < p.count; i += 1) { u[0] = p.getX(i); u[1] = p.getY(i); u[2] = p.getZ(i); let sum = full; for (const {n, h} of sides) { const c = u[0] * n[0] + u[1] * n[1] + u[2] * n[2]; if (c > .2) { const k = (c / h) ** 2, kk = k * k; sum += kk * kk * k; } } const r = sum ** -.1; for (let c = 0; c < 3; c += 1) { const x = cell.at[c] + u[c] * r; p.array[i * 3 + c] = x; spot[i * 3 + c] = x - eye[c]; } }
        const fill = values => new T.BufferAttribute(new Float32Array(p.count * 3).map((_, i) => values[i % 3]), 3); g.setAttribute('spot', new T.BufferAttribute(spot, 3)); g.setAttribute('mid', fill(cell.at.map(x => x * .92))); g.setAttribute('tag', fill([cell.kind || 0, cell.fate || 9, random()])); g.computeVertexNormals(); return g; });
      const seed = 'float seed = smoothstep(.0300, .0245, length(v_spot)), rim = pow(1. - abs(dot(normalize(vViewPosition), normalize(vNormal))), 2.);', flesh = {roughness: .36, clearcoat: .6}, kinds = {tag: 3, spot: 3, mid: 3};
      const die = 'float gone = smoothstep(tag.y, tag.y + .24, uWaned); transformed = mix(position, mid, gone * .985); v_at = position;';
      const beta = cells.filter(it => it.kind === 0), rest = cells.filter(it => it.kind);
      const whole = clump(cells, 1.22, 8), pick = list => joined(T, list.map(it => whole[cells.indexOf(it)]), ['tag', 'spot', 'mid']);
      this.add(new T.Mesh(pick(beta), tinted(T, {...flesh, move: die}, kinds, this.u, `${seed} float gone = smoothstep(v_tag.y, v_tag.y + .18, uWaned), dots = smoothstep(.16, .44, grain(v_at * 88.));
        vec3 tone = mix(vec3(.20, .50, .37), vec3(.62, .90, .74), rim + .22 * v_tag.z); tone = mix(tone, vec3(.10, .46, .27), dots * .60); tone = mix(tone, vec3(.36, .24, .47), seed * .85); diffuseColor.rgb = mix(tone, mix(vec3(.36, .33, .31), vec3(.62, .58, .54), rim), gone);`)), 'Tế bào beta: làm insulin', 'Beta cell');
      this.add(new T.Mesh(pick(rest), tinted(T, {...flesh}, kinds, this.u, `${seed} float other = step(1.5, v_tag.x); vec3 tone = mix(mix(vec3(.74, .42, .30), vec3(.98, .78, .64), rim + .22 * v_tag.z), mix(vec3(.52, .46, .70), vec3(.84, .80, .95), rim), other); tone = mix(tone, vec3(.56, .27, .20), .35 * smoothstep(.18, .46, grain(v_at * 88.)) * (1. - other)); diffuseColor.rgb = mix(tone, vec3(.36, .24, .47), seed * .85);`)), 'Tế bào alpha và delta', 'Alpha and delta cells');
      // Lõi: chỗ tế bào beta mất đi thì thấy mô đệm màu sáp, có khi lắng amyloid
      const core = new T.SphereGeometry(1, 60, 44), p = core.getAttribute('position'); for (let i = 0; i < p.count; i += 1) { const u = [p.getX(i), p.getY(i), p.getZ(i)], k = .905 + .060 * noise(u[0] * 7, u[1] * 7 + 4, u[2] * 7) + .018 * noise(u[0] * 23, u[1] * 23, u[2] * 23 + 2); p.setXYZ(i, u[0] * W[0] * k, u[1] * W[1] * k, u[2] * W[2] * k); } core.computeVertexNormals();
      this.add(new T.Mesh(core, tinted(T, {roughness: .30, clearcoat: .7}, {}, this.u, 'float thread = smoothstep(.0, .5, abs(grain(vec3(v_at.x * 16., v_at.y * 60., v_at.z * 30.)))); diffuseColor.rgb = mix(vec3(.30, .11, .10), mix(vec3(.88, .68, .57), vec3(.66, .42, .35), thread), smoothstep(.08, .7, uWaned));')), 'Chỗ tế bào beta đã mất', 'Stroma, islet amyloid');
      // Mô tụy chung quanh: từng chùm tế bào làm dịch tiêu hoá
      const pack = Array.from({length: 22}, (_, i) => { const z = 1 - 2 * (i + .5) / 22, a = i * 2.399963, k = Math.sqrt(1 - z * z), n = [k * Math.cos(a), k * Math.sin(a), z]; return {at: n.map(x => x * .146), away: n, r: .068}; });
      this.acini = this.swarm(joined(T, clump(pack, 1.45, 5), ['tag', 'spot', 'mid']), tinted(T, {...flesh, roughness: .5}, kinds, this.u, `${seed} vec3 tone = mix(vec3(.40, .20, .34), vec3(.80, .54, .62), rim + .3 * v_tag.z); tone = mix(tone, vec3(.25, .12, .33), seed * .9); diffuseColor.rgb = tone * .80;`), ACINI, 'Mô tụy làm dịch tiêu hoá', 'Exocrine acini');
      const spots = []; for (let j = -4; j <= 4; j += 1) for (let i = -6; i <= 6; i += 1) { const x = (i + .5 * (((j % 2) + 2) % 2)) * .385 + (random() - .5) * .08, y = j * .335 + (random() - .5) * .08, far = Math.hypot(x / W[0], y / W[1]); if (far > 1.02 && Math.hypot(x / 2.5, y / 1.55) < 1) spots.push([x, y, -.16 - .10 * random() - .20 * span(far, 1.9, 1.1)]); }
      for (let i = 0; i < ACINI; i += 1) { const it = spots[i]; if (it) { this.at.set(...it); this.q.setFromAxisAngle(this.axis.set(random() - .5, random() - .5, random() - .5).normalize(), random() * TAU); this.lay(this.acini, i, this.at, .92 + .22 * random()); } else this.lay(this.acini, i, this.at.set(0, 0, -9), 0); }
      this.add(new T.Mesh(new T.SphereGeometry(1, 40, 20).scale(2.1, 1.28, .10).translate(.04, 0, -.50), tinted(T, {roughness: .8}, {}, this.u, 'diffuseColor.rgb = mix(vec3(.15, .06, .12), vec3(.32, .16, .26), .5 + .5 * grain(v_at * 9.));')), 'Mô tụy làm dịch tiêu hoá', 'Exocrine acini');
      this.pipes = this.add(new T.Mesh(joined(T, lines.map(line => new T.TubeGeometry(line, 120, .043, 10))), new T.MeshPhysicalMaterial({color: '#f3a596', roughness: .2, clearcoat: 1, transparent: true, opacity: .34, side: T.DoubleSide, depthWrite: false})), 'Mao mạch trong đảo tụy', 'Islet capillary');
      this.reds = this.swarm(redcell(T, .036), this.skin({color: '#cf2a20', emissive: '#4a0806', emissiveIntensity: .35}), 96, 'Hồng cầu', 'Red blood cell'); this.flow = Array.from({length: 96}, (_, i) => ({line: i % 3, t: (i + random() * .6) / 96, spin: random() * TAU, tilt: random()}));
      // Insulin: mỗi hạt ra từ một tế bào beta, vào mao mạch gần nhất rồi trôi đi
      this.keys = this.swarm(new T.SphereGeometry(.0098, 10, 8), this.skin({color: '#46d484', emissive: '#1f8f52', emissiveIntensity: .8}), DROPS2, 'Insulin', 'Insulin'); const front = beta.filter(it => it.at[2] > .08), stops = lines.map(line => Array.from({length: 24}, (_, j) => line.getPointAt(.2 + j / 40)));
      this.drops = Array.from({length: DROPS2}, (_, i) => { const it = front[Math.floor(random() * front.length)], top = onto(it.at, 1.10); let best = null; stops.forEach((list, k) => list.forEach((q, j) => { const far = Math.hypot(q.x - top[0], q.y - top[1], q.z - top[2]); if (!best || far < best.far) best = {far, line: k, t: .2 + j / 40}; })); return {...best, from: top, fate: it.fate, late: random(), off: [(random() - .5) * .034, (random() - .5) * .034, (random() - .5) * .02]}; });
      this.sugar = this.swarm(speck(T, 'crystal', .021), this.skin({color: '#ffffff', emissive: '#dfeeff', emissiveIntensity: .30}), SWEETS, ...FOES.sugar); this.sweets = Array.from({length: SWEETS}, (_, i) => ({line: i % 3, t: random(), rank: i / SWEETS, off: [(random() - .5) * .038, (random() - .5) * .038, (random() - .5) * .02], spin: random() * TAU}));
    }

    // waned: phần tế bào beta đã mất (0: người khoẻ, 1: như đái tháo đường típ 2)
    step(time, {waned}) {
      const {at, axis, q, lines} = this; this.u.uWaned.value = waned;
      this.flow.forEach((it, i) => { lines[it.line].getPointAt((it.t + time * .030) % 1, at); q.setFromAxisAngle(axis.set(Math.cos(it.spin), .5, Math.sin(it.spin)).normalize(), it.spin + time * (.4 + it.tilt)); this.lay(this.reds, i, at, 1); });
      this.drops.forEach((it, i) => { const u = (time * .15 + it.late) % 1, alive = 1 - span(waned, it.fate - .02, it.fate + .12), run = clamp(it.t + Math.max(0, u - .34) * .55); lines[it.line].getPointAt(run, at); at.x += it.off[0]; at.y += it.off[1]; at.z += it.off[2]; if (u < .34) { const k = ease(u / .34); at.set(mix(it.from[0], at.x, k), mix(it.from[1], at.y, k), mix(it.from[2], at.z, k) + .05 * Math.sin(k * Math.PI)); } this.lay(this.keys, i, at, alive * span(u, 0, .05) * (1 - span(u, .90, 1))); });
      this.sweets.forEach((it, i) => { lines[it.line].getPointAt((it.t + time * .030) % 1, at); at.x += it.off[0]; at.y += it.off[1]; at.z += it.off[2]; q.setFromAxisAngle(axis.set(.6, .7, .4).normalize(), it.spin + time); this.lay(this.sugar, i, at, span(mix(.22, 1.1, span(waned, .35, 1)), it.rank, it.rank + .1)); });
      this.done();
    }
  }

  // Cục máu đông mọc ở chỗ nứt của mảng xơ vữa, phóng to 4.000 lần (1 đơn vị là 25 µm). Bên trái là máu đang chảy lên, bên phải là vỏ xơ bị rách, trong cùng là lõi mỡ. Hồng cầu rộng 7,5 µm, tiểu cầu 2,5 µm.
  // Cục máu trong động mạch người: 43% là sợi tơ (fibrin), quá nửa chập thành bó, 31% là tiểu cầu, 17% là hồng cầu bị ép méo (Chernysh 2020).
  const RIP = .80, LID = .56, LUMP = {at: [.66, 0, -.34], r: [1.16, .98, .86]}, PLATELETS = 560, LINKS = 420;
  const tearAt = (y, z) => { const off = Math.abs(y - .07 * noise(1, z * 1.6, 3)); return 1 - span(off, .20, .56); }, rimAt = (y, z) => LID + RIP * tearAt(y, z) - .10 * Math.exp(-(((Math.abs(y) - .60) / .13) ** 2)) + .035 * noise(y * 3.1, z * 3.1, 5);
  class Thrombus extends Block {
    constructor(T) {
      super(T, 67); const {random} = this, one = value => ({value}), V3 = (...p) => new T.Vector3(...p), wild = k => V3(random() - .5, random() - .5, random() - .5).multiplyScalar(k); this.u = {uWoven: one(0)};
      // Mặt vỏ xơ nhìn từ lòng mạch, và mặt cắt của nó ở phía trước: lớp lót, sợi collagen, lõi mỡ
      const FRONT = .36, tall = i => { const u = 2 * i - 1; return 4.6 * Math.sign(u) * Math.abs(u) ** 1.7; }, hue = {roughness: .5, clearcoat: .35, emissive: '#5a2a22', emissiveIntensity: .55};
      this.add(new T.Mesh(sheet(T, 150, 28, (i, j) => { const y = tall(i), z = mix(FRONT, -1.9, j); return [rimAt(y, z), y, z]; }, 'gap', (i, j) => tearAt(tall(i), mix(FRONT, -1.9, j))), tinted(T, {...hue, bumps: '.010 * grain(v_at * vec3(6., 5., 11.))'}, {gap: 1}, this.u, `vec2 tile = vec2(v_at.y * 1.15, v_at.z * 2.3 + .5 * floor(v_at.y * 1.15)); vec3 lining = mix(vec3(.86, .46, .40), vec3(.95, .66, .58), .5 + .5 * grain(v_at * 5.)); lining = mix(lining, vec3(.56, .26, .46), .7 * smoothstep(1., .6, length((fract(tile) - .5) / vec2(.20, .22)))); vec3 strand = mix(vec3(.78, .60, .52), vec3(.97, .90, .82), .5 + .5 * sin(v_at.z * 60. + 5. * grain(v_at * 6.))), oil = mix(vec3(.80, .55, .16), vec3(.98, .84, .44), .5 + .5 * grain(v_at * 16.));
        diffuseColor.rgb = mix(mix(lining, strand, smoothstep(.02, .22, v_gap)), oil, smoothstep(.80, .97, v_gap));`)), 'Chỗ nứt của vỏ xơ', 'Ruptured fibrous cap');
      this.add(new T.Mesh(sheet(T, 150, 8, (i, j) => { const y = tall(i); return [mix(3.4, rimAt(y, FRONT), j), y, FRONT]; }, 'deep', (i, j) => { const y = tall(i), x = rimAt(y, FRONT); return [mix(3.4, x, j) - x, tearAt(y, FRONT), 0]; }), tinted(T, {...hue, emissiveIntensity: .12}, {deep: 3}, this.u, `float d = v_deep.x, y = v_at.y, wave = v_at.x * 74. + 5. * sin(y * 2.6 + v_at.x * 3.) + 3.4 * grain(v_at * 4.), heart = smoothstep(.10, -.10, length(vec2((v_at.x - 2.30) / 1.04, y / 1.5)) - 1. + .05 * grain(v_at * 7.));
        vec3 strand = mix(vec3(.80, .54, .48), vec3(.96, .81, .73), smoothstep(-.9, .9, sin(wave)) * .8 + .2 * grain(v_at * vec3(5., 2., 1.))); vec2 cell = vec2(fract(v_at.x * 1.7 + .5 * floor(y * 2.4)) - .5, fract(y * 2.4) - .5); strand = mix(strand, vec3(.42, .24, .46), .85 * smoothstep(1., .7, length(cell / vec2(.05, .30))));
        vec3 oil = mix(vec3(.80, .52, .12), vec3(1., .84, .40), .5 + .5 * grain(v_at * vec3(6., 7., 1.) + 1.6 * grain(v_at * 15.))); vec2 grid = vec2(v_at.x * 2.1, y * 2.7), slot = floor(grid); float lot = fract(sin(dot(slot, vec2(12.9898, 78.233))) * 43758.5453), lean = lot * 3.1; vec2 slit = (fract(grid) - .5 - .22 * vec2(sin(lot * 40.), cos(lot * 57.))) * mat2(cos(lean), sin(lean), -sin(lean), cos(lean)); oil = mix(oil, vec3(1., .97, .88), step(.42, lot) * smoothstep(1., .55, length(slit / vec2(.26 + .14 * lot, .045))));
        vec3 edge = mix(vec3(.86, .40, .36), vec3(.45, .20, .44), smoothstep(1., .75, length(vec2((fract(y * 1.15) - .5) / .17, (d - .045) / .034)))); diffuseColor.rgb = mix(mix(strand, oil, heart), edge, (1. - smoothstep(.075, .092, d)) * (1. - smoothstep(.02, .12, v_deep.y)));`)), 'Vỏ xơ và lõi mỡ, cắt ngang', 'Fibrous cap and lipid core');
      // Sợi collagen thò ra ở mép rách: thứ tiểu cầu bám vào
      const hairs = Array.from({length: 34}, (_, i) => { const side = i % 2 ? 1 : -1, y = side * (.34 + .22 * random()), z = mix(FRONT - .04, -1.1, random()), x = rimAt(y, z) + .04; return new T.TubeGeometry(this.curve([[x, y, z], [x - .06 - .08 * random(), y - side * .10, z + .05 * random()], [x - .10 - .16 * random(), y - side * (.20 + .14 * random()), z + .12 * (random() - .5)]]), 12, .008 + .007 * random(), 5); });
      this.add(new T.Mesh(joined(T, hairs), this.skin({color: '#f6e8da'})), 'Sợi collagen lộ ra', 'Exposed collagen');

      // Chỗ đậu của tiểu cầu: rải đều trong khối, không lấn vào vỏ xơ, xếp thứ tự từ chỗ nứt ra ngoài
      const {at: c, r: e} = LUMP, inside = p => ((p.x - c[0]) / e[0]) ** 2 + ((p.y - c[1]) / e[1]) ** 2 + ((p.z - c[2]) / e[2]) ** 2, spot = [], gap = .118; for (let i = -11; i <= 11; i += 1) for (let j = -9; j <= 9; j += 1) for (let k = -9; k <= 9; k += 1) { const p = V3(c[0] + (i + .5 * ((j + k) & 1)) * gap, c[1] + j * gap, c[2] + k * gap).add(wild(.075)), far = inside(p); if (far < 1 && p.x < rimAt(p.y, p.z) - .05) spot.push({p, key: random() * (far < .35 ? .35 : 1)}); }
      const seats = spot.sort((a, b) => b.key - a.key).slice(0, PLATELETS).map(it => it.p);
      const wound = V3(1.25, 0, -.2), rank = list => list.map(p => ({p, far: p.distanceTo(wound)})).sort((a, b) => a.far - b.far).map(({p}, i, all) => ({p, when: i / all.length})); this.seats = rank(seats).map(it => ({...it, spin: wild(1).normalize(), turn: random() * TAU, big: .85 + .35 * random(), from: V3(-.45 - .7 * random(), -1.25 - .5 * random(), it.p.z + .2 * (random() - .5))}));
      const star = [new T.SphereGeometry(.046, 8, 6)]; for (let i = 0; i < 6; i += 1) { const d = wild(1).normalize(), long = .085 + .045 * random(); star.push(new T.TubeGeometry(new T.CatmullRomCurve3([d.clone().multiplyScalar(.03), d.clone().multiplyScalar(long * .7).add(wild(.012)), d.clone().multiplyScalar(long)]), 2, .0080, 3)); }
      const pale = {color: '#c9b3e6', emissive: '#4b3470', emissiveIntensity: .22, roughness: .5}; this.stuck = this.swarm(joined(T, star), this.skin(pale), seats.length, 'Tiểu cầu đã bám, mọc gai', 'Activated platelet');
      this.loose = this.swarm(new T.SphereGeometry(.052, 12, 8).scale(1, .36, 1), this.skin(pale), 34, 'Tiểu cầu trong máu', 'Resting platelet');
      // Hồng cầu: một số trôi qua, một số mắc lại và bị ép méo
      const red = {color: '#cf2a20', emissive: '#4a0806', emissiveIntensity: .35}, held = 24; this.reds = this.swarm(redcell(T, .150), this.skin(red), 40, 'Hồng cầu', 'Red blood cell'); this.kept = this.swarm(redcell(T, .146), this.skin({...red, color: '#b3231f'}), held, 'Hồng cầu mắc lại trong lưới', 'Trapped, deformed red blood cell');
      const caught = []; for (let tries = 0; caught.length < held && tries < 9000; tries += 1) { const p = V3(c[0] + e[0] * (2 * random() - 1), c[1] + e[1] * (2 * random() - 1), c[2] + e[2] * (2 * random() - 1)), far = inside(p); if (far > .98 || far < .42 || p.x > rimAt(p.y, p.z) - .16 || caught.some(q => q.distanceToSquared(p) < .052)) continue; caught.push(p); }
      this.caught = rank(caught).map(it => ({...it, axis: wild(1).normalize(), size: V3(.86 + .2 * random(), 1.1 + .5 * random(), .72 + .3 * random())})); this.stream = kind => Array.from({length: kind}, () => ({x: mix(-2.0, .12, random() ** 1.15), z: mix(-1.35, .42, random()), y: random(), spin: random() * TAU, tilt: random() * TAU, late: random()})); this.lanes = [this.stream(40), this.stream(34)];

      // Lưới sợi tơ: nối các tiểu cầu gần nhau, và những bó dài vắt qua cả khối. knit: lúc sợi bắt đầu mọc, đã đi được bao xa
      const strands = [], lace = (points, r, when) => strands.push(thread(T, new T.CatmullRomCurve3(points), r, when));
      for (let i = 0; i < LINKS; i += 1) { const a = this.seats[Math.floor(random() * this.seats.length)], near = this.seats.filter(b => b !== a && b.p.distanceToSquared(a.p) < .16), b = near[Math.floor(random() * near.length)]; if (b) lace([a.p, a.p.clone().lerp(b.p, .5).add(wild(.10)), b.p], .0045 + .006 * random() ** 2, .85 * Math.max(a.when, b.when)); }
      const skin = (a, b, out = 1.03) => { const q = V3(c[0] - e[0] * Math.cos(a) * Math.cos(b) * out, c[1] + e[1] * Math.sin(a) * out, c[2] + e[2] * Math.cos(a) * Math.sin(b) * out); q.x = Math.min(q.x, rimAt(q.y, q.z) - .015); return q; };
      const knots = Array.from({length: 150}, () => ({a: Math.asin(mix(-.99, .99, random())), b: mix(-1.5, 1.5, random())})); knots.forEach(it => { it.p = skin(it.a, it.b); });
      knots.forEach((it, i) => { const near = knots.map((o, k) => ({k, d: o.p.distanceToSquared(it.p)})).filter(o => o.k !== i && o.d < .5).sort((x, y) => x.d - y.d).slice(0, 5); for (const {k} of near) if (k > i || random() < .35) { const o = knots[k]; lace([it.p, skin((it.a + o.a) / 2 + .10 * (random() - .5), (it.b + o.b) / 2 + .10 * (random() - .5), 1.05), o.p], .0055 + .009 * random() ** 2, .22 + .62 * random()); } });
      for (let i = 0; i < 16; i += 1) { const [a0, b0, a1, b1] = [mix(-1.3, .2, random()), mix(-1.4, 1.4, random()), mix(-.2, 1.3, random()), mix(-1.4, 1.4, random())]; lace(Array.from({length: 6}, (_, k) => skin(mix(a0, a1, k / 5), mix(b0, b1, k / 5), 1.05 + .02 * Math.sin(k * 2.4 + i))), .013 + .012 * random(), .30 + .5 * random()); }
      this.add(web(T, strands, this.u), 'Sợi tơ dệt thành lưới', 'Fibrin').userData.gone = () => this.u.uWoven.value < .45;          // chưa dệt xong thì bấm xuyên qua
    }

    // stuck: phần tiểu cầu đã tới bám; woven: phần lưới sợi tơ đã dệt xong
    step(time, {stuck, woven}) {
      const {at, axis, q, up, size, m} = this, grown = Math.max(stuck * .8, woven), bulge = y => mix(LID - .12, LUMP.at[0] - LUMP.r[0] - .06, grown * clamp(1 - (y / 1.26) ** 2) ** .75); this.u.uWoven.value = woven;
      this.seats.forEach((it, i) => { const come = clamp((stuck * 1.12 - it.when) / .12); const go = ease(come); at.set(mix(it.from.x, it.p.x, go ** 1.7), mix(it.from.y, it.p.y, go ** .7), mix(it.from.z, it.p.z, go)); q.setFromAxisAngle(it.spin, it.turn + (1 - come) * 5); this.lay(this.stuck, i, at, it.big * span(come, 0, .25)); });
      this.caught.forEach((it, i) => { const come = clamp((woven * 1.15 - it.when * .8 - .15) / .16); const go = ease(come); at.set(mix(Math.min(it.p.x, -.62), it.p.x, go ** 1.5), mix(it.p.y - 1.5, it.p.y, go ** .8), it.p.z); q.setFromUnitVectors(up, it.axis); this.kept.setMatrixAt(i, m.compose(at, q, size.copy(it.size).multiplyScalar(Math.max(1e-5, span(come, 0, .3))))); });
      [this.reds, this.loose].forEach((mesh, k) => this.lanes[k].forEach((it, i) => { const pace = .30 * (1.15 - ((it.x + 2) / 2.9) ** 2), y = mix(-2.3, 2.3, (it.y + time * pace / 4.6 * 1.9) % 1), room = bulge(y) - (k ? .10 : .20); at.set(Math.min(it.x, room), y, it.z); q.setFromAxisAngle(axis.set(Math.cos(it.spin), Math.sin(it.spin), .4).normalize(), it.tilt + time * (.5 + .7 * it.late)); this.lay(mesh, i, at, span(2.3 - Math.abs(y), 0, .2)); }));
      this.done();
    }
  }

  // Máu đứng yên trong tiểu nhĩ khi rung nhĩ, phóng to 4.000 lần (1 đơn vị là 25 µm). Bên phải là lớp lót trong tim và cơ tâm nhĩ, cắt ngang. Máu chảy chậm hẳn thì hồng cầu dính thành chồng (Fatkin 1997),
  // rồi sợi tơ dệt lưới giữ chúng lại: cục máu ở đây nhiều sợi tơ hơn tiểu cầu (Wysokinski 2004), nên thuốc cần dùng là thuốc chống đông chứ không phải aspirin.
  const NOOK = {at: [.14, 0, -.34], r: [1.12, 1.14, .90]}, STACKS = 54, KNOTS = 300, SPENT = 2.2;
  const nookAt = (y, z) => .80 - .50 * span(Math.abs(y + .12 * noise(1, z * 1.3, 8)), .80, 1.75) + .045 * noise(y * 1.7, z * 1.9, 4);
  class StillBlood extends Block {
    constructor(T) {
      super(T, 91); const {random} = this, one = value => ({value}), V3 = (...p) => new T.Vector3(...p), wild = k => V3(random() - .5, random() - .5, random() - .5).multiplyScalar(k), {at: c, r: e} = NOOK, inside = p => ((p.x - c[0]) / e[0]) ** 2 + ((p.y - c[1]) / e[1]) ** 2 + ((p.z - c[2]) / e[2]) ** 2; this.u = {uWoven: one(0)};
      // Lớp lót trong tim (nội tâm mạc), và mặt cắt: lớp lót mỏng, mô liên kết, rồi các sợi cơ tâm nhĩ có vân ngang cách nhau 1,9 µm
      const FRONT = .36, tall = i => { const u = 2 * i - 1; return 4.6 * Math.sign(u) * Math.abs(u) ** 1.7; }, hue = {roughness: .48, clearcoat: .4, emissive: '#5a2a22', emissiveIntensity: .45};
      this.add(new T.Mesh(sheet(T, 130, 26, (i, j) => { const y = tall(i), z = mix(FRONT, -1.9, j); return [nookAt(y, z), y, z]; }), tinted(T, {...hue, bumps: '.012 * grain(v_at * vec3(5., 7., 7.))'}, {}, this.u, `vec2 tile = vec2(v_at.y * 1.5 + .5 * floor(v_at.z * 1.8), v_at.z * 1.8); vec3 lining = mix(vec3(.84, .50, .46), vec3(.95, .72, .66), .5 + .5 * grain(v_at * 4.)); diffuseColor.rgb = mix(lining, vec3(.54, .28, .48), .75 * smoothstep(1., .62, length((fract(tile) - .5) / vec2(.19, .21))));`)), 'Lớp lót trong tim', 'Endocardium');
      this.add(new T.Mesh(sheet(T, 130, 8, (i, j) => { const y = tall(i); return [mix(3.4, nookAt(y, FRONT), j), y, FRONT]; }, 'deep', (i, j) => { const y = tall(i), x = nookAt(y, FRONT); return mix(3.4, x, j) - x; }), tinted(T, {...hue, emissiveIntensity: .12}, {deep: 1}, this.u, `float d = v_deep, y = v_at.y, wave = d * 60. + 4. * sin(y * 2.2 + d * 3.) + 3. * grain(v_at * 4.);
        vec3 fibre = mix(vec3(.80, .54, .50), vec3(.96, .82, .76), smoothstep(-.9, .9, sin(wave)) * .8 + .2 * grain(v_at * vec3(5., 2., 1.)));
        float col = (d - .34 + .04 * sin(y * 1.3)) / .44, me = floor(col), in_x = fract(col) - .5, slide = me * 1.7 + 3.1, along = fract((y + slide) / 3.6) - .5, gap = smoothstep(.40, .47, abs(in_x)), disc = smoothstep(.0050, .0016, abs(along - .47 + .0045 * sign(sin(in_x * 40.))));
        float band = smoothstep(-.55, .55, sin(y * 83. + 1.8 * grain(v_at * 3.) + 1.1 * sin(floor(in_x * 9.) * 2.4))), bundle = smoothstep(.06, .20, abs(fract(in_x * 9.) - .5) * -1. + .5);
        vec3 beef = mix(vec3(.52, .13, .13), vec3(.80, .35, .30), band * (.55 + .25 * grain(v_at * vec3(3., 1.4, 1.))) + .12) * mix(.80, 1., bundle);
        beef = mix(beef, vec3(.36, .17, .42), smoothstep(1., .72, length(vec2(in_x / .17, along / .070)))); beef = mix(mix(beef, vec3(.30, .06, .08), disc), vec3(.93, .74, .70), gap);
        vec3 edge = mix(vec3(.88, .46, .42), vec3(.45, .20, .44), smoothstep(1., .75, length(vec2((fract(y * 1.5) - .5) / .17, (d - .040) / .030))));
        diffuseColor.rgb = mix(mix(fibre, beef, smoothstep(.30, .34, d + .04 * sin(y * 1.3))), edge, 1. - smoothstep(.066, .082, d));`)), 'Cơ tâm nhĩ, cắt ngang', 'Atrial myocardium');

      // Hồng cầu: mỗi chồng 4 đến 8 cái áp mặt vào nhau; chồng nào nằm trong góc khuất thì về sau bị lưới giữ lại
      const cells = [], pile = () => { const p = V3(mix(-2.0, .62, random()), mix(-2.9, 2.9, random()), mix(-1.05, .20, random())), n = 4 + Math.floor(5 * random()), axis = wild(1).normalize(); return Array.from({length: n}, (_, i) => p.clone().addScaledVector(axis, (i - (n - 1) / 2) * .098).add(wild(.016))).map(at => ({p: at, axis})); };
      for (let tries = 0, made = 0; made < STACKS && tries < 3000; tries += 1) { const next = pile(); if (next.some(({p}) => p.x > nookAt(p.y, p.z) - .15 || p.z > .30 || cells.some(o => o.p.distanceToSquared(p) < .066))) continue; cells.push(...next); made += 1; }
      const still = it => ({...it, pose: new T.Quaternion().setFromUnitVectors(this.up, it.axis), spin: wild(1).normalize(), tilt: random() * TAU, loose: wild(1.1), late: random(), big: it.big || .94 + .12 * random()});
      const held = cells.filter(it => inside(it.p) < 1).map(still), free = cells.filter(it => inside(it.p) >= 1).map(still), red = {color: '#cf2a20', emissive: '#4a0806', emissiveIntensity: .35}; this.tones = ['#cf2a20', '#8c1512'].map(tone => new T.Color(tone));
      this.kept = this.swarm(redcell(T, .150), this.skin(red), held.length, 'Hồng cầu dính thành chồng', 'Rouleaux'); this.reds = this.swarm(redcell(T, .150), this.skin(red), free.length, 'Hồng cầu', 'Red blood cell');
      // Vài tiểu cầu, và một bạch cầu hạt nhân nhiều thuỳ
      const few = Array.from({length: 32}, () => still({p: V3(mix(-1.5, .55, random()), mix(-2.6, 2.6, random()), mix(-1.0, .26, random())), axis: wild(1).normalize()})).filter(({p}) => p.x < nookAt(p.y, p.z) - .06); this.specks = this.swarm(new T.SphereGeometry(.052, 12, 8).scale(1, .36, 1), this.skin({color: '#c9b3e6', emissive: '#4b3470', emissiveIntensity: .22}), few.length, 'Tiểu cầu', 'Platelet');
      const guard = [still({p: V3(-.42, .52, .16), axis: V3(0, 1, 0), big: 1})], lobes = [[-.075, .03, .02], [.02, -.05, .04], [.085, .045, 0]].map(([x, y, z]) => new T.SphereGeometry(.076, 14, 10).translate(x, y, z)); this.core = this.swarm(joined(T, lobes), this.skin({color: '#6a3f8c', emissive: '#2a1240', emissiveIntensity: .4}), 1, 'Bạch cầu', 'Neutrophil');
      this.coat = this.swarm(new T.SphereGeometry(.215, 28, 20), this.skin({color: '#efe3f2', transparent: true, opacity: .42, depthWrite: false}), 1);
      this.crowd = [[this.kept, held], [this.reds, free], [this.specks, few], [this.core, guard], [this.coat, guard]];

      // Lưới: các nút rải trong góc khuất, dày ở gần thành tim; mỗi nút nối với những nút gần nhất, mọc từ thành tim ra
      const knots = []; for (let tries = 0; knots.length < KNOTS && tries < 9000; tries += 1) { const p = V3(c[0] + e[0] * (2 * random() - 1), c[1] + e[1] * (2 * random() - 1), Math.min(.34, c[2] + e[2] * (2 * random() - 1))), rim = nookAt(p.y, p.z); if (inside(p) > 1 || p.x > rim) continue; if (random() < .16) p.x = rim; knots.push({p, when: .72 * clamp((rim - p.x) / 1.5) + .10 * random()}); }
      const strands = [], tie = (a, b, r) => { const [from, to] = a.when < b.when ? [a, b] : [b, a]; strands.push(thread(T, new T.CatmullRomCurve3([from.p, from.p.clone().lerp(to.p, .5).add(wild(.10)), to.p]), r, from.when)); };
      knots.forEach((a, i) => knots.map((b, k) => ({b, k, d: a.p.distanceToSquared(b.p)})).filter(o => o.k !== i && o.d < .34).sort((x, y) => x.d - y.d).slice(0, 5).forEach(({b, k}) => { if (k > i || random() < .25) tie(a, b, .0052 + .009 * random() ** 2); }));
      for (let i = 0; i < 18; i += 1) { const y = mix(-1.0, 1.0, random()), z = mix(-.7, .26, random()), to = V3(c[0] - e[0] * .9 * Math.sqrt(Math.max(.05, 1 - (y / 1.2) ** 2)), y * .8 + .5 * (random() - .5), Math.min(.33, z + .4 * (random() - .5))), from = V3(nookAt(y, z), y, z); strands.push(thread(T, new T.CatmullRomCurve3([0, .25, .5, .75, 1].map(k => from.clone().lerp(to, k).add(wild(k % 1 ? .16 : 0)))), .011 + .009 * random(), .10 + .4 * random())); }
      this.add(web(T, strands, this.u), 'Sợi tơ dệt thành lưới', 'Fibrin').userData.gone = () => this.u.uWoven.value < .45;
    }

    // drift: máu đã trôi được bao xa (tới SPENT là đứng lại); piled: hồng cầu đã dính thành chồng tới đâu; woven: lưới đã dệt tới đâu
    step(time, {drift, piled, woven}) {
      const {at, axis, q, up} = this; this.u.uWoven.value = woven; this.kept.material.color.lerpColors(...this.tones, .85 * span(woven, .2, 1));
      for (const [mesh, list] of this.crowd) list.forEach((it, i) => {
        const go = ease(clamp(piled * 1.4 - it.late * .4)); at.copy(it.p).addScaledVector(it.loose, 1 - go); const y = at.y + drift - SPENT; at.y = y - 6 * Math.floor((y + 3) / 6); at.x = Math.min(at.x, nookAt(at.y, at.z) - .16); at.z = Math.min(at.z, .30);
        q.setFromAxisAngle(it.spin, it.tilt + time * .7).slerp(it.pose, go); this.lay(mesh, i, at, it.big * span(3 - Math.abs(at.y), 0, .2));
      });
      this.done();
    }
  }

  // Mạch nhỏ nằm sâu trong não (mạch xuyên), chỗ gần nơi chia nhánh, bổ dọc, phóng to 1.000 lần (1 đơn vị là 100 µm). Huyết áp cao lâu năm làm cơ trơn trong thành teo đi, đứt đoạn như bị mối ăn, thay bằng chất
  // trong như kính. Từ đó có hai đường: thành dày lên, lòng hẹp rồi tắc (nhồi máu ổ khuyết), hoặc thành rách ra, thường ở gần chỗ chia nhánh (46 trong 48 mạch vỡ, Takebayashi 1983), máu tràn vào mô não.
  const WIDTH = .42, WALL = .17, FORK = [0, .34], ARMS = [[-.6, .8], [.6, .8]], WEAK = [.42, -.06], CLOSE = -.62, SPILT = 260, POOL = [1.36, -.30, .92];
  const FOG = `float dice(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
    float fog(vec2 p) { vec2 i = floor(p), f = fract(p); f *= f * (3. - 2. * f); return mix(mix(dice(i), dice(i + vec2(1., 0.)), f.x), mix(dice(i + vec2(0., 1.)), dice(i + 1.), f.x), f.y); }`;          // sương: nhiễu mềm hai chiều cho các mặt cắt
  const TWIG = `vec3 axis(vec2 p) { vec2 fork = vec2(0., ${FORK[1]}), q = p - fork, a = vec2(0., min(p.y, fork.y)), b = fork + vec2(-.6, .8) * max(0., dot(q, vec2(-.6, .8))), c = fork + vec2(.6, .8) * max(0., dot(q, vec2(.6, .8)));
      float da = distance(p, a), db = distance(p, b), dc = distance(p, c); return da < min(db, dc) ? vec3(a, da) : db < dc ? vec3(b, db) : vec3(c, dc); }
    float bore(vec2 q) { return ${WIDTH} * (1. - .16 * uThick - uShut * step(q.y, ${FORK[1]}) * exp(-(q.y + ${-CLOSE}) * (q.y + ${-CLOSE}) / .20)); }
    ${FOG}\n`;
  class Perforator extends Block {
    constructor(T) {
      super(T, 53); const {random} = this, one = value => ({value}), V3 = (...p) => new T.Vector3(...p); this.u = {uThick: one(0), uShut: one(0), uWorn: one(0), uTear: one(0), uPool: one(0), uDie: one(0)};
      // Lòng mạch: nửa ống phía sau mặt cắt, một thân và hai nhánh. core: điểm trên trục ống; pháp tuyến quay vào trục, nên đổi bề rộng chỉ cần dời đỉnh dọc theo nó.
      const tube = (from, way, long) => { const n = 60, m = 20, g = sheet(T, n, m, () => [0, 0, 0], 'core', (i, j) => [from[0] + way[0] * long * i, from[1] + way[1] * long * i, way[0]]), at = [], normal = []; for (let i = 0; i <= n; i += 1) for (let j = 0; j <= m; j += 1) { const a = Math.PI * j / m, out = [Math.cos(a) * way[1], -Math.cos(a) * way[0], -Math.sin(a)]; normal.push(-out[0], -out[1], -out[2]); at.push(from[0] + way[0] * long * i / n + out[0] * WIDTH, from[1] + way[1] * long * i / n + out[1] * WIDTH, out[2] * WIDTH); } g.setAttribute('position', new T.BufferAttribute(Float32Array.from(at), 3)); g.setAttribute('normal', new T.BufferAttribute(Float32Array.from(normal), 3)); return g; };
      const move = `float slim = ${WIDTH} * (1. - .16 * uThick - uShut * step(core.y, ${FORK[1]}) * exp(-(core.y + ${-CLOSE}) * (core.y + ${-CLOSE}) / .20)); transformed = vec3(core.xy, 0.) - normal * slim; v_at = transformed;`;
      this.add(new T.Mesh(joined(T, [tube([0, -3.4], [0, 1], 3.4 + FORK[1]), ...ARMS.map(way => tube(FORK, way, 3.6))], ['core']), tinted(T, {roughness: .42, clearcoat: .5, side: T.DoubleSide, emissive: '#4a1a14', emissiveIntensity: .35, move, help: TWIG}, {core: 3}, this.u, `vec3 near = axis(v_at.xy); if (length(vec3(v_at.xy - near.xy, v_at.z)) < bore(near.xy) - .012) discard;
        float turn = atan(-v_at.z, dot(v_at.xy - v_core.xy, vec2(sqrt(1. - v_core.z * v_core.z), -v_core.z))), c = turn * 3.2 + .16 * sin(v_core.y * 9.), col = floor(c), b = c - col - .5, a = fract(v_core.y / .62 + fract(col * .618)) - .5; float edge = max(smoothstep(.42, .49, abs(b)), smoothstep(.475, .498, abs(a))), heart = smoothstep(1., .55, length(vec2(a / .15, b / .24)));
        diffuseColor.rgb = mix(mix(mix(vec3(.90, .54, .47), vec3(.60, .33, .42), heart * .55), vec3(.50, .16, .14), edge * .6), vec3(.26, .02, .02), smoothstep(.16, .10, length(vec2(v_at.y - ${WEAK[1]}, .8 * (v_at.z + .08)))) * step(.1, v_at.x) * uTear);`)), 'Lớp lót trong lòng mạch', 'Endothelium');
      // Mặt cắt: từ lòng mạch ra là lớp lót, lá đàn hồi, hai lớp cơ trơn bị cắt ngang, lớp áo ngoài, khe quanh mạch, rồi mô não với tế bào thần kinh
      this.add(new T.Mesh(sheet(T, 2, 2, (i, j) => [mix(-3.6, 4.2, i), mix(-3.4, 3.4, j), 0]), tinted(T, {roughness: .55, clearcoat: .28, emissive: '#3a1c18', emissiveIntensity: .25, side: T.DoubleSide, help: TWIG, relief: '.004 * fog(v_at.xy * 34.)'}, {}, this.u, `vec2 p = v_at.xy; vec3 near = axis(p); float lumen = bore(near.xy), d = near.z - lumen, wall = ${WALL} * (1. + .75 * uThick) + (${WIDTH} - lumen) * .55; if (d < 0.) discard;
        // Mô não: nền sợi mịn, thân tế bào thần kinh, nhân tế bào đệm, bó sợi có bao trắng
        float fine = fog(p * 44.) - .5, lean = .8 * fog(p * 1.1); vec2 way = vec2(cos(lean), sin(lean)); vec3 tissue = mix(vec3(.80, .65, .61), vec3(.94, .84, .79), .15 + .45 * fog(p * 5.) + .30 * fog(vec2(dot(p, way) * 7., dot(p, vec2(-way.y, way.x)) * 52.)) + .30 * fine);
        vec2 g = floor(p / .60), o = (vec2(dice(g), dice(g + 7.3)) - .5) * .32, n = (p / .60 - g - .5 - o) * .60; float who = dice(g + 3.1), size = .080 + .030 * who, turn = atan(n.y, n.x), far = length(n), soma = size * (1. + .22 * sin(turn * 3. + who * 40.) + .10 * sin(turn * 5. + who * 17.));
        float arms = smoothstep(.030, .006, abs(sin(turn * 1.5 + who * 9.)) * far) * smoothstep(size * 3.2, size, far) * step(.35, who); if (who > .22) { float body = smoothstep(soma + .010, soma - .012, far); tissue = mix(tissue, vec3(.60, .42, .55), max(body, .55 * arms)); tissue = mix(tissue, vec3(.80, .68, .78), smoothstep(.050, .040, far)); tissue = mix(tissue, vec3(.28, .12, .34), smoothstep(.017, .010, far)); }
        vec2 s = floor(p / .27), r = (p / .27 - s - .5 - (vec2(dice(s + 1.7), dice(s + 5.9)) - .5) * .7) * .27; float dot_ = smoothstep(.030, .020, length(r * vec2(1., 1.3))) * step(.45, dice(s + 9.4)); tissue = mix(tissue, vec3(.34, .20, .44), .85 * dot_);
        float dead = uDie * smoothstep(-.7, .5, p.y + .7 * fog(p * 1.7) - .3); tissue = mix(tissue, dot(tissue, vec3(.33)) * vec3(.76, .60, 1.02), .92 * dead);
        // Thành mạch
        bool trunk = near.y < ${FORK[1]} - .001; float along = trunk ? near.y : ${FORK[1]} + length(near.xy - vec2(0., ${FORK[1]})) * sign(near.x + .0001), q = (d - .050) / (wall - .085) * 2., row = floor(q), k = along / .078 + .5 * mod(row, 2.) + (p.x < 0. ? 11.3 : 0.), id = floor(k), luck = dice(vec2(id, row + (p.x < near.x ? 5. : 0.))); vec2 c = vec2(fract(k) - .5, fract(q) - .5);
        float rot = clamp(uWorn * 1.5 - luck * .55, 0., 1.), cell = smoothstep(.50, .40, length(c * vec2(1.02, 1.06)) + rot * .30 + rot * .70 * (fog(p * 60. + luck * 9.) - .5)) * step(0., q) * step(q, 2.), core = smoothstep(.20, .12, length(c)) * step(.42, luck) * (1. - rot);
        vec3 glassy = mix(vec3(.95, .80, .73), mix(vec3(.90, .62, .68), vec3(.97, .78, .82), fog(p * 9.)), uWorn), coat = mix(glassy, mix(vec3(.74, .28, .24), vec3(.83, .40, .33), luck), cell); coat = mix(coat, vec3(.33, .16, .30), core);
        coat = mix(coat, vec3(1., .90, .66), smoothstep(.050, .046, d) * (1. - .8 * uWorn)); float lay = fract(along / .34) - .5; coat = mix(coat, mix(vec3(.90, .50, .44), vec3(.48, .24, .42), smoothstep(1., .7, length(vec2(lay / .17, (d - .018) / .016)))), smoothstep(.036, .030, d)); coat = mix(coat, mix(vec3(.95, .87, .80), vec3(.78, .62, .56), .5 + .5 * sin(d * 260. + 5. * fog(p * 6.))), smoothstep(wall - .040, wall - .032, d));
        vec3 tone = mix(coat, vec3(.96, .95, .93), smoothstep(wall - .004, wall + .004, d)); tone = mix(tone, tissue, smoothstep(wall + .036, wall + .046, d));
        // Chỗ rách và vũng máu trong mô não
        float wide = ${POOL[2]} * uPool; vec2 weak = vec2(${WEAK[0]}, ${WEAK[1]}), low = p - weak, w = p - mix(weak + vec2(.12, 0.), vec2(${POOL[0]}, ${POOL[1]}), uPool); float rough = .34 * (fog(p * 4.) - .5) + .16 * (fog(p * 13.) - .5), spread = max(length(w) - wide * (1. + rough), wall + .02 - d), neck = max(abs(low.y + .08 * (fog(p * 16.) - .5)) - .12 * uTear, max(-low.x - .06, low.x - .30)), blood = min(uPool > .02 ? spread : 9., uTear > .001 ? neck : 9.);
        tone = mix(tone, tone * vec3(.66, .42, .46), smoothstep(.30, 0., blood) * step(wall, d) * step(.001, uTear)); float curd = .55 * fog(p * 11.) + .45 * fog(p * 31.);
        diffuseColor.rgb = mix(tone, mix(vec3(.24, .012, .018), vec3(.58, .05, .04), curd), smoothstep(.012, -.012, blood));`)), 'Mặt cắt', 'Cut surface').userData.gone = ({x, y}) => this.gap(x, y)[0] < 0;

      const red = {color: '#cf2a20', emissive: '#4a0806', emissiveIntensity: .35}; this.reds = this.swarm(redcell(T, .038), this.skin(red), 150, 'Hồng cầu', 'Red blood cell');
      this.flow = Array.from({length: 150}, () => ({at: random(), arm: random() < .5 ? 0 : 1, a: random() * TAU, r: Math.sqrt(random()) * .84, spin: random() * TAU, tilt: random() * TAU}));
      this.lake = Array.from({length: SPILT}, () => { const a = random() * TAU, r = Math.sqrt(random()) * .95 * POOL[2]; return {p: V3(POOL[0] + r * Math.cos(a), POOL[1] + r * Math.sin(a), .02 + .16 * random() * (1 - (r / POOL[2]) ** 2)), spin: V3(random() - .5, random() - .5, random() - .5).normalize(), tilt: random() * TAU, late: random()}; }).map(it => ({...it, when: Math.hypot(it.p.x - WEAK[0], it.p.y - WEAK[1]) / (2 * POOL[2] + .1)})).filter(({p}) => p.x > WIDTH + WALL + .04 && (p.x - FORK[0]) * .8 - (p.y - FORK[1]) * .6 > WIDTH + WALL + .08).sort((a, b) => a.when - b.when);
      this.spilt = this.swarm(redcell(T, .038), this.skin({...red, color: '#a81d18'}), this.lake.length, 'Hồng cầu tràn ra ngoài mạch', 'Extravasated blood');
      // Cục máu đông nhỏ ở chỗ hẹp nhất
      const spindle = sheet(T, 44, 26, () => [0, 0, 0], 'core', i => [0, mix(CLOSE - .46, CLOSE + .40, i), Math.sin(Math.PI * i) ** .45]), round = [], mid = []; for (let i = 0; i <= 44; i += 1) for (let j = 0; j <= 26; j += 1) { const a = -TAU * j / 26, out = [Math.cos(a), 0, Math.sin(a)]; round.push(-out[0], 0, -out[2]); mid.push(out[0] * .1, mix(CLOSE - .46, CLOSE + .40, i / 44), out[2] * .1); } spindle.setAttribute('position', new T.BufferAttribute(Float32Array.from(mid), 3)); spindle.setAttribute('normal', new T.BufferAttribute(Float32Array.from(round.map(n => -n)), 3));
      this.stop = this.add(new T.Mesh(spindle, tinted(T, {roughness: .6, clearcoat: .2, side: T.DoubleSide, emissive: '#2a0508', emissiveIntensity: .5, move: move.replace('slim; v_at', '(-max(.035, .97 * slim) * core.z * (1. + .10 * grain(vec3(core.y * 24., normal.xz * 3.)))); v_at'), relief: '.03 * grain(v_at * 26.)'}, {core: 3}, this.u, 'diffuseColor.rgb = mix(vec3(.26, .03, .05), vec3(.56, .11, .10), .5 + .5 * grain(v_at * 15.));')), 'Chỗ tắc', 'Occlusion');
    }

    // worn: cơ trơn teo tới đâu; thick: thành dày lên; shut: lòng mạch khép lại; tear, pool: chỗ rách mở ra, vũng máu lớn tới đâu; die: vùng não phía sau hết máu. run: máu đã đi được bao xa.
    step(time, {waste: worn, thick, shut, tear, spill: pool, starve: die, flown: run}) {
      const {at, to, axis, q, u} = this; Object.assign(u.uWorn, {value: worn}); u.uThick.value = thick; u.uShut.value = shut; u.uTear.value = tear; u.uPool.value = pool; u.uDie.value = die;
      const wide = y => WIDTH * (1 - .16 * thick - (y > FORK[1] ? 0 : shut * Math.exp(-((y - CLOSE) ** 2) / .20)));
      this.flow.forEach((it, i) => { const s = ((it.at + run * (1.2 - .5 * it.r * it.r)) % 1) * 6.6, trunk = 3.2 + FORK[1], y = -3.2 + Math.min(s, trunk), rest = Math.max(0, s - trunk), way = ARMS[it.arm], r = Math.max(0, wide(y) - .045) * it.r, bend = span(rest, 0, .4), c = Math.cos(it.a) * r, side = [mix(1, way[1], bend), mix(0, -way[0], bend)];
        at.set(way[0] * rest + side[0] * c + (1 - bend) * way[0] * .12 * span(s, trunk - .8, trunk), y + way[1] * rest + side[1] * c, Math.sin(it.a) * r * .9 - .02); q.setFromAxisAngle(axis.set(Math.cos(it.spin), Math.sin(it.spin), .4).normalize(), it.tilt + run * 9 * (it.r - .3)); this.lay(this.reds, i, at, (y < FORK[1] && wide(y) < .07 ? 0 : 1) * (y > CLOSE ? 1 - die : 1) * span(6.6 - s, 0, .3) * span(s, 0, .2)); });
      this.lake.forEach((it, i) => { const come = clamp((pool * 1.16 - it.when) / .16), go = ease(come); at.set(mix(.05, WEAK[0] + .10, span(go, 0, .35)), mix(-.35 + .3 * it.late, WEAK[1] + .10 * (it.late - .5), span(go, 0, .35)), .02); to.copy(it.p); at.lerp(to, span(go, .3, 1)); q.setFromAxisAngle(it.spin, it.tilt + (1 - go) * 5); this.lay(this.spilt, i, at, span(come, 0, .2)); });
      this.stop.visible = shut > .70; this.now = {worn, pool, wide, wall: WALL * (1 + .75 * thick)};
      this.done();
    }

    // Mặt cắt là một tấm phẳng, nên bấm vào đâu thì tính xem đó là lòng mạch, thành mạch, vũng máu hay mô não. gap: cách mép lòng mạch bao xa, và lòng mạch ở đó rộng bao nhiêu
    gap(x, y) { const up = y - FORK[1], arms = ARMS.map(([a, b]) => { const s = Math.max(0, x * a + up * b); return Math.hypot(x - s * a, up - s * b); }), low = Math.min(y, FORK[1]), trunk = Math.hypot(x, y - low), inner = this.now.wide(trunk < Math.min(...arms) ? low : 9); return [Math.min(trunk, ...arms) - inner, inner]; }
    name(ray) {
      const hit = super.name(ray); if (!hit || hit.pro !== 'Cut surface') return hit;
      const {x, y} = this.group.worldToLocal(hit.at.clone()), {worn, pool, wall} = this.now, [d, inner] = this.gap(x, y);
      const [text, pro] = d < wall + (WIDTH - inner) * .55 ? worn > .6 ? ['Thành mạch, cơ trơn đã mất gần hết', 'Hyalinised media'] : ['Thành mạch: cơ trơn', 'Tunica media, smooth muscle'] : Math.hypot(x - mix(WEAK[0], POOL[0], pool), y - mix(WEAK[1], POOL[1], pool)) < POOL[2] * pool ? ['Máu tràn vào mô não', 'Haematoma'] : ['Mô não: tế bào thần kinh nằm trong nhân bèo', 'Putamen']; return {...hit, text, pro};
    }
  }

  // Mạch vành (nhánh gian thất trước) bổ dọc ngay chỗ hẹp, cùng cả bề dày thành tim bên dưới; 1 đơn vị là 4 mm. Lòng mạch rộng 3,7 mm (Dodge 1992). Mảng xơ vữa nằm về phía cơ tim, chỗ hay gặp nhất
  // (Jeremias 2000). Lúc nghỉ, mạch nhỏ phía sau chỗ hẹp đã phải mở sẵn nên máu còn đủ; gắng sức thì phía lành mở thêm được, phía sau chỗ hẹp thì không (Uren 1994). Cơ tim đói máu từ lớp trong cùng trở ra.
  const LAD = {y: .66, r: .4625, wall: .15}, PINCH = {x: -.30, left: .84, right: .62, shut: .75}, BED = -.05, INNER = -2.35, GAP = 1.28, FIRST = -1.72;
  const ROOT = [[0, .20, .04, -.62, .062, .050], [.04, -.62, -.32, -1.30, .040, .028], [.04, -.62, .36, -1.22, .042, .030], [-.32, -1.30, -.54, -1.98, .022, .012], [-.32, -1.30, -.12, -2.06, .022, .012], [.36, -1.22, .20, -1.96, .022, .012], [.36, -1.22, .58, -1.90, .024, .012], [.03, -.34, .40, -.64, .022, .010]];          // một nhánh đi sâu: [từ, tới, rộng đầu, rộng cuối]
  const HEARTWALL = `float hump(float x) { float d = (x - ${PINCH.x}) / (x < ${PINCH.x} ? ${PINCH.left} : ${PINCH.right}); d = abs(d); return exp(-d * d * d) * (1. - .05 * sin(x * 9. + .6) * step(d, 1.2) * (1. - d / 1.2)); }
    float brim(float x) { return 1.46 + .05 * sin(x * 2.1) + .03 * sin(x * 5.3 + 1.); }
    float limb(vec2 p, vec2 a, vec2 b, float ra, float rb) { vec2 u = b - a, v = p - a; float h = clamp(dot(v, u) / dot(u, u), 0., 1.); return length(v - u * h) - mix(ra, rb, h); }
    ${FOG}
    vec2 comb(vec2 p) { vec2 i = floor(p), f = fract(p); float a = 8., b = 8., id = 0.; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 c = vec2(x, y); float d = length(c + .5 + .8 * (vec2(dice(i + c), dice(i + c + 19.)) - .5) - f); if (d < a) { b = a; a = d; id = dice(i + c + 41.); } else b = min(b, d); } return vec2(b - a, id); }
    // Bó cơ tim: lean là hướng thớ, long_ là bó dài gấp mấy lần bề ngang; vách mỏng giữa các bó màu nhạt
    vec3 bundle(vec2 p, float lean, float long_) { float s = sin(lean), c = cos(lean); p += .05 * (vec2(fog(p * 3.1), fog(p * 3.1 + 7.)) - .5); vec2 q = vec2((c * p.x + s * p.y) / long_, c * p.y - s * p.x); vec2 cell = comb(q * 10.); float fine = .5 * fog(q * vec2(24., 70.)) + .5 * fog(q * vec2(40., 150.));
      vec3 tone = mix(vec3(.40, .085, .075), vec3(.66, .20, .16), .25 + .45 * cell.y + .5 * (fine - .5)); return mix(vec3(.80, .50, .42), tone, smoothstep(.0, .075, cell.x)); }\n`;
  class Coronary extends Block {
    constructor(T) {
      super(T, 71); const {random} = this, V3 = (...p) => new T.Vector3(...p), one = value => ({value}), f = v => v.toFixed(4); this.u = {uPull: one(0), uShort: one(0), uBusy: one(0)};
      // Lòng mạch: nửa ống phía sau mặt cắt. Mảng xơ vữa đẩy đáy ống lên, vách trên giữ nguyên
      const bore = this.bore = x => { const d = (x - PINCH.x) / (x < PINCH.x ? PINCH.left : PINCH.right); const far = Math.abs(d); return LAD.r * (1 - PINCH.shut * Math.exp(-(far ** 3)) * (1 - (far < 1.2 ? .05 * Math.sin(x * 9 + .6) * (1 - far / 1.2) : 0))); };
      this.add(new T.Mesh(sheet(T, 130, 26, (i, j) => { const x = mix(-5, 5, i), r = bore(x), a = Math.PI * j; return [x, LAD.y + LAD.r - r - Math.cos(a) * r, -Math.sin(a) * r]; }), tinted(T, {roughness: .5, clearcoat: .25, side: T.DoubleSide, emissive: '#4a1a14', emissiveIntensity: .32, help: HEARTWALL, bumps: '.002 * grain(v_at * 17.)'}, {}, this.u,
        `float lump = hump(v_at.x) * smoothstep(.25, -.35, (v_at.y - ${f(LAD.y)}) / ${f(LAD.r)} - .9 * hump(v_at.x)); diffuseColor.rgb = mix(mix(vec3(.93, .60, .53), vec3(.84, .42, .37), .5 + .5 * grain(v_at * vec3(3., 9., 9.))), mix(vec3(.95, .80, .52), vec3(.88, .62, .44), fog(v_at.xz * 7.)), lump);`)), 'Lòng mạch vành', 'LAD lumen, intima');
      // Mặt cắt, từ trên xuống: mỡ quanh tim, thành mạch và mảng xơ vữa, cơ tim với các nhánh đi sâu, buồng tim
      const roots = ROOT.map(([a, b, c, d, e, g]) => `v = min(v, limb(t, vec2(${f(a)}, ${f(b)}), vec2(${f(c)}, ${f(d)}), ${f(e)} * wide, ${f(g)} * wide));`).join(' ');
      this.add(new T.Mesh(sheet(T, 60, 24, (i, j) => [mix(-5, 5, i), j < .5 ? mix(-4.6, BED, j * 2) : mix(BED, 1.8, j * 2 - 1), 0]), tinted(T, {roughness: .72, clearcoat: .12, emissive: '#3a1410', emissiveIntensity: .25, side: T.DoubleSide, help: HEARTWALL, relief: '.006 * fog(v_at.xy * 30.)',
        move: `if (position.y < ${f(BED)}) transformed.y = ${f(BED)} + (position.y - ${f(BED)}) * (1. + .12 * uPull * (1. - .8 * uShort * smoothstep(.1, .9, position.x)));`}, {}, this.u, `vec2 p = v_at.xy; float h = hump(p.x), r = ${f(LAD.r)} * (1. - ${PINCH.shut} * h), mid = ${f(LAD.y + LAD.r)} - r, d = abs(p.y - mid) - r, rim = abs(p.y - ${f(LAD.y)}) - ${f(LAD.r)}; if (d < -.008 || p.y > brim(p.x) + .004) discard;
        // Mỡ quanh tim
        float bed = ${f(BED)} + .035 * sin(p.x * 3.1) + .02 * sin(p.x * 7.3 + 1.); vec3 tone = vec3(0.); if (p.y > bed - .02) { tone = mix(vec3(.95, .75, .32), vec3(.88, .62, .20), fog(p * 2.6)); tone = mix(vec3(.98, .88, .60), tone, smoothstep(0., .16, comb(p * 17.).x)); tone = mix(vec3(.90, .72, .62), tone, smoothstep(0., .045, comb(p * 2.3 + 4.).x)); tone = mix(tone, vec3(.96, .88, .84), smoothstep(brim(p.x) - .030, brim(p.x) - .018, p.y)); }
        // Cơ tim: thớ xiên ở lớp ngoài và lớp trong, cắt ngang ở lớp giữa
        if (p.y < bed + .02) { float depth = (bed - p.y) / ${f(BED - INNER)}, low = smoothstep(.20, .34, depth), top = smoothstep(.66, .80, depth); vec3 meat = depth < .20 ? bundle(p, .62, 4.5) : depth < .34 ? mix(bundle(p, .62, 4.5), bundle(p, .1, 1.35), low) : depth < .66 ? bundle(p, .1, 1.35) : depth < .80 ? mix(bundle(p, .1, 1.35), bundle(p, -.62, 4.5), top) : bundle(p, -.62, 4.5);
        float behind = smoothstep(.0, .8, p.x + .5 * (fog(p * 1.7) - .5)), starve = behind * smoothstep(.0, .08, uShort) * smoothstep(-.10, .12, uShort * 1.12 - (1. - depth) + .30 * (fog(p * 2.6) - .5) * min(1., uShort * 3.)); meat *= 1. + .20 * uBusy * (1. - behind); meat = mix(meat, dot(meat, vec3(.36)) * vec3(.92, .66, 1.22), .88 * starve);
        tone = mix(tone, meat, smoothstep(bed + .012, bed - .012, p.y)); }
        // Buồng tim: mép lồi lõm, lót một lớp mỏng
        float sill = ${f(INNER)} + .10 * (fog(vec2(p.x * 2.6, 3.)) - .5) + .05 * sin(p.x * 9.); tone = mix(tone, vec3(.95, .78, .72), smoothstep(sill + .030, sill + .012, p.y)); tone = mix(tone, vec3(.30, .025, .035) + .05 * fog(p * 24.), smoothstep(sill + .006, sill - .006, p.y));
        // Thành mạch: lớp cơ trơn, lớp áo ngoài
        float wall = ${f(LAD.wall)}; vec3 coat = mix(mix(vec3(.72, .27, .23), vec3(.86, .46, .38), fog(vec2(p.x * 26., rim * 120.))), mix(vec3(.96, .88, .80), vec3(.84, .68, .60), fog(vec2(p.x * 9., rim * 90.))), smoothstep(.060, .070, rim)); coat = mix(coat, vec3(1., .93, .72), smoothstep(.007, .003, abs(rim - .064)));
        // Mảng xơ vữa: vỏ xơ, lõi mỡ có khe hình kim, đốm vôi ở đáy, tế bào viêm hai bên vai
        if (rim < 0.) { float cap = smoothstep(.066, .050, d), base = -rim; coat = mix(vec3(.90, .68, .60), vec3(.96, .82, .74), fog(p * vec2(8., 30.))); vec2 n = mat2(.86, .5, -.5, .86) * p; float fat = smoothstep(.055, .09, d) * smoothstep(.015, .06, base) * smoothstep(.30, .52, h + .16 * (fog(p * 7.) - .3));
          vec3 oil = mix(vec3(.96, .70, .14), vec3(.80, .46, .07), fog(p * 11.)); oil = mix(oil, vec3(1., .97, .86), smoothstep(.055, .015, abs(fog(n * vec2(9., 46.)) - .5))); coat = mix(coat, oil, fat); coat = mix(coat, vec3(.98, .97, .93), smoothstep(.60, .66, fog(p * 8. + 5.)) * smoothstep(.02, .05, base) * smoothstep(.20, .12, base) * step(.2, h));
          vec2 c = floor(p * 26.), w = fract(p * 26.) - .5 - .5 * (vec2(dice(c), dice(c + 7.)) - .5); coat = mix(coat, vec3(.40, .22, .50), smoothstep(.22, .15, length(w)) * step(.55, dice(c + 3.)) * smoothstep(.10, .24, h) * smoothstep(.62, .42, h)); coat = mix(coat, vec3(.97, .84, .78), cap); }
        coat = mix(coat, vec3(.99, .84, .78), smoothstep(.020, .012, d)); tone = mix(tone, coat, smoothstep(wall + .006, wall - .006, rim));
        // Nhánh đi sâu: chỉ xét nhánh gần nhất. Mở rộng khi cần máu, bị ép lại lúc cơ co
        vec2 bent = p + .05 * (vec2(fog(p * 2.7), fog(p * 2.7 + 9.)) - .5); float k = floor((bent.x - ${f(FIRST)}) / ${GAP} + .5), v = 9., wide = (k < .5 ? 1. + .55 * uBusy : 1.38) * (1. - .30 * uPull); float own = dice(vec2(k, 3.)); vec2 t = vec2((.86 + .34 * own) * (bent.x - ${f(FIRST)} - k * ${GAP}) * (mod(k, 2.) < .5 ? 1. : -1.), bent.y * (.94 + .16 * dice(vec2(k, 8.))));
        if (abs(k - 1.) > .5) { ${roots} } v += 9. * step(${f(LAD.y)}, p.y); tone = mix(tone, vec3(.92, .72, .66), smoothstep(.019, .011, v)); tone = mix(tone, mix(vec3(.46, .02, .03), vec3(.80, .09, .07), smoothstep(.0, -.040, v)), smoothstep(.004, -.004, v));
        diffuseColor.rgb = tone;`)), 'Mặt cắt', 'Cut surface').userData.gone = ({x, y}) => { const r = bore(x); return Math.abs(y - (LAD.y + LAD.r - r)) < r; };
      // Mặt ngoài quả tim, lùi về phía sau: mỡ nổi thuỳ, một tĩnh mạch đi kèm
      const brim = x => 1.46 + .05 * Math.sin(x * 2.1) + .03 * Math.sin(x * 5.3 + 1);
      this.add(new T.Mesh(sheet(T, 90, 22, (i, j) => { const x = mix(-5, 5, i), z = -1.9 * j, vein = Math.exp(-(((z + .82 + .10 * Math.sin(x * 1.7)) / .13) ** 2)); return [x, brim(x) - .16 * z * z + .05 * Math.sin(z * 7 + x * 2) * Math.min(1, j * 5) + .05 * vein, z]; }), tinted(T, {roughness: .35, clearcoat: .8, side: T.DoubleSide, emissive: '#3a2a10', emissiveIntensity: .3, help: HEARTWALL, bumps: '.012 * grain(v_at * 13.)'}, {}, this.u,
        `vec2 p = v_at.xz; vec3 tone = mix(vec3(.96, .80, .44), vec3(.88, .66, .32), fog(p * 3.)); tone = mix(vec3(.93, .74, .58), tone, smoothstep(0., .12, comb(p * 2.6).x)); float vein = abs(p.y + .82 + .10 * sin(p.x * 1.7)); diffuseColor.rgb = mix(tone, mix(vec3(.36, .40, .62), vec3(.25, .27, .48), fog(p * 6.)), smoothstep(.13, .09, vein));`)), 'Mỡ quanh tim', 'Epicardial fat');

      const red = {color: '#cf2a20', emissive: '#4a0806', emissiveIntensity: .35}; this.reds = this.swarm(redcell(T, .040), this.skin(red), 210, 'Hồng cầu', 'Red blood cell');
      // Máu không nén được: chỗ hẹp thì chảy nhanh và thưa. where: phần thể tích đã qua -> toạ độ x
      let sum = 0; const N = 400, pass = Array.from({length: N + 1}, (_, i) => (sum += bore(mix(-4.8, 4.8, i / N)) ** 2)), where = u => { const goal = u * sum; let lo = 0, hi = N; while (hi - lo > 1) { const m = lo + hi >> 1; if (pass[m] < goal) lo = m; else hi = m; } return mix(-4.8, 4.8, (lo + clamp((goal - pass[lo]) / (pass[hi] - pass[lo] || 1))) / N); }; this.where = where;
      this.flow = Array.from({length: 210}, () => ({at: random(), a: random() * TAU, r: Math.sqrt(random()) * .86, spin: random() * TAU, tilt: random() * TAU}));
      // Hồng cầu trong các nhánh: mỗi hạt đi một lối từ gốc tới ngọn
      const lines = [[0, 1, 3], [0, 1, 4], [0, 2, 5], [0, 2, 6]].map(list => this.curve([[0, .42, 0], ...list.map(n => [ROOT[n][2], ROOT[n][3], 0])]));
      this.drops = Array.from({length: 96}, (_, i) => { const k = [0, 2, 0, 3, -1, 2, 0, 3][i % 8]; return {k, line: lines[Math.floor(random() * 4)], at: random(), side: (random() - .5) * .05, spin: random() * TAU, tilt: random() * TAU}; });
      const dice = (x, y) => { const v = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return v - Math.floor(v); }; this.form = k => [.86 + .34 * dice(k, 3), .94 + .16 * dice(k, 8)];
      this.few = this.swarm(redcell(T, .028), this.skin(red), 96, 'Hồng cầu', 'Red blood cell'); this.ran = [0, 0, 0]; this.then = 0;
    }

    // hurry: tim đang nghỉ (0) hay đang gắng sức (1); ache: cơ tim đói máu lan tới đâu; beat: nhịp tim, để cơ co và máu chảy từng đợt (mạch vành nhận máu chủ yếu lúc tim giãn)
    step(time, {hurry, ache}, beat = 0) {
      const {at, axis, q, u, bore} = this, dt = clamp(time - this.then, 0, .2), p = beat - Math.floor(beat), long = mix(.36, .48, hurry), pull = p < long ? Math.sin(Math.PI * p / long) ** 1.3 : 0, gush = 1.35 - 1.1 * pull; this.then = time;
      [.075 + .055 * hurry, .20 + .62 * hurry, .20 + .02 * hurry].forEach((speed, i) => { this.ran[i] += dt * gush * speed; });          // quãng máu đã đi: trong mạch vành, trong nhánh lành, trong nhánh sau chỗ hẹp
      u.uPull.value = pull; u.uShort.value = ache; u.uBusy.value = hurry; const [main, good, poor] = this.ran;
      this.flow.forEach((it, i) => { const s = (it.at + main * (1.25 - .6 * it.r * it.r)) % 1, x = this.where(s), r = bore(x), wide = Math.max(0, r - .045) * it.r; at.set(x, LAD.y + LAD.r - r + Math.cos(it.a) * wide, Math.sin(it.a) * wide * .9 - .02); q.setFromAxisAngle(axis.set(Math.cos(it.spin), Math.sin(it.spin), .4).normalize(), it.tilt + main * 40 * (it.r - .3)); this.lay(this.reds, i, at, span(s, 0, .02) * span(1 - s, 0, .02)); });
      this.drops.forEach((it, i) => { const s = (it.at + (it.k < 1 ? good : poor)) % 1; it.line.getPointAt(s, at); const [thin, tall] = this.form(it.k); at.x = FIRST + it.k * GAP + (at.x / thin + it.side * (1 - s)) * (it.k % 2 ? -1 : 1); at.y /= tall; if (at.y < BED) at.y = BED + (at.y - BED) * (1 + .12 * pull * (1 - .8 * ache * span(at.x, .1, .9))); at.z = .012; q.setFromAxisAngle(axis.set(Math.cos(it.spin), Math.sin(it.spin), .4).normalize(), it.tilt + s * 20); this.lay(this.few, i, at, mix(1, .5, s) * span(s, 0, .06) * span(1 - s, 0, .06)); });
      this.now = {hurry, ache}; this.done();
    }

    // Điểm này cách mép của nhánh đi sâu gần nhất bao xa (như trong mã bóng)
    branch(x, y) {
      const k = Math.round((x - FIRST) / GAP), [thin, tall] = this.form(k), wide = k < 1 ? 1 + .55 * this.now.hurry : 1.38, X = thin * (x - FIRST - k * GAP) * (k % 2 ? -1 : 1), Y = y * tall; if (k === 1) return 9;
      return Math.min(...ROOT.map(([a, b, c, d, e, g]) => { const u = c - a, v = d - b, h = clamp(((X - a) * u + (Y - b) * v) / (u * u + v * v)); return Math.hypot(X - a - u * h, Y - b - v * h) - mix(e, g, h) * wide; }));
    }

    // Bấm vào mặt cắt: đang chỉ vào mỡ, thành mạch, mảng xơ vữa, nhánh đi sâu, cơ tim hay buồng tim
    name(ray) {
      const hit = super.name(ray); if (!hit || hit.pro !== 'Cut surface') return hit;
      const {x, y} = this.group.worldToLocal(hit.at.clone()), rim = Math.abs(y - LAD.y) - LAD.r, {ache} = this.now, [text, pro] = y < LAD.y - LAD.r && this.branch(x, y) < .02 ? ['Nhánh mạch đi sâu vào cơ tim', 'Intramural coronary branch'] : rim < 0 ? ['Mảng xơ vữa, lõi có mỡ', 'Atheroma, lipid core'] : rim < LAD.wall ? ['Thành mạch vành', 'Coronary artery wall'] : y > BED ? ['Mỡ quanh tim', 'Epicardial fat'] : y < INNER ? ['Buồng tim trái', 'Left ventricular cavity']
        : ache > .3 && x > .4 && (BED - y) / (BED - INNER) > 1.1 - 1.12 * ache ? ['Cơ tim đang thiếu máu', 'Ischaemic myocardium'] : ['Cơ tim', 'Left ventricular myocardium']; return {...hit, text, pro};
    }
  }

  // Rách động mạch đốt sống, bổ dọc, phóng to 20 lần (1 đơn vị là 5 mm). Mặt cắt là mặt phẳng z = 0, máu chảy từ dưới lên. Bên phải: lớp lót rách ở độ cao gate, máu chui vào giữa thành mạch,
  // tách lớp lót ra thành một vạt và ép lòng mạch hẹp lại (cắt ngang thì chỗ máu tụ hình lưỡi liềm). Quanh mạch là đám rối tĩnh mạch; trên và dưới là xương đốt đội và đốt trục.
  const RENT = {r: .36, wall: .078, gate: -.46, deep: .47, flap: .030, gap: .085}, SEEPED = 54;
  const swollenAt = y => { const f = (a, b) => { const t = clamp((y - a) / (b - a)); return t * t * (3 - 2 * t); }; return f(-.66, -.28) * f(1.10, .20); };
  const RENTWALL = `float bell(float y) { return smoothstep(-.66, -.28, y) * smoothstep(1.10, .20, y); }
    float side(float x) { return smoothstep(-.35, 1., x / ${RENT.r}); }
    float slit(float y) { return abs(y - ${RENT.gate} + .010 * sin(y * 70.)) - ${RENT.gap} * uRipped; }
    float soft(float a, float b) { return -log(exp(-20. * a) + exp(-20. * b)) / 20.; }\n`;
  class Tear extends Block {
    constructor(T) {
      super(T, 113); const {random} = this, one = value => ({value}), {r: R, wall: W, gate, flap: F} = RENT, f = v => v.toFixed(4), look = {side: T.DoubleSide, emissive: '#4a1a14', emissiveIntensity: .30}; this.u = {uRipped: one(0), uPeeled: one(0)};
      // Mặt trong lòng mạch: nửa ống phía sau mặt cắt, bên phải bị khối máu trong thành đẩy lồi vào
      const move = `
#define SWELL(y) (smoothstep(-.66, -.28, y) * smoothstep(1.10, .20, y))
#define SHOVE(p) vec3((p).x - ${f(RENT.deep)} * uPeeled * SWELL((p).y) * smoothstep(-.35, 1., (p).x / ${f(R)}), (p).y, (p).z)
        vec3 low = position - vec3(0., .012, 0.), high = position + vec3(0., .012, 0.), left_ = vec3(position.x * .998 + position.z * .06, position.y, position.z * .998 - position.x * .06), right_ = vec3(position.x * .998 - position.z * .06, position.y, position.z * .998 + position.x * .06);
        transformed = SHOVE(position); vec3 turned = normalize(cross(SHOVE(high) - SHOVE(low), SHOVE(right_) - SHOVE(left_))); if (dot(turned, vec3(position.x, 0., position.z)) > 0.) turned = -turned; vNormal = normalize(normalMatrix * turned);`;
      this.add(new T.Mesh(sheet(T, 150, 44, (i, j) => { const a = Math.PI * j; return [Math.cos(a) * R, mix(-1.75, 1.75, i), -Math.sin(a) * R]; }), tinted(T, {roughness: .38, clearcoat: .5, ...look, move, help: HEARTWALL + RENTWALL, bumps: '.0016 * grain(v_at * vec3(34., 5., 34.))'}, {}, this.u, `float b = bell(v_at.y) * side(v_at.x) * uPeeled, torn = slit(v_at.y), reach = v_at.x / ${f(R)};
        float hole = max(torn, .10 * (.10 + 1.1 * abs(v_at.y - ${f(gate)}) / ${f(RENT.gap)} - reach)); if (uRipped > .02 && hole < 0.) discard;
        vec3 tone = mix(vec3(.94, .62, .54), vec3(.82, .40, .35), .5 + .5 * grain(v_at * vec3(9., 3., 9.))); tone = mix(tone, vec3(.45, .07, .09), .62 * b); tone = mix(tone, vec3(.98, .80, .70), smoothstep(.030, .008, hole) * step(.02, uRipped)); diffuseColor.rgb = tone;`)), 'Lớp lót lòng mạch', 'Intima, true lumen').userData.gone = ({x, y}) => false;
      // Sau vạt rách: khoang chứa máu nằm giữa thành mạch
      this.add(new T.Mesh(sheet(T, 60, 18, (i, j) => { const a = .62 * Math.PI * j; return [Math.cos(a) * (R + F), mix(-.72, 1.14, i), -Math.sin(a) * (R + F)]; }), tinted(T, {roughness: .3, clearcoat: .8, ...look}, {}, this.u, 'diffuseColor.rgb = mix(vec3(.40, .03, .04), vec3(.20, .01, .02), .5 + .5 * grain(v_at * 21.));')), 'Máu nằm trong thành mạch', 'False lumen, intramural haematoma');
      this.add(new T.Mesh(sheet(T, 60, 60, (i, j) => [mix(-2.3, 2.3, i), mix(-1.75, 1.75, j), 0]), tinted(T, {roughness: .62, clearcoat: .22, ...look, help: HEARTWALL + RENTWALL, relief: '.005 * fog(v_at.xy * 34.)'}, {}, this.u, `vec2 p = v_at.xy; float swell = ${f(RENT.deep)} * uPeeled * bell(p.y), inner = ${f(R)} - swell, torn = slit(p.y), rim = (p.x > 0. ? p.x : -p.x) - ${f(R)};
        if (length(p / vec2(2.28, 1.72)) > 1. - .03 * fog(p * 5.) || (p.x > -${f(R)} && p.x < inner) || (uRipped > .02 && torn < 0. && p.x > inner - .01 && p.x < inner + ${f(F)})) discard;
        // Mô quanh mạch: cơ và dây chằng, rồi đám rối tĩnh mạch nằm trong mỡ
        vec3 tone = bundle(p * .72 + 3., p.x > 0. ? 1.02 : 2.12, 5.2);
        float hand = p.x > 0. ? 0. : 2.4, vein = abs(rim - ${f(W + .108)} - .026 * sin(p.y * 4.7 + hand) - .010 * sin(p.y * 11. + hand)) - .044 - .020 * sin(p.y * 6.3 + hand * 1.7) - .008 * sin(p.y * 17. + hand); vec3 pad = mix(mix(vec3(.90, .72, .60), vec3(.97, .82, .50), smoothstep(.0, .10, comb(p * 15.).x)), vec3(.88, .66, .34), .6 * fog(p * 7.)); pad = mix(pad, vec3(.80, .66, .74), smoothstep(.012, .006, vein)); pad = mix(pad, mix(vec3(.17, .10, .28), vec3(.33, .24, .50), fog(p * vec2(9., 4.))), smoothstep(-.004, -.010, vein));
        float lap = rim - ${f(W)} - .20 - .05 * (fog(vec2(p.y * 2.6, 2.)) - .5); tone = mix(pad, tone, smoothstep(-.015, .015, lap));
        // Xương: vỏ đặc bên ngoài, xốp bên trong
        float bone = soft(max(p.y - .76 - .05 * sin(p.x * 3.1), -1.04 + .05 * sin(p.x * 3.7 + 1.) - p.y), rim - ${f(W)} - .11), holes = comb(p * 12.).x; vec3 spongy = mix(vec3(.97, .90, .74), mix(vec3(.80, .40, .30), vec3(.66, .22, .18), fog(p * 6.)), smoothstep(.10, .26, holes)); tone = mix(tone, mix(vec3(.97, .92, .80), spongy, smoothstep(.055, .085, bone)), smoothstep(-.006, .006, bone));
        // Thành mạch còn nguyên: lớp lót, lá đàn hồi trong, cơ trơn, lá đàn hồi ngoài, lớp áo ngoài
        float ripple = .0022 * sin(p.y * 118.); vec3 coat = mix(vec3(.74, .28, .24), vec3(.88, .50, .42), fog(vec2(p.y * 30., rim * 190.))); coat = mix(coat, mix(vec3(.96, .88, .80), vec3(.84, .70, .62), fog(vec2(p.y * 11., rim * 110.))), smoothstep(.052, .058, rim)); coat = mix(coat, vec3(1., .93, .72), smoothstep(.0042, .0018, abs(rim - .052 + ripple)));
        coat = mix(coat, vec3(.99, .86, .78), smoothstep(.012, .009, rim)); coat = mix(coat, vec3(1., .94, .74), smoothstep(.0042, .0018, abs(rim - .012 + ripple))); tone = mix(tone, coat, smoothstep(.004, -.004, rim - ${f(W)}));
        // Bên phải: vạt lớp lót bị tách ra, và máu nằm giữa vạt đó với phần thành mạch còn lại
        if (p.x > inner - .002 && swell > .004) { float off = p.x - inner; rim = p.x - ${f(R)}; vec3 pool = mix(vec3(.34, .015, .025), vec3(.17, .008, .016), fog(p * vec2(12., 7.))); pool = mix(pool, vec3(.62, .05, .045), exp(-pow((p.y - ${f(gate)}) / .20, 2.)) * .75); pool = mix(pool, vec3(.56, .30, .28), .55 * smoothstep(.60, .74, fog(p * vec2(34., 9.) + 4.)));
          if (rim < ${f(F)}) tone = off < ${f(F)} ? mix(vec3(.99, .86, .78), vec3(.82, .42, .36), smoothstep(.30, .62, off / ${f(F)})) : pool; tone = mix(tone, vec3(1., .94, .74), smoothstep(.0044, .0020, abs(off - .012)) * step(rim, ${f(F)})); }
        diffuseColor.rgb = tone;`)), 'Mặt cắt', 'Cut surface').userData.gone = ({x, y}) => { const {ripped, peeled} = this.now, inner = R - RENT.deep * peeled * swollenAt(y); return (x > -R && x < inner) || (ripped > .02 && Math.abs(y - gate) < RENT.gap * ripped && x > -R && x < inner + F); };
      // Cục máu đông mọc ở mép chỗ rách, và mẩu vỡ ra
      const lump = (seed, wide) => { const g = new T.SphereGeometry(1, 44, 32), p = g.getAttribute('position'); for (let i = 0; i < p.count; i += 1) { const u = [p.getX(i), p.getY(i), p.getZ(i)], k = .80 + .30 * noise(u[0] * 2.1 + seed, u[1] * 2.1, u[2] * 2.1) + .12 * noise(u[0] * 6 + seed, u[1] * 6, u[2] * 6) + .05 * noise(u[0] * 15, u[1] * 15 + seed, u[2] * 15); p.setXYZ(i, u[0] * k * wide[0], u[1] * k * wide[1], u[2] * k * wide[2]); } g.computeVertexNormals(); return g; };
      const gel = () => tinted(T, {roughness: .34, clearcoat: .8, emissive: '#3a0606', emissiveIntensity: .35, bumps: '.0022 * grain(v_at * 62.)'}, {}, this.u, 'float web = smoothstep(.16, .02, abs(grain(v_at * vec3(19., 11., 19.)))) + .6 * smoothstep(.10, .02, abs(grain(v_at.yzx * vec3(27., 15., 22.) + 2.))); diffuseColor.rgb = mix(mix(vec3(.50, .04, .05), vec3(.30, .015, .03), .5 + .5 * grain(v_at * 9.)), vec3(.88, .62, .54), .62 * min(1., web));');
      this.knob = this.add(new T.Mesh(lump(1, [.150, .235, .150]), gel()), 'Cục máu đông', 'Luminal thrombus'); this.bits = [lump(7, [.075, .105, .070]), lump(13, [.050, .066, .050])].map(g => this.add(new T.Mesh(g, gel()), 'Mẩu cục máu trôi đi', 'Embolus'));
      const red = this.skin({color: '#cf2a20', emissive: '#4a0806', emissiveIntensity: .35}); this.reds = this.swarm(redcell(T, .032), red, 190, 'Hồng cầu', 'Red blood cell'); this.flow = Array.from({length: 190}, () => ({at: random(), a: random() * TAU, r: Math.sqrt(random()) * .90, spin: random() * TAU, tilt: random() * TAU}));
      this.lost = this.swarm(redcell(T, .030), red, SEEPED, 'Hồng cầu', 'Red blood cell'); this.leak = Array.from({length: SEEPED}, (_, i) => { const y = mix(-.50, .92, ((i * .618) % 1) ** 1.25); return {y, part: .14 + .72 * random(), when: .10 + .62 * clamp((y + .50) / 1.42) + .16 * random(), spin: random() * TAU, tilt: random() * TAU}; }); this.now = {ripped: 0, peeled: 0};
    }

    // ripped: chỗ rách mở tới đâu; peeled: máu đã tách thành mạch ra tới đâu; knotted: cục máu đông lớn tới đâu; freed: mẩu vỡ đã trôi tới đâu
    step(time, {ripped, peeled, knotted, freed}) {
      const {at, axis, q, u} = this, {r: R, gate, deep, flap: F} = RENT, into = y => deep * peeled * swollenAt(y), N = 72; u.uRipped.value = ripped; u.uPeeled.value = peeled; this.now = {ripped, peeled};
      // Máu không nén được: chỗ hẹp thì chảy nhanh và thưa
      const pass = [0]; for (let i = 1; i <= N; i += 1) { const y = mix(-1.7, 1.7, i / N); pass.push(pass[i - 1] + (2 * R - into(y)) * (1 - .55 * knotted * Math.exp(-(((y - gate - .16) / .20) ** 2)))); }
      const where = part => { const goal = part * pass[N]; let lo = 0, hi = N; while (hi - lo > 1) { const m = lo + hi >> 1; if (pass[m] < goal) lo = m; else hi = m; } return mix(-1.7, 1.7, (lo + clamp((goal - pass[lo]) / (pass[hi] - pass[lo] || 1))) / N); };
      this.flow.forEach((it, i) => { const s = (it.at + time * .085 * (1.25 - .55 * it.r * it.r)) % 1, y = where(s), d = into(y), plug = .20 * knotted * Math.exp(-(((y - gate - .16) / .20) ** 2)), half = R - (d + plug) / 2 - .036; at.set(-(d + plug) / 2 + Math.cos(it.a) * half * it.r, y, 0); at.z = -.015 - Math.abs(Math.sin(it.a)) * it.r * .94 * Math.sqrt(Math.max(0, (R - .04) ** 2 - at.x ** 2)); q.setFromAxisAngle(axis.set(Math.cos(it.spin), Math.sin(it.spin), .4).normalize(), it.tilt + time * .8); this.lay(this.reds, i, at, span(s, 0, .02) * span(1 - s, 0, .02)); });
      // Hồng cầu lọt qua chỗ rách, dồn vào giữa thành mạch rồi nằm yên
      this.leak.forEach((it, i) => { const k = span(peeled, it.when, it.when + .14), d = into(it.y), door = R - into(gate) - .05, x = R - d + F + it.part * d; at.set(mix(door, x, ease(k * 1.4)), mix(gate - .02, it.y, k), .030); q.setFromAxisAngle(axis.set(Math.cos(it.spin), Math.sin(it.spin), 0), Math.PI / 2 + (it.tilt - 3.1) * .16 + (1 - k) * 2); this.lay(this.lost, i, at, k > .01 ? span(k, 0, .15) * span(d, .03, .09) : 0); });
      const y = gate + .185, size = Math.max(1e-4, knotted); this.knob.visible = knotted > .01; this.knob.scale.setScalar(size * (1 - .12 * span(freed, .02, .12))); this.knob.position.set(R - into(y) - .085 * size, y, -.055); this.knob.rotation.z = .10;
      this.bits.forEach((bit, i) => { const go = clamp((freed - .06 * i) / .94), top = gate + .36 - .09 * i, to = mix(top, 1.95, go ** 1.35), d = into(to); bit.visible = freed > .01 && go < .999; bit.position.set(mix(R - into(top) - .10, -d / 2, span(go, 0, .3)) + (i ? .05 : -.02), to, .02); bit.rotation.set(go * 3.2, go * 2, go * 4 + i); });
      this.done();
    }

    name(ray) {
      const hit = super.name(ray); if (!hit || hit.pro !== 'Cut surface') return hit;
      const {x, y} = this.group.worldToLocal(hit.at.clone()), rim = Math.abs(x) - RENT.r, d = RENT.deep * this.now.peeled * swollenAt(y), off = x - RENT.r + d, bone = Math.min(Math.max(y - .76 - .05 * Math.sin(x * 3.1), -1.04 + .05 * Math.sin(x * 3.7 + 1) - y), rim - RENT.wall - .11);
      const [text, pro] = off > -.01 && d > .01 && x < RENT.r + RENT.flap ? (off < RENT.flap ? ['Vạt lớp lót bị tách ra', 'Intimal flap'] : ['Máu nằm trong thành mạch', 'Intramural haematoma']) : rim < RENT.wall ? ['Thành động mạch đốt sống', 'Vertebral artery wall'] : bone > 0 ? (y > 0 ? ['Đốt sống cổ 1 (đốt đội)', 'Atlas (C1)'] : ['Đốt sống cổ 2 (đốt trục)', 'Axis (C2)']) : rim < RENT.wall + .20 ? ['Đám rối tĩnh mạch quanh mạch', 'Vertebral venous plexus'] : ['Cơ và dây chằng cổ', 'Suboccipital muscle, ligament']; return {...hit, text, pro};
    }
  }

  // Túi phình ở chỗ động mạch não chia nhánh, bổ dọc, phóng to 25 lần (1 đơn vị là 4 mm). Thành động mạch não có lớp lót, lá đàn hồi trong, lớp cơ và lớp áo ngoài mỏng, không có lá đàn hồi ngoài.
  // Tới cổ túi thì lá đàn hồi và lớp cơ dứt; thành túi chỉ còn sợi collagen, chỗ sắp vỡ hầu như không còn tế bào (Frösen 2012). Quanh mạch là khoang dưới nhện đầy dịch, rồi mới tới vỏ não: máu tràn QUANH não.
  const BERRY = {at: [.05, .96], r: [.70, .76], back: .66, trunk: .33, arm: .26, wall: .085, thin: .040, dome: 114 * Math.PI / 180, hole: .125}, SPRAY = 300, COILS = 27;
  const BERRYWALL = `float bone_(vec2 p, vec2 a, vec2 b) { vec2 u = b - a, v = p - a; return length(v - u * clamp(dot(v, u) / dot(u, u), 0., 1.)); }
    float melt(float a, float b, float k) { float h = max(k - abs(a - b), 0.) / k; return min(a, b) - h * h * k * .25; }
    float pipe(vec2 p) { vec2 q = vec2(abs(p.x), p.y - .03 * p.x); return melt(melt(bone_(q, vec2(0., -.34), vec2(.95, -.02)) - ${BERRY.arm + .01}, bone_(q, vec2(.95, -.02), vec2(2.7, .06)) - ${BERRY.arm}, .1), bone_(p, vec2(0., -2.6), vec2(0., -.34)) - ${BERRY.trunk}, .16); }
    vec2 heart_() { return mix(vec2(.02, -.10), vec2(${BERRY.at}), uGrown); } vec2 wide_() { return mix(vec2(.10), vec2(${BERRY.r}), uGrown); }
    vec2 dome_() { return heart_() + wide_() * vec2(${Math.cos(BERRY.dome).toFixed(4)}, ${Math.sin(BERRY.dome).toFixed(4)}); }
    float pouch(vec2 p) { vec2 c = heart_(), r = wide_(); return melt(melt((length((p - c) / r) - 1.) * min(r.x, r.y), bone_(p, vec2(.01, -.20), mix(vec2(.02, -.12), c, .5)) - mix(.10, .37, uGrown), .24), distance(p, mix(c, dome_(), .84)) - .27 * uThin, .10); }
    float cave(vec2 p) { return melt(pipe(p), pouch(p), .18); }
    float sunk(vec2 p) { float a = pipe(p), b = pouch(p), r = mix(.31, ${BERRY.back} * uGrown + .02, smoothstep(.10, -.12, b - a)), d = clamp(-melt(a, b, .18), 0., r); return sqrt(max(0., d * (2. * r - d))); }\n`;
  // Cùng phép tính đó bằng JavaScript: để biết đang bấm vào đâu, và để máu tràn ra nằm đúng trong khoang
  const berryAt = (x, y, grown = 1, thin = 0) => {
    const melt = (a, b, k) => { const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * k * .25; }, line = (x, y, ax, ay, bx, by) => { const ux = bx - ax, uy = by - ay, t = clamp(((x - ax) * ux + (y - ay) * uy) / (ux * ux + uy * uy)); return Math.hypot(x - ax - ux * t, y - ay - uy * t); };
    const q = Math.abs(x), v = y - .03 * x, pipe = melt(melt(line(q, v, 0, -.34, .95, -.02) - BERRY.arm - .01, line(q, v, .95, -.02, 2.7, .06) - BERRY.arm, .1), line(x, y, 0, -2.6, 0, -.34) - BERRY.trunk, .16);
    const c = [mix(.02, BERRY.at[0], grown), mix(-.10, BERRY.at[1], grown)], r = [mix(.10, BERRY.r[0], grown), mix(.10, BERRY.r[1], grown)], top = [c[0] + r[0] * Math.cos(BERRY.dome), c[1] + r[1] * Math.sin(BERRY.dome)];
    const pouch = melt(melt((Math.hypot((x - c[0]) / r[0], (y - c[1]) / r[1]) - 1) * Math.min(...r), line(x, y, .01, -.20, mix(.02, c[0], .5), mix(-.12, c[1], .5)) - mix(.10, .37, grown), .24), Math.hypot(x - mix(c[0], top[0], .84), y - mix(c[1], top[1], .84)) - .27 * thin, .10);
    const part = ease(clamp((.10 - pouch + pipe) / .16)) * ease((y + .02) / .22); return {pipe, pouch, part, top, cave: melt(pipe, pouch, .18), wall: mix(BERRY.wall, BERRY.thin * (1 - .45 * thin), part)};
  };
  class Pouch extends Block {
    constructor(T) {
      super(T, 127); const {random} = this, one = value => ({value}), f = v => v.toFixed(4), look = {side: T.DoubleSide, emissive: '#43140f', emissiveIntensity: .28}; this.u = {uGrown: one(1), uThin: one(0), uBurst: one(0), uSpilt: one(0), uClot: one(0)}; this.now = {grown: 1, thinned: 0, burst: 0, spilt: 0};
      const WALLOF = `float a = pipe(p), b = pouch(p), s = melt(a, b, .18), part = smoothstep(.10, -.06, b - a) * smoothstep(-.02, .20, p.y), W = mix(${f(BERRY.wall)}, ${f(BERRY.thin)} * (1. - .45 * uThin), part), gap = distance(p, dome_());`;
      // Mặt trong của mạch và của túi, nửa ở sau mặt cắt
      this.add(new T.Mesh(sheet(T, 180, 160, (i, j) => [mix(-2.5, 2.5, i), mix(-1.95, 2.45, j), 0]), tinted(T, {roughness: .30, clearcoat: .8, ...look, both: BERRYWALL, help: HEARTWALL, bumps: '.0018 * grain(v_at * 30.)',
        move: `vec2 p = position.xy, n = vec2(cave(p + vec2(.006, 0.)) - cave(p - vec2(.006, 0.)), cave(p + vec2(0., .006)) - cave(p - vec2(0., .006))) / .012; float s = cave(p); if (s > 0. && s < .045) p -= n * s; v_at.xy = p;
          float z = sunk(p); vec2 tilt = vec2(sunk(p + vec2(.01, 0.)) - sunk(p - vec2(.01, 0.)), sunk(p + vec2(0., .01)) - sunk(p - vec2(0., .01))) / .02; if (s > -.012) tilt = -n * 5.;
          transformed = vec3(p, -z); vNormal = normalize(normalMatrix * normalize(vec3(tilt, 1.)));`}, {}, this.u, `vec2 p = v_at.xy; ${WALLOF} if (s > .002) discard;
        vec3 lining = mix(vec3(.93, .60, .52), vec3(.80, .38, .33), .5 + .5 * grain(vec3(p * vec2(7., 4.), 1.))), bag = mix(mix(vec3(.90, .62, .52), vec3(.70, .30, .28), .5 + .5 * grain(vec3(p * 5., 3.))), vec3(.95, .84, .62), .55 * smoothstep(.55, .80, fog(p * 4.6 + 2.)));
        bag = mix(bag, vec3(.46, .10, .13), .75 * uThin * smoothstep(.52, .10, gap)); bag = mix(bag, mix(vec3(.30, .015, .03), vec3(.46, .04, .05), fog(p * 9.)), uClot); diffuseColor.rgb = mix(mix(lining, bag, part), vec3(.10, .0, .01), smoothstep(${f(BERRY.hole)}, .06, gap) * uBurst);`)), 'Mặt trong lòng mạch', 'Endothelium').userData.gone = ({x, y}) => berryAt(x, y, this.now.grown, this.now.thinned).cave > 0;
      this.add(new T.Mesh(sheet(T, 60, 60, (i, j) => [mix(-2.5, 2.5, i), mix(-1.95, 2.45, j), 0]), tinted(T, {roughness: .60, clearcoat: .25, ...look, both: BERRYWALL, help: HEARTWALL, relief: '.004 * fog(v_at.xy * 34.)'}, {}, this.u, `vec2 p = v_at.xy; ${WALLOF}
        if (s < 0. || length((p - vec2(0., .25)) / vec2(2.46, 2.16)) > 1. - .03 * fog(p * 5.)) discard;
        // Khoang dưới nhện: dịch trong, những sợi mảnh như mạng nhện; phía trên là khe giữa hai bán cầu
        float out_ = s - W, far = distance(p, dome_()), cleft = max(abs(p.x + .10 + .09 * sin(p.y * 2.7)) - .10 - .05 * fog(vec2(p.y * 2., 3.)), 1.35 - p.y), e = melt(out_ - .27 - .14 * fog(p * 1.6 + 5.), cleft, .22);
        vec2 bent = p + .10 * (vec2(fog(p * 4.), fog(p * 4. + 9.)) - .5); float web = max(smoothstep(.040, .006, comb(bent * 4.3).x) * smoothstep(.35, .65, fog(p * 3.1 + 2.)), .8 * smoothstep(.030, .004, comb(bent * 8.7 + 3.).x) * smoothstep(.45, .75, fog(p * 4.3 + 6.))); vec3 fluid = mix(vec3(.030, .085, .12), vec3(.075, .175, .225), fog(p * 2.2)); fluid = mix(fluid, vec3(.55, .66, .68), .42 * web);
        float soak = smoothstep(.0, .30, uSpilt * 4.4 - far - .7 * smoothstep(.4, -.6, p.y) + .7 * (fog(p * 2.2) - .5)); vec3 gore = mix(vec3(.58, .030, .030), vec3(.22, .008, .015), smoothstep(.1, 1.2, far + .6 * (fog(p * 4.) - .5))); gore = mix(gore, gore * 1.45, .5 * smoothstep(.50, .80, fog(p * vec2(13., 7.) + 3.))); gore = mix(gore, vec3(.60, .30, .26), .30 * web); fluid = mix(fluid, gore, soak);
        // Vỏ não: màng nuôi, chất xám dày 2,5 mm, rồi chất trắng
        vec3 grey = mix(vec3(.80, .58, .52), vec3(.70, .46, .43), fog(p * vec2(12., 12.))), white = mix(vec3(.95, .88, .78), vec3(.88, .78, .69), fog(p * 6.)); vec3 brain = mix(grey, white, smoothstep(.40, .58, e + .10 * (fog(p * 3.) - .5)));
        brain = mix(vec3(.93, .74, .68), brain, smoothstep(.010, .030, e)); brain = mix(brain, vec3(.55, .09, .10), .55 * soak * smoothstep(.09, .0, e)); vec3 tone = mix(fluid, brain, smoothstep(-.004, .006, e));
        // Thành mạch
        float along = mix(p.x, p.y, smoothstep(-.35, -.60, p.y)), wave = .0024 * sin(along * 104.), k = s / W; vec3 coat = mix(vec3(.72, .26, .23), vec3(.88, .50, .43), fog(vec2(along * 28., s * 210.))); coat = mix(coat, mix(vec3(.96, .88, .80), vec3(.85, .72, .64), fog(vec2(along * 12., s * 120.))), smoothstep(.72, .80, k)); coat = mix(coat, vec3(.99, .86, .78), smoothstep(.17, .12, k)); coat = mix(coat, vec3(1., .94, .72), smoothstep(.0050, .0020, abs(s - .015 + wave)));
        vec3 frail = mix(vec3(.96, .86, .78), vec3(.84, .60, .54), fog(p * vec2(26., 26.))); frail = mix(frail, vec3(.93, .54, .48), .6 * uThin * smoothstep(.6, .15, gap)); coat = mix(coat, frail, smoothstep(.35, .75, part));
        tone = mix(tone, coat, smoothstep(.004, -.004, out_)); if (uBurst > 0. && gap < ${f(BERRY.hole)} * uBurst && out_ < .035) tone = mix(vec3(.66, .04, .035), vec3(.46, .015, .02), fog(p * 24.));
        diffuseColor.rgb = tone;`)), 'Mặt cắt', 'Cut surface').userData.gone = ({x, y}) => berryAt(x, y, this.now.grown, this.now.thinned).cave < 0;

      // Hồng cầu: ra hai nhánh, hoặc rẽ vào túi, quẩn một vòng rồi mới ra. Vẽ to hơn thật để thấy hướng máu chảy.
      const red = this.skin({color: '#cf2a20', emissive: '#4a0806', emissiveIntensity: .35}); this.lines = [[[-.08, -2.3], [-.09, -.8], [-.26, -.24], [-.95, -.05], [-2.4, .0]], [[.08, -2.3], [.09, -.8], [.26, -.22], [.95, .01], [2.4, .10]], [[.06, -2.3], [.09, -.75], [.20, .05], [.37, .46], [.50, .92], [.35, 1.36], [.03, 1.50], [-.28, 1.34], [-.42, .92], [-.30, .48], [-.22, .06], [-.62, -.12], [-1.2, -.05], [-2.4, .0]]].map(points => this.curve(points.map(([x, y]) => [x, y, 0])));
      this.reds = this.swarm(redcell(T, .040), red, 250, 'Hồng cầu', 'Red blood cell'); this.flow = Array.from({length: 250}, (_, i) => ({line: i < 80 ? 0 : i < 160 ? 1 : i < 220 ? 2 : 3, at: random(), a: random() * TAU, r: Math.sqrt(random()), spin: random() * TAU, tilt: random() * TAU, ring: .16 + .30 * random(), rank: random()}));
      // Máu phun qua chỗ vỡ rồi nằm lại trong khoang quanh não
      this.lost = this.swarm(redcell(T, .038), red, SPRAY, 'Máu tràn quanh não', 'Subarachnoid blood'); this.spray = []; const {top} = berryAt(0, 0, 1, 1);
      while (this.spray.length < SPRAY) { const x = mix(-1.9, 1.7, random()), y = mix(.15, 2.25, random()), {cave, wall} = berryAt(x, y, 1, 1), out = cave - wall, far = Math.hypot(x - top[0], y - top[1]); if (out > .05 && out < .27 && far < .5 + 1.5 * random() && Math.hypot(x / 2.46, (y - .25) / 2.16) < .92) this.spray.push({x, y, far, when: .02 + .30 * far + .22 * random(), spin: random() * TAU, tilt: random() * TAU, z: .02 + .03 * random()}); }
      // Cuộn kim loại: sợi bạch kim mảnh, cuốn theo thành túi trước rồi lấp dần vào giữa; ống thông rất nhỏ luồn từ dưới lên
      const wire = []; for (let i = 0; i <= COILS * 30; i += 1) { const s = i / (COILS * 30), a = s * COILS * TAU, turn = s * 43 + .6, lean = 1.1 + s * 31, R = mix(.93, .24, s ** 2.1), x = Math.cos(a), y = Math.sin(a) * Math.cos(lean), z = Math.sin(a) * Math.sin(lean), px = x * Math.cos(turn) - y * Math.sin(turn), py = x * Math.sin(turn) + y * Math.cos(turn), on = ease(s * 60);
        wire.push(new T.Vector3(mix(.05, BERRY.at[0] + BERRY.r[0] * R * px, on), mix(.34, BERRY.at[1] - .03 + 1.03 * BERRY.r[1] * R * py, on), -.05 - .82 * BERRY.back * Math.sqrt((R * z) ** 2 + .004) * on)); }
      const metal = more => this.skin({color: '#dfe4ea', metalness: .62, roughness: .24, clearcoat: .6, emissive: '#5b6470', emissiveIntensity: .30, ...more}); this.wire = this.add(new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(wire), COILS * 30, .0215, 6), metal()), 'Cuộn kim loại lấp túi', 'Platinum coil'); this.wound = this.wire.geometry.index.count;
      this.probe = this.add(new T.Group()); const hose = this.curve([[-.02, -2.9, -.10], [.0, -1.6, -.10], [.02, -.6, -.09], [.05, .32, -.06]]); this.hose = [new T.Mesh(new T.TubeGeometry(hose, 60, .062, 14), this.skin({color: '#efe6cf', roughness: .35, emissive: '#6b6250', emissiveIntensity: .25})), new T.Mesh(new T.TubeGeometry(this.curve([[.046, .235, -.0635], [.049, .30, -.061]]), 2, .067, 18), metal({color: '#8f98a3'}))]; for (const mesh of this.hose) { mesh.frustumCulled = false; this.probe.add(mesh); this.names.push([mesh, 'Ống thông rất nhỏ, luồn từ cổ tay hoặc bẹn', 'Microcatheter']); }
    }

    // grown: túi lớn tới đâu; thinned: thành mỏng tới đâu; burst: chỗ vỡ mở tới đâu; spilt: máu tràn tới đâu; probed: ống thông đã vào tới đâu; packed: cuộn kim loại lấp tới đâu
    step(time, {grown, thinned, burst, spilt, probed, packed}) {
      const {at, axis, q, u, lines} = this, full = span(grown, .86, 1), open = 1 - packed; Object.assign(this.now, {grown, thinned, burst, spilt}); u.uGrown.value = grown; u.uThin.value = thinned; u.uBurst.value = burst; u.uSpilt.value = spilt; u.uClot.value = .92 * span(packed, .45, 1);
      const slow = [[0, 0], [.14, .27], [.86, .74], [1, 1]], where = s => { let i = 1; while (s > slow[i][0]) i += 1; const [a, b] = [slow[i - 1], slow[i]]; return mix(a[1], b[1], (s - a[0]) / (b[0] - a[0])); };          // trong túi máu đi chậm hơn hẳn
      this.flow.forEach((it, i) => {
        let show = 1; if (it.line === 3) { const a = it.a - time * (.9 - .8 * it.ring) * (it.rank < .5 ? 1 : .8), still = it.rank < packed * 1.02; at.set(BERRY.at[0] - .02 + it.ring * Math.cos(still ? it.a : a), BERRY.at[1] + 1.12 * it.ring * Math.sin(still ? it.a : a), -.06 - .40 * it.r); show = full; }
        else { const loop = it.line === 2, s = (it.at + time * (loop ? .062 : .17) * (1.2 - .45 * it.r * it.r)) % 1, k = loop ? where(s) : s, wide = loop ? mix(.20, .085, span(k, .2, .32) * (1 - span(k, .72, .8))) : mix(.22, .17, span(k, .4, .6)); lines[it.line].getPointAt(k, at); lines[it.line].getTangentAt(k, axis); at.x += -axis.y * wide * it.r * Math.cos(it.a); at.y += axis.x * wide * it.r * Math.cos(it.a); at.z = -.04 - Math.abs(Math.sin(it.a)) * it.r * wide * 1.1; show = span(s, 0, .03) * span(1 - s, 0, .03) * (loop ? full * (it.rank < packed ? 0 : 1) : 1); }
        q.setFromAxisAngle(axis.set(Math.cos(it.spin), Math.sin(it.spin), .4).normalize(), it.tilt + (it.line === 3 && it.rank < packed ? 0 : time * .7)); this.lay(this.reds, i, at, show);
      });
      // Tia máu: thẳng qua chỗ vỡ, đập vào thành khoang rồi lan sang hai bên, đi vòng quanh túi
      const {top} = berryAt(0, 0, grown, thinned), [cx, cy] = BERRY.at, a0 = Math.atan2(top[1] - cy, top[0] - cx), r0 = Math.hypot(top[0] - cx, top[1] - cy);
      this.spray.forEach((it, i) => { const k = clamp((spilt - it.when * .8) / .20), a1 = Math.atan2(it.y - cy, it.x - cx), r1 = Math.hypot(it.x - cx, it.y - cy); let turn = a1 - a0; if (turn > Math.PI) turn -= TAU; if (turn < -Math.PI) turn += TAU; const go = 1 - (1 - k) ** 2, a = a0 + turn * go ** 1.6, r = k < .3 ? mix(r0 - .22, r0 + .20, k / .3) : mix(r0 + .20, r1, ease((k - .3) / .7)); at.set(cx + r * Math.cos(a), cy + r * Math.sin(a), it.z); q.setFromAxisAngle(axis.set(Math.cos(it.spin), Math.sin(it.spin), .3).normalize(), it.tilt + (1 - k) * 5); this.lay(this.lost, i, at, burst > .3 && k > .001 ? span(k, 0, .08) : 0); });
      this.wire.visible = packed > .004; this.wire.geometry.setDrawRange(0, Math.floor(this.wound * clamp(packed) / 36) * 36); this.probe.visible = probed > .01; this.probe.position.y = -2.5 * (1 - ease(probed)); this.done();
    }

    name(ray) {
      const hit = super.name(ray); if (!hit || !/^(Cut surface|Endothelium)$/.test(hit.pro)) return hit;
      const {x, y} = this.group.worldToLocal(hit.at.clone()), {part, cave, wall} = berryAt(x, y, this.now.grown, this.now.thinned), inBag = part > .5, out = cave - wall, cleft = Math.max(Math.abs(x + .10 + .09 * Math.sin(y * 2.7)) - .12, 1.35 - y);
      const [text, pro] = hit.pro === 'Endothelium' ? (inBag ? ['Lòng túi phình', 'Aneurysm sac'] : ['Lòng động mạch não', 'Arterial lumen']) : out < 0 ? (inBag ? ['Thành túi: không có lớp cơ, chỉ còn sợi collagen', 'Aneurysm wall, media absent'] : ['Thành động mạch não: có lớp cơ', 'Cerebral artery wall, tunica media']) : out < .34 || cleft < 0 ? (this.now.spilt > .3 ? ['Máu tràn quanh não', 'Subarachnoid blood'] : ['Khoang quanh não, đầy dịch trong', 'Subarachnoid space, CSF']) : ['Vỏ não', 'Cerebral cortex']; return {...hit, text, pro};
    }
  }

  // Tế bào não quanh một mao mạch, phóng to 2.000 lần (1 đơn vị là 50 µm). Mao mạch rộng 6,2 µm (Cassot 2006); sợi nhánh dày trung bình 0,8 µm, gốc dày hơn, năm sáu chùm quanh gốc và một
  // sợi lớn đi lên (Deitcher 2017). Hết máu: tín hiệu tắt, gai mất, sợi nhánh nổi hạt; máu về sớm thì mọc lại (Zhang 2005, Murphy 2008).
  // CORTEX: chỗ đứng, bán kính thân, và mức (0 đến 1) mà ở đó tế bào ấy chết. WATER: đường mao mạch.
  const CORTEX = [{at: [-.40, -.08, .05], r: .200, doom: .50}, {at: [.88, .26, -.20], r: .185, doom: .95}, {at: [-1.34, .66, -.80], r: .19, doom: .75}, {at: [.36, -1.00, -.60], r: .185, doom: .22}, {at: [.22, 1.12, -1.0], r: .18, doom: .85}];
  const WATER = [[-2.2, -.86, .10], [-1.45, -.70, .22], [-.86, -.62, .30], [-.36, -.52, .34], [.10, -.36, .30], [.46, -.12, .24], [.80, -.12, .18], [1.25, .12, .16], [1.75, .52, .05], [2.3, .70, -.1]], CAPILLARY = .062;
  class Neurons extends Block {
    constructor(T, time) {
      super(T, 41); const {random} = this, one = value => ({value}), V3 = (...p) => new T.Vector3(...p), wild = k => V3(random() - .5, random() - .5, random() - .5).multiplyScalar(k), course = points => new T.CatmullRomCurve3(points), thorns = [], spots = [], ups = [], cells = [], faces = []; this.u = {uTime: time, uMute: one(0), uBead: one(0), uGone: one(0)};
      // Một sợi: ống có bề dày đổi theo chiều dài. cells ghi cho mỗi đỉnh: đường tín hiệu đã đi (âm là đang vào thân), bề dày, mức chết, loại (0 sợi, 1 thân, 2 gai)
      const limb = (line, n, m, radius, way, doom) => {
        const at = Array.from({length: n + 1}, (_, i) => line.getPoint(i / n)), along = V3(), side = wild(1), over = V3(), first = spots.length / 3;
        for (let i = 0; i <= n; i += 1) {
          along.subVectors(at[Math.min(i + 1, n)], at[Math.max(i - 1, 0)]).normalize(); side.addScaledVector(along, -side.dot(along)).normalize(); over.crossVectors(along, side); const r = radius(i / n), far = way(i / n), o = at[i];
          for (let j = 0; j < m; j += 1) { const c = Math.cos(j / m * TAU), d = Math.sin(j / m * TAU), x = side.x * c + over.x * d, y = side.y * c + over.y * d, z = side.z * c + over.z * d, k = first + i * m + j, q = first + i * m + (j + 1) % m; spots.push(o.x + x * r, o.y + y * r, o.z + z * r); ups.push(x, y, z); cells.push(far, r, doom, 0); if (i < n) faces.push(k, q, k + m, q, q + m, k + m); }
        }
      };
      const spines = (line, count, radius, way, doom) => { for (let i = 0; i < count; i += 1) { const t = (i + random()) / count, d = line.getTangent(t).cross(wild(1)).normalize(), size = .0105 + .005 * random(); thorns.push([line.getPoint(t).addScaledVector(d, radius(t) + size * .85), size, [way(t), size, doom, 2]]); } };
      // Một nhánh mọc ra, uốn nhẹ, rồi chẻ đôi
      const grow = (it, from, dir, r, long, depth, start, root = false) => {
        const d = dir.clone(), points = [from.clone()]; for (let k = 0; k < 5; k += 1) points.push(points[k].clone().addScaledVector(d.add(wild(.42)).normalize(), long / 5));
        const line = course(points), end = depth ? r * .66 : r * .40, flare = root ? 1.9 : 0, radius = t => (mix(r, end, t) + r * flare * Math.exp(-((t * long * 6.2) ** 2))) * (depth ? 1 : Math.sqrt(1 - t ** 10)), way = t => -(start + t * long); limb(line, Math.round(10 + long * (it.near ? 34 : 22)), it.near ? 7 : 6, radius, way, it.doom);
        if (it.near && r < .040) spines(line, Math.round(long * 17), radius, way, it.doom);
        if (depth) for (const turn of [-1, 1]) grow(it, points[5], d.clone().applyAxisAngle(wild(1).cross(d).normalize(), turn * (.30 + .34 * random())), end, long * (1.05 + .5 * random()), depth - 1, start + long);
      };
      CORTEX.forEach(({at, r, doom}, who) => {
        const it = {doom, near: who < 2}, home = V3(...at), up = V3(.10 - .20 * random(), 1, .06 - .12 * random()).normalize(), axon = V3(.12 - .24 * random(), -1, -.10).normalize();
        const roots = [[up, .048, .62, 2], ...Array.from({length: 5}, (_, k) => { const a = (k + .35 * random()) / 5 * TAU * .80 + .62 * TAU, tip = (random() - .5) * 1.1; return [V3(Math.cos(a), Math.sin(a), tip).normalize(), .025 + .007 * random(), .40 + .22 * random(), who < 2 ? 2 : 1]; })];
        const body = new T.SphereGeometry(1, 40, 28), p = body.getAttribute('position'), u = V3(), first = spots.length / 3; for (let i = 0; i < p.count; i += 1) { u.fromBufferAttribute(p, i); const turn = u.dot(axon); let k = .86 + .05 * noise(u.x * 2 + who * 5, u.y * 2, u.z * 2); for (const [d, wide] of [...roots, [axon, .03]]) k += (.06 + 5.6 * wide) * Math.exp(9 * (u.dot(d) - 1)); u.multiplyScalar(r * k); u.x *= 1 - .16 * u.y / r; p.setXYZ(i, u.x + home.x, u.y + home.y, u.z + home.z); cells.push(-r * k * (1 - 2 * span(turn, .72, .98)), r, doom, 1); }
        body.computeVertexNormals(); for (const x of p.array) spots.push(x); for (const x of body.getAttribute('normal').array) ups.push(x); for (const k of body.index.array) faces.push(k + first);
        for (const [d, wide, long, depth] of roots) grow(it, home.clone().addScaledVector(d, r * .34), d, wide, long + r * .38, depth, r * .34, true);
        limb(course([0, .5, 1, 1.5, 2.1].map((s, k) => home.clone().addScaledVector(axon, r * .8 + s).add(k ? wild(.16) : V3()))), 40, 7, t => .013 + .020 * Math.exp(-t * 16), t => r + t * 2.1, doom);
      });
      // Sợi của những tế bào ở xa đi ngang qua, có cúc nhỏ để nối với gai
      for (let i = 0; i < 34; i += 1) { const a = random() * Math.PI, d = V3(Math.cos(a), Math.sin(a), (random() - .5) * .5).normalize(), mid = V3((random() - .5) * 3, (random() - .5) * 2.6, -.15 - random() * 1.1), knots = 5 + Math.floor(random() * 5), long = 3.4; limb(course([-2, -1, 0, 1, 2].map(k => mid.clone().addScaledVector(d, k * long / 4).add(wild(.35)))), 52, 5, t => .0060 + .0100 * Math.max(0, Math.sin(t * knots * TAU)) ** 9, t => t * long, .15 + .8 * random()); }
      const web = new T.BufferGeometry(); for (const [name, list, size] of [['position', spots, 3], ['normal', ups, 3], ['cell', cells, 4]]) web.setAttribute(name, new T.BufferAttribute(Float32Array.from(list), size)); web.setIndex(faces);
      // Tô màu chung cho sợi và gai: vàng là tín hiệu đang chạy, tím là đã im lặng, đen là đã chết
      const paint = `float dead = smoothstep(v_cell.z - .10, v_cell.z + .03, uGone), rim = pow(1. - abs(dot(normalize(vViewPosition), normalize(vNormal))), 2.), run = fract(v_cell.x * 1.1 - uTime * .9 + v_cell.z * 7.), deep = mix(.30, 1., smoothstep(-1.25, -.05, v_at.z));
          float spark = (1. - uMute) * (1. - dead) * smoothstep(.19, 0., abs(run - .5)) * deep; vec3 tone = mix(vec3(.62, .40, .33), vec3(.98, .80, .68), rim + .14 * grain(v_at * 26.));
          tone = mix(tone * (1. - .75 * spark), mix(vec3(.33, .27, .58), vec3(.74, .68, .94), rim + .12 * grain(v_at * 26.)), uMute * .94); diffuseColor.rgb = mix(tone, mix(vec3(.040, .032, .045), vec3(.25, .21, .24), rim), dead) * deep;`, look = {roughness: .44, clearcoat: .5, after: 'gl_FragColor.rgb += vec3(1.7, .66, .03) * spark;'}, fate = 'float dead = smoothstep(cell.z - .10, cell.z + .03, uGone), knot = max(uBead, dead);';
      this.add(new T.Mesh(web, tinted(T, {...look, move: `${fate} float thin = smoothstep(.050, .016, cell.y);
        if (cell.w < .5) transformed += normal * cell.y * knot * (mix(.30, 1.45, thin) * pow(.5 + .5 * sin(cell.x * 41. + cell.z * 40.), 2.) - mix(.08, .42, thin));
        else transformed += normal * cell.y * (.13 * uBead * (1. - dead) - .08 * dead + .11 * dead * grain(position * 21.)); v_at = transformed;`}, {cell: 4}, this.u, paint)), 'Tế bào não (nơ-ron)', 'Pyramidal neuron');
      const thorn = new T.SphereGeometry(1, 6, 4), spikes = this.add(new T.InstancedMesh(thorn, tinted(T, {...look, move: `${fate} transformed *= 1. - .98 * knot; v_at = (instanceMatrix * vec4(transformed, 1.)).xyz;`}, {cell: 4}, this.u, paint), thorns.length), 'Gai: chỗ nhận tín hiệu', 'Dendritic spine'); thorns.forEach(([at, size], i) => this.lay(spikes, i, at, size)); thorn.setAttribute('cell', new spikes.instanceMatrix.constructor(Float32Array.from(thorns.flatMap(([, , tag]) => tag)), 4));
      // Mao mạch, hồng cầu đi hàng một
      const line = this.curve(WATER); this.line = line; this.pipe = this.add(new T.Mesh(new T.TubeGeometry(line, 130, CAPILLARY, 16), this.skin({color: '#f3a596', roughness: .2, clearcoat: 1, transparent: true, opacity: .42, side: T.DoubleSide, depthWrite: false})), 'Mao mạch nuôi não', 'Cortical capillary');
      const knobs = this.swarm(new T.SphereGeometry(.058, 16, 12).scale(1.5, .42, .8), this.skin({color: '#8a5f96'}), 4, 'Nhân tế bào lót mạch', 'Endothelial nucleus'); [.19, .43, .60, .84].forEach((t, i) => { const d = line.getTangentAt(t), side = V3(0, i % 2 ? 1 : -1, .35).addScaledVector(d, -d.y * (i % 2 ? 1 : -1) - .35 * d.z).normalize(); this.q.setFromRotationMatrix(this.m.makeBasis(d, side, d.clone().cross(side))); this.lay(knobs, i, line.getPointAt(t).addScaledVector(side, CAPILLARY * .92), 1); });
      this.reds = this.swarm(redcell(T, .053), this.skin({color: '#d2281f', emissive: '#4a0806', emissiveIntensity: .35}), 30, 'Hồng cầu', 'Red blood cell'); this.flow = Array.from({length: 30}, (_, i) => ({t: (i + .45 * random()) / 30, tilt: .15 + .5 * random(), spin: random() * TAU})); this.fresh = [new T.Color('#d2281f'), new T.Color('#6d1c2c')];
      // Oxy từ máu thấm ra, đi tới tế bào gần nhất
      this.air = this.swarm(new T.SphereGeometry(.0105, 10, 8), this.skin({color: '#8fdcff', emissive: '#2f9fe0', emissiveIntensity: .7}), 110, 'Oxy từ máu', 'Oxygen'); this.breath = Array.from({length: 110}, () => { const from = line.getPointAt(.12 + .76 * random()), goal = CORTEX.slice(0, 2).map(({at, r}) => V3(...at).add(wild(r * 3.4))).sort((a, b) => a.distanceTo(from) - b.distanceTo(from))[0], d = goal.sub(from), far = d.length(); d.normalize(); return {from: from.addScaledVector(d, CAPILLARY), d, far: Math.min(far - CAPILLARY - .1, .42 + .2 * random()), late: random(), big: .8 + .6 * random()}; });
    }

    // dry: máu đã ngừng tới; ran: máu đã chảy được bao nhiêu giây; mute: tín hiệu đã tắt; bead: sợi nhánh đã nổi hạt; gone: phần tế bào đã chết
    step(time, {dry, ran, mute, bead, gone}) {
      const {at, axis, q, up, line} = this; Object.entries({uMute: mute, uBead: bead, uGone: gone}).forEach(([k, v]) => { this.u[k].value = v; }); this.reds.material.color.lerpColors(...this.fresh, dry);
      this.flow.forEach((it, i) => { const t = (it.t + ran * .062) % 1; line.getPointAt(t, at); q.setFromUnitVectors(up, axis.copy(line.getTangentAt(t)).add(this.to.set(Math.cos(it.spin), Math.sin(it.spin), 0).multiplyScalar(it.tilt)).normalize()); this.lay(this.reds, i, at, 1); });
      q.identity(); this.breath.forEach((it, i) => { const u = (time * .42 + it.late) % 1; at.copy(it.from).addScaledVector(it.d, it.far * ease(u)); this.lay(this.air, i, at, it.big * (1 - dry) * span(u, 0, .12) * (1 - span(u, .72, 1))); });
      this.done();
    }
  }

  // Mặt tế bào gan nhìn ra máu, phóng to 100.000 lần (1 đơn vị là 1 µm), cắt dọc ở z = 0 để thấy bên trong. Hạt mỡ xấu là đĩa tròn dẹt 22 × 12 nm (van Antwerpen 1994), vẽ đúng cỡ.
  // Theo Goldstein và Brown 2015: thụ thể tụ lại ở các hố; bắt được mỡ thì hố lõm sâu, đóng lại thành túi, chìm vào trong; mỡ bị tiêu đi, thụ thể trở lên mặt tế bào bắt tiếp.
  // PITS: chỗ đặt hố (năm hố đầu nằm ngay mặt cắt) và thứ tự: ít thụ thể thì chỉ còn những hố có số nhỏ.
  const PITS = [[-.185, 0, 1], [-.092, 0, 8], [0, 0, 0], [.095, 0, 6], [.188, 0, 11], [-.14, -.115, 5], [-.045, -.105, 10], [.05, -.12, 3], [.145, -.11, 7], [-.195, -.225, 12], [-.09, -.21, 2], [.01, -.23, 9], [.11, -.215, 13], [.205, -.225, 4]];
  const CUTS5 = 5, LDL = [.011, .006], FREE = 170, SLAB = [.62, .36, .40], GUT = [[-.035, -.160, .056]];
  class Hepatocyte {
    constructor(T) {
      const random = lots(23), skin = more => new T.MeshPhysicalMaterial({roughness: .42, clearcoat: .5, clearcoatRoughness: .3, ...more}), [X, Z, Y] = SLAB, high = (x, z) => .010 * Math.sin(x * 11 + 1) * Math.cos(z * 9) + .005 * Math.sin(x * 23 + z * 17);
      this.T = T; this.high = high; this.group = new T.Group(); this.names = []; this.u = {uPits: {value: PITS.map(([x, z]) => new T.Vector4(x, z, 0, 0))}, uSacks: {value: [...PITS.slice(0, CUTS5).map(() => new T.Vector4()), ...GUT.map(([x, y, r]) => new T.Vector4(x, y, r, 0))]}};
      const add = (mesh, text, pro) => { mesh.frustumCulled = false; this.group.add(mesh); if (text) this.names.push([mesh, text, pro]); return mesh; };
      const swarm = (geometry, material, count, text, pro) => { const mesh = add(new T.InstancedMesh(geometry, material, count), text, pro); mesh.instanceMatrix.setUsage(T.DynamicDrawUsage); return mesh; };
      // Hố lõm xuống: hạ đỉnh lưới và nghiêng pháp tuyến theo
      const sink = (from, to) => `float down = 0.; vec2 lean = vec2(0.); for (int i = ${from}; i < ${to}; i++) { vec2 away = position.xz - uPits[i].xy; float r = length(away) + 1e-5, t = clamp((r - .018) / .030, 0., 1.); down += uPits[i].z * (1. - t * t * (3. - 2. * t)); lean -= uPits[i].z * 6. * t * (1. - t) / .030 * away / r; }`;
      const flesh = `mix(vec3(.58, .23, .17), vec3(.76, .38, .29), .5 + .5 * grain(v_at * 34.))`;
      add(new T.Mesh(sheet(T, 200, 72, (i, j) => { const x = mix(-X, X, i), z = mix(0, -Z, j); return [x, high(x, z), z]; }), tinted(T, {roughness: .44, clearcoat: .5, side: T.DoubleSide, bumps: '.0011 * grain(v_at * 150.)',
        move: `${sink(0, PITS.length)} transformed.y -= down; v_at = transformed; vNormal = normalize(normalMatrix * (normal / normal.y + vec3(lean.x, 0., lean.y)));`}, {}, this.u, `diffuseColor.rgb = mix(${flesh}, vec3(.36, .11, .15), smoothstep(-.014, -.07, v_at.y) * .7);`)), 'Mặt tế bào gan', 'Hepatocyte, sinusoidal membrane');
      const hair = [[-.285, -.13, .15], [-.05, -.325, .13], [.285, -.15, .16], [.175, -.335, .11], [-.17, -.335, .10], [.42, -.24, .19], [-.42, -.25, .17], [.55, -.10, .15], [-.54, -.11, .18]];
      add(new T.Mesh(joined(T, hair.map(([x, z, tall], i) => new T.LatheGeometry([[.075, -.012], [.056, .006], [.047, .03], [.044, tall * .6], [.043, tall - .044], ...[15, 35, 55, 75, 90].map(a => [.043 * Math.cos(a * TAU / 360), tall - .044 + .043 * Math.sin(a * TAU / 360)])].map(p => new T.Vector2(Math.max(p[0], 1e-4), p[1])), 20).rotateZ(.16 * Math.sin(i * 2.1)).rotateX(.13 * Math.cos(i * 1.7)).translate(x, high(x, z), z))),
        tinted(T, {roughness: .44, clearcoat: .5, side: T.DoubleSide, bumps: '.0011 * grain(v_at * 150.)'}, {}, {}, `diffuseColor.rgb = ${flesh};`)), 'Lông nhỏ trên mặt tế bào', 'Microvillus');
      // Mặt cắt: màng hai lớp, áo gai dưới đáy hố, lưới nội chất có hạt; chỗ có túi thì khoét ra để thấy lòng túi
      const face = tinted(T, {roughness: .6, clearcoat: .2, side: T.DoubleSide, move: `${sink(0, CUTS5)} transformed.y -= down * smoothstep(.14, 0., deep) * step(-.001, position.z); v_at = transformed;`}, {deep: 1}, this.u, `for (int i = 0; i < ${CUTS5 + GUT.length}; i++) if (v_at.z > -.001 && distance(v_at.xy, uSacks[i].xy) < uSacks[i].z) discard;
        float x = v_at.x + v_at.z, bend = v_at.y + .013 * sin(x * 21.) + .006 * sin(x * 47. + 2.), row = bend / .042, off = fract(row) - .5, here = smoothstep(-.35, .10, grain(vec3(x * 8., v_at.y * 11., 3.))) * smoothstep(.040, .062, v_deep);
        vec3 tone = mix(vec3(.84, .58, .48), vec3(.74, .47, .39), .5 + .5 * grain(vec3(v_at.xy * 55., x * 30.)));
        tone = mix(tone, vec3(.55, .26, .31), here * smoothstep(.215, .175, abs(off))); tone = mix(tone, vec3(.92, .72, .62), here * smoothstep(.120, .085, abs(off)));
        vec2 bead = vec2((fract(x / .021 + floor(row) * .37 + step(0., off) * .5) - .5) * .021, (abs(off) - .275) * .042); tone = mix(tone, vec3(.25, .09, .19), here * smoothstep(.0066, .0048, length(bead)));
        float coat = 0.; for (int i = 0; i < ${CUTS5}; i++) coat = max(coat, step(abs(v_at.x - uPits[i].x), .044) * smoothstep(.004, .010, uPits[i].z)); coat *= step(-.001, v_at.z);
        tone = mix(tone, vec3(.34, .20, .46), coat * smoothstep(.0205, .0185, v_deep) * smoothstep(.0085, .0095, v_deep) * smoothstep(-.35, .05, sin(v_at.x * 560.)));
        tone = mix(tone, vec3(.40, .11, .10), smoothstep(.0098, .0086, v_deep)); tone = mix(tone, vec3(.95, .70, .58), smoothstep(.0019, .0009, abs(v_deep - .0045))); diffuseColor.rgb = tone;`);
      const inner = (wide, spot) => new T.Mesh(sheet(T, wide, 30, (i, j) => { const [x, z] = spot(i), d = Y * j * j; return [x, high(x, z) - d, z]; }, 'deep', (i, j) => Y * j * j), face), INSIDE = ['Bên trong tế bào gan', 'Hepatocyte cytoplasm with rough ER'];
      add(inner(300, i => [mix(-X, X, i), 0]), ...INSIDE); add(inner(40, i => [X, mix(0, -Z, i)]), ...INSIDE); add(inner(40, i => [-X, mix(-Z, 0, i)]), ...INSIDE);
      // Túi mở về phía người xem: nửa quả cầu có thành dày
      const arc = (r, from, to) => Array.from({length: 13}, (_, i) => { const a = mix(from, to, i / 12); return new T.Vector2(Math.max(r * Math.sin(a), 1e-4), -r * Math.cos(a)); }), bowl = () => new T.LatheGeometry([...arc(1, 0, TAU / 4), ...arc(.84, TAU / 4, 0)], 30).rotateX(TAU / 4);
      this.sacks = swarm(bowl(), skin({color: '#c8705a', side: T.DoubleSide}), CUTS5, 'Túi mang mỡ vào trong tế bào', 'Endocytic vesicle');
      add(new T.Mesh(joined(T, GUT.map(([x, y, r]) => bowl().scale(r, r, r).translate(x, y, 0))), skin({color: '#8a62b0', emissive: '#2a1440', emissiveIntensity: .5, side: T.DoubleSide})), 'Túi tiêu mỡ của tế bào', 'Lysosome');
      // Thụ thể LDL: cuống, một khối tròn, rồi bảy hạt cong như bàn tay
      const ball = (x, y, r) => new T.SphereGeometry(r, 9, 7).translate(x, y, 0), hand = joined(T, [new T.TubeGeometry(new T.CatmullRomCurve3([[0, -.003], [.0004, .004], [0, .010]].map(([x, y]) => new T.Vector3(x, y, 0))), 6, .0016, 7), ball(0, .0125, .0036), ...Array.from({length: 7}, (_, i) => { const a = 2.75 - i * .36; return ball(.0135 + .0135 * Math.cos(a), .0135 + .0135 * Math.sin(a), .0025); })]);
      this.hands = swarm(hand, skin({color: '#2f8fe0', emissive: '#0a3a78', emissiveIntensity: .35}), PITS.length * 3, 'Tay bắt mỡ xấu (thụ thể LDL)', 'LDL receptor');
      const fat = tinted(T, {roughness: .32, clearcoat: .6, emissive: '#a86a00', emissiveIntensity: .28}, {}, {}, `diffuseColor.rgb = mix(vec3(1., .80, .22), vec3(.86, .45, .10), smoothstep(.0019, .0012, abs(v_at.y + .0014 * sin(atan(v_at.x, v_at.z) * 4.))));`);          // dải quấn quanh mép đĩa: apoB
      this.fats = swarm(new T.SphereGeometry(LDL[0], 18, 12).scale(1, LDL[1] / LDL[0], 1), fat, FREE + PITS.length * 3, 'Hạt mỡ xấu', 'LDL particle'); this.bits = swarm(new T.SphereGeometry(.0042, 8, 6), skin({color: '#ffd35c', emissive: '#a86a00', emissiveIntensity: .4}), 24, 'Mỡ được tế bào dùng', 'Released cholesterol');
      this.free = Array.from({length: FREE}, () => ({x: random(), y: .050 + .22 * random() ** 1.2, z: mix(-.33, .06, random()), late: random() * TAU, pace: .7 + random() * .6, axis: new T.Vector3(random() - .5, random() - .5, random() - .5).normalize()}));
      this.sites = PITS.map(([x, z, rank], i) => ({x, z, rank, front: i < CUTS5, late: (rank * .382 + (i < CUTS5 ? .1 : .45)) % 1, turn: i < CUTS5 ? 0 : random() * TAU, home: GUT[0]})); this.crumbs = Array.from({length: 24}, (_, i) => ({home: GUT[0], a: random() * TAU, late: random(), far: .05 + .05 * random()}));
      Object.assign(this, {at: new T.Vector3(), to: new T.Vector3(), size: new T.Vector3(), m: new T.Matrix4(), q: new T.Quaternion(), up: new T.Vector3(0, 1, 0)});
    }

    // Chỗ hố thứ i, để đặt nhãn; up: cao hơn mặt tế bào bao nhiêu
    pit(i, up = .02) { const [x, z] = PITS[i]; return new this.T.Vector3(x, this.high(x, z) + up, z); }
    // grip: bao nhiêu phần số hố còn thụ thể; load: mỡ xấu trong máu, 1 là lúc cao nhất
    step(time, {grip, load}) {
      const {at, to, q, size, m, up} = this, lay = (mesh, i, s) => mesh.setMatrixAt(i, m.compose(at, q, size.setScalar(s > 1e-3 ? s : 1e-5))), {uPits, uSacks} = this.u; q.identity();
      this.free.forEach((it, i) => { q.setFromAxisAngle(it.axis, it.late + time * .7 * it.pace); at.set(((it.x + time * .035 * it.pace) % 1) * 1.24 - .62, it.y + .007 * Math.sin(time * 1.3 * it.pace + it.late), it.z + .006 * Math.cos(time * 1.1 + it.late)); lay(this.fats, i, clamp(load * FREE - i)); });
      let busy = 0;
      this.sites.forEach((it, i) => {
        const on = ease(clamp(grip * PITS.length - it.rank)), u = (time / 6 + it.late) % 1, deep = span(u, .46, .58), shut = span(u, .58, .63), back = span(u, .74, .88), floor = this.high(it.x, it.z), dent = on * (mix(.012, .080, deep) * (1 - shut) + .012 * back), low = r => { const t = clamp((r - .018) / .030); return dent * (1 - t * t * (3 - 2 * t)); };
        uPits.value[i].z = dent; const ride = ease((u - .62) / .20), cx = mix(it.x, it.home[0], ride), cy = mix(floor - .056, it.home[1], ride), wide = it.front ? on * .041 * span(u, .57, .62) * (1 - span(u, .80, .87)) : 0; if (it.front) { uSacks.value[i].set(cx, cy, wide, 0); q.identity(); at.set(cx, cy, 0); lay(this.sacks, i, wide); busy = Math.max(busy, on * span(u, .84, .90) * (1 - span(u, .96, 1))); }
        for (let k = 0; k < 3; k += 1) {
          const a = it.front ? [0, -TAU / 4, -TAU / 2][k] : it.turn + k * TAU / 3, cos = Math.cos(a), sin = Math.sin(a), come = .10 + .11 * k, near = u < .605 ? 1 : 0;
          at.set(it.x + .030 * cos, floor - low(.030) - (near ? 0 : .022 * (1 - back)), it.z + .030 * sin); q.setFromAxisAngle(up, Math.PI - a); lay(this.hands, i * 3 + k, on * (u < .7 ? 1 - shut : back));
          at.set(it.x - .15 - .03 * k, .13 + .035 * k, it.z + .05).lerp(to.set(it.x + .0145 * cos, floor + .0165 - low(.0145), it.z + .0145 * sin), ease((u - come + .09) / .14)); if (it.front && u > .59) at.lerp(to.set(cx + .016 * cos, cy + (k === 1 ? .013 : -.006), -.012 + .008 * sin), span(u, .59, .63));
          q.setFromAxisAngle(this.free[i * 3 + k].axis, a + 2 * (1 - span(u, come - .09, come + .05))); lay(this.fats, FREE + i * 3 + k, on * span(u, come - .09, come - .04) * (it.front ? 1 - span(u, .85, .93) : 1 - span(u, .57, .61)));
        }
      });
      q.identity(); this.crumbs.forEach((it, i) => { const t = (time * .32 + it.late) % 1; at.set(it.home[0] + Math.cos(it.a) * it.far * (.4 + t), it.home[1] + Math.sin(it.a) * it.far * (.4 + t), .004); lay(this.bits, i, busy * span(t, 0, .2) * (1 - span(t, .6, 1))); });
      for (const mesh of [this.fats, this.hands, this.sacks, this.bits]) mesh.instanceMatrix.needsUpdate = true;
    }
    name(ray) { return named(this.names, ray); }
  }

  // Cục máu đông: khối sần đỏ sẫm, có vệt sợi huyết nhạt màu.
  function clot(T, radius, seed, stretch = 1) {
    const g = new T.SphereGeometry(1, 56, 40), p = g.attributes.position, colors = new Float32Array(p.count * 3), dark = new T.Color('#5b0b0f'), red = new T.Color('#a3201f'), pale = new T.Color('#e6b9a2'), c = new T.Color();
    for (let i = 0; i < p.count; i += 1) {
      const x = p.getX(i), y = p.getY(i), z = p.getZ(i), n = rough(x * 2.4 + seed, y * 2.4, z * 2.4), r = radius * (1 + n * .42);
      p.setXYZ(i, x * r, y * r * stretch, z * r);
      c.copy(dark).lerp(red, clamp(.5 + n));
      if (Math.abs(noise(x * 7 + seed, y * 7, z * 7)) < .07) c.lerp(pale, .6);
      c.toArray(colors, i * 3);
    }
    g.setAttribute('color', new T.BufferAttribute(colors, 3));
    g.computeVertexNormals();
    return new T.Mesh(g, new T.MeshPhysicalMaterial({vertexColors: true, roughness: .45, clearcoat: .55, clearcoatRoughness: .35, transparent: true}));
  }

  // Giường ngủ, và bàn cùng vòng quay của máy chụp cắt lớp. Đặt theo trục của người: họ nằm ngửa, lưng về phía -z, đầu về phía +y; máy quay xoay 90 độ (state.roll) là thấy
  // người đang nằm. 1 đơn vị là 100 mm. Không có bóng đổ thật, nên chỗ người tì xuống thì tô tối dần. Vòng máy hở về phía người xem, nếu không nó che mất đầu.
  const BACK = -1.36, puff = (v, k) => 1 - clamp(Math.abs(v)) ** k, SHORE = -2.02;          // lưng ở đâu; mép trên của chăn ở đâu
  class Bed extends Block {
    constructor(T, {uCloud, uBreath}) {
      super(T, 57); const one = value => ({value}); this.u = {uCloud, uBreath, uWard: one(0), uBeam: one(0)}; this.fading = [];
      const cloth = (paint, more = {}) => { const it = tinted(T, {color: '#ffffff', roughness: .94, clearcoat: 0, side: T.DoubleSide, transparent: true, relief: 'mist(v_at.xy * vec2(.30, .17)) * .030', ...more}, {}, this.u, paint); this.fading.push(it); return it; };
      const lay = (mesh, text, pro) => { mesh.renderOrder = -6; return this.add(mesh, text, pro); };
      // Mép tròn rồi rủ xuống: s chạy từ mép này qua mặt trên tới mép kia
      const brim = (s, half, round, drop) => { const a = Math.abs(s) * (half + round + drop), side = Math.sign(s); if (a < half) return [side * a, 0]; const turn = Math.min(1, (a - half) / round); return [side * (half + round * .64 * Math.sin(turn * Math.PI / 2)), -round * .64 * (1 - Math.cos(turn * Math.PI / 2)) - Math.max(0, a - half - round)]; };
      const top = (half, from, to) => (i, j) => { const [x, z] = brim(i * 2 - 1, half, .34, 2.6); return [x, mix(from, to, j), BACK + z]; };
      this.mattress = lay(new T.Mesh(sheet(T, 70, 40, top(4.6, -13, 4.1)), cloth(`float under = smoothstep(3.5, 1.7, abs(v_at.x)) * smoothstep(-1.0, -1.9, v_at.y); diffuseColor.rgb = vec3(.80, .85, .88) * (1. - .62 * under) * mix(.62, 1., smoothstep(-2.6, -1.4, v_at.z));`)), 'Nệm', 'Mattress');
      this.table = lay(new T.Mesh(sheet(T, 60, 30, (i, j) => { const [x, z] = brim(i * 2 - 1, 2.02, .30, .30); return [x, mix(-13, 1.75, j), BACK + z]; }), cloth(`float under = smoothstep(2.6, 1.2, abs(v_at.x)); diffuseColor.rgb = mix(vec3(.26, .33, .37), vec3(.15, .20, .23), under);`, {roughness: .5, clearcoat: .3, relief: ''})), 'Bàn máy chụp', 'Scanner table');
      // Giá đỡ đầu: một máng cong ôm gáy
      this.cradle = lay(new T.Mesh(sheet(T, 44, 20, (i, j) => { const a = mix(-1.18, 1.18, i), r = 1.20 + .10 * (2 * j - 1) ** 2; return [r * Math.sin(a), mix(-.70, 1.10, j), .10 - r * Math.cos(a)]; }), cloth('diffuseColor.rgb = mix(vec3(.10, .15, .18), vec3(.22, .30, .34), smoothstep(-1.1, -.2, v_at.z));', {roughness: .7, relief: ''})), 'Giá đỡ đầu', 'Head holder');
      // Gối: phồng ở mép, lún xuống dưới gáy
      const dent = (x, y) => Math.exp(-((x / 1.22) ** 2) - ((y - .16) / 1.34) ** 2);
      this.pillow = lay(new T.Mesh(sheet(T, 90, 70, (i, j) => { const u = i * 2 - 1, v = j * 2 - 1, body = (puff(u, 3.4) * puff(v, 3.4)) ** .40, x = 3.15 * u, y = 1.02 + 2.12 * v, ruck = .05 * Math.sin(u * 7 + 2.2 * Math.sin(v * 3)) * Math.sin(v * 5 + 1) * body; return [x, y, BACK - .02 + (1.02 + ruck) * body - .80 * dent(x, y) * body ** .5]; }), cloth(`vec2 q = v_at.xy - vec2(0., .16); float d = length(q / vec2(1.16, 1.28)); diffuseColor.rgb = vec3(.93, .945, .95) * mix(.34, 1., smoothstep(.55, 1.55, d)) * mix(.72, 1., smoothstep(-1.3, -.8, v_at.z));`)), 'Gối', 'Pillow');
      // Chăn: theo dáng người ở dưới, rủ ra hai bên; mép trên gập lại thành một dải vải trắng
      const cover = (x, y) => { const low = clamp((SHORE - y) / 3), chest = mix(2.62, 3.06, clamp((-2.5 - y) / 1.4)), wide = 2.95; return -1.27 + chest / (1 + Math.abs(x / wide) ** 5.2) + (.045 + .055 * low) * Math.sin(x * 1.9 + 1.4 * Math.sin(y * .8 + .6)) * Math.sin(y * .62 + 1.1) + .035 * Math.sin(x * 4.1 + y * 1.3 + 2 * Math.sin(x * .7)) * (.4 + .6 * low); };
      this.blanket = lay(new T.Mesh(sheet(T, 120, 110, (i, j) => { const x = mix(-5.3, 5.3, i), edge = SHORE + .10 * Math.sin(x * 1.3 + .5) - .34 * clamp((Math.abs(x) - 1.6) / 2.4) ** 2, down = j ** 1.5 * 11, y = edge - down, band = down < 1 ? .055 * ease(clamp((1 - down) / .10)) : 0, lip = .16 * Math.exp(-down * 14), over = Math.abs(x) - 4.75; return [x, y, Math.min(cover(x, y), over > 0 ? BACK + .06 - over * 2.4 : 9) + band - lip]; }), cloth(`float down = ${SHORE.toFixed(2)} + .10 * sin(v_at.x * 1.3 + .5) - .34 * pow(clamp((abs(v_at.x) - 1.6) / 2.4, 0., 1.), 2.) - v_at.y, band = smoothstep(1.02, .98, down), seam = exp(-pow((down - 1.02) / .05, 2.));
        vec3 warm_ = mix(vec3(.105, .235, .30), vec3(.155, .315, .385), mist(v_at.xy * vec2(1.2, .5))), ward = mix(vec3(.56, .72, .74), vec3(.68, .82, .83), mist(v_at.xy * vec2(1.2, .5))); diffuseColor.rgb = mix(mix(warm_, ward, uWard), vec3(.90, .925, .935), band) * (1. - .55 * seam) * mix(.60, 1., smoothstep(0., .16, down)) * mix(.55, 1., smoothstep(-1.6, -.2, v_at.z));`, {move: 'transformed.z += uBreath * .07 * exp(-pow((position.y + 3.) / 1.3, 2.)) * smoothstep(2.6, .4, abs(position.x));'})), 'Chăn', 'Blanket');
      // Vòng máy chụp, lòng rộng 70 cm như máy thật: thành trong của vòng, khe nơi bóng phát tia quay, và quạt tia mờ đi qua đầu
      const FACE_ = 62 * Math.PI / 180, ring = new T.Group(), rim = [[5.4, -.95], [4.03, -.95], [3.70, -.86], [3.54, -.62], [3.50, 0], [3.54, .62], [3.70, .86], [4.03, .95], [5.4, .95]], far = j => { const k = Math.min(rim.length - 2, Math.floor(j * (rim.length - 1))), f = j * (rim.length - 1) - k; return [mix(rim[k][0], rim[k + 1][0], f), mix(rim[k][1], rim[k + 1][1], f)]; };
      const shell = tinted(T, {color: '#ffffff', roughness: .34, clearcoat: .7, side: T.DoubleSide, transparent: true,
        after: `gl_FragColor.a *= smoothstep(-.42, -.02, dot(normalize(v_at.xz), vec2(${Math.sin(FACE_ + Math.PI).toFixed(4)}, ${Math.cos(FACE_ + Math.PI).toFixed(4)}))); if (gl_FragColor.a < .01) discard;`}, {}, this.u,          // hai đầu chỗ hở mờ dần
         `float inner = step(length(v_at.xz), 3.8), slit = smoothstep(.20, .17, abs(v_at.y)) * inner, glow = exp(-pow(v_at.y / .055, 2.)) * inner; diffuseColor.rgb = mix(vec3(.80, .86, .88), vec3(.03, .06, .075), slit) + vec3(1.4, .32, .20) * glow * uBeam;`);
      const bore = new T.Mesh(sheet(T, 120, 40, (i, j) => { const a = FACE_ + Math.PI + mix(-2.02, 2.02, i), [r, y] = far(j); return [r * Math.sin(a), y, r * Math.cos(a)]; }), shell); this.fading.push(shell); bore.renderOrder = -7;
      const fan = new T.Mesh(sheet(T, 40, 30, (i, j) => { const a = mix(-.42, .42, i), r = 6.96 * j; return [r * Math.sin(a), 0, 3.48 - r * Math.cos(a)]; }), new T.MeshBasicMaterial({color: '#ff7a4d', transparent: true, opacity: 0, side: T.DoubleSide, depthWrite: false, blending: 2})); fan.renderOrder = 9;
      ring.add(bore, fan); this.group.add(ring); Object.assign(this, {ring, fan}); this.names.push([bore, 'Vòng máy chụp', 'CT gantry']); bore.frustumCulled = fan.frustumCulled = false;
    }
    step(time, s) {
      const ward = s.ward > .5, on = ease(clamp(s.bed)), scanning = clamp((s.scan + 2.6) / .5) * clamp((2.6 - s.scan) / .5); this.u.uWard.value = s.ward; this.u.uBeam.value = ward ? scanning : 0;
      this.mattress.visible = this.pillow.visible = !ward; this.table.visible = this.cradle.visible = this.ring.visible = ward;
      for (const it of this.fading) { it.opacity = on; it.depthWrite = on > .6; }
      this.ring.position.y = clamp(s.scan, -3.4, 3.4); this.fan.rotation.y = time * 2.6; this.fan.material.opacity = .16 * scanning * on;
    }
  }

  root.StrokeMechanismParts = {unpack, cloudTexture, netTexture, tinted, glass, OpenVessel, Cells, Agents, AGENTS, Trail, Swirl, Nerves, Valve, refine, smooth, settle, girth, curve, pipe, rims, slices, easel, sac, section, uneven, heartline, limbs, limbOf, raised, figure, clot, Muscle, Wall, Arteriole, Alveoli, Fat, Glomerulus, Islet, Neurons, Thrombus, StillBlood, Coronary, Tear, Pouch, Bed, Perforator, Hepatocyte, clamp, mix, ease, span, TAU, rough};
})(window);
