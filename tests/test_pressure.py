"""Sổ huyết áp: số bệnh nhân tự đo ở nhà phải tính đúng, báo đúng lúc, và nhân viên thấy đúng những gì bệnh nhân thấy."""

from __future__ import annotations

import html
import json
import random
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from test_follow import days_ago, say
from test_web import as_csv, csrf, upload
from test_web_patient import admin, app, choose, give_link, person_of, save, stored  # noqa: F401

from stroke_advisor import guidelines, home_pressure
from stroke_advisor.demo_page import PAGE_DIR
from stroke_advisor.web import db as storage
from stroke_advisor.web import pressure, service

WORDS = home_pressure.WORDS
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="cần Node để chạy mã của trang")


def book(*days: list[tuple[int, int]]) -> list[tuple[str, int, int, int]]:
    """Mỗi ngày một danh sách số đo: nửa đầu buổi sáng, nửa sau buổi tối."""
    return [(f"2026-12-{20 + day:02d}", int(k >= len(pairs) / 2), *pair) for day, pairs in enumerate(days) for k, pair in enumerate(pairs)]


# --- Cách tính -----------------------------------------------------------------------------------------------------------
def test_the_average_waits_for_three_days_and_twelve_readings_and_leaves_out_the_first_day():
    first, later = [(190, 110)] * 4, [(130, 80), (134, 82), (128, 78), (127, 79)]
    found = home_pressure.summary(book(first, later, later))
    assert found["mean"] == (130, 80) and found["level"] == "fine" and (found["days"], found["count"]) == (3, 12)                # ngày đầu 190/110 không tính
    for few in (book([(150, 95)] * 6, [(150, 95)] * 6), book(first, later, later[:3])):                                         # hai ngày mười hai lần; ba ngày mười một lần
        found = home_pressure.summary(few)
        assert found["mean"] is None and found["level"] == "left"
        assert home_pressure.say(found) == f"Ghi đủ 3 ngày và 12 lần thì có số trung bình. Bạn đã ghi {found['days']} ngày, {found['count']} lần."
    shuffled = book(first, later, later)
    assert home_pressure.summary(shuffled[4:] + shuffled[:4])["mean"] == (130, 80)                                              # ghi bù ngày đầu sau cùng thì vẫn là ngày đầu


@pytest.mark.parametrize("pair,level", [((135, 84), "high"), ((134, 85), "high"), ((134, 84), "fine"), ((90, 60), "fine"), ((89, 70), "low"), ((120, 59), "low"), ((150, 55), "high")])
def test_each_level_starts_where_the_guideline_says(pair, level):
    found = home_pressure.summary(book([(100, 70)] * 4, [pair] * 4, [pair] * 4))
    assert found["mean"] == pair and found["level"] == level and f"{pair[0]}/{pair[1]}" in home_pressure.say(found)


def test_the_words_carry_the_same_numbers_as_the_rules():
    cut = "/".join(map(str, home_pressure.HIGH))
    assert all(cut in WORDS[name] for name in ("high", "fine", "chart")) and cut == "135/85" and home_pressure.SEVERE == (180, 120) and home_pressure.LOW == (90, 60)
    assert f"{home_pressure.MIN_DAYS} ngày và {home_pressure.MIN_COUNT} lần" in WORDS["left"]
    (low, high), (under, upper) = home_pressure.LIMITS
    assert f"từ {low} tới {high}" in WORDS["wrong"] and f"từ {under} tới {upper}" in WORDS["wrong"]
    assert home_pressure.STEP in guidelines.FIRST_STEPS and "7 ngày liền" in guidelines.FIRST_STEPS[home_pressure.STEP].do
    assert all(url.startswith("https://") for _, url in home_pressure.SOURCES)
    for text in WORDS.values():                                                                                                  # không câu nào bảo đổi thuốc
        assert not re.search(r"(tăng|giảm|đổi|thêm|bớt) (liều|thuốc)", text)


def test_a_very_high_reading_asks_to_measure_again_and_a_second_one_sends_them_to_a_doctor():
    def alarm(*pairs):
        return home_pressure.alarm(home_pressure.summary(book(list(pairs))))

    assert alarm((179, 119)) == "" and alarm((180, 90)) != "" and alarm((150, 120)) != ""
    once, twice = alarm((140, 90), (192, 112)), alarm((192, 112), (188, 110))
    assert once.startswith("192/112 là rất cao. Ngồi nghỉ ít nhất một phút rồi đo lại.") and "Gặp bác sĩ" not in once
    assert twice.startswith("Hai lần liền đều rất cao, lần cuối 188/110. Gặp bác sĩ ngay hôm nay, đừng đợi nhân viên gọi.")
    assert all(text.endswith(WORDS["danger"]) and "gọi 115 ngay" in text for text in (once, twice))
    assert alarm((192, 112), (150, 90)) == ""                                                                                    # đo lại thấy xuống thì thôi báo
    assert home_pressure.told(home_pressure.summary(book([(192, 112), (150, 90)]))) == \
        "Tự đo ở nhà 1 ngày, 2 lần, chưa đủ 3 ngày và 12 lần để tính trung bình. Có 1 lần từ 180/120, gần nhất 192/112."         # nhưng nhân viên vẫn được biết


@pytest.mark.parametrize("top,low", [("80", "150"), ("120", "120"), ("301", "90"), ("150", "201"), ("59", "40"), ("120", "29"), ("", "80"), ("12o", "80"), ("120.5", "80"), ("-120", "80")])
def test_impossible_numbers_are_refused(top, low):
    with pytest.raises(ValueError):
        home_pressure.read(top, low)
    assert home_pressure.read(" 300 ", "200") == (300, 200)                                                                      # số rất cao mà máy đo được thì phải nhận, để còn báo


@needs_node
def test_the_browser_computes_the_same_as_the_server():
    pick = random.Random(29)
    books = [[]] + [[(f"2026-12-{pick.randint(20, 20 + pick.randint(0, 8))}", pick.randint(0, 1), top := pick.randint(80, 215), pick.randint(40, min(top - 1, 135)))
                     for _ in range(pick.randint(1, 30))] for _ in range(300)]
    typed = [["80", "150"], ["120", "120"], ["301", "90"], ["300", "200"], [" 150", "90 "], ["", "80"], ["12o", "80"], ["120.5", "80"], ["1e2", "60"], ["60", "30"]]
    script = (f"globalThis.window = globalThis; globalThis.document = {{querySelectorAll: () => []}}; require({json.dumps(str(PAGE_DIR / 'pressure.js'))}); const P = StrokePressure;"
              "const {books, typed, words, sources} = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
              "const out = {books: books.map(rows => { const found = P.summary(rows); return [found, P.say(found, words), P.alarm(found, words)]; }), typed: typed.map(pair => P.read(...pair)),"
              " chart: P.show(books[1], words.chart), sheet: P.sheet({words, sources})}; process.stdout.write(JSON.stringify(out));")
    done = subprocess.run(["node", "-e", script], input=json.dumps({"books": books, "typed": typed, "words": WORDS, "sources": home_pressure.SOURCES}), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    out = json.loads(done.stdout)
    levels = set()
    for rows, (found, said, alarm) in zip(books, out["books"]):
        mine = home_pressure.summary(rows)
        levels.add(mine["level"])
        assert found == json.loads(json.dumps(mine)) and said == home_pressure.say(mine) and alarm == home_pressure.alarm(mine)
    assert levels >= {"left", "high", "fine"}

    def read(pair):
        try:
            return list(home_pressure.read(*pair))
        except ValueError:
            return None
    assert out["typed"] == [read(pair) for pair in typed]
    assert out["chart"].count('class="bp__mark') <= len(books[1]) and out["chart"].count("<tr>") == len({row[0] for row in books[1]}) + 1
    said = [unit["say"] for unit in out["sheet"]["units"]]                                                                       # phiếu duyệt có đủ mọi câu bệnh nhân đọc được
    for name in set(WORDS) - {"wrong", "chart"}:                                                                                 # hai câu này chỉ hướng dẫn gõ số và đọc hình
        assert sum(bool(re.fullmatch(re.sub(r"\\\{\w+\\\}", "[^{}]+", re.escape(WORDS[name])), text)) for text in said) == 1, name
    assert len(said) == 8 and len(out["sheet"]["sources"]) == len(home_pressure.SOURCES)                                         # tám câu: cùng con số với test_review.py và tài liệu


# --- Trong ứng dụng --------------------------------------------------------------------------------------------------------
def write(client: TestClient, base: str, top: object, low: object, slot: str = "", **more: str):
    return client.post(f"{base}/huyet-ap", data={"csrf": csrf(client), "luc": slot or pressure.slots()[0][0], "tren": str(top), "duoi": str(low), **more}, follow_redirects=False)


@pytest.fixture
def patient(admin, app):
    """(mã người, đường dẫn riêng, máy của bệnh nhân) của một người đã chọn việc đo huyết áp."""
    person, guest = person_of(save(admin, label="Cô Lan", phone="0912 345 678")), TestClient(app)
    link = give_link(admin, person)
    choose(guest, link, home_pressure.STEP)
    return person, link, guest


def fill(app, person: int, *days: list[tuple[int, int]]) -> None:
    """Ghi thẳng một sổ nhiều ngày, ngày cuối là hôm nay."""
    today = storage.here().date()
    with app.state.db.connect() as conn:
        since = conn.execute("SELECT first_step_at FROM people WHERE id = ?", (person,)).fetchone()[0]
        for back, pairs in enumerate(days):
            for k, pair in enumerate(pairs):
                conn.execute("INSERT INTO readings (person_id, since, day, evening, sbp, dbp, at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                             (person, since, (today - timedelta(days=len(days) - 1 - back)).isoformat(), int(k > 1), *pair, since))


def test_a_patient_keeps_the_log_on_their_own_page(admin, app, patient):
    person, link, guest = patient
    page = guest.get(link).text
    assert WORDS["how"] in page and "Số trên (SYS)" in page and "data-bp" not in page and "Bỏ số vừa lưu" not in page
    assert write(guest, link, 148, 92).headers["location"] == f"{link}#so"
    page = guest.get(link).text
    assert "Bạn đã ghi 1 ngày, 1 lần." in page and "Bỏ số vừa lưu (148/92)" in page and re.search(r"data-bp='\[\[\"[\d-]+\", [01], 148, 92\]\]'", html.unescape(page))
    fill(app, person, *[[(150, 94), (147, 90), (142, 88), (139, 86)]] * 7)
    assert "Trung bình 145/90: cao. Đo ở nhà nên dưới 135/85. Đưa bảng này cho bác sĩ xem." in guest.get(link).text
    for page in (admin.get(f"/nguoi/{person}").text, admin.get(f"/kham/{person}").text):                                          # nhân viên và bác sĩ thấy cùng một bảng
        assert "Tự đo ở nhà 7 ngày, 29 lần: trung bình 145/90, cao." in page and "data-bp='" in page and "/static/page/pressure.js" in page
    assert "Tự đo ở nhà" not in admin.get("/hoi-tham").text
    days_ago(app, person, 8, "asked_at")
    with app.state.db.connect() as conn:
        assert list(service.export_frame(conn, stored(admin, person)["campaign_id"])["Huyết áp đo ở nhà"]) == ["Tự đo ở nhà 7 ngày, 29 lần: trung bình 145/90, cao."]
    assert "Tự đo ở nhà 7 ngày" in admin.get("/hoi-tham").text                                                                   # tới lượt hỏi thì danh sách nói luôn kết quả

    say(guest, link, "xong")                                                                                                     # làm xong thì sổ khép lại, nhân viên vẫn xem được
    assert "data-bp" not in guest.get(link).text and "Tự đo ở nhà 7 ngày" in admin.get(f"/kham/{person}").text
    choose(guest, link, home_pressure.STEP)
    with app.state.db.connect() as conn:                                                                                         # chọn lại là một sổ mới
        conn.execute("UPDATE people SET first_step_at = ? WHERE id = ?", (storage.stamp(storage.now() + timedelta(seconds=5)), person))
    write(guest, link, 128, 79)
    assert "Bạn đã ghi 1 ngày, 1 lần." in guest.get(link).text and "Tự đo ở nhà 1 ngày, 1 lần" in admin.get(f"/nguoi/{person}").text


def test_a_very_high_reading_reaches_the_staff_at_once(admin, app, patient):
    person, link, guest = patient
    write(guest, link, 150, 95)
    assert "0 người tới lượt" in admin.get("/hoi-tham").text
    write(guest, link, 192, 112)
    page = guest.get(link).text
    assert "192/112 là rất cao. Ngồi nghỉ ít nhất một phút rồi đo lại." in page and "gọi 115 ngay." in page and 'role="alert"' in page
    board = admin.get("/hoi-tham").text
    assert "<strong>1 người tới lượt</strong>" in board and "Cần giúp</strong>" in board and "gần nhất 192/112" in board and "0912 345 678" in board
    write(guest, link, 188, 110)
    assert "Hai lần liền đều rất cao, lần cuối 188/110." in guest.get(link).text

    write(guest, link, "", "", bo="1")                                                                                           # bỏ một số gõ nhầm: còn một lần rất cao thì vẫn báo
    assert stored(admin, person)["asked"] == "can-giup" and "192/112 là rất cao." in guest.get(link).text
    write(guest, link, "", "", bo="1")
    assert stored(admin, person)["asked"] == "" and "là rất cao" not in guest.get(link).text and "0 người tới lượt" in admin.get("/hoi-tham").text
    write(guest, link, "", "", bo="1")
    assert write(guest, link, "", "", bo="1").status_code == 303                                                                 # sổ trống thì không có gì để bỏ
    say(guest, link, "can-giup")
    write(guest, link, 150, 95)
    write(guest, link, "", "", bo="1")
    assert stored(admin, person)["asked"] == "can-giup"                                                                          # họ tự bấm "Tôi cần giúp" thì không tự rút lại


def test_wrong_entries_are_explained_and_not_kept(admin, app, patient):
    person, link, guest = patient
    assert write(guest, link, 80, 150).headers["location"] == f"{link}?loi=so#so"
    assert WORDS["wrong"] in guest.get(f"{link}?loi=so").text and WORDS["wrong"] not in guest.get(link).text
    for slot in ("2020-01-01.0", "2026-12-27", "<b>", (storage.here() + timedelta(days=1)).strftime("%Y-%m-%d.0")):              # buổi quá xa, sai dạng, hay chưa tới
        assert write(guest, link, 130, 80, slot).status_code == 400
    assert guest.post(f"{link}/huyet-ap", data={"csrf": "sai", "luc": pressure.slots()[0][0], "tren": "130", "duoi": "80"}).status_code == 400
    with app.state.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0] == 0
    fill(app, person, [(130, 80)] * pressure.MOST)
    refused = write(guest, link, 130, 80)
    assert refused.status_code == 400 and "Sổ đã đủ số lần ghi." in refused.text


def test_only_someone_who_chose_the_task_has_a_log(admin, app):
    person, guest = person_of(save(admin)), TestClient(app)
    link = give_link(admin, person)
    assert WORDS["how"] not in guest.get(link).text and write(guest, link, 130, 80).status_code == 400
    choose(guest, link, "smoking_status")
    assert WORDS["how"] not in guest.get(link).text and write(guest, link, 130, 80).status_code == 400
    choose(admin, f"/nguoi/{person}/trang-benh-nhan", home_pressure.STEP)                                                         # nhân viên ghi hộ khi họ đọc số qua điện thoại
    assert write(admin, f"/nguoi/{person}", 131, 81).headers["location"] == f"/nguoi/{person}/trang-benh-nhan#so"
    assert "Bạn đã ghi 1 ngày, 1 lần." in guest.get(link).text and "Ghi huyết áp đo ở nhà" in admin.get("/quan-tri/nhat-ky").text
    stranger = TestClient(app)
    assert write(stranger, f"/nguoi/{person}", 131, 81).headers["location"].startswith("/dang-nhap")
    admin.post(f"/nguoi/{person}/trang-rieng", data={"csrf": csrf(admin), "viec": "dong"})
    assert write(guest, link, 131, 81).status_code == 404                                                                         # đường dẫn đã đóng thì không ghi được


def test_the_log_leaves_with_the_patient(admin, app, patient):
    person, link, guest = patient
    write(guest, link, 131, 81)
    admin.post(f"/nguoi/{person}/xoa", data={"csrf": csrf(admin), "dong_y": "1"})
    with app.state.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0] == 0


def test_a_log_keeps_the_file_from_being_replaced(admin, app):
    """Bỏ chọn việc rồi thì số đã đo vẫn còn, nên vẫn không được thay tệp làm mất."""
    url = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame([{"Họ tên": "Cô Lan", "Tuổi": 62, "Giới tính": "Nữ", "Tăng huyết áp": "Có"}])), name="Đợt có sổ").headers["location"].split("?")[0]
    person = int(re.search(r'href="/nguoi/(\d+)', admin.get(url).text).group(1))
    choose(admin, f"/nguoi/{person}/trang-benh-nhan", home_pressure.STEP)
    write(admin, f"/nguoi/{person}", 131, 81)
    choose(admin, f"/nguoi/{person}/trang-benh-nhan", "")
    assert stored(admin, person)["first_step"] == ""
    with app.state.db.connect() as conn:
        assert "ghi nhận theo dõi cho 1 người" in service.replace_blocked_reason(conn, int(url.rsplit("/", 1)[1]))


def test_sessions_follow_vietnam_time_wherever_the_server_is():
    utc = lambda *parts: datetime(*parts, tzinfo=timezone.utc)  # noqa: E731
    morning = pressure.slots(utc(2026, 12, 26, 23, 30))                                                                           # 6 giờ 30 sáng 27/12 ở Việt Nam
    assert morning[0] == ("2026-12-27.0", "Sáng nay") and morning[1] == ("2026-12-26.1", "Chiều tối qua") and morning[3] == ("2026-12-25.1", "Chiều tối 25/12")
    evening = pressure.slots(utc(2026, 12, 27, 13, 0))                                                                            # 20 giờ
    assert evening[0] == ("2026-12-27.1", "Chiều tối nay") and evening[1] == ("2026-12-27.0", "Sáng nay") and len(evening) == pressure.SLOTS == 14
    assert storage.local_text("2026-12-26T23:30:00+00:00") == "27/12/2026 06:30"
