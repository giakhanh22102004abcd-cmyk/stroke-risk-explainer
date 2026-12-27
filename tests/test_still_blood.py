"""Máu đứng yên trong tiểu nhĩ, phóng to 4.000 lần: hồng cầu dính thành chồng, sợi tơ dệt lưới giữ lại, và thuốc chống đông chỉ đụng tới sợi tơ."""

import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
VESSEL = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
STILL, DRUG = (SCENE[SCENE.index("{key: '" + key + "'"):].split("\n        {key: '")[0] for key in ("mau-dung", "chong-dong"))
UNIT = 25.0                                                  # một đơn vị của hai cảnh này là 25 µm
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [at.x, at.y, at.z, size.x]; });
const it = new StrokeMechanismParts.StillBlood(T), wide = mesh => { mesh.geometry.computeBoundingBox(); const b = mesh.geometry.boundingBox; return b.max.x - b.min.x; };
const near = list => { const gaps = list.map((a, i) => Math.min(...list.map((b, k) => i === k ? 9 : Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])))).sort((a, b) => a - b); return gaps[gaps.length >> 1]; };
const out = {wide: [it.kept, it.specks, it.coat].map(wide), held: it.kept.count, cells: it.kept.count + it.reds.count, names: it.names.map(([, text, pro]) => [text, pro])};
const see = (time, state) => { it.step(time, state); return [...read(it.kept), ...read(it.reds)]; };
out.loose = near(see(1, {drift: .6, piled: 0, woven: 0})); const rest = see(5, {drift: 2.2, piled: 1, woven: 0}); out.piled = near(rest);
out.moved = Math.max(...see(9, {drift: 2.2, piled: 1, woven: 1}).map((p, i) => Math.hypot(p[0] - rest[i][0], p[1] - rest[i][1], p[2] - rest[i][2]))); out.dark = it.kept.material.color.r;
it.step(9, {drift: 2.4, piled: 1, woven: .12}); out.bright = it.kept.material.color.r;
const knit = it.group.children.find(mesh => mesh.geometry.attributes.knit).geometry, first = [], last = []; for (let i = 0; i < knit.attributes.knit.count; i += 1) (knit.attributes.knit.getX(i) < .15 ? first : last).push(knit.attributes.position.getX(i)); const mean = list => list.reduce((a, b) => a + b, 0) / list.length; out.from = [mean(first), mean(last)];
process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def seen() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_cells_have_human_sizes(seen):
    """Hồng cầu rộng 7-8 µm, tiểu cầu 2-3 µm, bạch cầu hạt chừng 9-14 µm."""
    red, platelet, white = (size * UNIT for size in seen["wide"])
    assert 7 < red < 8 and 2 < platelet < 3 and 9 < white < 14


def test_slow_blood_makes_stacks(seen):
    """Trong chồng, hai hồng cầu cách nhau chừng bề dày một hồng cầu (2-3 µm); lúc máu còn chảy thì chúng rời nhau."""
    assert 2 < seen["piled"] * UNIT < 3 < 1.5 * 3 < seen["loose"] * UNIT


def test_once_still_the_cells_stay_put_and_the_net_starts_at_the_wall(seen):
    assert seen["moved"] < 1e-6 and seen["from"][0] > seen["from"][1] + .1          # bên phải là thành tim, bên trái là lòng tâm nhĩ
    assert 30 < seen["held"] < seen["cells"] / 2


def test_the_drug_only_slows_the_net(seen):
    """Fatkin 1997: aspirin, heparin, warfarin không làm hồng cầu hết dính nhau. Hai bên chỉ khác ở sợi tơ, và máu bên uống thuốc vẫn trôi."""
    left, right = DRUG.split("pair: {")[1], DRUG.split("pair: {")[0]
    piled = re.findall(r"piled: span\(t, ([\d.]+), ([\d.]+)\)", DRUG)
    assert len(piled) == 2 and piled[0] == piled[1]
    assert "woven: .12 * span(t, 4.4, 9)" in right and "woven: span(t, 4.4, 9)" in left and "drift: slowing(t) + .06" in right and "drift" not in left
    assert seen["bright"] > seen["dark"]
    assert re.search(r"piled: span\(t, 2,", STILL) and float(re.search(r"woven: span\(t, ([\d.]+)", STILL).group(1)) > 3


def test_only_atrial_fibrillation_tells_this(seen):
    """Aspirin là chuyện của tiểu cầu, thuốc chống đông là chuyện của sợi tơ: mỗi bệnh nói đúng thuốc của mình."""
    for name in ("mau-dung", "chong-dong"):
        assert [key for key, story in mechanism.STORIES.items() if any(name in beat.scenes.split() for beat in story.beats)] == [mechanism.AFIB]
    last = mechanism.STORIES[mechanism.AFIB].beats[-1]
    assert "chống đông" in last.say and "tự ngưng" in last.say and "sợi tơ" in last.then and "aspirin" not in (last.say + last.then).lower() and "wysokinski" in mechanism.STORIES[mechanism.AFIB].sources
    assert {"Endocardium", "Atrial myocardium", "Rouleaux", "Fibrin", "Neutrophil", "Platelet"} <= {pro for _, pro in seen["names"]}
