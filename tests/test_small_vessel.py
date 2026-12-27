"""Mạch nhỏ trong não, phóng to 1.000 lần: cơ trơn mục dần rồi thành rách ra, hoặc thành dày lên rồi lòng mạch tắc."""

import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
VESSEL = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
BURST, SHUT = (SCENE[SCENE.index("{key: '" + key + "'"):].split("\n\n")[0].split("\n        {key: '")[0] for key in ("nho-vo", "nho-tac"))
UNIT = 100.0                                                 # một đơn vị của hai cảnh này là 100 µm
WIDTH, WALL = (float(re.search(rf"\b{name} = ([\d.]+)", VESSEL[VESSEL.index("const WIDTH = "):]).group(1)) for name in ("WIDTH", "WALL"))
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [at.x, at.y, at.z, size.x]; }).filter(p => p[3] > .3);
const it = new StrokeMechanismParts.Perforator(T), rest = {waste: 0, thick: 0, shut: 0, tear: 0, spill: 0, starve: 0, flown: 0}, wide = mesh => { mesh.geometry.computeBoundingBox(); const b = mesh.geometry.boundingBox; return b.max.x - b.min.x; };
const out = {red: wide(it.reds), names: it.names.map(([, text, pro]) => [text, pro]), inside: [], spilt: []};
for (const flown of [.1, .5, .9]) { it.step(1, {...rest, flown}); out.inside.push(...read(it.reds)); }
it.step(1, {...rest, flown: .5, waste: 1}); out.before = read(it.spilt).length; it.step(1, {...rest, flown: .5, waste: 1, tear: 1, spill: 1}); out.spilt = read(it.spilt);
it.step(1, {...rest, flown: .9, waste: 1, thick: 1, shut: .8, starve: 1}); out.plug = it.stop.visible; out.beyond = read(it.reds).filter(p => p[1] > -.4).length; it.step(1, {...rest, flown: .5}); out.open = it.stop.visible;
const point = (x, y) => { const hit = it.name({intersectObjects: list => [...list].reverse().filter(mesh => mesh.visible && mesh.geometry.type === 'BufferGeometry').map(object => ({object, point: new T.Vector3(x, y, 0)}))}); return hit && hit.pro; };
out.tap = [point(0, -1.2), point(.50, -1.2), point(1.4, -1.2)]; it.step(1, {...rest, flown: .5, waste: 1, tear: 1, spill: 1}); out.tapped = [point(.50, -1.6), point(1.36, -.30)];
process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def seen() -> dict:
    if not shutil.which("node"):
        pytest.skip("cần Node.js để chạy phần 3D")
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def starts(scene: str, name: str) -> float:
    return float(re.search(rf"\b{name}: (?:[\d.]+ \* )?span\(t, ([\d.]+)", scene).group(1))


def test_sizes_are_those_of_a_deep_perforating_artery(seen):
    assert 7 < seen["red"] * UNIT < 8 and 60 < 2 * WIDTH * UNIT < 120 and 10 < WALL * UNIT < 25


def test_the_wall_gives_way_near_the_fork(seen):
    """Takebayashi 1983: 46 trong 48 mạch vỡ có cơ trơn teo, ở chỗ chia nhánh hoặc gần đó; chỉ 2 mạch vỡ từ túi phình."""
    fork, weak = (float(re.search(rf"\b{name} = \[[\d.]+, (-?[\d.]+)\]", VESSEL).group(1)) for name in ("FORK", "WEAK"))
    assert 0 < fork - weak < .6
    assert starts(BURST, "waste") < starts(BURST, "tear") < starts(BURST, "spill")          # mục trước, rách sau, rồi máu mới ra
    assert seen["before"] == 0 and len(seen["spilt"]) > 150 and all(p[0] > WIDTH + WALL * .5 for p in seen["spilt"])


def test_blood_stays_inside_until_then(seen):
    assert len(seen["inside"]) > 300
    for x, y, z, _ in seen["inside"]:
        if y < .1:                                             # thân mạch, chưa tới chỗ chia nhánh
            assert (x * x + z * z) ** .5 < WIDTH, (x, y, z)


def test_the_other_way_is_a_thick_wall_and_a_closed_lumen(seen):
    narrow = sum(float(part) for part in re.findall(r"([\d.]+) \* span\(t", re.search(r"shut: (.*?), starve", SHUT).group(1)))
    assert 0 < 1 - .16 - narrow < .06 and "1. - .16 * uThick - uShut" in VESSEL
    assert seen["plug"] and not seen["open"] and seen["beyond"] == 0          # tắc rồi thì phía sau không còn máu
    assert starts(SHUT, "thick") < starts(SHUT, "shut") < starts(SHUT, "starve") and "tear" not in SHUT and "thick" not in BURST


def test_the_right_stories_show_the_right_one(seen):
    shown = {name: {key for key, story in mechanism.STORIES.items() if any(name in beat.scenes.split() for beat in story.beats)} for name in ("nho-vo", "nho-tac")}
    assert shown == {"nho-vo": {"bleeding", "heavy_drinking"}, "nho-tac": {"lacunar"}}
    assert all("takebayashi" in mechanism.STORIES[key].sources for key in shown["nho-vo"])
    assert {"Endothelium", "Red blood cell", "Extravasated blood", "Occlusion"} <= {pro for _, pro in seen["names"]}


def test_a_tap_names_the_place_not_the_whole_picture(seen):
    """Mặt cắt là một tấm phẳng: bấm vào lòng mạch, thành mạch, vũng máu hay mô não phải ra bốn tên khác nhau."""
    assert seen["tap"] == ["Endothelium", "Tunica media, smooth muscle", "Putamen"] and seen["tapped"] == ["Hyalinised media", "Haematoma"]
