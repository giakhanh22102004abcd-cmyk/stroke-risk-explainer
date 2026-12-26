"""Hồ sơ là của bệnh nhân: đồng ý rồi mới lưu, xin sửa hay xoá thì có hạn; và dữ liệu không mất vì hỏng máy."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from test_web import as_csv, csrf, import_demo, upload
from test_web_patient import BINH, admin, app, give_link, person_of, save, stored  # noqa: F401

from stroke_advisor.web import __main__ as command
from stroke_advisor.web import db as storage
from stroke_advisor.web import privacy

LIST = [{"Mã": f"NV{i}", "Họ tên": f"Người {i}", "Tuổi": 40 + i, "Giới tính": "Nữ" if i % 2 else "Nam"} for i in range(4)]


# --- Đồng ý trước khi lưu ------------------------------------------------------------------------------------------------------
def test_nothing_is_kept_without_consent(admin, app):
    page = admin.get("/cham-nhanh").text
    assert 'name="dong_y" value="1">' in page and 'href="/dong-y"' in page                      # ô không được đánh dấu sẵn
    refused = save(admin, dong_y="")
    assert refused.status_code == 400 and "Hãy hỏi bệnh nhân có đồng ý lưu hồ sơ không" in refused.text and f'value="{BINH["label"]}"' in refused.text      # những gì đã nhập vẫn còn
    assert upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(LIST)), name="Chưa hỏi", dong_y="").status_code == 400
    with app.state.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM people").fetchone()[0] == 0
    person = person_of(save(admin))
    assert stored(admin, person)["consent_at"] and "Đồng ý cho lưu hồ sơ:" in admin.get(f"/nguoi/{person}").text
    looked = admin.post("/cham-nhanh", data={"csrf": csrf(admin), "action": "score", "age": "50", "gender": "Male"})
    assert looked.status_code == 200                                                              # chỉ xem thử thì không lưu gì, nên không cần hỏi


def test_a_list_from_before_can_be_confirmed_later(admin, app):
    url = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(LIST)), name="Đợt cũ").headers["location"].split("?")[0]
    assert "Chưa ghi nhận người trong danh sách" not in admin.get(url).text
    with app.state.db.connect() as conn:
        conn.execute("UPDATE campaigns SET consent_at = ''")                                     # như đợt lập bằng phiên bản cũ
    assert "Chưa ghi nhận người trong danh sách" in admin.get(url).text
    admin.post(f"{url}/dong-y", data={"csrf": csrf(admin)})
    page = admin.get(url).text
    assert "Chưa ghi nhận người trong danh sách" not in page and "Xác nhận mọi người đã đồng ý:" in page and "Ghi nhận sự đồng ý" in admin.get("/quan-tri/nhat-ky").text
    assert "Chưa ghi nhận" not in admin.get(import_demo(admin)).text                             # hồ sơ mẫu không phải của ai


def test_the_consent_sheet_says_what_the_law_asks(app):
    page = TestClient(app).get("/dong-y").text                                                    # không cần đăng nhập
    for said in ("dữ liệu cá nhân nhạy cảm", "Để làm gì", "Ai được xem", "Giữ bao lâu", "rút lại sự đồng ý", "2 ngày làm việc", "sửa trong 10 ngày", "xoá trong 20 ngày",
                 "91/2025/QH15", "356/2025/NĐ-CP", "Không đồng ý cũng được"):
        assert said in page, said
    assert "checked" not in page and page.count("<li>") >= 3                                      # mỗi mục đích một ô riêng, không đánh dấu sẵn


# --- Xin sửa, xin xoá ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("asked, reply", [("2026-12-28", "2026-12-30"), ("2026-12-31", "2027-01-04"), ("2027-01-02", "2027-01-05")])
def test_the_reply_is_due_in_two_working_days(asked, reply):
    assert privacy.reply_by(datetime.fromisoformat(asked)).date().isoformat() == reply           # thứ Hai, thứ Năm, thứ Bảy


def test_a_patient_asks_for_erasure_and_it_is_done(admin, app):
    person, guest = person_of(save(admin)), TestClient(app)
    link = give_link(admin, person)
    assert "Xin xoá hồ sơ" in guest.get(link).text
    ask = guest.post(f"{link}/ho-so", data={"csrf": csrf(guest), "xin": "xoa"}, follow_redirects=False)
    assert ask.status_code == 303 and ask.headers["location"] == f"{link}#ho-so"
    row = stored(admin, person)
    wish, today = privacy.request_of(row), storage.here()
    assert f"Nơi khám phải trả lời bạn trước {wish['reply_by']}" in guest.get(link).text and wish["finish_by"] == f"{today + timedelta(days=20):%d/%m/%Y}"
    board = admin.get("/hoi-tham").text
    assert "1 yêu cầu về hồ sơ" in board and f"Trả lời trước {wish['reply_by']}" in board and "mainnav__n" in board
    assert "xin xoá hồ sơ" in admin.get(f"/nguoi/{person}").text
    admin.post(f"/nguoi/{person}/yeu-cau", data={"csrf": csrf(admin), "viec": "tra-loi"})
    assert "Đã trả lời họ." in admin.get("/hoi-tham").text and "Đã trả lời họ</button>" not in admin.get("/hoi-tham").text
    assert "14 ngày" in admin.get(f"/nguoi/{person}/xoa").text
    assert admin.post(f"/nguoi/{person}/xoa", data={"csrf": csrf(admin)}).status_code == 400 and stored(admin, person)["id"] == person
    admin.post(f"/nguoi/{person}/xoa", data={"csrf": csrf(admin), "dong_y": "1"})
    assert guest.get(link).status_code == 404 and "yêu cầu về hồ sơ" not in admin.get("/hoi-tham").text
    assert "theo yêu cầu của họ" in admin.get("/quan-tri/nhat-ky").text


def test_a_request_can_be_taken_back_or_finished(admin, app):
    person, guest = person_of(save(admin)), TestClient(app)
    link = give_link(admin, person)
    ask = lambda kind: guest.post(f"{link}/ho-so", data={"csrf": csrf(guest), "xin": kind}, follow_redirects=False)  # noqa: E731
    assert ask("sua").status_code == 303 and ask("").status_code == 303 and stored(admin, person)["data_ask"] == ""
    assert ask("ban").status_code == 400
    ask("sua")
    admin.post(f"/nguoi/{person}/yeu-cau", data={"csrf": csrf(admin), "viec": "xong"})
    assert stored(admin, person)["data_ask"] == "" and "Xin sửa thông tin" in guest.get(link).text
    assert guest.post(f"{link}/ho-so", data={"csrf": "sai", "xin": "xoa"}).status_code == 400


def test_one_person_can_be_removed_from_an_uploaded_list(admin, app):
    broken = [*LIST, {"Mã": "NV9", "Họ tên": "Thiếu tuổi", "Tuổi": "", "Giới tính": "Nam"}]
    url = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(broken)), name="Đợt bốn người").headers["location"].split("?")[0]
    with app.state.db.connect() as conn:
        people = {row["code"]: row["id"] for row in conn.execute("SELECT id, code FROM people")}
    assert "Nhớ xoá cả dòng của họ trong tệp" in admin.get(f"/nguoi/{people['NV1']}/xoa").text
    for code in ("NV1", "NV9"):                                                                    # một người đã chấm, một dòng lỗi: hai con số của đợt vẫn đúng
        admin.post(f"/nguoi/{people[code]}/xoa", data={"csrf": csrf(admin), "dong_y": "1"})
    with app.state.db.connect() as conn:
        row = conn.execute("SELECT n_total, n_scored FROM campaigns").fetchone()
        assert (row["n_total"], row["n_scored"]) == (3, 3) == (conn.execute("SELECT COUNT(*) FROM people").fetchone()[0], conn.execute("SELECT SUM(ok) FROM people").fetchone()[0])
    assert admin.get(url).status_code == 200


# --- Sao lưu và phục hồi -----------------------------------------------------------------------------------------------------------
def test_a_backup_taken_while_running_has_everything(admin, app, tmp_path):
    """Chép tệp .db bằng tay thì thiếu phần còn nằm trong tệp -wal; bản sao của ứng dụng thì đủ, và là đúng một tệp."""
    database = app.state.db
    person = person_of(save(admin))
    open_reader = sqlite3.connect(database.path)                                                    # có người đang mở, nên phần vừa ghi còn nằm trong -wal
    open_reader.execute("SELECT COUNT(*) FROM people").fetchone()
    with database.connect() as conn:
        conn.execute("UPDATE people SET name = 'Vừa mới ghi' WHERE id = ?", (person,))
    by_hand = tmp_path / "chep-tay.db"
    by_hand.write_bytes(database.path.read_bytes())
    copy = database.backup(tmp_path / "kho" / "ban-sao.db")
    name = lambda path: sqlite3.connect(path).execute("SELECT name FROM people WHERE id = ?", (person,)).fetchone()[0]  # noqa: E731
    assert name(copy) == "Vừa mới ghi" != name(by_hand)
    assert [file.name for file in copy.parent.iterdir()] == ["ban-sao.db"]
    assert os.name == "nt" or copy.stat().st_mode & 0o077 == 0
    open_reader.close()


def test_the_command_can_write_vietnamese_to_a_log_file(tmp_path):
    """Trên Windows, đầu ra chuyển vào tệp dùng bảng mã thiếu chữ Việt: máy chủ chạy nền từng dừng ngay ở dòng báo đầu tiên."""
    storage.Database(tmp_path / "web.db")
    done = subprocess.run([sys.executable, "-m", "stroke_advisor.web", "backup", "--db", str(tmp_path / "web.db"), "--to", str(tmp_path / "kho")],
                          env={**os.environ, "PYTHONIOENCODING": "cp1252"}, capture_output=True)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")[-400:]
    assert "Đã sao lưu vào" in done.stdout.decode("utf-8") and len(list((tmp_path / "kho").glob("*.db"))) == 1


def test_restore_brings_the_old_data_back_and_keeps_the_new(admin, app, tmp_path):
    database = app.state.db
    person = person_of(save(admin))
    copy = database.backup(tmp_path / "hom-qua.db")
    admin.post(f"/nguoi/{person}/xoa", data={"csrf": csrf(admin), "dong_y": "1"})
    later = person_of(save(admin, label="Người mới", code="BN9"))
    assert command.main(["restore", str(copy), "--db", str(database.path)]) == 0
    with database.connect() as conn:
        assert [row["id"] for row in conn.execute("SELECT id FROM people")] == [person] and conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert admin.get("/tong-quan", follow_redirects=False).headers["location"].startswith("/dang-nhap")          # mọi người đăng nhập lại
    aside = next(database.path.parent.glob("*-truoc-phuc-hoi-*.db"))
    assert sqlite3.connect(aside).execute("SELECT name FROM people").fetchall() == [("Người mới",)] and later
    for wrong in (tmp_path / "khong-co.db", database.path):
        assert command.main(["restore", str(wrong), "--db", str(database.path)]) == 1
    (tmp_path / "la.db").write_text("không phải cơ sở dữ liệu " * 50, encoding="utf-8")
    sqlite3.connect(tmp_path / "khac.db").execute("CREATE TABLE people (id)")
    for wrong in ("la.db", "khac.db"):
        assert command.main(["restore", str(tmp_path / wrong), "--db", str(database.path)]) == 1


def test_an_old_backup_opens_in_the_new_version(tmp_path):
    """Bản sao của phiên bản cũ, chưa có các cột mới, phục hồi xong vẫn chạy."""
    old = storage.Database(tmp_path / "cu.db")
    copy = old.backup(tmp_path / "ban-sao-cu.db")
    conn = sqlite3.connect(copy)
    for statement in ("DROP INDEX people_by_step", "DROP INDEX people_by_ask", *(f"ALTER TABLE people DROP COLUMN {name}" for name in ("asked", "done_steps", "data_ask", "data_ask_at"))):
        conn.execute(statement)
    conn.commit()
    conn.close()
    new = storage.Database(tmp_path / "moi.db")
    new.restore(copy)
    with new.connect() as conn:
        assert {"asked", "done_steps", "data_ask", "data_ask_at"} <= {row[1] for row in conn.execute("PRAGMA table_info(people)")}


def test_one_backup_a_day_for_two_weeks(tmp_path):
    database, folder = storage.Database(tmp_path / "stroke_web.db"), tmp_path / "sao-luu"
    folder.mkdir()
    for day in range(1, 21):
        (folder / f"stroke_web-202611{day:02d}.db").write_bytes(b"")
    (folder / "stroke_web-20261101-0900.db").write_bytes(b"")                                       # bản tự tay lấy thì không ai xoá
    made = database.daily_backup(folder)
    assert made is not None and database.daily_backup(folder) is None
    kept = database.backups(folder)
    assert len(kept) == storage.KEEP_BACKUPS == 14 and kept[0] == made and (folder / "stroke_web-20261101-0900.db").exists()
    assert storage.KEEP_BACKUPS < privacy.FINISH_DAYS[privacy.ERASE]                                # xoá một người thì bản sao cũng hết trước hạn của luật
    assert command.main(["backup", "--db", str(database.path), "--to", str(tmp_path / "usb")]) == 0 and len(list((tmp_path / "usb").iterdir())) == 1


def test_admin_downloads_a_backup_and_staff_cannot(admin, app, tmp_path):
    stale = app.state.db.path.with_name(".tai-ve-cu.db")
    stale.write_bytes(b"")
    os.utime(stale, (0, 0))                                                                          # bản tạm của một lần tải đứt mạng
    got = admin.post("/quan-tri/du-lieu/tai-ve", data={"csrf": csrf(admin)})
    assert got.status_code == 200 and got.content.startswith(b"SQLite format 3\x00") and ".db" in got.headers["content-disposition"]
    assert not list(app.state.db.path.parent.glob(".tai-ve-*")) and "Tải bản sao lưu" in admin.get("/quan-tri/nhat-ky").text
    assert "Chưa bật sao lưu hằng ngày" in admin.get("/quan-tri/du-lieu").text
    guest = TestClient(app)
    assert guest.post("/quan-tri/du-lieu/tai-ve", data={"csrf": csrf(guest)}, follow_redirects=False).status_code == 303
    assert admin.post("/quan-tri/du-lieu/tai-ve", data={"csrf": "sai"}).status_code == 400


def test_times_of_requests_are_kept_in_utc(admin, app):
    person = person_of(save(admin))
    admin.post(f"/nguoi/{person}/ho-so", data={"csrf": csrf(admin), "xin": "sua"})
    assert datetime.fromisoformat(stored(admin, person)["data_ask_at"]).tzinfo == timezone.utc
