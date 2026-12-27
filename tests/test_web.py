"""Web cho doanh nghiệp: đăng nhập, đợt khám, xuất tệp, quản trị, nhật ký và API.

Mỗi bài dùng một cơ sở dữ liệu tạm và Prediction Engine nhỏ của conftest, không đụng tới instance/ hay models/.
"""

from __future__ import annotations

import io
import json
import re

import pandas as pd
import pytest

pytest.importorskip("fastapi")       # phần web là gói cài thêm: pip install -e ".[web]"
pytest.importorskip("multipart")

from fastapi.testclient import TestClient  # noqa: E402

from stroke_advisor import batch, config, content, guidelines  # noqa: E402
from stroke_advisor.schema import ENVIRONMENT_FEATURES, FEATURE_NAMES, FEATURES, GROUPS  # noqa: E402
from stroke_advisor.web import analysis, service  # noqa: E402
from stroke_advisor.web import db as storage  # noqa: E402
from stroke_advisor.web.app import Settings, create_app  # noqa: E402

ADMIN_NAME, ADMIN_PASSWORD = "quantri", "Thu-nghiem-quan-tri-2026"
# Một hồ sơ đủ 19 thông tin của lược đồ; số đo môi trường nằm trong khoảng phần mềm đã học.
PROFILE = {"age": 70, "gender": "Male", "bmi": 29.5, "hypertension": 1, "high_cholesterol": "yes", "diabetes": "no",
           "heart_attack": 0, "coronary_disease": 0, "kidney_disease": 0, "copd": 0, "depression": 0,
           "smoking_status": "smokes", "heavy_drinking": "no", "physical_activity": "yes",
           "pm25": 7.0, "ozone": 40.0, "no2": 10.0, "unhealthy_days": 2.0, "temperature": 14.0}
# Hồ sơ của lược đồ cũ (10 thông tin): cơ sở dữ liệu lập bằng phiên bản trước vẫn còn những dòng như thế này.
LEGACY_PROFILE = {"gender": "Male", "age": 70, "hypertension": 1, "heart_disease": 0, "ever_married": "Yes",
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


def upload(client: TestClient, url: str, data: bytes, filename: str = "danh-sach.csv", **fields: str):
    return client.post(url, data={"csrf": csrf(client), "dong_y": "1", **fields}, files={"file": (filename, data, "text/csv")},
                       follow_redirects=False)


def as_csv(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8-sig")


def person_ids(html: str) -> list[str]:
    return re.findall(r'name="ids" value="(\d+)"', html)


def campaign_row(client: TestClient, url: str):
    with client.app.state.db.connect() as conn:
        return conn.execute("SELECT * FROM campaigns WHERE id = ?", (int(url.rsplit("/", 1)[1]),)).fetchone()


def stored_profiles(client: TestClient, url: str) -> list[dict]:
    """Hồ sơ đã lưu của những người đã chấm trong một đợt, theo thứ tự dòng của tệp."""
    with client.app.state.db.connect() as conn:
        rows = conn.execute("SELECT profile FROM people WHERE campaign_id = ? AND ok = 1 ORDER BY row_no",
                            (int(url.rsplit("/", 1)[1]),)).fetchall()
    return [json.loads(row["profile"]) for row in rows]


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
    assert "Suất khám có hạn, nên mời ai trước?" in response.text and 'href="/dang-nhap"' in response.text
    assert "script-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["x-frame-options"] == "DENY"
    inline = [tag for tag in re.findall(r"<script\b[^>]*>", response.text)
              if "src=" not in tag and "application/json" not in tag]
    assert inline == []


def test_pages_and_api_need_login(app):
    client = TestClient(app)
    response = client.get("/tong-quan", follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"].startswith("/dang-nhap?tiep=")
    for path in ("/cham-nhanh", "/dot-kham/moi", "/tieu-chi", "/tai-khoan", "/tai-lieu-api", "/quan-tri/nhat-ky"):
        assert client.get(path, follow_redirects=False).status_code == 303, path
    response = client.get("/api/v1/campaigns")
    assert response.status_code == 401 and "Bearer" in response.json()["detail"]
    assert client.post("/api/v1/score", json={"profiles": [PROFILE]}).status_code == 401
    assert client.get("/api/v1/health").status_code == 200           # không cần khoá, không lộ dữ liệu


def test_login_rejects_bad_csrf_and_throttles_guessing(app):
    client = TestClient(app)
    response = client.post("/dang-nhap", data={"username": ADMIN_NAME, "password": ADMIN_PASSWORD, "csrf": "sai"})
    assert response.status_code == 400
    for _ in range(5):
        assert login(client, ADMIN_NAME, "mat-khau-sai").status_code == 401
    blocked = login(client, ADMIN_NAME, ADMIN_PASSWORD)          # đúng mật khẩu vẫn bị chặn trong 5 phút
    assert blocked.status_code == 429 and "quá nhiều lần" in blocked.text


def test_forms_reject_a_missing_or_wrong_csrf_token(admin):
    """Mọi biểu mẫu ghi dữ liệu đều kiểm tra mã CSRF, kể cả các biểu mẫu mới của lược đồ 19 thông tin."""
    url = import_demo(admin)
    first = person_ids(admin.get(url).text)[0]
    form = {name: str(value) for name, value in PROFILE.items()}
    assert admin.post("/cham-nhanh", data={**form, "csrf": "sai", "action": "score"}).status_code == 400
    assert admin.post("/cham-nhanh", data={**form, "action": "score"}).status_code == 400
    assert admin.post("/dot-kham/moi", data={"csrf": "sai", "demo": "1", "name": "Không được tạo"}).status_code == 400
    assert admin.post(f"/nguoi/{first}", data={"csrf": "sai", "status": "da_moi", "follow_note": ""}).status_code == 400
    assert admin.post(url + "/trang-thai", data={"csrf": "sai", "ids": [first], "status": "da_moi"}).status_code == 400
    assert admin.post(url + "/xoa", data={"csrf": "sai", "confirm_name": "Khám thử tháng 12"}).status_code == 400
    assert admin.post(url + "/thay-tep", data={"csrf": "sai"},
                      files={"file": ("a.csv", b"age,gender\n40,Nam\n", "text/csv")}).status_code == 400
    assert admin.get(url).status_code == 200                         # không yêu cầu nào ở trên có tác dụng
    assert "Không được tạo" not in admin.get("/tong-quan").text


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
    for column in ("Thứ tự ưu tiên", "Tuổi", bmi, "Nguy cơ (%)"):
        assert pd.api.types.is_numeric_dtype(table[column]), column
    for name in FEATURE_NAMES:                                                  # đủ 19 thông tin của lược đồ
        assert any(column.startswith(FEATURES[name].label) for column in table.columns), name
    assert not any("Đường huyết trung bình" in column or "hôn nhân" in column for column in table.columns)
    notes = openpyxl.load_workbook(io.BytesIO(admin.get(url + "/tai-ve?dinh_dang=xlsx").content))["Ghi chú"]
    text = " ".join(str(cell.value) for row in notes.iter_rows() for cell in row)
    assert "Môi trường khai cho cả đợt" in text and "Hoa Kỳ" in text


def test_upload_csv_and_reject_a_wrong_file(admin):
    frame = batch.template_frame()
    response = admin.post("/dot-kham/moi", data={"csrf": csrf(admin), "name": "Đợt tải tệp", "dong_y": "1"},
                          files={"file": ("danh-sach.csv", as_csv(frame), "text/csv")}, follow_redirects=False)
    assert response.status_code == 303
    page = admin.get(response.headers["location"])
    assert len(person_ids(page.text)) == len(frame)

    wrong = admin.post("/dot-kham/moi", data={"csrf": csrf(admin), "name": "Tệp sai", "dong_y": "1"},
                       files={"file": ("sai.csv", b"a,b\n1,2\n", "text/csv")})
    assert wrong.status_code == 400 and "notice--error" in wrong.text
    assert "Tuổi" in wrong.text and "Giới tính" in wrong.text              # nói rõ hai cột bắt buộc còn thiếu
    assert admin.get("/tep-mau.csv").content.startswith(b"\xef\xbb\xbf")


def test_file_needs_only_age_and_gender_and_the_page_says_what_was_assumed(admin):
    """Tệp chỉ có tuổi và giới tính vẫn chấm được; trang đợt khám nói rõ phần mềm đã tự quy ước những gì."""
    frame = pd.DataFrame({"Mã nhân viên": ["A1", "A2"], "Tuổi": [45, 62], "Giới tính": ["Nam", "Nữ"]})
    created = upload(admin, "/dot-kham/moi", as_csv(frame), name="Đợt tối thiểu")
    assert created.status_code == 303, created.text[:300]
    url = created.headers["location"]
    page = admin.get(url).text
    assert len(person_ids(page)) == 2 and "dòng không chấm được" not in page
    notices = service.stored_notices(campaign_row(admin, url))
    assert any("Tệp không có cột" in notice for notice in notices)
    assert any("Không có số đo môi trường" in notice for notice in notices)
    assert "Tệp không có cột" in page and "Không có số đo môi trường" in page
    profiles = stored_profiles(admin, url)
    assert [profile["hypertension"] for profile in profiles] == [0, 0]
    assert all(profile["pm25"] is None and profile["bmi"] is None for profile in profiles)
    assert all(profile["smoking_status"] == "Unknown" for profile in profiles)


def test_quick_score_needs_only_age_and_gender_and_accepts_comma(admin):
    page = admin.get("/cham-nhanh").text
    for name in FEATURE_NAMES:                                 # đủ 19 thông tin: ô nhập, hoặc nút bấm cho bệnh nền và lối sống
        assert f'name="{name}"' in page or f'name="co" value="{name}"' in page, name
    assert len(re.findall(r'<input[^>]*name="(?:age|gender)"[^>]* required', page)) == 3        # tuổi, và hai lựa chọn giới tính

    form = {name: str(value) for name, value in PROFILE.items()}
    form.update(csrf=csrf(admin), bmi="27,5", pm25="8,5", action="score")
    response = admin.post("/cham-nhanh", data=form)
    assert response.status_code == 200 and "%" in response.text
    assert "Nên xử lý theo khuyến cáo" in response.text and "Bỏ thuốc lá" in response.text
    assert service.SCORE_MEANING in response.text and service.DATA_ORIGIN in response.text
    for text in ("Con số này từ đâu ra", 'class="wf"', "Mức nền", "Con số của hồ sơ này",       # thác đóng góp
                 "Cùng hồ sơ ở các tuổi khác", 'class="curve"', "<polyline",                     # đường theo tuổi
                 "Nếu khác đi một yếu tố lối sống", "Đã bỏ thuốc lá", "Hồ sơ mới", "Sửa thông tin"):
        assert text in response.text, text

    no_bmi = admin.post("/cham-nhanh", data={**form, "bmi": ""})            # thiếu BMI vẫn chấm, có ghi chú
    assert no_bmi.status_code == 200 and "BMI bỏ trống" in no_bmi.text
    minimal = admin.post("/cham-nhanh", data={"csrf": csrf(admin), "age": "45", "gender": "Nữ", "action": "score"})
    assert minimal.status_code == 200
    assert "Không khai nên được coi là" in minimal.text and "Số đo môi trường bỏ trống" in minimal.text
    inferred = admin.post("/cham-nhanh", data={"csrf": csrf(admin), "age": "60", "gender": "Male", "heart_attack": "1",
                                               "action": "score"})
    assert inferred.status_code == 200 and "Bệnh mạch vành: ghi là Có" in inferred.text
    conflict = admin.post("/cham-nhanh", data={"csrf": csrf(admin), "age": "60", "gender": "Male", "heart_attack": "1",
                                               "coronary_disease": "0", "action": "score"})
    assert conflict.status_code == 200 and "nên kiểm tra lại cột Bệnh mạch vành" in conflict.text   # vẫn chấm, có lời nhắc
    polluted = admin.post("/cham-nhanh", data={**form, "pm25": "95"})       # ngoài khoảng đã học: vẫn chấm, có lưu ý
    assert polluted.status_code == 200 and "Nằm ngoài khoảng phần mềm đã học" in polluted.text

    for change in ({"age": "300"}, {"age": "17"}, {"age": ""}, {"gender": ""}, {"pm25": "abc"}, {"diabetes": "co le"}):
        bad = admin.post("/cham-nhanh", data={**form, **change})
        assert bad.status_code == 400 and "notice--error" in bad.text, change
    report = admin.post("/cham-nhanh", data={**form, "action": "report", "label": "Ông A"})
    assert report.status_code == 200 and "không phải chẩn đoán" in report.text


def test_missing_bmi_is_scored_with_a_note_and_every_person_gets_guideline_advice(admin):
    frame = pd.DataFrame({"ma_ho_so": ["A1", "A2"], "age": [45, 45], "gender": ["Male", "Male"], "bmi": [24.0, None],
                          "hypertension": [1, 1], "smoking_status": ["smokes", "smokes"]})
    created = upload(admin, "/dot-kham/moi", as_csv(frame), name="Đợt thiếu BMI")
    url = created.headers["location"]
    page = admin.get(url).text
    ids = person_ids(page)
    assert len(ids) == 2 and "dòng không chấm được" not in page      # thiếu BMI không còn là lỗi
    people = [admin.get(f"/nguoi/{person}").text for person in ids]
    assert sum("BMI bỏ trống" in person for person in people) == 1    # người thiếu BMI có ghi chú riêng
    for person in people:
        assert "Nên xử lý theo khuyến cáo" in person and "Tăng huyết áp:" in person and "Đang hút thuốc:" in person
        assert "khám định kỳ như cũ" not in person
    table = pd.read_csv(io.BytesIO(admin.get(url + "/tai-ve?dinh_dang=csv").content), encoding="utf-8-sig")
    assert table["Nên xử lý theo khuyến cáo"].tolist() == ["Tăng huyết áp; Đang hút thuốc"] * 2
    assert table["Ghi chú khi đọc tệp"].fillna("").str.contains("BMI bỏ trống").sum() == 1


def test_landing_without_evidence_quotes_no_numbers(app):
    """Chưa có bằng chứng đo trên đúng mô hình đang chạy: trang giới thiệu chỉ nêu câu hỏi và hình 3D, không nêu kết quả nào."""
    page = TestClient(app).get("/").text
    shown = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style|details)\b.*?</\1>", " ", page, flags=re.S))
    assert "%" not in shown and "1.000" not in shown and 'class="m3"' in page and service.DATA_ORIGIN in page


def test_every_page_says_what_the_number_means_and_where_the_data_comes_from(admin, app):
    """Con số là xác suất ước tính đã từng được chẩn đoán đột quỵ, để xếp ưu tiên; học từ người trưởng thành ở
    Hoa Kỳ, chưa kiểm định trên dữ liệu Việt Nam. Câu này phải có ở mọi nơi người dùng đọc con số."""
    url = import_demo(admin)
    first = person_ids(admin.get(url).text)[0]
    scored = admin.post("/cham-nhanh", data={"csrf": csrf(admin), "nut": "1", "age": "62", "gender": "Male", "action": "score"}).text
    pages = {"đợt khám": admin.get(url).text, "một người": admin.get(f"/nguoi/{first}").text,
             "phân tích": admin.get(url + "/phan-tich").text, "xem thử một người": scored,
             "tải danh sách": admin.get("/dot-kham/moi").text, "tài liệu API": admin.get("/tai-lieu-api").text}
    for name, html in pages.items():
        assert service.SCORE_MEANING in html, f"trang {name} thiếu ý nghĩa của con số"
        assert service.DATA_ORIGIN in html, f"trang {name} thiếu nguồn gốc dữ liệu"
    assert "đã từng được chẩn đoán đột quỵ" in service.SCORE_MEANING and "không phải chẩn đoán" in service.SCORE_MEANING
    assert "Hoa Kỳ" in service.DATA_ORIGIN and "Việt Nam" in service.DATA_ORIGIN
    for name, html in pages.items():                   # không còn lời của lược đồ cũ
        for old in ("10 thông tin", "10 cột", "Đường huyết trung bình", "hôn nhân", "Loại công việc", "Nơi cư trú"):
            assert old not in html, f"trang {name} còn lời cũ: {old}"


# Chữ kỹ thuật không được có trên trang cho người dùng. "huấn luyện" không nằm trong danh sách: lời giải thích ô Tuổi
# của lược đồ và các lưu ý khi thử thay đổi (do mô hình sinh ra) dùng chữ này. Trang Phân tích là nơi trình bày
# bằng chứng kiểm định nên được phép nêu tên mô hình và chỉ số; trang đó có bài kiểm tra riêng.
TECHNICAL_WORDS = ("LightGBM", "SHAP", "Docker", "tập kiểm thử", "quần thể tham chiếu", "học thuật", "điểm %", "kiểm thử")


def test_user_pages_carry_no_technical_wording(admin, app):
    """Trang cho người dùng chỉ có nội dung họ cần; đánh giá kỹ thuật nằm ở trang Phân tích."""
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
        table = batch.score_frame(engine, frame, require_bmi=False).table
        assert (table["status"] == batch.STATUS_OK).all(), table["note"].tolist()
    book = openpyxl.load_workbook(io.BytesIO(data))
    assert book.sheetnames == ["Danh sách", "Hướng dẫn"]
    lists = [rule.formula1 for rule in book["Danh sách"].data_validations.dataValidation]
    assert '"Không,Có"' in lists and any("Đang hút" in item for item in lists)
    created = upload(admin, "/dot-kham/moi", admin.get("/tep-mau.csv").content, name="Đợt từ tệp mẫu")
    assert created.status_code == 303, created.text[:300]            # tệp mẫu tải lên là thành một đợt khám
    assert len(person_ids(admin.get(created.headers["location"]).text)) == len(frame)


def test_everyday_vietnamese_values_are_accepted(admin, engine):
    """Giá trị ghi như nhân sự vẫn ghi ("Nam", "Có", "27,5") được nhận, trên tệp lẫn biểu mẫu thử thay đổi."""
    frame = pd.DataFrame({"Mã NV": ["B1"], "Tuổi": ["52"], "Giới": ["nam"], "BMI": ["27,5"], "Tăng huyết áp": ["Có"],
                          "Hút thuốc": ["Đã bỏ"], "Tiểu đường": ["Không"], "Bụi mịn PM2.5 (µg/m³)": ["8,5"]})
    created = upload(admin, "/dot-kham/moi", as_csv(frame), name="Đợt ghi kiểu thường ngày")
    assert created.status_code == 303, created.text[:300]
    profile = stored_profiles(admin, created.headers["location"])[0]
    assert (profile["age"], profile["gender"], profile["bmi"], profile["hypertension"]) == (52, "Male", 27.5, 1)
    assert profile["smoking_status"] == "formerly smoked" and profile["diabetes"] == "no" and profile["pm25"] == 8.5


def test_delete_campaign_needs_the_exact_name(admin):
    url = import_demo(admin, "Đợt sẽ xoá")
    assert admin.post(url + "/xoa", data={"csrf": csrf(admin), "confirm_name": "đợt sẽ xoá"}).status_code == 400
    response = admin.post(url + "/xoa", data={"csrf": csrf(admin), "confirm_name": "Đợt sẽ xoá"}, follow_redirects=False)
    assert response.status_code == 303 and admin.get(url).status_code == 404


# --- Môi trường khai chung cho cả đợt -----------------------------------------------------------------------
def test_campaign_environment_is_stored_shown_used_and_rescored(admin, engine):
    """Số đo môi trường khai một lần cho cả đợt: lưu cùng đợt, dùng khi chấm, hiện trên trang, đổi được khi thay tệp."""
    frame = batch.demo_frame(engine, 12, working_age=True)
    data = as_csv(frame)
    polluted = FEATURES["pm25"].train_max + 20                       # vượt khoảng phần mềm đã học
    blank = {name: "" for name in ENVIRONMENT_FEATURES}
    created = upload(admin, "/dot-kham/moi", data, name="Đợt có môi trường",
                     **{**blank, "pm25": str(polluted).replace(".", ","), "no2": "8", "temperature": "24"})
    assert created.status_code == 303, created.text[:300]
    url = created.headers["location"]
    row = campaign_row(admin, url)
    assert json.loads(row["environment"]) == {"pm25": polluted, "no2": 8.0, "temperature": 24.0}
    notices = json.loads(row["notices"])
    assert any("khai chung cho cả đợt" in notice for notice in notices)
    assert any("ngoài khoảng phần mềm đã học" in notice for notice in notices)
    assert all(profile["pm25"] == polluted and profile["no2"] == 8.0 and profile["ozone"] is None
               for profile in stored_profiles(admin, url))

    page = admin.get(url).text
    assert 'id="moi-truong"' in page and FEATURES["pm25"].label in page and FEATURES["temperature"].label in page
    assert "khai chung cho cả đợt" in page and "ngoài khoảng phần mềm đã học" in page
    assert "bối cảnh" in page                                         # nhiệt độ là biến bối cảnh
    analysis_page = admin.get(url + "/phan-tich").text
    assert "Môi trường sống" in analysis_page and "ngoài khoảng phần mềm đã học" in analysis_page
    counted = check_counts_against_guidelines(admin, engine, url)
    # Bụi mịn vượt chuẩn là việc của cả địa bàn: ai cũng có trong danh sách vấn đề, nhưng không vì thế mà cả đợt
    # rơi vào nhóm Nên tư vấn.
    assert next(item["n"] for item in counted["issues"] if item["key"] == "pm25") == counted["scored"]
    solo = {**PROFILE, "pm25": polluted}
    assert "pm25" in {name for name, _, _ in guidelines.action_items(solo)}
    assert "pm25" not in {name for name, _, _ in guidelines.personal_action_items(solo)}
    assert all(any(name == "pm25" for name, _, _ in guidelines.action_items(service.profile_for_model(profile)))
               for profile in stored_profiles(admin, url))

    plain = upload(admin, "/dot-kham/moi", as_csv(frame.assign(ghi_chu="không khai môi trường")), name="Đợt không khai")
    assert plain.status_code == 303
    assert json.loads(campaign_row(admin, plain.headers["location"])["environment"] or "{}") == {}
    assert "không khai" in admin.get(plain.headers["location"]).text

    for wrong in ({"pm25": "abc"}, {"pm25": "999"}, {"temperature": "-80"}):
        bad = upload(admin, "/dot-kham/moi", as_csv(frame.assign(ghi_chu="sai môi trường")), name="Sai môi trường",
                     **{**blank, **wrong})
        assert bad.status_code == 400 and "notice--error" in bad.text, wrong
    assert "Sai môi trường" not in admin.get("/tong-quan").text

    replace_page = admin.get(url + "/thay-tep").text                  # biểu mẫu thay tệp điền sẵn số đang lưu
    assert 'name="pm25"' in replace_page and 'value="8"' in replace_page and 'value="24"' in replace_page
    same = upload(admin, url + "/thay-tep", data, **{**blank, "pm25": str(polluted), "no2": "8", "temperature": "24"})
    # Cùng tệp, cùng môi trường: không có gì để chấm lại.
    assert same.status_code == 400 and "giống hệt" in same.text, re.findall(r'notice--error[^>]*>(.*?)</p>', same.text)
    changed = upload(admin, url + "/thay-tep", data, **{**blank, "pm25": "7,5"})
    assert changed.status_code == 303, changed.text[:300]              # cùng tệp, môi trường khác: chấm lại
    assert json.loads(campaign_row(admin, url)["environment"]) == {"pm25": 7.5}
    assert all(profile["pm25"] == 7.5 and profile["no2"] is None for profile in stored_profiles(admin, url))
    assert not any("ngoài khoảng phần mềm đã học" in notice for notice in service.stored_notices(campaign_row(admin, url)))
    kept = upload(admin, url + "/thay-tep", as_csv(frame.head(10)))  # yêu cầu không mang ô môi trường: giữ số đang lưu
    assert kept.status_code == 303, kept.text[:300]
    assert json.loads(campaign_row(admin, url)["environment"]) == {"pm25": 7.5}
    assert all(profile["pm25"] == 7.5 for profile in stored_profiles(admin, url))


def own_illnesses(page: str) -> list[str]:
    """Khoá những câu chuyện mà khối 3D của trang coi là của người đang xem."""
    from html import unescape

    return [key for key, _ in json.loads(unescape(re.search(r'data-own="([^"]*)"', page).group(1)))]


# --- Trang một người: giải thích và thử thay đổi ---------------------------------------------------------------
def one_person(admin: TestClient, profile: dict, name: str = "Đợt một người") -> tuple[str, str]:
    created = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame([{"ma_ho_so": "P1", **profile}])), name=name)
    assert created.status_code == 303, created.text[:300]
    url = created.headers["location"]
    return url, person_ids(admin.get(url).text)[0]


def test_person_page_shows_all_inputs_by_group_and_keeps_context_variables_out_of_reasons(admin, engine):
    url, person = one_person(admin, PROFILE)
    html = admin.get(f"/nguoi/{person}").text
    for group in GROUPS:                                          # môi trường sống là một nhóm riêng
        assert group in html, group
    for name in FEATURE_NAMES:
        assert FEATURES[name].label in html, name
    assert "Vì sao ra thứ tự này" in html and "Nên xử lý theo khuyến cáo" in html
    assert html.count("(bối cảnh)") == len(guidelines.PROXY_FEATURES)   # ozone, nhiệt độ được đánh dấu là bối cảnh

    stored = service.profile_for_model(stored_profiles(admin, url)[0])
    explained = service.explain_profile(engine, stored, top=len(FEATURE_NAMES))
    named = {item["name"] for item in explained["reasons_up"] + explained["reasons_down"]}
    acted = {feature for feature, _, _ in explained["actions"]}
    assert not (named | acted) & set(guidelines.PROXY_FEATURES)   # không bao giờ là lý do hay việc cần làm
    rows = [row for group in explained["groups"] for row in group["rows"]]
    assert [row["name"] for row in rows] == FEATURE_NAMES and all("contribution_text" in row for row in rows)
    assert {row["name"] for row in rows if row["context"]} == set(guidelines.PROXY_FEATURES)
    assert all(not row["reason"] for row in rows if row["context"])
    with admin.app.state.db.connect() as conn:                    # cột lý do của danh sách cũng không nêu biến bối cảnh
        row = conn.execute("SELECT top_increase, top_decrease FROM people WHERE id = ?", (int(person),)).fetchone()
    for name in guidelines.PROXY_FEATURES:
        assert FEATURES[name].label not in row["top_increase"] + row["top_decrease"]


def test_what_if_on_person_page_shows_every_caution(admin, engine):
    url, person = one_person(admin, PROFILE)
    plain = admin.get(f"/nguoi/{person}").text
    assert 'id="thu-thay-doi"' in plain and "data-caution" not in plain
    assert f'name="{service.WHAT_IF_PREFIX}smoking_status"' in plain       # biểu mẫu thử thay đổi dựng từ lược đồ

    changes = {"smoking_status": "never smoked", "hypertension": 0, "pm25": 140.0, "age": 60}
    query = "&".join(f"{service.WHAT_IF_PREFIX}{name}={value}" for name, value in changes.items())
    html = admin.get(f"/nguoi/{person}?{query}").text
    stored = service.profile_for_model(stored_profiles(admin, url)[0])
    cautions = engine.what_if(stored, changes).cautions
    kinds = {caution.kind for caution in cautions}
    assert {"unreachable", "out_of_range"} <= kinds                # bỏ thuốc thành "chưa bao giờ hút", PM2.5 ngoài khoảng
    assert html.count("data-caution=") == len(cautions) >= 4       # mọi lưu ý đều được hiện, không lọc bớt
    for kind in kinds:
        assert f'data-caution="{kind}"' in html
    assert "không thể trở thành" in html and "Tuổi không thể giảm" in html and "nằm ngoài khoảng dữ liệu" in html
    assert "điểm phần trăm" in html

    comma = admin.get(f"/nguoi/{person}?{service.WHAT_IF_PREFIX}bmi=24,5&{service.WHAT_IF_PREFIX}smoking_status=Đã bỏ")
    assert comma.status_code == 200 and "24,5" in comma.text and "Đã bỏ thuốc" in comma.text
    unchanged = admin.get(f"/nguoi/{person}?{service.WHAT_IF_PREFIX}age={PROFILE['age']}")
    assert unchanged.status_code == 200 and "Chưa thay đổi yếu tố nào" in unchanged.text
    wrong = admin.get(f"/nguoi/{person}?{service.WHAT_IF_PREFIX}age=abc")
    assert wrong.status_code == 200 and "notice--error" in wrong.text
    with admin.app.state.db.connect() as conn:                     # thử thay đổi không ghi gì vào hồ sơ đã lưu
        assert json.loads(conn.execute("SELECT profile FROM people WHERE id = ?", (int(person),)).fetchone()[0])["age"] == 70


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


def test_staff_work_on_campaigns_but_not_on_administration(admin, app):
    """Nhân viên dùng được mọi trang nghiệp vụ (kể cả khai môi trường, thử thay đổi), không vào được phần quản trị."""
    temporary = create_staff(admin, "yte")
    staff = TestClient(app)
    login(staff, "yte", temporary)
    new = "Mat-khau-moi-cua-y-te-2026"
    staff.post("/tai-khoan/mat-khau", data={"csrf": csrf(staff), "current": temporary, "new": new, "again": new})
    url = import_demo(staff, "Đợt của nhân viên")
    first = person_ids(staff.get(url).text)[0]
    for path in (url, url + "/phan-tich", f"/nguoi/{first}", f"/nguoi/{first}?{service.WHAT_IF_PREFIX}age=64",
                 "/cham-nhanh", "/dot-kham/moi", url + "/thay-tep", "/tai-lieu-api"):
        assert staff.get(path).status_code == 200, path
    for path in ("/quan-tri/nguoi-dung", "/quan-tri/nhat-ky"):
        assert staff.get(path).status_code == 403, path
    assert staff.post("/quan-tri/nguoi-dung", data={"csrf": csrf(staff), "username": "tu-tao", "full_name": "Tự tạo",
                                                     "role": storage.ROLE_ADMIN}).status_code == 403
    assert app.state.db.user_by_name("tu-tao") is None


def test_audit_log_records_actions_without_health_data(admin, app, engine):
    url = import_demo(admin)
    first = person_ids(admin.get(url).text)[0]
    admin.get(url + "/tai-ve?dinh_dang=csv")
    admin.get(f"/nguoi/{first}?{service.WHAT_IF_PREFIX}smoking_status=never smoked")
    admin.post("/cham-nhanh", data={**{name: str(value) for name, value in PROFILE.items()}, "csrf": csrf(admin),
                                    "action": "score"})
    created = upload(admin, "/dot-kham/moi", as_csv(batch.demo_frame(engine, 5, working_age=True)), name="Có môi trường",
                     pm25="12")
    assert created.status_code == 303
    page = admin.get("/quan-tri/nhat-ky")
    assert page.status_code == 200
    for label in ("Đăng nhập", "Tạo đợt khám", "Tải tệp kết quả"):
        assert label in page.text
    rows, _ = app.state.db.audit(100, 0)
    details = " ".join(str(row["detail"]) for row in rows)
    assert "%" not in details and "kg/m²" not in details             # không có con số hay hồ sơ của ai
    for word in ("Tăng huyết áp", "Đang hút", "never smoked", "smokes", "29.5", "29,5"):
        assert word not in details, word


# --- API ------------------------------------------------------------------------------------------------------
def test_api_key_scores_reads_updates_and_can_be_revoked(admin, app):
    created = admin.post("/tai-khoan/khoa-api", data={"csrf": csrf(admin), "label": "Phần mềm nhân sự"})
    key = re.search(r'id="new-key">([^<]+)<', created.text).group(1)
    assert key.startswith("sa_")
    api = TestClient(app)
    headers = {"Authorization": f"Bearer {key}"}
    assert api.post("/api/v1/score", json={"profiles": [PROFILE]}, headers={"Authorization": "Bearer sa_sai"}).status_code == 401

    polluted = FEATURES["pm25"].train_max + 20
    profiles = [{"id": "nv-1", **PROFILE}, {"id": "nv-2", "age": 300, "gender": "Male"},
                {"id": "nv-3", **PROFILE, "bmi": None}, {"id": "nv-4", "age": 45, "gender": "Nữ"},
                {"id": "nv-5", "gender": "Male"}, {"id": "nv-6", "age": "61", "gender": "Nam", "heart_attack": "Có"}]
    scored = api.post("/api/v1/score", json={"profiles": profiles, "environment": {"pm25": polluted}}, headers=headers)
    assert scored.status_code == 200, scored.text[:300]
    body = scored.json()
    good, bad, no_bmi, minimal, no_age, inferred = body["results"]
    assert good["ok"] and 0 <= good["risk_percent"] <= 100 and good["band"] in ("low", "moderate", "high")
    assert [item["factor"] for item in good["actions"]][:3] == ["Tăng huyết áp", "Mỡ máu cao", "Đang hút thuốc"]
    assert good["assumed"] == [] and "top_increase" in good
    for name in guidelines.PROXY_FEATURES:                       # biến bối cảnh không bao giờ là lý do
        assert FEATURES[name].label not in good["top_increase"] + good["top_decrease"]
    assert bad["id"] == "nv-2" and bad["ok"] is False and bad["note"]
    assert no_bmi["ok"] is True and "BMI bỏ trống" in no_bmi["note"]              # thiếu BMI vẫn chấm, có ghi chú
    assert minimal["ok"] is True and "hypertension" in minimal["assumed"] and "Không khai nên được coi là" in minimal["note"]
    assert any("PM2.5" in item["factor"] for item in minimal["actions"])          # dùng số đo khai chung của lần gọi
    assert not any("PM2.5" in item["factor"] for item in good["actions"])         # hồ sơ có số riêng thì dùng số riêng
    assert no_age["ok"] is False and "Tuổi" in no_age["note"]
    assert inferred["ok"] is True and "Bệnh mạch vành: ghi là Có" in inferred["note"]
    assert "coronary_disease" not in inferred["assumed"]
    assert any("khai chung cho cả đợt" in notice for notice in body["notices"])
    assert any("ngoài khoảng phần mềm đã học" in notice for notice in body["notices"])
    assert body["score_meaning"] == service.SCORE_MEANING and body["data_origin"] == service.DATA_ORIGIN
    assert body["time_frame_note"] and "không phải chẩn đoán" in body["disclaimer"]

    assert api.post("/api/v1/score", json={"profiles": []}, headers=headers).status_code == 400
    assert api.post("/api/v1/score", json={"profiles": [PROFILE], "environment": {"pm25": 999}},
                    headers=headers).status_code == 400
    assert api.post("/api/v1/score", json={"profiles": [PROFILE], "environment": {"khong_co": 1}},
                    headers=headers).status_code == 422
    plain = api.post("/api/v1/score", json={"profiles": [PROFILE], "explain": False}, headers=headers).json()
    assert plain["results"][0]["ok"] and "top_increase" not in plain["results"][0] and plain["notices"] == []
    assert plain["results"][0]["risk_percent"] == good["risk_percent"]            # cùng hồ sơ, cùng con số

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

    docs = admin.get("/tai-lieu-api").text                       # tài liệu sinh từ lược đồ, có ví dụ tối thiểu
    for name in FEATURE_NAMES:
        assert f"<code>{name}</code>" in docs, name
    assert "environment" in docs and "notices" in docs and "NV0043" in docs
    schema = api.get("/api/v1/openapi.json").json()["components"]["schemas"]
    assert set(FEATURE_NAMES) <= set(schema["Profile"]["properties"])
    assert set(schema["Environment"]["properties"]) == set(ENVIRONMENT_FEATURES)

    key_id = app.state.db.api_keys(app.state.db.user_by_name(ADMIN_NAME)["id"])[0]["id"]
    admin.post(f"/tai-khoan/khoa-api/{key_id}/thu-hoi", data={"csrf": csrf(admin)})
    assert api.get("/api/v1/campaigns", headers=headers).status_code == 401
    assert api.post("/api/v1/score", json={"profiles": [PROFILE]}, headers=headers).status_code == 401


def test_same_file_is_not_uploaded_twice_and_a_fixed_file_replaces_the_campaign(admin):
    frame = batch.template_frame()
    frame["age"] = frame["age"].astype(object)
    frame.loc[1, "age"] = "abc"
    broken = as_csv(frame)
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
    replaced = upload(admin, url + "/thay-tep", as_csv(frame), filename="da-sua.csv")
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


def test_rows_outside_the_age_range_stay_in_the_list_with_a_reason(admin):
    """Lược đồ nhận tuổi từ 18 đến 100: dòng ngoài khoảng không được chấm nhưng vẫn nằm trong đợt, kèm lý do."""
    frame = batch.template_frame()
    frame.loc[2, "age"] = 8
    url = upload(admin, "/dot-kham/moi", as_csv(frame), name="Đợt có trẻ em").headers["location"]
    page = admin.get(url).text
    assert "1 dòng không chấm được" in page and len(person_ids(page)) == len(frame) - 1
    errors = admin.get(url + "?nhom=errors").text
    assert "Tuổi" in errors and "18" in errors
    person = re.search(r'href="(/nguoi/\d+)"', errors).group(1)
    shown = admin.get(person)
    assert shown.status_code == 200 and "18" in shown.text and 'id="thu-thay-doi"' not in shown.text
    assert admin.get(person + "/bao-cao").status_code == 400      # dòng lỗi không có báo cáo
    assert admin.get(person + f"?{service.WHAT_IF_PREFIX}age=30").status_code == 200


def test_database_from_an_older_version_gets_the_new_columns(tmp_path):
    import sqlite3

    path = tmp_path / "cu.db"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE campaigns (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
    storage.Database(path)
    with sqlite3.connect(path) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(campaigns)")}
    assert {"source_sha256", "replaced_at", "environment", "notices"} <= columns
    storage.Database(path)                                         # mở lần nữa không thêm cột trùng


def test_campaign_scored_by_the_previous_version_still_opens(admin, engine):
    """Đợt khám lập bằng lược đồ cũ (10 thông tin, chưa có cột môi trường): mọi trang vẫn mở, không tính sai."""
    url = import_demo(admin, "Đợt lập bằng bản cũ")
    campaign_id = int(url.rsplit("/", 1)[1])
    with admin.app.state.db.connect() as conn:
        conn.execute("UPDATE people SET profile = ? WHERE campaign_id = ?", (json.dumps(LEGACY_PROFILE), campaign_id))
        conn.execute("UPDATE campaigns SET environment = NULL, notices = NULL WHERE id = ?", (campaign_id,))
    page = admin.get(url)
    assert page.status_code == 200
    first = person_ids(page.text)[0]
    person = admin.get(f"/nguoi/{first}")
    assert person.status_code == 200 and "phiên bản cũ" in person.text and 'id="thu-thay-doi"' not in person.text
    assert admin.get(f"/nguoi/{first}?{service.WHAT_IF_PREFIX}age=40").status_code == 200
    assert admin.get(f"/nguoi/{first}/bao-cao").status_code == 400
    assert admin.get(url + "/phan-tich").status_code == 200
    assert admin.get(url + "/tai-ve?dinh_dang=csv").status_code == 200
    assert admin.get(url + "/tai-ve?dinh_dang=xlsx").status_code == 200
    assert admin.get(url + "/thay-tep").status_code == 200
    assert admin.get("/tong-quan").status_code == 200


def check_counts_against_guidelines(admin: TestClient, engine, url: str) -> dict:
    """Số đếm của trang Phân tích và bộ lọc SQL phải khớp với ``guidelines.personal_action_items`` tính trên từng
    hồ sơ: chỉ yếu tố của riêng người đó, không tính bụi mịn của địa bàn."""
    campaign_id = int(url.rsplit("/", 1)[1])
    with admin.app.state.db.connect() as conn:
        data = analysis.campaign_analysis(conn, campaign_id, engine)
        rows = conn.execute("SELECT profile, flagged FROM people WHERE campaign_id = ? AND ok = 1", (campaign_id,)).fetchall()
        counts = service.stats(conn, campaign_id)
        advise_listed = service.people(conn, campaign_id, service.PeopleFilter(group="advise"))[1]
    profiles = [(json.loads(row["profile"]), row["flagged"]) for row in rows]
    actions = [len(guidelines.personal_action_items(service.profile_for_model(profile))) for profile, _ in profiles]
    assert data["scored"] == len(profiles) == counts["scored"]
    assert sum(row["n"] for row in data["by_age"]) == sum(row["n"] for row in data["by_gender"]) == len(profiles)
    assert sum(row["flagged"] for row in data["by_age"]) == data["flagged"] == counts["flagged"]
    assert data["with_actions"] == sum(count > 0 for count in actions)
    expected_advise = sum(count >= 2 and not flagged for count, (_, flagged) in zip(actions, profiles))
    assert data["advise"] == expected_advise == counts["advise"] == advise_listed
    hypertension = next((item["n"] for item in data["issues"] if item["key"] == "hypertension"), 0)
    assert hypertension == sum(profile["hypertension"] == 1 for profile, _ in profiles)
    assert sum(item["n"] for item in data["follow"]) == data["flagged"]
    return data


def test_analysis_page_counts_match_the_list_and_cites_sources(admin, engine):
    """Trang Phân tích: số đếm khớp danh sách, có nguồn, nói rõ ý nghĩa con số; Excel có trang Phân tích."""
    openpyxl = pytest.importorskip("openpyxl")
    url = import_demo(admin)
    page = admin.get(f"{url}/phan-tich")
    assert page.status_code == 200
    html = page.text
    for text in ("Việc nên làm tiếp", "vấn đề sức khỏe cần xử lý", "Theo nhóm tuổi", "Môi trường sống", "Vì sao tin được thứ tự",
                 'href="/tieu-chi"', 'class="flow"'):
        assert text in html, text
    # Bằng chứng kiểm định nằm ở trang riêng, không phụ thuộc đợt khám nào.
    criteria = admin.get("/tieu-chi").text
    for text in ("https://doi.org/10.1016/S0140-6736(16)30506-2", "https://doi.org/10.1016/S0140-6736(15)01225-8",
                 f"trên dữ liệu năm {config.TEST_YEAR}", "Ba nhóm khi thử lại", "Mời theo thứ tự thì được gì"):
        assert text in criteria, text
    for word in ("Docker", "học thuật", "quần thể tham chiếu"):
        assert word not in html and word not in criteria, f"trang còn chữ kỹ thuật: {word}"
    assert 'href="' + url + '/phan-tich"' in admin.get(url).text

    data = check_counts_against_guidelines(admin, engine, url)
    assert data["environment"]["declared"] is False or not data["environment"]["any_known"]
    assert data["evidence"]["meaning"] == service.SCORE_MEANING and data["evidence"]["origin"] == service.DATA_ORIGIN

    book = openpyxl.load_workbook(io.BytesIO(admin.get(f"{url}/tai-ve?dinh_dang=xlsx&pham_vi=tat-ca").content))
    assert "Phân tích" in book.sheetnames
    assert "Phân tích" not in openpyxl.load_workbook(
        io.BytesIO(admin.get(f"{url}/tai-ve?dinh_dang=xlsx&pham_vi=moi-kham").content)).sheetnames


def test_analysis_evidence_comes_from_the_model_metadata(admin, engine, monkeypatch):
    """Kiểm định ngoài theo năm, kiểm định chéo theo vùng đô thị, hiệu chỉnh, so sánh mô hình và luật chọn đều lấy
    từ metadata của mô hình đang chạy; phần nào metadata không ghi thì trang tự ẩn, không bịa số."""
    url = import_demo(admin)
    bare = admin.get("/tieu-chi").text                             # mô hình của bộ kiểm thử không ghi các phần này
    for heading in ("Kiểm định ngoài theo thời gian", "Kiểm định chéo theo vùng đô thị", "So sánh mô hình và luật chọn",
                    "Con số có khớp với thực tế không", "So với cách xếp đơn giản hơn", "Yếu tố môi trường: dùng để làm gì",
                    "Bậc thang ràng buộc đơn điệu"):
        assert heading not in bare, heading

    def model(key: str, label: str, family: str, auc_pr: float) -> dict:
        return {"key": key, "model": label, "family": family, "cv_auc_pr_mean": auc_pr, "cv_auc_pr_std": 0.006,
                "cv_roc_auc_mean": 0.798, "cv_roc_auc_std": 0.004, "cv_brier_mean": 0.038, "cv_brier_std": 0.001,
                "test_auc_pr": auc_pr + 0.002, "test_roc_auc": 0.801, "test_brier": 0.037}

    calibration = {"mean_predicted": 0.0412, "observed_rate": 0.0431, "observed_expected": 1.05, "slope": 0.97,
                   "intercept": -0.04, "ece": 0.0035}
    at = engine.metadata["test_at_screening"]
    meta = {
        **engine.metadata, "data_source": "Nguồn dữ liệu thử nghiệm", "dev_years": [2019, 2021, 2023],
        "train_strokes": 1234, "n_areas_train": 137, "n_areas_test": 129, "target_recall": 0.8,
        "test": {"auc_pr": {"estimate": 0.1714, "ci_lower": 0.1632, "ci_upper": 0.1805},
                 "roc_auc": {"estimate": 0.8013, "ci_lower": 0.7951, "ci_upper": 0.8072},
                 "brier": {"estimate": 0.0371, "ci_lower": 0.0362, "ci_upper": 0.0381}},
        "test_at_high": at, "cv_at_screening": at,
        "cv": {"auc_pr_mean": 0.1687, "auc_pr_std": 0.0061, "roc_auc_mean": 0.7979, "roc_auc_std": 0.0043,
               "brier_mean": 0.0383, "brier_std": 0.0011},
        "cv_folds": [{"fold": index, "n": 5000 + index, "strokes": 200 + index, "auc_pr": 0.16 + index / 100,
                      "roc_auc": 0.79, "brier": 0.038} for index in range(5)],
        "cv_calibration": calibration, "test_calibration": {**calibration, "observed_expected": 1.11},
        "comparison": [model("lightgbm_monotone", "Cây tăng cường có ràng buộc (thử)", "tree", 0.1687),
                       model("logistic", "Hồi quy logistic (thử)", "linear", 0.1521),
                       model("stacking", "Mô hình ghép (thử)", "ensemble", 0.1699)],
        "selection": {"chosen": "lightgbm_monotone", "reason": "Lý do chọn ghi trong metadata.", "headroom": False,
                      "challenger_label": "Mô hình ghép (thử)",
                      "challenger_delta": {"auc_pr": {"delta": 0.0012, "ci_lower": -0.0004, "ci_upper": 0.0029}},
                      "tolerance": 0.001,
                      "ladder": [{"key": "lightgbm_monotone", "label": "Ràng buộc mười yếu tố (thử)", "features": 10,
                                  "gap": 0.0004, "within": True}],
                      "refinement": {"model": "Cây tăng cường có ràng buộc (thử)", "trials": 24, "before": 0.1687,
                                     "after": 0.1685, "accepted": False}},
        "baselines": [
            {"population": "Mọi người trưởng thành (thử)", "ranking": "Con số của phần mềm (thử)", "key": "model",
             "n": 9000, "strokes": 400, "invited": 2250, "found": 320, "recall": 0.8, "precision": 0.142,
             "auc_pr": 0.171, "roc_auc": 0.801},
            {"population": "Mọi người trưởng thành (thử)", "ranking": "Chỉ xếp theo tuổi (thử)", "key": "age_only",
             "n": 9000, "strokes": 400, "invited": 2250, "found": 250, "recall": 0.625, "precision": 0.111,
             "auc_pr": 0.092, "roc_auc": 0.72}],
        "monotone": ["pm25"],
        "age_audit": {"step": 10, "cap": 80, "n": 5400, "fell": 61, "fell_share": 0.0113, "band_down": 3,
                      "band_down_share": 0.00056, "largest_drop": 0.108, "median_drop": 0.0055,
                      "groups": [{"band": "low", "n": 4300, "fell": 2, "band_down": 0},
                                 {"band": "moderate", "n": 700, "fell": 4, "band_down": 1},
                                 {"band": "high", "n": 400, "fell": 55, "band_down": 2}]},
        "environment_evidence": {
            "predictive_gain": {"verdict": "no_detectable_change", "test_delta_auc_pr": 0.0003,
                                "test_delta_auc_pr_lower": -0.0009, "test_delta_auc_pr_upper": 0.0015},
            "odds_ratios": {"pm25": {"label": "Bụi mịn (thử)", "unit": "µg/m³", "iqr": 2.4, "odds_ratio": 1.05,
                                     "ci_lower": 1.01, "ci_upper": 1.12, "p_value": 0.02,
                                     "replication_odds_ratio": 1.07, "replication_ci_lower": 1.01,
                                     "replication_ci_upper": 1.15, "replicated": True}},
            "model_response": {"pm25": {"label": "Bụi mịn (thử)", "unit": "µg/m³", "low": 6.0, "high": 12.0,
                                        "risk_low": 0.035, "risk_high": 0.038, "ratio": 1.09}}},
    }
    monkeypatch.setattr(engine, "metadata", meta)
    assert "Kiểm định ngoài theo thời gian" not in admin.get(url + "/phan-tich").text   # trang đợt khám chỉ dẫn sang
    html = admin.get("/tieu-chi").text
    for text in (f"Kiểm định ngoài theo thời gian: năm {config.TEST_YEAR}", "0,171", "0,163–0,180", "0,801",
                 "Kiểm định chéo theo vùng đô thị", "0,169", "137", "Con số có khớp với thực tế không", "1,05", "1,11",
                 "So sánh mô hình và luật chọn", "Cây tăng cường có ràng buộc (thử)", "Hồi quy logistic (thử)",
                 "Mô hình ghép (thử)", "Lý do chọn ghi trong metadata.", "+0,0012", "Nguồn dữ liệu thử nghiệm",
                 "2019, 2021, 2023", "Luật chọn được ấn định trước khi xem kết quả",
                 "So với cách xếp đơn giản hơn", "Chỉ xếp theo tuổi (thử)", "70 người", "Yếu tố môi trường: dùng để làm gì",
                 "không làm thứ tự mời khám chính xác hơn", "+0,0003", "Bụi mịn (thử)", "1,01 đến 1,12", "lặp lại được",
                 "×1,09", "Ràng buộc: số đo xấu hơn thì con số không được giảm", "Bậc thang ràng buộc đơn điệu",
                 "Ràng buộc mười yếu tố (thử)", "giữ bộ tham số vòng đầu",
                 "Thêm 10 tuổi thì con số đi hướng nào", "5.400 hồ sơ", "61 hồ sơ (1,1%)", "3 hồ sơ (0,056%)",
                 "(13,8%)", "mức giảm trung vị 0,55 điểm phần trăm, lớn nhất 10,8"):
        assert text in html, text
    monkeypatch.setattr(engine, "metadata", {**meta, "age_audit": {**meta["age_audit"], "fell": 0, "fell_share": 0.0},
                                             "monotone": ["age", "pm25"]})
    constrained = admin.get("/tieu-chi").text
    assert "bị ràng buộc không cho con số giảm khi tuổi tăng" in constrained
    assert "con số có thể không tăng theo tuổi" not in constrained
    monkeypatch.setattr(engine, "metadata", meta)
    with admin.app.state.db.connect() as conn:
        evidence = analysis.campaign_analysis(conn, int(url.rsplit("/", 1)[1]), engine)["evidence"]
    assert [row["key"] for row in evidence["external"]] == ["auc_pr", "roc_auc", "brier"]
    assert evidence["cv"]["n_folds"] == 5 and len(evidence["comparison"]) == 3
    assert [row["chosen"] for row in evidence["comparison"]] == [True, False, False]


def test_criteria_page_states_the_rule_of_every_step(admin, engine):
    """Trang Tiêu chí và bằng chứng: năm bước có tiêu chí, hai ngưỡng lấy từ mô hình đang chạy, có nguồn và ý nghĩa."""
    page = admin.get("/tieu-chi")
    assert page.status_code == 200
    html = page.text
    for text in ("Năm bước, mỗi bước một tiêu chí", "Hai ngưỡng được đặt như thế nào", "Khi không đạt",
                 'id="cac-buoc"', 'id="nguong"', 'id="gioi-han"', 'class="ruler"', service.SCORE_MEANING,
                 service.DATA_ORIGIN, FEATURES["pm25"].label):
        assert text in html, text
    assert re.findall(r"<script\b(?![^>]*\bsrc=)[^>]*>", html) == []          # CSP: không có script viết thẳng
    assert "Tiêu chí và bằng chứng" in admin.get("/tong-quan").text          # có trong thanh điều hướng
    # Một quy trình duy nhất: thanh năm bước trong ứng dụng và trang này dùng cùng tên bước.
    titles = re.findall(r'class="flow__t">([^<]+)<', admin.get("/dot-kham/moi").text)
    assert len(titles) == 5 and all(f"<strong>{title}</strong>" in html for title in titles)


def test_ruler_positions_and_distribution_follow_the_two_thresholds(admin, engine):
    """Thước ngưỡng: ba đoạn rộng cố định, mốc đặt đúng tại hai ngưỡng; biểu đồ phân bố đếm đủ số người đã chấm."""
    screening, high = engine.thresholds["screening"], engine.thresholds["high"]
    assert service.ruler_position(0.0, screening, high) == 0.0
    assert service.ruler_position(screening, screening, high) == pytest.approx(service.RULER_SCREENING)
    assert service.ruler_position(high, screening, high) == pytest.approx(service.RULER_HIGH)
    assert service.ruler_position(1.0, screening, high) == pytest.approx(100.0)
    assert service.ruler_position(None, screening, high) == 0.0 and service.ruler_position(0.1, 0.2, 0.1) == 0.0
    values = [0.0005, screening / 2, screening, (screening + high) / 2, high, (high + 1) / 2, 0.99]
    positions = [service.ruler_position(value, screening, high) for value in values]
    assert positions == sorted(positions) and all(0 <= position <= 100 for position in positions)

    url = import_demo(admin)
    page = admin.get(url).text
    for text in ('class="flow"', 'class="ruler"', 'class="dist"', "Cách đọc con số"):
        assert text in page, text
    with admin.app.state.db.connect() as conn:
        campaign_id = int(url.rsplit("/", 1)[1])
        bars = service.risk_histogram(conn, campaign_id, screening, high)
        data = analysis.campaign_analysis(conn, campaign_id, engine)
    assert sum(bar["n"] for bar in bars) == len(stored_profiles(admin, url))
    assert {bar["band"] for bar in bars} <= {"low", "moderate", "high"}
    assert all(0 <= bar["left"] < 100 and bar["width"] > 0 for bar in bars)
    assert sum(bar["n"] for bar in bars if bar["left"] >= service.RULER_SCREENING) == data["flagged"]

    first = person_ids(page)[0]
    person = admin.get(f"/nguoi/{first}").text
    assert "ruler__pin" in person and "ruler__pin--ghost" not in person
    with admin.app.state.db.connect() as conn:
        top = service.person(conn, int(first))
    assert top["risk_share"] == pytest.approx(top["risk"] / 100)             # cột risk lưu theo phần trăm
    pin = float(re.search(r'ruler__pin ruler__pin--\w+" style="left: ([0-9.]+)%', person).group(1))
    assert pin == pytest.approx(service.ruler_position(top["risk_share"], screening, high))
    zone = {"low": (0, service.RULER_SCREENING), "moderate": (service.RULER_SCREENING, service.RULER_HIGH),
            "high": (service.RULER_HIGH, 100)}[top["band"]]
    assert zone[0] <= pin <= zone[1], (top["band"], pin)                     # chốt nằm đúng đoạn của nhóm
    changed = admin.get(f"/nguoi/{first}?{service.WHAT_IF_PREFIX}age=64").text
    assert "ruler__pin--ghost" in changed                                    # chốt mờ là con số trước khi thử


def test_analysis_groups_by_department_and_compares_with_the_previous_campaign(admin, engine):
    frame = batch.demo_frame(engine, 40, working_age=True)
    frame["Phòng ban"] = ["Sản xuất" if index % 2 else "Văn phòng" for index in range(len(frame))]
    first = upload(admin, "/dot-kham/moi", as_csv(frame), name="Đợt một")
    assert first.status_code == 303, first.text[:300]
    html = admin.get(first.headers["location"] + "/phan-tich").text
    assert "Theo Phòng ban" in html and "Sản xuất" in html and "So với đợt trước" not in html
    second = upload(admin, "/dot-kham/moi", as_csv(frame.head(30)), name="Đợt hai")
    assert second.status_code == 303, second.text[:300]
    assert re.search(r"So với đợt trước</h2><p>Đợt một</p>", admin.get(second.headers["location"] + "/phan-tich").text)


def test_bmi_is_worked_out_from_height_and_weight(admin, engine):
    """Phiếu khám thường ghi chiều cao, cân nặng chứ không ghi BMI: tệp như vậy vẫn chấm được."""
    frame = batch.template_frame_vi().head(3)
    bmi_column = next(column for column in frame.columns if batch.resolve_column(column) == "bmi")
    frame = frame.drop(columns=[bmi_column])
    frame["Chiều cao (cm)"], frame["Cân nặng (kg)"] = [165, 1.7, 160], [65, "70,5", 58]
    created = upload(admin, "/dot-kham/moi", as_csv(frame), name="Chiều cao cân nặng")
    assert created.status_code == 303, created.text[:300]
    assert [profile["bmi"] for profile in stored_profiles(admin, created.headers["location"])] == [23.9, 24.4, 22.7]
    assert "BMI bỏ trống" not in admin.get(created.headers["location"] + "/tai-ve?dinh_dang=csv").content.decode("utf-8-sig")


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
    assert "Chưa có kết quả khám chuyên sâu nào được ghi" not in page and "Đã có 2 kết quả khám" in page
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
    """Ô chẩn đoán đã ghi "Không" thì số đo huyết áp không đổi điểm, nhưng trang chỉ ra người đo cao để đo lại."""
    frame = batch.demo_frame(engine, 20, working_age=True)
    frame["hypertension"] = 0
    frame["Huyết áp tâm thu (mmHg)"] = [150, 128] + [120] * (len(frame) - 2)
    frame["Huyết áp tâm trương"] = [85, 95] + [75] * (len(frame) - 2)
    response = upload(admin, "/dot-kham/moi", as_csv(frame), name="Có huyết áp")
    assert response.status_code == 303, response.text[:300]
    url = response.headers["location"]
    assert all(profile["hypertension"] == 0 for profile in stored_profiles(admin, url))
    scored = sum(1 for _ in person_ids(admin.get(url + "?nhom=bp").text))
    page = admin.get(url).text
    assert "Cần đo lại huyết áp" in page and scored == 2
    analysis_page = admin.get(url + "/phan-tich").text
    assert "tệp ghi là không tăng huyết áp" in analysis_page and "Chưa có số đo huyết áp" not in analysis_page
    assert "Chưa có số đo huyết áp" in admin.get(import_demo(admin, "Không có huyết áp") + "/phan-tich").text

    blank = frame.drop(columns=["hypertension"])                     # không có ô chẩn đoán: suy ra từ số đo, có ghi chú
    derived = upload(admin, "/dot-kham/moi", as_csv(blank), name="Suy ra từ số đo")
    assert derived.status_code == 303, derived.text[:300]
    derived_url = derived.headers["location"]
    assert sum(profile["hypertension"] for profile in stored_profiles(admin, derived_url)) == 2
    assert "suy ra từ số đo" in admin.get(derived_url).text
    assert person_ids(admin.get(derived_url + "?nhom=bp").text) == []    # đã được ghi là tăng huyết áp, không cần nhắc


def test_everyday_smoking_answers_and_duplicate_codes(admin, engine):
    """Cột hút thuốc ghi Có/Không như nhân sự vẫn ghi; mã nhân viên dán trùng được chỉ ra."""
    frame = batch.template_frame_vi().head(3)
    smoking = next(column for column in frame.columns if batch.resolve_column(column) == "smoking_status")
    frame[smoking] = ["Không", "Có", "chưa bao giờ"]
    frame.iloc[2, 0] = frame.iloc[0, 0]                      # dán trùng mã nhân viên
    response = upload(admin, "/dot-kham/moi", as_csv(frame), name="Có mã trùng")
    assert response.status_code == 303, response.text[:300]
    url = response.headers["location"]
    assert [profile["smoking_status"] for profile in stored_profiles(admin, url)] == ["never smoked", "smokes", "never smoked"]
    page = admin.get(url).text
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
    response = upload(admin, "/dot-kham/moi", as_csv(frame), name="Tệp nhân sự")
    assert response.status_code == 303, response.text[:300]
    url = response.headers["location"]
    assert len(stored_profiles(admin, url)) == 3                          # mọi dòng đều chấm được
    csv = admin.get(url + "/tai-ve?dinh_dang=csv").content.decode("utf-8-sig")
    assert "000052" in csv
    page = admin.get(url).text
    assert ">000052<" in page or "000052" in page
    assert "Huyết áp đo được" in admin.get(url + "/phan-tich").text and "Chưa có số đo" not in admin.get(url + "/phan-tich").text


def test_previous_campaign_is_the_one_with_the_same_people(admin, engine):
    """Ba đợt: nhà máy, văn phòng (mã khác), nhà máy năm sau. Đợt cuối phải so với nhà máy, không so với văn phòng."""
    people = batch.demo_frame(engine, 40, working_age=True)
    factory, office = people.head(20).copy(), people.tail(20).copy()
    factory[batch.ID_TEMPLATE_COLUMN] = [f"NM{index:03d}" for index in range(20)]
    office[batch.ID_TEMPLATE_COLUMN] = [f"VP{index:03d}" for index in range(20)]
    later = factory.copy()
    later["age"] = later["age"] + 1
    for name, frame in (("Nhà máy 2025", factory), ("Văn phòng 2026", office), ("Nhà máy 2026", later)):
        response = upload(admin, "/dot-kham/moi", as_csv(frame), name=name)
        assert response.status_code == 303, response.text[:300]
        url = response.headers["location"]
        if name == "Văn phòng 2026":
            assert "So với đợt trước" not in admin.get(url + "/phan-tich").text
    assert re.search(r"So với đợt trước</h2><p>Nhà máy 2025</p>", admin.get(url + "/phan-tich").text)


# --- Phòng khám: màn hình làm việc của bác sĩ ------------------------------------------------------------
def exam_queue(client: TestClient, url: str) -> list[int]:
    """Mã của những người vượt ngưỡng trong một đợt, theo thứ tự mời khám."""
    with client.app.state.db.connect() as conn:
        rows = conn.execute("SELECT id FROM people WHERE campaign_id = ? AND ok = 1 AND flagged = 1"
                            " ORDER BY risk DESC, row_no", (int(url.rsplit("/", 1)[1]),)).fetchall()
    return [row["id"] for row in rows]


def test_exam_room_lists_people_to_examine_in_invitation_order(admin):
    """Danh sách khám: chỉ người vượt ngưỡng, đúng thứ tự mời; đếm đúng chờ / đã khám; tìm được cả người dưới ngưỡng."""
    url = import_demo(admin)
    queue = exam_queue(admin, url)
    assert len(queue) >= 3
    home = admin.get("/kham", follow_redirects=False)                  # chỉ một đợt còn người chờ: vào thẳng
    assert home.status_code == 303 and home.headers["location"] == url + "/kham"
    page = admin.get(url + "/kham")
    assert page.status_code == 200
    html = page.text
    assert [int(pid) for pid in re.findall(r'class="rowlink" href="/kham/(\d+)"', html)] == queue[:service.PER_PAGE]
    assert f'href="/kham/{queue[0]}">Khám người tiếp theo' in html
    assert f"Chờ khám {len(queue)}" in html and "Đã khám 0" in html
    assert 'href="/kham" aria-current="page"' in html                  # mục Phòng khám trên thanh trên đang sáng
    assert 'href="' + url + '/kham">Danh sách cho bác sĩ' in admin.get(url).text

    with admin.app.state.db.connect() as conn:                         # một người dưới ngưỡng, tra bằng ô tìm kiếm
        low = conn.execute("SELECT id, code, name FROM people WHERE campaign_id = ? AND ok = 1 AND flagged = 0"
                           " AND code != '' LIMIT 1", (int(url.rsplit("/", 1)[1]),)).fetchone()
    assert low is not None
    found = admin.get(url + "/kham", params={"q": low["code"]}).text
    assert f'href="/kham/{low["id"]}"' in found and "kể cả người không được mời" in found
    assert "Không tìm thấy ai" in admin.get(url + "/kham", params={"q": "khong-co-ma-nay"}).text


def test_exam_sheet_explains_the_invitation_and_moves_to_the_next_person(admin):
    """Phiếu khám: lý do được mời, việc nên xử lý, ghi kết quả rồi sang người chờ kế tiếp; hết người thì về danh sách."""
    url = import_demo(admin)
    cid = int(url.rsplit("/", 1)[1])
    queue = exam_queue(admin, url)
    first, second = queue[0], queue[1]
    sheet = admin.get(f"/kham/{first}")
    assert sheet.status_code == 200
    html = sheet.text
    for text in ("Vì sao được mời", "Nên xử lý theo khuyến cáo", "Ghi kết quả khám", 'class="ruler"', "Cho bệnh nhân xem trên cơ thể 3D",
                 "Lưu và sang người tiếp theo", "Không đến khám", f"Người 1 / {len(queue)} cần khám",
                 f'href="/kham/{second}">Người sau', "Toàn bộ thông tin trong hồ sơ", 'data-exam',
                 service.SCORE_MEANING, "Con số này từ đâu ra", 'class="wf"', "Cùng hồ sơ ở các tuổi khác",
                 'class="curve"', service.OUTCOME_LABELS[service.OUTCOME_RISK]):
        assert text in html, text
    assert "Người trước" not in html                                   # người đầu danh sách

    missing = admin.post(f"/kham/{first}", data={"csrf": csrf(admin), "viec": "tiep"}, follow_redirects=False)
    assert missing.status_code == 400 and "Hãy chọn một kết quả khám trước khi lưu." in missing.text
    assert admin.post(f"/kham/{first}", data={"viec": "tiep", "outcome": service.OUTCOME_RISK},
                      follow_redirects=False).status_code == 400       # thiếu mã chống giả mạo

    saved = admin.post(f"/kham/{first}", data={"csrf": csrf(admin), "viec": "tiep", "outcome": service.OUTCOME_RISK,
                                              "follow_note": "Hẹn tái khám sau 3 tháng"}, follow_redirects=False)
    assert saved.status_code == 303 and saved.headers["location"] == f"/kham/{second}?tb=da-ghi-kham"
    with admin.app.state.db.connect() as conn:
        row = conn.execute("SELECT status, outcome, follow_note FROM people WHERE id = ?", (first,)).fetchone()
        assert (row["status"], row["outcome"]) == (service.STATUS_EXAMINED, service.OUTCOME_RISK)
        assert row["follow_note"] == "Hẹn tái khám sau 3 tháng"
        assert service.exam_progress(conn, cid) == {"total": len(queue), "examined": 1, "declined": 0,
                                                    "waiting": len(queue) - 1}
        position = service.exam_position(conn, cid, second)
        assert (position["index"], position["prev_id"], position["next_waiting_id"]) == (2, first, queue[2])

    stay = admin.post(f"/kham/{second}", data={"csrf": csrf(admin), "viec": "luu", "outcome": service.OUTCOME_NORMAL},
                      follow_redirects=False)
    assert stay.headers["location"] == f"/kham/{second}?tb=da-ghi-kham"
    absent = admin.post(f"/kham/{queue[2]}", data={"csrf": csrf(admin), "viec": "vang"}, follow_redirects=False)
    assert absent.status_code == 303 and "tb=da-bo-qua" in absent.headers["location"]
    with admin.app.state.db.connect() as conn:
        assert conn.execute("SELECT status FROM people WHERE id = ?", (queue[2],)).fetchone()[0] == service.STATUS_DECLINED
        for pid in queue[3:]:                                          # khám hết phần còn lại
            service.record_exam(conn, service.person(conn, pid), {"id": 1}, service.OUTCOME_NORMAL, "")
        conn.execute("UPDATE people SET status = ?, outcome = '' WHERE id = ?", (service.STATUS_INVITED, queue[-1]))
    last = admin.post(f"/kham/{queue[-1]}", data={"csrf": csrf(admin), "viec": "tiep", "outcome": service.OUTCOME_DISEASE},
                      follow_redirects=False)
    assert last.headers["location"] == f"{url}/kham?xem=da-kham&tb=kham-xong"
    done = admin.get(last.headers["location"]).text
    assert "Không còn ai chờ khám trong đợt này" in done and "Chờ khám 0" in done
    assert "Không còn ai chờ khám." in admin.get(url + "/kham").text
    analysis_page = admin.get(url + "/phan-tich").text                 # kết quả bác sĩ ghi đi vào trang Phân tích
    assert "Chưa có kết quả khám chuyên sâu nào được ghi" not in analysis_page
    assert re.search(r"Đã có \d+ kết quả khám", analysis_page)


def test_exam_pages_need_login_and_send_unscored_rows_back_to_the_profile(admin, app):
    url = import_demo(admin)
    queue = exam_queue(admin, url)
    guest = TestClient(app)
    for path in ("/kham", url + "/kham", f"/kham/{queue[0]}"):
        response = guest.get(path, follow_redirects=False)
        assert response.status_code == 303 and response.headers["location"].startswith("/dang-nhap"), path
    assert admin.get("/kham/999999").status_code == 404
    data = as_csv(pd.DataFrame([PROFILE, {**PROFILE, "age": 12}]))       # một người vượt ngưỡng, một dòng lỗi
    other = upload(admin, "/dot-kham/moi", data, name="Có dòng lỗi").headers["location"]
    assert len(exam_queue(admin, other)) == 1
    with admin.app.state.db.connect() as conn:
        bad = conn.execute("SELECT id FROM people WHERE campaign_id = ? AND ok = 0",
                           (int(other.rsplit("/", 1)[1]),)).fetchone()[0]
    back = admin.get(f"/kham/{bad}", follow_redirects=False)
    assert back.status_code == 303 and back.headers["location"] == f"/nguoi/{bad}"
    assert admin.get("/kham").status_code == 200                       # hai đợt còn người chờ: hiện trang chọn đợt
    assert "Chọn đợt để khám" in admin.get("/kham").text


# --- Biểu đồ của trang phân tích một hồ sơ ---------------------------------------------------
def test_profile_charts_add_up_and_only_offer_lifestyle_changes(engine):
    """Thác đóng góp cộng dồn ra đúng con số; đường theo tuổi đi qua con số hiện tại; kịch bản chỉ gồm lối sống."""
    from stroke_advisor.formatting import pct
    from stroke_advisor.schema import validate_profile
    from stroke_advisor.web import charts

    profile = validate_profile(PROFILE)
    explanation = engine.explain(profile)
    risk = engine.predict_proba(profile)
    view = charts.profile_charts(engine, profile, explanation)

    fall = view["waterfall"]
    assert fall["final"]["text"] == pct(risk) and fall["base"]["text"] == pct(explanation.base_value)
    assert len(fall["rows"]) <= charts.WATERFALL_ROWS + 1
    assert all(0 <= row["left"] <= 100 and 0 < row["width"] <= 100 for row in fall["rows"])
    assert all(row["pp_text"][0] in "+−0" for row in fall["rows"])
    total = sum(item.contribution for item in explanation.contributions)
    assert abs(explanation.base_value + total - risk) < 1e-6           # điều kiện để hình vẽ trung thực
    assert [row["title"] for row in view["domains"]] == list(GROUPS)

    curve = view["age_curve"]
    assert len(curve["points"].split()) == charts.AGE_TO - charts.AGE_FROM + 1
    assert curve["dot"]["text"] == f"70 tuổi: {pct(risk)}" and "Ở tuổi 70" in curve["summary"]
    assert 0 <= curve["y_high"] < curve["y_screening"] <= 100

    labels = [row["label"] for row in view["scenarios"]["rows"]]       # hút thuốc + BMI 29,5: hai thay đổi và một dòng gộp
    assert labels[0] == "Đã bỏ thuốc lá" and labels[1].startswith("BMI còn 24,9") and labels[-1] == "Cả 2 thay đổi trên"
    assert view["scenarios"]["before_text"] == pct(risk)
    healthy = {**profile, "smoking_status": "never smoked", "bmi": 22.0}
    assert charts.scenarios(engine, healthy) is None                   # không có gì để đổi thì không vẽ
    ill = {**healthy, "hypertension": 1, "heart_attack": 1, "coronary_disease": 1}
    assert charts.scenarios(engine, ill) is None                       # chẩn đoán không phải thứ "bỏ đi" được


def test_peer_strip_compares_with_the_same_sex_and_age_group(engine, splits):
    from stroke_advisor import evaluation
    from stroke_advisor.formatting import pct
    from stroke_advisor.schema import validate_profile
    from stroke_advisor.web import charts

    profile = validate_profile(PROFILE)
    risk = engine.predict_proba(profile)
    assert charts.peers(engine, profile, risk) is None                 # engine chưa có bảng: không vẽ, không lỗi

    _, X_test, _, _ = splits
    table = evaluation.peer_reference(X_test, engine.predict_proba_frame(X_test), minimum=20)
    assert table["n"] == len(X_test) and table["groups"]
    for group in table["groups"]:
        assert len(group["quantiles"]) == 101 and group["quantiles"] == sorted(group["quantiles"])
        assert group["n"] >= 20
    mine = next(group for group in table["groups"] if group["gender"] == "Male" and group["age_from"] == 70)
    previous = engine.metadata.get("peers")
    engine.metadata["peers"] = table
    try:
        strip = charts.peers(engine, profile, risk)
        top = charts.peers(engine, profile, 0.99)
        low = charts.peers(engine, profile, 0.0)
    finally:
        if previous is None:
            engine.metadata.pop("peers")
        else:
            engine.metadata["peers"] = previous
    assert strip["label"] == "nam từ 70 tuổi" and f"{mine['n']:,}".replace(",", ".") in strip["summary"]
    share = sum(value < risk for value in mine["quantiles"]) - 1
    assert strip["below"] == max(0, min(99, share)) and f"cao hơn {strip['below']}%" in strip["summary"]
    assert top["below"] == 99 and low["below"] == 0                    # không bao giờ nói "cao hơn 100%"
    assert 0 <= strip["whisker_left"] <= strip["box_left"] <= strip["p50"]["at"] <= 100


# --- Đọc ảnh bệnh án và ba câu trả lời ngắn -----------------------------------------------------------
def _record_answer(**entries) -> dict:
    """Câu trả lời của mô hình ngôn ngữ cho một bệnh án, ở dạng ``record_reader.interpret`` nhận."""
    from stroke_advisor import record_reader

    data: dict = {"document": "medical_record", "legibility": "clear", "outside": []}
    data.update({name: {"value": "", "quote": ""} for name in record_reader._NUMBERS})
    data.update({name: {"value": record_reader.NOT_FOUND, "quote": ""} for name in record_reader._CHOICES})
    for name, value in entries.items():
        data[name] = {"value": value[0], "quote": value[1]} if isinstance(value, tuple) else value
    return data


def _photo_post(client: TestClient, files: int = 1, **fields: str):
    images = [("anh", (f"trang-{index}.jpg", b"\xff\xd8\xff du lieu anh gia", "image/jpeg")) for index in range(files)]
    return client.post("/cham-nhanh/anh", data={"csrf": csrf(client), "consent": "1", **fields}, files=images)


def test_photo_of_a_medical_record_is_read_checked_and_answered_in_three_lines(app, admin):
    from datetime import date

    from stroke_advisor import record_reader

    seen: list[list[bytes]] = []
    answer = _record_answer(
        birth_year=("1958", "Sinh năm 1958"), exam_year=("2026", "Khám ngày 02/12/2026"), gender=("male", "Giới: Nam"),
        height_cm=("168", "Cao 168 cm"), weight_kg=("82", "Nặng 82 kg"),
        hypertension=("yes", "THA <b>độ 2</b>, đang điều trị"), smoking_status=("current", "Hút thuốc 20 năm"),
        outside=[{"kind": "atrial_fibrillation", "quote": "ECG: rung nhĩ"}])

    def fake_reader(images):
        seen.append(list(images))
        return record_reader.interpret(answer, pages=len(images), model="mo-hinh-thu", today=date(2026, 12, 8))

    app.state.read_record = fake_reader
    app.state.reader_status = lambda: (True, "Ảnh được đọc bằng mô hình thử.")

    page = admin.get("/cham-nhanh").text
    for text in ('action="/cham-nhanh/anh"', 'enctype="multipart/form-data"', 'name="consent"', 'name="anh"',
                 "Có ảnh bệnh án? Đọc từ ảnh", "Lưu và xem trên cơ thể", "Ảnh được đọc bằng mô hình thử.",
                 "Phần mềm không lưu ảnh"):
        assert text in page, text

    response = _photo_post(admin, files=2, label="Bệnh án 0142")
    assert response.status_code == 200, response.text[:400]
    text = response.text
    assert len(seen) == 1 and len(seen[0]) == 2                                  # cả hai trang tới được bộ đọc
    for words in ("Có rung nhĩ: mời khám trước", "Hồ sơ còn thiếu gì", service.SCORE_MEANING,      # kết luận, việc phải hỏi thêm
                  "Đọc được từ ảnh bệnh án", "5/14 mục", "Chữ trong bệnh án",                       # bảng đối chiếu
                  "Sinh năm 1958", "Tính từ năm sinh 1958, đến năm 2026.", "Tính từ chiều cao 168 cm",
                  "Bệnh án không ghi:", "Đái tháo đường",
                  "Bệnh án còn ghi, phần mềm chưa tính", "Rung nhĩ", "ECG: rung nhĩ",                # ngoài mô hình
                  'class="table table--gaps"', "Không ghi, tạm coi là Không", "Hỏi tiền sử",        # mục còn thiếu
                  "Bệnh án 0142", "Con số này từ đâu ra", "Sửa thông tin, hoặc lưu bệnh nhân này"):
        assert words in text, words
    assert "THA &lt;b&gt;độ 2&lt;/b&gt;" in text and "<b>độ 2</b>" not in text   # chữ trong ảnh là dữ liệu, không là HTML
    assert 'value="68"' in text and 'value="29.1"' in text                       # biểu mẫu sửa đã điền sẵn tuổi, BMI
    pressed = set(re.findall(r'name="co" value="(\w+)" checked', text))
    assert 'value="Male" required checked' in text and pressed == {"hypertension", "smoking_status"}

    # bệnh mà bệnh án không ghi chỉ là "Không" do phần mềm tạm coi: không được vẽ lên cơ thể như bệnh của người này,
    # và ở danh sách lý do thì phải nói rõ là tạm coi
    assert {"hypertension", "smoking"} <= set(own_illnesses(text)) <= {"hypertension", "smoking", "age", "bleeding", "lacunar", "intracranial", "atrial_fibrillation"}
    assert own_illnesses(text)[0] == "atrial_fibrillation" and re.search(r'name="atrial_fibrillation" value="1" checked', text)      # điều ngoài mô hình cũng vào biểu mẫu
    assert "(Không, tạm coi vì hồ sơ không ghi)" in text

    log_page = admin.get("/quan-tri/nhat-ky").text
    assert "Đọc ảnh bệnh án" in log_page and "2 ảnh, đọc được 5/14 mục" in log_page
    assert "Sinh năm 1958" not in log_page and "rung nhĩ" not in log_page          # nhật ký không giữ nội dung bệnh án


def test_photo_reading_asks_for_what_it_must_have_and_fails_in_plain_words(app, admin):
    from stroke_advisor import record_reader

    calls: list[int] = []
    outcome: dict = {}

    def fake_reader(images):
        calls.append(len(images))
        if "error" in outcome:
            raise record_reader.ReaderError(outcome["error"])
        return record_reader.interpret(outcome["answer"], pages=len(images))

    app.state.read_record = fake_reader
    app.state.reader_status = lambda: (True, "Sẵn sàng.")

    # Không xác nhận, không chọn ảnh, quá nhiều ảnh, sai mã biểu mẫu: không lần nào tới được bộ đọc.
    assert admin.post("/cham-nhanh/anh", data={"csrf": csrf(admin)},
                      files=[("anh", ("a.jpg", b"x", "image/jpeg"))]).status_code == 400
    assert admin.post("/cham-nhanh/anh", data={"csrf": csrf(admin), "consent": "1"}).status_code == 400
    too_many = _photo_post(admin, files=record_reader.MAX_IMAGES + 1)
    assert too_many.status_code == 400 and "tối đa" in too_many.text
    assert admin.post("/cham-nhanh/anh", data={"csrf": "sai", "consent": "1"},
                      files=[("anh", ("a.jpg", b"x", "image/jpeg"))]).status_code == 400
    assert calls == []

    outcome["error"] = "Ảnh này không giống một trang bệnh án hay giấy khám sức khoẻ."
    failed = _photo_post(admin)
    assert failed.status_code == 422 and outcome["error"] in failed.text and "notice--error" in failed.text
    assert "Lưu và xem trên cơ thể" in failed.text                               # vẫn còn đường nhập tay

    # Ảnh không cho biết tuổi: không chấm, hiện những gì đã đọc và xin điền nốt.
    del outcome["error"]
    outcome["answer"] = _record_answer(gender=("female", "Giới tính: Nữ"), diabetes=("yes", "ĐTĐ típ 2"),
                                       legibility="partly")
    partial = _photo_post(admin)
    assert partial.status_code == 200 and 'class="m3"' not in partial.text
    for words in ("Ảnh không cho biết tuổi", "Đọc được từ ảnh bệnh án", "ĐTĐ típ 2", "Ảnh có chỗ mờ"):
        assert words in partial.text, words
    assert 'value="Female" required checked' in partial.text and 'name="co" value="diabetes" checked' in partial.text

    # Bệnh án ghi đã từng đột quỵ: nói rõ con số sàng lọc không dùng cho người này.
    outcome["answer"] = _record_answer(age=("71", "71 tuổi"), gender=("male", "Nam"),
                                       outside=[{"kind": "prior_stroke", "quote": "Tiền sử TBMMN 2021"}])
    stroke = _photo_post(admin)
    assert stroke.status_code == 200 and "đã từng đột quỵ hoặc thiếu máu não thoáng qua" in stroke.text
    assert "Tiền sử TBMMN 2021" in stroke.text and 'role="alert"' in stroke.text
    assert re.search(r'name="prior_stroke" value="1" checked', stroke.text)

    # Ứng dụng chưa có khoá riêng: ô tải ảnh tắt, lời giải thích hiện ra, đường nhập tay vẫn dùng được.
    app.state.reader_status = lambda: (False, "Chưa bật đọc ảnh: cần khoá riêng trong tệp .env.")
    page = admin.get("/cham-nhanh").text
    assert "Chưa bật đọc ảnh" in page and 'action="/cham-nhanh/anh"' not in page and 'name="age"' in page
    before = len(calls)
    off = _photo_post(admin)
    assert off.status_code == 503 and "Chưa bật đọc ảnh" in off.text and len(calls) == before


def test_gaps_name_what_is_missing_and_whether_it_could_change_the_band(engine, admin):
    import math

    from stroke_advisor.schema import parse_profile, profiles_to_frame
    from stroke_advisor.web import charts

    full = parse_profile(PROFILE)
    risk = float(engine.predict_proba(full))
    assert charts.gaps(engine, full, risk) is None                               # đủ thông tin: không có bảng

    sparse = parse_profile({**PROFILE, "bmi": None, "smoking_status": "Unknown", "hypertension": 0, "diabetes": "no"})
    risk = float(engine.predict_proba(sparse))
    found = charts.gaps(engine, sparse, risk, unstated=["hypertension", "diabetes"])
    by_name = {row["name"]: row for row in found["rows"]}
    assert set(by_name) == {"bmi", "smoking_status", "hypertension", "diabetes"}
    assert not any(name in by_name for name in ENVIRONMENT_FEATURES)
    assert by_name["hypertension"]["now_text"] == "Không ghi, tạm coi là Không"
    assert [item["value_text"] for item in by_name["hypertension"]["alternatives"]] == ["Có"]
    assert [item["value_text"] for item in by_name["diabetes"]["alternatives"]] == ["Tiền đái tháo đường", "Có"]
    assert [item["value_text"] for item in by_name["smoking_status"]["alternatives"]] == [
        "Chưa bao giờ hút", "Đã bỏ thuốc", "Đang hút"]
    assert by_name["bmi"]["now_text"] == "Bỏ trống" and len(by_name["bmi"]["alternatives"]) == 2
    assert all(row["how"] for row in found["rows"])

    expected = float(engine.predict_proba_frame(profiles_to_frame([{**sparse, "hypertension": 1}]))[0])
    shown = by_name["hypertension"]["alternatives"][0]
    assert shown["risk_text"] == service.pct(expected) and shown["band"] == engine.risk_band(expected)
    assert math.isclose(by_name["hypertension"]["reach"], abs(expected - risk))
    # Mục có thể đổi nhóm đứng trước; trong mỗi phần, mục làm con số lệch nhiều hơn đứng trước.
    order = [(not row["band_changed"], -row["reach"]) for row in found["rows"]]
    assert order == sorted(order)
    assert found["decisive"] == [row["label"] for row in found["rows"] if row["band_changed"]]
    assert found["labels"] == [row["label"] for row in found["rows"]]
    assert ("đủ sức đổi nhóm" in found["summary"]) == bool(found["decisive"])

    # Trên trang: hồ sơ gửi thiếu bệnh nền (như từ API hay từ ảnh) có bảng; biểu mẫu khai đủ thì không.
    minimal = admin.post("/cham-nhanh", data={"csrf": csrf(admin), "age": "62", "gender": "Male", "action": "score"})
    assert 'class="table table--gaps"' in minimal.text and "Hồ sơ còn thiếu gì" in minimal.text
    complete = admin.post("/cham-nhanh", data={**{name: str(value) for name, value in PROFILE.items()},
                                               "csrf": csrf(admin), "action": "score"})
    assert 'class="table table--gaps"' not in complete.text and "Không thiếu mục cá nhân nào" in complete.text


# --- Bộ ngưỡng theo quần thể: chọn khi tạo đợt khám -------------------------------------------------------------
@pytest.fixture()
def sets_admin(tmp_path, engine_with_sets) -> TestClient:
    """Quản trị trên một ứng dụng chạy engine có bộ ngưỡng cho người đang đi làm."""
    application = create_app(Settings(database=tmp_path / "bo-nguong.db", webfonts=False), engine=engine_with_sets)
    application.state.db.create_user(ADMIN_NAME, "Quản trị thử", storage.ROLE_ADMIN, ADMIN_PASSWORD, must_change=False)
    client = TestClient(application)
    assert login(client, ADMIN_NAME, ADMIN_PASSWORD).status_code == 303
    return client


def flagged_rows(client: TestClient, url: str) -> list:
    with client.app.state.db.connect() as conn:
        return conn.execute("SELECT risk, band, flagged FROM people WHERE campaign_id = ? AND ok = 1",
                            (int(url.rsplit("/", 1)[1]),)).fetchall()


def test_engine_with_one_threshold_set_offers_no_choice(admin):
    assert 'id="nguong"' not in admin.get("/dot-kham/moi").text
    url = import_demo(admin)
    assert campaign_row(admin, url)["population"] == "all"
    assert 'data-population="all"' in admin.get(url).text


def test_new_campaign_uses_the_employed_set_unless_told_otherwise(sets_admin, engine_with_sets):
    openpyxl = pytest.importorskip("openpyxl")
    sets = engine_with_sets.threshold_sets
    form = sets_admin.get("/dot-kham/moi").text
    assert 'id="nguong"' in form and re.search(r'value="employed" checked', form)
    assert "Người đang đi làm (khuyên dùng" in form and 'value="all">' in form

    working = import_demo(sets_admin, "Đợt người đang đi làm")
    row = campaign_row(sets_admin, working)
    assert row["population"] == "employed"
    assert (row["threshold_screening"], row["threshold_high"]) == (sets["employed"]["screening"], sets["employed"]["high"])
    # Nhóm, dấu mời và con số hiển thị (%, làm tròn không vượt ngưỡng) đều theo đúng bộ của đợt.
    screening, high = (round(sets["employed"][key] * 100, 1) for key in ("screening", "high"))
    for risk, band, flagged in flagged_rows(sets_admin, working):
        assert bool(flagged) == (risk >= screening) and (band == "high") == (risk >= high)

    response = sets_admin.post("/dot-kham/moi", data={"csrf": csrf(sets_admin), "demo": "1", "name": "Đợt bộ chung",
                                                      "population": "all"}, follow_redirects=False)
    everyone = response.headers["location"]
    assert campaign_row(sets_admin, everyone)["threshold_screening"] == sets["all"]["screening"]
    assert sum(r["flagged"] for r in flagged_rows(sets_admin, working)) >= sum(
        r["flagged"] for r in flagged_rows(sets_admin, everyone))

    page = sets_admin.get(working).text
    assert 'data-population="employed"' in page and "Ngưỡng cho người đang đi làm" in page
    assert "Ngưỡng chung cho mọi người trưởng thành" in sets_admin.get(everyone).text
    first = person_ids(page)[0]
    assert sets_admin.get(f"/nguoi/{first}").status_code == 200
    assert "Ngưỡng cho người đang đi làm" in sets_admin.get(f"/nguoi/{first}/bao-cao").text
    assert sets_admin.get(working + "/phan-tich").status_code == 200
    workbook = openpyxl.load_workbook(io.BytesIO(sets_admin.get(working + "/tai-ve?dinh_dang=xlsx").content))
    notes = {row[0].value: row[1].value for row in workbook["Ghi chú"].iter_rows(min_row=2)}
    assert notes["Bộ ngưỡng"].startswith("Ngưỡng cho người đang đi làm")

    # Lựa chọn lạ không làm hỏng đợt: rơi về bộ khuyên dùng.
    odd = sets_admin.post("/dot-kham/moi", data={"csrf": csrf(sets_admin), "demo": "1", "name": "Đợt lạ",
                                                 "population": "khong-co"}, follow_redirects=False)
    assert campaign_row(sets_admin, odd.headers["location"])["population"] == "employed"


def test_replacing_the_file_keeps_the_threshold_set_of_the_campaign(sets_admin, engine_with_sets):
    frame = batch.demo_frame(engine_with_sets, 20, working_age=True)
    created = upload(sets_admin, "/dot-kham/moi", as_csv(frame), name="Đợt bộ chung", population="all")
    assert created.status_code == 303
    url = created.headers["location"]
    replaced = upload(sets_admin, url + "/thay-tep", as_csv(frame.head(15)))
    assert replaced.status_code == 303, replaced.text[:300]
    row = campaign_row(sets_admin, url)
    assert row["population"] == "all" and row["n_total"] == 15
    assert row["threshold_screening"] == engine_with_sets.threshold_sets["all"]["screening"]


def test_old_campaigns_keep_the_general_set(tmp_path, engine_with_sets):
    import sqlite3

    path = tmp_path / "cu.db"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE campaigns (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
        conn.execute("INSERT INTO campaigns (name) VALUES ('Đợt cũ')")
    storage.Database(path)
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT population FROM campaigns").fetchone()[0] == "all"


def test_criteria_page_compares_the_two_threshold_sets(sets_admin, admin):
    page = sets_admin.get("/tieu-chi").text
    assert 'id="nguong-di-lam"' in page and "data-populations" in page and "vì sao" in page
    assert "Người đang đi làm" in page and "Mọi người trưởng thành" in page
    assert 'id="nguong-di-lam"' not in admin.get("/tieu-chi").text       # engine chỉ có một bộ


def test_api_scores_with_the_chosen_threshold_set(sets_admin, engine_with_sets):
    created = sets_admin.post("/tai-khoan/khoa-api", data={"csrf": csrf(sets_admin), "label": "Nhân sự"})
    headers = {"Authorization": "Bearer " + re.search(r'id="new-key">([^<]+)<', created.text).group(1)}
    api = TestClient(sets_admin.app)
    sets = engine_with_sets.threshold_sets
    general = api.post("/api/v1/score", json={"profiles": [PROFILE]}, headers=headers).json()
    working = api.post("/api/v1/score", json={"profiles": [PROFILE], "population": "employed"}, headers=headers).json()
    assert general["population"] == "all" and working["population"] == "employed"
    assert working["thresholds_percent"]["screening"] == round(sets["employed"]["screening"] * 100, 2)
    assert general["results"][0]["risk_percent"] == working["results"][0]["risk_percent"]   # con số không đổi
    wrong = api.post("/api/v1/score", json={"profiles": [PROFILE], "population": "khong-co"}, headers=headers)
    assert wrong.status_code == 422 and "employed" in wrong.json()["detail"]
    import_demo(sets_admin)
    listed = api.get("/api/v1/campaigns", headers=headers).json()["campaigns"]
    assert listed[0]["population"] == "employed"


def test_the_app_grades_itself_on_the_lists_it_is_given(admin):
    """Danh sách có ghi ai từng đột quỵ thì trang Phân tích và trang Tiêu chí nói phần mềm gặp được mấy người trong số họ."""
    empty = admin.get("/tieu-chi").text
    assert "chưa danh sách nào ghi ai từng đột quỵ" in empty
    save_one = admin.post("/cham-nhanh", data={"csrf": csrf(admin), "action": "save", "dong_y": "1", "label": "Bà Tư", "age": "70", "gender": "Female", "prior_stroke": "1"}, follow_redirects=False)
    assert save_one.status_code == 303 and "chưa danh sách nào" in admin.get("/tieu-chi").text          # nhập tay thì không phải một danh sách
    rows = [{**PROFILE, "ma_nv": f"NV{i}", "age": 30 + i % 40, "hypertension": int(i % 7 == 0), "Tiền sử đột quỵ": "Có" if i % 20 == 0 else ""} for i in range(100)]
    url = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(rows)), name="Đợt có tiền sử").headers["location"].split("?")[0]
    page = admin.get(url + "/phan-tich").text
    assert re.search(r"phần mềm gặp \d trong 5 người từng đột quỵ", page) and "5 người là quá ít để kết luận, cần 100" in page
    again = [{**row, "age": row["age"] + 1} for row in rows]                 # khám lại năm sau: vẫn những người đó
    upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(again)), name="Năm sau")
    whole = admin.get("/tieu-chi").text
    assert "Ở đây mới có 5 người từng đột quỵ. Cần 100 để kết luận." in whole and "100 người trong 1 danh sách" in whole
    others = [{**row, "ma_nv": f"KH{i}"} for i, row in enumerate(rows)]
    upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(others)), name="Nơi khác")
    assert "Ở đây mới có 10 người từng đột quỵ" in admin.get("/tieu-chi").text
    plain = [{key: value for key, value in row.items() if key != "Tiền sử đột quỵ"} for row in rows]
    other = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(plain)), name="Không ghi tiền sử").headers["location"].split("?")[0]
    assert "tu-cham" not in admin.get(other + "/phan-tich").text


def test_large_counts_are_easy_to_read_and_agree(admin):
    """Dòng đầu trang Phân tích và việc đầu tiên nói cùng một số người được mời, có dấu chấm ngăn hàng nghìn."""
    rows = [{"age": 60, "gender": "Nam", "Tiền sử đột quỵ": "Có" if i == 0 else ""} for i in range(1200)]
    rows[0]["age"] = 18
    url = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(rows)), name="Đợt đông người").headers["location"].split("?")[0]
    page = admin.get(url + "/phan-tich").text
    invited = re.search(r"<strong>([\d.]+) người được mời khám</strong>", page).group(1)
    assert "trong 1.200 người" in page and f"Mời khám chuyên sâu {invited} người" in page and "ai đã từng đột quỵ trước, rồi nhóm Cao" in page
    assert f"<strong>{invited} người được mời</strong>" in admin.get(url).text
