"""Hỏi thăm: bệnh nhân tự chọn một việc trên trang của họ, bảy ngày sau nhân viên hỏi lại đúng việc đó.

Tự làm một mình thì khó đổi được gì. Gộp các thử nghiệm tự đo huyết áp: không ai theo sát thì sau 12 tháng huyết áp tâm thu
coi như không đổi, có người theo sát thì thấp hơn 6,1 mmHg (:data:`PROOF`). Vì vậy việc nào đã chọn cũng phải có người hỏi lại.

Bệnh nhân tự báo được "Tôi làm xong rồi" hoặc "Tôi cần giúp" ngay trên trang của họ. Ai cần giúp thì đứng đầu danh sách ngay
lúc đó, không đợi đủ bảy ngày.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

from .. import guidelines, mechanism
from ..formatting import so, vi_number
from ..schema import fold_text
from . import access, service
from . import db as storage

ASK_AFTER = timedelta(days=7)
DONE, NOT_YET, HELP = "xong", "chua", "can-giup"
ANSWERS = {DONE: "Đã làm", NOT_YET: "Chưa làm", HELP: "Cần giúp"}
FROM_PATIENT = (DONE, HELP)                        # hai câu bệnh nhân tự bấm được trên trang của họ
SHOWN = 100                                        # mỗi phần của danh sách hiện tối đa chừng này người
REMEMBER, LATER = "goi", "nho"                     # bảy ngày sau hỏi lại câu nào, và ghi vào đâu trong people.before_after
MEASURE = "do-phim"                                # công tắc: hỏi trước khi xem phim, để biết phim có giúp hiểu hơn không
ENOUGH = 40                                        # đủ chừng này người trả lời cả hai lần mới kết luận: số định trước, để không xem đi xem lại tới lúc ra kết quả đẹp

# Tucker và cộng sự 2017, gộp dữ liệu từng người của 25 thử nghiệm: huyết áp tâm thu sau 12 tháng, so với không tự đo.
PROOF = {
    "alone": 1.0, "alone_range": "từ thấp hơn 3,3 tới cao hơn 1,2", "helped": 6.1, "helped_range": "3,2 tới 9,0",
    "source": "Tucker và cộng sự 2017, PLoS Medicine", "url": "https://doi.org/10.1371/journal.pmed.1002389",
}

_WAITING = f"first_step != '' AND ok = 1 AND (asked = '{HELP}' OR CASE WHEN asked_at != '' THEN asked_at ELSE first_step_at END <= ?)"
_NO_STEP = "first_step = '', first_step_at = '', asked = '', asked_at = ''"
_PHONE_HEADERS = {"so dien thoai", "dien thoai", "sdt", "so dt", "dt", "di dong", "so di dong", "phone", "mobile", "tel"}


def waiting(conn: sqlite3.Connection, viewer: Mapping[str, Any] | None, now: datetime | None = None) -> int:
    """Bao nhiêu người đã tới lượt hỏi thăm, trong các đợt mà ``viewer`` được mở."""
    return int(conn.execute(f"SELECT COUNT(*) FROM people WHERE {_WAITING} AND {access.seen(viewer)}", (storage.stamp((now or storage.now()) - ASK_AFTER),)).fetchone()[0])


def due_at(row: Mapping[str, Any]) -> datetime:
    """Lúc phải hỏi: bảy ngày sau khi họ chọn việc, hoặc sau lần hỏi trước. Ai báo cần giúp thì ngay lúc đó."""
    since = datetime.fromisoformat(row["asked_at"] or row["first_step_at"])
    return since if row["asked"] == HELP else since + ASK_AFTER


def phone(extra: Mapping[str, Any]) -> str:
    """Số điện thoại trong các cột khác của tệp, chỉ còn chữ số; rỗng khi tệp không có."""
    for header, value in extra.items():
        if fold_text(header) in _PHONE_HEADERS:
            number = re.sub(r"[^\d+]", "", re.sub(r"\.0$", "", str(value or "").strip()))
            if re.fullmatch(r"\+?\d{8,15}", number):
                return f"0{number}" if len(number) == 9 and number[0] != "0" else number       # Excel đọc thành số thì mất số 0 đầu
    return ""


def phone_text(number: str) -> str:
    """'0912345678' -> '0912 345 678'."""
    return f"{number[:4]} {number[4:7]} {number[7:]}" if re.fullmatch(r"0\d{9}", number) else number


def _ask_again(item: Mapping[str, Any], now: datetime) -> mechanism.Ask | None:
    """Người đang được đo mà xem phim đã qua bảy ngày: nhân viên gọi thì hỏi thêm một câu, để biết họ còn nhớ không."""
    pair = json.loads(item["before_after"])
    ready = "sau" in pair and LATER not in pair and now - datetime.fromisoformat(item["recall_at"]) >= ASK_AFTER
    return mechanism.ASKS[REMEMBER] if ready else None


def _label(row: Mapping[str, Any]) -> str:
    return row["name"] or row["code"] or f"Dòng {row['row_no']}"


def board(conn: sqlite3.Connection, viewer: Mapping[str, Any] | None, now: datetime | None = None) -> dict[str, Any]:
    """Cả danh sách: ``due`` tới lượt hỏi (cần giúp trước, rồi ai chờ lâu nhất), ``doing`` đang làm, ``done`` việc đã xong mới nhất trước."""
    now = now or storage.now()
    people = [service.person_view(row) for row in conn.execute(f"SELECT * FROM people WHERE first_step != '' AND ok = 1 AND {access.seen(viewer)}")]
    # Bản mới đổi danh sách việc thì có thể có người giữ một việc không còn trên trang của họ: bỏ chọn, để con số và danh sách luôn khớp.
    conn.executemany(f"UPDATE people SET {_NO_STEP} WHERE id = ?", [(item["id"],) for item in people if item["chosen"] is None])
    people = [item for item in people if item["chosen"] is not None]
    for item in people:
        item.update(due=due_at(item), phone=phone(item["extra"]), days=(now - datetime.fromisoformat(item["first_step_at"])).days, remember=_ask_again(item, now))
    people.sort(key=lambda item: (item["asked"] != HELP, item["due"]))
    due = [item for item in people if item["due"] <= now]
    doing = [item for item in people if item["due"] > now]
    done = [{"id": row["id"], "label": _label(row), "what": service.step_name(name), "at": at}
            for row in conn.execute(f"SELECT id, name, code, row_no, done_steps FROM people WHERE done_steps != '{{}}' AND {access.seen(viewer)}")
            for name, at in json.loads(row["done_steps"]).items()]
    done.sort(key=lambda item: item["at"], reverse=True)
    return {"due": due[:SHOWN], "due_total": len(due), "doing": doing[:SHOWN], "doing_total": len(doing), "done": done[:SHOWN], "done_total": len(done)}


def unclear(conn: sqlite3.Connection, viewer: Mapping[str, Any] | None) -> dict[str, Any]:
    """Hỏi lại sau phim, nhiều người chưa rõ điều gì: ``rows`` đếm theo điều cần nói lại, nhiều người nhất đứng trước.

    Một người chỉ được hỏi vài câu hợp với bệnh của họ, nên mỗi dòng có số người được hỏi riêng (``of``). Chỉ đếm người ``viewer`` được mở.
    """
    people, topics = 0, {}
    for row in conn.execute(f"SELECT id, name, code, row_no, recall FROM people WHERE recall != '{{}}' AND ok = 1 AND {access.seen(viewer)} ORDER BY recall_at DESC, id DESC"):
        mine: dict[str, bool] = {}
        for key, clear in json.loads(row["recall"]).items():
            if key in mechanism.ASKS:
                topic = mechanism.ASKS[key].topic
                mine[topic] = mine.get(topic, True) and bool(clear)
        people += bool(mine)
        for topic, clear in mine.items():
            it = topics.setdefault(topic, {"topic": topic, "of": 0, "who": []})
            it["of"] += 1
            if not clear:
                it["who"].append({"id": row["id"], "label": _label(row)})
    rows = sorted((it for it in topics.values() if it["who"]), key=lambda it: (-len(it["who"]), it["of"], it["topic"]))
    return {"people": people, "rows": rows}


def by_chance(gained: int, lost: int) -> float:
    """Phép thử McNemar chính xác, hai phía. Người trả lời giống nhau cả hai lần không nói gì; trong số người đổi câu trả lời, nếu phim không
    giúp gì thì đổi sang đúng hay sang sai ngang nhau. Trả về khả năng gặp một chênh lệch cỡ này, hay lớn hơn, khi phim không giúp gì."""
    changed = gained + lost
    return min(1.0, 2 * sum(math.comb(changed, k) for k in range(min(gained, lost) + 1)) / 2 ** changed)


def helped(conn: sqlite3.Connection, viewer: Mapping[str, Any] | None, on: bool = False) -> dict[str, Any]:
    """Phim có giúp hiểu hơn không: cùng những người đó, cùng câu hỏi đó, trước và sau khi xem. ``on``: đang bật hỏi trước."""
    people, rows = 0, {}
    for row in conn.execute(f"""SELECT before_after FROM people WHERE before_after LIKE '%"sau"%' AND ok = 1 AND {access.seen(viewer)}"""):
        pair = json.loads(row["before_after"])
        both = [key for key in pair["truoc"] if key in pair["sau"] and key in mechanism.ASKS]
        people += bool(both)
        for key in both:
            it, before, after = rows.setdefault(key, {"topic": mechanism.ASKS[key].topic, "of": 0, "before": 0, "after": 0, "gained": 0, "lost": 0, "later": 0, "later_of": 0}), pair["truoc"][key], pair["sau"][key]
            it["of"] += 1
            it["before"] += before
            it["after"] += after
            it["gained"] += after and not before
            it["lost"] += before and not after
            if key in pair.get(LATER, {}):
                it["later_of"] += 1
                it["later"] += pair[LATER][key]
    ordered = sorted(rows.values(), key=lambda it: (-it["of"], it["topic"]))
    if not people:
        return {"people": 0, "rows": [], "say": "Đang đo, chưa ai trả lời đủ hai lần" if on else "Phim có giúp họ hiểu hơn không?",
                "note": f"Bật lên thì trang của bệnh nhân hỏi một, hai câu trước khi xem; hết phim hỏi lại đúng câu đó. Đủ {ENOUGH} người thì có kết luận."}
    main = ordered[0]
    chance = by_chance(main["gained"], main["lost"])
    told = f"{main['gained']} người từ chưa rõ thành rõ, {main['lost']} người ngược lại"
    if main["of"] < ENOUGH:
        say, note = f"Đang đo: {main['of']} trong {ENOUGH} người đã trả lời cả hai lần", f"{told}. Đủ {ENOUGH} người mới kết luận, để không vội mừng."
    else:
        found = "< 0,001" if chance < .001 else f"= {vi_number(chance, 3)}"
        if chance < .05 and main["gained"] > main["lost"]:
            say, sure = f"Xem phim xong, thêm {so(main['gained'] - main['lost'])} trong {so(main['of'])} người nắm rõ", "Nếu phim không giúp gì thì hiếm khi chênh như vậy"
        elif chance < .05:
            say, sure = "Xem phim xong, nhiều người lại hiểu sai", "Cần xem lại phim hoặc câu hỏi"
        else:
            say, sure = "Chưa thấy phim giúp hiểu hơn", "Chênh lệch cỡ này vẫn có thể do tình cờ"
        note = f"{told}. {sure} (McNemar, p {found}). Chưa có nhóm không xem phim để so{'' if main['later_of'] else ', và hỏi ngay sau khi xem nên chưa biết họ nhớ được bao lâu'}."
    return {"people": people, "rows": ordered, "say": say, "note": note}


def remembered(conn: sqlite3.Connection, person_id: int, right: bool) -> None:
    """Bảy ngày sau, qua điện thoại: họ còn trả lời đúng câu :data:`REMEMBER` không. Chỉ hỏi người đã trả lời cả trước và sau khi xem."""
    pair = json.loads(conn.execute("SELECT before_after FROM people WHERE id = ?", (person_id,)).fetchone()[0])
    if "sau" not in pair:
        raise service.ServiceError("Người này chưa trả lời câu hỏi sau khi xem phim.")
    conn.execute("UPDATE people SET before_after = ? WHERE id = ?", (json.dumps({**pair, LATER: {REMEMBER: int(right)}}), person_id))


def answer(conn: sqlite3.Connection, person_id: int, word: str) -> None:
    """Ghi câu trả lời. Làm xong thì việc đó chuyển sang phần đã làm và trang của bệnh nhân mời chọn việc tiếp theo."""
    row = conn.execute("SELECT first_step, done_steps FROM people WHERE id = ?", (person_id,)).fetchone()
    if row is None or not row["first_step"]:
        raise service.ServiceError("Người này chưa chọn việc nào để hỏi.")
    if word not in ANSWERS:
        raise service.ServiceError("Hãy chọn một trong ba câu: Đã làm, Chưa làm, Cần giúp.")
    if word == DONE:
        done = {**json.loads(row["done_steps"]), row["first_step"]: storage.stamp()}
        conn.execute(f"UPDATE people SET done_steps = ?, {_NO_STEP} WHERE id = ?", (json.dumps(done), person_id))
    else:
        conn.execute("UPDATE people SET asked = ?, asked_at = ? WHERE id = ?", (word, storage.stamp(), person_id))


def patient_steps(item: Mapping[str, Any], known: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Các việc trên trang của bệnh nhân: việc đang chọn đứng đầu, việc đã làm xuống cuối. ``known``: hồ sơ từ :func:`service.health`."""
    done = json.loads(item["done_steps"])
    steps = [{"name": name, "state": state, "step": step, "mine": name == item["first_step"], "done": storage.local_text(done.get(name, ""), False)}
             for name, state, step in guidelines.first_steps(known)]
    return sorted(steps, key=lambda step: (not step["mine"], bool(step["done"])))
