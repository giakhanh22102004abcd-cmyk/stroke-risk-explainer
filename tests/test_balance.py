"""Đột quỵ phía sau não: miệng không méo mà người mất thăng bằng. Phim cho mọi người, dấu hiệu thứ tư ở mọi chỗ nhắc gọi 115, và mô hình rách thành mạch."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import config, mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

READ = {name: (MECHANISM_DIR / name).read_text(encoding="utf-8") for name in ("mechanism.js", "vessel.js", "lobby.js", "review.js")}
SCENE, FILM = READ["mechanism.js"], mechanism.BALANCE
NOTES = (config.PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")
node = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), torn = new StrokeMechanismParts.Tear(T);
const read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [at.x, at.y, at.z, size.x]; }).filter(p => p[3] > .4).map(p => p.slice(0, 3));
const out = {frames: {}, names: torn.names.map(([, text, pro]) => [text, pro])};
for (const [key, state] of Object.entries({well: [0, 0, 0, 0], torn: [1, 0, 0, 0], half: [1, .5, 0, 0], full: [1, 1, 1, 0], loose: [1, 1, 1, .5], healing: [.2, .3, 0, 0]})) {
  const [ripped, peeled, knotted, freed] = state; out.frames[key] = [0, 1.7, 3.1].map(t => { torn.step(t, {ripped, peeled, knotted, freed}); return {main: read(torn.reds), lost: read(torn.lost), knob: torn.knob.visible, bits: torn.bits.filter(bit => bit.visible).map(bit => bit.position.y)}; });
}
process.stdout.write(JSON.stringify(out));
"""


def scene(name: str) -> str:
    start = SCENE.index(f"{{key: '{name}'")
    return SCENE[start:SCENE.index("]]}", start)]


def labels(name: str) -> dict[str, float]:
    return {text: float(at) for text, at in re.findall(r"\['([^']+)', .*?, '[lr]', '[^']+', ([\d.]+)(?:, [\d.]+)?\]", scene(name) + "]")}


@pytest.fixture(scope="module")
def seen() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_the_fourth_sign_is_wherever_the_other_three_are():
    names = [name for name, *_ in mechanism.SIGNS]
    assert names == ["Méo miệng", "Yếu tay chân", "Nói khó", "Mất thăng bằng"] and mechanism.SIGNS[3][1].startswith("Đột ngột")          # chóng mặt kéo dài thường lành tính: phải là đột ngột
    root = config.PROJECT_ROOT
    for path in ("src/stroke_advisor/demo_page/page.html", "src/stroke_advisor/web/templates/patient.html", "src/stroke_advisor/web/static/mechanism/lobby.js", "docs/index.html"):
        text = (root / path).read_text(encoding="utf-8")
        assert "trong bốn dấu hiệu này: gọi 115 ngay" in text and "ba dấu hiệu này" not in text, path
    assert "mất thăng bằng" in (root / "src/stroke_advisor/agent.py").read_text(encoding="utf-8")
    assert mechanism.signs_html().count('data-film="balance"') == 1                                        # bấm ngay ở dấu hiệu đó là mở đúng phim


def test_the_film_says_what_to_do_and_does_not_overclaim():
    neck, wall, brain, now = FILM.beats
    assert "Miệng có thể không méo." in brain.say and "Gọi 115 ngay." in now.say and (now.leave, now.pair) == ("Ở nhà chờ", "Chữa ngay")
    assert "có khi" in wall.say and wall.note.startswith("Có khi sau chấn thương cổ.")                     # chưa chứng minh được vặn cổ gây ra rách
    assert "gây" not in " ".join(f"{beat.say} {beat.note}" for beat in FILM.beats) and mechanism.EXTRAS["balance"] is FILM and "'balance'" in READ["lobby.js"]
    assert "chưa rõ" in mechanism.SOURCES["biller"][0] and "chưa chứng minh được nắn vặn gây ra rách" in NOTES


def test_the_numbers_are_the_ones_in_the_papers():
    missed, again = FILM.beats[2].proof, FILM.beats[3].proof
    assert "14,1% trong 736 ca" in missed.exact and "khoảng 14 ca" in missed.say and "4,4%" in missed.exact and missed.dots is None
    assert f"{6 / 250:.1%}".replace(".", ",") in again.exact and "khoảng 2 người" in again.say and "không có nhóm để yên" in again.exact and "tránh được" not in again.say
    part = NOTES[NOTES.index("### Đột ngột mất thăng bằng"):]
    part = part[:part.index("\n### ", 5)]
    assert "mới đọc phần tóm tắt" in part and "khoảng 60%" in part and round((56 + 53) / (92 + 89), 1) == .6          # CADISS: 3 tháng sau vẫn còn hẹp
    for beat in FILM.beats:
        if beat.proof:
            assert f"| {FILM.name} | {beat.proof.say} | {beat.proof.exact} |" in NOTES


def test_the_scenes_follow_the_blood():
    assert " ".join(beat.scenes for beat in FILM.beats) == "mach-gay rach-mach tieu-nao nga-nghieng rach-lanh"
    start = {name: float(re.search(rf"\b{name}: (?:span|clamp)\(\(?t(?:, | - )([\d.]+)", scene("rach-mach")).group(1)) for name in ("ripped", "peeled", "knotted", "freed")}
    assert start["ripped"] < start["peeled"] < start["knotted"] < start["freed"]                          # rách, máu chui vào, cục máu mọc, rồi mới có mẩu vỡ ra
    told = labels("rach-mach")
    assert start["ripped"] < told["Lớp lót bị rách"] and start["peeled"] < told["Máu chui vào giữa thành mạch"] < told["Đường máu bị ép hẹp"] and start["knotted"] < told["Cục máu đông mọc ở đó"]
    brain = scene("tieu-nao")
    gone, dies = float(re.search(r"\(t - [\d.]+\) / ([\d.]+)", brain).group(1)), float(re.search(r"hind: span\(t, ([\d.]+)", brain).group(1))
    assert dies >= gone and labels("tieu-nao")["Tiểu não trái hết máu, chết dần"] > dies                   # cục máu tới nơi rồi vùng não mới chết


def test_the_person_falls_but_the_face_and_arms_are_fine():
    fall, weak = scene("nga-nghieng"), scene("yeu-liet")
    assert "droop" not in fall and "droop" in weak and re.search(r"roll: .*\+ 12 \* span\(t, ([\d.]+)", fall)
    assert all(float(low) <= .05 for low in re.findall(r"lift[LR]: 1 - ([\d.]+) \*", fall))                # hai tay chỉ đung đưa, không rơi
    assert {"Miệng không méo", "Hai tay vẫn giơ được"} <= set(labels("nga-nghieng")) and "hind: 1" in fall and "camera.rotateZ" in SCENE


@node
def test_blood_goes_into_the_wall_only_after_the_tear(seen):
    count = {key: [len(frame["lost"]) for frame in frames] for key, frames in seen["frames"].items()}
    assert max(count["well"]) == max(count["torn"]) == 0 < min(count["half"]) < min(count["full"]) and max(count["healing"]) < min(count["full"])
    assert not any(frame["knob"] or frame["bits"] for key in ("well", "torn", "half") for frame in seen["frames"][key]) and all(frame["knob"] and not frame["bits"] for frame in seen["frames"]["full"])
    assert all(len(frame["bits"]) == 2 and min(frame["bits"]) > -.1 for frame in seen["frames"]["loose"])          # mẩu vỡ trôi lên, theo chiều máu chảy về não


@node
def test_the_true_lumen_is_narrow_where_the_wall_is_split(seen):
    radius = float(re.search(r"RENT = \{r: ([\d.]+)", READ["vessel.js"]).group(1))
    reach = lambda key: max(x for frame in seen["frames"][key] for x, y, z in frame["main"] if -.05 < y < .35)  # noqa: E731
    assert all(x * x + z * z < radius ** 2 for frames in seen["frames"].values() for frame in frames for x, y, z in frame["main"])          # máu ở trong lòng mạch
    assert reach("well") > .2 > .0 > reach("full") and reach("healing") > reach("half") > reach("full")
    held = [(x, y) for frame in seen["frames"]["full"] for x, y, z in frame["lost"]]
    assert all(-.62 < y < 1.05 and x < radius + .03 for x, y in held)                                      # máu tụ nằm trong thành mạch


@node
def test_everything_in_the_picture_has_a_name(seen):
    assert all(text and pro for text, pro in seen["names"]) and {"Intima, true lumen", "False lumen, intramural haematoma", "Luminal thrombus", "Embolus"} <= {pro for _, pro in seen["names"]}
    for part in ("Intimal flap", "Intramural haematoma", "Vertebral artery wall", "Atlas (C1)", "Axis (C2)", "Vertebral venous plexus"):
        assert part in READ["vessel.js"]
    assert "đốt sống|nền|tiểu não|não sau" in SCENE and "'Động mạch tiểu não sau dưới trái' ? 7 : 6" in SCENE          # mạch và tiểu não là của lưới giải phẫu, không vẽ thêm
