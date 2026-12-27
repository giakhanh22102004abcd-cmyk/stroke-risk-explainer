"""Ai được mở một đợt khám, và hồ sơ của đợt được giữ tới khi nào.

Hai việc luật giao cho nơi khám. Chỉ người được giao mới được xem dữ liệu sức khỏe (Nghị định 356/2025/NĐ-CP, Điều 4): phần mềm giữ ở
một cửa, :func:`may_open`, mà mọi đường dẫn có mã đợt hay mã người đều phải qua; các trang gộp nhiều đợt lọc bằng :func:`seen`. Hết
hạn giữ thì phải xoá (Luật 91/2025/QH15, Điều 14): phần mềm chỉ nhắc, quản trị bấm xoá, vì xoá nhầm thì không lấy lại được.
"""

from __future__ import annotations

import calendar
import sqlite3
from collections.abc import Iterable, Mapping
from datetime import date, datetime
from typing import Any

from . import db as storage

KEEP_CHOICES = {12: "1 năm", 24: "2 năm", 36: "3 năm", 60: "5 năm", 120: "10 năm"}
KEEP_DEFAULT = 12                    # khám sức khỏe mỗi năm một lần: sang năm có danh sách mới thay danh sách này


# --- Ai được mở -----------------------------------------------------------------------------------
def seen(viewer: Mapping[str, Any] | None, column: str = "campaign_id") -> str:
    """Điều kiện SQL chỉ lấy những đợt mà ``viewer`` được mở. Quản trị thấy mọi đợt; None là lệnh bảo trì của máy chủ."""
    if viewer is None or viewer["role"] == storage.ROLE_ADMIN:
        return "1"
    return (f"{column} NOT IN (SELECT id FROM campaigns WHERE restricted = 1 AND id NOT IN"
            f" (SELECT campaign_id FROM campaign_staff WHERE user_id = {int(viewer['id'])}))")


def may_open(conn: sqlite3.Connection, viewer: Mapping[str, Any], campaign_id: int | None = None, person_id: int | None = None) -> bool:
    """Người này có được mở đợt ``campaign_id``, hay hồ sơ ``person_id``, không. Mã không có thật thì để trang tự trả lời."""
    if person_id is not None:
        row = conn.execute("SELECT campaign_id FROM people WHERE id = ?", (person_id,)).fetchone()
        if row is not None and not may_open(conn, viewer, row["campaign_id"]):
            return False
    return campaign_id is None or conn.execute(f"SELECT 1 FROM campaigns WHERE id = ? AND NOT ({seen(viewer, 'id')})", (campaign_id,)).fetchone() is None


def staff_of(conn: sqlite3.Connection, campaign_id: int) -> set[int]:
    """Những nhân viên được giao một đợt chỉ dành cho một số người."""
    return {int(row[0]) for row in conn.execute("SELECT user_id FROM campaign_staff WHERE campaign_id = ?", (campaign_id,))}


def restrict(conn: sqlite3.Connection, campaign_id: int, staff: Iterable[int] | None) -> None:
    """``staff``: những người được mở đợt này, ngoài quản trị; None là mọi nhân viên."""
    conn.execute("DELETE FROM campaign_staff WHERE campaign_id = ?", (campaign_id,))
    conn.execute("UPDATE campaigns SET restricted = ? WHERE id = ?", (int(staff is not None), campaign_id))
    conn.executemany("INSERT INTO campaign_staff (campaign_id, user_id) SELECT ?, id FROM users WHERE id = ? AND role = ?",
                     [(campaign_id, int(user_id), storage.ROLE_STAFF) for user_id in set(staff or ())])


def who(conn: sqlite3.Connection, campaign: Mapping[str, Any]) -> str:
    """"Mọi nhân viên xem được" hoặc "Chỉ 2 nhân viên và quản trị xem được"."""
    if not campaign["restricted"]:
        return "Mọi nhân viên xem được"
    count = len(staff_of(conn, campaign["id"]))
    return f"Chỉ {count} nhân viên và quản trị xem được" if count else "Chỉ quản trị xem được"


# --- Giữ tới khi nào ------------------------------------------------------------------------------
def parse_keep(value: Any) -> int | None:
    """Ô "Giữ hồ sơ trong": số tháng, hoặc rỗng khi chưa đặt hạn. Giá trị lạ thì lấy mức mặc định."""
    text = str(value if value is not None else "").strip()
    if not text:
        return None
    return int(text) if text.isdecimal() and int(text) in KEEP_CHOICES else KEEP_DEFAULT


def later(day: date, months: int) -> date:
    """Cùng ngày đó, sau ``months`` tháng; 29/2 của năm không nhuận thì là 28/2."""
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def _day(stamp: str) -> date:
    return storage.here(datetime.fromisoformat(stamp)).date()


# Bệnh nhân nhập tay không tới cùng một ngày, nên hạn của mỗi người tính riêng: từ lần cuối nơi khám hoặc chính họ ghi gì vào hồ sơ. Ai còn
# đang được theo dõi thì chưa xong việc, nên chưa hết hạn.
_TOUCHED = ("MAX(consent_at, COALESCE(updated_at, ''), first_step_at, asked_at, data_ask_at, recall_at,"
            " COALESCE((SELECT MAX(at) FROM readings WHERE person_id = people.id), ''))")


def kept_until(campaign: Mapping[str, Any], touched: str = "") -> date | None:
    """Ngày cuối được giữ; None khi chưa đặt hạn. Một danh sách tính từ ngày tải lên, một bệnh nhân nhập tay tính từ ``touched``."""
    if not campaign["keep_months"]:
        return None
    return later(_day(touched or campaign["replaced_at"] or campaign["created_at"]), campaign["keep_months"])


def kept_until_for(conn: sqlite3.Connection, campaign: Mapping[str, Any], person_id: int, single: bool) -> date | None:
    """Hồ sơ của một người được giữ tới ngày nào."""
    row = conn.execute(f"SELECT {_TOUCHED} FROM people WHERE id = ?", (person_id,)).fetchone() if single else None
    return kept_until(campaign, row[0] if row is not None else "")


def expired(conn: sqlite3.Connection, campaign: Mapping[str, Any], today: date | None = None) -> list[dict[str, Any]]:
    """Bệnh nhân nhập tay đã hết hạn giữ, ai hết hạn trước đứng trước."""
    today, people = today or storage.here().date(), []
    for row in conn.execute(f"SELECT id, row_no, code, name, {_TOUCHED} AS touched FROM people WHERE campaign_id = ?", (campaign["id"],)):
        until = kept_until(campaign, row["touched"])
        if until is not None and until < today:
            people.append({"id": row["id"], "label": row["name"] or row["code"] or f"Dòng {row['row_no']}", "until": until})
    return sorted(people, key=lambda item: item["until"])


def overdue(conn: sqlite3.Connection, viewer: Mapping[str, Any], single: str, today: date | None = None) -> list[dict[str, Any]]:
    """Việc xoá đang chờ: danh sách đã hết hạn giữ, và số bệnh nhân nhập tay đã hết hạn. ``single``: tên nguồn của các đợt nhập tay."""
    today, waiting = today or storage.here().date(), []
    for row in conn.execute(f"SELECT * FROM campaigns WHERE keep_months IS NOT NULL AND {seen(viewer, 'id')} ORDER BY id").fetchall():
        if row["source_name"] == single:
            people = expired(conn, row, today)
            if people:
                waiting.append({"id": row["id"], "words": f"{len(people)} bệnh nhân nhập tay đã hết hạn giữ hồ sơ.", "url": f"/dot-kham/{row['id']}/het-han"})
        elif kept_until(row) < today:
            waiting.append({"id": row["id"], "words": f"Đợt \"{row['name']}\" đã hết hạn giữ hồ sơ từ {kept_until(row):%d/%m/%Y}.", "url": f"/dot-kham/{row['id']}/xoa"})
    return waiting
