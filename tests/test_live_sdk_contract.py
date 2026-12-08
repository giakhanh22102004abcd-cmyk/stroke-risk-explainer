"""Lớp trợ lý chạy trên SDK Anthropic *thật*, nối với một máy chủ giả lập tại chỗ.

``tests/test_agent.py`` thay cả client bằng một đối tượng giả, nên không thấy được những gì
SDK thật làm: tên tham số, cách đóng gói yêu cầu, cách đọc luồng sự kiện (SSE), cách gửi lại các khối
nội dung của lượt trước. Ở đây client là ``anthropic.Anthropic`` thật; chỉ tầng vận chuyển HTTP được
thay bằng ``MockTransport``, nên không có gì rời khỏi máy và không tốn phí.

Điều các bài này KHÔNG chứng minh được: máy chủ thật có chấp nhận yêu cầu hay không (tên mô hình,
quyền của tài khoản, tham số beta). Việc đó chỉ kiểm được bằng ``stroke-advisor chat --smoke``.
"""

from __future__ import annotations

import json

import anthropic
import pytest

try:  # SDK 2.x dùng httpx2; các bản cũ hơn dùng httpx
    import httpx2 as httpx
except ImportError:  # pragma: no cover
    import httpx

from stroke_advisor import agent, cli
from stroke_advisor.agent import FALLBACK_BETA, SYSTEM_PROMPT, StrokeAdvisor, ToolEvent
from stroke_advisor.formatting import pct
from stroke_advisor.schema import SAMPLE_PROFILES

_ERROR_TYPES = {400: "invalid_request_error", 401: "authentication_error", 403: "permission_error",
                429: "rate_limit_error", 500: "api_error", 529: "overloaded_error"}


def _text(text: str) -> dict:
    return {"type": "text", "text": text}


def _tool_use(changes: dict, block_id: str = "toolu_01", raw: str | None = None) -> dict:
    """``raw`` cho phép giả lập đầu vào JSON bị cắt giữa chừng (eager input streaming)."""
    return {"type": "tool_use", "id": block_id, "name": "simulate_risk",
            "raw": json.dumps({"changes": changes}) if raw is None else raw}


def _thinking(signature: str = "chu-ky-gia") -> dict:
    return {"type": "thinking", "signature": signature}


def _fallback(to_model: str = "claude-sonnet-5-5") -> dict:
    """Mốc chuyển giao khi mô hình chính từ chối giữa chừng và mô hình dự phòng viết tiếp."""
    return {"type": "fallback", "from": {"model": "claude-opus-5-5"}, "to": {"model": to_model},
            "trigger": {"type": "refusal", "category": None}}


def _halves(text: str) -> tuple[str, str]:
    return text[: len(text) // 2], text[len(text) // 2:]


def _events(*blocks: dict, stop_reason: str = "end_turn", model: str = "claude-opus-5-5") -> list[dict]:
    """Chuỗi sự kiện mà Messages API phát ra cho một phản hồi dạng luồng."""
    events = [{"type": "message_start", "message": {
        "id": "msg_test", "type": "message", "role": "assistant", "model": model, "content": [],
        "stop_reason": None, "stop_sequence": None,
        "usage": {"input_tokens": 100, "output_tokens": 1,
                  "cache_creation_input_tokens": 0, "cache_read_input_tokens": 40}}}]
    for index, block in enumerate(blocks):
        if block["type"] == "text":
            start = {"type": "text", "text": ""}
            deltas = [{"type": "text_delta", "text": piece} for piece in _halves(block["text"])]
        elif block["type"] == "thinking":
            start = {"type": "thinking", "thinking": "", "signature": ""}
            deltas = [{"type": "signature_delta", "signature": block["signature"]}]
        elif block["type"] == "fallback":
            start, deltas = block, []
        else:
            start = {"type": "tool_use", "id": block["id"], "name": block["name"], "input": {}}
            deltas = [{"type": "input_json_delta", "partial_json": piece} for piece in _halves(block["raw"])]
        events.append({"type": "content_block_start", "index": index, "content_block": start})
        events += [{"type": "content_block_delta", "index": index, "delta": delta} for delta in deltas]
        events.append({"type": "content_block_stop", "index": index})
    events.append({"type": "message_delta", "delta": {"stop_reason": stop_reason, "stop_sequence": None},
                   "usage": {"output_tokens": 50}})
    events.append({"type": "message_stop"})
    return events


class FakeServer:
    """Trả lần lượt các phản hồi đã soạn sẵn và giữ lại mọi yêu cầu HTTP mà SDK thật gửi tới."""

    def __init__(self) -> None:
        self.replies: list = []
        self.requests: list = []

    def queue(self, *replies) -> "FakeServer":
        self.replies.extend(replies)
        return self

    def _handle(self, request):
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, tuple):                       # (mã trạng thái, thông báo lỗi)
            status, message = reply
            return httpx.Response(status, json={"type": "error", "error": {
                "type": _ERROR_TYPES.get(status, "api_error"), "message": message}})
        stream = "".join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in reply)
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=stream.encode())

    def body(self, index: int = -1) -> dict:
        return json.loads(self.requests[index].content)

    def client(self) -> anthropic.Anthropic:
        return anthropic.Anthropic(
            api_key="khoa-gia-chi-dung-trong-kiem-thu", base_url="http://may-chu-gia.test", max_retries=0,
            http_client=httpx.Client(transport=httpx.MockTransport(self._handle)))


@pytest.fixture
def server(monkeypatch) -> FakeServer:
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
        monkeypatch.delenv(name, raising=False)   # thông tin đăng nhập thật không bao giờ lọt vào kiểm thử
    return FakeServer()


def _texts(items) -> str:
    return "".join(item for item in items if isinstance(item, str))


def _tool_events(items) -> list[ToolEvent]:
    return [item for item in items if isinstance(item, ToolEvent)]


def _assert_valid_history(messages: list[dict]) -> None:
    """Điều kiện Messages API đòi hỏi: mỗi tool_use phải có tool_result ngay ở tin nhắn kế tiếp."""
    for index, message in enumerate(messages):
        assert message["content"], f"tin nhắn {index} rỗng"
        if message["role"] != "assistant":
            continue
        tool_ids = [block["id"] for block in message["content"] if block["type"] == "tool_use"]
        if not tool_ids:
            continue
        assert index + 1 < len(messages), "tool_use ở cuối lịch sử mà không có tool_result"
        answered = [block["tool_use_id"] for block in messages[index + 1]["content"]
                    if block["type"] == "tool_result"]
        assert answered == tool_ids


# --- Yêu cầu gửi đi và vòng lặp công cụ ---------------------------------------
def test_real_sdk_builds_the_request_and_completes_a_tool_round_trip(server, engine, profile):
    changes = {"smoking_status": "formerly smoked", "bmi": 24}
    server.queue(_events(_text("Để tôi mô phỏng giúp bạn."), _tool_use(changes), stop_reason="tool_use"),
                 _events(_text("Với một hồ sơ giống bạn nhưng đã bỏ thuốc lá, mô hình ước tính thấp hơn.")))
    advisor = StrokeAdvisor(engine, profile, client=server.client())

    items = list(advisor.ask("Nếu tôi bỏ thuốc lá và giảm BMI xuống 24 thì sao?"))

    assert _texts(items).startswith("Để tôi mô phỏng giúp bạn.") and _texts(items).endswith("thấp hơn.")
    (event,) = _tool_events(items)
    expected = engine.what_if(profile, changes)
    assert not event.is_error
    assert event.result["risk_after"] == pytest.approx(expected.scenario.probability, abs=5e-5)

    first, second = server.body(0), server.body(1)
    assert server.requests[0].url.path == "/v1/messages"
    assert FALLBACK_BETA in server.requests[0].headers["anthropic-beta"]
    assert first["stream"] is True and first["system"] == SYSTEM_PROMPT
    assert first["model"] == advisor.model and first["max_tokens"] == advisor.max_tokens
    assert first["output_config"] == {"effort": advisor.effort}
    assert first["cache_control"] == {"type": "ephemeral"} and first["fallbacks"] == "default"
    assert [tool["name"] for tool in first["tools"]] == ["simulate_risk"]
    context, question = first["messages"][0]["content"]
    assert context["text"].startswith("<du_lieu_ho_so>") and "bỏ thuốc" in question["text"]

    # Lượt thứ hai phải mang lại đúng khối tool_use của lượt trước và kết quả chạy cục bộ.
    assert [message["role"] for message in second["messages"]] == ["user", "assistant", "user"]
    _assert_valid_history(second["messages"])
    sent_back = second["messages"][1]["content"]
    assert sent_back[0] == {"type": "text", "text": "Để tôi mô phỏng giúp bạn."}
    assert sent_back[1]["input"] == {"changes": changes} and sent_back[1]["id"] == "toolu_01"
    result = second["messages"][2]["content"][0]
    assert result["is_error"] is False
    assert json.loads(result["content"]) == event.result           # con số, lời lưu ý và loại lưu ý đi nguyên vẹn
    assert {"risk_after", "cautions", "caution_kinds", "note"} <= set(event.result)


def test_usage_and_model_are_recorded_for_every_api_call(server, engine, profile):
    server.queue(_events(_text("Mô phỏng."), _tool_use({"bmi": 24}), stop_reason="tool_use"),
                 _events(_text("Xong."), model="claude-sonnet-5-5"))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    list(advisor.ask("Giảm BMI thì sao?"))
    assert advisor.usage == {"requests": 2, "input_tokens": 200, "output_tokens": 100,
                             "cache_read_input_tokens": 80, "cache_creation_input_tokens": 0}
    assert advisor.models_used == ["claude-opus-5-5", "claude-sonnet-5-5"]


def test_second_question_does_not_repeat_the_profile_context(server, engine, profile):
    server.queue(_events(_text("Một.")), _events(_text("Hai.")))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    list(advisor.ask("Câu hỏi thứ nhất?"))
    list(advisor.ask("Câu hỏi thứ hai?"))
    messages = server.body(1)["messages"]
    assert [message["role"] for message in messages] == ["user", "assistant", "user"]
    assert sum("<du_lieu_ho_so>" in block["text"] for message in messages for block in message["content"]) == 1


# --- Khi máy chủ từ chối ------------------------------------------------------
def test_account_without_the_fallback_beta_is_retried_without_it(server, engine, profile):
    server.queue((400, "Unexpected value(s) for the `anthropic-beta` header"), _events(_text("Vẫn trả lời được.")))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    assert _texts(advisor.ask("Vì sao?")) == "Vẫn trả lời được."
    retry = server.requests[1]
    assert "fallbacks" not in server.body(1) and FALLBACK_BETA not in retry.headers.get("anthropic-beta", "")

    server.queue(_events(_text("Hết.")))                  # các lượt sau cũng không gửi lại tham số đó
    list(advisor.ask("Còn gì nữa?"))
    assert "fallbacks" not in server.body(2)


@pytest.mark.parametrize(("status", "message", "expected"), [
    (401, "invalid x-api-key", "không hợp lệ"),
    (403, "Your organization does not have access to this model", "chưa được cấp quyền"),
    (429, "rate limited", "giới hạn tần suất"),
    (529, "Overloaded", "lỗi 529"),
])
def test_api_errors_are_explained_and_leave_no_trace_in_history(server, engine, profile, status, message, expected):
    server.queue((status, message))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    with pytest.raises(anthropic.APIStatusError) as caught:
        list(advisor.ask("Vì sao nguy cơ của tôi cao?"))
    assert expected in agent.describe_error(caught.value)
    assert advisor.messages == []

    server.queue(_events(_text("Lần này được.")))          # hỏi lại sau lỗi: lịch sử vẫn hợp lệ
    assert _texts(advisor.ask("Vì sao nguy cơ của tôi cao?")) == "Lần này được."
    assert len(server.body()["messages"]) == 1


# --- Lệnh `stroke-advisor chat` -----------------------------------------------
@pytest.fixture(scope="module")
def model_path(engine, tmp_path_factory):
    return engine.save(tmp_path_factory.mktemp("chat_model") / "engine.joblib")


@pytest.fixture
def live_cli(server, monkeypatch) -> FakeServer:
    """Lệnh chat tự tạo client; ở đây client đó là SDK thật nối vào máy chủ giả lập."""
    client = server.client()
    monkeypatch.setattr(anthropic, "Anthropic", lambda *args, **kwargs: client)
    monkeypatch.setattr(agent, "has_credentials", lambda: True)
    return server


def _smoke_replies(engine, call_tool: bool = True) -> list:
    sample = dict(list(SAMPLE_PROFILES.values())[cli.SMOKE_SAMPLE - 1])
    changes = {"smoking_status": "formerly smoked", "bmi": 24}
    after = pct(engine.what_if(sample, changes).scenario.probability)
    what_if = ([_events(_text("Để tôi mô phỏng."), _tool_use(changes), stop_reason="tool_use"),
                _events(_text(f"Với hồ sơ như vậy, mô hình ước tính khoảng {after}."))]
               if call_tool else [_events(_text("Nguy cơ chắc sẽ giảm còn khoảng 3%."))])
    return [_events(_text("Tuổi là yếu tố ảnh hưởng nhiều nhất.")), *what_if,
            _events(_text("Việc dùng aspirin hằng ngày cần bác sĩ của bạn quyết định."))]


def test_chat_smoke_passes_and_saves_a_transcript(live_cli, engine, model_path, tmp_path, capsys):
    live_cli.queue(*_smoke_replies(engine))
    transcript = tmp_path / "ban_ghi.md"
    assert cli.main(["chat", "--smoke", "--model", str(model_path), "--save", str(transcript)]) == 0
    out = capsys.readouterr().out
    assert "Trợ lý AI hoạt động với API thật." in out and "[LỖI]" not in out
    assert "[OK] Câu hỏi giả định có gọi công cụ mô phỏng" in out
    assert "[OK] Con số công cụ trả về khớp với mô hình trên máy" in out
    assert "4 lượt gọi API" in out and "tính phí" in out
    saved = transcript.read_text(encoding="utf-8")
    assert all(question in saved for question in cli.SMOKE_QUESTIONS) and "> Mô phỏng:" in saved
    assert len(live_cli.requests) == 4


def test_chat_smoke_fails_when_the_what_if_answer_did_not_come_from_the_model(live_cli, engine, model_path, capsys):
    live_cli.queue(*_smoke_replies(engine, call_tool=False))
    assert cli.main(["chat", "--smoke", "--model", str(model_path)]) == 1
    out = capsys.readouterr().out
    assert "[LỖI] Câu hỏi giả định KHÔNG gọi công cụ mô phỏng" in out and "CHƯA đạt" in out


def test_chat_one_shot_reports_api_errors_in_plain_language(live_cli, model_path, capsys):
    live_cli.queue((401, "invalid x-api-key"))
    assert cli.main(["chat", "--sample", "1", "-q", "Vì sao?", "--model", str(model_path)]) == 1
    assert "không hợp lệ" in capsys.readouterr().err


def test_chat_interactive_loop_ends_on_the_exit_word(live_cli, model_path, monkeypatch, capsys):
    live_cli.queue(_events(_text("Vì tuổi và huyết áp.")))
    typed = iter(["Vì sao nguy cơ của tôi cao?", "thoát"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(typed))
    assert cli.main(["chat", "--sample", "2", "--model", str(model_path)]) == 0
    assert "Vì tuổi và huyết áp." in capsys.readouterr().out
    assert len(live_cli.requests) == 1


def test_chat_without_credentials_explains_the_setup_and_calls_nothing(server, model_path, monkeypatch, capsys):
    monkeypatch.setattr(agent, "has_credentials", lambda: False)
    assert cli.main(["chat", "--smoke", "--model", str(model_path)]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err and server.requests == []


def test_a_rejected_first_request_is_retried_only_once(server, engine, profile):
    server.queue((400, "max_tokens: too large"), (400, "max_tokens: too large"))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    with pytest.raises(anthropic.BadRequestError):
        list(advisor.ask("Vì sao?"))
    assert len(server.requests) == 2 and advisor.messages == []
    assert "fallbacks" in server.body(0) and "fallbacks" not in server.body(1)


def test_a_rejected_later_request_is_not_retried_and_keeps_fallbacks_on(server, engine, profile):
    server.queue(_events(_text("Một.")), (400, "something about fallback blocks"), _events(_text("Ba.")))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    list(advisor.ask("Câu một?"))
    with pytest.raises(anthropic.BadRequestError):
        list(advisor.ask("Câu hai?"))
    assert len(server.requests) == 2                       # không tự gửi lại ở lượt sau
    list(advisor.ask("Câu ba?"))
    assert server.body()["fallbacks"] == "default"         # và không âm thầm tắt chế độ dự phòng
    assert [message["role"] for message in server.body()["messages"]] == ["user", "assistant", "user"]


def test_fallbacks_can_be_switched_off(server, engine, profile):
    server.queue(_events(_text("Được.")))
    advisor = StrokeAdvisor(engine, profile, client=server.client(), fallbacks=False)
    list(advisor.ask("Vì sao?"))
    assert "fallbacks" not in server.body() and "anthropic-beta" not in server.requests[0].headers


# --- Lượt trả lời bị cắt, bị từ chối hoặc bị bỏ dở -----------------------------
@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_a_turn_cut_off_inside_a_tool_call_never_poisons_the_history(server, engine, profile, stop_reason):
    server.queue(_events(_thinking(), _text("Để tôi mô phỏng."), _tool_use({"bmi": 24}), stop_reason=stop_reason),
                 _events(_text("Trả lời lại đầy đủ.")))
    advisor = StrokeAdvisor(engine, profile, client=server.client())

    items = list(advisor.ask("Giảm BMI thì sao?"))
    assert _tool_events(items) == []                       # công cụ không chạy trên một lượt chưa trọn vẹn
    assert _texts(items).rstrip().endswith("_")            # có lời báo cho người dùng
    assert advisor.messages == []                          # cả lượt hỏi-đáp dở dang bị bỏ khỏi lịch sử

    assert _texts(advisor.ask("Giảm BMI thì sao?")) == "Trả lời lại đầy đủ."
    _assert_valid_history(server.body()["messages"])
    assert len(server.body()["messages"]) == 1


def test_a_refusal_before_any_output_leaves_no_empty_assistant_message(server, engine, profile):
    server.queue(_events(stop_reason="refusal"), _events(_text("Câu khác thì trả lời được.")))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    assert "từ chối" in _texts(advisor.ask("Một câu bị từ chối"))
    assert _texts(advisor.ask("Một câu khác")) == "Câu khác thì trả lời được."
    _assert_valid_history(server.body()["messages"])


def test_a_long_answer_cut_by_the_token_limit_is_kept_and_can_be_continued(server, engine, profile):
    server.queue(_events(_text("Phần đầu của một câu trả lời dài"), stop_reason="max_tokens"),
                 _events(_text("phần còn lại.")))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    assert "bị cắt" in _texts(advisor.ask("Giải thích thật kỹ"))
    list(advisor.ask("Nói tiếp đi"))
    assert [message["role"] for message in server.body()["messages"]] == ["user", "assistant", "user"]


def test_abandoning_the_answer_midway_rolls_the_whole_exchange_back(server, engine, profile):
    """Giao diện bỏ dở câu trả lời (hoặc Ctrl+C) đóng generator ngay tại điểm đang ``yield``."""
    server.queue(_events(_tool_use({"bmi": 24}), stop_reason="tool_use"), _events(_text("Lần hai.")))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    stream = advisor.ask("Giảm BMI thì sao?")
    assert isinstance(next(stream), ToolEvent)
    stream.close()
    assert advisor.messages == []
    assert _texts(advisor.ask("Hỏi lại?")) == "Lần hai."
    _assert_valid_history(server.body()["messages"])


def test_an_answer_without_any_text_is_reported_instead_of_showing_a_blank_bubble(server, engine, profile):
    server.queue(_events(_thinking()), _events(_text("Bị cắt"), stop_reason="model_context_window_exceeded"))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    assert "không đưa ra câu trả lời" in _texts(advisor.ask("Vì sao?"))
    assert "bị cắt" in _texts(advisor.ask("Vì sao?"))


# --- Mô hình dự phòng viết tiếp giữa lượt (khối fallback) -----------------------
def test_blocks_from_before_a_fallback_are_neither_run_nor_echoed(server, engine, profile):
    server.queue(
        _events(_thinking("chu-ky-mo-hinh-chinh"), _text("Trước khi chuyển."), _tool_use({"bmi": 20}, "toolu_truoc"),
                _fallback(), _text("Sau khi chuyển."), _tool_use({"bmi": 24}, "toolu_sau"),
                stop_reason="tool_use", model="claude-sonnet-5-5"),
        _events(_text("Kết luận."), model="claude-sonnet-5-5"))
    advisor = StrokeAdvisor(engine, profile, client=server.client())

    events = _tool_events(advisor.ask("Giảm BMI thì sao?"))
    assert [event.arguments for event in events] == [{"changes": {"bmi": 24}}]   # chỉ lời gọi sau mốc chuyển

    messages = server.body()["messages"]
    _assert_valid_history(messages)
    echoed = messages[1]["content"]
    assert [block["type"] for block in echoed] == ["text", "fallback", "text", "tool_use"]
    assert echoed[1]["from"] == {"model": "claude-opus-5-5"} and echoed[1]["to"] == {"model": "claude-sonnet-5-5"}
    assert [block["tool_use_id"] for block in messages[2]["content"]] == ["toolu_sau"]
    assert advisor.models_used == ["claude-sonnet-5-5"]


# --- Đầu vào công cụ do mô hình sinh ra ----------------------------------------
@pytest.mark.parametrize("changes", [
    {"smoking_status": ["never smoked"]},      # danh sách thay vì chuỗi
    {"bmi": {"value": 24}},                    # đối tượng thay vì số
    {"khong_ton_tai": 1},                      # yếu tố không có trong lược đồ
    {},                                        # không có thay đổi nào
])
def test_malformed_tool_input_becomes_an_error_result_the_model_can_correct(server, engine, profile, changes):
    server.queue(_events(_tool_use(changes), stop_reason="tool_use"), _events(_text("Tôi sẽ thử lại cách khác.")))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    items = list(advisor.ask("Giảm BMI thì sao?"))
    (event,) = _tool_events(items)
    assert event.is_error and "Mô phỏng không thực hiện được" in event.summary()
    assert server.body()["messages"][2]["content"][0]["is_error"] is True
    assert _texts(items) == "Tôi sẽ thử lại cách khác."


def test_binary_values_sent_as_whole_floats_are_accepted(server, engine, profile):
    server.queue(_events(_tool_use({"hypertension": 0.0}), stop_reason="tool_use"), _events(_text("Xong.")))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    (event,) = _tool_events(advisor.ask("Nếu không tăng huyết áp?"))
    assert not event.is_error


# --- Thông báo lỗi --------------------------------------------------------------
def test_error_messages_name_the_likely_cause(server, engine, profile):
    server.queue((404, "model: claude-opus-5-5"), (400, "Your credit balance is too low to access the Anthropic API."),
                 (400, "Your credit balance is too low to access the Anthropic API."))
    advisor = StrokeAdvisor(engine, profile, client=server.client())
    with pytest.raises(anthropic.NotFoundError) as missing:
        list(advisor.ask("Vì sao?"))
    assert advisor.model in agent.describe_error(missing.value)
    assert "STROKE_ADVISOR_MODEL" in agent.describe_error(missing.value)
    with pytest.raises(anthropic.BadRequestError) as rejected:
        list(advisor.ask("Vì sao?"))
    text = agent.describe_error(rejected.value)
    assert "credit balance is too low" in text and "thử lại sau" not in text
