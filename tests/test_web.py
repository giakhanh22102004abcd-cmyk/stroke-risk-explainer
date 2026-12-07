"""Web cho doanh nghiệp: đăng nhập, đợt khám, xuất tệp, quản trị, nhật ký và API.

Mỗi bài dùng một cơ sở dữ liệu tạm và Prediction Engine nhỏ của conftest, không đụng tới instance/ hay models/.
"""

from __future__ import annotations

import io
import re

import pandas as pd
import pytest

pytest.importorskip("fastapi")       # phần web là gói cài thêm: pip install -e ".[web]"
pytest.importorskip("multipart")

from fastapi.testclient import TestClient  # noqa: E402

from stroke_advisor import batch  # noqa: E402
from stroke_advisor.web import db as storage  # noqa: E402
from stroke_advisor.web.app import Settings, create_app  # noqa: E402

ADMIN_NAME, ADMIN_PASSWORD = "quantri", "Thu-nghiem-quan-tri-2026"
PROFILE = {"gender": "Male", "age": 70, "hypertension": 1, "heart_disease": 0, "ever_married": "Yes",
           "work_type": "Private", "Residence_type": "Urban", "avg_glucose_level": 180.0, "bmi": 29.5,
           "smoking_status": "smokes"}


@pytest.fixture()
def app(tmp_path, engine):
    application = create_app(Settings(database=tmp_path / "web.db", webfonts=False), engine=engine)
    application.state.db.create_user(ADMIN_NAME, "Quản trị thử", storage.ROLE_ADMIN, ADMIN_PASSWORD, must_change=False)
    return application


def csrf(client: TestClient) -> str:
    if not client.cookies.get("sa_csrf"):
        client.get("/dang-nhap")
    return client.cookies.get("sa_csrf")


def login(client: TestClient, username: str, password: str):
    return client.post("/dang-nhap", data={"username": username, "password": password, "csrf": csrf(client), "tiep": ""},
                       follow_redirects=False)


@pytest.fixture()
def admin(app) -> TestClient:
    client = TestClient(app)
    response = login(client, ADMIN_NAME, ADMIN_PASSWORD)
    assert response.status_code == 303 and response.headers["location"] == "/tong-quan"
    return client


def import_demo(client: TestClient, name: str = "Khám thử tháng 12") -> str:
    response = client.post("/dot-kham/moi", data={"csrf": csrf(client), "demo": "1", "name": name}, follow_redirects=False)
    assert response.status_code == 303, response.text[:500]
    return response.headers["location"]


def person_ids(html: str) -> list[str]:
    return re.findall(r'name="ids" value="(\d+)"', html)


def create_staff(admin: TestClient, username: str = "ytecongty") -> str:
    response = admin.post("/quan-tri/nguoi-dung", data={"csrf": csrf(admin), "username": username,
                                                         "full_name": "Y tế công ty", "role": storage.ROLE_STAFF})
    assert response.status_code == 200
    return re.search(r'id="temp-password">([^<]+)<', response.text).group(1)


# --- Trang giới thiệu và bảo mật chung ------------------------------------------------------------------
def test_landing_page_is_public_and_has_no_inline_script(app):
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert "Sàng lọc nguy cơ đột quỵ cho doanh nghiệp" in response.text
    assert "script-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["x-frame-options"] == "DENY"
    inline = [tag for tag in re.findall(r"<script\b[^>]*>", response.text)
              if "src=" not in tag and "application/json" not in tag]
    assert inline == []


def test_pages_and_api_need_login(app):
    client = TestClient(app)
    response = client.get("/tong-quan", follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"].startswith("/dang-nhap?tiep=")
    response = client.get("/api/v1/campaigns")
    assert response.status_code == 401 and "Bearer" in response.json()["detail"]


def test_login_rejects_bad_csrf_and_throttles_guessing(app):
    client = TestClient(app)
    response = client.post("/dang-nhap", data={"username": ADMIN_NAME, "password": ADMIN_PASSWORD, "csrf": "sai"})
    assert response.status_code == 400
    for _ in range(5):
        assert login(client, ADMIN_NAME, "mat-khau-sai").status_code == 401
    blocked = login(client, ADMIN_NAME, ADMIN_PASSWORD)          # đúng mật khẩu vẫn bị chặn trong 5 phút
    assert blocked.status_code == 429 and "quá nhiều lần" in blocked.text


def test_new_staff_must_change_temporary_password(admin, app):
    temporary = create_staff(admin)
    staff = TestClient(app)
    response = login(staff, "ytecongty", temporary)
    assert response.headers["location"] == "/tai-khoan?tb=doi-mat-khau"
    assert staff.get("/tong-quan", follow_redirects=False).headers["location"] == "/tai-khoan?tb=doi-mat-khau"
    weak = staff.post("/tai-khoan/mat-khau", data={"csrf": csrf(staff), "current": temporary, "new": "123", "again": "123"})
    assert weak.status_code == 400
    new = "Mat-khau-moi-cua-y-te-2026"
    changed = staff.post("/tai-khoan/mat-khau", data={"csrf": csrf(staff), "current": temporary, "new": new, "again": new},
                         follow_redirects=False)
    assert changed.status_code == 303 and changed.headers["location"].startswith("/tong-quan")
    assert staff.get("/tong-quan").status_code == 200
    assert staff.get("/quan-tri/nguoi-dung").status_code == 403      # nhân viên không vào trang quản trị
    assert staff.get("/quan-tri/nhat-ky").status_code == 403


# --- Đợt khám ---------------------------------------------------------------------------------------------
def test_demo_campaign_filters_status_and_person(admin):
    url = import_demo(admin)
    page = admin.get(url)
    assert page.status_code == 200 and "Khám thử tháng 12" in page.text
    ids = person_ids(page.text)
    assert len(ids) >= 2
    assert admin.get(url + "?nhom=flagged&trang_thai=chua_lien_he&q=thu").status_code == 200

    response = admin.post(url + "/trang-thai", data={"csrf": csrf(admin), "ids": ids[:2], "status": "da_moi",
                                                     "tiep": url + "?nhom=flagged"}, follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"].startswith(url + "?nhom=flagged")
    invited = admin.get(url + "?trang_thai=da_moi")
    assert set(ids[:2]) <= set(person_ids(invited.text))
    assert admin.post(url + "/trang-thai", data={"csrf": csrf(admin), "ids": ids[:1], "status": "khong-co"}).status_code == 400

    person = admin.get(f"/nguoi/{ids[0]}")
    assert person.status_code == 200 and "%" in person.text
    saved = admin.post(f"/nguoi/{ids[0]}", data={"csrf": csrf(admin), "status": "da_kham", "follow_note": "Hẹn khám 12/1"},
                       follow_redirects=True)
    assert saved.status_code == 200 and "Hẹn khám 12/1" in saved.text
    report = admin.get(f"/nguoi/{ids[0]}/bao-cao")
    assert report.status_code == 200 and "không phải chẩn đoán" in report.text


def test_exports_are_excel_and_csv_with_bom(admin):
    openpyxl = pytest.importorskip("openpyxl")
    url = import_demo(admin)
    xlsx = admin.get(url + "/tai-ve?dinh_dang=xlsx&pham_vi=moi-kham")
    assert xlsx.status_code == 200 and xlsx.headers["content-disposition"].endswith('moi-kham.xlsx"')
    workbook = openpyxl.load_workbook(io.BytesIO(xlsx.content))
    assert workbook.active.max_row >= 2
    csv = admin.get(url + "/tai-ve?dinh_dang=csv")
    assert csv.status_code == 200 and csv.content.startswith(b"\xef\xbb\xbf")    # Excel mở đúng tiếng Việt
    assert csv.content.decode("utf-8-sig").count("\n") >= 51                     # tiêu đề + 50 hồ sơ mẫu
    table = pd.read_csv(io.BytesIO(csv.content), encoding="utf-8-sig")         # phần mềm khác đọc ra số
    bmi = next(column for column in table.columns if column.endswith("(kg/m²)"))
    for column in ("Thứ tự ưu tiên", "Tuổi", "Đường huyết trung bình (mg/dL)", bmi, "Nguy cơ (%)"):
        assert pd.api.types.is_numeric_dtype(table[column]), column


def test_upload_csv_and_reject_a_wrong_file(admin):
    frame = batch.template_frame()
    data = frame.to_csv(index=False).encode("utf-8-sig")
    response = admin.post("/dot-kham/moi", data={"csrf": csrf(admin), "name": "Đợt tải tệp"},
                          files={"file": ("danh-sach.csv", data, "text/csv")}, follow_redirects=False)
    assert response.status_code == 303
    page = admin.get(response.headers["location"])
    assert len(person_ids(page.text)) == len(frame)

    wrong = admin.post("/dot-kham/moi", data={"csrf": csrf(admin), "name": "Tệp sai"},
                       files={"file": ("sai.csv", b"a,b\n1,2\n", "text/csv")})
    assert wrong.status_code == 400 and "notice--error" in wrong.text
    assert admin.get("/tep-mau.csv").content.startswith(b"\xef\xbb\xbf")


def test_quick_score_accepts_mmol_and_comma(admin):
    form = {name: str(value) for name, value in PROFILE.items() if value is not None}
    form.update(csrf=csrf(admin), avg_glucose_level="7,2", glucose_unit="mmol", bmi="27,5", action="score")
    response = admin.post("/cham-nhanh", data=form)
    assert response.status_code == 200 and "%" in response.text
    assert "Nên xử lý theo khuyến cáo" in response.text and "Bỏ thuốc lá" in response.text
    no_bmi = admin.post("/cham-nhanh", data={**form, "bmi": ""})
    assert no_bmi.status_code == 400 and "Hãy nhập BMI" in no_bmi.text
    form["age"] = "300"
    assert admin.post("/cham-nhanh", data=form).status_code == 400


def test_missing_bmi_waits_and_every_person_gets_guideline_advice(admin):
    frame = batch.template_frame().head(2)
    frame.loc[:, ["gender", "age", "hypertension", "smoking_status", "bmi"]] = [["Male", 45, 1, "smokes", 24.0]] * 2
    frame["bmi"] = frame["bmi"].astype(object)
    frame.loc[1, "bmi"] = None
    created = upload(admin, "/dot-kham/moi", frame.to_csv(index=False).encode("utf-8-sig"), name="Đợt thiếu BMI")
    url = created.headers["location"]
    page = admin.get(url).text
    assert "1 dòng không chấm được" in page
    ids = person_ids(page)
    assert len(ids) == 1                                                # người thiếu BMI không được xếp hạng
    person = admin.get(f"/nguoi/{ids[0]}").text
    assert "Nên xử lý theo khuyến cáo" in person and "Tăng huyết áp:" in person and "Đang hút thuốc:" in person
    assert "khám định kỳ như cũ" not in person
    assert "Thiếu BMI" in admin.get(url + "?nhom=errors").text
    table = pd.read_csv(io.BytesIO(admin.get(url + "/tai-ve?dinh_dang=csv").content), encoding="utf-8-sig")
    assert table.loc[0, "Nên xử lý theo khuyến cáo"] == "Tăng huyết áp; Đang hút thuốc"


def test_landing_states_effect_in_plain_words(app, engine, monkeypatch):
    meta = {"model_label": "LightGBM (test)", "n_test": 1000,
            "test_at_screening": {"tp": 40, "fp": 240, "fn": 10, "flagged_share": 0.28},
            "test_by_age": {"cut": 60, "threshold": 0.05, "groups": [
                {"group": "under", "n": 700, "strokes": 12, "caught": 2, "flagged_share": 0.1},
                {"group": "over", "n": 300, "strokes": 38, "caught": 38, "flagged_share": 0.76}]}}
    monkeypatch.setattr(engine, "metadata", meta)
    page = TestClient(app).get("/").text
    assert "mời khoảng 1/4 danh sách thì tìm ra 8 trên 10 ca" in page
    assert "Cứ khoảng 7 người được mời thì 1 người" in page
    assert "Người dưới 60 tuổi thì sao?" in page and "2/12 ca" in page
    assert "khám định kỳ như cũ" not in page


TECHNICAL_WORDS = ("LightGBM", "SHAP", "Docker", "tập kiểm thử", "quần thể tham chiếu", "học thuật", "điểm %", "huấn luyện", "kiểm thử")


def test_user_pages_carry_no_technical_wording(admin, app):
    """Trang cho người dùng chỉ có nội dung họ cần; đánh giá kỹ thuật nằm ở tài liệu riêng."""
    url = import_demo(admin)
    campaign = admin.get(url).text
    first = person_ids(campaign)[0]
    report = admin.get(f"/nguoi/{first}/bao-cao").text
    pages = {"giới thiệu": TestClient(app).get("/").text, "đợt khám": campaign,
             "một người": admin.get(f"/nguoi/{first}").text, "báo cáo": report,
             "chấm một người": admin.get("/cham-nhanh").text, "tải danh sách": admin.get("/dot-kham/moi").text}
    for name, html in pages.items():
        for word in TECHNICAL_WORDS:
            assert word not in html, f"trang {name} còn chữ kỹ thuật: {word}"
    assert "Trong 100 người" not in report and "trong lần khám tới" not in report
    assert "trong đợt này" in report                      # cùng lời gợi ý với trang kết quả
    assert 'href="/tai-lieu-api"' not in campaign        # tài liệu API mở từ trang Tài khoản
    assert 'href="/tai-lieu-api"' in admin.get("/tai-khoan").text


def test_demo_list_is_working_age(engine):
    frame = batch.demo_frame(engine, 50, working_age=True)
    assert len(frame) and frame["age"].between(18, 65).all()


def test_vietnamese_template_reads_back_and_offers_choices(admin, engine):
    """Tệp mẫu tiếng Việt (CSV và Excel) phải chấm được nguyên vẹn; Excel có ô chọn sẵn giá trị."""
    openpyxl = pytest.importorskip("openpyxl")
    for path in ("/tep-mau.csv", "/tep-mau.xlsx"):
        data = admin.get(path).content
        frame = batch.read_table(data, path.rsplit("/", 1)[1])
        assert "Giới tính" in frame.columns and "gender" not in frame.columns
        table = batch.score_frame(engine, frame, require_bmi=True).table
        assert (table["status"] == batch.STATUS_OK).all(), table["note"].tolist()
    book = openpyxl.load_workbook(io.BytesIO(data))
    assert book.sheetnames == ["Danh sách", "Hướng dẫn"]
    lists = [rule.formula1 for rule in book["Danh sách"].data_validations.dataValidation]
    assert '"Không,Có"' in lists and any("Đang hút" in item for item in lists)


def test_everyday_vietnamese_values_are_accepted(engine):
    frame = batch.template_frame_vi().head(1)
    frame["Loại công việc"], frame["Nơi cư trú"] = "Văn phòng", "Thành phố"
    table = batch.score_frame(engine, frame, require_bmi=True).table
    assert table.loc[0, "status"] == batch.STATUS_OK
    assert table.loc[0, "work_type"] == "Private" and table.loc[0, "Residence_type"] == "Urban"


def test_delete_campaign_needs_the_exact_name(admin):
    url = import_demo(admin, "Đợt sẽ xoá")
    assert admin.post(url + "/xoa", data={"csrf": csrf(admin), "confirm_name": "đợt sẽ xoá"}).status_code == 400
    response = admin.post(url + "/xoa", data={"csrf": csrf(admin), "confirm_name": "Đợt sẽ xoá"}, follow_redirects=False)
    assert response.status_code == 303 and admin.get(url).status_code == 404


# --- Quản trị và nhật ký -------------------------------------------------------------------------------------
def test_admin_locks_resets_and_keeps_one_admin(admin, app):
    temporary = create_staff(admin, "nhansu")
    staff_id = app.state.db.user_by_name("nhansu")["id"]
    admin_id = app.state.db.user_by_name(ADMIN_NAME)["id"]

    assert admin.post(f"/quan-tri/nguoi-dung/{staff_id}/khoa", data={"csrf": csrf(admin)}).status_code == 200
    assert login(TestClient(app), "nhansu", temporary).status_code == 401              # tài khoản đã khoá
    reset = admin.post(f"/quan-tri/nguoi-dung/{staff_id}/dat-lai", data={"csrf": csrf(admin)})
    fresh = re.search(r'id="temp-password">([^<]+)<', reset.text).group(1)
    assert fresh != temporary
    admin.post(f"/quan-tri/nguoi-dung/{staff_id}/khoa", data={"csrf": csrf(admin)})     # mở khoá lại
    assert login(TestClient(app), "nhansu", fresh).headers["location"] == "/tai-khoan?tb=doi-mat-khau"

    self_lock = admin.post(f"/quan-tri/nguoi-dung/{admin_id}/khoa", data={"csrf": csrf(admin)})
    assert self_lock.status_code == 400
    duplicate = admin.post("/quan-tri/nguoi-dung", data={"csrf": csrf(admin), "username": "nhansu", "full_name": "Trùng",
                                                         "role": storage.ROLE_STAFF})
    assert duplicate.status_code == 400


def test_audit_log_records_actions_without_health_data(admin, app):
    url = import_demo(admin)
    admin.get(url + "/tai-ve?dinh_dang=csv")
    page = admin.get("/quan-tri/nhat-ky")
    assert page.status_code == 200
    for label in ("Đăng nhập", "Tạo đợt khám", "Tải tệp kết quả"):
        assert label in page.text
    rows, _ = app.state.db.audit(100, 0)
    details = " ".join(str(row["detail"]) for row in rows)
    assert "mg/dL" not in details and "%" not in details


# --- API ------------------------------------------------------------------------------------------------------
def test_api_key_scores_reads_updates_and_can_be_revoked(admin, app):
    created = admin.post("/tai-khoan/khoa-api", data={"csrf": csrf(admin), "label": "Phần mềm nhân sự"})
    key = re.search(r'id="new-key">([^<]+)<', created.text).group(1)
    assert key.startswith("sa_")
    api = TestClient(app)
    headers = {"Authorization": f"Bearer {key}"}

    scored = api.post("/api/v1/score", json={"profiles": [{"id": "nv-1", **PROFILE}, {"id": "nv-2", "age": 300},
                                                          {"id": "nv-3", **PROFILE, "bmi": None}]}, headers=headers)
    assert scored.status_code == 200
    good, bad, no_bmi = scored.json()["results"]
    assert good["ok"] and 0 <= good["risk_percent"] <= 100 and good["band"] in ("low", "moderate", "high")
    assert [item["factor"] for item in good["actions"]][:2] == ["Tăng huyết áp", "Đang hút thuốc"]
    assert bad["id"] == "nv-2" and bad["ok"] is False and bad["note"]
    assert no_bmi["ok"] is False and no_bmi["note"].startswith("Thiếu BMI")      # không xếp hạng bằng BMI điền tạm
    assert api.post("/api/v1/score", json={"profiles": []}, headers=headers).status_code == 400

    import_demo(admin)
    campaigns = api.get("/api/v1/campaigns", headers=headers).json()["campaigns"]
    assert campaigns[0]["total"] == 50
    people = api.get(f"/api/v1/campaigns/{campaigns[0]['id']}/people", headers=headers).json()
    assert people["total"] == 50
    risks = [item["risk"] for item in people["people"] if item["ok"]]
    assert risks == sorted(risks, reverse=True)                                    # nguy cơ cao nhất trước
    target = people["people"][0]["id"]
    updated = api.patch(f"/api/v1/people/{target}", json={"status": "da_moi", "note": "Gọi lần 1"}, headers=headers)
    assert updated.status_code == 200 and updated.json()["status"] == "da_moi"
    assert api.patch(f"/api/v1/people/{target}", json={"status": "sai"}, headers=headers).status_code in (400, 422)
    assert api.get("/api/v1/campaigns/999/people", headers=headers).status_code == 404

    key_id = app.state.db.api_keys(app.state.db.user_by_name(ADMIN_NAME)["id"])[0]["id"]
    admin.post(f"/tai-khoan/khoa-api/{key_id}/thu-hoi", data={"csrf": csrf(admin)})
    assert api.get("/api/v1/campaigns", headers=headers).status_code == 401


def upload(client: TestClient, url: str, data: bytes, filename: str = "danh-sach.csv", **fields: str):
    return client.post(url, data={"csrf": csrf(client), **fields}, files={"file": (filename, data, "text/csv")},
                       follow_redirects=False)


def test_same_file_is_not_uploaded_twice_and_a_fixed_file_replaces_the_campaign(admin):
    frame = batch.template_frame()
    frame["age"] = frame["age"].astype(object)
    frame.loc[1, "age"] = "abc"
    broken = frame.to_csv(index=False).encode("utf-8-sig")
    created = upload(admin, "/dot-kham/moi", broken, name="Đợt có dòng lỗi")
    assert created.status_code == 303
    url = created.headers["location"]
    page = admin.get(url).text
    assert "1 dòng không chấm được" in page and f"{url}/thay-tep" in page
    lines = admin.get(url + "/tai-ve?dinh_dang=csv").content.decode("utf-8-sig").splitlines()
    assert lines[1].startswith("1,") and lines[-1].startswith(",")     # thứ tự 1, 2...; dòng lỗi không có thứ tự

    again = upload(admin, "/dot-kham/moi", broken, name="Đợt trùng")
    assert again.status_code == 400 and "đã được tải lên" in again.text and f'href="{url}"' in again.text
    import_demo(admin)
    import_demo(admin)                                   # dữ liệu thử được tải lại thoải mái

    assert admin.get(url + "/thay-tep").status_code == 200
    same = upload(admin, url + "/thay-tep", broken)
    assert same.status_code == 400 and "giống hệt" in same.text
    frame.loc[1, "age"] = 61
    replaced = upload(admin, url + "/thay-tep", frame.to_csv(index=False).encode("utf-8-sig"), filename="da-sua.csv")
    assert replaced.status_code == 303 and replaced.headers["location"] == url + "?tb=da-thay-tep"
    page = admin.get(url).text
    assert "không chấm được" not in page and "Chấm lại bằng tệp mới" in page and "da-sua.csv" in page
    ids = person_ids(page)
    assert len(ids) == len(frame)

    admin.post(url + "/trang-thai", data={"csrf": csrf(admin), "ids": ids[:1], "status": "da_moi", "tiep": url})
    assert "không thay tệp được" in admin.get(url + "/thay-tep").text
    blocked = upload(admin, url + "/thay-tep", broken + b"\n")
    assert blocked.status_code == 400 and "đã ghi nhận theo dõi" in blocked.text
    assert len(person_ids(admin.get(url).text)) == len(frame)     # dữ liệu cũ còn nguyên
    assert "Thay tệp đợt khám" in admin.get("/quan-tri/nhat-ky").text


def test_people_under_18_are_pointed_out_for_checking(admin):
    frame = batch.template_frame()
    frame.loc[2, ["age", "work_type", "ever_married"]] = [8, "children", "No"]
    url = upload(admin, "/dot-kham/moi", frame.to_csv(index=False).encode("utf-8-sig"), name="Đợt có trẻ em").headers["location"]
    page = admin.get(url).text
    assert "1 người dưới 18 tuổi" in page and "Dưới 18 tuổi 1" in page
    minors = admin.get(url + "?nhom=minors").text
    assert len(person_ids(minors)) == 1
    person = re.search(r'href="(/nguoi/\d+)"', minors).group(1)
    assert "kiểm tra lại tuổi" in admin.get(person).text


def test_database_from_an_older_version_gets_the_new_columns(tmp_path):
    import sqlite3

    path = tmp_path / "cu.db"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE campaigns (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
    storage.Database(path)
    with sqlite3.connect(path) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(campaigns)")}
    assert {"source_sha256", "replaced_at"} <= columns


def test_analysis_page_counts_match_the_list_and_cites_sources(admin, engine):
    """Trang Phân tích: số đếm khớp danh sách, có nguồn, không có chữ kỹ thuật; Excel có trang Phân tích."""
    openpyxl = pytest.importorskip("openpyxl")
    url = import_demo(admin)
    page = admin.get(f"{url}/phan-tich")
    assert page.status_code == 200
    html = page.text
    for word in TECHNICAL_WORDS:
        assert word not in html, f"trang phân tích còn chữ kỹ thuật: {word}"
    for text in ("Việc nên làm tiếp", "Vấn đề sức khỏe cần xử lý", "Theo nhóm tuổi", "Bằng chứng",
                 "https://doi.org/10.1016/S0140-6736(16)30506-2", "https://doi.org/10.1016/S0140-6736(15)01225-8"):
        assert text in html, text
    assert 'href="' + url + '/phan-tich"' in admin.get(url).text

    from stroke_advisor import guidelines
    from stroke_advisor.web import analysis, service

    database = admin.app.state.db
    campaign_id = int(url.rsplit("/", 1)[1])
    with database.connect() as conn:
        data = analysis.campaign_analysis(conn, campaign_id, engine)
        rows = conn.execute("SELECT profile, flagged FROM people WHERE campaign_id = ? AND ok = 1", (campaign_id,)).fetchall()
        counts = service.stats(conn, campaign_id)
        advise_listed = service.people(conn, campaign_id, service.PeopleFilter(group="advise"))[1]
    import json
    profiles = [(json.loads(row["profile"]), row["flagged"]) for row in rows]
    actions = [len(guidelines.action_items(service.profile_for_model(profile))) for profile, _ in profiles]
    assert data["scored"] == len(profiles) == counts["scored"]
    assert sum(row["n"] for row in data["by_age"]) == sum(row["n"] for row in data["by_gender"]) == len(profiles)
    assert sum(row["flagged"] for row in data["by_age"]) == data["flagged"] == counts["flagged"]
    assert data["with_actions"] == sum(count > 0 for count in actions)
    expected_advise = sum(count >= 2 and not flagged for count, (_, flagged) in zip(actions, profiles))
    assert data["advise"] == expected_advise == counts["advise"] == advise_listed
    hypertension = next((item["n"] for item in data["issues"] if item["key"] == "hypertension"), 0)
    assert hypertension == sum(profile["hypertension"] == 1 for profile, _ in profiles)
    assert sum(item["n"] for item in data["follow"]) == data["flagged"]

    book = openpyxl.load_workbook(io.BytesIO(admin.get(f"{url}/tai-ve?dinh_dang=xlsx&pham_vi=tat-ca").content))
    assert "Phân tích" in book.sheetnames
    assert "Phân tích" not in openpyxl.load_workbook(
        io.BytesIO(admin.get(f"{url}/tai-ve?dinh_dang=xlsx&pham_vi=moi-kham").content)).sheetnames


def test_analysis_groups_by_department_and_compares_with_the_previous_campaign(admin, engine):
    frame = batch.demo_frame(engine, 40, working_age=True)
    frame["Phòng ban"] = ["Sản xuất" if index % 2 else "Văn phòng" for index in range(len(frame))]
    first = upload(admin, "/dot-kham/moi", frame.to_csv(index=False).encode("utf-8-sig"), name="Đợt một")
    assert first.status_code == 303, first.text[:300]
    html = admin.get(first.headers["location"] + "/phan-tich").text
    assert "Theo Phòng ban" in html and "Sản xuất" in html and "So với đợt trước" not in html
    second = upload(admin, "/dot-kham/moi", frame.head(30).to_csv(index=False).encode("utf-8-sig"), name="Đợt hai")
    assert second.status_code == 303, second.text[:300]
    assert "So với đợt trước: Đợt một" in admin.get(second.headers["location"] + "/phan-tich").text


def test_bmi_is_worked_out_from_height_and_weight(admin, engine):
    """Phiếu khám thường ghi chiều cao, cân nặng chứ không ghi BMI: tệp như vậy vẫn chấm được."""
    frame = batch.template_frame_vi().head(3)
    bmi_column = next(column for column in frame.columns if batch.resolve_column(column) == "bmi")
    frame = frame.drop(columns=[bmi_column])
    frame["Chiều cao (cm)"], frame["Cân nặng (kg)"] = [165, 1.7, 160], [65, "70,5", 58]
    table = batch.score_frame(engine, frame, require_bmi=True).table
    assert (table["status"] == batch.STATUS_OK).all(), table["note"].tolist()
    assert table["bmi"].round(1).tolist() == [23.9, 24.4, 22.7]
    assert batch.bmi_from(165, None) is None and batch.bmi_from(16.5, 65) is None
    kept = batch.template_frame_vi().head(1)                       # BMI đã ghi thì giữ nguyên
    kept["Chiều cao (cm)"], kept["Cân nặng (kg)"] = 150, 90
    assert batch.score_frame(engine, kept, require_bmi=True).table["bmi"].iloc[0] == float(kept[bmi_column].iloc[0])


def test_exam_outcome_is_recorded_and_compared_by_group(admin):
    url = import_demo(admin)
    ids = person_ids(admin.get(url).text)
    page = admin.get(f"{url}/phan-tich").text
    assert "Chưa có kết quả khám chuyên sâu nào được ghi" in page
    saved = admin.post(f"/nguoi/{ids[0]}", data={"csrf": csrf(admin), "status": "da_moi", "follow_note": "",
                                                  "outcome": "yeu_to_nguy_co"}, follow_redirects=False)
    assert saved.status_code == 303
    person = admin.get(f"/nguoi/{ids[0]}").text
    assert 'value="yeu_to_nguy_co" selected' in person and 'value="da_kham" checked' in person
    admin.post(f"/nguoi/{ids[1]}", data={"csrf": csrf(admin), "status": "da_kham", "follow_note": "",
                                          "outcome": "binh_thuong"}, follow_redirects=False)
    page = admin.get(f"{url}/phan-tich").text
    assert "Chưa có kết quả khám chuyên sâu nào được ghi" not in page and "Đối chiếu trên người của công ty" in page
    csv = pd.read_csv(io.BytesIO(admin.get(url + "/tai-ve?dinh_dang=csv").content), encoding="utf-8-sig")
    assert csv["Kết quả khám chuyên sâu"].notna().sum() == 2
    bad = admin.post(f"/nguoi/{ids[0]}", data={"csrf": csrf(admin), "status": "da_kham", "follow_note": "",
                                                "outcome": "chan-doan-tu-do"}, follow_redirects=False)
    assert bad.status_code == 400
    back = admin.post(f"{url}/trang-thai", data={"csrf": csrf(admin), "ids": [ids[0], ids[1]], "status": "chua_lien_he",
                                                  "tiep": url}, follow_redirects=False)
    assert back.status_code == 303                       # đổi hàng loạt về "Chưa liên hệ" thì kết quả khám cũng xoá
    assert "Chưa có kết quả khám chuyên sâu nào được ghi" in admin.get(f"{url}/phan-tich").text


def test_measured_blood_pressure_points_out_people_to_recheck(admin, engine):
    """Cột huyết áp không bắt buộc: không đổi điểm, nhưng chỉ ra người đo cao mà tệp ghi không tăng huyết áp."""
    frame = batch.demo_frame(engine, 20, working_age=True)
    plain = batch.score_frame(engine, frame, require_bmi=False).table["risk_percent"].tolist()
    frame["hypertension"] = 0
    baseline = batch.score_frame(engine, frame, require_bmi=False).table["risk_percent"].tolist()
    frame["Huyết áp tâm thu (mmHg)"] = [150, 128] + [120] * (len(frame) - 2)
    frame["Huyết áp tâm trương"] = [85, 95] + [75] * (len(frame) - 2)
    assert batch.score_frame(engine, frame, require_bmi=False).table["risk_percent"].tolist() == baseline
    assert len(plain) == len(baseline)
    assert batch.measured_bp({"Chỉ số huyết áp": "135/88"}) == (135.0, 88.0)
    assert batch.measured_bp({"SBP": "999", "ghi chú": "x"}) == (None, None)
    response = upload(admin, "/dot-kham/moi", frame.to_csv(index=False).encode("utf-8-sig"), name="Có huyết áp")
    assert response.status_code == 303, response.text[:300]
    url = response.headers["location"]
    scored = sum(1 for _ in person_ids(admin.get(url + "?nhom=bp").text))
    page = admin.get(url).text
    assert "Cần đo lại huyết áp" in page and 1 <= scored <= 2
    analysis_page = admin.get(url + "/phan-tich").text
    assert "tệp ghi là không tăng huyết áp" in analysis_page and "Tệp chưa có số đo huyết áp" not in analysis_page
    assert "Tệp chưa có số đo huyết áp" in admin.get(import_demo(admin, "Không có huyết áp") + "/phan-tich").text


def test_everyday_smoking_answers_and_duplicate_codes(admin, engine):
    """Cột hút thuốc ghi Có/Không như nhân sự vẫn ghi; mã nhân viên dán trùng được chỉ ra."""
    frame = batch.template_frame_vi().head(3)
    smoking = next(column for column in frame.columns if batch.resolve_column(column) == "smoking_status")
    frame[smoking] = ["Không", "Có", "chưa bao giờ"]
    table = batch.score_frame(engine, frame, require_bmi=True).table
    assert (table["status"] == batch.STATUS_OK).all(), table["note"].tolist()
    assert table["smoking_status"].tolist() == ["never smoked", "smokes", "never smoked"]
    frame.iloc[2, 0] = frame.iloc[0, 0]                      # dán trùng mã nhân viên
    response = upload(admin, "/dot-kham/moi", frame.to_csv(index=False).encode("utf-8-sig"), name="Có mã trùng")
    assert response.status_code == 303, response.text[:300]
    page = admin.get(response.headers["location"]).text
    assert "1 mã xuất hiện hơn một lần" in page and str(frame.iloc[0, 0]) in page
    assert "mã xuất hiện hơn một lần" not in admin.get(import_demo(admin, "Không trùng")).text


def test_vietnamese_hr_file_quirks(admin, engine):
    """Tệp nhân sự thật: STT trước mã, mã có số 0 đầu, năm sinh thay tuổi, cột "Huyết áp" ghi 130/80."""
    from datetime import date

    frame = batch.template_frame_vi().head(3)
    age = next(column for column in frame.columns if batch.resolve_column(column) == "age")
    born = [date.today().year - int(value) for value in frame[age]]
    frame = frame.drop(columns=[age, frame.columns[0]])
    frame.insert(0, "STT", [1, 2, 3])
    frame.insert(1, "Mã NV", ["000052", "000053", "000054"])
    frame.insert(2, "Huyết áp", ["150/95 mmHg", "118/76", "310/85"])      # đứng trước cột Tăng huyết áp
    frame["Năm sinh"] = born
    table = batch.score_frame(engine, batch.read_table(frame.to_csv(index=False).encode("utf-8-sig"), "nhan-su.csv"),
                              require_bmi=True).table
    assert (table["status"] == batch.STATUS_OK).all(), table["note"].tolist()
    assert batch.measured_bp({"Huyết áp": "150/95 mmHg"}) == (150.0, 95.0)
    assert batch.measured_bp({"HA": "310/85"}) == (None, None)
    response = upload(admin, "/dot-kham/moi", frame.to_csv(index=False).encode("utf-8-sig"), name="Tệp nhân sự")
    assert response.status_code == 303, response.text[:300]
    url = response.headers["location"]
    csv = admin.get(url + "/tai-ve?dinh_dang=csv").content.decode("utf-8-sig")
    assert "000052" in csv
    page = admin.get(url).text
    assert ">000052<" in page or "000052" in page
    assert "Huyết áp đo được" in admin.get(url + "/phan-tich").text and "Tệp chưa có số đo" not in admin.get(url + "/phan-tich").text


def test_previous_campaign_is_the_one_with_the_same_people(admin, engine):
    """Ba đợt: nhà máy, văn phòng (mã khác), nhà máy năm sau. Đợt cuối phải so với nhà máy, không so với văn phòng."""
    people = batch.demo_frame(engine, 40, working_age=True)
    factory, office = people.head(20).copy(), people.tail(20).copy()
    factory[batch.ID_TEMPLATE_COLUMN] = [f"NM{index:03d}" for index in range(20)]
    office[batch.ID_TEMPLATE_COLUMN] = [f"VP{index:03d}" for index in range(20)]
    later = factory.copy()
    later["age"] = later["age"] + 1
    for name, frame in (("Nhà máy 2025", factory), ("Văn phòng 2026", office), ("Nhà máy 2026", later)):
        response = upload(admin, "/dot-kham/moi", frame.to_csv(index=False).encode("utf-8-sig"), name=name)
        assert response.status_code == 303, response.text[:300]
        url = response.headers["location"]
        if name == "Văn phòng 2026":
            assert "So với đợt trước" not in admin.get(url + "/phan-tich").text
    assert "So với đợt trước: Nhà máy 2025" in admin.get(url + "/phan-tich").text
