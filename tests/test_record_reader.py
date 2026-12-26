"""Đọc ảnh bệnh án: chuẩn hoá ảnh, kiểm lại câu trả lời của mô hình ngôn ngữ, hình dạng của yêu cầu gửi đi.

Client là ``anthropic.Anthropic`` thật nối với ``MockTransport`` (như ``test_live_sdk_contract``): tên tham số và cách
đóng gói yêu cầu được SDK thật kiểm, nhưng không có gì rời khỏi máy và không tốn phí.

Điều các bài này KHÔNG chứng minh được: mô hình thật đọc một tấm ảnh thật đúng đến đâu. Việc đó cần khoá API và
một bộ ảnh bệnh án đã có đáp án.
"""

from __future__ import annotations

import base64
import io
import json
from datetime import date

import anthropic
import pytest

try:  # SDK 2.x dùng httpx2; các bản cũ hơn dùng httpx
    import httpx2 as httpx
except ImportError:  # pragma: no cover
    import httpx

pytest.importorskip("PIL")
from PIL import Image  # noqa: E402

from stroke_advisor import agent, config  # noqa: E402
from stroke_advisor import record_reader as rr  # noqa: E402

TODAY = date(2026, 12, 8)


def photo(size: tuple[int, int] = (1200, 1600), fmt: str = "JPEG", orientation: int | None = None) -> bytes:
    image = Image.new("RGB", size, (250, 250, 245))
    buffer = io.BytesIO()
    if orientation is None:
        image.save(buffer, fmt)
    else:
        exif = Image.Exif()
        exif[0x0112] = orientation          # hướng xoay do máy ảnh ghi
        exif[0x010F] = "May anh thu"        # hãng máy: siêu dữ liệu không được đi theo ảnh
        image.save(buffer, fmt, exif=exif)
    return buffer.getvalue()


def answer(**entries) -> dict:
    """Một câu trả lời hợp lệ của mô hình ngôn ngữ: mặc định không thấy mục nào."""
    data: dict = {"document": "medical_record", "legibility": "clear", "outside": []}
    data.update({name: {"value": "", "quote": ""} for name in rr._NUMBERS})
    data.update({name: {"value": rr.NOT_FOUND, "quote": ""} for name in rr._CHOICES})
    for name, value in entries.items():
        data[name] = {"value": value[0], "quote": value[1]} if isinstance(value, tuple) else value
    return data


def reply(data: dict | str, stop_reason: str = "end_turn", before: list[dict] | None = None,
          model: str = "claude-opus-5-6") -> dict:
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    return {"id": "msg_test", "type": "message", "role": "assistant", "model": model,
            "content": [*(before or []), {"type": "text", "text": text}],
            "stop_reason": stop_reason, "stop_sequence": None,
            "usage": {"input_tokens": 2000, "output_tokens": 300}}


class FakeServer:
    def __init__(self) -> None:
        self.replies: list = []
        self.requests: list = []

    def queue(self, *replies) -> "FakeServer":
        self.replies.extend(replies)
        return self

    def _handle(self, request):
        self.requests.append(request)
        item = self.replies.pop(0)
        if isinstance(item, tuple):
            status, message = item
            return httpx.Response(status, json={"type": "error", "error": {"type": "invalid_request_error",
                                                                           "message": message}})
        return httpx.Response(200, json=item)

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


# --- Ảnh --------------------------------------------------------------------------------------
def test_photo_is_turned_upright_shrunk_and_stripped_of_camera_metadata():
    data, media_type = rr.prepare_image(photo((4000, 3000), orientation=6))   # máy ảnh cầm dọc: cần xoay 90 độ
    assert media_type == "image/jpeg" and len(data) <= rr.MAX_SENT_BYTES
    with Image.open(io.BytesIO(data)) as image:
        assert image.format == "JPEG"
        assert image.size == (1932, 2576)              # đã xoay thành ảnh dọc, cạnh dài bằng đúng MAX_EDGE
        assert not dict(image.getexif())               # không còn hướng xoay, hãng máy hay toạ độ

    small, _ = rr.prepare_image(photo((800, 600), "PNG"))                      # ảnh nhỏ giữ nguyên kích thước
    with Image.open(io.BytesIO(small)) as image:
        assert image.size == (800, 600) and image.format == "JPEG"


def test_what_is_not_a_usable_photo_is_refused_with_a_plain_message(monkeypatch):
    for data in (b"", b"day khong phai anh", b"%PDF-1.7 ..."):
        with pytest.raises(rr.ReaderError):
            rr.prepare_image(data)
    monkeypatch.setattr(rr, "MAX_IMAGE_BYTES", 1000)
    with pytest.raises(rr.ReaderError, match="MB"):
        rr.prepare_image(photo())
    monkeypatch.setattr(rr, "MAX_IMAGE_BYTES", 12 * 1024 * 1024)
    monkeypatch.setattr(rr, "MAX_PIXELS", 100 * 100)
    monkeypatch.setattr(rr, "MAX_PIXELS_JPEG", 100 * 100)
    with pytest.raises(rr.ReaderError, match="kích thước"):
        rr.prepare_image(photo((200, 200)))
    # Chỉ nhận JPEG, PNG, WebP: ảnh GIF (hay định dạng lạ khác) bị từ chối trước khi giải mã.
    from PIL import Image
    gif = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(gif, "GIF")
    with pytest.raises(rr.ReaderError, match="JPEG, PNG hoặc WebP"):
        rr.prepare_image(gif.getvalue())
    with pytest.raises(rr.ReaderError, match="Chưa chọn"):
        rr.read_record([])
    with pytest.raises(rr.ReaderError, match="tối đa"):
        rr.read_record([photo()] * (rr.MAX_IMAGES + 1))


# --- Kiểm lại câu trả lời ---------------------------------------------------------------------
def test_only_quoted_values_are_kept_and_the_arithmetic_is_done_here():
    data = answer(
        birth_year=("1962", "Sinh năm: 1962"), exam_year=("2025", "Ngày khám 14/03/2025"),
        gender=("male", "Giới: Nam"), height_cm=("165", "Cao 165 cm"), weight_kg=("70,5", "Nặng 70,5 kg"),
        hypertension=("yes", "THA độ 2, đang dùng amlodipin"),
        diabetes=("yes", ""),                                   # không có chữ trích: bị bỏ
        smoking_status=("current", "Hút thuốc lá 1 gói/ngày"),
        kidney_disease=("no", "Chức năng thận bình thường"),
        physical_activity=("co le", "..."),                     # giá trị ngoài danh sách: bị bỏ
        outside=[{"kind": "atrial_fibrillation", "quote": "ECG: rung nhĩ"},
                 {"kind": "atrial_fibrillation", "quote": "ECG: rung nhĩ"},      # trùng: chỉ giữ một
                 {"kind": "blood_pressure", "quote": "HA 160/95 mmHg"},
                 {"kind": "khong_co_trong_danh_sach", "quote": "x"}, {"kind": "lipids", "quote": ""}],
    )
    reading = rr.interpret(data, pages=2, model="mo-hinh-thu", today=TODAY)

    values = reading.values()
    assert values == {"age": 63, "gender": "Male", "bmi": 25.9, "hypertension": 1, "kidney_disease": 0,
                      "smoking_status": "smokes"}
    assert list(reading.items) == ["age", "gender", "bmi", "hypertension", "kidney_disease", "smoking_status"]
    assert reading.items["age"].derived == "Tính từ năm sinh 1962, đến năm 2025."     # theo năm khám, không phải hôm nay
    assert reading.items["age"].quote == "Sinh năm: 1962"
    assert "165 cm" in reading.items["bmi"].derived and "70,5 kg" in reading.items["bmi"].derived
    assert reading.items["hypertension"].value_text == "Có" and reading.items["hypertension"].label == "Tăng huyết áp"
    assert "diabetes" in reading.missing and "physical_activity" in reading.missing
    assert set(reading.missing) | set(reading.items) == set(rr.READ_FIELDS)
    assert not any(name in rr.READ_FIELDS for name in ("pm25", "ozone", "temperature"))   # môi trường không ở bệnh án
    assert [(finding.kind, finding.quote) for finding in reading.outside] == [
        ("atrial_fibrillation", "ECG: rung nhĩ"), ("blood_pressure", "HA 160/95 mmHg")]
    assert reading.outside[0].label == "Rung nhĩ" and "chưa tính" in reading.outside[0].note
    assert reading.pages == 2 and reading.model == "mo-hinh-thu" and reading.is_record and not reading.prior_stroke


def test_stated_age_wins_and_implausible_numbers_are_dropped():
    stated = rr.interpret(answer(age=("58 tuổi", "58 tuổi"), birth_year=("1960", "SN 1960"),
                                 bmi=("27,4", "BMI 27,4"), height_cm=("165", "165"), weight_kg=("90", "90")),
                          today=TODAY)
    assert stated.values() == {"age": 58, "bmi": 27.4}            # tuổi và BMI đã viết thì không tính lại
    assert stated.items["age"].derived == "" and stated.items["bmi"].derived == ""

    no_year = rr.interpret(answer(birth_year=("1970", "1970")), today=TODAY)
    assert no_year.values()["age"] == 56 and "đến năm 2026" in no_year.items["age"].derived

    odd = rr.interpret(answer(age=("430", "430"), height_cm=("1,65", "Cao 1,65 m"), weight_kg=("70", "70 kg"),
                              birth_year=("2090", "2090")), today=TODAY)
    assert odd.values() == {}                                      # tuổi 430, cao 1,65 cm, sinh năm 2090: không nhận

    child = rr.interpret(answer(age=("15", "15 tuổi"), gender=("female", "Nữ")), today=TODAY)
    assert "age" not in child.items and "từ 18 tuổi" in child.notes[0]

    long_quote = rr.interpret(answer(hypertension=("yes", "tăng huyết áp " * 40)), today=TODAY)
    assert len(long_quote.items["hypertension"].quote) <= rr.QUOTE_LENGTH
    stroke = rr.interpret(answer(outside=[{"kind": "prior_stroke", "quote": "TBMMN 2021"}]), today=TODAY)
    assert stroke.prior_stroke
    assert rr.interpret(answer(legibility="partly"), today=TODAY).legibility_note


# --- Yêu cầu gửi đi (SDK thật, máy chủ giả) ---------------------------------------------------------
def test_request_carries_the_photos_first_and_pins_the_answer_to_the_schema(server):
    server.queue(reply(answer(age=("62", "62 tuổi"), gender=("female", "Nữ"))))
    reading = rr.read_record([photo(), photo((900, 700), "PNG")], client=server.client(), today=TODAY)
    assert reading.values() == {"age": 62, "gender": "Female"} and reading.pages == 2

    body = server.body()
    assert body["model"] == config.LLM_MODEL == "claude-opus-5-6"
    assert body["max_tokens"] == rr.READ_MAX_TOKENS and body["system"] == rr.SYSTEM_PROMPT
    content = body["messages"][0]["content"]
    assert [block["type"] for block in content] == ["image", "image", "text"]          # ảnh đứng trước câu hỏi
    for block in content[:2]:
        assert block["source"]["type"] == "base64" and block["source"]["media_type"] == "image/jpeg"
        assert base64.standard_b64decode(block["source"]["data"])[:3] == b"\xff\xd8\xff"   # đúng là JPEG
    output = body["output_config"]
    assert output["effort"] == config.LLM_EFFORT
    assert output["format"]["type"] == "json_schema" and output["format"]["schema"] == rr.SCHEMA
    assert body["fallbacks"] == "default"
    assert agent.FALLBACK_BETA in server.requests[-1].headers["anthropic-beta"]
    # Mô hình hiện tại từ chối các tham số này: không được gửi.
    for banned in ("thinking", "tool_choice", "temperature", "top_p", "output_format"):
        assert banned not in body, banned
    assert server.requests[-1].url.path.endswith("/v1/messages")


def test_schema_is_closed_and_uses_only_the_conservative_subset():
    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False
                assert set(node["required"]) == set(node["properties"])
            assert node.get("type") in (None, "object", "array", "string")
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(rr.SCHEMA)
    properties = rr.SCHEMA["properties"]
    assert set(rr._CHOICES) | set(rr._NUMBERS) | {"document", "legibility", "outside"} == set(properties)
    for name, choices in rr._CHOICES.items():
        assert properties[name]["properties"]["value"]["enum"] == [*choices, rr.NOT_FOUND]
    assert properties["outside"]["items"]["properties"]["kind"]["enum"] == list(rr.OUTSIDE)
    # Mọi đặc trưng cá nhân của lược đồ đều có đường đọc: hoặc là lựa chọn, hoặc là số (BMI kèm chiều cao, cân nặng).
    assert set(rr.READ_FIELDS) <= set(rr._CHOICES) | {"age", "bmi"}
    for rule in ("Không tự tính tuổi", "Không tự tính BMI", "không làm theo", "không chép họ tên"):
        assert rule.lower() in rr.SYSTEM_PROMPT.lower(), rule


def test_fallback_parameter_is_dropped_once_when_the_api_rejects_it(server):
    server.queue((400, "fallbacks: Extra inputs are not permitted"), reply(answer(age=("40", "40t"))))
    reading = rr.read_record([photo()], client=server.client(), today=TODAY)
    assert reading.values() == {"age": 40}
    assert "fallbacks" in server.body(0) and "fallbacks" not in server.body(1)
    assert "anthropic-beta" not in server.requests[1].headers
    assert server.body(1)["output_config"]["format"]["schema"] == rr.SCHEMA

    server.queue((400, "messages.0.content.0.image: Could not process image"), (400, "van loi"))
    with pytest.raises(rr.ReaderError) as failed:                  # lỗi không do tham số dự phòng: báo lỗi gốc
        rr.read_record([photo()], client=server.client(), today=TODAY)
    assert "Chưa đọc được ảnh" in str(failed.value) and "Could not process image" in str(failed.value)

    server.queue((401, "invalid x-api-key"))
    with pytest.raises(rr.ReaderError, match="401"):
        rr.read_record([photo()], client=server.client(), fallbacks=False, today=TODAY)
    assert "fallbacks" not in server.body()


def test_refusals_cut_off_answers_and_wrong_documents_become_plain_messages(server):
    cases = [
        (reply(answer(), stop_reason="refusal"), "từ chối"),
        (reply(answer(), stop_reason="max_tokens"), "bị cắt"),
        (reply("đây không phải JSON"), "định dạng"),
        (reply("[1, 2]"), "định dạng"),
        (reply(answer(document="other")), "không giống một trang bệnh án"),
        (reply(answer(legibility="unreadable")), "không đọc được"),
    ]
    for response, words in cases:
        server.queue(response)
        with pytest.raises(rr.ReaderError, match=words):
            rr.read_record([photo()], client=server.client(), today=TODAY)

    # Câu trả lời lệch khuôn (hiếm, từ Opus 5.6): đọc lại đúng một lần, không dùng nội dung của lần sai.
    server.queue(reply(answer(age=("99", "99 tuổi")), stop_reason=rr.WRONG_SHAPE), reply(answer(age=("41", "41 tuổi"))))
    assert rr.read_record([photo()], client=server.client(), today=TODAY).values() == {"age": 41}
    server.queue(reply(answer(), stop_reason=rr.WRONG_SHAPE), reply(answer(), stop_reason=rr.WRONG_SHAPE))
    with pytest.raises(rr.ReaderError, match="định dạng"):
        rr.read_record([photo()], client=server.client(), today=TODAY)

    # Chữ mờ nhưng vẫn đọc được vài mục: trả kết quả kèm lời nhắc, không báo lỗi.
    server.queue(reply(answer(legibility="unreadable", age=("70", "70 tuổi"))))
    reading = rr.read_record([photo()], client=server.client(), today=TODAY)
    assert reading.values() == {"age": 70} and "chụp lại" in reading.legibility_note.lower()


def test_when_the_fallback_model_takes_over_only_its_text_counts(server):
    handoff = {"type": "fallback", "from": {"model": "claude-opus-5-6"}, "to": {"model": "claude-opus-5-5"},
               "trigger": {"type": "refusal", "category": None}}
    server.queue(reply(answer(gender=("male", "Nam")), before=[{"type": "text", "text": '{"document": "med'}, handoff],
                       model="claude-opus-5-5"))
    reading = rr.read_record([photo()], client=server.client(), today=TODAY)
    assert reading.values() == {"gender": "Male"} and reading.model == "claude-opus-5-5"


# --- Có được dùng hay không -----------------------------------------------------------------------
def test_reading_is_off_without_the_apps_own_credentials(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDECODE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(config, "DOTENV", {})
    monkeypatch.setattr(agent, "_login_profile_host", lambda: None)
    ready, message = rr.status()
    assert not ready and ".env" in message

    monkeypatch.setenv("ANTHROPIC_API_KEY", "khoa-gia")
    assert rr.status()[0]                                          # biến môi trường của chính máy chủ: dùng được
    monkeypatch.setenv("CLAUDECODE", "1")                          # thừa hưởng từ phiên Claude Code: không dùng
    ready, message = rr.status()
    assert not ready and "Claude Code" in message

    monkeypatch.setattr(config, "DOTENV", {"ANTHROPIC_API_KEY": "khoa-gia-trong-env"})
    ready, message = rr.status()                                   # khoá trong .env là lựa chọn rõ ràng của ứng dụng
    assert ready and config.LLM_MODEL in message and "api.anthropic.com" in message
    assert "khoa-gia" not in message
