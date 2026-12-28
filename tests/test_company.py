"""Trang gửi công ty: một tờ A4 cho cả đợt khám, không để lộ ai có bệnh gì."""
import html
import re

import pandas as pd
import pytest

pytest.importorskip("fastapi")

from stroke_advisor import guidelines, mechanism
from stroke_advisor.config import PROJECT_ROOT
from stroke_advisor.web import company

from test_web import PROFILE, admin, app, as_csv, import_demo, upload  # noqa: E402, F401

WEB = PROJECT_ROOT / "src" / "stroke_advisor" / "web"
STYLE, SCRIPT, PAPER = (WEB / "static" / "company.css").read_text(encoding="utf-8"), (WEB / "static" / "company.js").read_text(encoding="utf-8"), (WEB / "templates" / "company.html").read_text(encoding="utf-8")
SOUND = {"age": 40, "gender": "Male", "bmi": 22.0, "smoking_status": "never smoked"}


def crowd(total: int, **sick: int) -> list[dict]:
    """``total`` người khỏe, trong đó ``sick[tên]`` người đầu tiên có bệnh ấy."""
    values = {"hypertension": 1, "kidney_disease": 1, "copd": 1, "depression": 1, "high_cholesterol": "yes", "diabetes": "yes", "smoking_status": "smokes", "heavy_drinking": "yes", "bmi": 27.0}
    return [{**SOUND, **{name: values[name] for name, n in sick.items() if i < n}} for i in range(total)]


# --- Không để đoán ra ai -----------------------------------------------------------------------------------------------------
def test_a_short_list_gets_no_page():
    assert company.page(crowd(company.LEAST_LIST - 1, hypertension=12)) is None
    assert company.page(crowd(company.LEAST_LIST, hypertension=12))["found"][0]["key"] == "hypertension"


def test_a_group_too_small_is_never_named():
    data = company.page(crowd(60, hypertension=20, copd=company.LEAST_GROUP - 1, kidney_disease=company.LEAST_GROUP))
    assert [it["key"] for it in data["found"]] == ["hypertension", "kidney_disease"]
    assert company.told(company.LEAST_GROUP - 1, 60) is None and company.told(company.LEAST_GROUP, 60) == {"share": 8, "over": False}
    assert company.told(5, 4000) is None                                                    # làm tròn thành 0 thì cũng không nêu


def test_when_nearly_everyone_has_it_the_few_who_do_not_stay_hidden():
    """100% hay 98% cũng để lộ vài người còn lại: chỉ nói "hơn", và con số nói ra không phụ thuộc vào số người ấy."""
    said = {n: company.told(n, 50) for n in (46, 48, 50)}
    assert all(it == {"share": 90, "over": True} for it in said.values()) and not company.told(45, 50)["over"]


def test_two_private_things_are_neither_named_nor_counted():
    data = company.page(crowd(100, depression=60, heavy_drinking=50, hypertension=10))
    assert [it["key"] for it in data["found"]] == ["hypertension"] and data["any"]["share"] == 10
    alone = company.page(crowd(100, depression=60))
    assert alone["any"] is None and not alone["found"] and "trầm cảm và rượu bia không nêu" in PAPER


# --- Nói đúng, và nói từ đâu ---------------------------------------------------------------------------------------------------
def test_every_deed_has_a_source_and_fits_the_most_common_things():
    data = company.page(crowd(200, bmi=120, smoking_status=90, high_cholesterol=80, hypertension=70, diabetes=30))
    assert [it["key"] for it in data["found"]] == ["bmi", "smoking", "high_cholesterol"] and data["found"][0]["name"] == "Thừa cân, béo phì"
    texts = [deed.text for deed in data["deeds"]]
    assert len(texts) == len(set(texts)) == 4                                               # hai bệnh cùng một việc thì chỉ ghi một lần
    assert texts[0].startswith("Căng tin") and texts[-2:] == [deed.text for deed in company.ALWAYS]
    assert {source.url for source in data["sources"]} == {company.SOURCES[key].url for key in {deed.source for deed in data["deeds"]} | {"wang"}}
    keys = set(mechanism.STORIES) - set(mechanism.MORE) - set(company.PRIVATE) - {"age", "air", "copd"}
    assert set(company.DEEDS) == keys and all(deed.source in company.SOURCES and len(deed.text.split()) <= 14 for deed in (*company.DEEDS.values(), *company.ALWAYS))
    notes = (PROJECT_ROOT / "docs" / "04_tai_lieu_tham_khao.md").read_text(encoding="utf-8")
    part = notes[notes.index("### Công ty làm được gì"):]
    assert all(source.url in part for source in company.SOURCES.values()) and "không tách được" in part and "60 nơi làm việc" in part


def test_the_result_from_other_workplaces_is_told_as_measured():
    proof = company.PROOF
    assert (round(66.2), round(44.0), round((19.5 + 20.1) / 2)) == (proof["with"], proof["without"], proof["start"]) and "66,2% so với 44,0%" in proof["exact"] and "không tách được" in proof["exact"]
    assert company.page(crowd(80, hypertension=9))["proof"] is proof and company.page(crowd(80, hypertension=3, bmi=30))["proof"] is None          # không ai tăng huyết áp thì không kể


def test_people_who_had_a_stroke_or_have_a_fast_heart_are_counted_too():
    people = [{**SOUND, guidelines.PRIOR: int(i < 9), guidelines.AFIB: int(i < 6)} for i in range(90)]
    data = company.page(people)
    assert [it["key"] for it in data["found"]] == [guidelines.PRIOR, guidelines.AFIB] and data["deeds"][0].text.startswith("Người bệnh tim")


# --- Trang trong ứng dụng ----------------------------------------------------------------------------------------------------
def test_the_page_names_nobody(admin):  # noqa: F811
    rows = [{**PROFILE, "Mã nhân viên": f"NV{i:03d}", "Họ và tên": f"Trần Thử {chr(65 + i % 26)}{i}", "hypertension": int(i % 3 == 0)} for i in range(64)]
    url = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame(rows)), name="Công ty Thử").headers["location"]
    page = admin.get(f"{url}/cho-cong-ty")
    text = html.unescape(re.sub(r"<[^>]+>", " ", page.text[page.text.index('class="firm"'):]))
    with admin.app.state.db.connect() as conn:
        people = conn.execute("SELECT name, code FROM people WHERE campaign_id = ? AND ok = 1", (int(url.rsplit("/", 1)[1]),)).fetchall()
    assert page.status_code == 200 and len(people) >= company.LEAST_LIST and "trong 100 người" in text
    for person in people:
        assert person["name"] and person["name"] not in text and person["code"] and person["code"] not in text
    assert "/nguoi/" not in page.text[page.text.index('class="firm"'):]
    assert f'href="{url}/cho-cong-ty"' in admin.get(f"{url}/phan-tich").text and "Xem trang gửi công ty" in admin.get("/quan-tri/nhat-ky").text


def test_a_list_too_short_says_why(admin):  # noqa: F811
    few = pd.DataFrame([{**PROFILE, "age": 40 + i} for i in range(company.LEAST_LIST - 1)])
    demo = upload(admin, "/dot-kham/moi", as_csv(few), name="Tổ nhỏ").headers["location"]
    assert f"Danh sách dưới {company.LEAST_LIST} người" in admin.get(f"{demo}/cho-cong-ty").text and "cho-cong-ty" not in admin.get(f"{demo}/phan-tich").text
    from test_web_patient import person_of, save
    person_of(save(admin))
    single = re.search(r'/dot-kham/\d+(?=")', admin.get("/tong-quan").text).group(0)
    assert "không phải của một công ty" in admin.get(f"{single}/cho-cong-ty").text and "cho-cong-ty" not in admin.get(f"{single}/phan-tich").text


def test_it_is_one_sheet_and_still_works_without_3d():
    assert "@page gui-cong-ty { size: A4;" in STYLE and "page: gui-cong-ty" in STYLE and "print-color-adjust: exact" in STYLE
    assert "is-none" in SCRIPT and "Chữ và số vẫn đủ" in SCRIPT and ".is-none { display: none; }" in STYLE
    assert "StrokeMechanism.shots(" in SCRIPT and "draw, WALL" in (WEB / "static" / "mechanism" / "take.js").read_text(encoding="utf-8")
    shown = re.sub(r"\{[{%].*?[%}]\}|<[^>]+>", " ", PAPER[PAPER.index("<article"):PAPER.index("<footer>")])
    assert len(shown.split()) <= 90, len(shown.split())          # ít chữ: phần khung cố định của tờ giấy


def test_the_example_in_the_readme_is_a_real_result():
    """Hình trong README là trang thật, tính trên đúng những người đi làm trong khảo sát 2025 mà cả dự án dùng để kiểm định."""
    from stroke_advisor import data, goal

    test = data.load_splits()[1]
    page = company.page(test.X[goal.employed_mask(test)].to_dict("records"))
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    alt = readme[readme.index("41_trang_gui_cong_ty.jpg"):][:500]
    assert f"{page['total']:,}".replace(",", ".") + " người đi làm" in alt and f"thì {page['any']['share']} người có bệnh" in alt and "bốn việc" in alt and len(page["deeds"]) == 4
    assert [(it["name"], it["share"]) for it in page["found"]] == [("Thừa cân, béo phì", 64), ("Mỡ máu cao", 30), ("Tăng huyết áp", 28)] and "thừa cân 64, mỡ máu cao 30, tăng huyết áp 28" in alt
    assert (PROJECT_ROOT / "docs" / "anh" / "41_trang_gui_cong_ty.jpg").exists()
