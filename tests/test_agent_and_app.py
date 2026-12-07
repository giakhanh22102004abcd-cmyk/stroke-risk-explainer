"""Trợ lý LLM (với client giả lập - không gọi mạng, không tốn phí) và ứng dụng Streamlit."""

from types import SimpleNamespace

import pytest

from stroke_advisor import agent, config
from stroke_advisor.agent import SIMULATE_TOOL, StrokeAdvisor, ToolEvent
from stroke_advisor.schema import FEATURE_NAMES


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


def test_tool_schema_exposes_every_feature_with_constraints():
    properties = SIMULATE_TOOL["input_schema"]["properties"]["changes"]["properties"]
    assert list(properties) == FEATURE_NAMES
    assert properties["smoking_status"]["enum"] == ["never smoked", "formerly smoked", "smokes", "Unknown"]
    assert properties["age"]["maximum"] == 100
    assert SIMULATE_TOOL["eager_input_streaming"] is True


def test_first_turn_carries_the_profile_context(engine, profile):
    client = FakeClient(_message(_text("Xin chào.")))
    advisor = StrokeAdvisor(engine, profile, client=client)
    assert "".join(advisor.ask("Giải thích giúp tôi")) == "Xin chào."

    call = client.calls[0]
    first_user = call["messages"][0]["content"]
    assert "<du_lieu_ho_so>" in first_user[0]["text"] and first_user[1]["text"] == "Giải thích giúp tôi"
    assert call["model"] == config.LLM_MODEL and call["tools"] == [SIMULATE_TOOL]
    assert call["output_config"] == {"effort": config.LLM_EFFORT}
    assert "thinking" not in call and "tool_choice" not in call


def test_tool_loop_runs_the_local_model_and_returns_the_result(engine, profile):
    client = FakeClient(
        _message(_text("Để tôi mô phỏng."), _tool_use({"smoking_status": "never smoked"}), stop_reason="tool_use"),
        _message(_text(" Nguy cơ thay đổi như sau.")),
    )
    advisor = StrokeAdvisor(engine, profile, client=client)
    items = list(advisor.ask("Nếu tôi bỏ thuốc thì sao?"))

    events = [item for item in items if isinstance(item, ToolEvent)]
    expected = engine.what_if(profile, {"smoking_status": "never smoked"})
    assert len(events) == 1 and not events[0].is_error
    assert events[0].result["risk_after"] == pytest.approx(expected.scenario.probability, abs=1e-4)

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


def test_rule_based_advice_follows_guidelines_not_model_weights(profile):
    advice = " ".join(agent.suggested_actions(profile))
    assert "Bỏ thuốc lá" in advice and "huyết áp" in advice
    healthy = {**profile, "smoking_status": "never smoked", "hypertension": 0, "avg_glucose_level": 90, "bmi": 22}
    assert agent.suggested_actions(healthy) == []


def test_streamlit_app_runs_end_to_end(monkeypatch):
    if not config.ENGINE_PATH.exists():
        pytest.skip("Chưa có mô hình: chạy python scripts/run_pipeline.py trước.")
    from streamlit.testing.v1 import AppTest

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)   # bảo đảm kiểm thử không bao giờ gọi API
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(agent, "has_credentials", lambda: False)
    app = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=90).run()
    assert not app.exception and not app.tabs                # màn hình chào, chưa có kết quả

    sample = next(button for button in app.button if (button.key or "").startswith("sample_main_"))
    app = sample.click().run()
    assert not app.exception
    assert len(app.tabs) == 5
    assert any(metric.label == "AUC-PR" for metric in app.metric)

    glucose = next(slider for slider in app.slider if slider.key.startswith("wi_glucose"))
    app = glucose.set_value(200).run()
    assert not app.exception


def test_streamlit_form_and_step_navigation(monkeypatch):
    """Luồng chính: nhập hồ sơ -> xem kết quả -> đi qua các bước -> sửa hồ sơ -> quay lại."""
    if not config.ENGINE_PATH.exists():
        pytest.skip("Chưa có mô hình: chạy python scripts/run_pipeline.py trước.")
    from streamlit.testing.v1 import AppTest

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(agent, "has_credentials", lambda: False)
    app = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=90).run()

    # Mâu thuẫn giữa các trường: báo lỗi ngay trên biểu mẫu, không chuyển sang kết quả.
    app.number_input(key="in_age").set_value(40)
    app.selectbox(key="in_work_type").set_value("children")
    app = app.button(key="submit_profile").click().run()
    assert not app.exception and not app.tabs
    assert any("Trẻ em" in error.value for error in app.error)

    app.selectbox(key="in_work_type").set_value("Private")
    app.toggle(key="in_hypertension").set_value(True)
    app = app.button(key="submit_profile").click().run()
    assert not app.exception and len(app.tabs) == 5
    assert app.session_state["profile"]["age"] == 40 and app.session_state["profile"]["hypertension"] == 1
    assert app.session_state["step"] == "Kết quả"

    app = app.button(key="next_1").click().run()                  # nút "Tiếp theo" chuyển sang thẻ kế
    assert app.session_state["step"] == "Vì sao?"

    app = app.button(key="edit_profile").click().run()            # sửa hồ sơ: biểu mẫu giữ giá trị đang xem
    assert not app.exception and not app.tabs
    assert app.number_input(key="in_age").value == 40 and app.toggle(key="in_hypertension").value

    app.number_input(key="in_age").set_value(70)                  # đổi nhưng không gửi, rồi quay lại
    app = app.button(key="back_to_result").click().run()
    assert not app.exception and len(app.tabs) == 5
    assert app.session_state["profile"]["age"] == 40 and app.session_state["in_age"] == 40
