"""Định dạng số theo quy ước tiếng Việt (dấu phẩy thập phân, dấu chấm hàng nghìn)."""

from __future__ import annotations

import math
import sys


def vi_number(value: float, digits: int = 1) -> str:
    """1234.5 -> '1.234,5'."""
    text = f"{value:,.{digits}f}"
    return text.replace(",", " ").replace(".", ",").replace(" ", ".")


def so(count: float) -> str:
    """Số đếm, có dấu chấm hàng nghìn: 1889 -> "1.889"."""
    return vi_number(count, 0)


def pct(probability: float, digits: int = 1) -> str:
    """Xác suất 0..1 -> chuỗi phần trăm, ví dụ 0.0487 -> '4,9%'."""
    return f"{vi_number(probability * 100, digits)}%"


def signed_pp(delta: float, digits: int = 1) -> str:
    """Chênh lệch xác suất -> điểm phần trăm có dấu, ví dụ 0.021 -> '+2,1'."""
    points = delta * 100
    if abs(points) < 0.5 * 10 ** (-digits):
        return vi_number(0, digits)
    sign = "+" if points > 0 else "−"
    return f"{sign}{vi_number(abs(points), digits)}"


def in_100(probability: float) -> str:
    """Diễn đạt xác suất bằng tần suất tự nhiên: 'khoảng 5 trong 100 người'."""
    count = probability * 100
    if count < 0.5:
        return "dưới 1 trong 100 người"
    return f"khoảng {round(count)} trong 100 người"


def share_below(percentile: float) -> int:
    """Phần trăm hồ sơ tham chiếu có nguy cơ thấp hơn, làm tròn xuống.

    Làm tròn xuống để câu "cao hơn X% số hồ sơ" luôn đúng: 99,7 thành 99 chứ không thành 100.
    """
    return int(math.floor(percentile))


def relative_to_average(ratio: float) -> str:
    """Tỉ số nguy cơ / trung bình -> 'Gấp 1,6 lần', 'Thấp hơn 43%' hoặc 'Tương đương'."""
    if ratio >= 1.05:
        return f"Gấp {vi_number(ratio, 1)} lần"
    if ratio <= 0.95:
        return f"Thấp hơn {round((1 - ratio) * 100)}%"
    return "Tương đương"


def utf8_console() -> None:
    """In được tiếng Việt cả khi đầu ra bị chuyển hướng sang tệp trên Windows, nơi bảng mã mặc định thiếu chữ Việt."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass
