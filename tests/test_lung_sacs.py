"""Túi phổi phóng to: kích thước như phổi người, và chất độc chỉ vào máu khi đã qua vách."""

from __future__ import annotations

import ast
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
STEP = SCENE[SCENE.index("{key: 'phe-nang'"):].split("\n        // ---")[0]
UNIT = 200.0                                                   # một đơn vị của cảnh này là 200 µm
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), p = new T.Vector3(), o = new T.Vector3();
const it = new StrokeMechanismParts.Alveoli(T, {uNet: {value: null}, uTime: {value: 0}}), axis = it.spot(new T.Vector3(), 0, 1).sub(it.spot(o, 0)).clone(), along = it.spot(new T.Vector3(), 1).sub(o).clone();
const read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); p.copy(at).sub(o); return [p.dot(axis), p.dot(along), at.z, size.x]; }), out = {half: it.half, names: it.names.map(([, text, pro]) => [text, pro]), frames: {}, enter: {}};
for (const kind of ['smoke', 'dust', 'inflame']) { out.frames[kind] = []; for (let t = 0; t < 14; t += .5) { it.step(t, {tar: 1, broken: 0, coarse: 1}, [kind]); out.frames[kind].push({motes: read(it.foes.get(kind)), reds: read(it.reds)}); } out.enter[kind] = it.foes.get(kind).userData.items.map(({enter, size}) => [enter, size]); }
process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def sacs() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def number(name: str) -> float:
    return float(re.search(rf"\b{name} = ([\d.]+)", VESSEL).group(1))


def test_sizes_are_those_of_a_human_lung():
    """Ochs 2004: một túi 4,2 triệu µm³, tức rộng khoảng 200 µm. Knudsen 2018: lớp ngăn không khí với máu dày khoảng 2 µm."""
    wide = (6 * 4.2e6 / math.pi) ** (1 / 3)
    cups = ast.literal_eval(re.search(r"CUPS = (\[\[.*?\]\]);", VESSEL).group(1))[:int(number("SACS"))]
    nearest = [min(math.dist(a, b) for b in cups if b is not a) * UNIT for a in cups]
    assert wide == pytest.approx(200, abs=1) and all(.8 * wide < gap < 1.15 * wide for gap in nearest)
    assert (number("SEPTUM") / 2 - number("BLOOD")) * UNIT == pytest.approx(2.2, abs=.3) and "Vách dày 2 phần nghìn mm" in STEP
    assert 7 < number("BLOOD") * 2 * UNIT < 10                                                   # mao mạch chỉ vừa một hồng cầu


def test_what_is_breathed_in_must_cross_the_wall(sacs):
    blood, skin = number("BLOOD"), number("SEPTUM") / 2
    for kind, frames in sacs["frames"].items():
        inside = 0
        for frame in frames:
            for (off, along, z, size), (enter, _) in zip(frame["motes"], sacs["enter"][kind]):
                if size > .05 and abs(off) < blood and abs(along) < sacs["half"] and abs(z) < blood:
                    assert enter, kind                                                              # hạt đậu lại trong túi thì không bao giờ nằm trong máu
                    inside += 1
            assert all(abs(off) + .0185 < skin and abs(z) < blood for off, along, z, size in frame["reds"] if size > .05), kind
        assert inside > len(frames), kind


def test_only_the_smallest_dust_gets_into_the_blood(sacs):
    """Miller 2017: hạt càng nhỏ càng dễ vào máu. Hạt đi qua vách phải là những hạt nhỏ nhất."""
    through, stay = ([size for enter, size in sacs["enter"]["dust"] if enter is kind] for kind in (True, False))
    assert max(through) < min(stay) and "Hạt nhỏ nhất lọt vào máu" in STEP
    assert all(text and pro for text, pro in sacs["names"]) and {"Alveolar macrophage", "Alveolar septum", "Red blood cell"} <= {pro for _, pro in sacs["names"]}


def test_only_the_diseased_lung_has_broken_walls():
    """Vách vỡ là của phổi tắc nghẽn mạn. Người hút thuốc hay hít bụi thấy túi phổi còn nguyên."""
    assert STEP.count("broken: ") == 1 and STEP.index("copd: {") < STEP.index("broken: ") and "Vách vỡ" in STEP
    shown = {key for key, story in mechanism.STORIES.items() if any("phe-nang" in beat.scenes.split() for beat in story.beats)}
    assert shown == {"smoking", "air", "copd"} and all(mechanism.STORIES[key].beats[0].then for key in shown)
    assert "knudsen" in mechanism.STORIES["smoking"].sources and "miller" in mechanism.STORIES["air"].sources and "gan" in mechanism.STORIES["copd"].sources
