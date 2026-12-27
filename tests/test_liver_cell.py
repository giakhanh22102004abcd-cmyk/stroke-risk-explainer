"""Tế bào gan phóng to: ít tay bắt mỡ thì mỡ xấu ở lại trong máu; có thuốc thì khác đi đúng bằng số đo trên gan người."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import numpy as np
import pytest

from stroke_advisor import mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
VESSEL = (MECHANISM_DIR / "vessel.js").read_text(encoding="utf-8")
CAUSE, CARE = (SCENE[SCENE.index("{key: '" + key + "'"):].split("\n        {key:")[0].split("\n        // ---")[0] for key in ("gan-don", "gan-mo"))
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [at.x, at.y, at.z, size.x]; });
const it = new StrokeMechanismParts.Hepatocyte(T), out = {names: it.names.map(([, text, pro]) => [text, pro]), floor: it.free.map(p => p.y)};
for (const [key, grip, load] of [['few', 5 / 14, 1], ['treated', 1, .61], ['none', 0, 1]]) { out[key] = []; for (let t = 0; t < 12; t += .4) { it.step(t, {grip, load}); out[key].push({fats: read(it.fats), hands: read(it.hands), sacks: read(it.sacks), pits: it.u.uPits.value.map(p => p.z)}); } }
process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def cell() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def drawn(items) -> int:
    return sum(item[3] > .5 for item in items)


def test_treatment_changes_exactly_what_was_measured(cell):
    """Reihnér 1990, mẫu gan của người uống pravastatin 3 tuần: thụ thể tăng 180%, mỡ xấu trong máu giảm 39%."""
    free = int(re.search(r"FREE = (\d+)", VESSEL).group(1))
    hands = {key: max(drawn(frame["hands"]) for frame in cell[key]) for key in ("few", "treated")}
    assert hands["treated"] / hands["few"] == pytest.approx(2.8, abs=.01)
    left = {key: np.mean([drawn(frame["fats"][:free]) for frame in cell[key]]) for key in ("few", "treated")}
    assert 1 - left["treated"] / left["few"] == pytest.approx(.39, abs=.01)
    assert "grip: mix(5, 14," in CARE and "load: mix(1, .61," in CARE and "grip: 5 / 14, load: 1})}" in CARE
    assert "gần gấp 3" in CARE and "giảm 4 phần 10" in CARE and "+180%" in CARE and "−39%" in CARE
    assert not re.search(r"\['[^']*\d", CAUSE)                                                    # đoạn nguyên nhân chưa có số đo trên người bệnh, nên nhãn không ghi số


def test_only_a_hand_can_take_the_fat_in(cell):
    """Không còn tay bắt thì không hố nào lõm, không túi nào chìm vào: mỡ chỉ trôi qua."""
    free = int(re.search(r"FREE = (\d+)", VESSEL).group(1))
    assert all(not drawn(frame["hands"]) and not any(frame["pits"]) and not any(sack[3] > 1e-3 for sack in frame["sacks"]) and not drawn(frame["fats"][free:]) for frame in cell["none"])
    swallowed = {key: sum(sum(sack[3] > .02 for sack in frame["sacks"]) for frame in cell[key]) for key in ("few", "treated")}
    assert swallowed["treated"] > 2 * swallowed["few"] > 0
    assert min(cell["floor"]) > .04                                                              # hạt trôi trong máu không chui vào tế bào


def test_sizes_are_true_to_life(cell):
    """Một đơn vị là 1 µm. Hạt mỡ xấu là đĩa dẹt 21,4 × 12,1 nm, đo bằng kính hiển vi điện tử lạnh (van Antwerpen 1994)."""
    wide, thick = (float(part) * 2 * 1000 for part in re.search(r"LDL = \[([\d.]+), ([\d.]+)\]", VESSEL).groups())
    assert wide == pytest.approx(21.4, abs=1.3) and thick == pytest.approx(12.1, abs=1.1)
    assert max(sack[3] for frame in cell["treated"] for sack in frame["sacks"]) * 2 * 1000 == pytest.approx(82, abs=3)
    assert all(text and pro for text, pro in cell["names"]) and {"LDL receptor", "LDL particle", "Endocytic vesicle", "Lysosome"} <= {pro for _, pro in cell["names"]}


def test_the_story_says_where_it_comes_from():
    story = mechanism.STORIES["high_cholesterol"]
    assert [key for key, other in mechanism.STORIES.items() if any("gan-" in beat.scenes for beat in other.beats)] == ["high_cholesterol"]
    assert story.beats[0].scenes == "high_cholesterol gan-don" and story.beats[-1].scenes == "gan-mo chan-lai" and {"goldstein", "reihner", "mustad"} <= set(story.sources)
