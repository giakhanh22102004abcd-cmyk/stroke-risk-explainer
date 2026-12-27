"""Bấm một điều là hình chạy ngay: mặt cắt nào câu chuyện cần thì đã dựng sẵn, từng mặt một, trong lúc người xem còn đang đọc."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
CUTS = {"lungHalf": "lungSlice", "half": "kidneySlice"}                                   # trạng thái của cảnh: hàm dựng mặt cắt
RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
const waiting = []; global.requestIdleCallback = run => waiting.push(run);
const watch = stories => {
  const made = [], turns = [], me = Object.assign(Object.create(StrokeMechanism.Mechanism.prototype), {renderer: {compile() {}}, scene: {add() {}}});
  for (const name of ['lungSlice', 'kidneySlice', 'brainSlice', 'snare']) me[name] = () => { made.push(name); return {}; };
  me.ready(stories); me.ready(stories); while (waiting.length) { const before = made.length; waiting.shift()(); turns.push(made.length - before); }
  return {made, turns};
};
process.stdout.write(JSON.stringify(Object.fromEntries(JSON.parse(process.env.ASK).map(list => [list.join(' '), watch(list)]))));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
def test_every_cut_surface_is_ready_before_the_tap():
    needs = {}
    for key, look in re.findall(r"organ\('(\w+)', [^\n]*?look: \{([^}]*)\}", SCENE):
        needs[key] = {make for state, make in CUTS.items() if re.search(rf"\b{state}: 1", look)}
    assert needs["smoking"] == needs["copd"] == {"lungSlice"} and needs["kidney_disease"] == {"kidneySlice"} and set(needs) <= set(mechanism.STORIES)
    ask = [[key] for key in mechanism.STORIES] + [["smoking", "copd", "kidney_disease", "hypertension"]]
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js", "mechanism.js"))],
                          capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, "ASK": json.dumps(ask)})
    assert done.returncode == 0, done.stderr[-2000:]
    seen = json.loads(done.stdout)
    for key in mechanism.STORIES:
        assert set(seen[key]["made"]) == needs.get(key, set()) | {"brainSlice", "snare"}, key      # máy yếu không phải dựng thứ mà người này không xem tới
    many = seen["smoking copd kidney_disease hypertension"]
    assert sorted(many["made"]) == ["brainSlice", "kidneySlice", "lungSlice", "snare"] and max(many["turns"]) == 1        # mỗi mặt dựng đúng một lần, mỗi lượt rảnh một mặt
    player = (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
    assert player.count("prepare()") == 2                                                 # lúc hình vừa sẵn sàng, và lúc đổi sang hồ sơ khác
