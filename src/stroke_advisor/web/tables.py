"""Bảng trên điện thoại.

Màn hình hẹp không đủ chỗ cho bảng bốn cột trở lên: người đọc phải kéo ngang và mất tên cột. Mỗi ô ở đây mang theo tên cột
của nó, để CSS xếp mỗi dòng thành một thẻ đứng riêng mà vẫn đọc được. Bảng hẹp giữ nguyên là bảng.
"""

from __future__ import annotations

import re

from markupsafe import Markup

COLUMNS = 4                # ít hơn thì vừa màn hình 360 px, trừ bảng toàn chữ (table--text)
_TABLE = re.compile(r'<table class="table((?: table--(?:goal|short|log|text))*)"([^>]*)>(.*?)</table>', re.S)
_HEAD = re.compile(r"<th\b[^>]*>(.*?)</th>", re.S)
_ROW = re.compile(r"<tr\b.*?</tr>", re.S)
_TAG = re.compile(r"<[^>]+>")


def _name(cell: str) -> str:
    """Tên cột bằng chữ trơn. Tên chỉ dành cho trình đọc màn hình thì thẻ cũng không in ra."""
    return "" if 'class="sr-only"' in cell else " ".join(_TAG.sub(" ", cell).split()).replace('"', "&#34;")


def label_cells(html: str) -> Markup:
    """Ghi tên cột vào từng ô của những bảng đủ rộng để phải thành thẻ trên điện thoại."""
    def table(found: re.Match) -> str:
        head, mark, body = found[3].partition("</thead>")
        names = [_name(cell) for cell in _HEAD.findall(head)]
        if not mark or not found[1] and len(names) < COLUMNS:
            return found[0]

        def row(line: re.Match) -> str:
            if "colspan" in line[0]:
                return line[0]
            order = iter(names)

            def cell(_: re.Match) -> str:
                name = next(order, "")
                return f'<td data-label="{name}"' if name else "<td"

            return re.sub(r"<td\b", cell, line[0])

        return f'<table class="table table--cards{found[1]}"{found[2]}>{head}{mark}{_ROW.sub(row, body)}</table>'

    return Markup(_TABLE.sub(table, str(html)))
