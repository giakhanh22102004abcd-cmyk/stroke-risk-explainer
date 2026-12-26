"""Đo huyết áp ở nhà: cách đo, cách tính trung bình, và những câu bệnh nhân đọc được.

Theo khuyến cáo 2022 của Phân hội Tăng huyết áp Việt Nam: ít nhất 3 ngày, tốt nhất 7 ngày; sáng và tối, mỗi lần hai lượt cách nhau
một phút; bỏ ngày đầu; trung bình nên dưới 135/85. Từ 180/120 thì đo lại ngay, vẫn cao thì gặp bác sĩ, có dấu hiệu nguy hiểm thì gọi
115 (Hiệp hội Tim mạch Hoa Kỳ). Dưới 90/60 là thấp (NHS), và người bệnh không tự đổi thuốc theo số tự đo.

Ứng dụng ghi số đo ở ``web/pressure.py``. ``web/static/page/pressure.js`` vẽ bảng và tính cùng phép này trong trình duyệt;
``tests/test_pressure.py`` giữ hai bên khớp nhau.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

STEP = "hypertension"                              # việc nào thì có sổ này (khoá của guidelines.FIRST_STEPS)
HIGH, LOW, SEVERE = (135, 85), (90, 60), (180, 120)
MIN_DAYS, MIN_COUNT = 3, 12                        # đủ chừng này mới tính trung bình: 3 ngày, mỗi ngày sáng 2 lần và tối 2 lần
LIMITS = ((60, 300), (30, 200))

WORDS = {
    "how": "Ngồi tựa lưng, tay đặt trên bàn, nghỉ 5 phút, không nói chuyện. Đo hai lượt cách nhau một phút, ghi cả hai.",
    "left": "Ghi đủ 3 ngày và 12 lần thì có số trung bình. Bạn đã ghi {days} ngày, {count} lần.",
    "high": "Trung bình {mean}: cao. Đo ở nhà nên dưới 135/85. Đưa bảng này cho bác sĩ xem.",
    "low": "Trung bình {mean}: thấp. Hỏi bác sĩ, nhất là khi hay chóng mặt. Đừng tự ngưng thuốc.",
    "fine": "Trung bình {mean}: dưới 135/85, đúng mức nên giữ khi đo ở nhà. Đang uống thuốc thì vẫn uống như bác sĩ dặn.",
    "severe": "{last} là rất cao. Ngồi nghỉ ít nhất một phút rồi đo lại.",
    "again": "Hai lần liền đều rất cao, lần cuối {last}. Gặp bác sĩ ngay hôm nay, đừng đợi nhân viên gọi.",
    "danger": "Đau ngực, đau lưng, khó thở, nhìn mờ, nói khó, tê hay yếu tay chân: gọi 115 ngay.",
    "wrong": "Số trên từ 60 tới 300, số dưới từ 30 tới 200, và số trên lớn hơn số dưới. Hãy xem lại máy rồi ghi lại.",
    "chart": "Mỗi vạch là một lần đo, buổi sáng bên trái, chiều tối bên phải. Màu cam: từ 135/85 trở lên.",
}
SOURCES = [
    ("Phân hội Tăng huyết áp Việt Nam 2022", "https://doi.org/10.1111/jch.14580"),
    ("Hiệp hội Tim mạch Hoa Kỳ", "https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/when-to-call-911-for-high-blood-pressure"),
    ("NHS", "https://www.nhs.uk/conditions/low-blood-pressure-hypotension/"),
]

Row = Sequence[Any]                                # (ngày 'YYYY-MM-DD', buổi: 0 sáng hoặc 1 chiều tối, số trên, số dưới), theo thứ tự ghi


def over(pair: Sequence[int], cut: tuple[int, int]) -> bool:
    return pair[0] >= cut[0] or pair[1] >= cut[1]


def read(top: str, low: str) -> tuple[int, int]:
    """Hai số người ta gõ; ``ValueError`` khi không phải số, ngoài khoảng máy đo được, hoặc gõ ngược."""
    pair = (int(str(top).strip()), int(str(low).strip()))
    if pair[0] <= pair[1] or not all(low <= value <= high for value, (low, high) in zip(pair, LIMITS)):
        raise ValueError(WORDS["wrong"])
    return pair


def summary(rows: Sequence[Row]) -> dict[str, Any]:
    """Đã ghi bao nhiêu, trung bình (bỏ ngày đầu; None khi chưa đủ) đang ở mức nào, và những lần rất cao.

    ``severe``: 0 khi lần ghi cuối không rất cao, 1 khi có, 2 khi hai lần cuối liền nhau đều rất cao.
    """
    pairs, days = [(row[2], row[3]) for row in rows], sorted({row[0] for row in rows})
    counted = [pair for row, pair in zip(rows, pairs) if row[0] != days[0]] if len(days) >= MIN_DAYS and len(rows) >= MIN_COUNT else []
    mean = tuple(int(sum(pair[k] for pair in counted) / len(counted) + 0.5) for k in (0, 1)) if counted else None
    level = "left" if mean is None else "high" if over(mean, HIGH) else "low" if mean[0] < LOW[0] or mean[1] < LOW[1] else "fine"
    top = [pair for pair in pairs if over(pair, SEVERE)]
    tail = [over(pair, SEVERE) for pair in pairs[-2:]]
    return {"days": len(days), "count": len(rows), "mean": mean, "level": level, "last": pairs[-1] if pairs else None,
            "severe": 0 if not tail or not tail[-1] else sum(tail), "top": top}


def text(pair: Sequence[int]) -> str:
    return f"{pair[0]}/{pair[1]}"


def say(found: dict[str, Any]) -> str:
    """Câu cho bệnh nhân dưới bảng. ``found`` từ :func:`summary`; rỗng khi chưa ghi lần nào."""
    if not found["count"]:
        return ""
    return WORDS[found["level"]].format(mean=text(found["mean"] or (0, 0)), days=found["days"], count=found["count"])


def alarm(found: dict[str, Any]) -> str:
    """Câu báo khi lần đo cuối rất cao; rỗng khi không."""
    return f"{WORDS['again' if found['severe'] > 1 else 'severe'].format(last=text(found['last']))} {WORDS['danger']}" if found["severe"] else ""


def told(found: dict[str, Any]) -> str:
    """Một câu cho nhân viên và bác sĩ; rỗng khi chưa ghi lần nào."""
    if not found["count"]:
        return ""
    levels = {"high": "cao", "low": "thấp", "fine": "dưới 135/85"}
    line = f"Tự đo ở nhà {found['days']} ngày, {found['count']} lần"
    line += f": trung bình {text(found['mean'])}, {levels[found['level']]}." if found["mean"] else ", chưa đủ 3 ngày và 12 lần để tính trung bình."
    return line + (f" Có {len(found['top'])} lần từ 180/120, gần nhất {text(found['top'][-1])}." if found["top"] else "")
