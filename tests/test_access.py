"""Một đợt khám chỉ mở cho người được giao, và hồ sơ hết hạn giữ thì có người nhắc xoá."""

from __future__ import annotations

import io
import re
from datetime import date, timedelta

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from test_web import ADMIN_NAME, ADMIN_PASSWORD, as_csv, csrf, person_ids, upload
from test_web_patient import BINH, admin, app, give_link, person_of, save, stored  # noqa: F401

from stroke_advisor.web import access, service
from stroke_advisor.web import db as storage

PASSWORD = "mat khau rieng 2026"
LIST = [{"Mã": f"NV{i}", "Họ tên": f"Trần Thị Mật {i}", "Tuổi": 41 + i, "Giới tính": "Nữ", "Đã từng đột quỵ": "Có" if i < 2 else "Không", "Hút thuốc": "Có"} for i in range(6)]


def staff(app, name: str) -> tuple[TestClient, int]:  # noqa: F811
    """Một nhân viên đã đăng nhập, và mã tài khoản của họ."""
    user_id, client = app.state.db.create_user(name, f"Nhân viên {name}", storage.ROLE_STAFF, PASSWORD, must_change=False), TestClient(app)
    client.post("/dang-nhap", data={"username": name, "password": PASSWORD, "csrf": csrf(client), "tiep": ""})
    return client, user_id


def only(admin: TestClient, url: str, *people: int, keep: str = "12"):  # noqa: F811
    """Quản trị giao đợt này cho đúng những người đó."""
    return admin.post(f"{url}/quyen", data={"csrf": csrf(admin), "ai": "chon", "nguoi": list(people), "giu": keep}, follow_redirects=False)


def new_list(client: TestClient, name: str = "Danh sách ban giám đốc", rows=LIST, **fields: str) -> str:
    response = upload(client, "/dot-kham/moi", as_csv(pd.DataFrame(rows)), name=name, **fields)
    assert response.status_code == 303, response.text[:400]
    return response.headers["location"].split("?")[0]


def excel(client: TestClient, url: str) -> str:
    """Mọi chữ trong tệp Excel kết quả của một đợt."""
    return " ".join(sheet.to_string() for sheet in pd.read_excel(io.BytesIO(client.get(f"{url}/tai-ve").content), sheet_name=None).values())


# --- Ai xem được --------------------------------------------------------------------------------------------------------------
def test_every_route_of_a_campaign_is_closed_to_those_not_chosen(admin, app):
    """Duyệt mọi đường dẫn có mã đợt hay mã người đang có trong ứng dụng, nên đường dẫn thêm sau này cũng được thử."""
    url = new_list(admin)
    campaign, person = int(url.rsplit("/", 1)[1]), int(person_ids(admin.get(url).text)[0])
    (inside, inside_id), (outside, outside_id) = staff(app, "duocgiao"), staff(app, "nguoingoai")
    assert outside.get(url).status_code == inside.get(url).status_code == 200                              # chưa giao riêng thì ai cũng mở được
    assert only(admin, url, inside_id).headers["location"] == f"{url}?tb=da-dat-quyen"
    keys = {client: {"Authorization": f"Bearer {app.state.db.create_api_key(user_id, 'thử')}"} for client, user_id in ((inside, inside_id), (outside, outside_id))}
    tried = 0
    for route in app.routes:
        path = getattr(route, "path", "")
        if "{campaign_id}" not in path and "{person_id}" not in path:
            continue
        here = path.format(campaign_id=campaign, person_id=person)
        for method in route.methods - {"HEAD"}:
            send = {"headers": keys[outside], "json": {"status": "da_moi"}} if path.startswith("/api/") else {} if method == "GET" else {"data": {"csrf": csrf(outside)}}
            answer = outside.request(method, here, follow_redirects=False, **send)
            assert answer.status_code == 404 and "Mật" not in answer.text and "giám đốc" not in answer.text, (method, path)
            tried += 1
            if method == "GET" and not any(path.endswith(end) for end in ("/xoa", "/quyen", "/het-han", "/sua")):              # người được giao vẫn làm việc như trước
                assert inside.get(here, headers=keys[inside], follow_redirects=False).status_code == 200, path
    assert tried >= 25
    for code in (campaign, f"{campaign}.0", f"+{campaign}", f"0{campaign}", f" {campaign}", f"{campaign}_0", chr(0x660 + campaign)):      # các cách viết khác của cùng một số
        assert outside.get(f"/dot-kham/{code}").status_code in (400, 404) and "Mật" not in outside.get(f"/dot-kham/{code}").text, code
        assert outside.get(f"/api/v1/campaigns/{code}/people", headers=keys[outside]).status_code in (404, 422), code
    assert "Chỉ 1 nhân viên và quản trị xem được." in admin.get(url).text and "Đổi người xem được" in admin.get("/quan-tri/nhat-ky").text


def test_pages_that_mix_campaigns_leave_the_hidden_one_out(admin, app):
    hidden, shown = new_list(admin), new_list(admin, "Khám toàn công ty", [{**row, "Họ tên": f"Lê Văn Mở {i}", "Đã từng đột quỵ": "Không"} for i, row in enumerate(LIST)])
    (outside, outside_id), one = staff(app, "nguoingoai"), int(person_ids(admin.get(hidden).text)[0])
    admin.post(f"/nguoi/{one}/viec-dau-tien", data={"csrf": csrf(admin), "viec": "smoking_status"})
    admin.post(f"/nguoi/{one}/tra-loi", data={"csrf": csrf(admin), "tra_loi": "can-giup"})
    admin.post(f"/nguoi/{one}/ho-so", data={"csrf": csrf(admin), "xin": "xoa"})
    key = {"Authorization": f"Bearer {app.state.db.create_api_key(outside_id, 'thử')}"}
    before = outside.get("/hoi-tham").text
    assert "Mật" in before and 'class="mainnav__n"' in before and "giám đốc" in excel(outside, shown)
    only(admin, hidden)                                                                                    # không chọn ai: chỉ quản trị
    assert "Chỉ quản trị xem được." in admin.get(hidden).text
    assert "giám đốc" not in excel(outside, shown) and "giám đốc" in excel(admin, shown)                     # trang Phân tích trong tệp Excel cũng so với đợt trước
    for path in ("/tong-quan", "/kham", "/hoi-tham", "/tieu-chi", shown, f"{shown}/phan-tich"):
        page = outside.get(path).text
        assert "Mật" not in page and "giám đốc" not in page and 'class="mainnav__n"' not in page, path
    assert [item["name"] for item in outside.get("/api/v1/campaigns", headers=key).json()["campaigns"]] == ["Khám toàn công ty"]
    assert "giám đốc" in admin.get(f"{shown}/phan-tich").text                                              # quản trị thì vẫn so được với đợt trước
    assert "6 người trong 1 danh sách." in admin.get("/tieu-chi").text and "6 người trong 1 danh sách." not in outside.get("/tieu-chi").text


def test_an_uploader_may_keep_a_list_to_themselves(admin, app):
    (mine, my_id), (other, other_id) = staff(app, "nguoitai"), staff(app, "dongnghiep")
    url = new_list(mine, chi_toi="1")
    assert mine.get(url).status_code == admin.get(url).status_code == 200 and other.get(url).status_code == 404
    again = upload(other, "/dot-kham/moi", as_csv(pd.DataFrame(LIST)), name="Của tôi")                      # không nhắc tới đợt mà họ không được biết
    assert again.status_code == 303 and "Tệp này đã được tải lên" in upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(LIST)), name="Lần ba").text
    page = admin.get(f"{url}/quyen").text
    assert re.search(rf'value="{my_id}" checked', page) and not re.search(rf'value="{other_id}" checked', page) and mine.get(f"{url}/quyen").status_code == 403
    only(admin, url, my_id, other_id)
    assert other.get(url).status_code == 200
    admin.post(f"{url}/quyen", data={"csrf": csrf(admin), "ai": "moi", "nguoi": [my_id], "giu": "24"})
    with app.state.db.connect() as conn:
        row = service.campaign(conn, int(url.rsplit("/", 1)[1]))
        assert (row["restricted"], row["keep_months"], access.staff_of(conn, row["id"])) == (0, 24, set())


def test_a_new_patient_never_lands_where_the_staff_cannot_follow(admin, app):
    first = person_of(save(admin))
    singles = f"/dot-kham/{stored(admin, first)['campaign_id']}"
    only(admin, singles)
    outside, _ = staff(app, "nguoingoai")
    second = person_of(save(outside))                                                                      # cùng mã BN-0142: không báo tên của người mà họ không được xem
    assert outside.get(f"/nguoi/{second}").status_code == 200 and outside.get(f"/nguoi/{first}").status_code == 404
    assert stored(admin, second)["campaign_id"] != stored(admin, first)["campaign_id"]
    third = person_of(save(outside, code="BN-0143", label="Người thứ ba"))
    assert stored(admin, third)["campaign_id"] == stored(admin, second)["campaign_id"]
    link = give_link(outside, second)
    only(admin, f"/dot-kham/{stored(admin, second)['campaign_id']}")
    assert TestClient(app).get(link).status_code == 200                                                     # bệnh nhân luôn mở được trang của chính họ


def test_cookies_ask_for_https_when_the_visit_is_https(app):
    for base, wanted in (("https://testserver", True), ("http://testserver", False)):
        client = TestClient(app, base_url=base)
        client.get("/dang-nhap")
        answer = client.post("/dang-nhap", data={"username": ADMIN_NAME, "password": ADMIN_PASSWORD, "csrf": client.cookies.get("sa_csrf"), "tiep": ""}, follow_redirects=False)
        cookies = answer.headers.get_list("set-cookie")
        assert answer.status_code == 303 and len(cookies) == 2 and all(("Secure" in cookie) is wanted for cookie in cookies), base


# --- Giữ tới khi nào ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("day, months, until", [(date(2026, 12, 27), 12, date(2027, 12, 27)), (date(2028, 2, 29), 12, date(2029, 2, 28)),
                                                (date(2026, 1, 31), 13, date(2027, 2, 28)), (date(2026, 12, 1), 120, date(2036, 12, 1))])
def test_months_are_counted_by_the_calendar(day, months, until):
    assert access.later(day, months) == until


def test_a_list_past_its_date_asks_to_be_deleted(admin, app):
    url, (nurse, _) = new_list(admin, "Khám năm ngoái"), staff(app, "ytec")
    today = storage.here().date()
    assert f"Giữ tới {access.later(today, 12):%d/%m/%Y}." in admin.get(url).text and "hết hạn" not in admin.get("/tong-quan").text
    with app.state.db.connect() as conn:
        conn.execute("UPDATE campaigns SET created_at = ?", (storage.stamp(storage.now() - timedelta(days=367)),))
    page = admin.get("/tong-quan").text
    assert "Đợt &#34;Khám năm ngoái&#34; đã hết hạn giữ hồ sơ từ" in page and f'href="{url}/xoa"' in page and f'href="{url}/quyen"' in page
    seen = nurse.get("/tong-quan").text
    assert "Hãy báo quản trị xoá." in seen and f"{url}/xoa" not in seen
    assert admin.get(url).status_code == 200                                                               # chỉ nhắc, không tự xoá
    admin.post(f"{url}/quyen", data={"csrf": csrf(admin), "ai": "moi", "giu": "24"})
    assert "hết hạn" not in admin.get("/tong-quan").text
    admin.post(f"{url}/quyen", data={"csrf": csrf(admin), "ai": "moi", "giu": ""})
    assert "Chưa đặt hạn giữ hồ sơ." in admin.get(url).text and "hết hạn" not in admin.get("/tong-quan").text


def test_patients_entered_one_by_one_expire_one_by_one(admin, app):
    old, busy, new = (person_of(save(admin, code=f"BN-{i}", label=name)) for i, name in enumerate(("Bà Cũ", "Ông Đang Đo", "Cô Mới")))
    singles, long_ago = f"/dot-kham/{stored(admin, old)['campaign_id']}", storage.stamp(storage.now() - timedelta(days=400))
    with app.state.db.connect() as conn:
        conn.execute("UPDATE people SET consent_at = ? WHERE id IN (?, ?)", (long_ago, old, busy))
        conn.execute("INSERT INTO readings (person_id, since, day, evening, sbp, dbp, at) VALUES (?, ?, '2026-12-20', 0, 130, 80, ?)", (busy, long_ago, storage.stamp()))
    assert "1 bệnh nhân nhập tay đã hết hạn giữ hồ sơ." in admin.get("/tong-quan").text and "Giữ mỗi người 1 năm từ lần ghi nhận cuối." in admin.get(singles).text
    page = admin.get(f"{singles}/het-han").text
    assert "Bà Cũ" in page and "Ông Đang Đo" not in page and "Cô Mới" not in page                         # ai còn đang đo huyết áp thì chưa xong việc
    everyone = {"csrf": csrf(admin), "nguoi": [old, busy, new]}
    assert admin.post(f"{singles}/het-han", data=everyone).status_code == 400 and stored(admin, old)["id"] == old
    admin.post(f"{singles}/het-han", data={**everyone, "dong_y": "1"})
    with app.state.db.connect() as conn:
        assert [row["name"] for row in conn.execute("SELECT name FROM people ORDER BY id")] == ["Ông Đang Đo", "Cô Mới"]
    assert "hết hạn giữ" in admin.get("/quan-tri/nhat-ky").text and "Không có hồ sơ nào hết hạn." in admin.get(f"{singles}/het-han").text


def test_a_note_keeps_a_patient_longer_and_they_see_the_date(admin, app):
    person = person_of(save(admin))
    with app.state.db.connect() as conn:
        conn.execute("UPDATE people SET consent_at = ?", (storage.stamp(storage.now() - timedelta(days=400)),))
    link, row = give_link(admin, person), stored(admin, person)
    assert "1 bệnh nhân nhập tay đã hết hạn" in admin.get("/tong-quan").text
    admin.post(f"/nguoi/{person}", data={"csrf": csrf(admin), "status": "da_moi", "note": "Hẹn khám lại"})
    assert "hết hạn" not in admin.get("/tong-quan").text
    assert f"nơi khám giữ tới {access.later(storage.here().date(), 12):%d/%m/%Y}." in TestClient(app).get(link).text
    admin.post(f"/dot-kham/{row['campaign_id']}/quyen", data={"csrf": csrf(admin), "ai": "moi", "giu": ""})
    assert "nơi khám giữ tới" not in TestClient(app).get(link).text


def test_a_campaign_from_an_older_version_is_open_and_has_no_date(admin, app, tmp_path):
    url = new_list(admin)
    with app.state.db.connect() as conn:
        for name in ("restricted", "keep_months"):
            conn.execute(f"ALTER TABLE campaigns DROP COLUMN {name}")
        conn.execute("DROP TABLE campaign_staff")
    app.state.db._prepare()                                                                                # như mở lại bằng phiên bản mới
    page = admin.get(url).text
    assert "Mọi nhân viên xem được. Chưa đặt hạn giữ hồ sơ." in page
    assert BINH["code"] not in page and staff(app, "ytec")[0].get(url).status_code == 200
