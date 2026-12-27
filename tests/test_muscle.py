"""Sợi cơ và mao mạch phóng to: cỡ đúng như thật, số cửa ra màng đúng như đo được, và đường chỉ vào cơ qua cửa đang mở."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import numpy as np
import pytest

from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
VESSEL = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, it = new StrokeMechanismParts.Muscle(T), m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), CALM = {gate: 8 / 24, sweet: 1, insulin: 0, squeeze: 0, deaf: 0};
const read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [...at.toArray(), Math.abs(m.elements[5]) < 1e-3 ? 0 : 1]; });
const homes = it.fibres.map(({home}) => [home.position.x, home.position.z]), out = {homes, states: {}, names: it.names.map(([, text, pro]) => [text, pro]), ranks: it.doors.map(({rank}) => rank)};
for (const [key, more] of Object.entries({rest: {}, healthy: {gate: 22 / 24, insulin: 1}, ill: {gate: 12 / 24, insulin: 1, deaf: 1}, moving: {gate: 14 / 24, squeeze: 1}})) {
  out.states[key] = [0, 2.3, 4.7, 9.1, 13.9].map(time => { it.step(time, 0, 1, {...CALM, ...more}, true); return {gates: read(it.gates), sugar: read(it.sugar), reds: read(it.reds), keys: read(it.keys), shape: it.shape, cross: it.grains.map(({cross, door}) => cross ? door : -1), y: it.doors.map(d => d.y)}; });
}
it.step(0, 0, 1, CALM, true); it.step(.1, .1, 1, {...CALM, gate: 1}, false); out.moved = read(it.gates); it.step(.1, 0, 0, CALM, true); it.step(.1, 0, 1, {...CALM, gate: 1}, false); out.again = read(it.gates);
process.stdout.write(JSON.stringify(out));
"""
UNIT = 100.0                                                   # một đơn vị của cảnh này là 100 µm


@pytest.fixture(scope="module")
def muscle() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def depth(spots, homes, shape=(1, 1)):
    """Khoảng cách tới trục của sợi cơ gần nhất, tính khi cơ chưa phình ra."""
    spots = np.array(spots, dtype=float)
    return np.min([np.hypot(spots[:, 0] - x, spots[:, 2] - z) for x, z in homes], axis=0) / shape[0]


def number(name: str) -> float:
    return float(re.search(rf"\b{name} = ([\d.]+)", VESSEL).group(1))


def test_everything_has_its_true_size():
    """Mao mạch 5-8 µm, hồng cầu lọt vừa; sợi cơ 10-100 µm; mỗi đốt cơ khoảng 3 µm, đo ở cẳng tay người sống (Llewellyn 2008)."""
    lumen, fibre = number("LUMEN") * 2 * UNIT, number("FIBRE") * 2 * UNIT
    red = max(float(x) for x in re.findall(r"\[([\d.]+), -?[\d.]+\]", VESSEL[VESSEL.index("const cap = [["):].split("\n")[0])) * 0.0285 * 2 * UNIT
    assert 5 < red < lumen < 8 and 10 < fibre < 100
    assert 2.5 < float(re.search(r"v_at\.y / ([\d.]+) \+ v_rod", VESSEL).group(1)) * UNIT < 3.4


def test_the_doors_that_reach_the_membrane_are_those_that_were_measured(muscle):
    """Insulin đưa số cửa ở màng lên 2,8 lần ở người khoẻ, 1,5 lần ở người đái tháo đường (Garvey 1998); vận động lên 1,74 lần (Kennedy 1999)."""
    fibre, homes = number("FIBRE"), muscle["homes"]
    at_wall = {key: [int((depth(frame["gates"], homes, frame["shape"]) > fibre - 1e-3).sum()) for frame in frames] for key, frames in muscle["states"].items()}
    assert all(len(set(counts)) == 1 for counts in at_wall.values())
    rest = at_wall["rest"][0]
    assert at_wall["healthy"][0] / rest == pytest.approx(2.8, abs=0.1) and at_wall["ill"][0] / rest == pytest.approx(1.5, abs=0.1) and at_wall["moving"][0] / rest == pytest.approx(1.74, abs=0.1)
    inside = depth(muscle["states"]["rest"][0]["gates"], homes)
    assert ((inside > fibre - 1e-3) | (inside < fibre - 0.03)).all()                            # không cửa nào mắc giữa chừng
    for part in ("gate: t < 2.7 ? REST_DOORS : t < 6.5 ? 22 / 24 : t < 8.8 ? REST_DOORS : 12 / 24", "gate: t < 3.8 ? REST_DOORS : 14 / 24", "REST_DOORS = 8 / 24"):
        assert part in SCENE


def test_sugar_enters_only_through_an_open_door(muscle):
    """Hạt đường hoặc còn trong lòng mao mạch, hoặc đang đi tới đúng độ cao của một cửa đã ra màng. Cửa còn nằm trong thì không hạt nào đi về phía nó."""
    lumen, fibre, homes = number("LUMEN"), number("FIBRE"), muscle["homes"]
    for key, frames in muscle["states"].items():
        ready = {"rest": 8, "healthy": 22, "ill": 12, "moving": 14}[key]
        crossing = 0
        for frame in frames:
            for (x, y, z, seen), door in zip(frame["sugar"], frame["cross"]):
                if not seen:
                    continue
                if door < 0:
                    assert np.hypot(x, z) < lumen
                    continue
                crossing += 1
                assert muscle["ranks"][door] < ready
                if depth([[x, y, z]], homes, frame["shape"])[0] < fibre + 0.012:                 # đang ở trong cửa hay đã qua cửa: phải ngang độ cao của cửa
                    assert abs(y - frame["y"][door] * frame["shape"][1]) < 0.018, (key, y)
        assert crossing > ready * 5 * 3


def test_a_working_fibre_gets_shorter_and_thicker_but_not_bigger(muscle):
    shapes = np.array([frame["shape"] for frame in muscle["states"]["moving"]])
    assert shapes[:, 1].min() > 0.9 and shapes[:, 1].min() < 0.96 and np.allclose(shapes[:, 0] ** 2 * shapes[:, 1], 1, atol=0.012)
    assert all(frame["shape"] == [1, 1] for frame in muscle["states"]["ill"])


def test_each_half_of_a_split_picture_keeps_its_own_doors(muscle):
    """Khung chia đôi vẽ hai nửa bằng cùng một khối: vẽ nửa trái không được làm cửa của nửa phải giật lùi."""
    assert np.allclose(np.array(muscle["moved"]), np.array(muscle["again"]))
    left = SCENE[SCENE.index("{key: 'co-chay'"):SCENE.index("{key: 'tim-khoe'")]
    assert "sweet: .8}" in left and re.findall(r"sweet: mix\(\.8,", left) == ["sweet: mix(.8,"] * 2      # hai nửa bắt đầu với cùng một lượng đường


def test_every_part_can_be_named(muscle):
    names = dict(muscle["names"])
    assert {"Cửa cho đường vào", "Insulin", "Đường trong máu", "Màng sợi cơ", "Thành mao mạch"} <= set(names) and names["Cửa cho đường vào"] == "GLUT4 glucose transporter" and all(text and pro for text, pro in muscle["names"])
