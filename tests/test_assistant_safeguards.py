"""Những hàng rào quanh trợ lý AI: khoá lấy từ đâu, con số được diễn giải thế nào, mô phỏng được cảnh báo ra sao.

Bổ sung cho ``test_live_sdk_contract.py`` (vòng lặp hội thoại trên SDK thật) và ``test_agent.py`` (client giả
lập). Không bài nào ở đây gọi mạng.

Các quy tắc nội dung của lược đồ 19 yếu tố được kiểm ở ba nơi chúng được ghi: lời dặn hệ thống
(``agent.SYSTEM_PROMPT``), ngữ cảnh gửi kèm câu hỏi đầu tiên (``agent.build_context``) và kết quả công cụ.
"""

from __future__ import annotations

import json
import os

import anthropic
import pytest

from stroke_advisor import agent, config, guidelines
from stroke_advisor.agent import Notice, StrokeAdvisor, ToolEvent
from stroke_advisor.formatting import in_100, pct, relative_to_average
from stroke_advisor.prediction_engine import (
    CAUTION_AGAINST_GUIDELINE,
    CAUTION_NO_RESPONSE,
    CAUTION_OUT_OF_RANGE,
    CAUTION_UNCHANGED,
    CAUTION_UNREACHABLE,
    WhatIfResult,
)
from stroke_advisor.schema import FEATURE_NAMES, FEATURES, SAMPLE_PROFILES, ProfileError, validate_changes
from test_agent import FakeClient, _message
from test_agent import _text as fake_text
from test_agent import _tool_use as fake_tool_use
from test_live_sdk_contract import FakeServer, _events, _text, _texts, _tool_events, _tool_use

LABEL = "đã từng được bác sĩ cho biết bị đột quỵ"      # điều mô hình ước tính xác suất của
CAUTION_KINDS = (CAUTION_UNCHANGED, CAUTION_UNREACHABLE, CAUTION_OUT_OF_RANGE, CAUTION_AGAINST_GUIDELINE,
                 CAUTION_NO_RESPONSE)

# --- Tệp .env ----------------------------------------------------------------
ENV_TEXT = """\
# chú thích
ANTHROPIC_API_KEY = "khoa-trong-tep"
STROKE_ADVISOR_MODEL=claude-sonnet-5-5   # chú thích cuối dòng
export STROKE_ADVISOR_EFFORT='low'
STROKE_ADVISOR_MAX_TOKENS=
dong khong hop le
"""


def test_env_file_is_parsed_without_touching_the_process_environment(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text(ENV_TEXT, encoding="utf-8")
    monkeypatch.delenv("STROKE_ADVISOR_MODEL", raising=False)
    values = config.read_env_file(path)
    assert values == {"ANTHROPIC_API_KEY": "khoa-trong-tep", "STROKE_ADVISOR_MODEL": "claude-sonnet-5-5",
                      "STROKE_ADVISOR_EFFORT": "low"}          # giá trị rỗng và dòng hỏng bị bỏ qua
    assert "STROKE_ADVISOR_MODEL" not in os.environ
    assert config.read_env_file(tmp_path / "khong_co") == {}


def test_settings_prefer_the_environment_then_the_env_file(monkeypatch):
    monkeypatch.setattr(config, "DOTENV", {"STROKE_ADVISOR_MODEL": "tu-tep"})
    monkeypatch.delenv("STROKE_ADVISOR_MODEL", raising=False)
    assert config.setting("STROKE_ADVISOR_MODEL", "mac-dinh") == "tu-tep"
    monkeypatch.setenv("STROKE_ADVISOR_MODEL", "tu-moi-truong")
    assert config.setting("STROKE_ADVISOR_MODEL", "mac-dinh") == "tu-moi-truong"
    assert config.setting("KHONG_DAT", "mac-dinh") == "mac-dinh"


def test_the_test_suite_never_reads_a_real_env_file():
    assert config.DOTENV == {}


# --- Thông tin đăng nhập -------------------------------------------------------
@pytest.fixture
def no_login_profile(monkeypatch):
    monkeypatch.setattr(agent, "_login_profile_host", lambda: None)


def test_without_any_credentials_the_assistant_is_off(no_login_profile):
    assert agent.credentials() is None and not agent.has_credentials()


def test_ambient_credentials_are_named_and_flagged(no_login_profile, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "phien-cua-chuong-trinh-khac")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://cong-noi-bo.example/v1")
    monkeypatch.setenv("CLAUDECODE", "1")
    access = agent.credentials()
    assert access.source == agent.SOURCE_ENV_TOKEN and access.host == "cong-noi-bo.example"
    assert "ANTHROPIC_AUTH_TOKEN" in access.label
    warnings = " ".join(access.warnings)
    assert "cong-noi-bo.example" in warnings and "thừa hưởng" in warnings

    monkeypatch.setenv("ANTHROPIC_API_KEY", "khoa-cua-phien")
    monkeypatch.delenv("ANTHROPIC_BASE_URL")
    monkeypatch.delenv("CLAUDECODE")
    access = agent.credentials()
    assert access.source == agent.SOURCE_ENV_KEY and access.host == "api.anthropic.com" and access.warnings == []


def test_the_project_env_file_wins_over_inherited_credentials(no_login_profile, monkeypatch):
    """Khoá của dự án không bao giờ bị gửi kèm phiên đăng nhập hay máy chủ của một chương trình khác."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "khoa-thua-huong")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "phien-thua-huong")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://noi-khac.example")
    monkeypatch.setattr(config, "DOTENV", {"ANTHROPIC_API_KEY": "khoa-cua-du-an"})

    access = agent.credentials()
    assert access.source == agent.SOURCE_DOTENV and access.host == "api.anthropic.com"
    assert ".env" in access.label and access.warnings == []
    assert "khoa-cua-du-an" not in repr(access)                  # đối tượng mô tả không chứa bản thân khoá

    client = agent.new_client()                                  # SDK thật, không gọi mạng
    assert client.api_key == "khoa-cua-du-an" and client.auth_token is None
    assert client.base_url.host == "api.anthropic.com"


def test_setup_hint_is_actionable_on_windows():
    assert "ANTHROPIC_API_KEY" in agent.SETUP_HINT and ".env" in agent.SETUP_HINT
    assert "platform.claude.com/settings/keys" in agent.SETUP_HINT and "ant auth login" not in agent.SETUP_HINT


# --- Đầu vào do mô hình sinh ra --------------------------------------------------
@pytest.mark.parametrize("changes", [
    {"age": True},                              # True không phải là 1 tuổi
    {"age": 10 ** 400},                         # số nguyên quá lớn
    {"gender": ["Male"]},
    {"smoking_status": {"value": "smokes"}},
    {"diabetes": 1},                            # đái tháo đường có ba mức ghi bằng chữ, không phải 0/1
    {"pm25": "cao"},
    {"pm25": 500},                              # ngoài giới hạn chấp nhận của lược đồ
    {"work_type": "Private"},                   # yếu tố của lược đồ cũ
])
def test_wrongly_typed_values_are_rejected_with_a_readable_error(changes):
    with pytest.raises(ProfileError):
        validate_changes(changes)


def test_whole_floats_are_accepted_for_yes_no_factors():
    assert validate_changes({"hypertension": 1.0, "heart_attack": 0.0}) == {"hypertension": 1, "heart_attack": 0}
    with pytest.raises(ProfileError):
        validate_changes({"hypertension": 0.5})


# --- Lưu ý đi kèm một kịch bản what-if -------------------------------------------
def test_expected_change_describes_transitions_not_values():
    expected = guidelines.expected_change
    assert expected("smoking_status", "smokes", "formerly smoked") == "decrease"
    assert expected("smoking_status", "never smoked", "smokes") == "increase"
    assert expected("smoking_status", "smokes", "Unknown") is None
    assert expected("age", 60, 70) == "increase" and expected("age", 60, 60) is None
    assert expected("hypertension", 1, 0) == "decrease"
    assert expected("bmi", 32, 27) == "decrease" and expected("bmi", 22, 17) is None
    assert expected("diabetes", "prediabetes", "yes") == "increase"
    assert expected("physical_activity", "no", "yes") == "decrease"
    assert expected("physical_activity", "Unknown", "yes") is None
    assert expected("pm25", 10.5, 6.0) == "decrease" and expected("no2", 5.0, 15.0) == "increase"
    assert expected("pm25", None, 6.0) is None                      # chưa có số đo thì không có bước chuyển
    assert expected("gender", "Male", "Female") is None
    for name in guidelines.PROXY_FEATURES:                         # biến bối cảnh: y văn không có kỳ vọng
        assert expected(name, 10.0, 25.0) is None and expected(name, 25.0, 10.0) is None


def test_change_check_compares_the_model_with_the_guideline():
    check = guidelines.change_check
    assert check("smoking_status", "smokes", "formerly smoked", +0.003) == guidelines.INCONSISTENT
    assert check("smoking_status", "smokes", "formerly smoked", -0.010) == guidelines.CONSISTENT
    assert check("age", 80, 90, 0.0) == guidelines.NEGLIGIBLE_EFFECT   # mọi tuổi từ 80 được gộp thành một mức
    assert check("pm25", 7.5, 10.5, -0.004) == guidelines.INCONSISTENT
    assert check("gender", "Male", "Female", 0.02) is None
    assert check("ozone", 30.0, 45.0, 0.02) is None                    # biến bối cảnh không được đối chiếu


def _kinds(result: WhatIfResult) -> set[str]:
    return {caution.kind for caution in result.cautions}


def test_what_if_reports_the_effect_of_each_factor_alone(engine, profile):
    changes = {"smoking_status": "formerly smoked", "bmi": 24, "age": profile["age"]}
    result = engine.what_if(profile, changes)
    assert set(result.effects) == {"smoking_status", "bmi"}       # yếu tố không đổi thì không có tác động
    for name, effect in result.effects.items():
        alone = engine.what_if(profile, {name: changes[name]})
        assert effect == pytest.approx(alone.delta, abs=1e-9)
    assert CAUTION_UNCHANGED in _kinds(result)


def test_what_if_flags_values_outside_the_training_data(engine, profile):
    """Mô hình học từ các vùng đô thị Hoa Kỳ: PM2.5 của nhiều thành phố châu Á nằm ngoài khoảng đã học."""
    result = engine.what_if(profile, {"pm25": 35})
    (caution,) = [item for item in result.cautions if item.kind == CAUTION_OUT_OF_RANGE]
    assert caution.feature == "pm25" and "35,0 µg/m³" in caution.text and "4,6–11,1 µg/m³" in caution.text
    assert "vùng đô thị Hoa Kỳ" in caution.text
    assert caution.text in result.to_dict()["cautions"]
    assert CAUTION_OUT_OF_RANGE not in _kinds(engine.what_if(profile, {"pm25": 9}))
    # Tuổi được chặn ở 80 chứ không nằm ngoài khoảng: không báo "ngoài dữ liệu" cho người 95 tuổi.
    assert CAUTION_OUT_OF_RANGE not in _kinds(engine.what_if(profile, {"age": 95}))


def test_what_if_flags_scenarios_that_cannot_happen(engine, profile):
    assert CAUTION_UNREACHABLE in _kinds(engine.what_if(profile, {"smoking_status": "never smoked"}))
    assert CAUTION_UNREACHABLE in _kinds(engine.what_if(profile, {"hypertension": 0}))
    assert CAUTION_UNREACHABLE in _kinds(engine.what_if(profile, {"age": 40}))
    assert CAUTION_UNREACHABLE in _kinds(engine.what_if({**profile, "diabetes": "yes"}, {"diabetes": "no"}))
    assert CAUTION_UNREACHABLE not in _kinds(engine.what_if(profile, {"smoking_status": "formerly smoked"}))
    assert CAUTION_UNREACHABLE not in _kinds(engine.what_if(profile, {"diabetes": "no"}))   # tiền đái tháo đường
    assert CAUTION_UNREACHABLE not in _kinds(engine.what_if(profile, {"pm25": 5.0}))


def _result_with_effect(engine, profile, changes: dict, effect: float) -> WhatIfResult:
    """Kết quả what-if với tác động ấn định sẵn, để kiểm tra lời cảnh báo độc lập với mô hình cụ thể."""
    real = engine.what_if(profile, changes)
    return WhatIfResult(real.changes, real.baseline, real.scenario, real.scenario_profile,
                        real.baseline_profile, dict.fromkeys(real.effects, effect))


def test_a_result_that_contradicts_the_guideline_says_so(engine, profile):
    quitting = {"smoking_status": "formerly smoked"}
    worse = _result_with_effect(engine, profile, quitting, +0.004)
    (caution,) = [item for item in worse.cautions if item.kind == CAUTION_AGAINST_GUIDELINE]
    assert "ngược với khuyến cáo y khoa" in caution.text and "tăng 0,4 điểm %" in caution.text
    assert "có hại" in caution.text                               # "... không phải bằng chứng rằng thay đổi này có hại"
    assert _kinds(_result_with_effect(engine, profile, quitting, -0.004)) == set()
    assert _kinds(_result_with_effect(engine, profile, quitting, 0.0)) == {CAUTION_NO_RESPONSE}
    # Biến số: chỉ nói "mô hình không phản ứng" khi bước thay đổi đủ lớn.
    assert _kinds(_result_with_effect(engine, profile, {"age": profile["age"] + 1}, 0.0)) == set()
    assert _kinds(_result_with_effect(engine, profile, {"age": profile["age"] + 5}, 0.0)) == {CAUTION_NO_RESPONSE}


def test_tool_result_and_caption_carry_the_cautions(engine, profile):
    advisor = StrokeAdvisor(engine, profile, client=FakeClient(
        _message(fake_tool_use({"pm25": 35}), stop_reason="tool_use"), _message(fake_text("Xong."))))
    (event,) = _tool_events(advisor.ask("Nếu nơi tôi sống có PM2.5 là 35?"))
    assert event.result["cautions"] and "Lưu ý:" in event.summary()
    assert event.result["risk_after_text"] == pct(engine.what_if(profile, {"pm25": 35}).scenario.probability)
    assert event.result["risk_after_text"] in event.summary()
    sent_back = advisor.client.calls[1]["messages"][-1]["content"][0]["content"]
    assert "nằm ngoài khoảng dữ liệu" in sent_back and "out_of_range:pm25" in sent_back


def test_tool_result_names_the_kind_of_every_caution(engine, profile):
    """Chẩn đoán không thể gỡ bỏ (unreachable) và giá trị ngoài khoảng đã học (out_of_range) đều phải đến LLM."""
    advisor = StrokeAdvisor(engine, profile, client=FakeClient(
        _message(fake_tool_use({"hypertension": 0}, "toolu_1"), fake_tool_use({"pm25": 35}, "toolu_2"),
                 fake_tool_use({"bmi": 27}, "toolu_3"), stop_reason="tool_use"),
        _message(fake_text("Xong."))))
    undone, polluted, lighter = _tool_events(advisor.ask("So sánh ba kịch bản"))

    for event in (undone, polluted, lighter):                      # mỗi lời lưu ý có đúng một loại, cùng thứ tự
        assert len(event.result["caution_kinds"]) == len(event.result["cautions"])
        assert all(kind.split(":")[0] in CAUTION_KINDS and kind.split(":")[1] in FEATURES
                   for kind in event.result["caution_kinds"])
        assert "cautions phải được nói lại với người dùng" in event.result["note"]
    position = undone.result["caution_kinds"].index("unreachable:hypertension")
    assert "chưa từng được chẩn đoán tăng huyết áp" in undone.result["cautions"][position]
    position = polluted.result["caution_kinds"].index("out_of_range:pm25")
    assert "4,6–11,1 µg/m³" in polluted.result["cautions"][position]
    assert not any(kind.startswith(("unreachable", "out_of_range")) for kind in lighter.result["caution_kinds"])

    sent_back = [block["content"] for block in advisor.client.calls[1]["messages"][-1]["content"]]
    assert "unreachable:hypertension" in sent_back[0] and "out_of_range:pm25" in sent_back[1]
    assert json.loads(sent_back[1])["cautions"] == polluted.result["cautions"]


def test_environment_scenarios_carry_the_exposure_note(engine, profile):
    """Số đo môi trường là của nơi sống: kịch bản không phải hiệu quả của khẩu trang hay lời khuyên dọn nhà."""
    cleaner = agent._tool_payload(engine.what_if(profile, {"pm25": 5.5, "no2": 5.0}))
    note = cleaner["environment_note"]
    assert "một người giống hệt sống ở nơi có số đo khác" in note and "giảm phơi nhiễm" in note
    assert "không phải lời khuyên chuyển nơi ở" in note and "khẩu trang" in note
    assert "biến bối cảnh" not in note

    climate = agent._tool_payload(engine.what_if(profile, {"ozone": 30, "temperature": 20, "pm25": 6}))
    assert "Ozone mặt đất, Nhiệt độ trung bình năm là biến bối cảnh" in climate["environment_note"]
    assert "không nêu thành nguyên nhân và không khuyên thay đổi" in climate["environment_note"]

    assert "environment_note" not in agent._tool_payload(engine.what_if(profile, {"bmi": 24}))


# --- Lời dặn hệ thống ------------------------------------------------------------
def test_system_prompt_says_what_the_number_is_and_is_not():
    prompt = agent.SYSTEM_PROMPT
    assert "đã từng được bác sĩ cho biết mình bị đột quỵ" in prompt
    assert "khảo sát cắt ngang ở người trưởng thành tại các vùng đô thị Hoa Kỳ" in prompt
    assert "không phải xác suất người này sẽ bị đột quỵ" in prompt
    assert "điểm sàng lọc để xếp ưu tiên mời khám: không phải chẩn đoán, không phải dự báo" in prompt
    assert "nguy cơ 10 năm" in prompt and "trong X năm tới" in prompt   # trợ lý không bịa khung thời gian
    assert "chưa được kiểm định trên dữ liệu người Việt Nam" in prompt
    assert "dự án học thuật" not in prompt


def test_system_prompt_says_how_to_read_the_profile():
    prompt = agent.SYSTEM_PROMPT
    assert "chẩn đoán của bác sĩ do chính người đó khai lại" in prompt
    assert '"Không rõ"' in prompt and 'đừng coi đó là "Không"' in prompt
    for gone in ("đường huyết", "hôn nhân", "nơi cư trú", "Biến gián tiếp", "82 tuổi"):   # lược đồ cũ
        assert gone not in prompt


def test_system_prompt_separates_air_pollution_from_context_variables():
    prompt = agent.SYSTEM_PROMPT
    assert "Bụi mịn PM2.5, khí NO2 và tỉ lệ ngày không khí xấu được khuyến cáo y khoa coi là yếu tố nguy cơ" in prompt
    assert "giảm phơi nhiễm" in prompt and "AQI" in prompt and "khẩu trang" in prompt and "lọc không khí" in prompt
    assert "Đừng khuyên chuyển nơi ở" in prompt
    assert "trừ khi bạn vừa có kết quả simulate_risk cho đúng kịch bản đó" in prompt
    context_label = guidelines.STATUS_LABELS[guidelines.PROXY]      # đúng nhãn được gửi trong ngữ cảnh
    assert f'Ozone mặt đất và nhiệt độ trung bình năm được đánh dấu "{context_label}"' in prompt
    assert "Đừng nêu chúng là lý do" in prompt and "đừng khuyên làm gì với chúng" in prompt
    assert guidelines.PROXY_FEATURES == {"ozone", "temperature"}


def test_system_prompt_says_what_to_do_with_every_kind_of_caution():
    prompt = agent.SYSTEM_PROMPT
    for kind in CAUTION_KINDS:
        assert f"+ {kind}:" in prompt
    assert "Mỗi lưu ý đều phải được nói lại với người dùng" in prompt
    assert "chẩn đoán đã có không mất đi" in prompt                 # unreachable
    assert "PM2.5 trên khoảng 11 µg/m³" in prompt                   # out_of_range
    assert FEATURES["pm25"].train_max == pytest.approx(11.1)        # con số trong lời dặn khớp lược đồ
    for key in ("doi_chieu_khuyen_cao", "co_the_tac_dong", "cautions", "caution_kinds",
                "yeu_to_ngoai_khoang_du_lieu_huan_luyen"):
        assert key in prompt                                        # lời dặn dùng đúng tên trường được gửi đi


def test_system_prompt_keeps_the_medical_boundaries():
    prompt = agent.SYSTEM_PROMPT
    assert "Bạn không tự ước lượng nguy cơ" in prompt
    assert "không chẩn đoán, không kê thuốc, không gợi ý liều lượng, không bảo người dùng ngừng điều trị" in prompt
    assert "gọi cấp cứu 115 ngay" in prompt and "thời điểm khởi phát" in prompt
    assert 'Viết "bỏ thuốc lá" thay vì "bỏ thuốc"' in prompt


# --- Ngữ cảnh gửi cho mô hình ----------------------------------------------------
def _context_data(context: str) -> dict:
    """Phần JSON bên trong khối <du_lieu_ho_so> (phải đọc được bằng trình phân tích JSON chặt)."""
    assert context.startswith("<du_lieu_ho_so>\n") and context.endswith("\n</du_lieu_ho_so>")

    def reject(constant: str):
        raise AssertionError(f"Ngữ cảnh chứa hằng số không hợp lệ trong JSON: {constant}")

    return json.loads(context.removeprefix("<du_lieu_ho_so>\n").removesuffix("\n</du_lieu_ho_so>"),
                      parse_constant=reject)


def _contributions(data: dict) -> dict[str, dict]:
    return {item["yeu_to"]: item for item in data["giai_thich"]["dong_gop"]}


def test_context_uses_the_same_numbers_as_the_screen(engine):
    for sample in SAMPLE_PROFILES.values():
        assessment, explanation = engine.assess(sample), engine.explain(sample)
        context = agent.build_context(engine, sample, assessment, explanation)
        assert f'"nguy_co_uoc_tinh": "{pct(assessment.probability)}"' in context
        assert relative_to_average(assessment.ratio_to_average) in context
        assert f'"nguong_sang_loc": "{pct(engine.thresholds["screening"])}"' in context
        assert f'"muc_nen": "{pct(explanation.base_value)}"' in context
        assert "4,6–11,1 µg/m³" in context                         # giới hạn của dữ liệu huấn luyện
        assert "18–100 tuổi (mô hình coi mọi giá trị từ 80 tuổi trở lên như nhau)" in context
        data = _context_data(context)
        assert len(data["ho_so"]) == len(data["ho_so_gia_tri_goc_cho_cong_cu"]) == len(FEATURE_NAMES) == 19
        assert len(data["giai_thich"]["dong_gop"]) == 19 and len(data["khuyen_cao_y_khoa"]) == 19


def test_context_says_what_the_number_means_and_where_the_model_comes_from(engine, profile):
    assessment = engine.assess(profile)
    data = _context_data(agent.build_context(engine, profile, assessment, engine.explain(profile)))
    result, model = data["ket_qua"], data["mo_hinh"]
    assert LABEL in result["y_nghia_con_so"] and "khảo sát cắt ngang" in result["y_nghia_con_so"]
    assert "không phải chẩn đoán, không phải dự báo" in result["y_nghia_con_so"]
    assert result["dien_dat_tan_suat"] == f"{in_100(assessment.probability)} có hồ sơ tương tự {LABEL}"
    assert "CDC BRFSS" in model["du_lieu"] and "EPA" in model["du_lieu"] and "Hoa Kỳ" in model["du_lieu"]
    years = ", ".join(str(year) for year in config.DEV_YEARS)
    assert f"các năm {years}" in model["du_lieu"] and f"năm {config.TEST_YEAR}" in model["du_lieu"]
    assert f"{pct(engine.metadata['prevalence'])} {LABEL}" in model["du_lieu"]
    assert "chưa kiểm định trên dữ liệu người Việt Nam" in model["han_che"]
    assert "không chứng minh nhân quả" in model["han_che"] and "không phải phơi nhiễm cá nhân" in model["han_che"]
    assert "Kaggle" not in json.dumps(data, ensure_ascii=False)


def test_context_says_what_the_user_can_act_on(engine, profile):
    advisor = StrokeAdvisor(engine, profile, client=FakeClient())
    data = _context_data(advisor._context)
    act = {label: item["co_the_tac_dong"] for label, item in _contributions(data).items()}
    assert act["Tăng huyết áp"].startswith("Chẩn đoán đã có không mất đi, nhưng kiểm soát được bằng điều trị.")
    assert act["Mỡ máu cao"].startswith("Chẩn đoán đã có không mất đi")
    assert act["Từng nhồi máu cơ tim"].startswith("Chưa từng được chẩn đoán")   # không có thì không gọi là "đã có"
    assert "còn đảo ngược được" in act["Đái tháo đường"]                        # hồ sơ: tiền đái tháo đường
    assert act["Hút thuốc"].startswith("Thay đổi được bằng lối sống hoặc điều trị.")
    assert "Bỏ thuốc lá" in act["Hút thuốc"]
    assert act["Tuổi"] == act["Giới tính"] == "Không thay đổi được."
    assert '"modifiable"' not in advisor._context


def test_context_treats_environment_as_exposure_and_marks_context_variables(engine, profile):
    data = _context_data(StrokeAdvisor(engine, profile, client=FakeClient())._context)
    items = _contributions(data)
    for label in ("Bụi mịn PM2.5", "Khí NO2", "Ngày không khí xấu"):
        advice = items[label]["co_the_tac_dong"]
        assert items[label]["nhom"] == "Môi trường sống"
        assert "giảm phơi nhiễm, không phải chuyển nơi ở" in advice and "khẩu trang" in advice and "AQI" in advice
    shown = data["giai_thich"]["ly_do_neu_tren_man_hinh"]
    for name in guidelines.PROXY_FEATURES:
        label = FEATURES[name].label
        assert items[label]["co_the_tac_dong"].startswith("Biến bối cảnh")
        assert "không phải nguyên nhân, không phải điều để khuyên thay đổi" in items[label]["co_the_tac_dong"]
        assert "khẩu trang" not in items[label]["co_the_tac_dong"]
        assert items[label]["doi_chieu_khuyen_cao"] in ("Biến bối cảnh", "Ảnh hưởng không đáng kể")
        assert label not in shown["lam_tang"] + shown["lam_giam"]   # không bao giờ là "lý do" trên màn hình
    assert "số đo của khu vực nơi người này sống" in data["ghi_chu_ho_so"]


def test_context_marks_missing_answers_as_unknown_not_as_no(engine, profile):
    sparse = {**profile, "bmi": None, "pm25": float("nan"), "smoking_status": "Unknown",
              "high_cholesterol": "Unknown", "physical_activity": "Unknown"}
    context = agent.build_context(engine, sparse, engine.assess(sparse), engine.explain(sparse))
    data = _context_data(context)                                  # số đo bỏ trống không thành NaN trong JSON
    blanks = ("Chỉ số khối cơ thể (BMI)", "Bụi mịn PM2.5", "Hút thuốc", "Mỡ máu cao", "Vận động thể lực")
    assert all(data["ho_so"][label] == "Không rõ" for label in blanks)
    raw = data["ho_so_gia_tri_goc_cho_cong_cu"]
    assert raw["bmi"] is None and raw["pm25"] is None and raw["smoking_status"] == "Unknown"
    items = _contributions(data)
    for label in blanks:
        assert items[label]["gia_tri"] == "Không rõ"
        assert items[label]["co_the_tac_dong"].startswith(("Chưa có thông tin", "Chưa có số đo"))
    assert "'Không rõ' = chưa có thông tin, không phải 'Không'" in data["ghi_chu_ho_so"]
    assert "chẩn đoán của bác sĩ do chính người này khai lại" in data["ghi_chu_ho_so"]


def test_context_lists_profile_values_outside_the_training_data(engine, profile):
    def out_of_range(sample: dict) -> list[str]:
        context = agent.build_context(engine, sample, engine.assess(sample), engine.explain(sample))
        return _context_data(context)["ket_qua"]["yeu_to_ngoai_khoang_du_lieu_huan_luyen"]

    assert out_of_range(profile) == []
    (entry,) = out_of_range({**profile, "pm25": 35.0})             # mức thường gặp ở nhiều thành phố châu Á
    assert entry.startswith("Bụi mịn PM2.5: 35,0 µg/m³ nằm ngoài khoảng mô hình đã học (4,6–11,1 µg/m³)")
    assert "kém tin cậy" in entry


# --- Vòng lặp hội thoại ----------------------------------------------------------
@pytest.fixture
def server(monkeypatch) -> FakeServer:
    return FakeServer()


def test_notices_tell_the_ui_what_happened(engine, profile):
    advisor = StrokeAdvisor(engine, profile, client=FakeClient(
        _message(fake_text("Một phần"), stop_reason="refusal"),
        _message(fake_text("Phần đầu"), stop_reason="max_tokens")))
    (refused,) = [item for item in advisor.ask("...") if isinstance(item, Notice)]
    assert refused.dropped and refused.discard and advisor.messages == []
    (cut,) = [item for item in advisor.ask("...") if isinstance(item, Notice)]
    assert not cut.dropped and not cut.discard and len(advisor.messages) == 2
    assert isinstance(cut, str) and cut.startswith("\n\n_")


def test_a_newer_question_wins_over_an_abandoned_one(engine, profile):
    """Giao diện chạy lại trong lúc đang trả lời: hai lần ask() chồng nhau trên cùng một phiên."""
    client = FakeClient(_message(fake_tool_use({"bmi": 24}), stop_reason="tool_use"),
                        _message(fake_text("Trả lời câu hai.")), _message(fake_text("Trả lời muộn của câu một.")))
    advisor = StrokeAdvisor(engine, profile, client=client)
    first = advisor.ask("Câu một")
    assert isinstance(next(first), ToolEvent)                      # câu một đang dở ở vòng công cụ
    assert "".join(advisor.ask("Câu hai")) == "Trả lời câu hai."
    stale = list(first)                                            # câu một chạy nốt sau khi đã bị thay thế
    assert isinstance(stale[-1], Notice) and stale[-1].dropped
    assert [message["role"] for message in advisor.messages] == ["user", "assistant"]
    assert advisor.messages[0]["content"][-1]["text"] == "Câu hai"
    assert "<du_lieu_ho_so>" in advisor.messages[0]["content"][0]["text"]


def test_after_the_last_tool_round_the_model_must_answer_in_words(engine, profile):
    rounds = [_message(fake_tool_use({"bmi": 20 + index}, f"toolu_{index}"), stop_reason="tool_use")
              for index in range(agent.MAX_TOOL_ROUNDS)]
    client = FakeClient(*rounds, _message(fake_text("Tóm lại các kịch bản.")))
    advisor = StrokeAdvisor(engine, profile, client=client)
    items = list(advisor.ask("So sánh nhiều mức BMI"))
    assert len(_tool_events(items)) == agent.MAX_TOOL_ROUNDS and _texts(items) == "Tóm lại các kịch bản."
    assert all("tool_choice" not in call for call in client.calls[:-1])
    assert client.calls[-1]["tool_choice"] == {"type": "none"}
    assert len(advisor.messages) == 2 + 2 * agent.MAX_TOOL_ROUNDS

    stubborn = FakeClient(*rounds, _message(fake_tool_use({"bmi": 30}), stop_reason="tool_use"))
    advisor = StrokeAdvisor(engine, profile, client=stubborn)
    notice = list(advisor.ask("So sánh nhiều mức BMI"))[-1]
    assert isinstance(notice, Notice) and notice.dropped and "giới hạn" in notice and advisor.messages == []


def test_an_error_in_the_middle_of_a_stream_is_not_reported_as_error_200(server, engine, profile):
    interrupted = _events(_text("Đang trả lời"))[:-2] + [
        {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}]
    server.queue(interrupted)
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    with pytest.raises(anthropic.APIStatusError) as caught:
        list(advisor.ask("Vì sao?"))
    text = agent.describe_error(caught.value)
    assert "quá tải" in text and "lỗi 200" not in text and advisor.messages == []


def test_unknown_library_errors_are_not_blamed_on_the_setup():
    assert "ANTHROPIC_API_KEY" not in agent.describe_error(RuntimeError("mất mạng"))
    assert "ANTHROPIC_API_KEY" in agent.describe_error(TypeError("Could not resolve authentication method."))


def test_the_fallback_switch_follows_the_setting(engine, profile, server):
    server.queue(_events(_text("Một.")), _events(_tool_use({"bmi": 24}), stop_reason="tool_use"),
                 (400, "bất kỳ"))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    assert advisor.fallbacks is config.LLM_FALLBACKS is True and advisor.fallback_rejection is None
    list(advisor.ask("Một?"))
    with pytest.raises(anthropic.BadRequestError):                 # lỗi ở vòng sau: không gọi lại, không tắt
        list(advisor.ask("Hai?"))
    assert len(server.requests) == 3 and advisor.fallbacks is True
    assert len(advisor.messages) == 2                              # chỉ còn lượt một
