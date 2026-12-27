"""Mặt cắt mảng xơ vữa trên hình 3D phải khớp số đo trên mảng thật lấy ra từ động mạch cảnh, và nhãn "vôi" phải chỉ đúng vào vôi."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
from test_mechanism import SCENE

from stroke_advisor.demo_page import MECHANISM_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")

VESSEL = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")

# Dựng đúng đoạn mạch cổ của cảnh, rồi tính trên lưới mặt cắt cùng công thức mà card đồ hoạ tính trên từng điểm ảnh.
RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
(async () => {
  const T = THREE, {unpack, cloudTexture, OpenVessel} = StrokeMechanismParts, {lines} = await unpack(STROKE_ANATOMY), one = value => ({value}), {like} = StrokeMechanism.Mechanism.prototype.neckAxis.call({T}, lines);
  const cloud = cloudTexture(T), live = Object.fromEntries(['uTime', 'uBeat', 'uPress', 'uHarm', 'uHard'].map(name => [name, one(0)])), vessel = new OpenVessel(T, {...like, live, cloud: one(cloud)}); vessel.shape(1, 0);
  const {data, width: N} = cloud.image, wrap = i => (i % N + N) % N, step = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  const look = (x, y) => { x = x * N - .5; y = y * N - .5; const i = Math.floor(x), j = Math.floor(y), p = x - i, q = y - j, at = (a, b) => data[(wrap(b) * N + wrap(a)) * 4] / 255; return (at(i, j) * (1 - p) + at(i + 1, j) * p) * (1 - q) + (at(i, j + 1) * (1 - p) + at(i + 1, j + 1) * p) * q; };
  const mist = (x, y) => Math.min(1, Math.max(0, (look(x, y) * .65 + look(x * 2.7 + .31, y * 2.7 + .31) * .35 - .5) * 1.3 + .5));
  const lime = ([layer, deep, s, r], limit) => layer > 0 ? 0 : step(limit, limit + .03, mist(s * 7 + .55, r * 7 + .55) + .1 * Math.max(0, 1 + layer / .8)) * step(.004, .009, deep - (.0052 + .0034 * (mist(s * 6, r * 6) - .5)));
  const {limits, label} = JSON.parse(require('fs').readFileSync(0, 'utf8')), sum = limits.map(() => 0); let all = 0;
  for (const {geometry: g} of vessel.faces) { const P = g.attributes.position.array, C = g.attributes.cut.array, I = g.index.array;
    for (let t = 0; t < I.length; t += 3) { const id = [I[t], I[t + 1], I[t + 2]], c = [0, 1, 2, 3].map(k => (C[id[0] * 4 + k] + C[id[1] * 4 + k] + C[id[2] * 4 + k]) / 3); if (c[0] >= 0 || c[1] < .001) continue;
      const [a, b, d] = id.map(i => new T.Vector3(P[i * 3], P[i * 3 + 1], P[i * 3 + 2])), area = b.sub(a).cross(d.sub(a)).length() / 2; all += area; limits.forEach((limit, k) => { sum[k] += area * lime(c, limit); }); } }
  // Nhãn: đổi điểm trên màn hình thành toạ độ của mặt cắt, tại đúng hàng lưới mà nhãn bám vào
  const s = like.plaque.at + label[0], at = vessel.core(new T.Vector3(), s, label[1]), row = vessel.row(s), {free, radius, shift} = vessel.bore(s), off = at.clone().sub(row.p), r = Math.hypot(off.dot(row.e1), off.dot(row.e2)), edge = vessel.core(new T.Vector3(), s, 0);
  process.stdout.write(JSON.stringify({share: sum.map(x => x / all), narrow: radius / free, label: lime([(r - free) / like.wall(s), at.distanceTo(edge), row.s, r], limits[1])}));
})();
"""


@pytest.fixture(scope="module")
def plaque() -> dict:
    limits = [float(x) for x in re.search(r"limit = mix\((\.\d+), (\.\d+), uHard\)", VESSEL).groups()]
    where = re.search(r"\['Vôi đọng, thành mạch cứng lại', full\(it => it\.core\(V\(\), q\.at - (\.\d+), (\.\d+)\)\)", SCENE).groups()
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "anatomy.js", "vessel.js", "mechanism.js"))], capture_output=True, text=True, encoding="utf-8",
                          input=json.dumps({"limits": limits, "label": [-float(where[0]), float(where[1])]}))
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_calcium_takes_the_share_measured_in_real_plaques(plaque):
    """Pelisek và cộng sự 2010: vôi chiếm 7% mảng xơ vữa ở người thận khoẻ, 17% ở người bệnh thận mạn."""
    healthy, sick = plaque["share"]
    assert healthy == pytest.approx(.07, abs=.015) and sick == pytest.approx(.17, abs=.015)


def test_the_calcium_label_points_at_calcium(plaque):
    assert plaque["label"] > .9


def test_wall_calcium_stays_by_the_inner_elastic_membrane():
    """Lanzer và cộng sự 2014: vôi trong áo giữa đọng dọc màng đàn hồi trong. Áo giữa trên mặt cắt chạy từ 0,16 tới 0,67 bề dày thành."""
    inner, outer = re.search(r"smoothstep\(\.13, (\.\d+), layer\) \* \(1\. - smoothstep\((\.\d+), \.34, layer\)\)", VESSEL).groups()
    assert float(inner) < .2 and float(outer) < .16 + (.67 - .16) / 3


def test_cap_is_as_thick_as_in_real_plaques():
    """Redgrave và cộng sự 2008: vỏ xơ dày trung vị 0,5 mm ở mảng chưa nứt, 0,3 mm ở mảng đã nứt (1 đơn vị là 100 mm)."""
    whole, torn = (float(x) for x in re.search(r"thick = \((\.\d+) \+ [^;]*?\) \* \(1\. - (\.\d+) \* uTear", VESSEL).groups())
    assert whole * 100 == pytest.approx(.5, abs=.05) and whole * 100 * (1 - torn) == pytest.approx(.3, abs=.03)


def test_the_plaque_inside_the_skull_sits_where_it_usually_does():
    """Hẹp mạch trong sọ: đoạn đầu của động mạch não giữa, nơi hay hẹp nhất (Banerjee 2017, đọc bản đầy đủ), ngay trước cục máu. Thuốc không làm mất mảng xơ vữa, nên
    hai nửa của cảnh cuối hẹp như nhau, chỉ khác là máu có đông lại hay không."""
    at, half, narrow = map(float, re.search(r"plaque: \{at: stopAt - ([\d.]+), length: ([\d.]+), narrow: ([\d.]+),", SCENE).groups())
    before, after = map(float, re.search(r"from: Math\.max\(\.02, stopAt - ([\d.]+)\), to: stopAt \+ ([\d.]+), outer: s => m1Track", SCENE).groups())
    assert half < at < before - 2 * half and after > .08 and 5 < 200 * half < 10 and .5 < narrow < .7                # đơn vị của cảnh là 100 mm: mảng dài chừng 7 mm, hẹp hơn một nửa
    seen = {key: SCENE[SCENE.index(f"{{key: '{key}'"):].split("{key: '", 2)[1] for key in ("noi-so", "noi-tac", "noi-yen")}
    assert "narrowed: span(" in seen["noi-so"] and "embolus" not in seen["noi-so"] and "clotted: span(" in seen["noi-tac"] and "narrowed: 1" in seen["noi-tac"]
    left = re.search(r"pair: \{(.*)", seen["noi-yen"]).group(1).split("//")[0]
    assert "narrowed: .8" in seen["noi-yen"] and "narrowed" not in left and "clotted: span(" in left and "embolus" not in seen["noi-yen"].split("pair:")[0]
