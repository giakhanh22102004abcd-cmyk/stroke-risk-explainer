"""Tế bào não phóng to 2.000 lần: kích thước như người thật, hết máu thì hỏng đúng thứ tự, và máu về sớm thì chỉ những tế bào chưa chết mới sống lại."""

import json
import re
import shutil
import subprocess
from statistics import fmean

import pytest

from stroke_advisor import mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
VESSEL = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
STARVED, SAVED = (SCENE[SCENE.index("{key: '" + key + "'"):].split("\n        {key: '")[0].split("\n\n        //")[0] for key in ("te-bao", "te-bao-ve"))
UNIT = 50.0                                                  # một đơn vị của hai cảnh này là 50 µm
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [at.x, at.y, at.z, size.x]; });
const it = new StrokeMechanismParts.Neurons(T, {value: 0}), web = it.names[0][0].geometry, cell = web.attributes.cell.array, spot = web.attributes.position.array, out = {fibres: [], bodies: {}, finite: spot.every(Number.isFinite), index: web.index.array.reduce((a, b) => Math.max(a, b), 0) < spot.length / 3};
for (let i = 0; i < cell.length / 4; i += 1) { const [, wide, doom, kind] = cell.subarray(i * 4, i * 4 + 4); if (kind < .5) out.fibres.push([+wide.toFixed(4), +doom.toFixed(3)]); else (out.bodies[doom.toFixed(2)] = out.bodies[doom.toFixed(2)] || []).push([spot[i * 3], spot[i * 3 + 1]]); }
out.spines = it.names.find(([, , pro]) => pro === 'Dendritic spine')[0].count; out.length = it.line.getLength(); const sick = {dry: 1, ran: 4, mute: 1, bead: 1, gone: .6}, well = {dry: 0, ran: 2, mute: 0, bead: 0, gone: 0};
it.step(1, well); out.air = read(it.air).filter(p => p[3] > .1).length; const before = read(it.reds); it.step(3, {...well, ran: 4}); out.moved = read(it.reds).filter((p, i) => Math.hypot(p[0] - before[i][0], p[1] - before[i][1], p[2] - before[i][2]) > .02).length;
it.step(5, sick); out.airSick = read(it.air).filter(p => p[3] > .1).length; const stopped = read(it.reds); it.step(9, sick); out.movedSick = read(it.reds).filter((p, i) => Math.hypot(p[0] - stopped[i][0], p[1] - stopped[i][1], p[2] - stopped[i][2]) > 1e-6).length;
const near = read(it.reds).map(p => { let far = 9; for (let t = 0; t <= 1; t += 1 / 400) { it.line.getPoint(t, at); far = Math.min(far, Math.hypot(at.x - p[0], at.y - p[1], at.z - p[2])); } return far; }); out.off = Math.max(...near); out.count = it.reds.count; out.names = it.names.map(([, text, pro]) => [text, pro]); process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def seen() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def starts(scene: str, name: str) -> float:
    return float(re.search(rf"\b{name}: (?:[\d.]+ \* |1 - )?(?:span\(t, |mix\([\d., ]+span\(t, )([\d.]+)", scene).group(1))


CORTEX = [(float(r), float(doom)) for r, doom in re.findall(r"r: ([\d.]+), doom: ([\d.]+)", VESSEL)]


def test_sizes_are_those_of_a_human_brain_cell(seen):
    """Deitcher 2017: 5,6 chùm sợi nhánh quanh gốc, sợi dày trung bình 0,76 µm (cả cây; ở gốc thì dày hơn). Smith 2019: mao mạch rộng 6,2 ± 1,3 µm."""
    assert seen["finite"] and seen["index"]
    wide = [2 * radius * UNIT for radius, doom in seen["fibres"] if doom in (.5, .95)]           # hai tế bào ở gần
    assert .76 < fmean(wide) < 2.5 and max(wide) < 16
    assert abs(float(re.search(r"CAPILLARY = ([\d.]+)", VESSEL).group(1)) * 2 * UNIT - 6.23) < .2
    assert "length: 5}, (_, k)" in VESSEL and all(16 <= 2 * r * UNIT <= 24 for r, _ in CORTEX) and seen["spines"] > 300
    assert seen["off"] < .01 and 6 < seen["length"] * UNIT / seen["count"] < 14            # hồng cầu đi hàng một, giữa lòng mạch, cách nhau chừng 10 µm


def test_no_blood_means_no_oxygen_and_no_flow(seen):
    assert seen["air"] > 60 and seen["airSick"] == 0 and seen["moved"] == seen["count"] and seen["movedSick"] == 0


def test_the_cell_fails_in_the_right_order():
    """Máu ngừng, rồi tín hiệu tắt, rồi sợi nhánh nổi hạt (hai thứ này còn hồi được), sau cùng mới chết (Murphy 2008, Zhang 2005)."""
    order = [starts(STARVED, name) for name in ("dry", "mute", "bead", "gone")]
    assert order == sorted(order) and order[0] >= 2.5
    dead = float(re.search(r"gone: ([\d.]+) \* span", STARVED).group(1))
    assert {doom for _, doom in CORTEX if doom < dead} == {.5, .22} and {doom for _, doom in CORTEX if doom > dead} == {.95, .75, .85}            # có tế bào chết, có tế bào chỉ im lặng
    for label in ("Đen: đã chết", "Tím: còn sống, nhưng đã im lặng", "Mao mạch: máu ngừng tới"):
        assert label in STARVED


def test_early_blood_saves_only_what_is_still_alive():
    half, late = SAVED.split("pair: {")
    kept = float(re.search(r"gone: ([\d.]+)\}", half).group(1)); lost = float(re.search(r"gone: mix\([\d.]+, ([\d.]+)", late).group(1))
    assert {doom for _, doom in CORTEX if doom < kept} == {.22} and all(doom < lost for _, doom in CORTEX)           # về sớm: mất một; về muộn: mất hết
    back = [starts(half, name) for name in ("dry", "bead", "mute")]
    assert back == sorted(back) and back[0] >= 3 and starts(late, "gone") >= 3 and "dry: 1, mute: 1, bead: 1" in late


def test_every_large_vessel_story_shows_the_cells_and_the_number():
    films = [*mechanism.STORIES.items(), ("together", mechanism.TOGETHER)]
    shown = {key for key, story in films if any("te-bao" in beat.scenes.split() for beat in story.beats)}
    assert {key for key, _ in films} - shown == {"bleeding", "heavy_drinking", "lacunar"}            # vỡ mạch và tắc mạch nhỏ: không phải con số này
    for key, story in films:
        said = [beat for beat in story.beats if "2 triệu tế bào" in beat.say]
        assert len(said) == (key in shown) and all(beat.scenes.split()[:2] == ["thieu-mau", "te-bao"] for beat in said), key
    assert mechanism.RESCUE.beats[-1].scenes == "te-bao-ve song-lai" and "zhang" in mechanism.RESCUE.sources
    assert "khoảng 2 triệu tế bào não" in mechanism.signs_html() and any("Saver" in cite for _, cite, _ in mechanism.COMMON_SOURCES)


def test_every_part_has_a_name(seen):
    assert {"Pyramidal neuron", "Dendritic spine", "Cortical capillary", "Red blood cell", "Oxygen"} <= {pro for _, pro in seen["names"]} and all(text for text, _ in seen["names"])


def test_the_film_length_is_added_up_not_guessed():
    player = (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
    assert "scene.secondsOf(name, key)" in player and "'khoảng 1 phút'" not in player
