"""Trợ lý LLM với client giả lập: không gọi mạng, không tốn phí.

Các lớp giả ở đầu tệp (``FakeClient``...) cũng được ``test_assistant_safeguards.py`` dùng lại.
"""

import dataclasses
from types import SimpleNamespace

import pytest

from stroke_advisor import agent, config, guidelines
from stroke_advisor.agent import SIMULATE_TOOL, StrokeAdvisor, ToolEvent
from stroke_advisor.formatting import in_100, pct
from stroke_advisor.schema import ENVIRONMENT_FEATURES, FEATURE_NAMES, SAMPLE_PROFILES


def _text(text):
    return SimpleNamespace(type="text", text=text)


def _tool_use(changes, block_id="toolu_1", name="simulate_risk"):
    return SimpleNamespace(type="tool_use", id=block_id, name=name, input={"changes": changes})


def _message(*blocks, stop_reason="end_turn"):
    return SimpleNamespace(content=list(blocks), stop_reason=stop_reason)


class FakeStream:
    def __init__(self, message):
        self._message = message

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    @property
    def text_stream(self):
        yield from (block.text for block in self._message.content if block.type == "text")

    def get_final_message(self):
        return self._message


class FakeClient:
    """Trả lần lượt các phản hồi đã soạn sẵn và ghi lại tham số của từng lần gọi."""

    def __init__(self, *responses):
        self._responses = list(responses)
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self._stream))

    def _stream(self, **kwargs):
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return FakeStream(response)


# --- Công cụ mô phỏng ------------------------------------------------------------
def test_tool_schema_exposes_every_feature_with_constraints():
    changes = SIMULATE_TOOL["input_schema"]["properties"]["changes"]
    properties = changes["properties"]
    assert list(properties) == FEATURE_NAMES and len(properties) == 19
    assert changes["additionalProperties"] is False
    assert properties["smoking_status"]["enum"] == ["never smoked", "formerly smoked", "smokes", "Unknown"]
    assert properties["diabetes"]["enum"] == ["no", "prediabetes", "yes"]
    assert properties["hypertension"]["enum"] == [0, 1]
    assert properties["age"]["minimum"] == 18 and properties["age"]["maximum"] == 100
    assert "80 tuổi trở lên" in properties["age"]["description"]        # tuổi bị gộp từ 80: mô hình không phân biệt
    assert SIMULATE_TOOL["eager_input_streaming"] is True


def test_tool_schema_describes_environment_factors_as_measurements_of_a_place():
    properties = SIMULATE_TOOL["input_schema"]["properties"]["changes"]["properties"]
    for name in ENVIRONMENT_FEATURES:
        assert properties[name]["type"] == "number"
        assert "số đo của khu vực, không phải của riêng người này" in properties[name]["description"]
    assert "4,6–11,1 µg/m³" in properties["pm25"]["description"]       # khoảng mô hình đã học (đô thị Hoa Kỳ)
    for name in ENVIRONMENT_FEATURES:                                  # ozone, nhiệt độ: biến bối cảnh
        assert ("Biến bối cảnh" in properties[name]["description"]) == (name in guidelines.PROXY_FEATURES)
    assert "'Unknown' = chưa có thông tin, không phải 'Không'" in properties["high_cholesterol"]["description"]


# --- Vòng lặp hội thoại ----------------------------------------------------------
def test_first_turn_carries_the_profile_context(engine, profile):
    client = FakeClient(_message(_text("Xin chào.")))
    advisor = StrokeAdvisor(engine, profile, client=client)
    assert "".join(advisor.ask("Giải thích giúp tôi")) == "Xin chào."

    call = client.calls[0]
    first_user = call["messages"][0]["content"]
    assert "<du_lieu_ho_so>" in first_user[0]["text"] and first_user[1]["text"] == "Giải thích giúp tôi"
    assert call["model"] == config.LLM_MODEL and call["tools"] == [SIMULATE_TOOL]
    assert call["system"] == agent.SYSTEM_PROMPT
    assert call["output_config"] == {"effort": config.LLM_EFFORT}
    assert "thinking" not in call and "tool_choice" not in call


def test_tool_loop_runs_the_local_model_and_returns_the_result(engine, profile):
    client = FakeClient(
        _message(_text("Để tôi mô phỏng."), _tool_use({"smoking_status": "formerly smoked"}), stop_reason="tool_use"),
        _message(_text(" Nguy cơ thay đổi như sau.")),
    )
    advisor = StrokeAdvisor(engine, profile, client=client)
    items = list(advisor.ask("Nếu tôi bỏ thuốc lá thì sao?"))

    events = [item for item in items if isinstance(item, ToolEvent)]
    expected = engine.what_if(profile, {"smoking_status": "formerly smoked"})
    assert len(events) == 1 and not events[0].is_error
    assert events[0].result["risk_after"] == pytest.approx(expected.scenario.probability, abs=1e-4)
    assert events[0].result["frequency_after"] == in_100(expected.scenario.probability)
    assert events[0].summary().startswith("Mô phỏng: Hút thuốc → Đã bỏ thuốc · nguy cơ ")

    # Lượt gọi thứ hai phải chứa đúng cặp tool_use / tool_result.
    second = client.calls[1]["messages"]
    assert second[-2]["role"] == "assistant" and second[-1]["role"] == "user"
    result_block = second[-1]["content"][0]
    assert result_block["type"] == "tool_result" and result_block["tool_use_id"] == "toolu_1"
    assert result_block["is_error"] is False


def test_invalid_tool_input_is_returned_as_an_error_not_executed(engine, profile):
    client = FakeClient(
        _message(_tool_use({"age": 999}), stop_reason="tool_use"),
        _message(_text("Xin lỗi, giá trị không hợp lệ.")),
    )
    advisor = StrokeAdvisor(engine, profile, client=client)
    events = [item for item in advisor.ask("Nếu tôi 999 tuổi?") if isinstance(item, ToolEvent)]
    assert events[0].is_error and "Tuổi" in events[0].result["error"]
    assert client.calls[1]["messages"][-1]["content"][0]["is_error"] is True


def test_a_factor_of_the_old_schema_is_refused_by_name(engine, profile):
    """Đường huyết trung bình không còn là yếu tố của mô hình: lời gọi bị trả lại kèm danh sách hợp lệ."""
    client = FakeClient(
        _message(_tool_use({"avg_glucose_level": 90}), stop_reason="tool_use"),
        _message(_text("Mô hình này không dùng chỉ số đường huyết.")),
    )
    advisor = StrokeAdvisor(engine, profile, client=client)
    (event,) = [item for item in advisor.ask("Hạ đường huyết thì sao?") if isinstance(item, ToolEvent)]
    assert event.is_error and "avg_glucose_level" in event.result["error"] and "pm25" in event.result["error"]


def test_refusal_stops_without_running_tools(engine, profile):
    client = FakeClient(_message(_tool_use({"bmi": 22}), stop_reason="refusal"))
    advisor = StrokeAdvisor(engine, profile, client=client)
    items = list(advisor.ask("..."))
    assert not any(isinstance(item, ToolEvent) for item in items)
    assert len(client.calls) == 1


def test_failed_turn_leaves_history_clean(engine, profile):
    client = FakeClient(RuntimeError("mất mạng"), _message(_text("Ổn rồi.")))
    advisor = StrokeAdvisor(engine, profile, client=client)
    with pytest.raises(RuntimeError):
        list(advisor.ask("Câu hỏi 1"))
    assert advisor.messages == []
    assert "".join(advisor.ask("Câu hỏi 2")) == "Ổn rồi."
    assert "<du_lieu_ho_so>" in client.calls[1]["messages"][0]["content"][0]["text"]


# --- Gợi ý và tóm tắt dựng theo mẫu (không cần LLM) ------------------------------
def test_rule_based_advice_follows_guidelines_not_model_weights(profile):
    advice = " ".join(agent.suggested_actions(profile))
    assert "Bỏ thuốc lá" in advice and "huyết áp" in advice
    healthy = {**profile, "smoking_status": "never smoked", "hypertension": 0, "high_cholesterol": "no",
               "heavy_drinking": "no", "physical_activity": "yes", "bmi": 22}
    assert agent.suggested_actions(healthy) == []
    unknown = {**healthy, "bmi": None, "pm25": None, "smoking_status": "Unknown", "physical_activity": "Unknown"}
    assert agent.suggested_actions(unknown) == []                      # "Không rõ" không phải là điều để khuyên


def test_air_quality_advice_is_exposure_reduction_given_once():
    polluted = SAMPLE_PROFILES["Nam 76 tuổi, từng nhồi máu cơ tim, đái tháo đường, vùng ô nhiễm"]
    air = [line for line in agent.suggested_actions(polluted) if "AQI" in line]
    assert len(air) == 1                                               # PM2.5 và NO2 chung một lời khuyên
    assert air[0].startswith("**Bụi mịn PM2.5 (10,8 µg/m³), Khí NO2 (17,0 ppb):**")
    assert "khẩu trang" in air[0] and "máy lọc không khí" in air[0] and "chuyển" not in air[0]

    everything = " ".join(agent.suggested_actions({**polluted, "ozone": 51.0, "temperature": 27.0}))
    assert "Ozone" not in everything and "Nhiệt độ" not in everything  # biến bối cảnh không có lời khuyên


def test_opening_summary_says_what_the_number_is(engine, profile):
    assessment, explanation = engine.assess(profile), engine.explain(profile)
    summary = agent.opening_summary(assessment, explanation)
    assert f"**{pct(assessment.probability)}**" in summary and f"**{assessment.band_label}**" in summary
    assert f"{in_100(assessment.probability)} có hồ sơ tương tự đã từng được bác sĩ cho biết bị đột quỵ" in summary
    assert "điểm sàng lọc" in summary and "không phải chẩn đoán" in summary
    assert "năm tới" not in summary                                    # không có khung thời gian


def test_opening_summary_never_names_a_context_variable(engine, profile):
    assessment, explanation = engine.assess(profile), engine.explain(profile)
    ozone = next(item for item in explanation.contributions if item.feature == "ozone")
    loud = dataclasses.replace(ozone, contribution=0.5, direction="increase", concordance=guidelines.PROXY)
    others = [item for item in explanation.contributions if item.feature != "ozone"]

    rigged = dataclasses.replace(explanation, contributions=(loud, *others))
    assert rigged.contributions[0].feature == "ozone"                  # đóng góp lớn nhất là một biến bối cảnh
    summary = agent.opening_summary(assessment, rigged)
    assert "ozone" not in summary.lower() and "Yếu tố ảnh hưởng nhiều nhất là" in summary

    only_context = dataclasses.replace(explanation, contributions=(loud,))
    assert "Yếu tố ảnh hưởng nhiều nhất" not in agent.opening_summary(assessment, only_context)
