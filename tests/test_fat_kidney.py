"""Mô mỡ và cầu thận phóng to: kích thước như người thật, và mỗi thứ chỉ xảy ra sau thứ gây ra nó."""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess

import pytest

from stroke_advisor import mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
VESSEL = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
FAT, KIDNEY = (SCENE[SCENE.index("{key: '" + key + "'"):].split("\n\n        // ---")[0] for key in ("mo-phinh", "cau-than"))
UNIT = 200.0                                                   # một đơn vị của hai cảnh này là 200 µm
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [at.x, at.y, at.z, size.x]; });
const fat = new StrokeMechanismParts.Fat(T), tuft = new StrokeMechanismParts.Glomerulus(T, {value: 0}), body = fat.names[0][0].geometry, each = body.attributes.position.count / fat.cells.length, out = {fat: {heart: fat.heart, cells: fat.cells.map(({at, r}) => [at, r]), states: {}}, tuft: {frames: {}}};
out.fat.bodies = ['position', 'full'].map(name => fat.cells.map((_, i) => Array.from({length: Math.floor(each / 7)}, (_, k) => [0, 1, 2].map(c => body.attributes[name].array[(i * each + k * 7) * 3 + c]))));
for (const [key, state] of [['lean', {plump: 0, dying: 0, crowd: 0}], ['plump', {plump: 1, dying: 0, crowd: 0}], ['sick', {plump: 1, dying: 1, crowd: 1}]]) { const seen = {eaters: 0, sparks: 0, far: []}; for (let t = 0; t < 8; t += 1) { fat.step(t, state); const eaters = read(fat.eaters).filter(p => p[3] > .1); seen.eaters = eaters.length; seen.far.push(...eaters.map(p => Math.hypot(p[0] - fat.heart[0], p[1] - fat.heart[1], p[2] - fat.heart[2]))); seen.sparks += [...read(fat.fire), ...read(fat.oil)].filter(p => p[3] > .1).length; } out.fat.states[key] = seen; }
out.tuft.loops = tuft.loops.map(({curve, scar}) => [scar, Math.max(...curve.getSpacedPoints(60).map(p => p.length()))]); const pipe = tuft.drain.getSpacedPoints(80);
for (const scar of [0, .5, 1]) out.tuft.frames[scar] = Array.from({length: 12}, (_, t) => { tuft.step(t * .9, {scar}); return {drops: read(tuft.drops).filter(p => p[3] > .1).map(p => [Math.hypot(p[0], p[1], p[2]), Math.min(...pipe.map(o => Math.hypot(o.x - p[0], o.y - p[1], o.z - p[2])))]), kept: read(tuft.kept).filter(p => p[3] > .1).length, feet: read(tuft.feet).filter(p => p[3] > .5).length}; });
out.names = [...fat.names, ...tuft.names].map(([, text, pro]) => [text, pro]); process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def seen() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def numbers(name: str) -> list[float]:
    return [float(part) for part in re.search(rf"\b{name} = \{{?(?:lean: )?([\d., a-z:]+)", VESSEL).group(1).replace("full:", "").replace("gap:", "").split(",")[:3] if part.strip()]


def test_fat_cells_swell_but_do_not_multiply(seen):
    """Spalding 2008: ở người lớn số tế bào mỡ gần như không đổi, béo lên là tế bào to ra. Hai lúc phải là cùng những tế bào ấy, chỉ khác cỡ, và không lấn vào nhau."""
    lean, full, gap = numbers("LARD")
    assert 80 < lean * 2 * UNIT < 100 and 110 < full * 2 * UNIT < 140
    for vertices, spread, wide in zip(seen["fat"]["bodies"], (1, gap), (1, full / lean)):
        assert len(vertices) == len(seen["fat"]["cells"])
        for i, cell in enumerate(vertices):
            own, r = seen["fat"]["cells"][i]
            for other, (at, big) in enumerate(seen["fat"]["cells"]):
                if other == i or math.dist(own, at) > 3 * lean:
                    continue
                for vertex in cell[::3]:
                    assert math.dist(vertex, [x * spread for x in own]) / (r * wide) <= math.dist(vertex, [x * spread for x in at]) / (big * wide) + .02


def test_white_cells_gather_round_the_dead_cell_only(seen):
    """Cinti 2005: hơn 90% bạch cầu trong mô mỡ nằm quanh tế bào đã chết. Chưa có tế bào chết thì chưa có bạch cầu, chưa có chất gây viêm."""
    states, full = seen["fat"]["states"], numbers("LARD")[1]
    assert states["lean"]["eaters"] == states["plump"]["eaters"] == 0 and states["lean"]["sparks"] == states["plump"]["sparks"] == 0
    assert states["sick"]["eaters"] == 13 and states["sick"]["sparks"] > 200 and all(.7 * full < far < 1.15 * full for far in states["sick"]["far"])
    grow, die, crowd = (float(re.search(rf"{name}: span\(t, ([\d.]+)", FAT).group(1)) for name in ("plump", "dying", "crowd"))
    assert grow < die < crowd and "Tế bào chết, bạch cầu vây quanh" in FAT


def test_the_kidney_filter_has_the_size_of_a_human_one(seen):
    """Keller 2003: cầu thận người khoẻ 2,79 phần nghìn mm³, tức rộng khoảng 175 µm."""
    wide, thick = (6 * 2.79e-3 / math.pi) ** (1 / 3) * 1000, float(re.search(r"TubeGeometry\(curve, 58, ([\d.]+), 8, true\)", VESSEL).group(1))
    reach = max(far for _, far in seen["tuft"]["loops"]) + thick
    assert wide == pytest.approx(175, abs=1) and reach * 2 * UNIT == pytest.approx(wide, rel=.08)
    shell = float(re.search(r"SHELL = ([\d.]+)", VESSEL).group(1))
    for frames in seen["tuft"]["frames"].values():
        assert all(far < shell or near < .13 for frame in frames for far, near in frame["drops"])      # nước lọc chỉ ở trong bọc hoặc trong ống thận


def test_a_scarred_filter_lets_less_through(seen):
    drops, kept, feet = ({float(scar): sum(len(f[name]) if name == "drops" else f[name] for f in frames) / len(frames) for scar, frames in seen["tuft"]["frames"].items()} for name in ("drops", "kept", "feet"))
    assert drops[0] > 1.2 * drops[.5] > 1.2 * drops[1] and .25 < drops[1] / drops[0] < .45 and kept[0] == 0 < kept[1] and feet[0] > feet[1]
    assert .5 < sum(scar > 0 for scar, _ in seen["tuft"]["loops"]) / len(seen["tuft"]["loops"]) < .7          # vẫn còn quai mạch lành: đây là bệnh mạn, chưa phải suy thận hẳn
    assert float(re.search(r"scar: span\(t, ([\d.]+)", KIDNEY).group(1)) > 4 and "Mạch lọc xơ lại dần" in KIDNEY


def test_each_story_names_its_source(seen):
    where = {scene: [key for key, story in mechanism.STORIES.items() if any(scene in beat.scenes.split() for beat in story.beats)] for scene in ("mo-phinh", "cau-than")}
    assert where == {"mo-phinh": ["bmi"], "cau-than": ["kidney_disease"]} and all(text and pro for text, pro in seen["names"])
    assert {"spalding", "cinti"} <= set(mechanism.STORIES["bmi"].sources) and {"denic", "keller"} <= set(mechanism.STORIES["kidney_disease"].sources)
    assert "một triệu" in mechanism.STORIES["kidney_disease"].beats[0].then
