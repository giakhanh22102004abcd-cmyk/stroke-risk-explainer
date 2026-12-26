"""Bảng bắt đầu ở đâu trong tệp.

Danh sách của phòng nhân sự hiếm khi bắt đầu ở dòng 1. Trên đầu có tên công ty, tên danh sách, ngày khám; đầu bảng có khi hai
tầng ("Huyết áp" rồi "Tâm thu", "Tâm trương" ở dưới), có khi thêm một dòng đánh số cột; giữa bảng có dòng tên phòng ban; cuối bảng
là chữ ký. Mô-đun này tìm đúng dòng tiêu đề, ghép hai tầng thành một tên cột, và chỉ ra những dòng không phải một người.

Nó không biết tên cột nào dùng để chấm: ``kind`` (do ``batch`` đưa vào) nói một tên cột là tuổi, giới tính, hay cột khác đã biết.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from .schema import fold_text

SEARCH = 25                      # tiêu đề nằm sâu hơn mức này thì coi như không có
AGE, GENDER, KNOWN = "age", "gender", "known"
_SECTION = re.compile(r"[IVX]{1,5}[.)]?|[A-Z][.)]?")     # số La Mã hay một chữ cái; số thường là số thứ tự của một người
_CODE = re.compile(r"[(\[]?(?:[A-Za-z]|\d{1,2})[)\]]?")
# Chữ mở đầu của các dòng ở cuối bảng, đã bỏ dấu.
_CLOSING = re.compile(r"(nguoi (lap|tong hop|kiem|duyet)|lap bang|ky ten|\(?ky|(pho )?(tong )?giam doc|truong (phong|khoa|ban)|ke toan|dai dien|xac nhan"
                      r"|bac si|noi nhan|ngay \d|tong( cong| so)?\b|cong\b|.{0,40}ngay .{1,6} thang)")


@dataclass(frozen=True)
class Layout:
    """``top``: dòng tiêu đề; ``data``: dòng đầu tiên của người đầu tiên (đếm từ 0); ``names``: tên cột đã ghép;
    ``pair``: vị trí hai cột Nam, Nữ khi giới tính được ghi bằng cách chọn cột."""

    top: int
    data: int
    names: tuple[str, ...]
    pair: tuple[int, int] | None = None


def text(cell: Any) -> str:
    """Chữ trong một ô; ô trống hay NaN là chuỗi rỗng."""
    return "" if cell is None or cell != cell else " ".join(str(cell).split())


def _pair(names: Sequence[str]) -> tuple[int, int] | None:
    """Hai cột liền nhau tên Nam và Nữ. So cả dấu: "Năm" bỏ dấu cũng thành "nam"."""
    low = [name.casefold() for name in names]
    return next(((at, at + 1) for at in range(len(low) - 1) if low[at] == "nam" and low[at + 1] in ("nữ", "nu")), None)


def _second_tier(head: Sequence[str], sub: Sequence[str]) -> bool:
    """Dòng dưới là tầng hai của tiêu đề: chỉ có chữ ở những cột mà ô trên để trống hoặc mở đầu một nhóm nhiều cột."""
    filled = [at for at, cell in enumerate(sub) if cell]
    open_to = [at for at, cell in enumerate(head) if not cell or (at + 1 < len(head) and not head[at + 1])]
    return (len(filled) >= 2 and sum(map(bool, head)) >= 2 and set(filled) <= set(open_to) and any(not head[at] for at in filled)
            and not any(re.search(r"\d", sub[at]) for at in filled))


def _merge(head: Sequence[str], sub: Sequence[str], kind: Callable[[str], str | None]) -> list[str]:
    names, group = [], ""
    for above, below in zip(head, sub):
        group = above or group
        names.append(above if not below else below if kind(below) or not group else f"{group} {below}")
    return names


def _numbering(row: Sequence[str]) -> bool:
    """Dòng đánh số cột ngay dưới tiêu đề: 1 2 3 4, (1) (2) (3), hay A B 1 2 3."""
    cells = [cell for cell in row if cell]
    numbers = [int(cell.strip("()[]")) for cell in cells if cell.strip("()[]").isdigit()]
    return (len(cells) >= 3 and all(_CODE.fullmatch(cell) for cell in cells) and len(numbers) >= 2
            and numbers == list(range(numbers[0], numbers[0] + len(numbers))))


def find(rows: Sequence[Sequence[Any]], kind: Callable[[str], str | None]) -> Layout | None:
    """Tìm dòng tiêu đề đầu tiên có cả tuổi (hoặc năm sinh, ngày sinh) và giới tính; không thấy thì ``None``."""
    grid = [[text(cell) for cell in row] for row in rows[:SEARCH + 3]]
    width = max(map(len, grid), default=0)
    grid = [row + [""] * (width - len(row)) for row in grid]

    def complete(names: Sequence[str], groups: Sequence[str] = ()) -> tuple[bool, tuple[int, int] | None]:
        kinds, pair = {kind(name) for name in (*names, *groups) if name}, _pair(names)
        return AGE in kinds and (GENDER in kinds or pair is not None), None if GENDER in {kind(name) for name in names if name} else pair

    for top, head in enumerate(grid[:SEARCH]):
        below = grid[top + 1] if top + 1 < len(grid) else []
        names, depth, groups = list(head), 1, ()
        if below and _second_tier(head, below) and not complete(below)[0]:
            pair = _pair(below)
            names, depth, groups = _merge(head, below, kind), 2, tuple(head)
            if pair is not None:                                      # "Năm sinh" ở trên, "Nam" và "Nữ" ở dưới
                names[pair[0]], names[pair[1]] = below[pair[0]], below[pair[1]]
        found, pair = complete(names, groups)
        if found:
            above = grid[top - 1] if top and depth == 1 and sum(map(bool, grid[top - 1])) >= 2 else []
            names = [name or cell for name, cell in zip(names, above)] if above else names       # "TT" nằm ở tầng trên, ô gộp xuống
            if pair is not None and depth == 2 and kind(head[pair[0]]) == AGE:
                names[pair[0]], names[pair[1]] = f"{head[pair[0]]} Nam", f"{head[pair[0]]} Nữ"
            data = top + depth
            return Layout(top, data + (data < len(grid) and _numbering(grid[data])), tuple(names), pair)
    return None


def not_a_person(row: Sequence[Any], age: bool, gender: bool, after_gap: bool) -> str:
    """Dòng tên phòng ban ("I  KHỐI VĂN PHÒNG"), dòng tổng cộng, chữ ký: trả về chữ để báo lại. Người thì trả về chuỗi rỗng.

    Dòng nào có tuổi hoặc giới tính thì luôn được giữ, kể cả khi thiếu cái còn lại: thà báo lỗi một dòng còn hơn bỏ sót một người.
    """
    cells = [cell for cell in map(text, row) if cell]
    if age or gender or not cells:
        return ""
    heading = len(cells) == 1 or len(cells) == 2 and _SECTION.fullmatch(cells[0]) is not None
    if heading or _CLOSING.match(fold_text(cells[0])) or (after_gap and len(cells) <= 3):
        return " ".join(cells if heading else cells[:1])[:40]
    return ""
