"""Bác sĩ duyệt chữ và hình cho bệnh nhân: đọc lại kết quả mà phiếu duyệt chép ra (hàm ``report`` của review.js), và đưa câu bác sĩ sửa lên trang.

Câu gốc nằm trong mã và không đổi. Câu đã sửa chỉ thay vào lúc gửi trang đi (:func:`amend`), nên bỏ lần duyệt thì trang trở về như cũ. Lần duyệt
chỉ tính cho đúng những câu bác sĩ đã đọc: bản sau đổi một chữ thì :func:`content_id` đổi theo, và tên bác sĩ thôi hiện cho tới khi có người đọc lại."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Iterable, Mapping
from functools import lru_cache
from typing import Any

from . import guidelines, home_pressure, mechanism

HEAD = "PHIẾU DUYỆT NỘI DUNG Y KHOA"
NEW, KEPT = "moi", "giu"                    # một câu bác sĩ muốn sửa đã xử lý xong: dùng câu mới, hay bác sĩ đồng ý giữ câu cũ
# Dấu có nghĩa riêng trong HTML và JSON: câu mới được thay thẳng vào trang nên không nhận các dấu này.
_BARRED = re.compile(r"[<>&{}\\]")


class NotAResult(ValueError):
    """Đoạn chữ dán vào không phải kết quả của phiếu duyệt, hoặc bị thiếu. Lời báo viết cho người dán."""


@lru_cache(maxsize=1)
def content_id() -> str:
    """Tám ký tự đại diện cho mọi câu trên phiếu duyệt: đổi một chữ là đổi mã."""
    words = [mechanism.stories_data(), {name: [step.do, step.careful, step.source] for name, step in guidelines.FIRST_STEPS.items()},
             home_pressure.WORDS, [sign[:2] for sign in mechanism.SIGNS], mechanism.WAITING, mechanism.WORST]
    return hashlib.sha256(json.dumps(words, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:8]


@lru_cache(maxsize=1)
def sentences() -> tuple[str, ...]:
    """Những câu thay được ngay trong ứng dụng, câu dài trước. Câu có chỗ điền số, như "Trung bình {mean}", thì phải sửa trong mã."""
    beats = [beat for story in (*mechanism.STORIES.values(), mechanism.TOGETHER, *mechanism.EXTRAS.values()) for beat in story.beats]
    found = [line for beat in beats for line in (beat.say, beat.then, beat.note, *((beat.proof.say, beat.proof.exact) if beat.proof else ()))]
    found += [line for ask in mechanism.ASKS.values() for line in (ask.ask, ask.why)]
    found += [line for step in guidelines.FIRST_STEPS.values() for line in (step.do, step.careful)]
    found += [line for _, line in mechanism.WAITING] + list(home_pressure.WORDS.values())
    return tuple(sorted({line for line in found if line and "{" not in line}, key=lambda line: (-len(line), line)))


def _after(label: str, text: str) -> str:
    found = re.search(rf"^{label}: *(.+)$", text, re.MULTILINE)
    return found[1].strip() if found else ""


def read(text: str) -> dict[str, Any]:
    """Kết quả bác sĩ gửi lại, từ đoạn chữ mà nút "Chép kết quả" chép ra. Báo :class:`NotAResult` khi thiếu phần nào."""
    text = "\n".join(re.sub(r"[^\S\n]+", " ", line).strip() for line in unicodedata.normalize("NFC", text).splitlines())
    if HEAD not in text:
        raise NotAResult(f"Không thấy dòng “{HEAD}”. Hãy chép cả tin nhắn của bác sĩ rồi dán lại.")
    text = text[text.rindex(HEAD):]                                                           # dán hai lần thì tính lần cuối
    counts = re.search(r"Đúng: (\d+) câu\. Cần sửa: (\d+) câu\. Chưa xem: (\d+) câu", text)
    urgent = re.search(r"Riêng (\d+) câu mà sai thì nguy hiểm: đã xem (\d+) câu", text)
    content = _after("Mã nội dung", text)
    if not (counts and urgent and content):
        raise NotAResult("Kết quả bị thiếu, hoặc từ phiếu của bản cũ. Nhờ bác sĩ mở phiếu, bấm Chép kết quả rồi gửi lại.")
    good, wrong, left = (int(number) for number in counts.groups())
    body, _, tail = text.partition("\nCẦN SỬA\n")
    fixes = []
    if tail:
        tail = re.split(r"^(?:Ý KIẾN CHUNG|CHƯA XEM)$", tail, maxsplit=1, flags=re.MULTILINE)[0]
        for item in re.split(r"^(?=\d+\. .+: [\"“])", tail, flags=re.MULTILINE):
            found = re.match(r"\d+\. (.+?): [\"“](.+?)[\"”]\nNên sửa: *(.*)", item, re.DOTALL)
            if found:
                note = found[3].strip()
                fixes.append({"where": found[1], "said": found[2], "note": "" if note == "(chưa ghi)" else note, "done": "", "swaps": {}})
    if len(fixes) != wrong:
        raise NotAResult(f"Phiếu ghi {wrong} câu cần sửa nhưng chỉ thấy {len(fixes)}. Tin nhắn dài hay bị cắt đôi: hãy dán đủ các phần.")
    general = re.search(r"^Ý KIẾN CHUNG\n(.+?)(?=\n+CHƯA XEM$|\Z)", text, re.MULTILINE | re.DOTALL)
    who = _after("Người duyệt", text)
    return {"content": content, "version": (re.search(r"bản ([\d.]+\d)", body) or ["", ""])[1], "name": "" if who.startswith("(") else who,
            "field": _after("Chuyên khoa, nơi làm việc", text), "day": _after("Ngày", text), "named": _after("Cho ghi tên trên trang của bệnh nhân", text) == "có",
            "good": good, "left": left, "urgent": int(urgent[1]), "urgent_read": int(urgent[2]), "general": general[1].strip() if general else "", "fixes": fixes}


def swaps(results: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """Câu gốc và câu đang dùng thay nó, theo thứ tự các lần duyệt: lần sau đè lần trước. Câu gốc đã không còn trong bản này thì bỏ qua."""
    known, found = set(sentences()), {}
    for result in results:
        for fix in result["fixes"]:
            if fix["done"] == NEW:
                found.update({old: new for old, new in fix["swaps"].items() if old in known})
    return dict(sorted(found.items(), key=lambda item: -len(item[0])))


def amend(page: str, changes: Mapping[str, str]) -> str:
    """Thay câu gốc bằng câu bác sĩ đã sửa, ở mọi chỗ trong trang."""
    for old, new in changes.items():
        page = page.replace(old, new)
    return page


def parts(said: str, changes: Mapping[str, str] | None = None) -> list[tuple[str, str]]:
    """Một câu trên phiếu gồm câu chính, câu phụ và con số: tách ra từng câu thay được, thành (câu gốc, câu đang dùng). Rỗng là phải sửa trong mã."""
    changes, found, rest = changes or {}, [], said
    for old in sentences():
        now = changes.get(old, old)
        at = rest.find(now)
        if at >= 0 and (at == 0 or rest[at - 1] in " (") and (at + len(now) == len(rest) or rest[at + len(now)] in " ).;"):
            found.append((at, old, now))
            rest = rest[:at] + "\0" * len(now) + rest[at + len(now):]
    return [(old, now) for _, old, now in sorted(found)]


def room(old: str) -> int:
    """Câu mới dài tối đa bao nhiêu ký tự: khung phim trên điện thoại chỉ vừa chừng ấy."""
    return max(90, round(len(old) * 1.25))


def tidy(new: str, old: str) -> str:
    """Câu mới sẵn sàng để thay vào trang. Báo ``ValueError`` khi trống, quá dài, hay có dấu không dùng được."""
    new = re.sub(r"\s+", " ", unicodedata.normalize("NFC", new)).strip()
    new = re.sub(r'"([^"]*)"', r"“\1”", new).replace('"', "”").replace("'", "’")
    if not new:
        raise ValueError("Câu mới đang trống.")
    if _BARRED.search(new):
        raise ValueError("Câu mới không dùng được các dấu < > & { } \\. Hãy viết thành chữ.")
    if old.endswith(".") and new[-1] not in ".!?":
        new += "."
    if len(new) > room(old):
        raise ValueError(f"Câu mới dài {len(new)} ký tự, khung phim chỉ vừa {room(old)}. Hãy viết ngắn lại.")
    return new


def pending(result: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [fix for fix in result["fixes"] if not fix["done"]]


def standing(result: Mapping[str, Any]) -> str:
    """Lần duyệt này còn thiếu gì thì mới tính: ``khac-ban`` là đọc bản khác, ``chua-du`` là chưa xem hết các câu nguy hiểm, ``con-sua`` là còn câu phải sửa,
    rỗng là đủ."""
    if result["content"] != content_id():
        return "khac-ban"
    if result["urgent_read"] < result["urgent"]:
        return "chua-du"
    return "con-sua" if pending(result) else ""


def approval(results: Iterable[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """Lần duyệt mới nhất còn hiệu lực với bản đang chạy."""
    return next((result for result in reversed(list(results)) if not standing(result)), None)


def said_by(result: Mapping[str, Any] | None) -> str:
    """Một câu trên trang của bệnh nhân: ai đã duyệt. Rỗng khi chưa ai duyệt, hoặc bác sĩ không muốn ghi tên. Mới đọc phiếu ngắn thì chỉ nói đúng chừng ấy."""
    if not result or not (result["named"] and result["name"]):
        return ""
    about = ", ".join(part for part in (result["field"], result["day"]) if part)
    what = "Những câu quan trọng nhất trên trang này" if result["left"] else "Chữ và hình của trang này"
    return f"{what} đã được {result['name']}{f' ({about})' if about else ''} đọc duyệt."


def suggest(fix: Mapping[str, Any], at: int, now: str) -> str:
    """Chữ điền sẵn trong ô câu mới: lời bác sĩ viết nếu đó đủ dài để là cả câu, không thì câu đang dùng để sửa tiếp."""
    alone = len(fix["parts"]) == 1
    return fix["note"] if alone and len(fix["note"]) > .5 * len(now) else now


def carry(result: dict[str, Any], earlier: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Bác sĩ gửi lại phiếu: câu nào đã xử lý ở lần trước, cùng câu cũ và cùng lời sửa, thì khỏi làm lại."""
    settled = {(fix["said"], fix["note"]): fix for past in earlier for fix in past["fixes"] if fix["done"]}
    for fix in result["fixes"]:
        if known := settled.get((fix["said"], fix["note"])):
            fix.update(done=known["done"], swaps=dict(known["swaps"]))
    return result
