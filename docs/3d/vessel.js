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
  async function unpack(packed) {
    const raw = atob(packed.data), zipped = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i += 1) zipped[i] = raw.charCodeAt(i);
    const stream = new Blob([zipped]).stream().pipeThrough(new DecompressionStream('gzip'));
    const bytes = new Uint8Array(await new Response(stream).arrayBuffer()), groups = {};
    let at = 0;
    const take = count => bytes.subarray(at, at += count);
    for (const [name, info] of Object.entries(packed.meta.groups)) {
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
      groups[name] = {position, index, fields, parts: info.parts};
    }
    return {groups, lines: packed.meta.lines, stop: packed.meta.stop};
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
      for (const {n, v} of levels) {
        const a = x / size * n, b = y / size * n, i = Math.floor(a), j = Math.floor(b), p = ease(a - i), q = ease(b - j), at = (m, k) => v[(k % n) * n + m % n];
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

  // --- Vật liệu --------------------------------------------------------------------------------------------------------
  // Một nhịp tim, dùng chung cho mọi vật liệu: uBeat đếm nhịp (tăng 1 mỗi nhịp). beatAt(xa) là sức ép của sóng mạch khi nó
  // tới một chỗ cách tim một quãng `xa`; squeeze() là mức co của tâm thất.
  const GRAIN = 'float grain(vec3 p) { return (sin(p.x * 1.7 + sin(p.y * 2.3) * 1.3) + sin(p.y * 1.9 + sin(p.z * 2.1) * 1.2) + sin(p.z * 2.2 + sin(p.x * 1.6) * 1.4)) / 3.; }';
  const CLOUD = `float cloud(vec3 p) { float v = texture2D(uCloud, p.xy * .5).r + texture2D(uCloud, p.yz * .5 + .37).r + texture2D(uCloud, p.zx * .5 + .71).r;
    return clamp((v / 3. - .5) * 1.75 + .5, 0., 1.); }`;
  const BEAT = `float beatAt(float far) { float w = fract(uBeat - far * .3); return exp(-w * 4.6) * smoothstep(0., .05, w); }
    float squeeze() { float p = fract(uBeat); return p < .4 ? pow(sin(3.14159 * p / .4), 1.4) : 0.; }`;

  // Chèn thêm biến, một đoạn dời đỉnh (move) và một đoạn tô màu vào vật liệu chuẩn, để vẫn dùng ánh sáng và phản chiếu của three.js.
  function tinted(T, options, attributes, uniforms, paint) {
    const {after = '', move = '', ...look} = options, material = new T.MeshPhysicalMaterial({roughness: .5, clearcoat: .35, clearcoatRoughness: .35, ...look});
    material.onBeforeCompile = shader => {
      Object.assign(shader.uniforms, uniforms);
      const sizes = {1: 'float', 3: 'vec3', 4: 'vec4'}, all = Object.entries(attributes), kind = u => typeof u.value === 'number' ? 'float' : u.value.isTexture ? 'sampler2D' : u.value.isColor || u.value.isVector3 ? 'vec3' : 'vec4';
      const declare = Object.entries(uniforms).map(([n, u]) => `uniform ${kind(u)} ${n};`).join('\n') + '\n' + GRAIN + (uniforms.uBeat ? BEAT : '') + (uniforms.uCloud ? CLOUD : '') + '\n';
      const pass = all.map(([n, size]) => `varying ${sizes[size]} v_${n};`).join('\n') + '\nvarying vec3 v_at;\n';
      shader.vertexShader = declare + all.map(([n, size]) => `attribute ${sizes[size]} ${n};`).join('\n') + '\n' + pass + shader.vertexShader
        .replace('#include <begin_vertex>', `#include <begin_vertex>\n${all.map(([n]) => `v_${n} = ${n};`).join(' ')} v_at = position;\n${move}`);
      shader.fragmentShader = declare + pass + shader.fragmentShader
        .replace('#include <color_fragment>', `#include <color_fragment>\n${paint}`)
        .replace('#include <opaque_fragment>', `#include <opaque_fragment>\n${after}`);
    };
    material.customProgramCacheKey = () => move + paint + after;      // mỗi đoạn tô màu là một chương trình riêng
    return material;
  }

  // Lớp vỏ "kính": chỉ rõ ở viền, để thấy hình dáng đầu, sọ mà vẫn nhìn được mạch máu bên trong.
  function glass(T, color, power, floor) {
    return new T.ShaderMaterial({
      transparent: true, depthWrite: false, side: T.FrontSide,
      uniforms: {uColor: {value: new T.Color(color)}, uAlpha: {value: 0}, uPower: {value: power}, uFloor: {value: floor}, uLow: {value: -3.2}, uBreath: {value: 0}, uBelly: {value: 0}},
      vertexShader: `attribute float ao; uniform float uBreath, uBelly; varying vec3 vN, vV; varying float vY, vAo, vBelly;
        void main() { vec3 at = position; float front = smoothstep(-.7, .7, position.z), near = 1. - smoothstep(1.3, 1.75, abs(position.x));
          vBelly = exp(-pow((position.y + 5.25) / .95, 2.)) * smoothstep(-.5, .9, position.z) * near;
          at += normal * (uBreath * .055 * exp(-pow((position.y + 3.) / 1.1, 2.)) * front * near + uBelly * .34 * vBelly);
          vec4 p = modelViewMatrix * vec4(at, 1.); vN = normalMatrix * normal; vV = -p.xyz; vY = position.y; vAo = ao; gl_Position = projectionMatrix * p; }`,
      fragmentShader: `uniform vec3 uColor; uniform float uAlpha, uPower, uFloor, uLow, uBelly; varying vec3 vN, vV; varying float vY, vAo, vBelly;
        void main() { vec3 n = normalize(vN), v = normalize(vV); float face = abs(dot(n, v)), rim = pow(1. - face, uPower);
          float light = .55 + .45 * clamp(dot(n, normalize(vec3(-.35, .7, .6))), 0., 1.), fat = uBelly * vBelly;
          float a = (uFloor + (1. - uFloor) * rim) * uAlpha * smoothstep(uLow, uLow + .9, vY) + fat * .3 * uAlpha;
          gl_FragColor = vec4(mix(uColor, vec3(1., .74, .3), fat * .85) * light * (1. - .55 * vAo), a); }`,
    });
  }

  // --- Mạch máu mở một cửa sổ trên thành, thấy lòng mạch và các lớp ------------------------------------------------------
  class OpenVessel {
    // live: {uBeat, uTime, uPress, uHarm, uHard} dùng chung với cảnh: nhịp tim, sức ép, lớp lót bị hại, thành mạch bị cứng.
    constructor(T, {curve, from, to, outer, wall, view, half, plaque, flow = () => 0, live}) {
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
      const make = (across, flip, options) => {
        const g = new T.BufferGeometry(), n = (NS + 1) * (across + 1);
        g.setAttribute('position', new T.BufferAttribute(new Float32Array(n * 3), 3));
        g.setAttribute('color', new T.BufferAttribute(new Float32Array(n * 3), 3));
        const axis = new Float32Array(n * 4);                                    // tâm của mạch tại đó, và quãng đường tới tim
        this.rows.forEach(({s, p}, i) => { for (let j = 0; j <= across; j += 1) axis.set([p.x, p.y, p.z, flow(s)], (i * (across + 1) + j) * 4); });
        g.setAttribute('axis', new T.BufferAttribute(axis, 4));
        g.setIndex(grid(NS, across, flip));
        const {paint = '', ...look} = options;
        return new T.Mesh(g, tinted(T, {vertexColors: true, side: T.DoubleSide, roughness: .42, clearcoat: .5, clearcoatRoughness: .3,
          move: 'float swell = uPress * beatAt(axis.w); transformed = axis.xyz + (transformed - axis.xyz) * (1. + swell);', ...look}, {axis: 4}, live, paint));
      };
      const hard = `float lime = uHard * smoothstep(.15, .6, sin(v_at.y * 61. + sin(v_at.x * 90.) * 2.) * sin(v_at.z * 74. + v_at.y * 33.));
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.93, .90, .80), lime * .85);`;
      const press = 'diffuseColor.rgb += vec3(.55, .16, .05) * uPress * 7. * beatAt(v_axis.w);';
      this.shell = make(NP, false, {paint: press});
      this.lining = make(NP, true, {roughness: .35, paint: `float torn = smoothstep(.2, .75, sin(v_at.y * 47. + sin(v_at.z * 71.) * 2.2) * sin(v_at.x * 83. + v_at.y * 29.) + uHarm * .55 - .2) * uHarm;
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.42, .035, .03), torn * .75);${hard}${press}`});
      this.faces = [make(NK, true, {roughness: .55, clearcoat: .25, paint: hard}), make(NK, false, {roughness: .55, clearcoat: .25, paint: hard})];
      this.group = new T.Group();
      this.group.add(this.shell, this.lining, ...this.faces);
      this.color = {};
      for (const [key, hex] of Object.entries({red: '#c5281f', adventitia: '#dba793', media: '#b4483c', intima: '#f1d5c4', lining: '#dc8d7f', cap: '#f4e4cf',
        fat: '#e9c45c', fatDark: '#b98431', lime: '#fbf7ea', blood: '#7d1014'})) this.color[key] = new T.Color(hex);
      this.grow = -1;
      this.shape(0, 0);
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
      this.grow = grow; this.crack = crack;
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
            const t = j / NK, a = mix(inner[3], rim[3], t), b = mix(inner[4], rim[4], t), r = Math.hypot(a, b), deep = Math.hypot(a - inner[3], b - inner[4]);
            const layer = (r - free) / (outer - free), grain = rough(s * 120, a * 90, b * 90);
            if (layer < 0) {
              tone.copy(deep < .011 ? color.cap : color.fat);
              if (deep >= .011) { tone.lerp(color.fatDark, clamp(.45 + grain)); if (grain > .52) tone.lerp(color.lime, .8); }
            } else tone.copy(layer < .16 ? color.intima : layer < .66 ? color.media : color.adventitia).multiplyScalar(1 + grain * .08);
            set(this.faces[side], i * (NK + 1) + j, mix(inner[0], rim[0], t), mix(inner[1], rim[1], t), mix(inner[2], rim[2], t), tone);
          }
        });
      }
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
  }

  // Hồng cầu: đĩa lõm hai mặt, trôi theo lòng mạch; chỗ hẹp thì chạy nhanh hơn vì cùng một lượng máu phải đi qua.
  class Cells {
    constructor(T, vessel, count, size, seed) {
      const profile = [];
      for (let i = 0; i <= 10; i += 1) { const r = i / 10; profile.push(new T.Vector2(r * size, .5 * size * Math.sqrt(1 - r * r) * (.21 + 2 * r * r - 1.12 * r ** 4))); }
      for (let i = 9; i >= 0; i -= 1) profile.push(new T.Vector2(profile[i].x, -profile[i].y));
      this.T = T; this.vessel = vessel; this.count = count;
      this.mesh = new T.InstancedMesh(new T.LatheGeometry(profile, 16), new T.MeshPhysicalMaterial({color: '#d2201c', roughness: .38, clearcoat: .4, transparent: true}), count);
      this.mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
      this.mesh.frustumCulled = false;
      let r = seed;
      const random = () => { r = (r * 16807) % 2147483647; return r / 2147483647; };
      this.cells = Array.from({length: count}, () => ({s: mix(vessel.from, vessel.to, random()), angle: random() * TAU, part: Math.sqrt(random()) * .82, spin: random() * TAU, turn: random() * 2 - 1, pace: .8 + random() * .5, rest: random()}));
      this.at = new T.Vector3(); this.m = new T.Matrix4(); this.q = new T.Quaternion(); this.axis = new T.Vector3(); this.one = new T.Vector3(1, 1, 1);
    }

    // stop: vị trí bị tắc (hồng cầu dồn lại phía trước); speed: đơn vị/giây ở chỗ lòng mạch bình thường.
    step(dt, speed, stop = Infinity) {
      const {vessel} = this, wide = vessel.outer(vessel.from) - vessel.wall(vessel.from);
      this.cells.forEach((cell, i) => {
        const narrow = vessel.bore(cell.s).radius / wide, jam = stop - cell.rest * .16 - .02;
        const pull = stop === Infinity ? 1 : clamp((jam - cell.s) / .05);
        cell.s += dt * speed * cell.pace * clamp(1 / (narrow * narrow), 1, 3.6) * (1 - .45 * cell.part) * pull;
        if (cell.s > Math.min(vessel.to, stop)) cell.s = vessel.from;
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

  // Thứ có hại trôi trong máu: màu và hình khối trong lòng mạch, và màu của vệt sáng khi nhìn cả cơ thể.
  const AGENTS = {
    fat: {glow: '#ffd35c', color: '#ffc928', size: .0066, shape: 'ball'}, sugar: {glow: '#f4fbff', color: '#ffffff', size: .0088, shape: 'cube'},
    smoke: {glow: '#c3bccb', color: '#2f2b35', size: .0066, shape: 'crumb'}, dust: {glow: '#dcc59c', color: '#6e5a3d', size: .0062, shape: 'crumb'},
    inflame: {glow: '#ff8f52', color: '#ff7a33', size: .0074, shape: 'spike'}, salt: {glow: '#9fdcff', color: '#a9e2ff', size: .0066, shape: 'cube'},
    hormone: {glow: '#e79bff', color: '#d86bff', size: .0074, shape: 'spike'}, blood: {glow: '#f2483a', color: '#d2201c', size: .007, shape: 'ball'},
    clot: {glow: '#ff9b6a', color: '#7d1014', size: .01, shape: 'crumb'},
  };
  function speck(T, shape, size) {
    return shape === 'cube' ? new T.BoxGeometry(size, size, size) : shape === 'crumb' ? new T.DodecahedronGeometry(size * .72, 0)
      : shape === 'spike' ? new T.OctahedronGeometry(size * .82, 0) : new T.SphereGeometry(size * .6, 14, 10);
  }
  // Trôi cùng hồng cầu trong đoạn mạch đang mở; một phần tấp vào chỗ mảng xơ vữa rồi chui vào thành mạch.
  class Agents {
    constructor(T, vessel, kind, count = 120) {
      const {color, size, shape} = AGENTS[kind], random = lots(41);
      Object.assign(this, {vessel, count});
      this.mesh = new T.InstancedMesh(speck(T, shape, size), new T.MeshPhysicalMaterial({color, roughness: .3, clearcoat: .6, emissive: color, emissiveIntensity: .22}), count);
      this.mesh.instanceMatrix.setUsage(T.DynamicDrawUsage); this.mesh.frustumCulled = false;
      this.items = Array.from({length: count}, () => ({s: mix(vessel.from, vessel.to, random()), angle: random() * TAU, part: Math.sqrt(random()) * .85, spin: random() * TAU, pace: .75 + random() * .5, stays: random() < .5, sunk: 0, rank: random(), rest: random()}));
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
        one.setScalar((it.rank < dose ? edge * (1 - ease(it.sunk)) : 0) || .0001);
        this.mesh.setMatrixAt(i, m.compose(at, q.setFromAxisAngle(axis, it.spin), one));
      });
      this.mesh.instanceMatrix.needsUpdate = true;
    }
  }

  // Đường đi trên cả cơ thể: một vệt sáng chạy từ cơ quan bị bệnh theo dòng máu, tới đâu thì hạt trôi theo tới đó.
  class Trail {
    constructor(T, points, kind, {beads = 54, radius = .02, size = .058, loop = false} = {}) {
      const {glow, shape} = AGENTS[kind], random = lots(97);
      Object.assign(this, {front: 0, alpha: 0});
      this.curve = new T.CatmullRomCurve3(points.map(p => p.isVector3 ? p : new T.Vector3(...p)), loop, 'centripetal');
      this.curve.arcLengthDivisions = 700;
      this.length = this.curve.getLength();
      this.uniforms = {uColor: {value: new T.Color(glow)}, uFront: {value: 0}, uAlpha: {value: 0}, uTime: {value: 0}, uLength: {value: this.length}};
      this.line = new T.Mesh(new T.TubeGeometry(this.curve, 460, radius, 8, loop), new T.ShaderMaterial({
        transparent: true, depthTest: false, depthWrite: false, uniforms: this.uniforms,
        vertexShader: 'varying float vU; varying vec3 vN, vV; void main() { vec4 p = modelViewMatrix * vec4(position, 1.); vU = uv.x; vN = normalMatrix * normal; vV = -p.xyz; gl_Position = projectionMatrix * p; }',
        fragmentShader: `uniform vec3 uColor; uniform float uFront, uAlpha, uTime, uLength; varying float vU; varying vec3 vN, vV;
          void main() { float soft = pow(abs(dot(normalize(vN), normalize(vV))), 1.6), here = vU * uLength, tip = uFront * uLength;
            float on = 1. - smoothstep(tip - .04, tip, here), head = exp(-max(tip - here, 0.) * 3.5) * step(uFront, .999), run = .5 + .5 * sin(here * 9. - uTime * 6.);
            gl_FragColor = vec4(uColor * (1. + head * .5), uAlpha * on * soft * (.2 + .22 * run + .55 * head)); }`,
      }));
      this.line.renderOrder = 11; this.line.frustumCulled = false;
      this.beads = new T.InstancedMesh(speck(T, shape, size), new T.MeshBasicMaterial({color: glow, transparent: true, depthTest: false}), beads);
      this.beads.renderOrder = 12; this.beads.frustumCulled = false;
      this.items = Array.from({length: beads}, (_, i) => ({at: i / beads, spin: random() * TAU, size: .55 + random() * .75, side: new T.Vector3(random() - .5, random() - .5, random() - .5).multiplyScalar(radius * 2.6)}));
      this.tools = {at: new T.Vector3(), m: new T.Matrix4(), q: new T.Quaternion(), axis: new T.Vector3(.5, .8, .3).normalize(), one: new T.Vector3()};
      this.group = new T.Group(); this.group.add(this.line, this.beads); this.group.visible = false;
    }

    // front: vệt đã chạy tới đâu (0 tới 1); alpha: độ rõ.
    step(time, front, alpha) {
      this.group.visible = alpha > .01 && front > .001;
      if (!this.group.visible) return;
      const {at, m, q, axis, one} = this.tools, u = this.uniforms;
      u.uFront.value = front; u.uAlpha.value = alpha; u.uTime.value = time; this.beads.material.opacity = alpha;
      this.items.forEach((it, i) => {
        const w = (it.at + time * .55 / this.length) % 1;
        this.curve.getPointAt(w, at).add(it.side);
        one.setScalar(w < front ? it.size * clamp(w * this.length / .15) * clamp((1 - w) * this.length / .12) || .0001 : .0001);
        this.beads.setMatrixAt(i, m.compose(at, q.setFromAxisAngle(axis, it.spin + time * 1.4), one));
      });
      this.beads.instanceMatrix.needsUpdate = true;
    }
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

  root.StrokeMechanismParts = {unpack, cloudTexture, tinted, glass, OpenVessel, Cells, Agents, AGENTS, Trail, clot, clamp, mix, ease, span, TAU, rough};
})(window);
