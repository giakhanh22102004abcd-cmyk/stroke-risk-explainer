"""Phiếu duyệt cho bác sĩ: không được sót câu nào mà bệnh nhân sẽ thấy, không hỏi một câu hai lần, và dấu của bác sĩ chỉ tính cho đúng
câu chữ họ đã đọc."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import config, guidelines, mechanism
from stroke_advisor.demo_page import MECHANISM_DIR, PAGE_ASSETS

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="cần Node để chạy mã của phiếu")
SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")


def run(body: str, **values) -> object:
    """Chạy một đoạn JavaScript với ``R`` là review.js, ``list`` là các thẻ của phiếu và ``input`` là dữ liệu truyền vào."""
    data = mechanism.stories_data()
    steps = {name: {"do": step.do, "careful": step.careful, "source": step.source, "url": step.url} for name, step in guidelines.FIRST_STEPS.items()}
    script = (f"require({json.dumps(str(MECHANISM_DIR / 'review.js'))}); const R = globalThis.StrokeReview;"
              "const {data, steps, ...input} = JSON.parse(require('fs').readFileSync(0, 'utf8')), list = R.cards(data, steps); let out;" + body
              + "; process.stdout.write(JSON.stringify(out));")
    done = subprocess.run(["node", "-e", script], input=json.dumps({"data": data, "steps": steps, **values}), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


@pytest.fixture(scope="module")
def cards():
    return run("out = list")


def test_every_line_a_patient_can_see_is_on_the_sheet_once(cards):
    units = [unit for card in cards for unit in card["units"]]
    said = [unit["say"] for unit in units]
    assert len(said) == len(set(said))                                                         # không hỏi một câu hai lần
    printed = "\n".join(text for unit in units for text in (unit["say"], unit.get("note", ""), unit.get("exact", "")))
    for key, story in {**mechanism.STORIES, "together": mechanism.TOGETHER, **mechanism.EXTRAS}.items():
        for beat in story.beats:
            lines = [beat.say.replace("{n}", "3"), beat.then, beat.note] + ([beat.proof.say, beat.proof.exact] if beat.proof else [])
            assert all(line in printed for line in lines), (key, beat.title)
    for key, it in mechanism.ASKS.items():
        assert f"{it.ask} {it.picks[it.right]}." in said and it.why in printed and all(line in printed for line in it.picks if it.picks != mechanism.PLACES), key
    for name, step in guidelines.FIRST_STEPS.items():
        assert step.do in said and step.careful in printed, name


def test_every_picture_on_the_sheet_is_a_real_scene(cards):
    scenes = set(re.findall(r"(?:\{key: |organ\()'([a-z_-]+)'", SCENE))
    shots = [tuple(shot) for card in cards for unit in card["units"] for shot in unit["scenes"]]
    assert {scene for scene, _ in shots} == {scene for story in (*mechanism.STORIES.values(), mechanism.TOGETHER, *mechanism.EXTRAS.values()) for beat in story.beats for scene in beat.scenes.split()} <= scenes
    assert all(bool(unit["scenes"]) != bool(unit.get("stack")) for card in cards if card["key"] != "recall" for unit in card["units"])          # câu nào cũng có hình, trừ con số, việc cho tuần này và câu hỏi sau phim
    guide = (config.PROJECT_ROOT / "docs" / "03_web_va_quy_trinh.md").read_text(encoding="utf-8")
    signs, log = 3, 8                                                                          # trang thêm vào: ba ô của thẻ "Gọi 115" (bốn dấu hiệu, lúc chờ xe, thanh thời gian) và thẻ "Sổ huyết áp" (test_pressure.py)
    assert f"{sum(len(card['units']) for card in cards) + signs + log} câu, {len(shots)} hình, chia\n{len(cards) + 1} phần" in guide
    first = cards[0]
    assert first["key"] == "hypertension" and [unit["where"] for unit in first["units"]][:6] == ["Tim và mạch", "Tim và mạch", "Mạch cổ", "Mạch cổ", "Cục máu đông", "Não"]      # thẻ đầu kể trọn con đường
    assert all(card["sources"] for card in cards)


def test_the_reference_list_has_every_first_step():
    document = (config.PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")
    for name, step in guidelines.FIRST_STEPS.items():
        assert f"| {step.do} | {step.careful + ' ' if step.careful else ''}| [{step.source}]({step.url}) |" in document, name


def test_marks_belong_to_the_words_the_doctor_read():
    good, wrong, text, after = run("""
        const [a, b] = list[0].units, marks = {[R.idOf(a)]: {ok: true}, [R.idOf(b)]: {ok: false, fix: 'Nói rõ hơn.'}}, all = R.tally(list, marks);
        const text = R.report(list, marks, {who: 'BS. A', field: 'Thần kinh', day: '3/1/2027', general: 'Thiếu rung nhĩ.', named: true}, '2.5.0', 'abc12345');
        a.say += ' Thêm một chữ.';
        out = [all.good.length, all.fix.length, text, R.tally(list, marks).good.length]""")
    assert (good, wrong, after) == (1, 1, 0)                                                    # câu đã đổi thì dấu cũ hết hiệu lực
    assert "bản 2.5.0\nMã nội dung: abc12345\nNgười duyệt: BS. A\nChuyên khoa, nơi làm việc: Thần kinh\nNgày: 3/1/2027\nCho ghi tên trên trang của bệnh nhân: có\n" in text
    assert "Đúng: 1 câu. Cần sửa: 1 câu." in text
    assert "Ý KIẾN CHUNG\nThiếu rung nhĩ." in text and "Nên sửa: Nói rõ hơn." in text and mechanism.STORIES["hypertension"].beats[0].then in text and "CHƯA XEM" in text


def test_ten_minutes_are_spent_on_the_lines_that_could_hurt(cards):
    """Phiếu 10 phút phải có mọi câu nói tới gọi 115, tự ngưng thuốc, hay đi khám ngay; và số câu ghi trong tài liệu là số thật."""
    first = run("out = list.flatMap(card => card.units.filter(unit => R.vital(card, unit)).map(R.idOf))")
    every = run("out = list.flatMap(card => card.units.map(R.idOf))")
    assert {line for line in every if re.search("115|ngưng|đi khám ngay|chống đông|aspirin", line.replace("Bệnh viện Nhân dân 115", ""), re.I)} <= set(first) and len(first) < len(every) / 3
    page_cards = 3 + 8                                                                          # ba ô trang thêm vào thẻ "Gọi 115", và "Sổ huyết áp": tính cả
    for name in ("README.md", "docs/03_web_va_quy_trinh.md", "docs/05_thu_that.md"):
        assert f"{len(first) + page_cards} câu mà sai thì" in (config.PROJECT_ROOT / name).read_text(encoding="utf-8"), name
    signs = run("""const call = [[{where: 'Bốn dấu hiệu', say: 'Méo miệng.', scenes: []}], [{where: 'Trong lúc chờ xe', say: 'Cho nằm nghiêng.', scenes: []}, {where: 'Thanh thời gian', say: 'Phút thứ năm.', scenes: []}]];
        const whole = R.cards(data, steps, [], call); out = [whole.flatMap(card => card.units.filter(unit => R.vital(card, unit))).length, whole.find(card => card.key === 'rescue').units.map(unit => unit.where)]""")
    assert signs[0] == len(first) + 3 and signs[1][0] == "Bốn dấu hiệu" and signs[1][-2:] == ["Trong lúc chờ xe", "Thanh thời gian"]                 # nằm trong thẻ "Gọi 115", dù sau nó còn thẻ khác
    told = run("""const [a] = list[0].units.filter(unit => R.vital(list[0], unit)); out = R.report(list, {[R.idOf(a)]: {ok: true}}, {}, '2')""")
    assert f"Riêng {len(first)} câu mà sai thì nguy hiểm: đã xem 1 câu." in told


def test_numbers_on_a_picture_never_cover_each_other():
    points = [[{"x": 300 + i, "y": 200 + i, "side": "lr"[i % 2]} for i in range(9)], [{"x": x, "y": y, "side": "r"} for x in (0, 600) for y in (0, 400)]]
    for spots in run("out = input.points.map(list => R.badges(list))", points=points):
        assert all(17 <= spot["x"] <= 583 and 17 <= spot["y"] <= 383 for spot in spots)
        assert all((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2 > 30 ** 2 for i, a in enumerate(spots) for b in spots[:i])


def test_the_sheet_travels_with_the_page():
    assert {"review.js", "review.css"} <= set(PAGE_ASSETS) <= set(mechanism.ASSETS)
    code = (MECHANISM_DIR / "review.js").read_text(encoding="utf-8")
    assert "fetch(" not in code and "XMLHttpRequest" not in code and "http" not in code.replace("https?", "")          # dấu của bác sĩ ở lại trên máy, không gửi đi đâu
    assert "@page duyet { size: A4 landscape;" in (MECHANISM_DIR / "review.css").read_text(encoding="utf-8")
    assert "addEventListener('beforeprint'" in code and "không in được" in code                 # trang nằm trong khung bị chặn in thì phải nói ra, không im lặng
