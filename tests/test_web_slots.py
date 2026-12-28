"""Số suất khám trên web: đúng chừng ấy người được mời, suất trống sang người kế tiếp, và không ai bị giấu đi."""

from __future__ import annotations

import io
import sqlite3

import pandas as pd
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("multipart")

from fastapi.testclient import TestClient  # noqa: E402

from stroke_advisor import batch, ceiling, goal  # noqa: E402
from stroke_advisor.web import db as storage  # noqa: E402
from stroke_advisor.web import service  # noqa: E402
from stroke_advisor.web.app import Settings, create_app  # noqa: E402

from test_web import (  # noqa: E402, F401  (app, admin, sets_admin: fixture dùng chung với test_web)
    PROFILE,
    admin,
    app,
    as_csv,
    campaign_row,
    csrf,
    import_demo,
    person_ids,
    sets_admin,
    upload,
)
from test_goal import evidence, sample_splits  # noqa: E402, F401


def plan(client: TestClient, url: str) -> list[sqlite3.Row]:
    """Người đã chấm của một đợt theo thứ tự mời, kèm dấu ``in_plan``."""
    with client.app.state.db.connect() as conn:
        return conn.execute("SELECT * FROM people WHERE campaign_id = ? AND ok = 1 ORDER BY prior_stroke DESC, risk DESC,"
                            " row_no", (int(url.rsplit("/", 1)[1]),)).fetchall()


def invited(client: TestClient, url: str) -> list[int]:
    return [row["id"] for row in plan(client, url) if row["in_plan"]]


def set_slots(client: TestClient, url: str, value: str):
    return client.post(url + "/suat-kham", data={"csrf": csrf(client), "so_suat": value}, follow_redirects=False)


def set_status(client: TestClient, url: str, ids: list[int], status: str) -> None:
    response = client.post(url + "/trang-thai", data={"csrf": csrf(client), "ids": ids, "status": status},
                           follow_redirects=False)
    assert response.status_code == 303, response.text[:300]


# --- Ai được mời ---------------------------------------------------------------------------------
def test_without_slots_everyone_above_the_threshold_is_invited(admin):
    url = import_demo(admin)
    rows = plan(admin, url)
    assert campaign_row(admin, url)["slots"] is None
    assert [row["in_plan"] for row in rows] == [row["flagged"] for row in rows] and 0 < sum(r["in_plan"] for r in rows) < 50
    page = admin.get(url).text
    assert "Có bao nhiêu suất khám chuyên sâu?" in page and "Hết người vượt ngưỡng" in page
    assert "Bỏ số suất" not in page


def test_slots_pick_exactly_that_many_people_from_the_top(admin):
    url = import_demo(admin)
    order = [row["id"] for row in plan(admin, url)]
    flagged = sum(row["flagged"] for row in plan(admin, url))
    for slots in (1, 7, flagged + 5):
        response = set_slots(admin, url, str(slots))
        assert response.status_code == 303 and response.headers["location"].startswith(url + "?tb=suat-kham")
        assert invited(admin, url) == order[:slots]
    page = admin.get(url).text                                     # nhiều suất hơn số người vượt ngưỡng: vẫn mời đủ suất
    assert f"{flagged + 5} trong 50 người được mời" in page and "chưa có suất" not in page
    assert "được mời vì đợt này còn suất khám" in admin.get(f"/nguoi/{order[flagged + 4]}").text

    set_slots(admin, url, "4")
    page = admin.get(url).text
    assert "Hết 4 suất. Người bên dưới chưa được mời" in page
    assert f"{flagged - 4} người vượt ngưỡng chưa có suất" in page and "không có nghĩa là an toàn" in page
    left_out = person_ids(admin.get(url, params={"nhom": "left_out"}).text)
    assert [int(pid) for pid in left_out] == order[4:flagged]
    assert [int(pid) for pid in person_ids(admin.get(url, params={"nhom": "plan"}).text)] == order[:4]
    assert "nhưng chưa có suất trong đợt này" in admin.get(f"/nguoi/{order[flagged - 1]}").text

    set_slots(admin, url, "")                                      # để trống: quay về mời theo ngưỡng
    assert campaign_row(admin, url)["slots"] is None and invited(admin, url) == order[:flagged]
    set_slots(admin, url, "1.200")                                 # nhiều suất hơn cả danh sách
    assert campaign_row(admin, url)["slots"] == 1200 and invited(admin, url) == order
    for bad in ("0", "-3", "1.5", "mười", "1e3", "٣"):
        assert set_slots(admin, url, bad).status_code == 400, bad
    assert campaign_row(admin, url)["slots"] == 1200
    assert admin.post(url + "/suat-kham", data={"csrf": "sai", "so_suat": "3"}).status_code == 400


def test_a_declined_slot_goes_to_the_next_person(admin):
    url = import_demo(admin)
    order = [row["id"] for row in plan(admin, url)]
    set_slots(admin, url, "3")
    set_status(admin, url, [order[1]], service.STATUS_DECLINED)
    assert invited(admin, url) == [order[0], order[2], order[3]]
    page = admin.get(url).text
    assert "1 người không tham gia, suất đã sang người kế tiếp" in page
    with admin.app.state.db.connect() as conn:
        campaign_id = int(url.rsplit("/", 1)[1])
        assert service.exam_progress(conn, campaign_id) == {"total": 3, "examined": 0, "declined": 1, "waiting": 3}
    # Bác sĩ thấy đúng ba người; ghi "không đến" ở phiếu khám cũng nhường suất.
    exam = admin.get(url + "/kham").text
    assert "Chờ khám 3" in exam and "3 người đứng đầu danh sách, đủ số suất" in exam and f'href="/kham/{order[1]}"' not in exam
    admin.post(f"/kham/{order[0]}", data={"csrf": csrf(admin), "viec": "vang"})
    assert invited(admin, url) == [order[2], order[3], order[4]]
    set_status(admin, url, [order[1]], service.STATUS_NEW)         # người đó đổi ý: lấy lại suất
    assert invited(admin, url) == [order[1], order[2], order[3]]
    analysis = admin.get(url + "/phan-tich").text
    assert "Mời khám chuyên sâu 3 người đứng đầu danh sách, đủ 3 suất" in analysis


def test_inviting_everyone_at_once_touches_only_the_plan(admin):
    url = import_demo(admin)
    order = [row["id"] for row in plan(admin, url)]
    set_slots(admin, url, "5")
    set_status(admin, url, [order[0]], service.STATUS_EXAMINED)
    response = admin.post(url + "/ghi-da-moi", data={"csrf": csrf(admin)}, follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"].endswith("tb=da-ghi-moi")
    status = {row["id"]: row["status"] for row in plan(admin, url)}
    assert status[order[0]] == service.STATUS_EXAMINED                       # đã khám thì không bị ghi lùi về đã mời
    assert {status[pid] for pid in order[1:5]} == {service.STATUS_INVITED}
    assert {status[pid] for pid in order[5:]} == {service.STATUS_NEW}
    assert "là đã mời</button>" not in admin.get(url).text                    # không còn ai để ghi
    assert "người trong diện mời" in admin.get("/quan-tri/nhat-ky").text


def test_slots_can_be_given_when_the_list_is_uploaded(admin, engine):
    frame = batch.demo_frame(engine, 12, working_age=True)
    created = upload(admin, "/dot-kham/moi", as_csv(frame), name="Đợt có số suất", so_suat="4")
    assert created.status_code == 303, created.text[:300]
    url = created.headers["location"]
    assert campaign_row(admin, url)["slots"] == 4 and len(invited(admin, url)) == 4
    wrong = upload(admin, "/dot-kham/moi", as_csv(frame.head(6)), name="Đợt sai", so_suat="bốn")
    assert wrong.status_code == 400 and "Số suất khám phải là một số nguyên" in wrong.text and 'value="bốn"' in wrong.text
    # Thay tệp khi chưa ai được liên hệ: số suất giữ nguyên, diện mời tính lại trên danh sách mới.
    replaced = upload(admin, url + "/thay-tep", as_csv(frame.head(8)))
    assert replaced.status_code == 303 and campaign_row(admin, url)["slots"] == 4 and len(invited(admin, url)) == 4


# --- Người đã từng đột quỵ -------------------------------------------------------------------------
def test_people_with_a_known_stroke_come_first_whatever_their_score(admin):
    young = {**PROFILE, "age": 30, "hypertension": 0, "smoking_status": "never smoked", "high_cholesterol": "no", "bmi": 22.0}
    frame = pd.DataFrame([{**PROFILE, "Mã": "A1", "Tiền sử đột quỵ": "Không"}, {**young, "Mã": "A2", "Tiền sử đột quỵ": "Có"},
                          {**young, "Mã": "A3", "Tiền sử đột quỵ": ""}])
    url = upload(admin, "/dot-kham/moi", as_csv(frame), name="Đợt có tiền sử").headers["location"]
    rows = plan(admin, url)
    assert [row["code"] for row in rows] == ["A2", "A1", "A3"] and [row["in_plan"] for row in rows] == [1, 1, 0]
    assert rows[0]["risk"] < rows[1]["risk"]                        # con số thấp hơn vẫn đứng trước
    page = admin.get(url).text
    assert "Đã từng đột quỵ" in page and "1 người đã từng đột quỵ: mời trước" in page
    assert page.index(">A2<") < page.index(">A1<")
    set_slots(admin, url, "1")
    assert [row["code"] for row in plan(admin, url) if row["in_plan"]] == ["A2"]
    person = admin.get(f"/nguoi/{rows[0]['id']}").text
    assert "Hồ sơ ghi người này đã từng đột quỵ nên được mời trước" in person


# --- Tệp xuất và API ------------------------------------------------------------------------------
def test_exports_and_api_follow_the_plan(admin):
    openpyxl = pytest.importorskip("openpyxl")
    url = import_demo(admin)
    set_slots(admin, url, "6")
    order = [row["code"] for row in plan(admin, url)]
    book = openpyxl.load_workbook(io.BytesIO(admin.get(url + "/tai-ve?dinh_dang=xlsx&pham_vi=moi-kham").content))
    sheet = pd.DataFrame(book["Danh sách mời khám"].values)
    listed = sheet.iloc[1:].set_axis(sheet.iloc[0], axis=1)
    assert listed["Mã nhân viên"].tolist() == order[:6] and set(listed["Trong diện mời khám"]) == {"Có"}
    notes = {row[0].value: row[1].value for row in book["Ghi chú"].iter_rows(min_row=2)}
    assert notes["Diện mời khám"].startswith("6 người đứng đầu danh sách, theo 6 suất khám chuyên sâu")
    everyone = pd.read_csv(io.BytesIO(admin.get(url + "/tai-ve?dinh_dang=csv&pham_vi=tat-ca").content), encoding="utf-8-sig")
    assert (everyone["Trong diện mời khám"] == "Có").sum() == 6 and len(everyone) == 50

    created = admin.post("/tai-khoan/khoa-api", data={"csrf": csrf(admin), "label": "thử"})
    key = created.text.split('id="new-key">')[1].split("<")[0]
    headers = {"Authorization": f"Bearer {key}"}
    api = TestClient(admin.app)
    (campaign,) = api.get("/api/v1/campaigns", headers=headers).json()["campaigns"]
    assert (campaign["slots"], campaign["planned"], campaign["contacted"]) == (6, 6, 0)
    people = api.get(f"/api/v1/campaigns/{campaign['id']}/people?planned_only=true", headers=headers).json()
    assert people["total"] == 6 and [item["code"] for item in people["people"]] == order[:6]
    assert all(item["in_plan"] == 1 and item["prior_stroke"] == 0 for item in people["people"])


def test_employed_campaigns_do_not_quote_the_general_result(sets_admin):
    """Ghi chú của đợt người đang đi làm không kèm hiệu quả đo trên mọi người trưởng thành."""
    openpyxl = pytest.importorskip("openpyxl")
    working = import_demo(sets_admin, "Đợt đi làm")
    everyone = sets_admin.post("/dot-kham/moi", data={"csrf": csrf(sets_admin), "demo": "1", "name": "Đợt chung",
                                                      "population": "all"}, follow_redirects=False).headers["location"]
    rows = {}
    for url in (working, everyone):
        book = openpyxl.load_workbook(io.BytesIO(sets_admin.get(url + "/tai-ve?dinh_dang=xlsx").content))
        rows[url] = {row[0].value for row in book["Ghi chú"].iter_rows(min_row=2)}
    assert "Hiệu quả khi thử lại" not in rows[working] and "Hiệu quả khi thử lại" in rows[everyone]


# --- Bằng chứng trên trang --------------------------------------------------------------------------
def test_planner_shows_the_measured_reach_only_for_this_model(sets_admin, engine_with_sets, evidence, monkeypatch):
    url = import_demo(sets_admin)
    set_slots(sets_admin, url, "5")
    page = sets_admin.get(url).text
    assert "data-curve" not in page and "Thứ tự mời dựa vào đâu" in page          # chưa có bằng chứng đo trên mô hình này
    assert 'id="muc-tieu"' not in sets_admin.get("/tieu-chi").text
    assert "Đạt" not in TestClient(sets_admin.app).get("/").text

    # Cùng cơ sở dữ liệu, cùng mô hình, nay có bằng chứng đo trên đúng mô hình đó.
    monkeypatch.setattr(goal, "load", lambda engine: evidence)
    app = create_app(Settings(database=sets_admin.app.state.settings.database, webfonts=False), engine=engine_with_sets)
    client = TestClient(app, cookies=dict(sets_admin.cookies))
    page = client.get(url).text
    reached = goal.expected(evidence, goal.EMPLOYED, 0.10)
    assert "data-curve" in page and goal.verdict(reached) in page
    for key in goal.RANKING_LABELS:
        assert f'data-reach="{key}"' in page and f"{round(reached[key] * 100)}%" in page
    assert "không phải dự báo cho danh sách này" in page
    criteria = client.get("/tieu-chi").text
    assert goal.headline(evidence) in criteria and all(item.question in criteria for item in goal.criteria(evidence))
    landing = TestClient(app).get("/").text
    assert goal.boundary(evidence) in landing and goal.where_it_helps(evidence) in landing and 'id="danh-sach"' in landing


# --- Cơ sở dữ liệu lập bằng phiên bản trước ------------------------------------------------------------
def test_older_databases_keep_their_invitations(tmp_path):
    path = tmp_path / "cu.db"
    with sqlite3.connect(path) as conn:
        conn.executescript("""
            CREATE TABLE campaigns (id INTEGER PRIMARY KEY, name TEXT NOT NULL, exam_date TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '', source_name TEXT NOT NULL, created_by INTEGER, created_at TEXT NOT NULL,
                n_total INTEGER NOT NULL, n_scored INTEGER NOT NULL, model_label TEXT NOT NULL, trained_on TEXT NOT NULL,
                threshold_screening REAL NOT NULL, threshold_high REAL NOT NULL);
            CREATE TABLE people (id INTEGER PRIMARY KEY, campaign_id INTEGER NOT NULL, row_no INTEGER NOT NULL,
                code TEXT NOT NULL DEFAULT '', name TEXT NOT NULL DEFAULT '', extra TEXT NOT NULL DEFAULT '{}',
                profile TEXT NOT NULL, ok INTEGER NOT NULL, risk REAL, band TEXT, flagged INTEGER, percentile REAL,
                top_increase TEXT NOT NULL DEFAULT '', top_decrease TEXT NOT NULL DEFAULT '', row_note TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'chua_lien_he', follow_note TEXT NOT NULL DEFAULT '', updated_by INTEGER,
                updated_at TEXT);
            INSERT INTO campaigns VALUES (1, 'Đợt cũ', '', '', 'a.csv', NULL, '2026-01-01', 3, 2, 'm', 'n', 0.03, 0.08);
            INSERT INTO people (campaign_id, row_no, profile, ok, risk, band, flagged)
                VALUES (1, 2, '{}', 1, 9.0, 'high', 1), (1, 3, '{}', 1, 1.0, 'low', 0), (1, 4, '{}', 0, NULL, NULL, NULL);
        """)
    database = storage.Database(path)
    with database.connect() as conn:
        assert [row["in_plan"] for row in conn.execute("SELECT in_plan FROM people ORDER BY row_no")] == [1, 0, None]
        counts = service.stats(conn, 1)
        assert (counts["planned"], counts["flagged"], counts["left_out"], counts["prior"]) == (1, 1, 0, 0)
        assert service.campaign(conn, 1)["slots"] is None
        service.set_slots(conn, 1, 2)
        assert service.stats(conn, 1)["planned"] == 2
    storage.Database(path)                                # mở lại: không ghi đè diện mời đã đổi
    with database.connect() as conn:
        assert service.stats(conn, 1)["planned"] == 2


@pytest.fixture
def step_for_this_model(engine, monkeypatch):
    """Phép thử thêm tuổi đo trên mô hình phát hành; mô hình nhỏ của bộ kiểm thử thì mượn kết quả ấy như thể đo trên chính nó."""
    known = {**ceiling.stored(), "model": goal.fingerprint(engine)}
    monkeypatch.setattr(ceiling, "stored", lambda *_: known)


def test_a_list_mixing_the_young_and_the_very_old_says_so(admin, step_for_this_model):
    """Ở danh sách lẫn người trẻ và người từ 75 tuổi, con số của phần mềm coi nhẹ tuổi. Danh sách toàn người đi làm, hay toàn người già, thì không nhắc."""
    ages = {"lan": [30] * 30 + [45] * 28 + [80] * 4, "di-lam": [30] * 30 + [58] * 32, "gia": [66] * 30 + [80] * 32}
    said = {}
    for name, some in ages.items():
        frame = pd.DataFrame([{**PROFILE, "age": age} for age in some])
        page = admin.get(upload(admin, "/dot-kham/moi", as_csv(frame), name=name).headers["location"]).text
        said[name] = ("người từ 75 tuổi, mà phần mềm coi nhẹ tuổi ở người già" in page, "Xếp lại, tính thêm tuổi" in page)
    assert said == {"lan": (True, True), "di-lam": (False, False), "gia": (False, False)}


def test_one_button_ranks_a_mixed_list_with_age_and_another_goes_back(admin, engine, step_for_this_model):
    """Chỉ thứ tự và diện mời đổi; con số, nhóm và lý do của từng người giữ nguyên. Thay tệp thì cách xếp vẫn còn, bấm lại thì về đúng như cũ."""
    ill = {**PROFILE, "age": 58, "smoking_status": "smokes", "diabetes": "yes", "heart_attack": 1, "kidney_disease": 1}
    well = {**PROFILE, "age": 82, "hypertension": 0, "high_cholesterol": "no", "smoking_status": "never smoked", "diabetes": "no", "heart_attack": 0, "kidney_disease": 0}
    mixed = pd.DataFrame([{**well, "age": 30}] * 30 + [ill] * 28 + [well] * 5 + [{**ill, "age": 82}])
    url = upload(admin, "/dot-kham/moi", as_csv(mixed), name="lan", so_suat="8").headers["location"].split("?")[0]
    order = "prior_stroke DESC, atrial_fibrillation DESC, COALESCE(aged, risk) DESC, row_no"

    def rows(sql: str) -> list[tuple]:
        with admin.app.state.db.connect() as conn:
            return [tuple(row) for row in conn.execute(sql)]

    numbers = "SELECT row_no, risk, band, flagged, top_increase FROM people ORDER BY row_no"
    ages = f"SELECT json_extract(profile, '$.age') FROM people ORDER BY {order}"
    invited_ages = "SELECT json_extract(profile, '$.age') FROM people WHERE in_plan = 1"
    before, known, first = rows(ages), rows(numbers), rows(invited_ages)
    assert sorted(first) == [(58,)] * 7 + [(82,)] and "gặp bao nhiêu phần người về sau chết" not in admin.get(url).text

    assert admin.post(f"{url}/tinh-tuoi", data={"csrf": csrf(admin), "bat": "1"}, follow_redirects=False).status_code == 303
    page = admin.get(url).text
    assert rows(numbers) == known and sorted(rows(invited_ages)) == [(58,)] * 2 + [(82,)] * 6
    scored = rows("SELECT json_extract(profile, '$.age'), risk, aged FROM people")
    assert [aged for *_, aged in scored] == pytest.approx(list(ceiling.with_age([age for age, *_ in scored], [risk / 100 for _, risk, _ in scored], ceiling.stored()["mixed"]["step"])))
    assert rows(f"SELECT row_no FROM people ORDER BY {order} LIMIT 1") == rows("SELECT row_no FROM people ORDER BY row_no DESC LIMIT 1")          # cùng 82 tuổi: người nhiều bệnh đứng trước
    assert "Đang xếp có tính thêm tuổi" in page and "gặp bao nhiêu phần người về sau chết vì đột quỵ" in page and "data-curve" not in page and "Xếp lại, tính thêm tuổi" not in page
    with admin.app.state.db.connect() as conn:
        assert "Thứ tự" in dict(service.info_rows(conn, 1, engine))

    assert upload(admin, f"{url}/thay-tep", as_csv(mixed.iloc[::-1])).status_code == 303
    assert sorted(rows(invited_ages)) == [(58,)] * 2 + [(82,)] * 6 and "Đang xếp có tính thêm tuổi" in admin.get(url).text
    assert admin.post(f"{url}/tinh-tuoi", data={"csrf": csrf(admin)}, follow_redirects=False).status_code == 303
    assert rows(ages) == before and rows("SELECT COUNT(*) FROM people WHERE aged IS NOT NULL") == [(0,)] and "Xếp lại, tính thêm tuổi" in admin.get(url).text


def test_age_is_not_added_where_the_rule_does_not_apply(admin, engine, step_for_this_model, monkeypatch):
    """Danh sách toàn người đi làm: không có nút, gọi thẳng cũng không được. Phép thử không qua, hay đo trên mô hình khác: chỉ còn lời nhắc."""
    young = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame([{**PROFILE, "age": age} for age in [30] * 30 + [58] * 32])), name="di-lam").headers["location"].split("?")[0]
    assert admin.post(f"{young}/tinh-tuoi", data={"csrf": csrf(admin), "bat": "1"}, follow_redirects=False).status_code == 400
    mixed = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame([{**PROFILE, "age": age} for age in [30] * 58 + [80] * 4])), name="lan").headers["location"].split("?")[0]
    assert admin.post(f"{mixed}/tinh-tuoi", data={"csrf": "sai", "bat": "1"}, follow_redirects=False).status_code == 400
    assert "Xếp lại, tính thêm tuổi" in admin.get(mixed).text
    known = ceiling.stored()
    for change in ({"model": {**known["model"], "key": "khac"}}, {"mixed": {**known["mixed"], "stroke": {**known["mixed"]["stroke"], "gain": {goal.MODEL: [0.1, -0.01, 0.2], goal.AGE_ONLY: [0, 0, 0]}}}}):
        monkeypatch.setattr(ceiling, "stored", lambda *_, changed={**known, **change}: changed)
        page = admin.get(mixed).text
        assert "Xếp lại, tính thêm tuổi" not in page and "khi chọn, hãy xem cả tuổi của họ" in page
        assert admin.post(f"{mixed}/tinh-tuoi", data={"csrf": csrf(admin), "bat": "1"}, follow_redirects=False).status_code == 400
