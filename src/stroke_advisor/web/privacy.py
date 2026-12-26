"""Quyền của người trong hồ sơ: đồng ý trước khi lưu, xin sửa, xin xoá, và hạn mà nơi khám phải làm xong.

Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 và Nghị định 356/2025/NĐ-CP, có hiệu lực từ 1/1/2026. Tình trạng sức khỏe là dữ liệu nhạy
cảm (Nghị định, Điều 4): muốn dùng thì người đó phải đồng ý trước, và nơi khám phải chứng minh được ai đồng ý, lúc nào (Luật, Điều 9
và 26; Nghị định, Điều 6). Họ xin sửa hay xoá thì phải trả lời trong 2 ngày làm việc, sửa trong 10 ngày, xoá trong 20 ngày (Nghị
định, Điều 5). Mô-đun này lo phần phần mềm làm được; việc của nơi khám ở docs/03, mục 10. Đây không phải tư vấn pháp lý.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

from . import access, follow, service
from . import db as storage

FIX, ERASE = "sua", "xoa"
ASKS = {FIX: "Xin sửa thông tin", ERASE: "Xin xoá hồ sơ"}
REPLY_WORKDAYS = 2
FINISH_DAYS = {FIX: 10, ERASE: 20}

LAWS = [
    ("Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15", "https://thuvienphapluat.vn/van-ban/Bo-may-hanh-chinh/Luat-Bao-ve-du-lieu-ca-nhan-2025-so-91-2025-QH15-625628.aspx"),
    ("Nghị định 356/2025/NĐ-CP", "https://vbpl.moj.gov.vn/TW/Lists/vbpq/Attachments/187276/ND.356.2025.doc"),
]


def reply_by(asked: datetime) -> datetime:
    """Hạn trả lời: hai ngày làm việc sau khi nhận. Không trừ ngày lễ, nên gặp lễ thì hạn này sớm hơn hạn thật."""
    day, left = asked, REPLY_WORKDAYS
    while left:
        day += timedelta(days=1)
        left -= day.weekday() < 5
    return day


def _view(row: Mapping[str, Any]) -> dict[str, Any]:
    asked = storage.here(datetime.fromisoformat(row["data_ask_at"]))
    return {"kind": row["data_ask"], "words": ASKS[row["data_ask"]], "asked": asked, "told": bool(row["data_told_at"]),
            "reply_by": f"{reply_by(asked):%d/%m/%Y}", "finish_by": f"{asked + timedelta(days=FINISH_DAYS[row['data_ask']]):%d/%m/%Y}"}


def request_of(row: Mapping[str, Any]) -> dict[str, Any] | None:
    """Yêu cầu đang chờ của một người, kèm các hạn; None khi không có."""
    return _view(row) if row["data_ask"] in ASKS else None


def pending(conn: sqlite3.Connection, viewer: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """Mọi yêu cầu chưa xong trong các đợt mà ``viewer`` được mở, ai xin trước đứng trước."""
    people = [service.person_view(row) for row in conn.execute(f"SELECT * FROM people WHERE data_ask != '' AND {access.seen(viewer)} ORDER BY data_ask_at")]
    return [{**request_of(item), "id": item["id"], "label": item["label"], "phone": follow.phone(item["extra"])} for item in people]


def count(conn: sqlite3.Connection, viewer: Mapping[str, Any] | None) -> int:
    return int(conn.execute(f"SELECT COUNT(*) FROM people WHERE data_ask != '' AND {access.seen(viewer)}").fetchone()[0])


def ask(conn: sqlite3.Connection, person_id: int, kind: str) -> None:
    """Ghi yêu cầu của bệnh nhân; rỗng là rút lại."""
    if kind and kind not in ASKS:
        raise service.ServiceError("Hãy tải lại trang rồi chọn lại.")
    conn.execute("UPDATE people SET data_ask = ?, data_ask_at = ?, data_told_at = '' WHERE id = ?", (kind, storage.stamp() if kind else "", person_id))


def told(conn: sqlite3.Connection, person_id: int) -> None:
    conn.execute("UPDATE people SET data_told_at = ? WHERE id = ? AND data_ask != ''", (storage.stamp(), person_id))
