"""Đo xem phim có giúp hiểu hơn không: cùng một người, cùng một câu, trước và sau khi xem. Và điều nào nhiều người chưa rõ nhất."""

from __future__ import annotations

import json
import re
from datetime import timedelta
from math import comb

import pytest

pytest.importorskip("fastapi")

from stroke_advisor import config, mechanism  # noqa: E402
from stroke_advisor.demo_page import MECHANISM_DIR  # noqa: E402
from stroke_advisor.web import db as storage  # noqa: E402
from stroke_advisor.web import follow  # noqa: E402
from test_web import admin, app, csrf  # noqa: E402, F401
from test_web_patient import give_link, person_of, save  # noqa: E402

PLAYER = (MECHANISM_DIR / "player.js").read_text(encoding="utf-8")
CALL, PILLS = mechanism.ASKS["goi"].topic, mechanism.ASKS["thuoc"].topic


def tell(client, link: str, when: str = "", **marks: int) -> None:
    assert client.post(f"{link}/nho-lai", data={"csrf": csrf(client), "cau": json.dumps(marks), "luc": when}).status_code == 204


def board(client) -> tuple[dict, dict]:
    with client.app.state.db.connect() as conn:
        return follow.unclear(conn, None), follow.helped(conn, None)


def fill(client, person: int, pairs: list[tuple[int, int]]) -> None:
    """Chép hồ sơ ``person`` thành nhiều người, mỗi người một cặp câu trả lời (trước, sau) về việc gọi 115."""
    with client.app.state.db.connect() as conn:
        row = dict(conn.execute("SELECT * FROM people WHERE id = ?", (person,)).fetchone())
        del row["id"]
        for n, (before, after) in enumerate(pairs):
            row.update(row_no=1000 + n, code=f"T{n}", name=f"Người {n}", recall=json.dumps({"goi": after}), before_after=json.dumps({"truoc": {"goi": before}, "sau": {"goi": after}}))
            conn.execute(f"INSERT INTO people ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", tuple(row.values()))


def test_the_chance_is_the_exact_mcnemar_test():
    assert follow.by_chance(10, 0) == pytest.approx(2 / 1024) and follow.by_chance(8, 1) == follow.by_chance(1, 8) == pytest.approx(20 / 512)
    assert follow.by_chance(5, 5) == follow.by_chance(0, 0) == follow.by_chance(1, 0) == 1


def test_forty_people_are_enough_to_see_a_film_that_really_helps():
    """Các con số ở docs/03: khả năng nhận ra, tính trọn mọi trường hợp chứ không mô phỏng."""
    def seen(n: int, up: float, down: float = .05) -> int:
        return round(100 * sum(comb(n, g) * comb(n - g, lost) * up ** g * down ** lost * (1 - up - down) ** (n - g - lost)
                               for g in range(n + 1) for lost in range(n - g + 1) if g > lost and follow.by_chance(g, lost) < .05))
    text = (config.PROJECT_ROOT / "docs" / "03_web_va_quy_trinh.md").read_text(encoding="utf-8")
    assert follow.ENOUGH == 40 and f"40 người cho {seen(40, .3)}% đến {seen(40, .4)}% khả năng nhận ra; 30 người thì chỉ {seen(30, .3)}% đến {seen(30, .4)}%" in text
    # Phim không giúp gì thì hiếm khi bị khen nhầm: đổi sang đúng hay sang sai ngang nhau
    assert seen(40, .15, .15) <= 2.5


def test_asking_first_is_off_until_the_staff_turn_it_on(admin):
    person = person_of(save(admin))
    link = give_link(admin, person)
    assert "data-before" not in admin.get(link).text and "Bắt đầu đo" in admin.get("/hoi-tham").text and "chưa treo áp phích" in admin.get("/hoi-tham").text
    assert admin.post("/hoi-tham/do-phim", data={"csrf": "sai", "bat": "1"}).status_code == 400
    admin.post("/hoi-tham/do-phim", data={"csrf": csrf(admin), "bat": "1"})
    page = admin.get("/hoi-tham").text
    assert "Đang đo, chưa ai trả lời đủ hai lần" in page and "Dừng đo" in page and "Đo xem phim có giúp không" in admin.get("/quan-tri/nhat-ky").text
    assert "data-recall data-before hidden" in admin.get(link).text
    # Trả lời trước rồi thì không hỏi trước lần nữa; hỏi trước chưa phải là "chưa rõ" để nói lại
    tell(admin, link, "truoc", goi=0, thuoc=1)
    assert "data-before" not in admin.get(link).text and "Nên nói lại" not in admin.get(f"/nguoi/{person}").text
    tell(admin, link, co=1, goi=1, thuoc=1)
    assert "Đang đo: 1 trong 40 người đã trả lời cả hai lần" in admin.get("/hoi-tham").text
    # Xem lại lần nữa, hay trả lời "trước" lần nữa, thì cặp đầu tiên vẫn giữ nguyên
    tell(admin, link, "truoc", goi=1)
    tell(admin, link, co=1, goi=0, thuoc=0)
    again, first = board(admin)
    assert [(it["before"], it["after"], it["of"]) for it in first["rows"]] == [(0, 1, 1), (1, 1, 1)] and {it["topic"] for it in again["rows"]} == {PILLS, CALL}
    admin.post("/hoi-tham/do-phim", data={"csrf": csrf(admin)})
    assert "Đo tiếp" in admin.get("/hoi-tham").text and "data-before" not in admin.get(give_link(admin, person_of(save(admin, code="NL2")))).text


def test_someone_who_saw_the_film_already_is_not_counted(admin):
    link = give_link(admin, person_of(save(admin)))
    tell(admin, link, co=1, goi=1)
    admin.post("/hoi-tham/do-phim", data={"csrf": csrf(admin), "bat": "1"})
    assert "data-before" not in admin.get(link).text
    tell(admin, link, "truoc", goi=0)
    tell(admin, link, co=1, goi=1)
    assert board(admin)[1]["people"] == 0


def test_the_verdict_waits_for_forty_people_and_can_say_no(admin):
    person = person_of(save(admin))
    fill(admin, person, [(0, 1)] * 20 + [(1, 1)] * 19)
    assert board(admin)[1]["say"] == "Đang đo: 39 trong 40 người đã trả lời cả hai lần"
    fill(admin, person, [(1, 0)])
    told = board(admin)[1]
    assert told["say"] == "Xem phim xong, thêm 19 trong 40 người nắm rõ" and "20 người từ chưa rõ thành rõ, 1 người ngược lại" in told["note"]
    assert "p < 0,001" in told["note"] and "Chưa có nhóm không xem phim để so" in told["note"] and told["say"] in admin.get("/hoi-tham").text


@pytest.mark.parametrize("pairs, say, sure", [
    ([(0, 1)] * 5 + [(1, 0)] * 4 + [(1, 1)] * 31, "Chưa thấy phim giúp hiểu hơn", "vẫn có thể do tình cờ (McNemar, p = 1,000)"),
    ([(0, 1)] * 1 + [(1, 0)] * 12 + [(1, 1)] * 27, "Xem phim xong, nhiều người lại hiểu sai", "Cần xem lại phim hoặc câu hỏi (McNemar, p = 0,003)"),
])
def test_a_film_that_does_not_help_is_told_plainly(admin, pairs, say, sure):
    fill(admin, person_of(save(admin)), pairs)
    told = board(admin)[1]
    assert told["say"] == say and sure in told["note"]


def test_the_point_most_people_missed_comes_first(admin):
    person = person_of(save(admin))
    fill(admin, person, [(0, 0)] * 7 + [(1, 1)] * 5)
    tell(admin, give_link(admin, person), co=1, goi=1, thuoc=0)
    said = board(admin)[0]
    assert said["people"] == 13 and [(it["topic"], len(it["who"]), it["of"]) for it in said["rows"]] == [(CALL, 7, 13), (PILLS, 1, 1)]
    page = admin.get("/hoi-tham").text
    assert "7 trong 13 người" in page and "Người 6</a>" in page and page.index("Gọi 115 ngay") < page.index("Đừng tự ngưng")


def test_a_week_later_the_staff_ask_one_question_on_the_phone(admin):
    person = person_of(save(admin))
    link, token = give_link(admin, person), csrf(admin)
    assert admin.post(f"/nguoi/{person}/con-nho", data={"csrf": token, "nho": "1"}).status_code == 400          # chưa xem phim thì chưa có gì để nhớ
    tell(admin, link, "truoc", goi=0)
    tell(admin, link, co=1, goi=1)
    step = re.search(r'name="viec" value="([a-z-]+)"', admin.get(link).text).group(1)
    admin.post(f"{link}/viec-dau-tien", data={"csrf": token, "viec": step})
    assert "Hỏi thêm:" not in admin.get("/hoi-tham").text
    with admin.app.state.db.connect() as conn:          # tám ngày trôi qua
        conn.execute("UPDATE people SET recall_at = ?, first_step_at = ?", [storage.stamp(storage.now() - timedelta(days=8))] * 2)
    asked = admin.get("/hoi-tham").text
    assert f"“{mechanism.ASKS['goi'].ask}”" in asked and "Bảy ngày sau" not in asked
    admin.post(f"/nguoi/{person}/con-nho", data={"csrf": token, "nho": "1"})
    page, [row] = admin.get("/hoi-tham").text, board(admin)[1]["rows"]
    assert "Hỏi thêm:" not in page and "Bảy ngày sau" in page and (row["before"], row["after"], row["later"], row["later_of"]) == (0, 1, 1, 1)


def test_only_those_the_viewer_may_open_are_counted(admin):
    fill(admin, person_of(save(admin)), [(0, 0)] * 3)
    with admin.app.state.db.connect() as conn:
        conn.execute("UPDATE campaigns SET restricted = 1")
        outsider = {"id": 999, "role": "staff"}
        assert follow.unclear(conn, outsider) == {"people": 0, "rows": []} and follow.helped(conn, outsider)["people"] == 0 and follow.unclear(conn, None)["people"] == 3


def test_the_page_never_says_right_or_wrong_before_the_film():
    """Nói đúng sai trước khi xem thì hết phim ai cũng trả lời đúng, và phép đo mất nghĩa."""
    before = PLAYER[PLAYER.index("if (quiz.ahead) {"):PLAYER.index("const beats = tale(disease).beats, [end]")]
    assert "return then()" in before and "text(" not in before and "Đúng rồi" not in before
    assert "filter(it => data.asks[it][1])" in PLAYER and "Bỏ qua, xem phim" in PLAYER          # chỉ hỏi trước câu không nói về phim, và bỏ qua được
    assert "Chưa cần đúng" in mechanism.CHECK_FIRST and len(mechanism.CHECK_FIRST.split()) <= 19


def test_the_one_week_plan_says_what_the_program_does():
    plan = (config.PROJECT_ROOT / "docs" / "05_thu_that.md").read_text(encoding="utf-8")
    assert f'"{mechanism.ASKS["goi"].ask}"' in plan and plan.count(f"{follow.ENOUGH} người") >= 5 and "p dưới 0,05" in plan
    assert "docs/05_thu_that.md" in (config.PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    assert "Chưa treo áp phích gọi 115, chưa chiếu phim ở phòng chờ" in plan          # hai thứ có sẵn câu trả lời của câu hỏi chính
