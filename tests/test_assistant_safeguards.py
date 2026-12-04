"""Những hàng rào quanh trợ lý AI: khoá lấy từ đâu, mô phỏng được cảnh báo thế nào, giao diện khớp lịch sử.

Bổ sung cho ``test_live_sdk_contract.py`` (vòng lặp hội thoại trên SDK thật) và
``test_agent_and_app.py`` (client giả lập). Không bài nào ở đây gọi mạng.
"""

from __future__ import annotations

import os

import anthropic
import pytest

from stroke_advisor import agent, config, guidelines
from stroke_advisor.agent import Notice, StrokeAdvisor, ToolEvent
from stroke_advisor.formatting import pct, relative_to_average
from stroke_advisor.prediction_engine import (
    CAUTION_AGAINST_GUIDELINE,
    CAUTION_NO_RESPONSE,
    CAUTION_OUT_OF_RANGE,
    CAUTION_UNCHANGED,
    CAUTION_UNREACHABLE,
    WhatIfResult,
)
from stroke_advisor.schema import SAMPLE_PROFILES, ProfileError, validate_changes
from test_agent_and_app import FakeClient, _message
from test_agent_and_app import _text as fake_text
from test_agent_and_app import _tool_use as fake_tool_use
from test_live_sdk_contract import FakeServer, _events, _text, _texts, _tool_events, _tool_use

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
    {"work_type": {"value": "Private"}},
])
def test_wrongly_typed_values_are_rejected_with_a_readable_error(changes):
    with pytest.raises(ProfileError):
        validate_changes(changes)


def test_whole_floats_are_accepted_for_yes_no_factors():
    assert validate_changes({"hypertension": 1.0, "heart_disease": 0.0}) == {"hypertension": 1, "heart_disease": 0}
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
    assert expected("avg_glucose_level", 160, 110) == "decrease" and expected("avg_glucose_level", 80, 90) is None
    assert expected("gender", "Male", "Female") is None


def test_change_check_compares_the_model_with_the_guideline():
    check = guidelines.change_check
    assert check("smoking_status", "smokes", "formerly smoked", +0.003) == guidelines.INCONSISTENT
    assert check("smoking_status", "smokes", "formerly smoked", -0.010) == guidelines.CONSISTENT
    assert check("age", 76, 86, 0.0) == guidelines.NEGLIGIBLE_EFFECT
    assert check("gender", "Male", "Female", 0.02) is None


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
    result = engine.what_if(profile, {"age": 95})
    (caution,) = [item for item in result.cautions if item.kind == CAUTION_OUT_OF_RANGE]
    assert caution.feature == "age" and "95 tuổi" in caution.text and "0–82 tuổi" in caution.text
    assert caution.text in result.to_dict()["cautions"]
    assert CAUTION_OUT_OF_RANGE not in _kinds(engine.what_if(profile, {"age": 70}))


def test_what_if_flags_scenarios_that_cannot_happen(engine, profile):
    assert CAUTION_UNREACHABLE in _kinds(engine.what_if(profile, {"smoking_status": "never smoked"}))
    assert CAUTION_UNREACHABLE in _kinds(engine.what_if(profile, {"hypertension": 0}))
    assert CAUTION_UNREACHABLE in _kinds(engine.what_if(profile, {"age": 40}))
    assert CAUTION_UNREACHABLE not in _kinds(engine.what_if(profile, {"smoking_status": "formerly smoked"}))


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
        _message(fake_tool_use({"age": 95}), stop_reason="tool_use"), _message(fake_text("Xong."))))
    (event,) = _tool_events(advisor.ask("Nếu tôi 95 tuổi?"))
    assert event.result["cautions"] and "Lưu ý:" in event.summary()
    assert event.result["risk_after_text"] == pct(engine.what_if(profile, {"age": 95}).scenario.probability)
    assert event.result["risk_after_text"] in event.summary()
    sent_back = advisor.client.calls[1]["messages"][-1]["content"][0]["content"]
    assert "nằm ngoài khoảng dữ liệu" in sent_back


# --- Ngữ cảnh gửi cho mô hình ----------------------------------------------------
def test_context_uses_the_same_numbers_as_the_screen(engine):
    for sample in SAMPLE_PROFILES.values():
        assessment, explanation = engine.assess(sample), engine.explain(sample)
        context = agent.build_context(engine, sample, assessment, explanation)
        assert f'"nguy_co_uoc_tinh": "{pct(assessment.probability)}"' in context
        assert relative_to_average(assessment.ratio_to_average) in context
        assert f'"nguong_sang_loc": "{pct(engine.thresholds["screening"])}"' in context
        assert f'"muc_nen": "{pct(explanation.base_value)}"' in context
        assert "0–82 tuổi" in context                              # giới hạn của dữ liệu huấn luyện


def test_context_says_what_the_user_can_act_on(engine, profile):
    advisor = StrokeAdvisor(engine, profile, client=FakeClient())
    assert "Chẩn đoán đã có không mất đi, nhưng kiểm soát được bằng điều trị" in advisor._context
    assert "Biến gián tiếp: không phải điều để khuyên thay đổi." in advisor._context
    assert '"modifiable"' not in advisor._context
    for key in ("doi_chieu_khuyen_cao", "co_the_tac_dong", "cautions"):
        assert key in agent.SYSTEM_PROMPT                          # lời dặn dùng đúng tên trường được gửi đi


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


# --- Ứng dụng: bước 5 với trợ lý đang bật ------------------------------------------
def _open_app(monkeypatch, sample_index: int):
    """Mở ứng dụng với trợ lý đang bật (client giả lập) và nạp một hồ sơ mẫu."""
    if not config.ENGINE_PATH.exists():
        pytest.skip("Chưa có mô hình: chạy stroke-advisor pipeline trước.")
    from streamlit.testing.v1 import AppTest

    client = FakeClient()
    monkeypatch.setattr(agent, "has_credentials", lambda: True)
    monkeypatch.setattr(agent, "credentials", lambda: agent.Credentials(agent.SOURCE_DOTENV, "api.anthropic.com"))
    monkeypatch.setattr(agent, "new_client", lambda: client)
    app = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=120).run()
    sample = [button for button in app.button if (button.key or "").startswith("sample_main_")][sample_index]
    return sample.click().run(), client


@pytest.fixture
def chat_app(monkeypatch):
    return _open_app(monkeypatch, 1)                               # nam 58 tuổi, đang hút thuốc


def _suggestions(app) -> list:
    return [button for button in app.button if (button.key or "").startswith("suggest_")]


def _chat(app) -> list[tuple[str, str]]:
    """(vai, toàn bộ chữ trong bong bóng) của từng tin nhắn đang hiển thị."""
    bubbles = []
    for message in app.chat_message:
        parts = [item.value for item in message.markdown] + [item.value for item in message.caption]
        parts += [item.value for item in message.error]
        bubbles.append((message.name, " ".join(parts)))
    return bubbles


def test_chat_step_shows_where_questions_go_before_anything_is_sent(chat_app):
    app, client = chat_app
    captions = " ".join(item.value for item in app.caption)
    assert ".env" in captions and "api.anthropic.com" in captions and config.LLM_MODEL in captions
    assert len(_suggestions(app)) == 3 and client.calls == []      # chưa hỏi thì chưa gửi gì


def test_a_suggested_question_is_asked_once_and_the_buttons_give_way(chat_app):
    app, client = chat_app
    client._responses += [
        _message(fake_text("Để tôi mô phỏng."), fake_tool_use({"smoking_status": "formerly smoked"}),
                 stop_reason="tool_use"),
        _message(fake_text("Mô hình ước tính như sau.")),
    ]
    app = _suggestions(app)[1].click().run()
    assert not app.exception and len(client.calls) == 2
    assert _suggestions(app) == []                                 # không còn nút để bấm nhầm lần hai
    roles = [role for role, _ in _chat(app)]
    assert roles == ["user", "assistant"]
    answer = _chat(app)[1][1]
    assert "Để tôi mô phỏng." in answer and "Mô phỏng: Hút thuốc → Đã bỏ thuốc" in answer
    assert "Mô hình ước tính như sau." in answer
    assert any((button.key or "").startswith("reset_") for button in app.button)


def test_a_failed_turn_is_shown_as_not_recorded_and_the_next_one_works(chat_app):
    app, client = chat_app
    client._responses += [
        _message(fake_tool_use({"bmi": 24}), stop_reason="tool_use"),
        RuntimeError("mất mạng"),
        _message(fake_text("Lần này trả lời được.")),
    ]
    app = app.chat_input[0].set_value("Giảm BMI thì sao?").run()
    assert not app.exception
    failed = _chat(app)[1][1]
    assert "chưa được trợ lý ghi nhận" in failed and "Mô phỏng:" not in failed   # không giữ dòng mô phỏng của lượt hỏng
    assert app.session_state["advisor"].messages == []

    app = app.chat_input[0].set_value("Giảm BMI thì sao?").run()
    assert _chat(app)[-1] == ("assistant", "Lần này trả lời được.")
    assert len(client.calls[-1]["messages"]) == 1                  # lượt hỏng không nằm trong lịch sử gửi đi


def test_new_conversation_button_starts_over_with_the_same_profile(chat_app):
    app, client = chat_app
    client._responses += [_message(fake_text("Một.")), _message(fake_text("Hai."))]
    app = app.chat_input[0].set_value("Câu một").run()
    first_advisor = app.session_state["advisor"]
    app = next(button for button in app.button if (button.key or "").startswith("reset_")).click().run()
    assert _chat(app) == [] and len(_suggestions(app)) == 3
    assert app.session_state["advisor"] is not first_advisor
    app = app.chat_input[0].set_value("Câu hai").run()
    assert "<du_lieu_ho_so>" in client.calls[-1]["messages"][0]["content"][0]["text"]


def test_step_four_warns_when_a_scenario_leaves_the_training_data(monkeypatch):
    app, _ = _open_app(monkeypatch, 2)                             # hồ sơ mẫu lớn tuổi nhất
    assert app.session_state["profile"]["age"] + 20 > 82
    assert not any("nằm ngoài khoảng dữ liệu" in item.value for item in app.warning)
    years = next(slider for slider in app.slider if slider.key.startswith("wi_years"))
    app = years.set_value(20).run()
    assert not app.exception
    assert any("nằm ngoài khoảng dữ liệu" in item.value for item in app.warning)
