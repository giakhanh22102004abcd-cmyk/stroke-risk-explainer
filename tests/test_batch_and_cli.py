"""Kiểm thử các công cụ làm việc hằng ngày: đọc giá trị thân thiện, chấm điểm hàng loạt,
báo cáo một hồ sơ, lệnh ``stroke-advisor`` và chế độ "Nhiều hồ sơ" của ứng dụng."""

from __future__ import annotations

import io
import json
import math

import pandas as pd
import pytest

from stroke_advisor import agent, batch, cli, config, guidelines, report
from stroke_advisor.formatting import pct
from stroke_advisor.prediction_engine import BAND_LABELS
from stroke_advisor.schema import FEATURE_NAMES, FEATURES, SAMPLE_PROFILES, ProfileError, parse_profile, parse_value

VIETNAMESE_FILE = (
    "Mã;Giới tính;Tuổi;Tăng huyết áp;Bệnh tim;Tình trạng hôn nhân;Loại công việc;Nơi cư trú;"
    "Đường huyết;BMI;Hút thuốc\n"
    "A1;Nam;67;Có;Không;Yes;Tự kinh doanh;Thành thị;228,7;36,6;Đã bỏ thuốc\n"
    "A2;Nữ;abc;0;0;No;Private;Rural;90;;\n"
    "A3;nu;30;0;0;No;children;Rural;90;;\n"
    "A4;female;45;0;0;yes;govt_job;urban;88.5;;\n"
)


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
        ("smoking_status", "Đang hút", "smokes"),
        ("smoking_status", "dang hut", "smokes"),
        ("smoking_status", None, "Unknown"),
        ("smoking_status", "Không rõ", "Unknown"),
        ("work_type", "self employed", "Self-employed"),
        ("Residence_type", "thành thị", "Urban"),
        ("hypertension", "Có", 1),
        ("hypertension", 1.0, 1),
        ("heart_disease", "no", 0),
        ("bmi", "28,5", 28.5),
        ("age", "67", 67.0),
        ("ever_married", "Có", "Yes"),
        ("ever_married", "chưa kết hôn", "No"),
        ("ever_married", 1, "Yes"),
        ("ever_married", 0.0, "No"),
        ("smoking_status", "Chưa từng hút", "never smoked"),
        ("gender", "nữ giới", "Female"),
    ],
)
def test_parse_value_accepts_friendly_input(name, raw, expected):
    assert parse_value(name, raw) == expected


def test_parse_value_blank_bmi_is_missing_but_other_blanks_fail():
    assert math.isnan(parse_value("bmi", "N/A"))
    assert math.isnan(parse_value("bmi", float("nan")))
    for name, raw in [("age", None), ("age", "abc"), ("age", 150), ("gender", "Other"), ("hypertension", 2),
                      ("khong_co", 1)]:
        with pytest.raises(ProfileError):
            parse_value(name, raw)


def test_parse_value_lists_vietnamese_choices_when_a_category_is_unknown():
    with pytest.raises(ProfileError, match="Chưa bao giờ hút, Đã bỏ thuốc, Đang hút, Không rõ"):
        parse_value("smoking_status", "thỉnh thoảng")
    with pytest.raises(ProfileError, match="Chưa từng kết hôn, Đã từng kết hôn"):
        parse_value("ever_married", 2)


def test_parse_profile_matches_strict_validation(profile):
    typed = {**profile, "gender": "nam", "smoking_status": "ĐANG HÚT", "hypertension": "có", "bmi": "29,5"}
    assert parse_profile(typed) == parse_profile(profile)
    with pytest.raises(ProfileError, match="thiếu"):
        parse_profile({"age": 40})


# --- Chấm điểm hàng loạt --------------------------------------------------------
def test_template_scores_exactly_like_the_single_profile_screen(engine):
    frame = batch.read_table(batch.template_csv_bytes(), "ho_so_mau.csv")
    result = batch.score_frame(engine, frame)
    assert result.n_scored == result.n_total == len(SAMPLE_PROFILES) and result.n_errors == 0
    exported = result.export()
    for (_, row), profile in zip(exported.iterrows(), SAMPLE_PROFILES.values()):
        assessment = engine.assess(profile)
        assert row[batch.VI_HEADERS["risk_percent"]] == pytest.approx(round(assessment.probability * 100, 1))
        assert row[batch.VI_HEADERS["band"]] == assessment.band_label
        assert row[batch.VI_HEADERS["flagged"]] == ("Có" if assessment.flagged else "Không")
    assert list(exported[batch.ID_TEMPLATE_COLUMN]) == ["HS001", "HS002", "HS003"]
    assert sum(result.band_counts.values()) == result.n_scored


def test_batch_reads_vietnamese_headers_and_keeps_bad_rows_with_a_reason(engine):
    result = batch.score_frame(engine, batch.read_table(VIETNAMESE_FILE.encode("utf-8"), "ho_so.csv"))
    table = result.table
    assert list(table["status"]) == ["ok", "error", "error", "ok"]
    assert list(table["Mã"]) == ["A1", "A2", "A3", "A4"]            # cột lạ được giữ, đúng thứ tự
    assert list(table["row"]) == [2, 3, 4, 5]                        # số dòng như khi mở bằng Excel
    assert table.loc[0, "gender"] == "Male" and table.loc[0, "avg_glucose_level"] == pytest.approx(228.7)
    assert "Tuổi" in table.loc[1, "note"] and "Trẻ em" in table.loc[2, "note"]
    assert "BMI bỏ trống" in table.loc[3, "note"] and table.loc[3, "smoking_status"] == "Unknown"
    assert pd.isna(table.loc[1, "risk_percent"]) and table.loc[1, "band"] is None
    assert result.n_errors == 2 and len(result.errors) == 2
    assert table.loc[0, "top_increase"]                              # có nêu yếu tố làm tăng nguy cơ
    assert any("2 dòng không chấm được" in line for line in result.summary_lines())


def test_batch_can_hold_rows_without_bmi_instead_of_ranking_them(engine):
    frame = batch.template_frame()
    frame["bmi"] = frame["bmi"].astype(object)
    frame.loc[0, "bmi"] = None
    loose = batch.score_frame(engine, frame).table                  # Streamlit, dòng lệnh: chấm tạm, có ghi chú
    assert loose.loc[0, "status"] == "ok" and "tạm tính" in loose.loc[0, "note"]
    strict = batch.score_frame(engine, frame, require_bmi=True)     # web doanh nghiệp: chờ bổ sung BMI
    assert strict.table.loc[0, "status"] == "error" and strict.table.loc[0, "note"].startswith("Thiếu BMI")
    assert strict.n_scored == len(frame) - 1
    assert "bắt buộc" in batch.column_guide(True).set_index("Cột").loc["bmi", "Giá trị hợp lệ"]
    assert "có thể bỏ trống" in batch.column_guide().set_index("Cột").loc["bmi", "Giá trị hợp lệ"]


def test_reason_columns_skip_indirect_and_blank_factors(engine):
    table = batch.score_frame(engine, batch.demo_frame(engine, 100)).table
    reasons = " ".join(table["top_increase"]) + " ".join(table["top_decrease"])
    assert "Tuổi (" in reasons                                       # vẫn còn lý do để đọc
    for hidden in [FEATURES[name].label for name in guidelines.PROXY_FEATURES] + ["Không rõ"]:
        assert hidden not in reasons, hidden


def test_batch_converts_glucose_in_mmol_and_reads_headers_with_units(engine):
    frame = batch.template_frame().rename(columns={"avg_glucose_level": "Đường huyết (mmol/L)", "bmi": "BMI [kg/m2]"})
    frame["Đường huyết (mmol/L)"] = ["5,6", 7.2, 120]
    table = batch.score_frame(engine, frame).table
    assert list(table["status"]) == ["ok", "ok", "error"]
    assert list(table["avg_glucose_level"][:2]) == [pytest.approx(100.8), pytest.approx(129.6)]
    assert "5,6 mmol/L đã đổi thành 100,8 mg/dL" in table.loc[0, "note"]
    assert "2,3-22,2 mmol/L" in table.loc[2, "note"]               # cột ghi mmol: 120 là nhập nhầm

    plain = batch.template_frame()
    plain["avg_glucose_level"] = [6.1, 95, 30]                      # không ghi đơn vị: chỉ đổi giá trị dưới 40
    table = batch.score_frame(engine, plain).table
    assert table.loc[0, "avg_glucose_level"] == pytest.approx(109.8) and "mmol/L" in table.loc[0, "note"]
    assert table.loc[1, "avg_glucose_level"] == 95 and "mmol" not in table.loc[1, "note"]
    assert table.loc[2, "status"] == "error"                        # 30 x 18 = 540, ngoài 40-400


def test_batch_without_explanations_and_file_level_errors(engine):
    frame = batch.template_frame()
    result = batch.score_frame(engine, frame, explain=False)
    assert "top_increase" not in result.table.columns and not result.explained
    with pytest.raises(batch.BatchError, match="thiếu cột"):
        batch.score_frame(engine, frame.drop(columns=["age", "bmi"]))
    with pytest.raises(batch.BatchError, match="không có dòng"):
        batch.score_frame(engine, frame.head(0))
    with pytest.raises(batch.BatchError, match="giới hạn"):
        batch.score_frame(engine, pd.concat([frame] * (batch.MAX_ROWS // len(frame) + 1)))
    with pytest.raises(batch.BatchError, match="Không tìm thấy"):
        batch.read_table("khong_ton_tai.csv")
    with pytest.raises(batch.BatchError, match="chưa được hỗ trợ"):
        batch.read_table(b"x", "ho_so.pdf")


def test_batch_exports_round_trip_and_can_be_rescored(engine, tmp_path):
    result = batch.score_frame(engine, batch.template_frame())
    excel = batch.write_result(result, tmp_path / "kq.xlsx", engine)
    csv = batch.write_result(result, tmp_path / "kq.csv", engine, headers="en", sort=True)
    sheets = pd.read_excel(excel, sheet_name=None)
    assert list(sheets) == ["Kết quả", "Ghi chú"]
    assert batch.DISCLAIMER in set(sheets["Ghi chú"]["Nội dung"])
    assert list(sheets["Kết quả"][batch.VI_HEADERS["band"]]) == [
        BAND_LABELS[band] for band in result.table["band"]]
    machine = pd.read_csv(csv)
    assert set(machine["band"]) <= {"low", "moderate", "high"}
    assert machine["risk_percent"].is_monotonic_decreasing
    # Chấm lại chính tệp kết quả: các cột kết quả cũ được thay, không nhân đôi.
    again = batch.score_frame(engine, batch.read_table(excel))
    assert list(again.table.columns) == list(result.table.columns)
    assert list(again.table["risk_percent"]) == list(result.table["risk_percent"])
    with pytest.raises(batch.BatchError):
        batch.write_result(result, tmp_path / "kq.txt", engine)


def test_column_guide_covers_every_feature():
    guide = batch.column_guide()
    assert list(guide["Cột"]) == FEATURE_NAMES
    assert batch.resolve_column("Đường huyết") == "avg_glucose_level" and batch.resolve_column("xyz") is None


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
    assert "HS&lt;002&gt;" in html and "HS<002>" not in html      # nhãn tự do được escape
    assert html.count("<tr") >= len(FEATURE_NAMES) * 2            # bảng hồ sơ + bảng yếu tố
    assert report.write_report(built, tmp_path / "bc.html").read_text(encoding="utf-8") == html
    assert report.write_report(built, tmp_path / "bc.md").read_text(encoding="utf-8") == markdown
    with pytest.raises(ValueError):
        report.write_report(built, tmp_path / "bc.docx")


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
    code = cli.main(["predict", "--model", model_path, "--age", "67", "--gender", "nữ", "--hypertension", "không",
                     "--heart-disease", "có", "--married", "yes", "--work", "tự kinh doanh",
                     "--residence", "thành thị", "--glucose", "228,7", "--smoking", "đã bỏ thuốc", "--as-json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["profile"]["bmi"] is None and payload["profile"]["smoking_status"] == "formerly smoked"
    expected = engine.assess({**payload["profile"]}).probability
    assert payload["assessment"]["probability"] == pytest.approx(expected, abs=1e-4)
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
    scored = pd.read_excel(io.BytesIO(output.read_bytes()))
    assert len(scored) == 3 and batch.VI_HEADERS["risk_percent"] in scored.columns


def test_cli_reports_mistakes_without_a_traceback(model_path, tmp_path, capsys):
    assert cli.main(["predict", "--model", model_path, "--age", "30"]) == 2
    assert "thiếu" in capsys.readouterr().err
    assert cli.main(["predict", "--model", model_path, "--sample", "9"]) == 2
    assert cli.main(["predict", "--model", model_path, "--sample", "1", "--what-if", "tuoi"]) == 2
    assert cli.main(["predict", "--model", model_path, "--sample", "1", "--report", "bc.pdf"]) == 2
    assert cli.main(["score", str(tmp_path / "khong_co.csv"), "--model", model_path]) == 2
    assert cli.main(["predict", "--model", str(tmp_path / "khong_co.joblib"), "--sample", "1"]) == 2
    capsys.readouterr()


def test_cli_info_works_with_minimal_metadata(model_path, capsys):
    assert cli.main(["info", "--model", model_path]) == 0
    assert "LightGBM (test)" in capsys.readouterr().out


# --- Ứng dụng: chế độ nhiều hồ sơ -------------------------------------------------
def test_streamlit_batch_mode_scores_the_demo_file(monkeypatch):
    if not config.ENGINE_PATH.exists():
        pytest.skip("Chưa có mô hình: chạy python scripts/run_pipeline.py trước.")
    from streamlit.testing.v1 import AppTest

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(agent, "has_credentials", lambda: False)
    app = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=120).run()
    sample = next(button for button in app.button if (button.key or "").startswith("sample_main_"))
    app = sample.click().run()
    assert any(item.proto.label.startswith("Tải báo cáo") for item in app.get("download_button"))
    age = app.session_state["in_age"]

    app = app.segmented_control(key="mode").set_value("Nhiều hồ sơ").run()
    assert not app.exception and not app.tabs
    app = next(button for button in app.button if button.key == "batch_demo").click().run()
    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Hồ sơ đã chấm"] == "50/50"
    assert sum(int(metrics[f"Nhóm {label}"]) for label in BAND_LABELS.values()) == 50
    labels = [item.proto.label for item in app.get("download_button")]
    assert "Tải kết quả (Excel)" in labels and "Tải kết quả (CSV)" in labels

    app = app.segmented_control(key="mode").set_value("Một hồ sơ").run()
    assert not app.exception and len(app.tabs) == 5                 # kết quả một hồ sơ vẫn còn nguyên
    app = app.button(key="edit_profile").click().run()               # biểu mẫu vẫn giữ giá trị đã nhập
    assert not app.exception and app.number_input(key="in_age").value == age
