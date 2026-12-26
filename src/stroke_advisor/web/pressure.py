"""Sổ huyết áp: ai chọn việc "Đo huyết áp 7 ngày liền" thì ghi số đo ngay trên trang của họ, nhân viên và bác sĩ thấy cùng một bảng.

Cách đo và cách tính nằm ở :mod:`stroke_advisor.home_pressure`. Số từ 180/120 thì người đó lên đầu danh sách Hỏi thăm ngay lúc ghi.
Mỗi lần chọn lại việc này là một sổ mới (cột ``since``: lúc họ chọn).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

from .. import home_pressure
from . import db as storage
from . import follow, service

STEP = home_pressure.STEP
SLOTS, MOST = 14, 80                               # số buổi gần đây ghi bù được; số lần ghi tối đa của một sổ


class WrongReading(service.ServiceError):
    """Số gõ sai: trang của bệnh nhân nhắc ngay tại chỗ."""


def rows(conn: sqlite3.Connection, person_id: int, since: str = "") -> list[tuple[str, int, int, int]]:
    """Số đo của một sổ, theo thứ tự ghi. ``since`` rỗng: sổ gần nhất."""
    since = since or (conn.execute("SELECT since FROM readings WHERE person_id = ? ORDER BY id DESC LIMIT 1", (person_id,)).fetchone() or ("",))[0]
    return [tuple(row) for row in conn.execute("SELECT day, evening, sbp, dbp FROM readings WHERE person_id = ? AND since = ? ORDER BY id", (person_id, since))]


def told(conn: sqlite3.Connection, campaign_id: int) -> dict[int, str]:
    """{id người: một câu về số đo ở nhà} của cả đợt, sổ gần nhất của mỗi người."""
    books: dict[int, tuple[str, list[Any]]] = {}
    for person, since, *row in conn.execute("SELECT r.person_id, r.since, r.day, r.evening, r.sbp, r.dbp FROM readings r JOIN people p ON p.id = r.person_id "
                                            "WHERE p.campaign_id = ? ORDER BY r.id", (campaign_id,)):
        if books.get(person, ("",))[0] != since:
            books[person] = (since, [])
        books[person][1].append(row)
    return {person: home_pressure.told(home_pressure.summary(book)) for person, (_, book) in books.items()}


def slots(now: datetime | None = None) -> list[tuple[str, str]]:
    """(giá trị, tên) của những buổi ghi được, gần nhất trước: hôm nay và những ngày đã chép ra giấy."""
    here = storage.here(now)
    day, evening, found = here.date(), here.hour >= 12, []
    while len(found) < SLOTS:
        ago = (here.date() - day).days
        when = "nay" if ago == 0 else "qua" if ago == 1 else f"{day:%d/%m}"
        found.append((f"{day.isoformat()}.{int(evening)}", f"{'Chiều tối' if evening else 'Sáng'} {when}"))
        day, evening = (day, False) if evening else (day - timedelta(days=1), True)
    return found


def add(conn: sqlite3.Connection, item: Mapping[str, Any], slot: str, top: str, low: str) -> None:
    """Ghi một lần đo. Số rất cao thì báo luôn cho nhân viên, như khi họ bấm "Tôi cần giúp"."""
    if item["first_step"] != STEP:
        raise service.ServiceError("Hãy chọn việc đo huyết áp trước khi ghi số đo.")
    try:
        pair = home_pressure.read(top, low)
    except ValueError as error:
        raise WrongReading(home_pressure.WORDS["wrong"]) from error
    if slot not in dict(slots()):
        raise service.ServiceError("Buổi đo này không còn trong danh sách. Hãy tải lại trang rồi chọn lại.")
    if len(rows(conn, item["id"], item["first_step_at"])) >= MOST:
        raise service.ServiceError("Sổ đã đủ số lần ghi. Hãy đưa bảng này cho bác sĩ xem.")
    day, evening = slot.split(".")
    at = storage.stamp()
    conn.execute("INSERT INTO readings (person_id, since, day, evening, sbp, dbp, at) VALUES (?, ?, ?, ?, ?, ?, ?)", (item["id"], item["first_step_at"], day, int(evening), *pair, at))
    if home_pressure.over(pair, home_pressure.SEVERE):
        conn.execute("UPDATE people SET asked = ?, asked_at = ? WHERE id = ?", (follow.HELP, at, item["id"]))


def undo(conn: sqlite3.Connection, item: Mapping[str, Any]) -> None:
    """Bỏ lần vừa ghi, khi gõ nhầm. Lần đó đã báo nhân viên thì rút lại lời báo, trừ khi trong sổ còn lần khác rất cao."""
    book = (item["id"], item["first_step_at"])
    last = conn.execute("SELECT id, at, sbp, dbp FROM readings WHERE person_id = ? AND since = ? ORDER BY id DESC LIMIT 1", book).fetchone()
    if last is None:
        return
    conn.execute("DELETE FROM readings WHERE id = ?", (last["id"],))
    if home_pressure.over((last["sbp"], last["dbp"]), home_pressure.SEVERE):
        other = conn.execute("SELECT MAX(at) FROM readings WHERE person_id = ? AND since = ? AND (sbp >= ? OR dbp >= ?)", (*book, *home_pressure.SEVERE)).fetchone()[0]
        conn.execute("UPDATE people SET asked = ?, asked_at = ? WHERE id = ? AND asked = ? AND asked_at = ?",
                     (follow.HELP if other else "", other or "", item["id"], follow.HELP, last["at"]))
