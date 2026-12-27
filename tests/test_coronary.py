"""Mạch vành bổ dọc trên thành tim: nghỉ thì máu lách qua chỗ hẹp vẫn đủ, gắng sức thì cơ tim phía sau thiếu máu, từ lớp trong ra."""

import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
VESSEL = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
SHOWN = SCENE[SCENE.index("{key: 'mach-vanh'"):].split("labels:")[0]
UNIT = 4.0                                                   # một đơn vị của cảnh này là 4 mm
NUMBERS = re.search(r"const LAD = \{y: ([\d.]+), r: ([\d.]+), wall: ([\d.]+)\}.*?BED = (-?[\d.]+), INNER = (-?[\d.]+)", VESSEL)
Y, R, WALL, BED, INNER = (float(part) for part in NUMBERS.groups())
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [at.x, at.y, at.z, size.x]; }).filter(p => p[3] > .3);
const it = new StrokeMechanismParts.Coronary(T), out = {bore: [], inside: [], ran: []};
for (let x = -4; x <= 4; x += .05) out.bore.push([x, it.bore(x)]);
const run = state => { it.ran = [0, 0, 0]; for (let i = 0; i < 100; i += 1) it.step(clock += .1, state, i * .1); return [...it.ran]; }; let clock = 0;
out.ran = [run({hurry: 0, ache: 0}), run({hurry: 1, ache: .7})]; out.inside = read(it.reds).map(p => [...p, it.bore(p[0])]);
const cut = it.names.find(([, text]) => text === 'Mặt cắt')[0]; out.open = [[-2.6, %f], [-.3, %f], [-.3, %f]].map(([x, y]) => cut.userData.gone({x, y}));
const point = (x, y) => { const hit = it.name({intersectObjects: list => list.includes(cut) ? [{object: cut, point: new T.Vector3(x, y, 0)}] : []}); return hit && hit.pro; }, spots = [[-.5, .42], [1.5, -.25], [1.5, -1.9], [-2.4, -1.9], [0, -2.7], [3, 1.36], [1.6, %f], [-1.72, -.5]];
out.tired = spots.map(p => point(...p)); it.step(clock, {hurry: 0, ache: 0}); out.rested = spots.map(p => point(...p)); process.stdout.write(JSON.stringify(out));
""" % (Y, Y, Y + R - .06, Y - R - WALL / 2)


@pytest.fixture(scope="module")
def seen() -> dict:
    if not shutil.which("node"):
        pytest.skip("cần Node.js để chạy phần 3D")
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_sizes_are_those_of_a_proximal_lad(seen):
    """Dodge 1992: 3,7 mm, độ lệch chuẩn 0,4. Chỗ hẹp nhất còn khoảng một phần tư: lúc nghỉ còn đủ máu, sức tăng máu thì gần hết (Uren 1994)."""
    widest, least = max(r for _, r in seen["bore"]), min(r for _, r in seen["bore"])
    assert 3.3 < 2 * widest * UNIT < 4.1 and .70 < 1 - least / widest < .80
    assert .4 < WALL * UNIT < .9 and 6 < (BED - INNER) * UNIT < 11


def test_the_plaque_grows_from_the_side_of_the_heart_muscle(seen):
    """Jeremias 2000: 63% mảng mọc lệch nằm về phía cơ tim. Ở chỗ hẹp, lòng mạch còn mở ở phía trên, giữa mạch đã là mảng xơ vữa."""
    assert seen["open"] == [True, False, True]


def test_blood_stays_in_the_lumen(seen):
    assert len(seen["inside"]) > 150
    for x, y, z, _, r in seen["inside"]:
        assert ((y - (Y + R - r)) ** 2 + z ** 2) ** .5 < r + .03, (x, y, z)


def test_only_the_healthy_side_can_take_more_blood(seen):
    (_, good, poor), (_, more, same) = seen["ran"]
    assert more > 2.5 * good and same < 1.2 * poor and abs(good - poor) < .05 * good          # lúc nghỉ hai bên như nhau


def test_rest_comes_first_then_effort_then_the_inner_layer_starves(seen):
    starts = {name: float(value) for name, value in re.findall(r"(hurry|ache): (?:[\d.]+ \* )?span\(t, ([\d.]+)", SHOWN)}
    assert 3.5 < starts["hurry"] < starts["ache"] and .5 < float(re.search(r"ache: ([\d.]+) \*", SHOWN).group(1)) < .85          # không lan hết bề dày
    muscle, starved = "Left ventricular myocardium", "Ischaemic myocardium"
    assert seen["tired"] == ["Atheroma, lipid core", muscle, starved, muscle, "Left ventricular cavity", "Epicardial fat", "Coronary artery wall", "Intramural coronary branch"]
    assert starved not in seen["rested"] and seen["rested"][2] == muscle


def test_the_coronary_story_explains_the_chest_pain():
    shown = {key for key, story in mechanism.STORIES.items() if any("mach-vanh" in beat.scenes.split() for beat in story.beats)}
    first = mechanism.STORIES["coronary_disease"].beats[0]
    assert shown == {"coronary_disease"} and "đau ngực" in first.then and {"uren", "jeremias"} <= set(mechanism.STORIES["coronary_disease"].sources)
