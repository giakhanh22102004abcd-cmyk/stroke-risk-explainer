"""Hỏi thăm: việc nào bệnh nhân đã chọn thì đúng bảy ngày sau có người hỏi lại, ai cần giúp thì được thấy ngay."""

from __future__ import annotations

import json
import re
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from test_web import as_csv, csrf, upload
from test_web_patient import BINH, admin, app, choose, give_link, person_of, save, stored  # noqa: F401

from stroke_advisor.web import db as storage
from stroke_advisor.web import follow, service


def days_ago(app, person: int, days: float, column: str = "first_step_at") -> None:
    with app.state.db.connect() as conn:
        conn.execute(f"UPDATE people SET {column} = ? WHERE id = ?", (storage.stamp(storage.now() - timedelta(days=days)), person))


def say(client: TestClient, base: str, word: str, **more: str):
    return client.post(f"{base}/tra-loi", data={"csrf": csrf(client), "tra_loi": word, **more}, follow_redirects=False)


def test_a_chosen_task_comes_up_after_seven_days(admin, app):
    person = person_of(save(admin))
    link = give_link(admin, person)
    assert "Chưa ai chọn việc" in admin.get("/hoi-tham").text
    choose(TestClient(app), link, "smoking_status")
    early = admin.get("/hoi-tham").text
    assert "<strong>0 người tới lượt</strong>, 1 người đang làm" in early and "mainnav__n" not in early
    days_ago(app, person, 6.9)
    assert "0 người tới lượt" in admin.get("/hoi-tham").text
    days_ago(app, person, 7.1)
    assert "Nhân viên y tế sắp hỏi thăm bạn về việc này." in TestClient(app).get(link).text                              # quá ngày thì không hẹn một ngày đã qua
    page = admin.get("/hoi-tham").text
    assert "<strong>1 người tới lượt</strong>" in page and "Gọi 1800 6606" in page and "Chọn 7 ngày trước" in page
    assert '<b class="mainnav__n" title="1 việc đang chờ">1</b>' in admin.get("/tong-quan").text                       # mọi trang đều nhắc

    assert say(admin, f"/nguoi/{person}", "chua", ve="hoi-tham").headers["location"] == "/hoi-tham?tb=da-hoi"           # chưa làm thì bảy ngày nữa hỏi lại
    assert "0 người tới lượt" in admin.get("/hoi-tham").text and stored(admin, person)["first_step"] == "smoking_status"
    days_ago(app, person, 8, "asked_at")
    assert "1 người tới lượt" in admin.get("/hoi-tham").text and "lần trước chưa làm" in admin.get("/hoi-tham").text


def test_a_finished_task_opens_the_next_one(admin, app):
    person, guest = person_of(save(admin)), TestClient(app)
    link = give_link(admin, person)
    choose(guest, link, "smoking_status")
    page = guest.get(link).text
    due = storage.local_text(storage.stamp(storage.now() + follow.ASK_AFTER), False)
    assert f"Nhân viên y tế sẽ hỏi thăm bạn về việc này, khoảng {due}." in page and "Tôi làm xong rồi" in page and "Tôi cần giúp" in page
    assert say(guest, link, "xong").headers["location"] == f"{link}#viec"
    page = guest.get(link).text
    tasks = re.search(r'<ul class="tasks">(.*?)</ul>', page, re.S).group(1)
    assert "Bạn đã làm được 1 việc." in page and tasks.count('class="is-done"') == 1 and tasks.rindex("<li") == tasks.index('<li class="is-done">')       # việc đã làm xuống cuối
    row = stored(admin, person)
    assert row["first_step"] == "" and list(json.loads(row["done_steps"])) == ["smoking_status"]
    assert "1 việc đã xong" in admin.get("/hoi-tham").text and "Bệnh nhân đã làm:</strong> Hút thuốc" in admin.get(f"/nguoi/{person}").text
    with app.state.db.connect() as conn:
        assert list(service.export_frame(conn, row["campaign_id"])["Việc bệnh nhân đã làm"]) == ["Hút thuốc"]

    again = csrf(guest)                                                                                                 # bấm nhầm thì chọn lại được
    guest.post(f"{link}/viec-dau-tien", data={"csrf": again, "viec": "smoking_status"})
    row = stored(admin, person)
    assert row["first_step"] == "smoking_status" and row["done_steps"] == "{}" and "Bắt đầu từ một điều." in guest.get(link).text


def test_whoever_needs_help_goes_first(admin, app):
    waiting, helped = person_of(save(admin)), person_of(save(admin, label="Cô Sáu", code="BN2", phone="0912 345 678"))
    for person in (waiting, helped):
        choose(admin, f"/nguoi/{person}/trang-benh-nhan", "smoking_status")
    days_ago(app, waiting, 30)
    link = give_link(admin, helped)
    guest = TestClient(app)
    assert say(guest, link, "can-giup").status_code == 303
    page = guest.get(link).text
    assert "Đã báo nhân viên y tế: bạn cần giúp việc này." in page and "Tôi cần giúp" not in page and "Tôi làm xong rồi" in page
    board = admin.get("/hoi-tham").text
    assert "<strong>2 người tới lượt</strong>" in board and board.index(f'"/nguoi/{helped}"') < board.index(f'"/nguoi/{waiting}"')
    assert 'href="tel:0912345678">Gọi 0912 345 678</a>' in board and board.count("Cần giúp</strong>") == 1
    assert "Bệnh nhân báo về việc đã chọn" in admin.get("/quan-tri/nhat-ky").text


def test_only_real_answers_are_kept(admin, app):
    person, guest = person_of(save(admin)), TestClient(app)
    link = give_link(admin, person)
    assert say(admin, f"/nguoi/{person}", "xong").status_code == 400                                                    # chưa chọn việc nào thì không có gì để hỏi
    choose(guest, link, "smoking_status")
    assert say(guest, link, "chua").status_code == 400 and say(guest, link, "<b>").status_code == 400                    # bệnh nhân chỉ có hai câu
    assert say(admin, f"/nguoi/{person}", "gi-do").status_code == 400
    assert guest.post(f"{link}/tra-loi", data={"csrf": "sai", "tra_loi": "xong"}).status_code == 400
    outside = guest.post(f"/nguoi/{person}/tra-loi", data={"csrf": csrf(guest), "tra_loi": "xong"}, follow_redirects=False)
    assert outside.headers["location"].startswith("/dang-nhap") and stored(admin, person)["asked"] == ""
    assert guest.get("/hoi-tham", follow_redirects=False).headers["location"].startswith("/dang-nhap")


def test_a_task_that_no_longer_fits_leaves_the_list(admin, app):
    """Sửa hồ sơ, người đó không còn hút thuốc: không ai phải hỏi chuyện bỏ thuốc nữa."""
    person = person_of(save(admin))
    choose(admin, f"/nguoi/{person}/trang-benh-nhan", "smoking_status")
    days_ago(app, person, 30)
    assert "1 người tới lượt" in admin.get("/hoi-tham").text
    admin.post(f"/nguoi/{person}/sua", data={**BINH, "csrf": csrf(admin), "co": ["diabetes"]})
    with app.state.db.connect() as conn:
        assert follow.waiting(conn, None) == 0 == follow.board(conn, None)["due_total"]


def test_a_task_dropped_by_a_new_version_does_not_break_the_list(admin, app):
    person = person_of(save(admin))
    choose(admin, f"/nguoi/{person}/trang-benh-nhan", "smoking_status")
    with app.state.db.connect() as conn:
        conn.execute("UPDATE people SET first_step = 'viec_cu' WHERE id = ?", (person,))
    assert admin.get("/hoi-tham").status_code == 200 and stored(admin, person)["first_step"] == ""


@pytest.mark.parametrize("header, value, number", [
    ("Số điện thoại", "0912 345 678", "0912345678"), ("SĐT", "912345678", "0912345678"), ("Điện thoại", "912345678.0", "0912345678"), ("Di động", "+84 912-345-678", "+84912345678"),
    ("Số điện thoại", "không có", ""), ("Phòng ban", "0912345678", ""), ("SĐT", "", "")])
def test_the_phone_number_is_read_from_the_file(header, value, number):
    assert follow.phone({"Mã": "NV1", header: value}) == number


def test_people_in_an_uploaded_list_can_be_called_too(admin, app):
    import pandas as pd

    rows = [{"Mã": f"NV{i}", "Họ tên": f"Người {i}", "Tuổi": 50 + i, "Giới tính": "Nam", "Tăng huyết áp": "Có", "SĐT": f"098765432{i}"} for i in range(3)]
    url = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(rows)), name="Đợt có số điện thoại").headers["location"].split("?")[0]
    person = int(re.search(r'/nguoi/(\d+)"[^>]*>Người 1<', admin.get(url).text).group(1))
    choose(admin, f"/nguoi/{person}/trang-benh-nhan", "hypertension")
    days_ago(app, person, 7.5)
    assert "Gọi 0987 654 321" in admin.get("/hoi-tham").text
    assert "<strong>1 người đã chọn một việc để bắt đầu</strong>, 0 người đã làm xong" in admin.get(url + "/phan-tich").text
    say(admin, f"/nguoi/{person}", "xong", ve="hoi-tham")
    assert "<strong>1 người đã chọn một việc để bắt đầu</strong>, 1 người đã làm xong" in admin.get(url + "/phan-tich").text
    with app.state.db.connect() as conn:                                    # thay tệp sẽ xoá mất việc họ đã làm, nên không cho thay
        assert "ghi nhận theo dõi cho 1 người" in service.replace_blocked_reason(conn, int(url.rsplit("/", 1)[1]))
