"""Đảo tụy phóng to: tỉ lệ tế bào, cỡ và phần mất đi phải như đã đo trên người; insulin chỉ ra từ tế bào beta còn sống."""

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
MODEL = VESSEL[VESSEL.index("class Islet"):].split("class Thrombus")[0]
ISLET = SCENE[SCENE.index("{key: 'dao-tuy'"):].split("\n        // ")[0]
UNIT = 100.0                                                   # một đơn vị của cảnh này là 100 µm
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), islet = new StrokeMechanismParts.Islet(T);
const read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [at.x, at.y, at.z, size.x]; }), shown = mesh => read(mesh).filter(p => p[3] > .5);
const wide = mesh => { mesh.geometry.computeBoundingSphere(); return mesh.geometry.boundingSphere.radius; }, pipes = islet.lines.map(line => line.getSpacedPoints(400).map(p => [p.x, p.y, p.z]));
const out = {cells: islet.cells.map(({at, r, kind, fate}) => ({at, r, kind, fate})), pipes, red: wide(islet.reds), frames: {}, drops: islet.drops.map(({fate, from}) => ({fate, from}))};
for (const waned of [0, .35, .7, 1]) out.frames[waned] = Array.from({length: 8}, (_, t) => { islet.step(t * 1.3, {waned}); return {keys: shown(islet.keys).length, sugar: shown(islet.sugar).length, reds: read(islet.reds).map(p => p.slice(0, 3))}; });
out.names = islet.names.map(([, text, pro]) => [text, pro]); process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def seen() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def mean(frames: list[dict], name: str) -> float:
    return sum(frame[name] for frame in frames) / len(frames)


def test_the_islet_is_as_wide_as_a_human_one(seen):
    """Ionescu-Tirgoviste 2015: đảo tụy của người rộng trung bình 109 µm."""
    axes = [float(part) for part in re.search(r"ISLET = \{wide: \[([^\]]+)\]", VESSEL).group(1).split(",")]
    assert 2 * UNIT * sum(axes) / 3 == pytest.approx(108.9, rel=.05)
    assert all(9 < 2 * UNIT * cell["r"] < 14 for cell in seen["cells"])


def test_the_three_kinds_of_cells_are_mixed_as_measured(seen):
    """Cabrera 2006: khoảng 55% beta, 38% alpha, 8 đến 12% delta; nằm xen lẫn, không có lõi toàn tế bào beta."""
    cells = seen["cells"]
    share = [sum(cell["kind"] == kind for cell in cells) / len(cells) for kind in range(3)]
    assert share[0] == pytest.approx(.55, abs=.01) and share[1] == pytest.approx(.38, abs=.02) and .07 < share[2] < .12
    touching = [any(other is not cell and other["kind"] and math.dist(other["at"], cell["at"]) < 1.25 * (other["r"] + cell["r"]) for other in cells) for cell in cells if cell["kind"] == 0]
    assert sum(touching) / len(touching) > .85


def test_beta_cells_are_lost_step_by_step(seen):
    """Rahier 2008: bệnh trên 15 năm thì ít hơn 54%. Tế bào alpha và delta không mất."""
    beta = [cell["fate"] for cell in seen["cells"] if cell["kind"] == 0]
    dying = sorted(fate for fate in beta if fate < 1)
    assert len(dying) / len(beta) == pytest.approx(.54, abs=.01) and all(cell["fate"] > 1 for cell in seen["cells"] if cell["kind"])
    assert max(b - a for a, b in zip(dying, dying[1:])) < .05 and dying[-1] + .24 <= 1                   # mất dần từng tế bào, và mất xong thì cảnh mới dừng
    assert "sau 15 năm còn khoảng một nửa" in ISLET and "54%" in mechanism.SOURCES["rahier"][0]


def test_insulin_comes_only_from_living_beta_cells(seen):
    homes = [cell for cell in seen["cells"] if cell["kind"] == 0]
    for drop in seen["drops"]:
        nearest = min(homes, key=lambda cell: math.dist(cell["at"], drop["from"]))
        assert nearest["fate"] == drop["fate"] and math.dist(nearest["at"], drop["from"]) < 1.4 * nearest["r"]
    keys, sugar = ([mean(seen["frames"][waned], name) for waned in ("0", "0.35", "0.7", "1")] for name in ("keys", "sugar"))
    assert keys == sorted(keys, reverse=True) and .25 < keys[-1] / keys[0] < .65                          # ít đi, không phải hết hẳn
    assert sugar[0] == sugar[1] < sugar[2] < sugar[3] and sugar[3] > 2.5 * sugar[0]                       # mất tế bào trước, đường dồn lại sau


def test_blood_stays_inside_the_capillaries(seen):
    tube = float(re.search(r"new T\.TubeGeometry\(line, 120, ([\d.]+), 10\)", MODEL).group(1))
    assert 3.4 < UNIT * seen["red"] < 4 and seen["red"] < tube and 7 < 2 * UNIT * tube < 10               # hồng cầu rộng 7 đến 8 µm, mao mạch vừa đủ cho nó qua
    points = [point for pipe in seen["pipes"] for point in pipe]
    for frames in seen["frames"].values():
        for place in frames[3]["reds"][::4]:
            assert min(math.dist(place, point) for point in points) < .012
    for cell in seen["cells"]:                                                                            # không tế bào nào nằm chắn giữa lòng mạch
        assert min(math.dist(cell["at"], point) for point in points) > 1.05 * cell["r"]


def test_the_scene_says_each_thing_after_it_happens():
    start = {name: float(re.search(rf"\b{name}: span\(t, ([\d.]+)", ISLET).group(1)) for name in ("isle", "waned")}
    told = {text: float(at) for text, at in re.findall(r"\['([^']+)', inIsle\([^)]*\)\), '[lr]', '[^']+', ([\d.]+)", ISLET)}
    green, half, sugar = (next(at for text, at in told.items() if word in text) for word in ("Tế bào xanh", "Típ 2", "Đường"))
    assert start["isle"] < green < start["waned"] < half < sugar
    story = mechanism.STORIES["diabetes"]
    order = " ".join(beat.scenes for beat in story.beats).split()
    assert order.index("dao-tuy") + 1 == order.index("cua-duong") and "dao-tuy" in mechanism.CLOSER       # thiếu insulin trước, cơ mở ít cửa sau; bản ngắn bỏ cảnh này
    assert {"cabrera", "rahier"} <= set(story.sources)
    assert [key for key, other in mechanism.STORIES.items() if any("dao-tuy" in beat.scenes.split() for beat in other.beats)] == ["diabetes"]


def test_everything_in_the_picture_has_a_name(seen):
    assert all(text and pro for text, pro in seen["names"]) and len(seen["names"]) >= 9
