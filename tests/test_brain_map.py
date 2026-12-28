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
# Liu và cộng sự, Sci Data 2023;10:74, bảng 3, dòng "All": hồi não chết theo não trước, não giữa, não sau (chỉ số chắc chắn, %)
MEASURED = {
    "Hồi trán giữa": (2.4, 77.0, 0), "Hồi trán dưới": (0, 80.0, 0), "Hồi thái dương trên": (0, 80.9, 0), "Hồi thái dương giữa": (0, 82.1, .2), "Hồi thái dương dưới": (0, 64.9, 18.6), "Tiểu thùy đỉnh trên": (6.1, 81.5, 2.5), "Hồi trên viền": (0, 96.0, 0),
    "Hồi góc": (0, 96.0, 0), "Hồi chẩm ngoài": (0, 88.2, 10.0), "Hồi chẩm thái dương ngoài": (0, 18.8, 74.7), "Hồi lưỡi": (0, .2, 94.2), "Rãnh cựa": (0, 3.1, 93.5), "Hồi chêm": (0, 7.6, 91.2),
}
RUN = """
global.window = global; global.matchMedia = () => ({matches: false}); for (const file of process.argv.slice(1)) require('vm').runInThisContext(require('fs').readFileSync(file, 'utf8'));
(async () => {
  const {groups: {cortex, stem, artery}} = await StrokeMechanismParts.unpack(STROKE_ANATOMY), {mapped, supplied, branches, task} = StrokeMechanism; mapped(cortex, stem); supplied(cortex); branches(artery);
  const {region, own} = cortex.fields, at = (v, k) => cortex.position[v * 3 + k], zones = {}, parts = {}, said = {}; let start = 0, mixed = 0;
  for (let v = 0; v < own.length; v += 1) if (own[v] > 0) { const z = zones[region[v]] = zones[region[v]] || {n: 0, x: [9, -9], y: [9, -9], z: [9, -9]}; z.n += 1; ['x', 'y', 'z'].forEach((axis, k) => { z[axis] = [Math.min(z[axis][0], at(v, k)), Math.max(z[axis][1], at(v, k))]; }); }
  for (const {parts: list} of [cortex, stem]) for (const [name] of list) said[name] = task(name);
  for (const [name, count] of cortex.parts) { let lit = 0; for (let i = start * 3; i < (start + count) * 3; i += 1) lit += own[cortex.index[i]] > .5; parts[name] = Math.max(parts[name] || 0, lit / count / 3); start += count; }
  // Tam giác nào có màu thì ba đỉnh phải cùng số vùng: nếu không, mép vùng này sẽ ánh sang màu của vùng khác
  for (let i = 0; i < cortex.index.length; i += 3) { const near = [0, 1, 2].map(j => cortex.index[i + j]); if (near.some(v => own[v] > 0) && new Set(near.map(v => region[v])).size > 1) mixed += 1; }
  let hind = 0, brain = 0; start = 0; for (const [name, count] of stem.parts) { for (let i = start * 3; i < (start + count) * 3; i += 1) if (stem.fields.own[stem.index[i]]) /tiểu não/.test(name) ? hind += 1 : brain += 1; start += count; }
  // Diện tích vỏ não của từng cặp động mạch, và giá trị ở giữa mỗi phần
  const area = [0, 0, 0], land = {}, tree = {}, corner = v => [0, 1, 2].map(k => at(v, k)); start = 0;
  for (const [name, count] of cortex.parts) { let sum = 0; for (let i = start; i < start + count; i += 1) { const near = [0, 1, 2].map(j => cortex.index[i * 3 + j]), [a, b, c] = near.map(corner), u = b.map((x, k) => x - a[k]), w = c.map((x, k) => x - a[k]), size = Math.hypot(u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]) / 2, mean = near.reduce((all, v) => all + cortex.fields.feed[v], 0) / 3; area[mean > .5 ? 0 : mean < -.5 ? 2 : 1] += size; sum += mean; } land[name] = sum / count; start += count; }
  start = 0; for (const [name, count] of artery.parts) { tree[name] = artery.fields.feed[artery.index[start * 3]]; start += count; }
  // Động mạch quanh thể chai bên phải thấp nhất ở đâu, theo từng đoạn 5 mm từ trước ra sau
  const crest = {}; start = 0; for (const [name, count] of artery.parts) { if (name === 'Động mạch quanh thể chai phải') for (let i = start * 3; i < (start + count) * 3; i += 1) { const [x, y, z] = [0, 1, 2].map(k => artery.position[artery.index[i] * 3 + k]), at = Math.round(z * 20) / 20; if (x > -.12) crest[at] = Math.min(crest[at] ?? 9, y); } start += count; }
  const belt = [[0, 0], [0, 0]]; start = 0; for (const [name, count] of cortex.parts) { if (/^Hồi đai/.test(name)) for (let i = start * 3; i < (start + count) * 3; i += 1) { const v = cortex.index[i], z = at(v, 2), spot = z > -.2 ? 0 : z < -.35 && at(v, 1) < .45 ? 1 : -1; if (spot >= 0) { belt[spot][0] += cortex.fields.feed[v]; belt[spot][1] += 1; } } start += count; }
  const halves = {}; start = 0; for (const [name, count] of cortex.parts) { const half = name.endsWith('trái') ? 'left' : 'right'; for (let i = start * 3; i < (start + count) * 3; i += 1) { const v = cortex.index[i], seen = halves[half] = halves[half] || [9, -9]; seen[0] = Math.min(seen[0], cortex.fields.left[v]); seen[1] = Math.max(seen[1], cortex.fields.left[v]); } start += count; }
  // Vùng chết trong các phim (harm) nằm trong phần của động mạch nào: sau 8 giờ, và vùng đói máu rộng nhất
  const {harm, feed, left} = cortex.fields, dead = [.248, .07].map(level => { const sum = [0, 0, 0, 0]; for (let i = 0; i < cortex.index.length; i += 3) { const ids = [0, 1, 2].map(j => cortex.index[i + j]); if (ids.reduce((all, v) => all + harm[v], 0) / 3 < level) continue; const [a, b, c] = ids.map(corner), u = b.map((x, k) => x - a[k]), w = c.map((x, k) => x - a[k]), size = Math.hypot(u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]), mean = ids.reduce((all, v) => all + feed[v], 0) / 3; sum[mean > .5 ? 0 : mean < -.5 ? 2 : 1] += size; if (!left[ids[0]]) sum[3] += size; } const all = sum[0] + sum[1] + sum[2]; return sum.map(part => part / all); });
  const tap = (fed, rear) => StrokeMechanism.Mechanism.prototype.fedBy.call({cortex: {geometry: {attributes: {feed: {array: [fed]}, rear: {array: [rear]}}}}}, {face: {a: 0, b: 0, c: 0}}, 'Hồi');
  // Hồi trước trung tâm bên trái: phần nào còn khi tắc não giữa, cao tới đâu
  const strip = {part: 0, low: 9, wide: 0}; let whole = 0; start = 0; for (const [name, count] of cortex.parts) { if (name === 'Hồi trước trung tâm (vỏ vận động), trái') for (let i = start * 3; i < (start + count) * 3; i += 1) { const v = cortex.index[i]; whole += 1; if (cortex.fields.feed[v] + cortex.fields.rear[v] > .65) { strip.part += 1; strip.low = Math.min(strip.low, at(v, 1)); strip.wide = Math.max(strip.wide, Math.abs(at(v, 0))); } } start += count; } strip.part /= whole;
  process.stdout.write(JSON.stringify({strip, dead, taps: [tap(1, 0), tap(0, 0), tap(-1, 1), tap(-.5, .5), tap(0, .5)], zones, parts, said, mixed, total: cortex.index.length / 3, hind, brain, area, land, tree, crest, halves, belt: belt.map(([sum, n]) => sum / n)}));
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
def test_each_pair_of_arteries_feeds_its_own_share(seen):
    """Não giữa nuôi phần lớn nhất; rãnh cựa thuộc não sau; mặt trong và đỉnh đầu thuộc não trước. Mạch ở mặt, tiểu não và cổ không thuộc cặp nào."""
    front, middle, back = (part / sum(seen["area"]) for part in seen["area"])
    assert tuple(f"{100 * part:.1f}".replace(".", ",") for part in (front, middle, back)) == re.search(r"ba phần chiếm ([\d,]+)%, ([\d,]+)% và ([\d,]+)% bề mặt vỏ não", NOTES).groups()
    land, tree = seen["land"], seen["tree"]
    assert max(land[f"Rãnh cựa {side}"] for side in ("trái", "phải")) < -.7 and min(land[f"Tiểu thùy cạnh trung tâm {side}"] for side in ("trái", "phải")) > .7
    assert all(abs(land[name]) < .25 for name in ("Hồi trán dưới, phần tam giác (vùng Broca), trái", "Hồi thái dương giữa trái", "Hồi trên viền trái"))
    pairs = {1: ["Động mạch não trước trái", "Động mạch quanh thể chai phải", "Động mạch viền thể chai trái", "Các nhánh trán ổ mắt phải"],
             2: ["Động mạch não giữa, đoạn M1 trái", "Động mạch não giữa, đoạn M3 phải", "Các nhánh đỉnh trái", "Động mạch rãnh trung tâm phải", "Các động mạch đậu vân trái", "Nhánh thái dương chẩm trái", "Động mạch trước trán phải"],
             3: ["Động mạch não sau trái", "Động mạch đỉnh chẩm phải", "Động mạch chẩm trong trái"],
             0: ["Động mạch mặt trái", "Động mạch góc trái", "Động mạch nền", "Động mạch cảnh trong trái", "Động mạch tiểu não trên trái", "Động mạch chẩm trái", "Động mạch thái dương nông phải", "Nhánh trán của động mạch thái dương nông trái", "Động mạch màng não giữa trái"]}
    assert {name: tree[name] for names in pairs.values() for name in names} == {name: pair for pair, names in pairs.items() for name in names}


@node
def test_each_fold_wears_the_colour_measured_in_patients(seen):
    """Hồi nào hay chết theo động mạch nào thì tô màu động mạch đó. Hồi chẩm trên và hồi chẩm dưới còn tranh cãi nên tô lẫn; mặt trong phía sau thì trên là não trước, dưới là não sau."""
    def values(fold: str) -> list[float]:
        return [value for name, value in seen["land"].items() if name.startswith(fold)]
    for fold, shares in MEASURED.items():
        aim = (1, 0, -1)[shares.index(max(shares))]
        assert len(values(fold)) >= 2 and all(abs(value - aim) < .15 for value in values(fold)), fold
    assert all(-.7 < value < -.3 for fold in ("Hồi chẩm trên", "Hồi chẩm dưới") for value in values(fold)) and all(-.5 < value < .1 for value in values("Hồi trước chêm"))
    front, back = seen["belt"]          # hồi đai: phía trước và giữa của não trước (93%), phần dưới ở phía sau của não sau
    assert front > .95 and back < -.8
    assert seen["halves"] == {"left": [1, 1], "right": [0, 0]}


def test_the_table_in_the_notes_shows_the_same_numbers():
    """Bảng "Đối chiếu từng hồi não" để người đọc kiểm lại: đúng số của Liu, và cột cuối đúng với màu tô."""
    rows = {cells[0]: cells[1:] for cells in ([cell.strip() for cell in line.strip("|").split("|")] for line in NOTES.split("**Đối chiếu từng hồi não.**")[1].split("\n\n")[1].splitlines()[2:])}
    for fold, shares in MEASURED.items():
        assert [float(cell.replace(",", ".") or 0) for cell in rows[fold][:3]] == [float(share) for share in shares], fold
        assert rows[fold][3] == ("não trước", "não giữa", "não sau")[shares.index(max(shares))], fold
    assert len(rows) == len(MEASURED) + 4 and all("tô lẫn" in rows[fold][3] for fold in ("Hồi chẩm trên", "Hồi chẩm dưới"))


@node
def test_the_dying_area_stays_in_the_middle_artery_share(seen):
    """Vùng chết trong mọi phim vẽ từ trước, theo khoảng cách tới động mạch não giữa trái; bản đồ này đo ở người bệnh thật. Hai bên phải khớp nhau, và đúng số ghi trong tài liệu."""
    after_eight_hours, widest = seen["dead"]
    assert after_eight_hours[1] > .97 and widest[1] > .92 and after_eight_hours[3] == widest[3] == 0
    assert f"{100 * after_eight_hours[1]:.0f}% vùng chết nằm trong phần của não giữa; vùng đói máu rộng nhất thì {100 * widest[1]:.0f}%" in NOTES
    assert "(this.shown / 600) ** .75" in SCENE and "pen: .93" in SCENE          # hai ngưỡng ở trên lấy từ đây: 1 - (.16 + .70 x (480 / 600)^.75) và 1 - .93


@node
def test_the_leg_area_survives_a_blocked_middle_artery(seen):
    """Phần lo chân ở đỉnh đầu do não trước nuôi: tắc não giữa thì mặt và tay yếu nhiều hơn chân. Phần còn lại phải nhỏ, nằm trên cao và sát đường giữa."""
    strip = seen["strip"]
    assert .05 < strip["part"] < .35 and strip["low"] > .60 and strip["wide"] < .35
    assert "(1. - smoothstep(.35, .65, v_feed + v_rear))" in SCENE and FILM.beats[1].say == "Tắc động mạch não giữa: thường mặt và tay yếu hơn chân. Động mạch não trước: chân yếu hơn."
    assert "71 trong 1.160 ca của Kim, 29 trong 1.298 ca của Liu" in NOTES and "71 trong 1.160" not in FILM.beats[1].say


@node
def test_a_tap_says_which_artery_feeds_the_fold(seen):
    """Đang nói ai nuôi vùng nào thì bấm vào não phải trả lời đúng câu đó; hai bên gần ngang nhau thì nói là giáp ranh."""
    assert seen["taps"] == ["Hồi: động mạch não trước nuôi", "Hồi: động mạch não giữa nuôi", "Hồi: động mạch não sau nuôi", "Hồi: giáp ranh não giữa và não sau", "Hồi: giáp ranh não trước và não sau"]


def test_the_map_is_worked_out_only_when_its_film_opens():
    """Tính bản đồ mất chừng nửa giây trên điện thoại rẻ, nên chỉ tính khi mở phim này; người xem phim khác không phải đợi."""
    assert SCENE.count("mapped(cortex, stem); supplied(cortex); branches(artery);") == 1 and "if (this.step.map) this.chart();" in SCENE and "mapped(groups" not in SCENE
    for name in "ba-mach mat-trong ban-do vung-cu-dong vung-noi vung-nhin".split():
        assert f"{{key: '{name}', map: 1, " in SCENE, name


@node
def test_the_callosum_sits_just_under_its_artery(seen):
    """Thể chai vẽ thêm phải vừa khít chỗ trống của lưới: mép trên ở ngay dưới động mạch quanh thể chai, không quá 6 mm."""
    roof = [tuple(map(float, pair)) for pair in re.findall(r"\[(-?\.\d+), (\.\d+)\]", re.search(r"const ROOF = (\[\[\.20, .*?\]\]);", SCENE).group(1))]
    checked = 0
    for (z1, y1), (z2, y2) in zip(roof, roof[1:]):
        for z, artery in ((float(z), y) for z, y in seen["crest"].items() if min(z1, z2) <= float(z) < max(z1, z2) and -.22 < float(z) < .28 and y1 > .4 and y2 > .4):
            top = y1 + (y2 - y1) * (z - z1) / (z2 - z1); checked += 1
            assert -.02 < artery - top < .06, (z, artery, top)
    assert checked >= 8 and "this.deep.scale.x = s.apart > .02 ? -1 : 1" in SCENE


@node
def test_a_tap_names_the_job_and_the_right_side(seen):
    said = seen["said"]
    assert said["Hồi trước trung tâm (vỏ vận động), trái"].endswith(": cử động nửa người bên phải") and said["Hồi trước trung tâm (vỏ vận động), phải"].endswith(": cử động nửa người bên trái")
    assert said["Cực chẩm trái"].endswith(": nhìn về bên phải") and said["Hồi trán dưới, phần tam giác (vùng Broca), trái"].endswith(": nói") and said["Bán cầu tiểu não trái"].endswith(": giữ thăng bằng")
    assert not [text for text in said.values() if text.endswith(": nói") and "phải:" in text] and said["Hồi góc trái"] == "Hồi góc trái"          # vùng nào chưa nói tới thì chỉ đọc tên


def test_the_scenes_lose_the_left_side_and_the_view_loses_the_right():
    assert " ".join(beat.scenes for beat in FILM.beats) == "ba-mach mat-trong ban-do vung-cu-dong vung-noi vung-nhin song-lai"
    jobs = {name: float(re.search(r"\bjob: ([\d.]+)", scene(name)).group(1)) for name in ("vung-cu-dong", "vung-noi", "vung-nhin")}
    assert jobs == {"vung-cu-dong": 1, "vung-noi": 2, "vung-nhin": 3} and "job:" not in scene("ban-do") and "lost" not in scene("ban-do")
    assert "rot = v_own * mine * step(0., v_at.x)" in SCENE and "uGone * smoothstep(-.015, .045, vAt)" in SCENE          # hỏng bên trái (x dương), tối nửa bên phải khung hình
    dead, dark = (float(re.search(rf"{key}: span\(t, [\d.]+, ([\d.]+)\)", scene("vung-nhin")).group(1)) for key in ("lost", "blind"))
    assert dead < float(re.search(r"blind: span\(t, ([\d.]+)", scene("vung-nhin")).group(1)) < dark          # vùng não chết rồi mới mất tầm nhìn
    assert re.findall(r"\['([^']+)', at", scene("vung-cu-dong") + "]") == ["Mặt và tay phải: yếu", "Chân phải: ít bị hơn", "Mặt và tay phải: tê"] and "ở cả hai mắt" in scene("vung-nhin")


def test_the_note_about_the_arteries_leaves_with_their_colours():
    """Câu nhắc về động mạch não giữa đi với hai cảnh tô theo mạch máu. Sang bản đồ việc của từng vùng thì cất đi: hình đã nói chuyện khác, để lại chỉ thêm chữ."""
    every = [beat for story in (*mechanism.STORIES.values(), *mechanism.EXTRAS.values()) for beat in story.beats]
    assert [beat for beat in every if beat.first] == [FILM.beats[0]] and FILM.beats[0].note and FILM.beats[0].then
    told = mechanism.stories_data()["extra"]["map"]["beats"]
    assert [beat.get("first") for beat in told] == [1, None, None, None, None]
    assert "it.first && p && p + 1 === it.scenes.length ? '' : it.note" in (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")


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
    assert all(f"docs/anh/{name}" in readme and (config.PROJECT_ROOT / "docs" / "anh" / name).exists() for name in ("42_ban_do_nao.jpg", "43_ba_cap_dong_mach.jpg"))
