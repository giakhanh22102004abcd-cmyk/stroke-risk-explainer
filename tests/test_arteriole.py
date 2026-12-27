"""Động mạch nhỏ phóng to: hẹp lại đúng mức suy ra từ số đo trên người, và chỗ nào chưa có số đo thì không ghi số."""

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
STEP = SCENE[SCENE.index("{key: 'mach-co'"):].split("\n        // ---")[0]
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [Math.hypot(at.x, at.z), at.y, size.x]; });
const out = {};
for (const [key, narrow, alarm] of [['healthy', 0, .2], ['tight', 1, .2], ['tense', 1, 1]]) {
  const it = new StrokeMechanismParts.Arteriole(T); out[key] = {frames: []};
  for (let t = 0; t < 6; t += .5) { it.step(t, .5, {narrow, alarm, speed: 1}, 0); out[key].frames.push({reds: read(it.reds), puffs: read(it.puffs), beads: read(it.beads)}); }
  Object.assign(out[key], {inner: it.u.uIn.value, outer: it.u.uOut.value, mark: it.mark.visible, names: it.names.map(([, text, pro]) => [text, pro])});
  const shell = it.names.filter(([mesh]) => mesh.userData.shell).map(([mesh]) => mesh), reds = it.reds, tap = list => it.name({intersectObjects: () => list.map(([object, ...p]) => ({object, point: it.group.localToWorld(new T.Vector3(...p))}))});
  out[key].taps = [tap([[shell[0], 0, .3, .224], [shell[1], 0, .3, .175], [reds, 0, .3, 0]]), tap([[shell[0], 0, -.3, .224]]), tap([[shell[0], 0, .3, .224], [shell[1], 0, .3, -.175]])].map(it => it && it.pro);
}
process.stdout.write(JSON.stringify(out));
"""
UNIT = 200.0                                                   # một đơn vị của cảnh này là 200 µm


@pytest.fixture(scope="module")
def pipe() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_the_wall_is_as_thick_as_measured(pipe):
    """Ritt 2008: bề dày thành so với lòng mạch 0,28 ở người khoẻ, 0,36 ở người tăng huyết áp, lượng thành mạch như nhau. Từ đó mới ra mức hẹp và sức cản."""
    healthy, tight = pipe["healthy"], pipe["tight"]
    assert healthy["outer"] / healthy["inner"] - 1 == pytest.approx(.28, abs=.002) and tight["outer"] / tight["inner"] - 1 == pytest.approx(.36, abs=.002)
    assert tight["outer"] ** 2 - tight["inner"] ** 2 == pytest.approx(healthy["outer"] ** 2 - healthy["inner"] ** 2, rel=1e-6)
    bore = tight["inner"] / healthy["inner"]
    assert .1 < 1 - bore < .2 and "Lòng mạch hẹp đi hơn 1/10" in STEP
    assert 1.6 < bore ** -4 < 2 and "Máu khó đi gần gấp đôi" in STEP                          # định luật Poiseuille: sức cản tỉ lệ nghịch với luỹ thừa bốn của bán kính
    slow = float(re.search(r"speed: mix\(mix\(1, ([\d.]+),", STEP).group(1))
    assert slow == pytest.approx(bore ** 4, abs=.02)                                            # tim chưa đẩy mạnh hơn thì máu chậm lại đúng chừng ấy
    assert re.search(r"span\(t, 3\.4, 5\.6\)\), 1, span\(t, 7\.4, 8\.8\)\), press: mix\(\.02, \.14, span\(t, 7\.4, 8\.8\)\)", STEP)      # máu chảy lại như cũ chỉ khi tim đẩy mạnh hơn
    assert not healthy["mark"] and tight["mark"]                                                # vạch lòng mạch lúc khoẻ chỉ hiện khi đã hẹp


def test_everything_stays_where_it_belongs(pipe):
    red = float(re.search(r"class Arteriole.*?redcell\(T, ([\d.]+)\)", VESSEL, re.S).group(1))
    assert red * 2 * UNIT == pytest.approx(7.8, abs=.3)
    for key, state in pipe.items():
        for frame in state["frames"]:
            assert max(r for r, y, size in frame["reds"]) + red < state["inner"] + .001, key                # hồng cầu không xuyên qua thành mạch
            assert min(r for r, y, size in frame["beads"]) > state["outer"], key                          # dây thần kinh nằm ngoài lớp cơ
            assert all(r > state["outer"] for r, y, size in frame["puffs"] if size > .1), key


def test_an_alarmed_nerve_releases_more(pipe):
    """Trầm cảm: ở một phần người bệnh, thần kinh giao cảm hoạt động rất mạnh (Barton 2007). Hình phải cho thấy khác hẳn lúc thường."""
    seen = {key: np.mean([sum(size > .1 for r, y, size in frame["puffs"]) for frame in state["frames"]]) for key, state in pipe.items()}
    assert seen["tense"] > 3 * seen["healthy"] and seen["tight"] == pytest.approx(seen["healthy"], abs=3)


def test_a_tap_goes_through_the_opened_wall(pipe):
    assert pipe["healthy"]["taps"] == ["Red blood cell", "Vascular smooth muscle cell", "Endothelium"]
    assert all(text and pro for text, pro in pipe["healthy"]["names"]) and len(pipe["healthy"]["names"]) == 10


def test_numbers_only_where_they_were_measured():
    """Tăng huyết áp có số đo trên người. Rượu bia và trầm cảm thì chưa, nên nhãn không có con số nào và câu phải nói "có lẽ", "có thể"."""
    shown = {key: next(beat for beat in story.beats if "mach-co" in beat.scenes.split()) for key, story in mechanism.STORIES.items() if any("mach-co" in beat.scenes.split() for beat in story.beats)}
    assert set(shown) == {"hypertension", "depression", "heavy_drinking"}
    own = STEP[STEP.index("const tense"):]
    assert not re.search(r"\d", " ".join(re.findall(r"\[(?:'([^']+)'|text), onArm", own))) and not re.search(r"\d", " ".join(re.findall(r"tense\([\d.]+, '([^']+)'", own)))
    assert "có thể" in shown["depression"].then and "Có lẽ" in shown["heavy_drinking"].then
    assert {"ritt", "park"} <= set(mechanism.STORIES["hypertension"].sources) and "barton" in mechanism.STORIES["depression"].sources and "husain" in mechanism.STORIES["heavy_drinking"].sources
