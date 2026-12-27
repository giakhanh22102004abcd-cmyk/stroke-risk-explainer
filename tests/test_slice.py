"""Lát cắt ngang ngay chỗ mảng xơ vữa nứt, cũng là chỗ hẹp nhất của động mạch cảnh: phải đúng bằng mặt cắt dọc bên cạnh nó, và chỉ hiện trong ba cảnh nói về chỗ hẹp."""
import json
import math
import re
import shutil
import subprocess

import pytest

from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
node = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, P = StrokeMechanismParts, one = value => ({value}), live = {uTime: one(0), uBeat: one(0), uPress: one(0), uHarm: one(0), uHard: one(0)};
const curve = new T.CatmullRomCurve3([[0, 0, 0], [0, .3, 0], [0, .6, 0]].map(p => new T.Vector3(...p))), plaque = {at: .3, length: .1, narrow: .62, angle: Math.PI / 2, crack: .28};
const it = new P.OpenVessel(T, {curve, from: .1, to: .5, outer: () => .036, wall: () => .007, view: [0, 0, 1], half: 1.2, plaque, live, cloud: one(null)}), out = {};
for (const grow of [0, .5, 1]) {
  it.shape(grow, 0); const {face, pool} = it.disc, p = face.attributes.position, c = face.attributes.cut, NR = it.NR, rim = [], lumen = [], layers = [], q = pool.attributes.position;
  for (let i = 0; i <= it.NA; i += 1) { const k = i * (NR + 1); lumen.push([p.getX(k), p.getY(k)]); rim.push(Math.hypot(p.getX(k + NR), p.getY(k + NR))); layers.push([c.getX(k), c.getX(k + NR)]); }
  let area = 0; for (let i = 0; i < it.NA; i += 1) area += (lumen[i][0] * lumen[i + 1][1] - lumen[i + 1][0] * lumen[i][1]) / 2;
  out[grow] = {area: Math.abs(area), rim, layers, bore: it.bore(plaque.crack), joined: lumen.every(([x, y], i) => Math.hypot(x - q.getX(i + 1), y - q.getY(i + 1)) < 1e-7), right: Math.max(...lumen.map(([x]) => x)), left: Math.min(...lumen.map(([x]) => x))};
}
const name = (x, y) => it.layerAt(it.round.localToWorld(new T.Vector3(x, y, 0)))[1]; it.round.position.set(3, 1, 2); it.round.scale.setScalar(2.1); it.round.rotation.set(-.5, 1.1, 0, 'YXZ'); it.round.updateMatrixWorld(true);
out.names = [name(-.02, 0), name(-.004, 0), name(.02, 0), name(.0305, 0), name(.034, 0)]; it.uPlug.value = 1; out.plugged = name(-.02, 0);
it.shape(1, 0); let near = [9, 0]; for (let i = 0; i <= it.NA; i += 1) { const k = i * (it.NR + 1), p = it.disc.face.attributes.position, wide = Math.hypot(p.getX(k + it.NR) - p.getX(k), p.getY(k + it.NR) - p.getY(k)); if (wide > near[1]) near = [p.getX(k + it.NR), wide]; } out.thickest = near[0];
process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def seen() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


@node
def test_the_slice_is_the_same_vessel_as_the_long_cut(seen):
    for grow in ("0", "0.5", "1"):
        it = seen[grow]
        assert it["area"] == pytest.approx(math.pi * it["bore"]["radius"] ** 2, rel=.01) and it["joined"]          # lòng mạch còn lại đúng bằng số của mặt cắt dọc, máu lấp vừa khít
        assert all(r == pytest.approx(.036, abs=1e-6) for r in it["rim"]) and all(outer == pytest.approx(1, abs=1e-4) for _, outer in it["layers"])
    assert seen["0"]["bore"]["radius"] == pytest.approx(.029) and seen["1"]["area"] < .2 * seen["0"]["area"]


@node
def test_the_plaque_sits_on_the_same_side_as_in_the_long_cut(seen):
    assert seen["thickest"] > .035          # bên phải của lát là bên phải của mặt cắt dọc
    assert abs(seen["0"]["right"] + seen["0"]["left"]) < 1e-6 and seen["1"]["right"] < 0 < .02 < -seen["1"]["left"]          # mảng xơ vữa đẩy lòng mạch sang phía kia
    assert min(inner for inner, _ in seen["1"]["layers"]) < -1 and max(inner for inner, _ in seen["1"]["layers"]) < 1e-6


@node
def test_a_tap_on_the_slice_reads_the_layer(seen):
    assert seen["names"] == ["Residual lumen", "Fibrous cap", "Lipid-rich necrotic core", "Tunica media", "Adventitia"] and seen["plugged"] == "Occlusive thrombus"


def test_the_slice_shows_only_where_the_narrowing_is_the_point():
    shown = {key for key, body in re.findall(r"\{key: '([\w-]+)',(.*?)(?=\n        \{key: '|\Z)", SCENE, re.S) if re.search(r"\bround: (?:1|span)", body)}
    assert shown == {"xo-vua", "cuc-mau", "chan-lai"}
    split = SCENE[SCENE.index("{key: 'chan-lai'"):]
    assert len(re.findall(r"\bround: span", split[:split.index("]]},")])) == 2          # hai nửa đều có lát cắt, để so được với nhau
    assert "this.scene.add(vessel.group, vessel.round" in SCENE and SCENE.count("'Cắt ngang chỗ hẹp', this.cutAt") == 1
