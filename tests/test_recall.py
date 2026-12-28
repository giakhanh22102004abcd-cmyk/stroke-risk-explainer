"""Hỏi lại sau phim: câu hỏi khớp với phim vừa xem, câu trả lời về tới nhân viên, và nơi khác không nhận được gì."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

pytest.importorskip("fastapi")

from stroke_advisor import config, mechanism  # noqa: E402
from stroke_advisor.demo_page import MECHANISM_DIR  # noqa: E402
from test_web import admin, app, csrf  # noqa: E402, F401
from test_web_patient import give_link, person_of, save, stored  # noqa: E402

SCENE = (MECHANISM_DIR / "mechanism.js").read_text(encoding="utf-8")
PLAYER = (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
FILMS = {**mechanism.STORIES, "together": mechanism.TOGETHER}


def scenes(key: str) -> list[str]:
    return [name for beat in FILMS[key].beats for name in beat.scenes.split()]


def test_every_question_is_short_and_has_one_right_answer():
    for key, it in mechanism.ASKS.items():
        assert len(it.ask.split()) <= 14 and it.ask.endswith("?") and len(it.why.split()) <= 19 and it.why.endswith("."), key
        assert 2 <= len(set(it.picks)) == len(it.picks) <= 4 and 0 <= it.right < len(it.picks) and it.topic, key
        for name in filter(None, (it.scene, it.back)):
            assert f"{{key: '{name}'" in SCENE, (key, name)
    call, pills = mechanism.ASKS["goi"], mechanism.ASKS["thuoc"]
    assert "115" in call.picks[call.right] and not any("115" in line for i, line in enumerate(call.picks) if i != call.right)
    assert "hỏi bác sĩ" in pills.picks[pills.right] and pills.cite in {cite for _, cite, _ in mechanism.COMMON_SOURCES}


def test_the_place_asked_about_is_the_place_the_film_showed():
    """Hỏi "mạch máu hẹp dần ở đâu" sau phim nào thì cảnh chiếu lại phải là một cảnh của chính phim đó."""
    seen = {"Cổ": "Mạch cổ", "Tim": "Tim", "Đầu": "Não"}
    assert mechanism.asks_of(mechanism.PRIOR) == ("goi", "thuoc")                               # người đã đột quỵ: nguyên nhân mỗi người một khác, không hỏi chỗ nào
    for key, story in mechanism.STORIES.items():
        if key == mechanism.PRIOR:
            continue
        where, call, *more = mechanism.asks_of(key)
        it = mechanism.ASKS[where]
        assert it.picks == mechanism.PLACES and it.back in scenes(key) and seen[it.picks[it.right]] in [beat.title for beat in story.beats], key
        assert call == "goi" and more in ([], ["thuoc"], ["hut"]), key
    assert mechanism.ASKS["co"].back in scenes("together")
    assert mechanism.asks_of("bmi") == ("co", "goi") and mechanism.asks_of(mechanism.AFIB) == ("nhi", "goi", "thuoc")


@pytest.mark.skipif(shutil.which("node") is None, reason="cần Node.js")
def test_one_film_for_many_illnesses_asks_about_the_pills_first():
    run = """global.window = global; global.document = {}; global.matchMedia = () => ({}); global.StrokeMechanismParts = {}; global.StrokeMechanism = {};
(0, eval)(require('fs').readFileSync(process.argv[1], 'utf8')); let text = ''; process.stdin.on('data', part => { text += part; }).on('end', () => { const {stories, together} = StrokeMechanism.read(text);
const asks = (...keys) => StrokeMechanism.compose(keys.map(key => ({key, organ: '', text: ''})), together, stories).asks; process.stdout.write(JSON.stringify([asks('smoking', 'hypertension'), asks('smoking', 'bmi'), asks('bmi', 'age'), stories.bleeding.asks])); });"""
    done = subprocess.run(["node", "-e", run, str(MECHANISM_DIR / "player.js")], input=mechanism.stories_json().replace("<\\/", "</"), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    assert json.loads(done.stdout) == ["co goi thuoc", "co goi hut", "co goi", "vo goi thuoc"]


def test_answers_reach_the_staff_who_can_explain_again(admin):
    person = person_of(save(admin))
    link = give_link(admin, person)
    page = admin.get(link).text
    assert f'action="{link}/nho-lai" data-recall hidden' in page and "Nên nói lại" not in admin.get(f"/nguoi/{person}").text
    sent = {"csrf": csrf(admin), "cau": json.dumps({"co": 1, "goi": 0, "thuoc": 0})}
    assert admin.post(f"{link}/nho-lai", data=sent).status_code == 204
    assert stored(admin, person)["recall"] == {"clear": 1, "of": 3, "again": [mechanism.ASKS["goi"].topic, mechanism.ASKS["thuoc"].topic]}
    for place in (f"/nguoi/{person}", f"/nguoi/{person}/kham"):
        shown = admin.get(place)
        assert shown.status_code != 200 or "Nên nói lại: gọi 115 ngay" in shown.text, place
    assert "nhớ đúng 1 trong 3 điều" in admin.get(f"/nguoi/{person}").text and "Bệnh nhân trả lời câu hỏi sau phim" in admin.get("/quan-tri/nhat-ky").text
    # Lần sau trả lời đúng hết thì lời nhắc cũ không còn
    assert admin.post(f"/nguoi/{person}/nho-lai", data={**sent, "cau": json.dumps({"co": 1, "goi": 1, "thuoc": 1})}).status_code == 204
    shown = admin.get(f"/nguoi/{person}").text
    assert "Nên nói lại" not in shown and "nhớ đúng cả 3 điều" in shown


def test_only_real_answers_are_kept(admin):
    person = person_of(save(admin))
    link, token = give_link(admin, person), csrf(admin)
    for bad in ("", "{}", "[1]", '{"co": 2}', '{"khac": 1}', '{"co": "1"}', "{" + "x" * 900):
        assert admin.post(f"{link}/nho-lai", data={"csrf": token, "cau": bad}).status_code == 400, bad[:20]
    assert admin.post(f"{link}/nho-lai", data={"csrf": "sai", "cau": '{"co": 1}'}).status_code == 400          # biểu mẫu giả
    assert admin.post("/toi/khong-co-that/nho-lai", data={"csrf": token, "cau": '{"co": 1}'}).status_code == 404
    assert stored(admin, person)["recall"] is None and mechanism.recalled({"bỏ rồi": 1}) is None


def test_the_public_page_sends_nothing():
    """Trang giới thiệu có phần hỏi lại, nhưng không có chỗ gửi; người bệnh được báo trước trên trang riêng của họ."""
    page = (config.PROJECT_ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert mechanism.ASKS["goi"].ask in page and "data-recall" not in page
    assert re.search(r"if \(paper\) \{[^}]*fetch\(paper\.action", PLAYER) and PLAYER.count("fetch(paper.action") == 1
    assert "at ? '' : first ? data.check[4] : form() ? data.check[1]" in PLAYER and "nơi khám" in mechanism.CHECK_SEEN.lower()
