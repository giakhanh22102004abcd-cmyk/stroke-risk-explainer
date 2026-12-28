"""Bản đồ não: màu nằm đúng hồi não của lưới giải phẫu, vùng nói chỉ ở bên trái, hỏng bên trái thì mất bên phải, và câu chữ không nói quá các con số."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import config, mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

READ = {name: (MECHANISM_DIR / name).read_text(encoding="utf-8") for name in ("mechanism.js", "lobby.js", "review.js")}
SCENE, FILM = READ["mechanism.js"], mechanism.MAP
NOTES = (config.PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")
node = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
MOTOR, SENSORY, SPEAKING, HEARING, SEEING = 1, 2, 3, 4, 5
RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
(async () => {
  const {groups: {cortex, stem}} = await StrokeMechanismParts.unpack(STROKE_ANATOMY), {mapped, task} = StrokeMechanism; mapped(cortex, stem);
  const {region, own} = cortex.fields, at = (v, k) => cortex.position[v * 3 + k], zones = {}, parts = {}, said = {}; let start = 0, mixed = 0;
  for (let v = 0; v < own.length; v += 1) if (own[v] > 0) { const z = zones[region[v]] = zones[region[v]] || {n: 0, x: [9, -9], y: [9, -9], z: [9, -9]}; z.n += 1; ['x', 'y', 'z'].forEach((axis, k) => { z[axis] = [Math.min(z[axis][0], at(v, k)), Math.max(z[axis][1], at(v, k))]; }); }
  for (const {parts: list} of [cortex, stem]) for (const [name] of list) said[name] = task(name);
  for (const [name, count] of cortex.parts) { let lit = 0; for (let i = start * 3; i < (start + count) * 3; i += 1) lit += own[cortex.index[i]] > .5; parts[name] = Math.max(parts[name] || 0, lit / count / 3); start += count; }
  // Tam giác nào có màu thì ba đỉnh phải cùng số vùng: nếu không, mép vùng này sẽ ánh sang màu của vùng khác
  for (let i = 0; i < cortex.index.length; i += 3) { const near = [0, 1, 2].map(j => cortex.index[i + j]); if (near.some(v => own[v] > 0) && new Set(near.map(v => region[v])).size > 1) mixed += 1; }
  let hind = 0, brain = 0; start = 0; for (const [name, count] of stem.parts) { for (let i = start * 3; i < (start + count) * 3; i += 1) if (stem.fields.own[stem.index[i]]) /tiểu não/.test(name) ? hind += 1 : brain += 1; start += count; }
  process.stdout.write(JSON.stringify({zones, parts, said, mixed, total: cortex.index.length / 3, hind, brain}));
})();
"""


def scene(name: str) -> str:
    start = SCENE.index(f"{{key: '{name}'")
    return SCENE[start:SCENE.index("]]}", start)]


@pytest.fixture(scope="module")
def seen() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "anatomy.js", "vessel.js", "mechanism.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


@node
def test_the_colours_lie_on_the_right_folds(seen):
    """Vùng cử động nằm trước vùng cảm giác, cả hai ở hai bên; vùng nhìn ở tận sau; vùng nói và vùng hiểu lời chỉ ở bên trái (x dương), vùng nói ở phía trước."""
    zone = {int(key): value for key, value in seen["zones"].items()}
    assert set(zone) == {MOTOR, SENSORY, SPEAKING, HEARING, SEEING} and all(it["n"] > 300 for it in zone.values())
    middle = {key: sum(it["z"]) / 2 for key, it in zone.items()}
    assert middle[SPEAKING] > middle[MOTOR] > middle[SENSORY] > middle[SEEING] and middle[SPEAKING] > middle[HEARING] > middle[SEEING]
    assert all(zone[key]["x"][0] < -.3 and zone[key]["x"][1] > .3 for key in (MOTOR, SENSORY)) and zone[SPEAKING]["x"][0] > .2 < zone[HEARING]["x"][0]
    assert zone[HEARING]["z"][1] < -.05 and zone[SEEING]["z"][1] < -.35                                    # vùng Wernicke chỉ là phần sau của hồi thái dương trên
    whole = [name for name, lit in seen["parts"].items() if lit > .9]
    assert {"Hồi trước trung tâm (vỏ vận động), trái", "Hồi sau trung tâm (vỏ cảm giác), trái", "Hồi trán dưới, phần tam giác (vùng Broca), trái", "Hồi trán dưới, phần nắp (vùng Broca), trái", "Rãnh cựa trái", "Rãnh cựa phải"} <= set(whole)
    assert not [name for name, lit in seen["parts"].items() if lit > .9 and re.search("trung tâm phụ|thái dương giữa|Hồi góc|Hồi trán giữa|Cực trán", name)]


@node
def test_no_colour_leaks_into_another(seen):
    assert seen["mixed"] <= seen["total"] * .0005 and seen["hind"] > 0 == seen["brain"]                    # tiểu não có màu, thân não thì không


@node
def test_a_tap_names_the_job_and_the_right_side(seen):
    said = seen["said"]
    assert said["Hồi trước trung tâm (vỏ vận động), trái"].endswith(": cử động nửa người bên phải") and said["Hồi trước trung tâm (vỏ vận động), phải"].endswith(": cử động nửa người bên trái")
    assert said["Cực chẩm trái"].endswith(": nhìn về bên phải") and said["Hồi trán dưới, phần tam giác (vùng Broca), trái"].endswith(": nói") and said["Bán cầu tiểu não trái"].endswith(": giữ thăng bằng")
    assert not [text for text in said.values() if text.endswith(": nói") and "phải:" in text] and said["Hồi góc trái"] == "Hồi góc trái"          # vùng nào chưa nói tới thì chỉ đọc tên


def test_the_scenes_lose_the_left_side_and_the_view_loses_the_right():
    assert " ".join(beat.scenes for beat in FILM.beats) == "ban-do vung-cu-dong vung-noi vung-nhin song-lai"
    jobs = {name: float(re.search(r"\bjob: ([\d.]+)", scene(name)).group(1)) for name in ("vung-cu-dong", "vung-noi", "vung-nhin")}
    assert jobs == {"vung-cu-dong": 1, "vung-noi": 2, "vung-nhin": 3} and "job:" not in scene("ban-do") and "lost" not in scene("ban-do")
    assert "rot = v_own * mine * step(0., v_at.x)" in SCENE and "uGone * smoothstep(-.015, .045, vAt)" in SCENE          # hỏng bên trái (x dương), tối nửa bên phải khung hình
    dead, dark = (float(re.search(rf"{key}: span\(t, [\d.]+, ([\d.]+)\)", scene("vung-nhin")).group(1)) for key in ("lost", "blind"))
    assert dead < float(re.search(r"blind: span\(t, ([\d.]+)", scene("vung-nhin")).group(1)) < dark          # vùng não chết rồi mới mất tầm nhìn
    assert re.findall(r"\['([^']+)', at", scene("vung-cu-dong") + "]") == ["Yếu tay chân bên phải", "Tê nửa người bên phải"] and "ở cả hai mắt" in scene("vung-nhin")


def test_the_words_match_the_paper_and_end_with_115():
    counts = {"vung-cu-dong": ("82", "81,6%"), "vung-noi": ("24", "24,0%"), "vung-nhin": ("15", "14,6%")}
    for beat in FILM.beats:
        if beat.scenes in counts:
            said, exact = counts[beat.scenes]
            assert f"khoảng {said} người" in beat.proof.say and exact in beat.proof.exact and "474 ca" in beat.proof.exact and round(float(exact[:-1].replace(",", "."))) == int(said)
            assert f"| {FILM.name} | {beat.proof.say} | {beat.proof.exact} |" in NOTES and beat.proof.dots is None
    assert FILM.beats[-1].say == mechanism.RESCUE.beats[0].say and "gọi 115" in FILM.beats[-1].say and "phần lớn mọi người" in FILM.beats[2].note                # người thuận tay trái có khi ngược lại: không được viết như ai cũng vậy
    part = NOTES[NOTES.index("### Tắc ở đâu, mất gì ở đó"):]
    part = part[:part.index("\n### ", 5)]
    assert "mới đọc phần tóm tắt" in part and "cộng lại quá 100" in part and "tắc mạch nằm sâu" in part and "không phải việc duy nhất" in part


def test_everyone_can_open_the_film():
    assert list(mechanism.EXTRAS)[:2] == ["rescue", "map"] and mechanism.EXTRAS["map"] is FILM and "'map'" in READ["lobby.js"] and READ["review.js"].count("films.map") == 3
    readme = (config.PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/anh/42_ban_do_nao.jpg" in readme and (config.PROJECT_ROOT / "docs" / "anh" / "42_ban_do_nao.jpg").exists()
