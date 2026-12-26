"""Luồng của một bệnh nhân: nhân viên nhập hồ sơ, lưu, mở trang riêng; bệnh nhân vào trang đó bằng đường dẫn, không cần tài
khoản, và thấy đúng bệnh của mình trên cơ thể 3D. Trang ấy mở cho người ngoài nên phải kín: không đoán được, có hạn, thu hồi được."""

from __future__ import annotations

import re
from datetime import timedelta

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from stroke_advisor import content, guidelines, mechanism  # noqa: E402
from stroke_advisor.schema import FEATURES  # noqa: E402
from stroke_advisor.web import db as storage  # noqa: E402
from stroke_advisor.web import service  # noqa: E402
from stroke_advisor.web.app import only_here, qr_code  # noqa: E402
from test_web import admin, app, create_staff, csrf, login, own_illnesses, person_ids  # noqa: E402, F401

BINH = {"label": "Nguyễn Văn Bình", "code": "BN-0142", "age": "58", "gender": "Male", "height": "165", "weight": "74",
        "co": ["hypertension", "diabetes", "smoking_status"], "nut": "1"}


def save(client: TestClient, **changes):
    return client.post("/cham-nhanh", data={"csrf": csrf(client), "action": "save", **BINH, **changes}, follow_redirects=False)


def person_of(response) -> int:
    assert response.status_code == 303, response.text[:400]
    return int(re.fullmatch(r"/nguoi/(\d+)\?tb=da-nhap", response.headers["location"]).group(1))


def give_link(client: TestClient, person: int) -> str:
    """Bấm "Lấy đường dẫn để gửi"; trả về phần đường dẫn sau tên máy chủ."""
    page = client.post(f"/nguoi/{person}/trang-rieng", data={"csrf": csrf(client), "viec": "gui"})
    assert page.status_code == 200, page.text[:400]
    return re.search(r'id="duong-dan">https?://[^/]+(/toi/[\w-]+)<', page.text).group(1)


def stored(client: TestClient, person: int) -> dict:
    with client.app.state.db.connect() as conn:
        return service.person(conn, person)


# --- Nhập và lưu -------------------------------------------------------------------------------------------------------------
def test_staff_enters_one_patient_and_sees_the_illnesses_on_the_body(admin):
    person = person_of(save(admin))
    item = stored(admin, person)
    assert (item["name"], item["code"]) == ("Nguyễn Văn Bình", "BN-0142") and item["profile"]["bmi"] == 27.2      # 74 / 1,65²
    assert item["profile"]["hypertension"] == 1 and item["profile"]["diabetes"] == "yes" and item["profile"]["smoking_status"] == "smokes"
    assert item["profile"]["kidney_disease"] == 0 and item["profile"]["high_cholesterol"] == "Unknown"           # không bấm: không, hoặc chưa rõ
    page = admin.get(f"/nguoi/{person}").text
    assert {"hypertension", "diabetes", "smoking", "age", "bleeding"} == set(own_illnesses(page))
    assert "thứ 1 trên 1" in page and "Nguyễn Văn Bình" in page and "Không khai nên được coi là" not in page
    assert "Nhập một bệnh nhân" in admin.get("/quan-tri/nhat-ky").text


def test_looking_first_and_saving_give_the_same_answer(admin):
    """Xem thử nói gì thì lưu xong cũng nói vậy: cùng một bộ ngưỡng, kể cả với người nằm giữa hai bộ ngưỡng của phần mềm."""
    said = set()
    for age, pressed in (("30", []), ("60", []), ("66", []), ("58", BINH["co"])):
        looked = admin.post("/cham-nhanh", data={"csrf": csrf(admin), "action": "score", **BINH, "age": age, "co": pressed}).text
        saved = admin.get(f"/nguoi/{person_of(save(admin, age=age, co=pressed, code='', label=f'Người {age}'))}").text
        invited = "<strong>Nên mời khám chuyên sâu</strong>" in looked
        assert invited == ("<strong>Được mời khám</strong>" in saved) and invited != ("Chưa cần ưu tiên khám chuyên sâu" in saved), age
        assert re.search(r'result-number">([^<]+)<', looked).group(1) == re.search(r'result-number">([^<]+)<', saved).group(1), age
        said.add(invited)
    assert said == {True, False}


def test_patients_entered_by_hand_share_one_ranked_list(admin):
    first, second = person_of(save(admin)), person_of(save(admin, label="Trần Thị Hoa", code="", age="40", gender="Female", co=[]))
    assert stored(admin, first)["campaign_id"] == stored(admin, second)["campaign_id"]
    page = admin.get(f"/dot-kham/{stored(admin, first)['campaign_id']}").text
    assert service.SINGLES_NAME in page and [int(pid) for pid in person_ids(page)] == [first, second]       # người có bệnh đứng trước
    assert "thứ 2 trên 2" in admin.get(f"/nguoi/{second}").text
    older = person_of(save(admin, label="Lê Văn Tám", code="", prior_stroke="1", co=[]))                     # đã từng đột quỵ: lên đầu
    assert "thứ 1 trên 3" in admin.get(f"/nguoi/{older}").text and "Đã từng đột quỵ" in admin.get(f"/nguoi/{older}").text


@pytest.mark.parametrize("changes, words", [
    ({"label": "", "code": ""}, "Hãy ghi tên hoặc mã"), ({"age": ""}, "Tuổi"), ({"gender": ""}, "Giới tính"),
    ({"height": "1.65"}, "xem lại chiều cao"), ({"weight": "bảy mươi"}, "phải là số"), ({"weight": ""}, "phải là số")])
def test_a_wrong_entry_is_explained_and_nothing_typed_is_lost(admin, changes, words):
    response = save(admin, **changes)
    assert response.status_code == 400 and words in response.text and "notice--error" in response.text
    assert set(re.findall(r'name="co" value="(\w+)" checked', response.text)) == set(BINH["co"])           # các nút đã bấm vẫn còn bấm
    with admin.app.state.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM people").fetchone()[0] == 0


def test_buttons_and_details_never_contradict_each_other(admin):
    """Nút đang bấm luôn thắng; không bấm thì mức do ô chi tiết quyết định, và ô đó không có lựa chọn "Có"."""
    page = admin.get("/cham-nhanh").text
    for name, (_, present, _) in content.CHIPS.items():
        choices = re.search(rf'<select id="f-{name}".*?</select>', page, re.S)
        assert (choices is not None) == (name in service.GRADED_CHIPS) == (len(FEATURES[name].options) > 2), name
        assert choices is None or f'value="{present}"' not in choices.group(0), name
    former = stored(admin, person_of(save(admin, co=["hypertension"], smoking_status="formerly smoked", diabetes="prediabetes")))
    assert former["profile"]["smoking_status"] == "formerly smoked" and former["profile"]["diabetes"] == "prediabetes"
    pressed = stored(admin, person_of(save(admin, label="Người khác", code="", smoking_status="never smoked")))
    assert pressed["profile"]["smoking_status"] == "smokes"


# --- Sửa và xoá --------------------------------------------------------------------------------------------------------------------
def test_correcting_an_entry_changes_the_page_the_patient_already_has(admin, app):
    person, guest = person_of(save(admin)), TestClient(app)
    link = give_link(admin, person)
    admin.post(f"/nguoi/{person}", data={"csrf": csrf(admin), "status": "da_moi", "follow_note": "Hẹn thứ Hai"})
    form = admin.get(f"/nguoi/{person}/sua").text
    for shown in ('value="Nguyễn Văn Bình"', 'value="BN-0142"', 'value="58"', 'value="165"', 'value="74"'):      # biểu mẫu mang đủ những gì đã nhập
        assert shown in form, shown
    assert set(re.findall(r'name="co" value="(\w+)" checked', form)) == set(BINH["co"])

    changed = {**BINH, "csrf": csrf(admin), "weight": "60", "co": ["kidney_disease"]}
    answer = admin.post(f"/nguoi/{person}/sua", data=changed, follow_redirects=False)
    assert answer.status_code == 303 and answer.headers["location"] == f"/nguoi/{person}?tb=da-sua"
    item = stored(admin, person)
    assert item["profile"]["bmi"] == 22.0 and item["profile"]["kidney_disease"] == 1 and item["profile"]["hypertension"] == 0
    assert item["status"] == "da_moi" and item["follow_note"] == "Hẹn thứ Hai"                                   # ghi nhận theo dõi còn nguyên
    assert set(own_illnesses(guest.get(link).text)) == {"kidney_disease", "age"}                                      # trang đã gửi đổi theo
    assert own_illnesses(guest.get(link).text) == own_illnesses(admin.get(f"/nguoi/{person}").text)

    wrong = admin.post(f"/nguoi/{person}/sua", data={**changed, "age": "580"})
    assert wrong.status_code == 400 and "notice--error" in wrong.text and stored(admin, person)["profile"]["age"] == 58
    assert "Sửa hồ sơ bệnh nhân" in admin.get("/quan-tri/nhat-ky").text


def test_the_same_patient_is_not_entered_twice(admin):
    first = person_of(save(admin))
    again = save(admin, label="Nguyễn Văn Bình", code="bn-0142", age="59")                                       # lần khám sau, cùng mã
    assert again.status_code == 400 and f'href="/nguoi/{first}/sua"' in again.text and "đang là của Nguyễn Văn Bình" in again.text
    other = person_of(save(admin, label="Trần Thị Hoa", code="BN-0200"))
    clash = admin.post(f"/nguoi/{other}/sua", data={**BINH, "csrf": csrf(admin), "label": "Trần Thị Hoa"})        # sửa thành mã của người khác
    assert clash.status_code == 400 and stored(admin, other)["code"] == "BN-0200"
    kept = admin.post(f"/nguoi/{first}/sua", data={**BINH, "csrf": csrf(admin), "age": "59"}, follow_redirects=False)          # giữ mã của mình thì được
    assert kept.status_code == 303 and stored(admin, first)["profile"]["age"] == 59
    person_of(save(admin, label="Không có mã", code="")), person_of(save(admin, label="Cũng không có mã", code=""))


def test_people_from_a_file_are_corrected_in_the_file(admin):
    from test_web import import_demo

    url = import_demo(admin)
    person = person_ids(admin.get(url).text)[0]
    assert admin.get(f"/nguoi/{person}/sua").status_code == 400 and f"/nguoi/{person}/sua" not in admin.get(f"/nguoi/{person}").text
    assert admin.post(f"/nguoi/{person}/xoa", data={"csrf": csrf(admin), "dong_y": "1"}).status_code == 400
    single = person_of(save(admin))                                              # ngược lại, danh sách nhập tay không có tệp để thay
    campaign = stored(admin, single)["campaign_id"]
    assert "thay-tep" not in admin.get(f"/dot-kham/{campaign}").text
    assert "không có tệp để thay" in admin.get(f"/dot-kham/{campaign}/thay-tep").text


def test_removing_a_patient_closes_their_page(admin, app):
    from test_web import create_staff, login

    first, second = person_of(save(admin)), person_of(save(admin, label="Trần Thị Hoa", code=""))
    guest, link, campaign = TestClient(app), give_link(admin, first), stored(admin, first)["campaign_id"]
    staff = TestClient(app)
    login(staff, "ytecongty", create_staff(admin))
    assert staff.post(f"/nguoi/{first}/xoa", data={"csrf": csrf(staff), "dong_y": "1"}, follow_redirects=False).status_code in (303, 403)
    assert admin.post(f"/nguoi/{first}/xoa", data={"csrf": csrf(admin)}).status_code == 400                   # chưa đánh dấu ô xác nhận
    assert guest.get(link).status_code == 200
    gone = admin.post(f"/nguoi/{first}/xoa", data={"csrf": csrf(admin), "dong_y": "1"}, follow_redirects=False)
    assert gone.status_code == 303 and guest.get(link).status_code == 404 and admin.get(f"/nguoi/{first}").status_code == 404
    assert "thứ 1 trên 1" in admin.get(f"/nguoi/{second}").text
    admin.post(f"/nguoi/{second}/xoa", data={"csrf": csrf(admin), "dong_y": "1"})
    assert admin.get(f"/dot-kham/{campaign}").status_code == 404 and admin.get("/tong-quan").status_code == 200  # không để lại một đợt trống


# --- Trang riêng của bệnh nhân --------------------------------------------------------------------------------------------------
def test_patient_opens_their_own_page_without_an_account(admin, app):
    person = person_of(save(admin))
    guest = TestClient(app)
    page = guest.get(give_link(admin, person))
    assert page.status_code == 200
    html = page.text
    assert "Nguyễn Văn Bình, nam, 58 tuổi" in html and "4 điều làm bạn dễ bị đột quỵ" in html
    assert own_illnesses(html) == own_illnesses(admin.get(f"/nguoi/{person}").text)
    for words in ("Bắt đầu từ một điều.", "Gọi 1800 6606", "Đo huyết áp 7 ngày liền", "Méo miệng", "Yếu tay chân", "Nói khó", 'href="tel:115"', "không phải chẩn đoán",
                  "không phải ảnh chụp cơ thể bạn", "Nguồn y khoa"):
        assert words in html, words
    assert all(url in html for _, _, url in mechanism.SOURCES.values())                                     # mỗi cơ chế có nguồn y khoa
    assert stored(admin, person)["risk_text"] not in html and "class=\"mainnav\"" not in html               # không nêu con số, không có lối vào ứng dụng
    assert re.findall(r"<script\b(?![^>]*\b(?:src=|application/json))[^>]*>", html) == []
    assert page.headers["referrer-policy"] == "no-referrer" and "noindex" in page.headers["x-robots-tag"]
    assert "no-store" in page.headers["cache-control"]
    log_page = admin.get("/quan-tri/nhat-ky").text
    assert "Bệnh nhân mở trang của mình" in log_page and "Mở trang riêng cho bệnh nhân" in log_page
    assert "đã xem 1 lần" in admin.get(f"/nguoi/{person}").text


# --- Chọn một việc để bắt đầu -----------------------------------------------------------------------------------------------------
def choose(client: TestClient, page: str, name: str):
    """Bấm một nút "Chọn việc này" trên trang đang mở: gửi đúng biểu mẫu của trang đó."""
    html = client.get(page).text
    where, token = re.search(r'<form method="post" action="([^"]+/viec-dau-tien)"><input type="hidden" name="csrf" value="([^"]+)"', html).groups()
    assert f'name="viec" value="{name}"' in html, name
    return client.post(where, data={"csrf": token, "viec": name}, follow_redirects=False)


def test_every_task_starts_with_one_small_step():
    """Có việc nên làm thì phải có việc đầu tiên: một câu làm được trong tuần, có nguồn, không nêu liều và không bảo đổi thuốc."""
    worst = {"atrial_fibrillation": 1, "hypertension": 1, "heart_attack": 1, "coronary_disease": 1, "diabetes": "yes", "high_cholesterol": "yes", "kidney_disease": 1, "copd": 1, "depression": 1,
             "smoking_status": "smokes", "heavy_drinking": "yes", "physical_activity": "no", "bmi": 34.0, "pm25": 40.0}
    found = guidelines.first_steps(worst)
    assert [name for name, _, _ in found] == [name for name, _, _ in guidelines.action_items(worst)]
    assert {name for name, _, _ in found} | {"coronary_disease"} == set(guidelines.FIRST_STEPS)              # nhồi máu cơ tim đã gồm bệnh mạch vành
    for name, step in guidelines.FIRST_STEPS.items():
        assert len(step.do.split()) <= 32 and len(step.careful.split()) <= 20 and step.source and step.url.startswith("https://"), name
        assert not re.search(r"\d\s*mg\b|tăng liều|giảm liều|ngưng thuốc|bỏ thuốc huyết áp", step.do), name
    assert "gọi 115" in guidelines.FIRST_STEPS["hypertension"].careful and "gọi 115" in guidelines.FIRST_STEPS["depression"].careful


def test_the_patient_picks_one_thing_and_staff_see_it(admin, app):
    person, guest = person_of(save(admin)), TestClient(app)
    link = give_link(admin, person)
    assert "Bệnh nhân chọn làm trước" not in admin.get(f"/nguoi/{person}").text
    done = choose(guest, link, "smoking_status")
    assert done.status_code == 303 and done.headers["location"] == f"{link}#viec"
    page = guest.get(link).text
    tasks = re.search(r'<ul class="tasks">(.*?)</ul>', page, re.S).group(1)
    assert tasks.startswith('<li class="is-mine"><b>Đang hút thuốc</b>') and tasks.count("is-mine") == tasks.count('aria-pressed="true"') == 1       # việc đã chọn lên đầu
    assert "Nhân viên y tế sẽ hỏi thăm bạn về việc này" in tasks
    for staff_page in (f"/nguoi/{person}", f"/kham/{person}"):
        assert "Bệnh nhân chọn làm trước: Đang hút thuốc" in admin.get(staff_page).text, staff_page
    assert "Bệnh nhân chọn việc làm trước" in admin.get("/quan-tri/nhat-ky").text and stored(admin, person)["first_step_at"]
    campaign = stored(admin, person)["campaign_id"]
    with app.state.db.connect() as conn:
        assert list(service.export_frame(conn, campaign)["Bệnh nhân chọn làm trước"]) == ["Đang hút thuốc"]
        assert conn.execute("SELECT opens FROM patient_links WHERE revoked_at IS NULL").fetchone()["opens"] == 2                                    # bấm chọn không tính là một lần mở

    assert choose(guest, link, "").status_code == 303 and stored(admin, person)["first_step"] == ""                                                   # bấm lại nút đó là bỏ chọn
    assert choose(admin, f"/nguoi/{person}/trang-benh-nhan", "hypertension").headers["location"] == f"/nguoi/{person}/trang-benh-nhan#viec"           # chọn ngay trên màn hình của nhân viên
    assert "Bệnh nhân chọn làm trước: Tăng huyết áp" in admin.get(f"/nguoi/{person}").text
    admin.post(f"/nguoi/{person}/sua", data={**BINH, "csrf": csrf(admin), "co": ["diabetes"]})                                                        # hồ sơ sửa lại không còn bệnh đó
    assert "Bệnh nhân chọn làm trước" not in admin.get(f"/nguoi/{person}").text


def test_a_choice_must_come_from_the_patients_own_page(admin, app):
    person, guest = person_of(save(admin)), TestClient(app)
    link = give_link(admin, person)
    token = csrf(guest)
    assert guest.post(f"{link}/viec-dau-tien", data={"csrf": "sai", "viec": "smoking_status"}).status_code == 400
    for wrong in ("copd", "khong_co", "<script>"):                                                                 # việc không nằm trên trang của người này
        assert guest.post(f"{link}/viec-dau-tien", data={"csrf": token, "viec": wrong}).status_code == 400, wrong
    assert guest.post("/toi/khong-dung/viec-dau-tien", data={"csrf": token, "viec": "smoking_status"}).status_code == 404
    outside = guest.post(f"/nguoi/{person}/viec-dau-tien", data={"csrf": token, "viec": "smoking_status"}, follow_redirects=False)
    assert outside.status_code == 303 and outside.headers["location"].startswith("/dang-nhap")
    admin.post(f"/nguoi/{person}/trang-rieng", data={"csrf": csrf(admin), "viec": "dong"})                         # trang đã đóng thì không ghi được nữa
    assert guest.post(f"{link}/viec-dau-tien", data={"csrf": token, "viec": "smoking_status"}).status_code == 404
    assert stored(admin, person)["first_step"] == ""


def test_a_choice_keeps_the_file_from_being_replaced(admin):
    """Thay tệp xoá mọi ghi nhận của đợt khám, nên lựa chọn của bệnh nhân cũng phải chặn được việc đó."""
    from test_web import import_demo

    url = import_demo(admin)
    campaign, person = int(url.rsplit("/", 1)[1]), int(person_ids(admin.get(url).text)[0])
    with admin.app.state.db.connect() as conn:
        assert service.replace_blocked_reason(conn, campaign) == ""
        first = guidelines.first_steps(service.profile_for_model(service.person(conn, person)["profile"]))[0][0]
    admin.app.state.db.choose_first_step(person, first)
    with admin.app.state.db.connect() as conn:
        assert "cho 1 người" in service.replace_blocked_reason(conn, campaign)


def test_staff_are_told_until_a_doctor_has_read_the_words(admin, monkeypatch):
    person = person_of(save(admin))
    given = admin.post(f"/nguoi/{person}/trang-rieng", data={"csrf": csrf(admin), "viec": "gui"}).text
    assert mechanism.REVIEWS == () and "chưa có bác sĩ duyệt" in given and 'href="/#duyet"' in given
    assert "đọc duyệt" not in admin.get(f"/nguoi/{person}/trang-benh-nhan").text
    monkeypatch.setattr(mechanism, "REVIEWS", (mechanism.Review("BS. Trần Thị Mai", "Thần kinh, Bệnh viện A", "3/1/2027", "2.5.0"),))
    assert mechanism.reviewed_text() == "Chữ và hình của trang này đã được BS. Trần Thị Mai (Thần kinh, Bệnh viện A, 3/1/2027) đọc duyệt."


def test_a_healthy_patient_is_not_given_illnesses(admin, app):
    person = person_of(save(admin, label="Phạm Thu An", age="35", gender="Female", height="160", weight="52", co=[]))
    html = TestClient(app).get(give_link(admin, person)).text
    assert own_illnesses(html) == [] and "Chưa thấy điều gì làm bạn dễ bị đột quỵ." in html


def test_the_link_is_secret_expires_and_can_be_closed(admin, app):
    person, guest = person_of(save(admin)), TestClient(app)
    first = give_link(admin, person)
    token = first.rsplit("/", 1)[1]
    assert len(token) >= 40
    with app.state.db.connect() as conn:                                              # cơ sở dữ liệu chỉ giữ mã băm
        assert token not in "\n".join(conn.iterdump())
    assert token not in admin.get(f"/nguoi/{person}").text                             # chỉ hiện đúng một lần

    second = give_link(admin, person)                                                  # đường dẫn mới đóng đường dẫn cũ
    assert guest.get(first).status_code == 404 and guest.get(second).status_code == 200
    preview = admin.get(f"/nguoi/{person}/trang-benh-nhan")                            # mở tại chỗ thì không đụng tới đường dẫn đã gửi
    assert preview.status_code == 200 and "Về hồ sơ làm việc" in preview.text and guest.get(second).status_code == 200

    closed = admin.post(f"/nguoi/{person}/trang-rieng", data={"csrf": csrf(admin), "viec": "dong"}, follow_redirects=False)
    assert closed.status_code == 303 and "Trang này đã đóng" in guest.get(second).text

    third = give_link(admin, person)
    with app.state.db.connect() as conn:
        conn.execute("UPDATE patient_links SET expires_at = ? WHERE revoked_at IS NULL", (storage.stamp(storage.now() - timedelta(minutes=1)),))
    assert guest.get(third).status_code == 404

    fourth = give_link(admin, person)                                                  # xoá đợt khám thì trang cũng mất
    campaign = stored(admin, person)["campaign_id"]
    with app.state.db.connect() as conn:
        name = conn.execute("SELECT name FROM campaigns WHERE id = ?", (campaign,)).fetchone()["name"]
    admin.post(f"/dot-kham/{campaign}/xoa", data={"csrf": csrf(admin), "xac_nhan": name})
    with app.state.db.connect() as conn:
        conn.execute("DELETE FROM campaigns WHERE id = ?", (campaign,))
        assert conn.execute("SELECT COUNT(*) FROM patient_links").fetchone()[0] == 0
    assert guest.get(fourth).status_code == 404


def test_guessing_links_is_slowed_down(admin, app):
    guest = TestClient(app)
    answers = [guest.get(f"/toi/khong-dung-{index}").status_code for index in range(60)]
    assert answers[0] == 404 and answers[-1] == 429
    assert TestClient(app).get("/dang-nhap").status_code == 200                        # không chặn lây việc đăng nhập


def test_only_staff_can_open_a_page_for_a_patient(admin, app):
    person, guest = person_of(save(admin)), TestClient(app)
    asked = guest.post(f"/nguoi/{person}/trang-rieng", data={"csrf": csrf(guest), "viec": "gui"}, follow_redirects=False)
    assert asked.status_code == 303 and asked.headers["location"].startswith("/dang-nhap")
    assert guest.get(f"/nguoi/{person}/trang-benh-nhan", follow_redirects=False).status_code == 303
    assert admin.post(f"/nguoi/{person}/trang-rieng", data={"csrf": "sai", "viec": "gui"}).status_code == 400
    with app.state.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM patient_links").fetchone()[0] == 0


def test_staff_are_told_when_a_phone_cannot_reach_the_link(admin, app):
    """Chạy riêng trên một máy thì đường dẫn không gửi đi được, và trang nói thẳng điều đó; vào bằng địa chỉ mạng thì có mã QR."""
    pytest.importorskip("segno")
    person = person_of(save(admin))
    here = admin.post(f"/nguoi/{person}/trang-rieng", data={"csrf": csrf(admin), "viec": "gui"}).text
    assert "chỉ mở được trên máy đang chạy ứng dụng" in here and "handout__qr" not in here
    network = TestClient(app, base_url="http://192.168.1.10:8000", cookies=dict(admin.cookies))
    page = network.post(f"/nguoi/{person}/trang-rieng", data={"csrf": csrf(admin), "viec": "gui"}).text
    assert 'id="duong-dan">http://192.168.1.10:8000/toi/' in page and "handout__qr" in page and "chỉ mở được trên máy" not in page


def test_network_address_is_a_plain_address_or_nothing():
    from stroke_advisor.web.__main__ import network_address

    assert re.fullmatch(r"(\d{1,3}(\.\d{1,3}){3})?", network_address())


def test_qr_code_only_when_a_phone_could_reach_the_address():
    pytest.importorskip("segno")
    for local in ("http://localhost:8000/toi/abc", "http://127.0.0.1:8000/toi/abc"):
        assert only_here(local) and qr_code(local) == ""                               # điện thoại quét sẽ không tới được máy này
    image = qr_code("https://kham.congty.vn/toi/" + "a" * 43)
    assert image.startswith("<svg") and "<script" not in image
    head = image[:image.index(">")]                                                    # co giãn được: có viewBox vuông, không có cỡ cố định
    assert re.search(r'viewBox="0 0 (\d+) \1"', head) and "width" not in head and "height" not in head
