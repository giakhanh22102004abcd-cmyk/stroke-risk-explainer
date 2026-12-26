"""Một danh sách khám đúng như phòng nhân sự vẫn gửi: để tải về thử, để vẽ hình cho README, và để kiểm thử.

Tệp có quốc hiệu ở trên, tiêu đề hai tầng, năm sinh viết vào cột Nam hay cột Nữ, dòng tên phân xưởng, bệnh viết tắt chung một ô, và chữ ký ở
dưới. Tên người và tên công ty đều đặt ra. Phần trả lời trong hình lấy từ chính ứng dụng, không gõ tay.
"""

from __future__ import annotations

import io
import tempfile
from html import escape
from pathlib import Path
from typing import Any

from .. import config, history
from ..prediction_engine import POPULATION_EMPLOYED, PredictionEngine
from . import db as storage
from . import service

SLOTS = 4
FIGURE = config.FIGURES_DIR / "25_real_list.svg"
TOLD = "Tiền sử bệnh"
WIDTHS = (44, 190, 62, 62, 58, 64, 96, 232)     # bề rộng cột, tính theo điểm ảnh của hình
MERGED = ("A4:H4", "C5:D5", "A5:A6", "B5:B6", "E5:E6", "F5:F6", "G5:G6", "H5:H6")
HEAD, NUMBERS = (5, 6), 7                       # hai dòng tiêu đề, và dòng (1) (2) (3) ngay dưới
_ = None
ROWS: tuple[tuple[Any, ...], ...] = (
    ("CÔNG TY CỔ PHẦN VÍ DỤ", _, _, _, "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM"),
    ("Phòng Nhân sự", _, _, _, "Độc lập - Tự do - Hạnh phúc"),
    (),
    ("DANH SÁCH KHÁM SỨC KHỎE ĐỊNH KỲ NĂM 2026",),
    ("TT", "Họ và tên", "Năm sinh", _, "Cao", "Nặng", "Huyết áp", TOLD),
    (_, _, "Nam", "Nữ"),
    tuple(f"({at})" for at in range(1, 9)),
    ("I", "PHÂN XƯỞNG CẮT"),
    (1, "Nguyễn Thị Lan", _, 1975, 158, 60, "152/95", "THA 5 năm, ĐTĐ type 2"),
    (2, "Trần Văn Bình", 1968, _, 170, 72, "128/78", "TBMMN cũ 2019"),
    (3, "Phạm Thị Hoa", _, 1980, 155, 52, "118/72", "Không"),
    (4, "Lê Văn Tám", 1990, _, 172, 74, "126/82", "Theo dõi THA"),
    ("II", "PHÂN XƯỞNG MAY"),
    (5, "Đỗ Thị Mai", _, 1972, 160, 58, "124/80", "Bố THA; rung nhĩ"),
    (6, "Hoàng Văn Phúc", 1969, _, 166, 74, "138/86", "NMCT 2021"),
    (7, "Vũ Văn Nam", 1985, _, 168, 66, "120/80", "Không"),
    (_, "Người lập danh sách", _, _, _, _, "Giám đốc"),
    (_, "(Ký, ghi rõ họ tên)", _, _, _, _, "(Ký tên, đóng dấu)"),
)


def is_person(row: tuple[Any, ...]) -> bool:
    return len(row) == len(WIDTHS) and isinstance(row[0], int)


def workbook_bytes() -> bytes:
    """Tệp Excel của danh sách trên, có gộp ô và kẻ khung như tệp thật."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, Side
    from openpyxl.utils import get_column_letter

    book = Workbook()
    sheet = book.active
    sheet.title = "Danh sách"
    for row in ROWS:
        sheet.append(row)
    line, last = Side(style="thin"), max(number for number, row in enumerate(ROWS, start=1) if is_person(row))
    for number, cells in enumerate(sheet.iter_rows(min_row=1, max_row=len(ROWS), max_col=len(WIDTHS)), start=1):
        for cell in cells:
            if HEAD[0] <= number <= last:
                cell.border = Border(left=line, right=line, top=line, bottom=line)
            if number in (1, 4, *HEAD) or len(ROWS[number - 1]) == 2:
                cell.font = Font(bold=True)
            if number in (4, *HEAD, NUMBERS) or is_person(ROWS[number - 1]) and cell.column not in (2, len(WIDTHS)):
                cell.alignment = Alignment(horizontal="center", vertical="center")
    for area in MERGED:
        sheet.merge_cells(area)
    for at, width in enumerate(WIDTHS, start=1):
        sheet.column_dimensions[get_column_letter(at)].width = width / 8
    data = io.BytesIO()
    book.save(data)
    return data.getvalue()


def answer(engine: PredictionEngine) -> list[dict[str, Any]]:
    """Danh sách mời của ứng dụng cho tệp này, theo đúng thứ tự trên trang đợt khám."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        database = storage.Database(Path(folder) / "hinh.db")
        user = database.user(database.create_user("hinh", "Vẽ hình", storage.ROLE_ADMIN, "chỉ để vẽ hình 2026", must_change=False))
        campaign = service.import_campaign(database, engine.for_population(POPULATION_EMPLOYED), user=user, name="Hình", exam_date="", note="",
                                           filename="danh-sach.xlsx", data=workbook_bytes(), slots=SLOTS, consent=True)
        with database.connect() as conn:
            return service.people(conn, campaign, service.PeopleFilter())[0]


def reason(item: dict[str, Any]) -> str:
    """Một dòng dưới tên: vì sao được mời, hoặc vì sao cần xem lại."""
    if "chưa coi là" in item["row_note"]:
        return "Chưa chắc, nhờ bác sĩ xem lại"
    return item["ahead"] or item["short_reasons"] or "Tệp không ghi bệnh nào"


def draw(engine: PredictionEngine, path: Path | str = FIGURE) -> Path:
    """Bên trái là tệp, bên phải là câu trả lời. Dòng mờ là dòng phần mềm tự bỏ qua; chữ cam là bệnh nó đọc ra, chữ vàng là chỗ chưa chắc."""
    ink, faint, mute, card, hot, amber, deep = "#0b3b42", "#8b9fa1", "#5f777a", "#ffffff", "#c2410c", "#a16207", "#06525c"
    left, top, step, edge = 30, 78, 33, 32
    starts = [left + edge + sum(WIDTHS[:at]) for at in range(len(WIDTHS) + 1)]
    bottom = top + step * (len(ROWS) + 1)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1290 {bottom + 30}" font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif" font-size="17">',
           "<title>Bên trái: tệp Excel của phòng nhân sự, có quốc hiệu, tiêu đề hai tầng, dòng phân xưởng, bệnh viết tắt và chữ ký. Bên phải: danh sách mời của phần mềm từ chính tệp ấy.</title>",
           f'<rect width="1290" height="{bottom + 30}" fill="{deep}"/>']

    def say(x: float, y: float, words: Any, **how: Any) -> None:
        out.append(f'<text x="{x:g}" y="{y:g}"' + "".join(f' {key.replace("_", "-")}="{value}"' for key, value in how.items()) + f">{words}</text>")

    say(left, 51, "Tệp phòng nhân sự gửi", fill=card, font_size=25, font_weight=600)
    say(starts[-1], 51, 'Mờ: tự bỏ qua<tspan dx="20" fill="#ffb394">Cam: bệnh đọc ra</tspan><tspan dx="20" fill="#ffe08a">Vàng: chưa chắc</tspan>',
        fill="#a9c6c9", text_anchor="end")
    out.append(f'<rect x="{left}" y="{top}" width="{starts[-1] - left}" height="{bottom - top}" rx="9" fill="{card}"/>')
    out.append(f'<rect x="{starts[0]}" y="{top + step * HEAD[0]}" width="{sum(WIDTHS)}" height="{step * 2}" fill="#dcecec"/>')
    last = max(number for number, row in enumerate(ROWS, start=1) if is_person(row))
    lines = "".join(f"M{left} {top + step * number}H{starts[-1]}" for number in range(1, len(ROWS) + 1)) + f"M{starts[0]} {top}V{bottom}"
    lines += "".join(f"M{x} {top + step * NUMBERS}V{top + step * (last + 1)}" for x in starts[1:-1])
    out.append(f'<path d="{lines}" stroke="#e3ebea" fill="none"/>')
    for at, width in enumerate(WIDTHS):
        say(starts[at] + width / 2, top + 22, "ABCDEFGH"[at], text_anchor="middle", fill=faint, font_size=14)
    for number, row in enumerate(ROWS, start=1):
        y, person, head = top + step * number + 22, is_person(row), number in HEAD
        say(left + edge / 2, y, number, text_anchor="middle", fill=faint, font_size=14)
        for at, cell in enumerate(row):
            if cell is None:
                continue
            words, colour = escape(str(cell)), ink if person or head else faint
            if person and at == len(WIDTHS) - 1:
                for state, part, _column in history.read({TOLD: str(cell)}, [TOLD]).values():
                    words = words.replace(escape(part), f'<tspan fill="{hot if state == history.YES else amber}" font-weight="700">{escape(part)}</tspan>')
            if number == 4:
                say((starts[0] + starts[-1]) / 2, y, words, text_anchor="middle", fill=colour, font_weight=600)
            elif head or number == NUMBERS or person and at not in (1, len(WIDTHS) - 1):
                wide = 2 if cell == "Năm sinh" else 1
                say((starts[at] + starts[at + wide]) / 2, y, words, text_anchor="middle", fill=colour, **({"font_weight": 600} if head else {}))
            else:
                say(starts[at] + 9, y, words, fill=colour)

    x, y, width = starts[-1] + 30, top, 1290 - left - starts[-1] - 30
    say(x, 51, f"Có {SLOTS} suất, mời ai trước", fill=card, font_size=25, font_weight=600)
    out.append(f'<rect x="{x}" y="{y}" width="{width}" height="{bottom - top}" rx="9" fill="{card}"/>')
    y += 8
    for at, item in enumerate(answer(engine)):
        asked = at < SLOTS
        if at == SLOTS:
            out.append(f'<path d="M{x} {y + 4}h{width}" stroke="{hot}" stroke-width="3"/>')
            say(x + 20, y + 36, f"Hết {SLOTS} suất. Bên dưới chưa được mời.", fill=hot, font_weight=600)
            y += 46
        say(x + 20, y + 35, at + 1, fill=mute)
        say(x + 46, y + 35, escape(item["label"]), fill=ink if asked else mute, font_size=20, font_weight=600)
        say(x + 46, y + 61, escape(reason(item)), fill="#3f5e62" if asked else mute, font_size=16)
        chip = "Mời trước" if item["ahead"] else f"{item['band_label']} {item['risk_text']}"
        if asked:
            out.append(f'<rect x="{x + width - 128}" y="{y + 13}" width="112" height="31" rx="15.5" fill="{deep if item["ahead"] else "#fde1d8"}"/>')
        say(x + width - 72, y + 34, chip, text_anchor="middle", font_size=16, font_weight=600, fill=card if item["ahead"] else "#9a2b12" if asked else mute)
        y += 82 if asked else 73
    out.append("</svg>")
    path = Path(path)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return path
