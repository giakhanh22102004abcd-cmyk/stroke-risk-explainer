"""Đau đầu dữ dội đột ngột: dạng đột quỵ mà bốn dấu hiệu kia không bắt được. Phim cho mọi người, một dòng dưới bốn dấu hiệu, và mô hình túi phình bổ dọc."""
import json
import math
import re
import shutil
import subprocess

import pytest

from stroke_advisor import config, doctor, mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

READ = {name: (MECHANISM_DIR / name).read_text(encoding="utf-8") for name in ("mechanism.js", "vessel.js", "lobby.js", "review.js", "take.js")}
SCENE, FILM = READ["mechanism.js"], mechanism.HEADACHE
NOTES = (config.PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")
node = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, m = new T.Matrix4(), at = new T.Vector3(), q = new T.Quaternion(), size = new T.Vector3(), bag = new StrokeMechanismParts.Pouch(T);
const read = mesh => Array.from({length: mesh.count}, (_, i) => { mesh.getMatrixAt(i, m); m.decompose(at, q, size); return [at.x, at.y, at.z, size.x]; }).filter(p => p[3] > .4).map(p => [...p.slice(0, 3)]);
const calm = {grown: 1, thinned: 1, burst: 0, spilt: 0, probed: 0, packed: 0}, out = {frames: {}, names: bag.names.map(([, text, pro]) => [text, pro]), said: []};
for (const [key, state] of Object.entries({young: {grown: .1, thinned: 0}, grown: {}, burst: {burst: 1, spilt: .5}, spilt: {burst: 1, spilt: 1.4}, half: {spilt: .4, probed: 1, packed: .5}, full: {spilt: .4, packed: 1}}))
  out.frames[key] = [0, 1.7, 3.1, 8.3].map(t => { bag.step(t, {...calm, ...state}); return {main: read(bag.reds), lost: read(bag.lost), wire: bag.wire.visible ? bag.wire.geometry.drawRange.count / bag.wound : 0, probe: bag.probe.visible}; });
const p = bag.wire.geometry.attributes.position; out.wire = Array.from({length: p.count}, (_, i) => [p.getX(i), p.getY(i), p.getZ(i)]).filter((_, i) => i % 7 === 0);
bag.step(1, {...calm, burst: 1, spilt: 1}); bag.group.updateMatrixWorld(true);
for (const [x, y] of [[0, -1.2], [-.38, -1.2], [.77, .96], [.05, .95], [-.95, 1.0], [1.7, 1.5]]) { const ray = new T.Raycaster(new T.Vector3(x, y, 5), new T.Vector3(0, 0, -1)); const hit = bag.name(ray); out.said.push(hit && hit.pro); }
process.stdout.write(JSON.stringify(out));
"""


def scene(name: str) -> str:
    start = SCENE.index(f"{{key: '{name}'")
    return SCENE[start:SCENE.index("]]}", start)]


def labels(name: str) -> dict[str, float]:
    return {text: float(at) for text, at in re.findall(r"\['([^']+)', .*?, '[lr]', '[^']+', ([\d.]+)(?:, [\d.]+)?\]", scene(name) + "]")}


@pytest.fixture(scope="module")
def seen() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_the_headache_line_is_wherever_the_signs_are():
    assert mechanism.WORST.startswith("Đau đầu dữ dội, đột ngột") and "115" in mechanism.WORST          # đau đầu thường thì không gọi 115: phải là dữ dội và đột ngột
    page = mechanism.signs_html()
    assert page.index("</ul>") < page.index(mechanism.WORST) < page.index("tel:115") and page.count('data-film="headache"') == 1
    assert mechanism.WORST in (config.PROJECT_ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    for name in ("lobby.js", "review.js", "take.js"):
        assert ".signs__more b" in READ[name], name          # phòng chờ, phiếu bác sĩ, tờ mang về và ảnh gửi người nhà lấy câu này từ trang
    assert READ["take.js"].count(".signs__more b") == 3 and "'headache'" in READ["lobby.js"]


def test_a_changed_headache_line_needs_a_new_review(monkeypatch):
    before = doctor.content_id()
    doctor.content_id.cache_clear()
    monkeypatch.setattr(mechanism, "WORST", "Đau đầu: gọi 115.")
    assert doctor.content_id() != before
    doctor.content_id.cache_clear()


def test_the_film_warns_without_scaring():
    base, wall, burst, now = FILM.beats
    assert "nhiều túi nằm yên" in base.note and "như chưa từng đau" in burst.then and "Gọi 115 ngay." in now.say and (now.leave, now.pair) == ("Ở nhà chờ", "Chữa ngay")
    assert "dễ vỡ hơn" in wall.say and "tránh được" not in " ".join(f"{b.say} {b.then} {b.note} {b.proof.say}" for b in FILM.beats)          # chỉ có nghiên cứu quan sát
    assert mechanism.EXTRAS["headache"] is FILM and "Không ai nên đi chụp tìm túi phình" in NOTES


def test_the_numbers_are_the_ones_in_the_papers():
    base, wall, burst, now = (beat.proof for beat in FILM.beats)
    assert "3 đến 7 người" in base.say and "3,2%" in base.exact and "7,0%" in base.exact
    assert "gấp khoảng 2 lần" in wall.say and "2,2 lần" in wall.exact and "2,5 lần" in wall.exact
    assert "khoảng 25 người" in burst.say and "148 người" in burst.exact and round(100 * 37 / 148) == 25
    assert "không sót" not in now.say and "sót khoảng 1 trong 100 ca" in now.say and round(100 - 98.7) == 1 and "98,7% (97,1 đến 99,4%)" in now.exact          # bài đầu thấy đủ 121 ca, gộp 5 bài thì không
    assert now.say.endswith("sót khoảng 14.") and round(100 * 17 / 119) == 14 and "17 trong 119" in now.exact and now.source == "dubosh"
    part = NOTES[NOTES.index("### Đột ngột đau đầu dữ dội"):]
    part = part[:part.index("\n### ", 5)]
    assert "mới đọc phần tóm tắt" in part and "57,1%" in part and round(100 * 92 / 161, 1) == 57.1 and "33,9%" in part and round(100 * 57 / 168, 1) == 33.9
    for beat in FILM.beats:
        assert f"| {FILM.name} | {beat.proof.say} | {beat.proof.exact} |" in NOTES


def test_the_scenes_follow_the_blood():
    assert " ".join(beat.scenes for beat in FILM.beats) == "tui-phinh tui-mong vo-tui mau-quanh-nao dat-cuon"
    start = {name: float(re.search(rf"\b{name}: (?:[\d.]+ \+ [\d.]+ \* )?(?:span|clamp)\(\(?t(?:, | - )([\d.]+)", scene(where)).group(1)) for name, where in (("grown", "tui-mong"), ("thinned", "tui-mong"), ("burst", "vo-tui"), ("spilt", "vo-tui"))}
    assert start["grown"] < labels("tui-mong")["Thành túi không có lớp cơ"] < start["thinned"] < labels("tui-mong")["Chỗ này mỏng nhất"]
    assert start["burst"] <= start["spilt"] < labels("vo-tui")["Túi vỡ"] < labels("vo-tui")["Máu phun ra quanh não"]
    assert "droop" not in scene("mau-quanh-nao") and "Miệng không méo" in labels("mau-quanh-nao")
    assert labels("dat-cuon")["Ống nhỏ luồn trong lòng mạch"] < labels("dat-cuon")["Cuộn kim loại lấp kín túi"]


@node
def test_the_sac_has_a_real_size():
    r = [float(x) for x in re.search(r"BERRY = \{at: \[[^\]]+\], r: \[([^\]]+)\]", READ["vessel.js"]).group(1).split(",")]
    trunk, wall, thin = (float(re.search(rf"\b{name}: ([\d.]+)", READ["vessel.js"][READ["vessel.js"].index("const BERRY"):]).group(1)) for name in ("trunk", "wall", "thin"))
    assert 5 < 2 * 4 * r[0] < 7 and 2.2 < 2 * 4 * trunk < 3 and thin < wall / 2                               # 1 đơn vị là 4 mm; thành túi mỏng hơn hẳn thành mạch


@node
def test_blood_leaves_the_sac_only_after_it_bursts_and_stays_outside_the_brain(seen):
    count = {key: [len(frame["lost"]) for frame in frames] for key, frames in seen["frames"].items()}
    assert max(count["young"]) == max(count["grown"]) == max(count["full"]) == 0 < min(count["burst"]) < min(count["spilt"])
    centre = (.05, .96)
    for x, y, _ in seen["frames"]["spilt"][0]["lost"]:
        assert .62 < math.hypot(x - centre[0], y - centre[1]) < 2.3


@node
def test_blood_stays_in_the_vessel_and_reaches_the_sac_only_when_there_is_one(seen):
    high = {key: max(y for frame in frames for _, y, _ in frame["main"]) for key, frames in seen["frames"].items()}
    assert high["young"] < .45 < 1.2 < high["grown"] < 1.80
    inside = {key: sum(y > .55 for frame in frames for _, y, _ in frame["main"]) for key, frames in seen["frames"].items()}
    assert inside["full"] <= inside["half"] < inside["grown"] * 1.05 and all(z < 0 for frames in seen["frames"].values() for frame in frames for _, _, z in frame["main"])


@node
def test_the_coil_fills_the_sac_and_does_not_reach_the_vessel(seen):
    wire = seen["wire"]
    assert all(((x - .05) / .74) ** 2 + ((y - .93) / .84) ** 2 < 1 or y < .5 for x, y, _ in wire) and min(y for _, y, _ in wire) > .05 and max(z for *_, z in wire) < 0
    assert seen["frames"]["half"][0]["wire"] == pytest.approx(.5, abs=.01) and seen["frames"]["full"][0]["wire"] == 1 and seen["frames"]["half"][0]["probe"] and not seen["frames"]["full"][0]["probe"]


@node
def test_everything_in_the_picture_has_a_name(seen):
    assert all(text and pro for text, pro in seen["names"])
    want = ["Arterial lumen", "Cerebral artery wall, tunica media", "Aneurysm wall, media absent", "Aneurysm sac", "Subarachnoid blood", "Cerebral cortex"]
    assert all(said in (name, "Red blood cell") for said, name in zip(seen["said"], want, strict=True)) and seen["said"][2] == want[2]          # có hạt máu ở trước thì đọc tên hạt máu
    assert "động mạch thông trước" in SCENE          # túi đặt trên mạch có sẵn trong lưới giải phẫu
