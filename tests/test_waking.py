"""Ngủ dậy mới thấy yếu tay: không ai biết tắc từ mấy giờ, nên nhiều nhà tự cho là muộn. Phim cho mọi người, một dòng dưới nút gọi 115, giường ngủ và máy chụp vẽ thêm."""
import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import config, mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

READ = {name: (MECHANISM_DIR / name).read_text(encoding="utf-8") for name in ("mechanism.js", "vessel.js", "lobby.js", "review.js", "take.js")}
SCENE, FILM = READ["mechanism.js"], mechanism.WAKING
NOTES = (config.PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")
node = pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
# Bắn tia từ phía mặt xuống lưng (-z) để đo: chăn, gối, nệm, bàn cao tới đâu ở từng chỗ của người nằm. 1 đơn vị là 100 mm.
RUN = """
global.window = global; const fs = require('fs'); for (const file of process.argv.slice(1)) (0, eval)(fs.readFileSync(file, 'utf8'));
const T = THREE, one = value => ({value}), bed = new StrokeMechanismParts.Bed(T, {uCloud: one(null), uBreath: one(0)}), out = {names: bed.names.map(([, text, pro]) => [text, pro]), shown: {}};
bed.group.updateMatrixWorld(true);
const down = (mesh, x, y) => { const hit = new T.Raycaster(new T.Vector3(x, y, 6), new T.Vector3(0, 0, -1)).intersectObject(mesh, false); return hit.length ? hit[0].point.z : null; };
out.blanket = [[0, -3], [.8, -3.4], [-.8, -3.4], [0, -4.5], [1.6, -3.4], [0, -1.7], [0, -9]].map(p => down(bed.blanket, ...p));
out.pillow = [[0, .16], [0, .9], [.8, .2], [2.2, .6], [0, 2.4]].map(p => down(bed.pillow, ...p)); out.mattress = down(bed.mattress, 0, -4); out.table = down(bed.table, 0, 0); out.cradle = down(bed.cradle, 0, .2);
const bore = bed.names.find(([, , pro]) => pro === 'CT gantry')[0].geometry.attributes.position; let least = 9; for (let i = 0; i < bore.count; i += 1) least = Math.min(least, Math.hypot(bore.getX(i), bore.getZ(i))); out.bore = least;
for (const [key, state] of Object.entries({night: {bed: 1, ward: 0, scan: 9}, ward: {bed: 1, ward: 1, scan: 1.5}, fading: {bed: .3, ward: 0, scan: 9}})) { bed.step(2, state); out.shown[key] = {pillow: bed.pillow.visible, mattress: bed.mattress.visible, table: bed.table.visible, ring: bed.ring.visible, at: bed.ring.position.y, beam: bed.u.uBeam.value, solid: bed.blanket.material.depthWrite, seen: bed.blanket.material.opacity}; }
process.stdout.write(JSON.stringify(out));
"""


def scene(name: str) -> str:
    start = SCENE.index(f"{{key: '{name}'")
    return SCENE[start:SCENE.index("]]}", start)]


def labels(name: str) -> dict[str, float]:
    return {text: float(at) for text, at in re.findall(r"\['([^']+)', .*?, '[lr]', '[^']+', ([\d.]+)(?:, [\d.]+)?\]", scene(name) + "]")}


def spans(name: str, state: str) -> list[float]:
    return [float(x) for x in re.search(rf"\b{state}: .*?span\(t, ([\d.]+), ([\d.]+)\)", scene(name)).groups()]


@pytest.fixture(scope="module")
def seen() -> dict:
    done = subprocess.run(["node", "-e", RUN, *(str(MECHANISM_DIR / name) for name in ("three.slim.min.js", "vessel.js"))], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_the_line_and_the_film_are_where_people_look():
    page = mechanism.signs_html()
    assert page.count('data-film="waking"') == 1 and page.index("Tự hết rồi cũng phải đi ngay.") < page.index("Ngủ dậy mới thấy cũng gọi ngay.") < page.index("Trong lúc chờ xe")
    assert mechanism.EXTRAS["waking"] is FILM and "'waking'" in READ["lobby.js"] and READ["review.js"].count("films.waking") == 2
    assert "Ngủ dậy mới thấy cũng gọi ngay." in (config.PROJECT_ROOT / "docs" / "index.html").read_text(encoding="utf-8")


def test_the_film_says_both_halves():
    """Chỉ nói "còn kịp" thì thành lời khuyên cứ từ từ; chỉ nói "trễ rồi" thì người ta ở nhà."""
    night, morning, picture, late = FILM.beats
    assert "gọi 115 ngay" in morning.say and "đừng tự nghĩ là muộn" in morning.say and "lúc cuối còn bình thường" in morning.note
    assert "Không phải ai cũng còn kịp" in late.note and "đi ngay" in late.note and "có khi tới 24 giờ" in late.say and (late.leave, late.pair) == ("Nghĩ là muộn", "Vẫn gọi 115")
    assert "không ai hay" in night.say and "chỗ nào còn cứu được" in picture.say


def test_the_numbers_are_the_ones_in_the_papers():
    night, _, picture, late = (beat.proof for beat in FILM.beats)
    assert "14 đến 19 ca" in night.say and "14,3%" in night.exact and "19,0%" in night.exact and round(100 * 11451 / 60320, 1) == 19.0
    assert "53 trong 100" in picture.say and "Không dùng: 42." in picture.say and [round(100 * a / b, 1) for a, b in ((131, 246), (102, 244))] == [53.3, 41.8] and "53,3% so với 41,8%" in picture.exact
    assert "2,0% so với 0,4%" in picture.exact          # thuốc này có thể làm chảy máu não: nói ngay cạnh con số có lợi
    assert "45 trong 100" in late.say and "Không kéo: 17." in late.say and "45% so với 17%" in late.exact and "45,9% trong 122 người" in late.exact and round(100 * 56 / 122, 1) == 45.9
    part = NOTES[NOTES.index("### Ngủ dậy mới thấy"):]
    part = part[:part.index("\n### ", 5)]
    assert "dừng sớm vì hết kinh phí" in part and "không có nhóm so sánh" in part and "WAKE-UP và DAWN mới đọc phần tóm tắt" in part and "273 ca, chia thẳng ra là 14,7%" in part and round(100 * 273 / 1854, 1) == 14.7
    for beat in FILM.beats:
        assert not beat.proof or f"| {FILM.name} | {beat.proof.say} | {beat.proof.exact} |" in NOTES


def test_the_dead_area_only_grows():
    """Trong đêm, lúc chụp, rồi tới lúc chữa: vùng đen không được nhỏ lại, và vẫn còn nhỏ so với vùng tím, vì chỉ người như vậy mới được chữa muộn."""
    assert " ".join(beat.scenes for beat in FILM.beats) == "ngu-dem yeu-liet chup-nao lay-cuc-mau song-lai"
    night = float(re.search(r"core: dying\(mix\(0, (\d+),", scene("ngu-dem")).group(1))
    shot, saved = (float(re.search(r"core: dying\((\d+)\)", scene(name)).group(1)) for name in ("chup-nao", "song-lai"))
    assert night <= shot <= saved <= 60
    morning = float(re.search(r"\['waking', ([\d.]+)\]", SCENE).group(1))
    assert morning == pytest.approx(.16 + .70 * (night / 600) ** .75, abs=.01)


def test_the_words_follow_the_picture():
    assert spans("ngu-dem", "pen")[0] < spans("ngu-dem", "core")[0] and 4 <= labels("ngu-dem")["Mạch não bị tắc"] <= spans("ngu-dem", "pen")[0]
    assert spans("ngu-dem", "pen")[0] < labels("ngu-dem")["Vùng thiếu máu lan dần"] < spans("ngu-dem", "pen")[1]
    done = float(re.search(r"span\(t, [\d.]+, ([\d.]+)\)\); hoop", scene("chup-nao")).group(1))
    assert labels("chup-nao")["Máy chụp não"] < done <= labels("chup-nao")["Đen: đã chết"] == labels("chup-nao")["Tím: còn cứu được"]          # quét xong mới biết chỗ nào còn cứu được
    assert "'ward', 'scan'" in SCENE and "roll: 90" in scene("ngu-dem") and "roll: 90" in scene("chup-nao") and "night: 1" in scene("ngu-dem") and "night" not in scene("chup-nao")
    assert "const NEAR" in SCENE and "waking: [BED]" in SCENE


@node
def test_the_bed_fits_the_body(seen):
    """Số đo người nằm (100 mm): gáy ở z = -1,07, lưng -1,32 đến -1,38, ngực cao nhất 1,1 đến 1,4."""
    chest, right, left, belly, side, neck, legs = seen["blanket"]
    assert min(chest, right, left, belly) > 1.30 and neck is None and legs > .9          # chăn phủ trên ngực, không phủ cổ và mặt
    assert side > .9
    head, crown, ear, flat, far = seen["pillow"]
    assert -1.45 < head < -1.02 and flat > head + .4 and far > head + .2 and crown < -.6 and ear < -.7          # gối lún dưới gáy, phồng ở hai bên, không đâm vào đầu
    assert -1.42 < seen["mattress"] < -1.30 and -1.42 < seen["table"] < -1.30 and -1.2 < seen["cradle"] < -1.02


@node
def test_the_scanner_is_wide_enough_for_a_person(seen):
    assert seen["bore"] == pytest.approx(3.5, abs=.02)          # lòng máy 70 cm
    ward, night = seen["shown"]["ward"], seen["shown"]["night"]
    assert ward["ring"] and ward["table"] and not ward["pillow"] and not ward["mattress"] and ward["at"] == 1.5 and ward["beam"] == 1
    assert night["pillow"] and night["mattress"] and not night["ring"] and not night["table"] and night["beam"] == 0 and night["solid"]
    assert not seen["shown"]["fading"]["solid"] and 0 < seen["shown"]["fading"]["seen"] < .5


@node
def test_everything_in_the_picture_has_a_name(seen):
    assert all(text and pro for text, pro in seen["names"]) and {"Mattress", "Pillow", "Blanket", "Scanner table", "Head holder", "CT gantry"} <= {pro for _, pro in seen["names"]}
