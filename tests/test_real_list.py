"""Danh sách như phòng nhân sự vẫn gửi: tải lên là chạy, và hình trong README đúng là câu trả lời của ứng dụng cho chính tệp ấy."""

from __future__ import annotations

import re

import pytest
from test_web import upload
from test_web_patient import admin, app  # noqa: F401

from stroke_advisor import batch, config
from stroke_advisor.prediction_engine import PredictionEngine
from stroke_advisor.web import real_list


@pytest.fixture(scope="module")
def published() -> PredictionEngine:
    """Mô hình đang dùng, không phải mô hình nhỏ của bộ kiểm thử: hình trong README vẽ từ nó."""
    return PredictionEngine.load()


def test_the_list_offered_for_a_try_is_read_whole(admin):  # noqa: F811
    """Tải tệp về rồi tải lên lại, không sửa gì: bảy người, đúng dòng Excel, không ai lỗi, không dòng nào bị đọc nhầm thành người."""
    assert 'href="/tep-nhu-that.xlsx"' in admin.get("/dot-kham/moi").text
    data = admin.get("/tep-nhu-that.xlsx").content
    people = [(number, row) for number, row in enumerate(real_list.ROWS, start=1) if real_list.is_person(row)]
    frame = batch.read_table(data, "danh-sach.xlsx")
    assert list(frame.index) == [number for number, _row in people]
    created = upload(admin, "/dot-kham/moi", data, "danh-sach.xlsx", name="Đợt thử tệp như thật", so_suat=str(real_list.SLOTS))
    page = admin.get(created.headers["location"]).text
    assert all(row[1] in page for _number, row in people) and "Người lập danh sách" not in page.split("Ghi chú của đợt khám")[0]


def test_the_picture_shows_what_the_application_answers(published, tmp_path):
    """Hình vẽ lại từ mô hình đang dùng phải khớp hình trong README: cùng thứ tự, cùng lý do, con số lệch nhau không quá một phần mười điểm."""
    saved, drawn = (path.read_text(encoding="utf-8") for path in (real_list.FIGURE, real_list.draw(published, tmp_path / "hinh.svg")))
    risk = r"(\d+,\d)%"
    assert re.sub(risk, "%", saved) == re.sub(risk, "%", drawn)
    numbers = [[float(value.replace(",", ".")) for value in re.findall(risk, text)] for text in (saved, drawn)]
    assert len(numbers[0]) == 5 and all(abs(old - new) < 0.11 for old, new in zip(*numbers))
    assert real_list.FIGURE.relative_to(config.PROJECT_ROOT).as_posix() in (config.PROJECT_ROOT / "README.md").read_text(encoding="utf-8")


def test_the_picture_says_who_goes_first_and_what_is_uncertain(published):
    """Đã từng đột quỵ và rung nhĩ đứng trước; bệnh của người nhà không tính; chỗ viết chưa chắc thì nhờ bác sĩ, không tự coi là bệnh."""
    order = {item["label"]: (place, item) for place, item in enumerate(real_list.answer(published), start=1)}
    assert [order[name][0] for name in ("Trần Văn Bình", "Đỗ Thị Mai")] == [1, 2]
    assert "Tăng huyết áp" not in order["Đỗ Thị Mai"][1]["short_reasons"]
    place, unsure = order["Lê Văn Tám"]
    assert place > real_list.SLOTS and real_list.reason(unsure) == "Chưa chắc, nhờ bác sĩ xem lại"
    assert len(order) == 7
