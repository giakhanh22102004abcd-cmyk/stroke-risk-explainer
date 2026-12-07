"""Nghiệp vụ của web doanh nghiệp: chấm danh sách, lưu đợt khám, theo dõi mời khám, xuất tệp.

Việc chấm dùng lại đúng module ``batch`` của ứng dụng Streamlit, nên hai giao diện luôn cho cùng con số.
"""

from __future__ import annotations

import io
import json
import math
import sqlite3
from dataclasses import dataclass
from typing import Any

import pandas as pd

from .. import batch
from ..formatting import pct
from ..prediction_engine import BAND_HIGH, BAND_LABELS, BAND_LOW, BAND_MODERATE, PredictionEngine
from ..report import TIME_FRAME_NOTE
from ..schema import FEATURE_NAMES, FEATURES, consistency_issues, fold_text, format_value, parse_profile
from ..ui import content
from . import db as storage

# Trạng thái theo dõi của từng người trong một đợt khám.
STATUS_NEW, STATUS_INVITED, STATUS_EXAMINED, STATUS_DECLINED = "chua_lien_he", "da_moi", "da_kham", "khong_tham_gia"
STATUS_LABELS = {
    STATUS_NEW: "Chưa liên hệ",
    STATUS_INVITED: "Đã mời khám",
    STATUS_EXAMINED: "Đã khám chuyên sâu",
    STATUS_DECLINED: "Không tham gia",
}
PER_PAGE = 50
MAX_API_PROFILES = 1000

# Tên cột thường gặp cho mã và họ tên trong tệp của doanh nghiệp (so khớp không dấu, không phân biệt hoa thường).
_CODE_COLUMNS = {"ma", "ma ho so", "ma nhan vien", "ma nv", "msnv", "id", "code", "employee id", "so ho so", "stt"}
_NAME_COLUMNS = {"ho ten", "ho va ten", "ten", "name", "full name", "ten nhan vien", "nhan vien"}
_RESULT_COLUMNS = {"row", "risk_percent", "band", "flagged", "percentile", "top_increase", "top_decrease",
                   "status", "note", *FEATURE_NAMES}


class ServiceError(ValueError):
    """Lỗi người dùng sửa được (tệp sai, hồ sơ sai...). Nội dung là câu tiếng Việt để hiện ra màn hình."""


def _clean(value: Any) -> Any:
    """Giá trị đưa vào JSON: NaN -> None, số numpy -> số Python."""
    if value is None:
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _text(value: Any) -> str:
    value = _clean(value)
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _pick_column(columns: list[Any], names: set[str]) -> Any | None:
    return next((column for column in columns if fold_text(column) in names), None)


# --- Đợt khám -------------------------------------------------------------------
def import_campaign(database: storage.Database, engine: PredictionEngine, *, user: Any, name: str, exam_date: str,
                    note: str, filename: str, data: bytes) -> int:
    """Đọc tệp, chấm mọi dòng (dòng lỗi được giữ kèm lý do) rồi lưu thành một đợt khám. Trả về mã đợt."""
    name = name.strip()
    if not name:
        raise ServiceError("Hãy đặt tên cho đợt khám, ví dụ \"Khám định kỳ quý 4/2026\".")
    if not data:
        raise ServiceError("Hãy chọn tệp danh sách (.csv hoặc .xlsx).")
    try:
        frame = batch.read_table(data, filename)
        result = batch.score_frame(engine, frame, explain=True)
    except batch.BatchError as error:
        raise ServiceError(str(error)) from error
    return save_campaign(database, engine, result, user=user, name=name, exam_date=exam_date, note=note,
                         source_name=filename)


def save_campaign(database: storage.Database, engine: PredictionEngine, result: batch.BatchResult, *, user: Any,
                  name: str, exam_date: str, note: str, source_name: str) -> int:
    table = result.table
    extras = [column for column in table.columns if column not in _RESULT_COLUMNS]
    code_column = _pick_column(extras, _CODE_COLUMNS)
    name_column = _pick_column(extras, _NAME_COLUMNS)
    meta = engine.metadata
    rows = []
    for record in table.to_dict("records"):
        ok = record["status"] == batch.STATUS_OK
        profile = {feature: _clean(record[feature]) if ok else _text(record[feature]) for feature in FEATURE_NAMES}
        extra = {str(column): _text(record[column]) for column in extras}
        rows.append((
            int(record["row"]),
            _text(record[code_column]) if code_column is not None else "",
            _text(record[name_column]) if name_column is not None else "",
            json.dumps(extra, ensure_ascii=False),
            json.dumps(profile, ensure_ascii=False),
            int(ok),
            _clean(record["risk_percent"]) if ok else None,
            record["band"] if ok else None,
            int(bool(record["flagged"])) if ok else None,
            _clean(record["percentile"]) if ok else None,
            record.get("top_increase", "") or "",
            record.get("top_decrease", "") or "",
            record["note"] or "",
        ))
    with database.connect() as conn:
        cursor = conn.execute(
            "INSERT INTO campaigns (name, exam_date, note, source_name, created_by, created_at, n_total, n_scored,"
            " model_label, trained_on, threshold_screening, threshold_high) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (name, exam_date.strip(), note.strip(), source_name, user["id"] if user is not None else None,
             storage.stamp(), result.n_total, result.n_scored, str(meta.get("model_label", "")),
             str(meta.get("trained_on", "")), engine.thresholds["screening"], engine.thresholds["high"]),
        )
        campaign_id = int(cursor.lastrowid)
        conn.executemany(
            "INSERT INTO people (campaign_id, row_no, code, name, extra, profile, ok, risk, band, flagged, percentile,"
            " top_increase, top_decrease, row_note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(campaign_id, *row) for row in rows],
        )
    return campaign_id


_STATS_SQL = """
SELECT COUNT(*) AS total,
       COALESCE(SUM(ok), 0) AS scored,
       COALESCE(SUM(band = 'high'), 0) AS high,
       COALESCE(SUM(band = 'moderate'), 0) AS moderate,
       COALESCE(SUM(band = 'low'), 0) AS low,
       COALESCE(SUM(flagged = 1), 0) AS flagged,
       COALESCE(SUM(flagged = 1 AND status != 'chua_lien_he'), 0) AS contacted,
       COALESCE(SUM(flagged = 1 AND status = 'da_kham'), 0) AS examined
FROM people WHERE campaign_id = ?
"""


def campaign(conn: sqlite3.Connection, campaign_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT campaigns.*, users.full_name AS creator FROM campaigns"
        " LEFT JOIN users ON users.id = campaigns.created_by WHERE campaigns.id = ?", (campaign_id,),
    ).fetchone()


def stats(conn: sqlite3.Connection, campaign_id: int) -> dict[str, int]:
    return dict(conn.execute(_STATS_SQL, (campaign_id,)).fetchone())


def campaigns_overview(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT campaigns.*, users.full_name AS creator FROM campaigns"
        " LEFT JOIN users ON users.id = campaigns.created_by ORDER BY campaigns.id DESC"
    ).fetchall()
    return [{**dict(row), **stats(conn, row["id"])} for row in rows]


@dataclass(frozen=True)
class PeopleFilter:
    group: str = ""     # "" | "flagged" | high | moderate | low | "errors"
    status: str = ""
    query: str = ""
    page: int = 1

    def where(self, campaign_id: int) -> tuple[str, list[Any]]:
        clauses, params = ["campaign_id = ?"], [campaign_id]
        if self.group == "flagged":
            clauses.append("flagged = 1")
        elif self.group in BAND_LABELS:
            clauses.append("band = ?")
            params.append(self.group)
        elif self.group == "errors":
            clauses.append("ok = 0")
        if self.status in STATUS_LABELS:
            clauses.append("status = ?")
            params.append(self.status)
        if self.query.strip():
            like = f"%{self.query.strip()}%"
            clauses.append("(code LIKE ? OR name LIKE ? OR extra LIKE ?)")
            params += [like, like, like]
        return " AND ".join(clauses), params


def people(conn: sqlite3.Connection, campaign_id: int, chosen: PeopleFilter) -> tuple[list[dict[str, Any]], int]:
    """Một trang danh sách, người nguy cơ cao nhất trước; dòng lỗi ở cuối."""
    where, params = chosen.where(campaign_id)
    total = int(conn.execute(f"SELECT COUNT(*) FROM people WHERE {where}", params).fetchone()[0])
    page = max(1, chosen.page)
    rows = conn.execute(
        f"SELECT * FROM people WHERE {where} ORDER BY ok DESC, risk DESC, row_no LIMIT ? OFFSET ?",
        [*params, PER_PAGE, (page - 1) * PER_PAGE],
    ).fetchall()
    rank = (page - 1) * PER_PAGE
    return [person_view(row, rank + index + 1) for index, row in enumerate(rows)], total


def person_view(row: sqlite3.Row, rank: int | None = None) -> dict[str, Any]:
    """Một dòng người, kèm các giá trị đã định dạng sẵn cho giao diện."""
    profile = json.loads(row["profile"])
    item = dict(row)
    item.update(
        rank=rank,
        profile=profile,
        extra=json.loads(row["extra"]),
        label=row["name"] or row["code"] or f"Dòng {row['row_no']}",
        band_label=BAND_LABELS.get(row["band"], ""),
        status_label=STATUS_LABELS.get(row["status"], row["status"]),
        risk_text=pct(row["risk"] / 100) if row["risk"] is not None else "",
        age_text=_text(profile.get("age")),
        gender_text=format_value("gender", profile["gender"]) if row["ok"] else _text(profile.get("gender")),
        first_increase=(row["top_increase"] or "").split("; ")[0],
    )
    return item


def person(conn: sqlite3.Connection, person_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM people WHERE id = ?", (person_id,)).fetchone()
    return person_view(row) if row is not None else None


def profile_for_model(stored: dict[str, Any]) -> dict[str, Any]:
    """Hồ sơ đã lưu (JSON, BMI trống là null) -> hồ sơ cho mô hình (BMI trống là NaN)."""
    return {name: float("nan") if stored.get(name) is None and name == "bmi" else stored.get(name)
            for name in FEATURE_NAMES}


def set_status(conn: sqlite3.Connection, campaign_id: int, person_ids: list[int], status: str, user: Any,
               note: str | None = None) -> int:
    if status not in STATUS_LABELS:
        raise ServiceError("Trạng thái không hợp lệ.")
    if not person_ids:
        raise ServiceError("Hãy đánh dấu ít nhất một người trong bảng.")
    marks = ",".join("?" * len(person_ids))
    assignments = "status = ?, updated_by = ?, updated_at = ?" + (", follow_note = ?" if note is not None else "")
    values: list[Any] = [status, user["id"], storage.stamp()] + ([note.strip()[:1000]] if note is not None else [])
    cursor = conn.execute(
        f"UPDATE people SET {assignments} WHERE campaign_id = ? AND ok = 1 AND id IN ({marks})",
        [*values, campaign_id, *person_ids],
    )
    return cursor.rowcount


def delete_campaign(conn: sqlite3.Connection, campaign_id: int) -> None:
    conn.execute("DELETE FROM campaigns WHERE id = ?", (campaign_id,))


# --- Xuất tệp -------------------------------------------------------------------------
def export_frame(conn: sqlite3.Connection, campaign_id: int, only_flagged: bool = False) -> pd.DataFrame:
    """Bảng xuất ra Excel/CSV: người nguy cơ cao nhất trước, giữ mọi cột gốc, kèm trạng thái theo dõi."""
    query = "SELECT * FROM people WHERE campaign_id = ?" + (" AND flagged = 1" if only_flagged else "")
    rows = conn.execute(query + " ORDER BY ok DESC, risk DESC, row_no", (campaign_id,)).fetchall()
    records = []
    for rank, row in enumerate(rows, start=1):
        profile, extra = json.loads(row["profile"]), json.loads(row["extra"])
        record: dict[str, Any] = {"Thứ tự ưu tiên": rank if row["ok"] else None, "Dòng trong tệp gốc": row["row_no"]}
        record.update(extra)
        for name in FEATURE_NAMES:
            value = profile.get(name)
            record[FEATURES[name].label] = (format_value(name, profile_for_model(profile)[name])
                                            if row["ok"] else value)
        record.update({
            "Nguy cơ (%)": row["risk"],
            "Nhóm nguy cơ": BAND_LABELS.get(row["band"], "Lỗi"),
            "Vượt ngưỡng sàng lọc": {1: "Có", 0: "Không"}.get(row["flagged"], ""),
            "Yếu tố làm tăng nguy cơ (điểm %)": row["top_increase"],
            "Yếu tố làm giảm nguy cơ (điểm %)": row["top_decrease"],
            "Trạng thái theo dõi": STATUS_LABELS.get(row["status"], row["status"]) if row["ok"] else "",
            "Ghi chú theo dõi": row["follow_note"],
            "Ghi chú của mô hình": row["row_note"],
        })
        records.append(record)
    return pd.DataFrame(records)


def info_rows(conn: sqlite3.Connection, campaign_id: int, engine: PredictionEngine) -> list[tuple[str, str]]:
    """Trang "Ghi chú" đi kèm tệp: đợt khám, mô hình, ngưỡng, độ dao động, lưu ý."""
    row, counts = campaign(conn, campaign_id), stats(conn, campaign_id)
    facts = content.screening_facts(engine.metadata)
    lines = [
        ("Đợt khám", row["name"]),
        ("Ngày khám", row["exam_date"] or "không ghi"),
        ("Tệp gốc", row["source_name"]),
        ("Thời điểm chấm", storage.local_text(row["created_at"])),
        ("Mô hình", f"{row['model_label']}, huấn luyện ngày {row['trained_on']}"),
        ("Tóm tắt", f"Đã chấm {counts['scored']}/{counts['total']} người. Cao {counts['high']}, Cần lưu ý "
                    f"{counts['moderate']}, Thấp {counts['low']}. Vượt ngưỡng sàng lọc: {counts['flagged']} người."),
        ("Nhóm Thấp", f"Nguy cơ dưới {pct(row['threshold_screening'])} (dưới ngưỡng sàng lọc)."),
        ("Nhóm Cần lưu ý", f"Nguy cơ từ {pct(row['threshold_screening'])} đến dưới {pct(row['threshold_high'])}."),
        ("Nhóm Cao", f"Nguy cơ từ {pct(row['threshold_high'])} trở lên."),
    ]
    if facts is not None:
        lines.append(("Độ chính xác đo trên tập kiểm thử",
                      f"Ngưỡng sàng lọc tìm ra {facts.caught}/{facts.strokes} ca đột quỵ (khoảng tin cậy 95%: "
                      f"{content.ci_text(facts.recall_ci)}); khoảng {pct(1 / facts.flagged_per_stroke, 0)} người "
                      f"vượt ngưỡng thật sự bị đột quỵ (khoảng tin cậy 95%: {content.ci_text(facts.precision_ci)})."))
    lines += [("Khung thời gian", TIME_FRAME_NOTE), ("Lưu ý", batch.DISCLAIMER)]
    return lines


def export_bytes(conn: sqlite3.Connection, campaign_id: int, engine: PredictionEngine, fmt: str,
                 only_flagged: bool = False) -> bytes:
    frame = export_frame(conn, campaign_id, only_flagged)
    if fmt == "csv":
        return frame.to_csv(index=False).encode("utf-8-sig")
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    info = pd.DataFrame(info_rows(conn, campaign_id, engine), columns=["Mục", "Nội dung"])
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        sheet_name = "Danh sách mời khám" if only_flagged else "Kết quả"
        frame.to_excel(writer, sheet_name=sheet_name, index=False)
        info.to_excel(writer, sheet_name="Ghi chú", index=False)
        sheet = writer.sheets[sheet_name]
        sheet.freeze_panes = "A2"
        if len(frame):
            sheet.auto_filter.ref = sheet.dimensions
        for index, column in enumerate(frame.columns, start=1):
            longest = max([len(str(column))] + [len(str(value)) for value in frame[column].head(200)])
            sheet.column_dimensions[get_column_letter(index)].width = min(max(longest + 2, 8), 60)
        notes = writer.sheets["Ghi chú"]
        notes.column_dimensions["A"].width = 34
        notes.column_dimensions["B"].width = 110
        for cells in notes.iter_rows(min_row=2):
            cells[0].font = Font(bold=True)
            cells[1].alignment = Alignment(wrap_text=True, vertical="top")
    return buffer.getvalue()


# --- Chấm lẻ (trang "Chấm một người" và API) ---------------------------------------------
def score_profiles(engine: PredictionEngine, items: list[dict[str, Any]], explain: bool = True) -> list[dict[str, Any]]:
    """Chấm danh sách hồ sơ dạng JSON. Hồ sơ sai trả về lỗi riêng, không làm hỏng các hồ sơ khác."""
    if not items:
        raise ServiceError("Danh sách hồ sơ trống.")
    if len(items) > MAX_API_PROFILES:
        raise ServiceError(f"Tối đa {MAX_API_PROFILES} hồ sơ mỗi lần gọi; hãy chia nhỏ danh sách.")
    frame = pd.DataFrame([{name: item.get(name) for name in FEATURE_NAMES} for item in items])
    result = batch.score_frame(engine, frame, explain=explain)
    output = []
    for item, record in zip(items, result.table.to_dict("records")):
        ok = record["status"] == batch.STATUS_OK
        entry: dict[str, Any] = {"id": item.get("id"), "ok": ok, "note": record["note"]}
        if ok:
            entry.update(
                risk_percent=_clean(record["risk_percent"]),
                band=record["band"],
                band_label=BAND_LABELS[record["band"]],
                flagged=bool(record["flagged"]),
                higher_than_percent=_clean(record["percentile"]),
            )
            if explain:
                entry.update(top_increase=record["top_increase"], top_decrease=record["top_decrease"])
        output.append(entry)
    return output


def parse_form_profile(form: dict[str, Any]) -> dict[str, Any]:
    """Hồ sơ từ biểu mẫu "Chấm một người"; đường huyết nhận cả mmol/L."""
    raw = {name: form.get(name, "") for name in FEATURE_NAMES}
    if form.get("glucose_unit") == "mmol":
        try:
            raw["avg_glucose_level"] = round(float(str(raw["avg_glucose_level"]).replace(",", ".")) * 18, 1)
        except ValueError:
            pass
    try:
        profile = parse_profile(raw)
    except ValueError as error:
        raise ServiceError(str(error)) from error
    issues = consistency_issues(profile)
    if issues:
        raise ServiceError(" ".join(issues))
    return profile


def band_summary(counts: dict[str, int]) -> list[tuple[str, str, int]]:
    """(khoá nhóm, nhãn, số người) theo thứ tự Cao → Cần lưu ý → Thấp."""
    return [(band, BAND_LABELS[band], counts[band]) for band in (BAND_HIGH, BAND_MODERATE, BAND_LOW)]


def showcase(engine: PredictionEngine, rows: int = 300, shown: int = 10) -> dict[str, Any]:
    """Số liệu cho khung ứng dụng trên trang giới thiệu: chấm thật ``rows`` hồ sơ mẫu của quần thể tham chiếu.

    Không dùng dữ liệu của doanh nghiệp nào: trang giới thiệu không cần đăng nhập.
    """
    result = batch.score_frame(engine, batch.demo_frame(engine, rows), explain=True)
    table = result.table[result.table["status"] == batch.STATUS_OK]
    table = table.sort_values(["risk_percent", "row"], ascending=[False, True])
    counts = {band: int((table["band"] == band).sum()) for band in BAND_LABELS}
    items = []
    for rank, record in enumerate(table.head(shown).to_dict("records"), start=1):
        factors = [part for part in str(record.get("top_increase") or "").split("; ") if part]
        items.append({
            "rank": rank,
            "code": f"NV{int(record['row']):04d}",
            "label": f"Nhân viên thử {int(record['row']):03d}",
            "initials": f"{int(record['row']) % 100:02d}",
            "age": int(record["age"]),
            "gender": format_value("gender", record["gender"]),
            "risk_text": pct(record["risk_percent"] / 100),
            "band": record["band"],
            "band_label": BAND_LABELS[record["band"]],
            "percentile": _clean(record["percentile"]),
            "factors": factors,
            "main": ", ".join(part.split(" (")[0] for part in factors[:2]),
        })
    risks = table["risk_percent"].astype(float)
    top = max(1, math.ceil(float(risks.max())))
    histogram = [int(((risks >= low) & ((risks < low + 1) | (low + 1 == top))).sum()) for low in range(top)]
    return {"read": int(result.n_total), "total": int(len(table)), "counts": counts,
            "flagged": int(table["flagged"].sum()), "items": items, "histogram": histogram, "top": top}


def demo_upload(engine: PredictionEngine, rows: int = 50) -> tuple[str, bytes]:
    """Tệp thử: 50 hồ sơ có sẵn của quần thể tham chiếu, kèm cột mã nhân viên và họ tên giả định."""
    frame = batch.demo_frame(engine, rows).rename(columns={batch.ID_TEMPLATE_COLUMN: "Mã nhân viên"})
    frame.insert(1, "Họ tên", [f"Nhân viên thử {index:02d}" for index in range(1, len(frame) + 1)])
    return "danh-sach-thu-50-nguoi.csv", frame.to_csv(index=False).encode("utf-8-sig")

