"""Mở trang thì không đứng hình, bấm một điều là hình chạy ngay: dựng từng đoạn ngắn, mặt cắt nào câu chuyện cần thì dựng sẵn trong lúc người xem còn đang đọc."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
scene = lambda key: SCENE[SCENE.index(f"{{key: '{key}'"):].split("\n        {key: '")[0]  # noqa: E731
CUTS = {"lungHalf": "lungSlice", "half": "kidneySlice"}                                   # trạng thái của cảnh: hàm dựng mặt cắt
RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
const waiting = []; global.requestIdleCallback = run => waiting.push(run);
const watch = stories => {
  const made = [], turns = [], told = [], skin = {}, meshes = ['a', 'b', 'c'].map(name => ({isMesh: true, name, material: {}, traverse(run) { run(this); }})); meshes.push({isMesh: true, name: 'a2', material: meshes[0].material, traverse(run) { run(this); }});
  const me = Object.assign(Object.create(StrokeMechanism.Mechanism.prototype), {renderer: {compileAsync(list) { list.traverse(it => it.name && told.push(it.name)); }}, scene: {add() {}, traverse(run) { meshes.forEach(run); }}});
  for (const name of ['lungSlice', 'kidneySlice', 'brainSlice', 'snare', 'openHeart', 'muscle', 'wallUp', 'smallArtery', 'liverCell', 'lungSacs', 'fatCells', 'kidneyFilter', 'nerveCells', 'clotUp', 'poolUp', 'twigUp', 'crownUp', 'isletUp']) me[name] = () => { made.push(name); return {traverse() {}}; };
  me.ready(stories); while (waiting.length) { const before = made.length; waiting.shift()(); turns.push(made.length - before); }
  me.ready(stories); while (waiting.length) waiting.shift()();
  return {made, turns, told};
};
process.stdout.write(JSON.stringify(Object.fromEntries(JSON.parse(process.env.ASK).map(list => [list.join(' '), watch(list)]))));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
def test_every_cut_surface_is_ready_before_the_tap():
    needs = {}
    assert "...inAtrium" in scene("tieu-nhi") and "slice: 1" in scene("buong-tim") and "slice: 1" in scene("tim-khoe")
    for key, look in re.findall(r"organ\('(\w+)', [^\n]*?look: \{([^}]*)\}", SCENE):
        needs[key] = {make for state, make in CUTS.items() if re.search(rf"\b{state}: 1", look)}
    assert needs["smoking"] == needs["copd"] == {"lungSlice"} and needs["kidney_disease"] == {"kidneySlice"} and set(needs) <= set(mechanism.STORIES)
    needs |= {key: {"openHeart"} for key in ("atrial_fibrillation", "heart_attack")}
    needs["atrial_fibrillation"] = {"openHeart", "poolUp"}                                      # máu đứng yên trong tiểu nhĩ, phóng to
    needs |= {key: {"muscle"} for key in ("diabetes", "physical_activity")}                    # sợi cơ phóng to: cửa cho đường vào
    for key, story in mechanism.STORIES.items():                                                # thành mạch, động mạch nhỏ, tế bào gan, túi phổi, mô mỡ, cầu thận phóng to
        for name, make in (("trong-thanh", "wallUp"), ("dan-hoi", "wallUp"), ("mach-co", "smallArtery"), ("gan-don", "liverCell"), ("phe-nang", "lungSacs"), ("mo-phinh", "fatCells"), ("cau-than", "kidneyFilter"), ("nho-vo", "twigUp"), ("nho-tac", "twigUp"), ("mach-vanh", "crownUp"), ("dao-tuy", "isletUp")):
            if any(name in beat.scenes.split() for beat in story.beats):
                needs[key] = needs.get(key, set()) | {make}
    ask = [[key] for key in mechanism.STORIES] + [["smoking", "copd", "kidney_disease", "hypertension"]]
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js", "mechanism.js"))],
                          capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, "ASK": json.dumps(ask)})
    assert done.returncode == 0, done.stderr[-2000:]
    seen = json.loads(done.stdout)
    for key in mechanism.STORIES:
        assert set(seen[key]["made"]) == needs.get(key, set()) | {"brainSlice", "clotUp", "nerveCells", "snare"}, key      # máy yếu không phải dựng thứ mà người này không xem tới
    many = seen["smoking copd kidney_disease hypertension"]
    assert sorted(many["made"]) == ["brainSlice", "clotUp", "kidneyFilter", "kidneySlice", "lungSacs", "lungSlice", "nerveCells", "smallArtery", "snare", "wallUp"] and max(many["turns"]) == 1        # mỗi mặt dựng đúng một lần, mỗi lượt rảnh một mặt
    assert many["told"][:3] == ["a", "b", "c"]                                          # xong mặt cắt thì dịch sẵn mã bóng của những thứ chưa hiện, mỗi chất liệu một lần
    player = (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
    assert player.count("prepare()") == 2                                                 # lúc hình vừa sẵn sàng, và lúc đổi sang hồ sơ khác


def test_the_page_stays_usable_while_the_body_is_built():
    """Dựng cả cơ thể mất vài giây trên điện thoại rẻ. Dựng một mạch thì trang đứng im chừng ấy: không cuộn, không bấm được. Nên phải nghỉ nhiều lần, và ảnh bìa
    chỉ nhường chỗ khi card đồ hoạ đã dịch xong mã bóng của khung hình đầu."""
    build = SCENE[SCENE.index("    * build("):]
    build = build[:build.index("\n    }\n")]
    ticks, rests = 0, 0
    for line in build.splitlines():
        if line.strip() == "yield;":
            rests += 1
            assert ticks % 2 == 0, "chỗ nghỉ rơi vào trong mã bóng"
        ticks += line.count("`")
    assert rests >= 30
    for name in ("player.js", "review.js", "take.js"):
        text = (MECHANISM_DIR / name).read_text(encoding="utf-8")
        assert "await Mechanism.open(" in text and "new Mechanism(" not in text, name
    player = (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
    assert player.index("await Mechanism.open(") < player.index("await scene.warm();") < player.index("host.classList.add('is-ready')")


def test_the_heart_is_opened_only_for_those_who_need_it():
    """Tim bổ dọc tốn gần một phần tư công dựng. Không cảnh nào được chạm tới nó lúc mở trang: nhãn chỉ vào trong tim là hàm, tới cảnh đó mới tính."""
    script = SCENE[SCENE.index("    script() {"):SCENE.index("    together(items) {")]
    inside = [line for line in script.splitlines() if re.search(r"\b(?:eddy|cavity|scar\()", line)]
    assert len(inside) == 2 and all("get labels() { const it = within();" in line for line in inside)
    assert "if (open > .012) this.opened(...HEARTCUT);" in SCENE and "if (this.sliced) {" in SCENE
    assert SCENE.count("HEARTCUT = ") == 1                                                  # script() có hằng tên HEART riêng: trùng tên thì tới cảnh buồng tim mới lộ ra lỗi


@pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js")
def test_the_slim_three_has_everything_we_use():
    """Bản three.js mang theo đã cắt bớt. Dùng một tên không có trong đó thì không báo lỗi ngay, chỉ hỏng lúc chiếu."""
    ask = """global.window = global; const fs = require('fs'), [slim, ...own] = process.argv.slice(1); (0, eval)(fs.readFileSync(slim, 'utf8')); const used = new Set();
    for (const file of own) for (const [, name] of fs.readFileSync(file, 'utf8').matchAll(/\\bT(?:HREE)?\\.([A-Z]\\w+)/g)) used.add(name); process.stdout.write(JSON.stringify([used.size, [...used].filter(name => THREE[name] === undefined)]));"""
    done = subprocess.run(["node", "-e", ask, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js", "mechanism.js", "player.js"))], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr[-800:]
    size, missing = json.loads(done.stdout)
    assert size > 20 and not missing
