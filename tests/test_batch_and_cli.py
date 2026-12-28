"""Kiểm thử các công cụ làm việc hằng ngày: đọc giá trị thân thiện, chấm điểm hàng loạt,
báo cáo một hồ sơ và lệnh ``stroke-advisor``."""

from __future__ import annotations

import io
import json
import math
import types
from datetime import date

import pandas as pd
import pytest

from stroke_advisor import agent, batch, cli, config, guidelines, report
from stroke_advisor.formatting import pct
from stroke_advisor.prediction_engine import BAND_LABELS
from stroke_advisor.schema import (
    ENVIRONMENT_FEATURES,
    FEATURE_NAMES,
    FEATURES,
    INDIVIDUAL_FEATURES,
    SAMPLE_PROFILES,
    ProfileError,
    parse_profile,
    parse_value,
)

# Tệp kiểu phòng nhân sự gửi: tiêu đề tiếng Việt, dấu chấm phẩy, tên cột đời cũ ("Bệnh tim"), ô để trống.
VIETNAMESE_FILE = (
    "Mã;Giới tính;Tuổi;BMI;Tăng huyết áp;Bệnh tim;Đái tháo đường;Hút thuốc;Uống rượu\n"
    "A1;Nam;67;36,6;Có;Không;Tiền đái tháo đường;Đã bỏ thuốc;Không\n"
    "A2;Nữ;abc;;0;0;;;\n"
    "A3;nu;16;;0;0;;;\n"
    "A4;female;45;;0;1;;;\n"
)
NO_ENVIRONMENT = dict.fromkeys(ENVIRONMENT_FEATURES, float("nan"))
# Những từ không được xuất hiện trên trang dành cho người dùng không chuyên (cùng danh sách với tests/test_web.py).
TECHNICAL_WORDS = ("LightGBM", "SHAP", "Docker", "tập kiểm thử", "quần thể tham chiếu", "học thuật", "điểm %",
                   "huấn luyện", "kiểm thử")


@pytest.fixture(scope="module")
def model_path(engine, tmp_path_factory):
    """Mô hình kiểm thử lưu ra tệp để chạy lệnh mà không phụ thuộc thư mục models/."""
    return str(engine.save(tmp_path_factory.mktemp("model") / "engine.joblib"))


# --- Đọc giá trị do người dùng gõ ----------------------------------------------
@pytest.mark.parametrize(
    ("name", "raw", "expected"),
    [
        ("gender", "nam", "Male"),
        ("gender", " FEMALE ", "Female"),
        ("gender", "nữ giới", "Female"),
        ("smoking_status", "Đang hút", "smokes"),
        ("smoking_status", "dang hut", "smokes"),
        ("smoking_status", "Chưa từng hút", "never smoked"),
        ("smoking_status", None, "Unknown"),
        ("smoking_status", "Không rõ", "Unknown"),
        ("hypertension", "Có", 1),
        ("hypertension", 1.0, 1),
        ("coronary_disease", "no", 0),
        ("kidney_disease", "co", 1),
        ("diabetes", "tiền đái tháo đường", "prediabetes"),
        ("diabetes", "Có", "yes"),
        ("diabetes", 0, "no"),
        ("high_cholesterol", "có", "yes"),
        ("high_cholesterol", None, "Unknown"),
        ("heavy_drinking", "không", "no"),
        ("physical_activity", "", "Unknown"),
        ("bmi", "28,5", 28.5),
        ("age", "67", 67.0),
        ("pm25", "25,5", 25.5),
        ("temperature", "-3", -3.0),
    ],
)
def test_parse_value_accepts_friendly_input(name, raw, expected):
    assert parse_value(name, raw) == expected


def test_parse_value_blank_numbers_are_missing_but_other_blanks_fail():
    assert math.isnan(parse_value("bmi", "N/A"))
    assert math.isnan(parse_value("bmi", float("nan")))
    assert all(math.isnan(parse_value(name, None)) for name in ENVIRONMENT_FEATURES)
    for name, raw in [("age", None), ("age", "abc"), ("age", 150), ("age", 17), ("gender", "Other"),
                      ("hypertension", 2), ("hypertension", None), ("diabetes", None), ("pm25", 500),
                      ("khong_co", 1)]:
        with pytest.raises(ProfileError):
            parse_value(name, raw)


def test_parse_value_lists_vietnamese_choices_when_a_category_is_unknown():
    with pytest.raises(ProfileError, match="Chưa bao giờ hút, Đã bỏ thuốc, Đang hút, Không rõ"):
        parse_value("smoking_status", "thỉnh thoảng")
    with pytest.raises(ProfileError, match="Không, Tiền đái tháo đường, Có"):
        parse_value("diabetes", 5)


def test_parse_profile_matches_strict_validation(profile):
    typed = {**profile, "gender": "nam", "smoking_status": "ĐANG HÚT", "hypertension": "có", "bmi": "29,5",
             "diabetes": "Tiền đái tháo đường", "pm25": "7,5"}
    assert parse_profile(typed) == parse_profile(profile)
    with pytest.raises(ProfileError, match="thiếu"):
        parse_profile({"age": 40})


def test_health_check_readings_are_read_in_their_own_unit():
    assert batch.measured_bp({"Chỉ số huyết áp": "135/88"}) == (135.0, 88.0)
    assert batch.measured_bp({"Huyết áp tâm thu (mmHg)": 150, "Huyết áp tâm trương (mmHg)": "95"}) == (150.0, 95.0)
    assert batch.measured_bp({"HA": "310/85"}) == (None, None)        # một nửa vô lý: bỏ cả cặp
    assert batch.bmi_from(165, 65) == batch.bmi_from("1,65", 65) == 23.9 and batch.bmi_from(165, None) is None
    assert batch.GLUCOSE.read("5,6") == (5.6, "mmol/L") and batch.GLUCOSE.read(126) == (126.0, "mg/dL")
    assert batch.GLUCOSE.read(120, mmol_column=True) is None and batch.GLUCOSE.read("abc") is None
    assert [batch.GLUCOSE.grade(*batch.GLUCOSE.read(value)) for value in (5.5, 5.6, 7.0, 99, 100, 126)] == [0, 1, 2, 0, 1, 2]
    assert [batch.CHOLESTEROL.grade(*batch.CHOLESTEROL.read(value)) for value in (6.1, 6.2, 239, 240)] == [0, 1, 0, 1]


# --- Chấm điểm hàng loạt --------------------------------------------------------
def test_template_scores_exactly_like_the_single_profile_screen(engine):
    frame = batch.read_table(batch.template_csv_bytes(), "ho_so_mau.csv")
    result = batch.score_frame(engine, frame)
    assert result.n_scored == result.n_total == len(SAMPLE_PROFILES) and result.n_errors == 0
    exported = result.export()
    for (_, row), profile in zip(exported.iterrows(), SAMPLE_PROFILES.values()):
        assessment = engine.assess({**profile, **NO_ENVIRONMENT})  # tệp mẫu không có cột môi trường
        assert row[batch.VI_HEADERS["risk_percent"]] == pytest.approx(round(assessment.probability * 100, 1))
        assert row[batch.VI_HEADERS["band"]] == assessment.band_label
        assert row[batch.VI_HEADERS["flagged"]] == ("Có" if assessment.flagged else "Không")
    assert list(exported[batch.ID_TEMPLATE_COLUMN]) == ["HS001", "HS002", "HS003"]
    assert sum(result.band_counts.values()) == result.n_scored
    # Tệp mẫu điền đủ mọi cột của cá nhân: chỉ còn một điều phải báo là chưa có số đo môi trường.
    assert len(result.notices) == 1 and result.notices[0].startswith("Không có số đo môi trường")
    # Tệp mẫu tiếng Việt (tiêu đề và giá trị tiếng Việt, có chiều cao - cân nặng) cho đúng cùng kết quả.
    vietnamese = batch.score_frame(engine, batch.template_frame_vi())
    assert list(vietnamese.table["risk_percent"]) == list(result.table["risk_percent"])


def test_templates_look_like_a_company_health_check_sheet():
    sheet = batch.template_frame_vi()
    assert list(sheet.columns[:4]) == ["Mã nhân viên", "Họ tên", "Tuổi", "Giới tính"]
    for header in ("Chiều cao (cm)", "Cân nặng (kg)", "Huyết áp tâm thu (mmHg)", "Huyết áp tâm trương (mmHg)",
                   "Đường huyết lúc đói (mmol/L)", "Cholesterol toàn phần (mmol/L)", "Tăng huyết áp", "Đái tháo đường",
                   "Hút thuốc", "Uống rượu bia nhiều", "Vận động thể lực"):
        assert header in sheet.columns, header
    for frame in (sheet, batch.template_frame()):                   # số đo môi trường khai theo đợt, không theo người
        assert not any(batch.resolve_column(column) in ENVIRONMENT_FEATURES for column in frame.columns)
    sheets = pd.read_excel(io.BytesIO(batch.template_excel_bytes()), sheet_name=None)
    assert list(sheets) == ["Danh sách", "Hướng dẫn"] and len(sheets["Danh sách"]) == len(SAMPLE_PROFILES)


def test_batch_reads_vietnamese_headers_and_keeps_bad_rows_with_a_reason(engine):
    result = batch.score_frame(engine, batch.read_table(VIETNAMESE_FILE.encode("utf-8"), "ho_so.csv"))
    table = result.table
    assert list(table["status"]) == ["ok", "error", "error", "ok"]
    assert list(table["Mã"]) == ["A1", "A2", "A3", "A4"]            # cột lạ được giữ, đúng thứ tự
    assert list(table["row"]) == [2, 3, 4, 5]                        # số dòng như khi mở bằng Excel
    assert table.loc[0, "gender"] == "Male" and table.loc[0, "bmi"] == pytest.approx(36.6)
    assert table.loc[0, "diabetes"] == "prediabetes" and table.loc[0, "heavy_drinking"] == "no"
    assert table.loc[0, "coronary_disease"] == 0 and table.loc[3, "coronary_disease"] == 1   # cột "Bệnh tim" đời cũ
    assert "Tuổi" in table.loc[1, "note"] and "18-100" in table.loc[2, "note"]
    assert "BMI bỏ trống" in table.loc[3, "note"] and table.loc[3, "smoking_status"] == "Unknown"
    assert pd.isna(table.loc[1, "risk_percent"]) and table.loc[1, "band"] is None
    assert result.n_errors == 2 and len(result.errors) == 2
    assert table.loc[0, "top_increase"]                              # có nêu yếu tố làm tăng nguy cơ
    assert any("2 dòng không chấm được" in line for line in result.summary_lines())


def test_blank_diagnoses_are_derived_from_the_health_check_readings(engine):
    frame = pd.DataFrame({
        "Mã": ["a", "b", "c", "d"],
        "Tuổi": [45, 60, 52, 70],
        "Giới tính": ["Nam", "Nữ", "Nam", "Nữ"],
        "Chiều cao (cm)": [170, 155, 165, 150],
        "Cân nặng (kg)": [70, 60, 80, 55],
        "Huyết áp": ["150/95", "120/80", None, "165/100 mmHg"],
        "Đường huyết lúc đói (mg/dL)": [130, 95, 110, None],
        "HbA1c": [None, 5.2, 6.7, None],
        "Cholesterol toàn phần": [250, 4.8, None, 6.5],              # không ghi đơn vị: dưới 15 là mmol/L
    })
    result = batch.score_frame(engine, frame)
    table = result.table
    assert result.n_errors == 0
    assert list(table["hypertension"]) == [1, 0, 0, 1]
    assert list(table["diabetes"]) == ["yes", "no", "yes", "no"]     # c: HbA1c 6,7% nặng hơn đường huyết 110
    assert list(table["high_cholesterol"]) == ["yes", "no", "Unknown", "yes"]
    assert table.loc[0, "bmi"] == pytest.approx(24.2)                # từ chiều cao và cân nặng
    assert table.loc[0, batch.BP_READING_COLUMN] == "150/95"         # cột số đo được giữ lại (web đọc từ đây)
    for evidence in ("suy ra từ số đo huyết áp 150/95 mmHg", "đường huyết lúc đói 130 mg/dL",
                     "cholesterol toàn phần 250 mg/dL"):
        assert evidence in table.loc[0, "note"], evidence
    assert "suy ra" not in table.loc[1, "note"]                      # số đo bình thường: không ghi chú ở dòng
    assert "HbA1c 6,7%" in table.loc[2, "note"] and "6,5 mmol/L" in table.loc[3, "note"]
    told = " ".join(result.notices)
    assert "Tăng huyết áp: 3 hồ sơ được xét theo số đo huyết áp, trong đó 2 hồ sơ" in told
    assert "Tăng huyết áp (1 hồ sơ)" in told and "Từng nhồi máu cơ tim (4 hồ sơ)" in told   # không có gì để suy ra

    # Ô chẩn đoán đã điền thì số đo không làm đổi kết quả.
    frame["Tăng huyết áp"] = ["Không", "Có", None, "Không"]
    frame["Đái tháo đường"] = ["Không", None, "Tiền đái tháo đường", None]
    filled = batch.score_frame(engine, frame).table
    assert list(filled["hypertension"]) == [0, 1, 0, 0]
    assert list(filled["diabetes"]) == ["no", "no", "prediabetes", "no"]
    assert "Tăng huyết áp" not in filled.loc[0, "note"] and "Đái tháo đường" not in filled.loc[0, "note"]

    # Tệp mẫu bị xoá hết ô chẩn đoán: số đo của chính tệp mẫu (mmol/L) dựng lại đúng các chẩn đoán đó.
    sheet = batch.template_frame()
    complete = batch.score_frame(engine, sheet).table
    sheet[["hypertension", "diabetes", "high_cholesterol"]] = None
    derived = batch.score_frame(engine, sheet).table
    for name in ("hypertension", "diabetes", "high_cholesterol", "risk_percent"):
        assert list(derived[name]) == list(complete[name]), name


def test_missing_conditions_count_as_no_and_are_reported_once_for_the_file(engine):
    frame = pd.DataFrame({"Tuổi": [40, 55, 63], "Giới tính": ["Nam", "Nữ", "Nam"],
                          "Từng nhồi máu cơ tim": ["Không", "Có", None]})
    result = batch.score_frame(engine, frame)
    table, notices = result.table, result.notices
    assert result.n_scored == 3
    for name in ("hypertension", "kidney_disease", "copd", "depression"):
        assert list(table[name]) == [0, 0, 0], name
    assert list(table["diabetes"]) == ["no"] * 3 and list(table["heart_attack"]) == [0, 1, 0]
    assert list(table["coronary_disease"]) == [0, 1, 0]              # nhồi máu cơ tim là một thể của bệnh mạch vành
    assert batch.CORONARY_NOTE in table.loc[1, "note"]
    assert list(table["smoking_status"]) == ["Unknown"] * 3 and table["bmi"].isna().all()
    absent = next(notice for notice in notices if notice.startswith("Tệp không có cột"))
    assert "Tăng huyết áp (3 hồ sơ)" in absent and "Bệnh mạch vành (2 hồ sơ)" in absent and '"Không"' in absent
    blank = next(notice for notice in notices if notice.startswith("Ô bệnh nền để trống"))
    assert "Từng nhồi máu cơ tim (1 hồ sơ)" in blank
    assert any('"Không rõ"' in notice and "Hút thuốc (3 hồ sơ)" in notice for notice in notices)
    assert "Tăng huyết áp" not in " ".join(table["note"])           # báo một lần cho cả tệp, không lặp ở từng dòng
    assert result.summary_lines() == result.headline_lines() + list(notices)
    assert not any(word in notice for notice in notices for word in TECHNICAL_WORDS)

    # Tệp ghi rõ "không có bệnh mạch vành" cho người từng nhồi máu cơ tim: vẫn chấm như đã khai, kèm lời nhắc
    # (hơn một nửa số người từng nhồi máu cơ tim trong dữ liệu khảo sát trả lời như vậy, và họ là nhóm nguy cơ cao).
    explicit = batch.score_frame(engine, frame.assign(**{"Bệnh mạch vành": [0, 0, 0]})).table
    assert list(explicit["status"]) == ["ok", "ok", "ok"] and "mạch vành" in explicit.loc[1, "note"]
    assert list(explicit["coronary_disease"]) == [0, 0, 0] and "mạch vành" not in explicit.loc[0, "note"]


def test_environment_comes_from_the_row_then_the_campaign_then_the_training_median(engine):
    frame = batch.template_frame()
    plain = batch.score_frame(engine, frame)
    assert plain.table[ENVIRONMENT_FEATURES].isna().all().all()
    assert any(notice.startswith("Không có số đo môi trường") and "Bụi mịn PM2.5 (3 hồ sơ)" in notice
               for notice in plain.notices)

    campaign = batch.score_frame(engine, frame, environment={"pm25": 25, "Khí NO2": "12,5", "ozone": None})
    assert list(campaign.table["pm25"]) == [25.0] * 3 and list(campaign.table["no2"]) == [12.5] * 3
    assert campaign.table["ozone"].isna().all()
    for (_, row), profile in zip(campaign.table.iterrows(), SAMPLE_PROFILES.values()):
        expected = engine.assess({**profile, **NO_ENVIRONMENT, "pm25": 25.0, "no2": 12.5})
        assert row["risk_percent"] == pytest.approx(round(expected.probability * 100, 1))
    used = next(notice for notice in campaign.notices if notice.startswith("Số đo môi trường khai chung"))
    assert "Bụi mịn PM2.5 25,0 µg/m³ (3 hồ sơ)" in used and "Khí NO2" in used and "Ozone" not in used
    beyond = next(notice for notice in campaign.notices if "ngoài khoảng" in notice)
    assert "Bụi mịn PM2.5" in beyond and "4,6–11,1" in beyond and "Hoa Kỳ" in beyond and "Khí NO2" not in beyond
    assert "ngoài khoảng" not in " ".join(campaign.table["note"])   # chung cho cả tệp nên chỉ báo một lần
    assert not any(word in notice for notice in campaign.notices for word in TECHNICAL_WORDS)

    # Cột riêng trong tệp thắng số của đợt; ô trống của cột đó lấy số của đợt.
    mixed = batch.score_frame(engine, frame.assign(**{"Bụi mịn PM2.5 (µg/m³)": [8, None, "9,5"]}),
                              environment={"pm25": 25})
    assert list(mixed.table["pm25"]) == [8.0, 25.0, 9.5]
    assert any("Bụi mịn PM2.5 25,0 µg/m³ (1 hồ sơ)" in notice for notice in mixed.notices)

    for bad in ({"pm25": 999}, {"pm25": "nhiều"}, {"age": 40}, {"khong_co": 1}, [("pm25", 25)]):
        with pytest.raises(batch.BatchError):
            batch.score_frame(engine, frame, environment=bad)


def test_batch_can_hold_rows_without_bmi_instead_of_ranking_them(engine):
    frame = batch.template_frame()
    frame["bmi"] = frame["bmi"].astype(object)
    frame.loc[0, "bmi"] = None
    loose = batch.score_frame(engine, frame).table                  # dòng lệnh: chấm tạm, có ghi chú
    assert loose.loc[0, "status"] == "ok" and "tạm tính" in loose.loc[0, "note"]
    strict = batch.score_frame(engine, frame, require_bmi=True)     # web doanh nghiệp: chờ bổ sung BMI
    assert strict.table.loc[0, "status"] == "error" and strict.table.loc[0, "note"].startswith("Thiếu BMI")
    assert strict.n_scored == len(frame) - 1
    assert "bắt buộc" in batch.column_guide(True).set_index("Cột").loc["bmi", "Giá trị hợp lệ"]
    assert "có thể bỏ trống" in batch.column_guide().set_index("Cột").loc["bmi", "Giá trị hợp lệ"]


def test_reason_columns_skip_indirect_and_blank_factors(engine):
    result = batch.score_frame(engine, batch.demo_frame(engine, 100),
                               environment={"pm25": 10, "ozone": 45, "temperature": 25})
    assert result.n_errors == 0
    reasons = " ".join(result.table["top_increase"]) + " ".join(result.table["top_decrease"])
    assert "Tuổi (" in reasons                                       # vẫn còn lý do để đọc
    for hidden in [FEATURES[name].label for name in guidelines.PROXY_FEATURES] + ["Không rõ"]:
        assert hidden not in reasons, hidden


def test_demo_frame_is_a_repeatable_list_of_working_age_employees(engine):
    demo = batch.demo_frame(engine, 30, working_age=True)
    assert demo.equals(batch.demo_frame(engine, 30, working_age=True))
    assert list(demo.columns) == [batch.ID_TEMPLATE_COLUMN, *INDIVIDUAL_FEATURES] and len(demo) == 30
    assert demo["age"].between(*batch.WORKING_AGE).all() and demo["bmi"].notna().all()
    assert batch.score_frame(engine, demo, explain=False).n_errors == 0


def test_batch_without_explanations_and_file_level_errors(engine):
    frame = batch.template_frame()
    result = batch.score_frame(engine, frame, explain=False)
    assert "top_increase" not in result.table.columns and not result.explained
    legacy = batch.BatchResult(result.table, False)                  # cách dựng cũ, hai trường, vẫn dùng được
    assert legacy.notices == () and legacy.summary_lines() == legacy.headline_lines()
    # Chỉ Tuổi và Giới tính là bắt buộc; Năm sinh thay được cho Tuổi.
    assert batch.score_frame(engine, frame[["age", "gender"]], explain=False).n_scored == len(frame)
    born = frame.drop(columns=["age"]).assign(**{"Năm sinh": [1990, 1968, 1950]})
    assert list(batch.score_frame(engine, born, explain=False).table["age"]) == [
        date.today().year - year for year in (1990, 1968, 1950)]
    with pytest.raises(batch.BatchError, match="thiếu cột"):
        batch.score_frame(engine, frame.drop(columns=["age", "bmi"]))
    with pytest.raises(batch.BatchError, match="thiếu cột"):
        batch.score_frame(engine, frame.drop(columns=["gender"]))
    with pytest.raises(batch.BatchError, match="không có dòng"):
        batch.score_frame(engine, frame.head(0))
    with pytest.raises(batch.BatchError, match="giới hạn"):
        batch.score_frame(engine, pd.concat([frame] * (batch.MAX_ROWS // len(frame) + 1)))
    with pytest.raises(batch.BatchError, match="Không tìm thấy"):
        batch.read_table("khong_ton_tai.csv")
    with pytest.raises(batch.BatchError, match="chưa được hỗ trợ"):
        batch.read_table(b"x", "ho_so.pdf")


def test_batch_exports_round_trip_and_can_be_rescored(engine, tmp_path):
    result = batch.score_frame(engine, batch.template_frame(), environment={"pm25": 25})
    excel = batch.write_result(result, tmp_path / "kq.xlsx", engine)
    csv = batch.write_result(result, tmp_path / "kq.csv", engine, headers="en", sort=True)
    sheets = pd.read_excel(excel, sheet_name=None)
    assert list(sheets) == ["Kết quả", "Ghi chú"]
    written = set(sheets["Ghi chú"]["Nội dung"])
    assert batch.DISCLAIMER in written and result.notices and set(result.notices) <= written
    assert list(sheets["Kết quả"][batch.VI_HEADERS["band"]]) == [
        BAND_LABELS[band] for band in result.table["band"]]
    machine = pd.read_csv(csv)
    assert set(machine["band"]) <= {"low", "moderate", "high"}
    assert machine["risk_percent"].is_monotonic_decreasing
    assert list(machine["pm25"]) == [25.0] * len(machine)           # số đo của đợt được ghi lại theo từng dòng
    # Chấm lại chính tệp kết quả: các cột kết quả cũ được thay, không nhân đôi.
    again = batch.score_frame(engine, batch.read_table(excel))
    assert list(again.table.columns) == list(result.table.columns)
    assert list(again.table["risk_percent"]) == list(result.table["risk_percent"])
    with pytest.raises(batch.BatchError):
        batch.write_result(result, tmp_path / "kq.txt", engine)


def test_column_guide_covers_every_feature_and_says_what_a_blank_means():
    guide = batch.column_guide()
    assert list(guide.columns) == ["Cột", "Ý nghĩa", "Giá trị hợp lệ"]
    assert [column for column in guide["Cột"] if column in FEATURES] == FEATURE_NAMES
    rules = guide.set_index("Cột")["Giá trị hợp lệ"]
    assert "bắt buộc" in rules["age"] and "bắt buộc" in rules["gender"]
    assert "140/90" in rules["hypertension"] and "coi là Không" in rules["kidney_disease"]
    assert "Không rõ" in rules["smoking_status"] and "không bắt buộc" in rules["pm25"]
    assert not any(word in text for text in rules for word in TECHNICAL_WORDS)
    # Tên cột: tiếng Việt hoặc tiếng Anh, có hay không có đơn vị, kể cả tên của bản trước.
    assert batch.resolve_column("BMI [kg/m2]") == "bmi" and batch.resolve_column("Bụi mịn PM2.5 (µg/m³)") == "pm25"
    assert batch.resolve_column("Bệnh tim") == batch.resolve_column("heart_disease") == "coronary_disease"
    assert batch.resolve_column("Uống rượu") == "heavy_drinking"
    assert batch.resolve_column("Đường huyết") is None and batch.resolve_column("xyz") is None   # số đo, không phải đầu vào


# --- Số suất khám và tiền sử đột quỵ ------------------------------------------------
@pytest.mark.parametrize("value, expected", [
    ("Có", True), ("x", True), (1, True), (True, True), ("2019", True), ("nhồi máu não 2021", True),
    ("Không", False), ("không có tiền sử", False), ("Chưa ghi nhận", False), ("Không rõ", False), (0, False), ("0", False),
    (False, False), ("", False), (None, False), (float("nan"), False)])
def test_stroke_history_column_is_read_the_way_people_fill_it(value, expected):
    for column in ("Tiền sử đột quỵ", "tai biến mạch máu não", "Prior stroke"):
        assert batch.had_stroke({"Mã": "A1", column: value}) is expected
    assert not batch.had_stroke({"Ghi chú": "đột quỵ 2019", "Tuổi": 60})        # chỉ xét đúng cột tiền sử


def test_slots_mark_the_first_people_and_known_strokes_lead_the_list(engine):
    frame = pd.DataFrame({"Mã": list("abcde"), "Tuổi": [79, 30, 70, 25, 17], "Giới tính": ["Nam"] * 5,
                          "Tăng huyết áp": ["Có", "Không", "Có", "Không", "Không"],
                          "Tiền sử đột quỵ": ["Không", "Có", "", "Không", "Có"]})
    result = batch.score_frame(engine, frame)
    assert list(result.table["prior_stroke"]) == [False, True, False, False, None]          # dòng lỗi (17 tuổi) không xét
    assert batch.STROKE_NOTE in result.table.loc[1, "note"]
    assert result.notices[0].startswith("1 hồ sơ được tệp ghi là đã từng đột quỵ")
    assert result.export(sort=True)["Mã"].tolist() == ["b", "a", "c", "d", "e"]

    planned = result.with_slots(2)
    assert list(planned.table["in_plan"]) == [True, True, False, False, None]
    exported = planned.export(sort=True)
    assert exported["Trong diện mời khám"].tolist()[:4] == ["Có", "Có", "Không", "Không"]
    assert list(result.with_slots(100).table["in_plan"]) == [True, True, True, True, None]   # nhiều suất hơn số người
    assert "in_plan" not in result.table.columns                                             # không sửa kết quả gốc
    with pytest.raises(batch.BatchError):
        result.with_slots(0)

    plain = batch.score_frame(engine, frame.drop(columns="Tiền sử đột quỵ"))
    assert "prior_stroke" not in plain.table.columns                 # tệp không hỏi thì kết quả giữ dạng cũ


def test_cli_score_with_slots_writes_the_invitation_list(engine, model_path, tmp_path, capsys):
    source, output = tmp_path / "ds.csv", tmp_path / "moi.csv"
    batch.demo_frame(engine, 12).to_csv(source, index=False)
    assert cli.main(["score", str(source), "-o", str(output), "--slots", "3", "--model", str(model_path)]) == 0
    assert "được mời" in capsys.readouterr().out
    table = pd.read_csv(output, encoding="utf-8-sig")
    assert table["Trong diện mời khám"].tolist() == ["Có"] * 3 + ["Không"] * 9
    assert table["Nguy cơ (%)"].is_monotonic_decreasing
    assert cli.main(["score", str(source), "-o", str(output), "--slots", "0", "--model", str(model_path)]) == 2


def test_formula_guard_covers_headers_and_every_text_column_type():
    """pandas 3 lưu chữ bằng kiểu ``str`` thay cho ``object``: ô và tiêu đề đều phải được vô hiệu hoá."""
    frame = pd.DataFrame({"=HYPERLINK(1)": ["=1+1", "bình thường"], "Ghi chú": pd.Series(["+84", None], dtype="string"),
                          "Tuổi": [30, 40]})
    safe = batch.csv_safe(frame)
    assert not any(str(column).startswith(("=", "+", "-", "@")) for column in safe.columns)
    assert not any(str(value).startswith(("=", "+", "@")) for column in safe.columns[:2] for value in safe[column].dropna())
    assert safe["Tuổi"].tolist() == [30, 40] and safe.iloc[1, 0] == "bình thường"


# --- Báo cáo một hồ sơ -----------------------------------------------------------
def test_report_states_the_result_and_its_limits(engine, profile, tmp_path):
    built = report.build_report(engine, profile, label="HS<002>")
    assessment = engine.assess(profile)
    markdown, html = built.to_markdown(), built.to_html()
    for text in (markdown, html):
        assert pct(assessment.probability) in text and assessment.band_label in text
        assert "115" in text and "không phải chẩn đoán y khoa" in text
        assert "Bỏ thuốc lá" in text                               # hồ sơ mẫu đang hút thuốc
        assert "Giới hạn cần biết" in text
        assert report.TIME_FRAME_NOTE in text                     # con số không gắn với số năm cụ thể
        assert "Hoa Kỳ" in text and "Việt Nam" in text            # học từ dữ liệu Hoa Kỳ, chưa kiểm định ở Việt Nam
        assert "Môi trường sống" in text and FEATURES["pm25"].label in text
    assert "HS&lt;002&gt;" in html and "HS<002>" not in html      # nhãn tự do được escape
    assert html.count("<tr") >= len(FEATURE_NAMES) * 2            # bảng hồ sơ + bảng yếu tố
    assert report.write_report(built, tmp_path / "bc.html").read_text(encoding="utf-8") == html
    assert report.write_report(built, tmp_path / "bc.md").read_text(encoding="utf-8") == markdown
    with pytest.raises(ValueError):
        report.write_report(built, tmp_path / "bc.docx")


def test_report_environment_block_and_plain_variant(engine, profile):
    built = report.build_report(engine, {**profile, "pm25": 30.0, "no2": float("nan")})
    rows = {name: (value, remark) for name, value, remark in built.environment_rows}
    assert list(rows) == [FEATURES[name].label for name in ENVIRONMENT_FEATURES]
    assert "ngoài khoảng" in rows[FEATURES["pm25"].label][1]        # 30 µg/m³ vượt khoảng 4,6-11,1 đã học
    assert rows[FEATURES["no2"].label] == ("Không có số đo", report.ENVIRONMENT_MISSING)
    assert guidelines.STATUS_LABELS[guidelines.PROXY] in rows[FEATURES["ozone"].label][1]

    plain = built.to_html(plain=True)                               # bản cho người không chuyên (web doanh nghiệp)
    for word in TECHNICAL_WORDS:
        assert word not in plain, word
    assert "không phải chẩn đoán y khoa" in plain and "115" in plain
    assert report.PLAIN_NOTES[0] in plain and "Hoa Kỳ" in plain and "Việt Nam" in plain
    assert "Môi trường sống" in plain and "trong đợt này" in plain and "Trong 100 người" not in plain


# --- Dòng lệnh -------------------------------------------------------------------
def test_cli_predict_prints_result_scenario_and_writes_report(engine, model_path, tmp_path, capsys):
    target = tmp_path / "bao_cao.html"
    code = cli.main(["predict", "--model", model_path, "--sample", "2",
                     "--what-if", "smoking=never smoked", "bmi=25", "--report", str(target)])
    printed = capsys.readouterr().out
    sample = list(SAMPLE_PROFILES.values())[1]
    assert code == 0 and pct(engine.assess(sample).probability) in printed
    assert "Nếu Hút thuốc = Chưa bao giờ hút" in printed and "không phải chẩn đoán" in printed
    assert target.is_file() and "<html" in target.read_text(encoding="utf-8")


def test_cli_predict_accepts_typed_flags_and_emits_json(engine, model_path, capsys):
    code = cli.main(["predict", "--model", model_path, "--age", "67", "--gender", "nữ", "--hypertension", "có",
                     "--diabetes", "tiền đái tháo đường", "--heart-attack", "không", "--coronary", "không",
                     "--kidney", "0", "--copd", "0", "--depression", "có", "--cholesterol", "có",
                     "--smoking", "đã bỏ thuốc", "--pm25", "12,5", "--as-json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    typed = payload["profile"]
    assert typed["bmi"] is None and typed["smoking_status"] == "formerly smoked" and typed["diabetes"] == "prediabetes"
    assert typed["pm25"] == 12.5 and typed["ozone"] is None        # số đo môi trường không bắt buộc
    assert typed["heavy_drinking"] == typed["physical_activity"] == "Unknown"
    expected = engine.assess({**typed}).probability
    assert payload["assessment"]["probability"] == pytest.approx(expected, abs=1e-4)
    assert payload["assessment"]["out_of_range"] == ["pm25"]
    assert len(payload["explanation"]["contributions"]) == len(FEATURE_NAMES)


def test_cli_template_then_score(model_path, tmp_path, capsys):
    template = tmp_path / "ho_so_mau.csv"
    assert cli.main(["template", str(template)]) == 0
    assert cli.main(["template", str(template)]) == 2              # không ghi đè tệp người dùng đã điền
    assert cli.main(["template", str(template), "--force"]) == 0
    capsys.readouterr()
    assert cli.main(["score", str(template), "--model", model_path]) == 0
    printed = capsys.readouterr().out
    output = tmp_path / "ho_so_mau_ket_qua.xlsx"
    assert "Đã chấm 3 trên 3 hồ sơ." in printed and output.is_file()
    assert "Ghi chú khi đọc tệp" in printed and "Không có số đo môi trường" in printed
    scored = pd.read_excel(io.BytesIO(output.read_bytes()))
    assert len(scored) == 3 and batch.VI_HEADERS["risk_percent"] in scored.columns
    # Số đo môi trường của nơi mọi người trong tệp sống: khai một lần trên dòng lệnh.
    machine = tmp_path / "kq.csv"
    assert cli.main(["score", str(template), "--model", model_path, "--pm25", "25", "--unhealthy-days", "30",
                     "-o", str(machine), "--headers", "en"]) == 0
    assert "Bụi mịn PM2.5 25,0 µg/m³ (3 hồ sơ)" in capsys.readouterr().out
    table = pd.read_csv(machine)
    assert list(table["pm25"]) == [25.0] * 3 and list(table["unhealthy_days"]) == [30.0] * 3
    assert cli.main(["score", str(template), "--model", model_path, "--pm25", "999"]) == 2
    assert "không hợp lệ" in capsys.readouterr().err


def test_cli_reports_mistakes_without_a_traceback(model_path, tmp_path, capsys):
    assert cli.main(["predict", "--model", model_path, "--age", "30"]) == 2
    assert "thiếu" in capsys.readouterr().err                       # bệnh nền của một hồ sơ đơn lẻ phải nêu rõ
    assert cli.main(["predict", "--model", model_path, "--sample", "9"]) == 2
    assert cli.main(["predict", "--model", model_path, "--sample", "1", "--what-if", "tuoi"]) == 2
    assert cli.main(["predict", "--model", model_path, "--sample", "1", "--report", "bc.pdf"]) == 2
    capsys.readouterr()
    # Từng nhồi máu cơ tim nhưng ghi không có bệnh mạch vành: vẫn chấm như đã khai, chỉ nhắc trên stderr.
    assert cli.main(["predict", "--model", model_path, "--sample", "1", "--coronary", "0", "--heart-attack", "1"]) == 0
    assert "kiểm tra lại cột Bệnh mạch vành" in capsys.readouterr().err
    assert cli.main(["score", str(tmp_path / "khong_co.csv"), "--model", model_path]) == 2
    assert cli.main(["predict", "--model", str(tmp_path / "khong_co.joblib"), "--sample", "1"]) == 2
    capsys.readouterr()
    with pytest.raises(SystemExit):                                 # lệnh của bản trước đã bỏ
        cli.main(["notebooks"])
    capsys.readouterr()


@pytest.mark.parametrize("command", ["predict", "score"])
def test_cli_help_lists_the_feature_flags(command, capsys):
    with pytest.raises(SystemExit) as stopped:
        cli.main([command, "--help"])
    printed = " ".join(capsys.readouterr().out.split())
    assert stopped.value.code == 0
    for name in (FEATURE_NAMES if command == "predict" else ENVIRONMENT_FEATURES):
        assert f"--{name.replace('_', '-')}" in printed, name
    assert "% số ngày" in printed                                   # dấu % trong đơn vị không làm hỏng lời trợ giúp


def test_cli_info_works_with_minimal_metadata(model_path, capsys):
    assert cli.main(["info", "--model", model_path]) == 0
    printed = capsys.readouterr().out
    assert "LightGBM (test)" in printed and f"{len(FEATURE_NAMES)} thông tin" in printed
    assert "Hoa Kỳ" in printed and "Việt Nam" in printed


def test_cli_check_needs_the_model_but_not_the_training_data(model_path, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_missing_packages", lambda packages: [])
    monkeypatch.setattr(agent, "has_credentials", lambda: False)
    monkeypatch.setattr(config, "DATASET_PATH", tmp_path / "khong_co.parquet")
    assert cli.main(["check", "--model", model_path]) == 0         # chấm điểm và web chỉ cần tệp mô hình
    printed = capsys.readouterr().out
    assert "LightGBM (test)" in printed and "khong_co.parquet" in printed and "THIẾU" not in printed
    assert cli.main(["check", "--model", str(tmp_path / "khong_co.joblib")]) == 1
    assert "Chưa có mô hình" in capsys.readouterr().out


def test_a_program_installed_away_from_its_folder_says_how_to_fix_it(tmp_path, monkeypatch):
    """``pip install`` không có -e thì mã nằm trong site-packages còn mô hình nằm ở thư mục dự án: phải nói đúng cách sửa, đừng bảo huấn luyện lại."""
    from stroke_advisor.prediction_engine import PredictionEngine

    missing = tmp_path / "khong_co.joblib"
    with pytest.raises(FileNotFoundError, match="run_pipeline"):
        PredictionEngine.load(missing)
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    with pytest.raises(FileNotFoundError) as caught:
        PredictionEngine.load(missing)
    assert 'pip install -e ".[web]"' in str(caught.value) and "run_pipeline" not in str(caught.value)


def test_cli_app_serves_the_web_app_and_pipeline_runs_the_steps_in_order(tmp_path, monkeypatch, capsys):
    import stroke_advisor.web.__main__ as web_cli

    served = []
    monkeypatch.setattr(cli, "_missing_packages", lambda packages: [])
    monkeypatch.setattr(web_cli, "main", lambda argv: served.append(argv) or 0)
    assert cli.main(["app", "--host", "0.0.0.0", "--port", "8123"]) == 0
    assert served == [["serve", "--host", "0.0.0.0", "--port", "8123"]]

    # --demo: tạo dữ liệu thử ở lần đầu, các lần sau mở lại đúng tệp đó và luôn chỉ chỗ xem mật khẩu.
    made, trial = [], tmp_path / "thu.db"
    monkeypatch.setattr(web_cli, "create_demo", lambda path: made.append(path) or path.write_bytes(b""))
    capsys.readouterr()
    for _ in range(2):
        served.clear()
        assert cli.main(["app", "--demo", "--db", str(trial)]) == 0
        assert served == [["serve", "--backup-dir", "khong", "--db", str(trial)]] and "thu-tai-khoan.txt" in capsys.readouterr().out
    assert made == [trial]

    # Mỗi bước được nạp ngay trước khi chạy và nhận fast nếu hàm run của nó có tham số đó.
    seen = []
    fakes = {".training": types.SimpleNamespace(run=lambda fast=False: seen.append(("training", fast))),
             ".imbalance": types.SimpleNamespace(run=lambda: seen.append(("imbalance", None)))}
    with monkeypatch.context() as patch:
        patch.setattr(cli.importlib, "import_module", lambda name, package=None: fakes[name])
        cli._run_step("training", True)
        cli._run_step("imbalance", True)
    assert seen == [("training", True), ("imbalance", None)]

    ran = []
    dataset = tmp_path / "dataset.parquet"
    dataset.write_bytes(b"")
    monkeypatch.setattr(config, "DATASET_PATH", dataset)
    monkeypatch.setattr(config, "OPTUNA_TRIALS", config.OPTUNA_TRIALS)   # --trials đổi hằng số này: trả lại sau bài
    monkeypatch.setattr(cli, "_run_step", lambda module, fast: ran.append((module, fast)))
    assert cli.main(["pipeline", "--fast"]) == 0
    assert ran == [("eda", True), ("imbalance", True), ("training", True), ("sensitivity", True),
                   ("explain_report", True), ("goal", True), ("demo_page", True)]
    ran.clear()
    assert cli.main(["pipeline", "--steps", "explain", "train", "--trials", "3"]) == 0
    assert ran == [("training", False), ("explain_report", False)] and config.OPTUNA_TRIALS == 3
    monkeypatch.setattr(config, "DATASET_PATH", tmp_path / "khong_co.parquet")
    assert cli.main(["pipeline"]) == 2 and "scripts/01_build_dataset.py" in capsys.readouterr().err
