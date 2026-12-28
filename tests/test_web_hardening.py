"""Các lỗ hổng và lỗi tìm thấy khi rà soát bản 2.0: mỗi bài giữ cho một lỗi không quay lại."""

from __future__ import annotations

import io
import re

import pandas as pd
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("multipart")

from fastapi.testclient import TestClient  # noqa: E402

from stroke_advisor import batch  # noqa: E402
from stroke_advisor.prediction_engine import shown_percent  # noqa: E402
from stroke_advisor.web import app as web_app  # noqa: E402
from stroke_advisor.web import security  # noqa: E402

from test_web import (  # noqa: E402, F401  (app, admin: fixture dùng chung với test_web)
    ADMIN_NAME,
    ADMIN_PASSWORD,
    PROFILE,
    admin,
    app,
    create_staff,
    csrf,
    import_demo,
    login,
    person_ids,
    upload,
)


def _people(client: TestClient, url: str, **query: str) -> list[str]:
    return person_ids(client.get(url, params=query).text)


def _upload_frame(admin: TestClient, frame: pd.DataFrame, name: str) -> str:
    response = upload(admin, "/dot-kham/moi", frame.to_csv(index=False).encode("utf-8-sig"), name=name)
    assert response.status_code == 303, response.text[:400]
    return response.headers["location"]


# --- Đăng nhập ---------------------------------------------------------------------------------------
def test_guesses_on_other_names_do_not_lock_everyone_behind_one_address(app):
    """Cả phòng làm việc dùng chung một địa chỉ IP: vài lần gõ sai của người khác không chặn quản trị."""
    client = TestClient(app)
    for index in range(6):
        assert login(client, f"khong-co-{index}", "sai-mat-khau").status_code == 401
    assert login(client, ADMIN_NAME, ADMIN_PASSWORD).status_code == 303
    with app.state.db.connect() as conn:
        details = [row["detail"] for row in conn.execute("SELECT detail FROM audit WHERE action = 'dang_nhap_sai'")]
    assert details and not any("khong-co" in detail for detail in details)      # chữ gõ vào ô tên không bị ghi lại


def test_one_address_is_still_throttled_after_many_failures(app):
    client = TestClient(app)
    for index in range(security.IP_LIMIT):
        login(client, f"ten-{index}", "sai-mat-khau")
    assert login(client, ADMIN_NAME, ADMIN_PASSWORD).status_code == 429


def test_unknown_names_cost_a_password_hash_like_real_ones(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(security, "verify_password", lambda password, stored: calls.append(stored) or False)
    security.waste_password_check("bat-ky")
    assert len(calls) == 1 and calls[0].startswith("scrypt$")


def test_current_password_guessing_on_the_account_page_is_throttled(admin):
    for _ in range(5):
        response = admin.post("/tai-khoan/mat-khau", data={"csrf": csrf(admin), "current": "sai", "new": "x", "again": "x"})
        assert response.status_code == 400
    blocked = admin.post("/tai-khoan/mat-khau", data={"csrf": csrf(admin), "current": ADMIN_PASSWORD,
                                                       "new": "Mat-khau-moi-2026", "again": "Mat-khau-moi-2026"})
    assert blocked.status_code == 429


def test_csrf_token_changes_at_login_and_an_empty_cookie_is_replaced(app):
    client = TestClient(app)
    before = csrf(client)
    assert login(client, ADMIN_NAME, ADMIN_PASSWORD).status_code == 303
    after = client.cookies.get("sa_csrf")
    assert after and after != before
    fresh = TestClient(app).get("/dang-nhap", headers={"cookie": "sa_csrf="})
    assert re.search(r"sa_csrf=[^;]+;", fresh.headers.get("set-cookie", ""))      # ô rỗng được cấp mã mới


def test_new_usernames_are_plain_ascii(admin):
    for name in ("quаntri", "nguyễn", "ten có dấu cách"):                        # "а" thứ hai là chữ Kirin
        response = admin.post("/quan-tri/nguoi-dung", data={"csrf": csrf(admin), "username": name,
                                                             "full_name": "Thử", "role": "staff"})
        assert "chỉ gồm chữ không dấu" in response.text, name


def test_admin_reset_cuts_off_api_keys_and_the_api_respects_must_change(app, admin):
    password = create_staff(admin)
    staff = TestClient(app)
    login(staff, "ytecongty", password)
    staff.post("/tai-khoan/mat-khau", data={"csrf": csrf(staff), "current": password,
                                             "new": "Nhan-vien-y-te-2026", "again": "Nhan-vien-y-te-2026"})
    created = staff.post("/tai-khoan/khoa-api", data={"csrf": csrf(staff), "label": "Phần mềm nhân sự"})
    key = re.search(r'id="new-key">([^<]+)<', created.text).group(1)
    headers = {"Authorization": f"Bearer {key}"}
    api = TestClient(app)
    assert api.get("/api/v1/campaigns", headers=headers).status_code == 200
    with app.state.db.connect() as conn:
        staff_id = conn.execute("SELECT id FROM users WHERE username = 'ytecongty'").fetchone()[0]
    admin.post(f"/quan-tri/nguoi-dung/{staff_id}/dat-lai", data={"csrf": csrf(admin)})
    assert api.get("/api/v1/campaigns", headers=headers).status_code == 401           # khoá cũ đã bị thu hồi


# --- Kích thước, hạn mức, số quá lớn --------------------------------------------------------------------
def test_oversized_bodies_are_refused_before_login(app):
    client = TestClient(app)
    big_form = client.post("/dang-nhap", content=b"a" * (400 * 1024),
                           headers={"content-type": "application/x-www-form-urlencoded"})
    assert big_form.status_code == 413
    big_api = client.post("/api/v1/score", content=b"{" + b" " * (5 * 1024 * 1024) + b"}",
                          headers={"content-type": "application/json"})
    assert big_api.status_code == 413
    assert web_app.body_limit("/dot-kham/moi") > web_app.MAX_UPLOAD_BYTES        # tệp 20 MB vẫn qua được


def test_huge_numbers_in_links_are_not_found_rather_than_a_server_error(admin):
    url = import_demo(admin)
    assert admin.get("/nguoi/99999999999999999999").status_code == 404
    assert admin.get(url, params={"trang": "100000000000000000000"}).status_code == 404


def test_photo_reading_has_an_hourly_allowance(app, admin):
    from stroke_advisor import record_reader

    calls: list[int] = []

    def fake_reader(images):
        calls.append(len(images))
        raise record_reader.ReaderError("Ảnh thử, không đọc.")

    app.state.read_record = fake_reader
    app.state.reader_status = lambda: (True, "Sẵn sàng.")
    images = [("anh", (f"t{index}.jpg", b"\xff\xd8\xff anh", "image/jpeg")) for index in range(4)]
    statuses = [admin.post("/cham-nhanh/anh", data={"csrf": csrf(admin), "consent": "1"}, files=images).status_code
                for _ in range(web_app.PHOTO_PAGES_PER_HOUR // 4 + 1)]
    assert statuses[-1] == 429 and set(statuses[:-1]) == {422}
    assert sum(calls) == web_app.PHOTO_PAGES_PER_HOUR                             # lần vượt hạn mức không gọi bộ đọc


# --- Đợt khám: tìm kiếm, trạng thái, xuất tệp ------------------------------------------------------------
def test_exports_never_contain_spreadsheet_formulas(admin):
    openpyxl = pytest.importorskip("openpyxl")
    frame = pd.DataFrame([{"Mã": "NV01", "Họ tên": '=HYPERLINK("http://vi-du.example/?x="&A2,"Bấm")',
                           "Tuổi": 50, "Giới tính": "Nam", "Ghi chú": "=1+1"}])
    url = _upload_frame(admin, frame, "Thử công thức")
    workbook = openpyxl.load_workbook(io.BytesIO(admin.get(url + "/tai-ve?dinh_dang=xlsx").content))
    cells = [cell for sheet in workbook.worksheets for row in sheet.iter_rows() for cell in row]
    assert not [cell.coordinate for cell in cells if cell.data_type == "f"]
    assert any(cell.value == "=1+1" for cell in cells)                            # vẫn đọc được, nhưng là chữ
    text = admin.get(url + "/tai-ve?dinh_dang=csv").content.decode("utf-8-sig")
    assert "'=HYPERLINK" in text and "'=1+1" in text
    assert "Ghi chú (tệp gốc)" in text                                            # cột của doanh nghiệp không bị bỏ


def test_a_users_own_note_column_is_kept_but_an_old_result_file_is_replaced(engine):
    own = pd.DataFrame([{"Tuổi": 50, "Giới tính": "Nam", "Ghi chú": "dị ứng penicillin"}])
    table = batch.score_frame(engine, own, explain=False).table
    assert table["Ghi chú (tệp gốc)"].tolist() == ["dị ứng penicillin"]
    old = pd.DataFrame([{"Tuổi": 50, "Giới tính": "Nam", "Nguy cơ (%)": 3.1, "Ghi chú": "cũ"}])
    assert "Ghi chú (tệp gốc)" not in batch.score_frame(engine, old, explain=False).table.columns


def test_search_matches_values_without_accents_and_takes_wildcards_literally(admin):
    frame = pd.DataFrame([{"Mã": "NV01", "Họ tên": "NGUYỄN VĂN AN", "Tuổi": 50, "Giới tính": "Nam", "Phòng": "Kế toán"},
                          {"Mã": "NV02", "Họ tên": "Trần Thị Bình", "Tuổi": 45, "Giới tính": "Nữ", "Phòng": "Kho"}])
    url = _upload_frame(admin, frame, "Thử tìm kiếm")
    assert len(_people(admin, url, q="nguyen van")) == 1
    assert len(_people(admin, url, q="ke toan")) == 1                              # giá trị của cột thêm
    for literal in ("%", "_", '"', "Phòng"):                                       # ký tự đại diện, tên cột
        assert _people(admin, url, q=literal) == [], literal


def test_saving_on_a_row_that_could_not_be_scored_is_refused(admin, app):
    frame = pd.DataFrame([{"Mã": "NV01", "Tuổi": 50, "Giới tính": "Nam"}, {"Mã": "NV02", "Tuổi": "", "Giới tính": "Nam"}])
    url = _upload_frame(admin, frame, "Thử dòng lỗi")
    with app.state.db.connect() as conn:
        bad = conn.execute("SELECT id FROM people WHERE campaign_id = ? AND ok = 0",
                           (int(url.rsplit("/", 1)[1]),)).fetchone()[0]
    response = admin.post(f"/nguoi/{bad}", data={"csrf": csrf(admin), "status": "da_moi"}, follow_redirects=False)
    assert response.status_code == 400 and "lỗi dữ liệu" in response.text


def test_api_refuses_an_unknown_status_filter(admin, app):
    url = import_demo(admin)
    created = admin.post("/tai-khoan/khoa-api", data={"csrf": csrf(admin), "label": "Thử"})
    key = re.search(r'id="new-key">([^<]+)<', created.text).group(1)
    response = TestClient(app).get(f"/api/v1/campaigns/{url.rsplit('/', 1)[1]}/people", params={"status": "khong-co"},
                                   headers={"Authorization": f"Bearer {key}"})
    assert response.status_code == 422


def test_an_api_error_says_where_and_never_repeats_the_values(admin, app):
    """Số vô cực trong JSON từng làm máy chủ báo lỗi 500; câu báo lỗi cũng không được nhắc lại thông tin của bệnh nhân."""
    created = admin.post("/tai-khoan/khoa-api", data={"csrf": csrf(admin), "label": "Thử"})
    key = re.search(r'id="new-key">([^<]+)<', created.text).group(1)
    api = TestClient(app, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    for body in ('{"profiles": Infinity}', '{"profiles": NaN}', '{"profiles": {"name": "Nguyễn Thị Lan", "age": 1e999}}'):
        answer = api.post("/api/v1/score", content=body.encode())
        assert answer.status_code == 422 and answer.json()["errors"][0]["loc"][-1] == "profiles", answer.text[:200]
        assert "Lan" not in answer.text and "input" not in answer.json()["errors"][0]


# --- Đọc tệp --------------------------------------------------------------------------------------------
def test_birth_dates_in_mixed_formats_are_all_read():
    from datetime import date

    frame = pd.DataFrame({"Ngày sinh": ["15/03/1975", "1975-03-15", "03/15/1975", "1975", "31/02/1975"],
                          "Giới tính": ["Nam"] * 5})
    assert batch.fill_age(frame, today=date(2026, 12, 8))["Tuổi"].tolist() == [51, 51, 51, 51, None]


def test_unicode_text_files_from_excel_and_stray_nul_bytes_are_read():
    text = "Mã\tTuổi\tGiới tính\nA1\t40\tNam\n"
    table = batch.read_table(b"\xff\xfe" + text.encode("utf-16-le"), "danh-sach.txt")
    assert table.columns.tolist() == ["Mã", "Tuổi", "Giới tính"] and table.iloc[0]["Mã"] == "A1"
    assert batch.read_table("Mã,Tuổi,Giới tính\nA\x001,40,Nam\n".encode(), "x.csv").iloc[0]["Mã"] == "A1"


def test_files_over_the_row_limit_are_refused_without_reading_them_whole(monkeypatch):
    monkeypatch.setattr(batch, "MAX_ROWS", 10)
    monkeypatch.setattr(batch, "SPARE_ROWS", 5)
    read, real = [], pd.read_csv
    monkeypatch.setattr(batch.pd, "read_csv", lambda *args, **how: read.append(real(*args, **how)) or read[-1])
    people = lambda count: ("Tuổi,Giới tính\n" + "".join(f"{40 + index % 20},Nam\n" for index in range(count))).encode()  # noqa: E731
    with pytest.raises(batch.BatchError, match="giới hạn"):
        batch.read_table(people(5000), "x.csv")
    assert read and all(len(frame) == 15 for frame in read)                        # 5.000 dòng nhưng chỉ đọc quá giới hạn 5 dòng
    table = batch.read_table(people(12), "x.csv")
    assert len(table) == 12
    with pytest.raises(batch.BatchError, match="giới hạn"):
        batch.score_frame(None, table)


# --- Con số hiển thị --------------------------------------------------------------------------------------
def test_shown_risk_never_contradicts_the_band():
    cuts = {"screening": 0.03486, "high": 0.07771}
    assert shown_percent(0.0347, cuts) == 3.4                                       # nhóm Thấp không hiện "3,5%"
    assert shown_percent(0.03486, cuts) == 3.5 and shown_percent(0.0776, cuts) == 7.7
    assert shown_percent(0.0123, cuts) == 1.2 and shown_percent(0.25, cuts) == 25.0


def test_profile_scored_alone_and_in_a_list_show_the_same_number(engine):
    single = engine.assess(PROFILE)
    table = batch.score_frame(engine, pd.DataFrame([PROFILE]), explain=False).table
    assert table.loc[0, "risk_percent"] == single.shown_percent
    assert single.risk_text == f"{single.shown_percent:.1f}%".replace(".", ",")


def test_the_browser_finds_the_icon_on_pages_without_html(app):
    """Mở một trang JSON thì trình duyệt tự xin /favicon.ico; không có thì bảng lỗi của trình duyệt báo 404."""
    answer = TestClient(app).get("/favicon.ico")
    assert answer.status_code == 200 and answer.headers["content-type"].startswith("image/svg+xml") and answer.text.lstrip().startswith("<svg")


def test_static_files_travel_packed_and_pages_do_not(app):
    """Hình 3D phải mở nhanh trên điện thoại; trang HTML thì không nén, vì có mã bảo vệ biểu mẫu trong đó."""
    import gzip

    from fastapi.testclient import TestClient

    from stroke_advisor.demo_page import MECHANISM_DIR

    with TestClient(app) as client:
        sent = 0
        for name in ("three.slim.min.js", "anatomy.js", "body.js"):
            whole = (MECHANISM_DIR / name).read_bytes()
            with client.stream("GET", f"/static/mechanism/{name}", headers={"accept-encoding": "gzip"}) as answer:
                raw = b"".join(answer.iter_raw())
            assert answer.headers["content-encoding"] == "gzip" and gzip.decompress(raw) == whole and int(answer.headers["content-length"]) == len(raw)
            assert "javascript" in answer.headers["content-type"] and answer.headers["vary"] == "Accept-Encoding" and answer.headers["cache-control"] == "no-cache"
            again = client.get(f"/static/mechanism/{name}", headers={"if-none-match": answer.headers["etag"]})
            assert again.status_code == 304 and not again.content                                       # đã có sẵn trên máy thì không tải lại
            plain = client.get(f"/static/mechanism/{name}", headers={"accept-encoding": "identity"})
            assert "content-encoding" not in plain.headers and plain.content == whole
            sent += len(raw)
        assert sent < 1_600_000                                                                          # khớp với dòng "khoảng 1,5 MB" người xem thấy lúc chờ
        assert client.get("/static/app.css?v=1").headers["cache-control"].endswith("immutable")
        page = client.get("/co-che", headers={"accept-encoding": "gzip"})
        assert page.status_code == 200 and "content-encoding" not in page.headers and page.headers["cache-control"] == "no-store"
        part = client.get("/static/mechanism/body.js", headers={"range": "bytes=0-9", "accept-encoding": "gzip"})
        assert "content-encoding" not in part.headers and part.content[:10] == (MECHANISM_DIR / "body.js").read_bytes()[:10]
        assert client.get("/static/khong-co.js").status_code == 404


def test_a_damaged_model_file_stops_the_web_with_a_clear_answer(tmp_path, monkeypatch):
    """Tệp mô hình sai dấu thì máy chủ trả lời 503 và nói phải làm gì, không báo "Lỗi máy chủ" chung chung."""
    from stroke_advisor import prediction_engine

    broken = tmp_path / "prediction_engine.joblib"
    broken.write_bytes(b"tai thieu")
    prediction_engine.seal_of(broken).write_text(f"{'0' * 64}  {broken.name}\n", encoding="utf-8")
    real = prediction_engine.PredictionEngine.load
    monkeypatch.setattr(web_app.PredictionEngine, "load", lambda: real(broken))
    with TestClient(web_app.create_app(web_app.Settings(database=tmp_path / "thu.db"))) as client:
        answer = client.get("/api/v1/health")
        assert answer.status_code == 503 and "không khớp mã SHA-256" in answer.json()["detail"] and "Tải lại từ GitHub" in answer.json()["detail"]


def test_a_broken_model_does_not_leave_a_half_made_demo(tmp_path, monkeypatch):
    """Mở thử lần đầu mà mô hình hỏng: lần sau phải tạo lại được từ đầu, không mở ra một nơi trống không có đợt khám nào."""
    from stroke_advisor import prediction_engine
    from stroke_advisor.web import __main__ as web_cli

    def broken():
        raise prediction_engine.WrongModelFile("sai dấu")

    monkeypatch.setattr(prediction_engine.PredictionEngine, "load", broken)
    with pytest.raises(prediction_engine.WrongModelFile):
        web_cli.create_demo(tmp_path / "thu.db")
    assert not list(tmp_path.iterdir())
