"""Nghiệp vụ của web doanh nghiệp: chấm danh sách, lưu đợt khám, theo dõi mời khám, xuất tệp.

Việc chấm dùng đúng module ``batch`` (cùng module với dòng lệnh), nên mọi giao diện luôn cho cùng con số.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import re
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import pandas as pd

from .. import batch, ceiling, content, goal, guidelines, local_check, mechanism, mortality
from ..formatting import pct, signed_pp, so, vi_number
from ..prediction_engine import (
    BAND_HIGH,
    BAND_LABELS,
    BAND_LOW,
    BAND_MODERATE,
    POPULATION_ALL,
    PredictionEngine,
    RiskAssessment,
)
from ..report import PLAIN_NOTES
from ..schema import (
    ENVIRONMENT_FEATURES,
    FEATURE_NAMES,
    FEATURES,
    GROUP_ENVIRONMENT,
    GROUPS,
    ProfileError,
    consistency_issues,
    features_in_group,
    fold_text,
    format_value,
    is_blank,
    parse_profile,
    parse_value,
)
from ..support import is_rare
from . import access
from . import db as storage

# Trạng thái theo dõi của từng người trong một đợt khám.
STATUS_NEW, STATUS_INVITED, STATUS_EXAMINED, STATUS_DECLINED = "chua_lien_he", "da_moi", "da_kham", "khong_tham_gia"
STATUS_LABELS = {
    STATUS_NEW: "Chưa liên hệ",
    STATUS_INVITED: "Đã mời khám",
    STATUS_EXAMINED: "Đã khám chuyên sâu",
    STATUS_DECLINED: "Không tham gia",
}
# Kết quả khám chuyên sâu, ghi ở mức nhóm (không ghi chẩn đoán chi tiết) để công ty tự đối chiếu với thứ tự mời khám.
OUTCOME_NORMAL, OUTCOME_RISK, OUTCOME_DISEASE = "binh_thuong", "yeu_to_nguy_co", "benh_tim_mach"
OUTCOME_LABELS = {
    OUTCOME_NORMAL: "Không phát hiện vấn đề",
    OUTCOME_RISK: "Có yếu tố nguy cơ cần điều trị hoặc theo dõi",
    OUTCOME_DISEASE: "Phát hiện bệnh tim mạch hoặc mạch máu não",
}
PER_PAGE = 50
MAX_API_PROFILES = 1000

# Hai trường duy nhất bắt buộc ở trang "Chấm một người" và API; mọi trường khác theo quy ước bỏ trống của lược đồ.
REQUIRED_FIELDS = ("age", "gender")

# Con số nghĩa là gì và học từ đâu: dùng chung cho mọi trang, tệp xuất và API.
SCORE_MEANING = (
    "Con số là xác suất ước tính rằng một người có hồ sơ như vậy đã từng được chẩn đoán đột quỵ. Nó giúp xếp thứ "
    "tự ưu tiên mời khám; nó không phải chẩn đoán và không thay cho đánh giá của bác sĩ."
)
DATA_ORIGIN = (
    "Phần mềm học từ khảo sát sức khỏe người trưởng thành ở các vùng đô thị Hoa Kỳ (CDC BRFSS, ghép với số đo "
    "không khí của EPA) và chưa được kiểm định trên dữ liệu người Việt Nam."
)

# Tên cột thường gặp cho mã và họ tên trong tệp của doanh nghiệp (so khớp không dấu, không phân biệt hoa thường).
_CODE_COLUMNS = {"ma", "ma ho so", "ma nhan vien", "ma nv", "msnv", "id", "code", "employee id", "so ho so", "stt"}
_NAME_COLUMNS = {"ho ten", "ho va ten", "ten", "name", "full name", "ten nhan vien", "nhan vien"}
_RESULT_COLUMNS = {"row", "risk_percent", "band", "flagged", "percentile", "top_increase", "top_decrease",
                   "status", "note", "prior_stroke", guidelines.AFIB, "in_plan", *FEATURE_NAMES}


class ServiceError(ValueError):
    """Lỗi người dùng sửa được (tệp sai, hồ sơ sai...). Nội dung là câu tiếng Việt để hiện ra màn hình."""


class DuplicateUpload(ServiceError):
    """Tệp giống hệt tệp của một đợt khám đã có; ``campaign_id`` là đợt đó."""

    def __init__(self, message: str, campaign_id: int) -> None:
        super().__init__(message)
        self.campaign_id = campaign_id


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
    """Cột đầu tiên khớp; "stt" chỉ dùng làm mã khi tệp không có cột mã nào khác."""
    matches = [column for column in columns if fold_text(column) in names]
    return next((column for column in matches if fold_text(column) != "stt"), matches[0] if matches else None)


# --- Môi trường khai chung cho cả đợt khám ----------------------------------------------
def parse_environment(form: Mapping[str, Any]) -> dict[str, float]:
    """Số đo môi trường của địa bàn, khai một lần cho cả đợt. Ô để trống thì bỏ qua (không bắt buộc ô nào).

    Giá trị không phải số hoặc ngoài khoảng cho phép của lược đồ: ``ServiceError``.
    """
    values: dict[str, float] = {}
    for name in ENVIRONMENT_FEATURES:
        raw = form.get(name)
        if is_blank(raw):
            continue
        try:
            values[name] = float(parse_value(name, raw))
        except ProfileError as error:
            raise ServiceError(str(error)) from error
    return values


def stored_environment(row: Any) -> dict[str, float]:
    """Môi trường đã lưu cùng đợt khám ({} nếu đợt không khai, hoặc được lập trước khi có cột này)."""
    try:
        values = json.loads(row["environment"] or "{}")
    except (KeyError, IndexError, TypeError, ValueError):
        return {}
    if not isinstance(values, dict):
        return {}
    return {name: float(values[name]) for name in ENVIRONMENT_FEATURES
            if isinstance(values.get(name), (int, float)) and not isinstance(values.get(name), bool)}


def stored_notices(row: Any) -> list[str]:
    """Ghi chú ở mức tệp mà bước chấm đã ghi lại cho đợt khám (cột thiếu được coi là "Không", số đo ngoài khoảng...)."""
    try:
        notices = json.loads(row["notices"] or "[]")
    except (KeyError, IndexError, TypeError, ValueError):
        return []
    return [str(item) for item in notices] if isinstance(notices, list) else []


def environment_items(values: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Môi trường của đợt -> các dòng để hiện lên trang: nhãn, giá trị kèm đơn vị, khoảng phần mềm đã học.

    ``context``: biến bối cảnh (ozone, nhiệt độ), không bao giờ là lý do hay việc cần làm.
    ``outside``: giá trị nằm ngoài khoảng phần mềm đã học, kết quả kém tin cậy hơn.
    """
    items = []
    for name in ENVIRONMENT_FEATURES:
        value = values.get(name)
        if value is None:
            continue
        feature = FEATURES[name]
        items.append({
            "name": name, "label": feature.label, "value": float(value), "value_text": format_value(name, float(value)),
            "range_text": f"{vi_number(feature.train_min, feature.decimals)}–{vi_number(feature.train_max, feature.decimals)} "
                          f"{feature.unit}",
            "context": name in guidelines.PROXY_FEATURES,
            "outside": not feature.train_min <= float(value) <= feature.train_max,
        })
    return items


def environment_text(values: Mapping[str, Any]) -> str:
    """Một dòng chữ cho tệp xuất và nhật ký: 'Bụi mịn PM2.5 25,0 µg/m³; Khí NO2 20,0 ppb'."""
    return "; ".join(f"{item['label']} {item['value_text']}" for item in environment_items(values))


# --- Đợt khám -------------------------------------------------------------------
def file_digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _score_upload(engine: PredictionEngine, filename: str, data: bytes,
                  environment: Mapping[str, Any] | None = None) -> batch.BatchResult:
    """Đọc và chấm một tệp. Dòng thiếu BMI vẫn được chấm (kèm ghi chú của ``batch``); ``environment`` là số đo
    khai chung cho cả đợt, dùng cho những dòng không có số riêng."""
    if not data:
        raise ServiceError("Hãy chọn tệp danh sách (.csv hoặc .xlsx).")
    try:
        frame = batch.read_table(data, filename)
        return batch.score_frame(engine, frame, explain=True, require_bmi=False,
                                 environment=dict(environment) if environment else None)
    except batch.BatchError as error:
        raise ServiceError(str(error)) from error


def _same_file(conn: sqlite3.Connection, digest: str, viewer: Any, other_than: int = 0) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT id, name, COALESCE(NULLIF(replaced_at, ''), created_at) AS uploaded_at FROM campaigns"
        f" WHERE source_sha256 = ? AND id != ? AND {access.seen(viewer, 'id')} ORDER BY id LIMIT 1",
        (digest, other_than),
    ).fetchone()


class DuplicatePerson(ServiceError):
    """Mã vừa ghi đang là của một bệnh nhân nhập tay khác; ``person_id`` là người đó."""

    def __init__(self, message: str, person_id: int) -> None:
        super().__init__(message)
        self.person_id = person_id


def _duplicate(row: sqlite3.Row) -> DuplicateUpload:
    return DuplicateUpload(
        f"Tệp này đã được tải lên ở đợt khám \"{row['name']}\" ({storage.local_text(row['uploaded_at'], False)}), "
        "nên không tạo thêm đợt trùng. Nếu đã sửa tệp, hãy lưu lại rồi tải tệp đã sửa.",
        int(row["id"]),
    )


def import_campaign(database: storage.Database, engine: PredictionEngine, *, user: Any, name: str, exam_date: str,
                    note: str, filename: str, data: bytes, allow_same_file: bool = False,
                    environment: Mapping[str, Any] | None = None, slots: int | None = None, consent: bool = False,
                    keep: int | None = access.KEEP_DEFAULT, only_me: bool = False) -> int:
    """Đọc tệp, chấm mọi dòng (dòng lỗi được giữ kèm lý do) rồi lưu thành một đợt khám. Trả về mã đợt.

    ``engine`` mang bộ ngưỡng của đợt (``engine.for_population(...)``); đợt ghi lại quần thể đó để mọi trang của
    đợt, kể cả lần thay tệp, dùng cùng bộ ngưỡng.
    ``environment``: số đo môi trường khai chung cho cả đợt (xem :func:`parse_environment`), lưu cùng đợt khám.
    ``slots``: số suất khám chuyên sâu (xem :func:`parse_slots`); ``None`` là mời mọi người vượt ngưỡng.
    ``consent``: người tải tệp xác nhận mọi người trong danh sách đã đồng ý (xem ``privacy``).
    ``keep``, ``only_me``: giữ hồ sơ mấy tháng, và chỉ người tải tệp cùng quản trị mở được đợt (xem ``access``).
    Một tệp giống hệt tệp của đợt đã có bị từ chối (trừ khi ``allow_same_file``, dùng cho dữ liệu thử).
    """
    name = name.strip()
    if not name:
        raise ServiceError("Hãy đặt tên cho đợt khám, ví dụ \"Khám định kỳ quý 4/2026\".")
    if not data:
        raise ServiceError("Hãy chọn tệp danh sách (.csv hoặc .xlsx).")
    digest = file_digest(data)
    if not allow_same_file:
        with database.connect() as conn:
            existing = _same_file(conn, digest, user)
        if existing is not None:
            raise _duplicate(existing)
    result = _score_upload(engine, filename, data, environment)
    return save_campaign(database, engine, result, user=user, name=name, exam_date=exam_date, note=note,
                         source_name=filename, source_sha256=digest, environment=environment, slots=slots, consent=consent, keep=keep, only_me=only_me)


def _people_rows(result: batch.BatchResult) -> list[tuple[Any, ...]]:
    """Mỗi dòng của tệp -> giá trị cho bảng people (chưa có mã đợt)."""
    table = result.table
    extras = [column for column in table.columns if column not in _RESULT_COLUMNS]
    code_column = _pick_column(extras, _CODE_COLUMNS)
    name_column = _pick_column(extras, _NAME_COLUMNS)
    rows = []
    for record in table.to_dict("records"):
        ok = record["status"] == batch.STATUS_OK
        profile = {feature: _clean(record.get(feature)) if ok else _text(record.get(feature))
                   for feature in FEATURE_NAMES}
        extra = {str(column): _text(record[column]) for column in extras}
        systolic, diastolic = batch.measured_bp(extra)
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
            systolic,
            diastolic,
            int(ok and record.get("prior_stroke") is True),
            int(ok and record.get(guidelines.AFIB) is True),
        ))
    return rows


_PERSON_COLUMNS = ("code", "name", "extra", "profile", "ok", "risk", "band", "flagged", "percentile", "top_increase", "top_decrease",
                   "row_note", "sbp", "dbp", "prior_stroke", guidelines.AFIB)      # đúng thứ tự của _people_rows, sau số dòng
_INSERT_PEOPLE = (f"INSERT INTO people (campaign_id, row_no, {', '.join(_PERSON_COLUMNS)})"
                  f" VALUES ({', '.join('?' * (len(_PERSON_COLUMNS) + 2))})")


def _environment_json(environment: Mapping[str, Any] | None) -> str | None:
    return json.dumps(dict(environment), ensure_ascii=False) if environment else None


def _notices_json(result: batch.BatchResult) -> str:
    return json.dumps([str(item) for item in result.notices], ensure_ascii=False)


def save_campaign(database: storage.Database, engine: PredictionEngine, result: batch.BatchResult, *, user: Any,
                  name: str, exam_date: str, note: str, source_name: str, source_sha256: str = "",
                  environment: Mapping[str, Any] | None = None, slots: int | None = None, consent: bool = False,
                  keep: int | None = access.KEEP_DEFAULT, only_me: bool = False) -> int:
    rows = _people_rows(result)
    meta = engine.metadata
    with database.connect() as conn:
        cursor = conn.execute(
            "INSERT INTO campaigns (name, exam_date, note, source_name, source_sha256, created_by, created_at, n_total,"
            " n_scored, model_label, trained_on, threshold_screening, threshold_high, environment, notices, population,"
            " slots, consent_at, keep_months) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (name, exam_date.strip(), note.strip(), source_name, source_sha256,
             user["id"] if user is not None else None, storage.stamp(), result.n_total, result.n_scored,
             str(meta.get("model_label", "")), str(meta.get("trained_on", "")),
             engine.thresholds["screening"], engine.thresholds["high"],
             _environment_json(environment), _notices_json(result), engine.population, slots, storage.stamp() if consent else "", keep),
        )
        campaign_id = int(cursor.lastrowid)
        if only_me and user is not None:
            access.restrict(conn, campaign_id, [user["id"]])
        conn.executemany(_INSERT_PEOPLE, [(campaign_id, *row) for row in rows])
        refresh_plan(conn, campaign_id)
    return campaign_id


def is_single(row: Any) -> bool:
    """Đợt khám chung của các bệnh nhân nhập tay, không đến từ một tệp."""
    return row["source_name"] == SINGLES_SOURCE


def replace_blocked_reason(conn: sqlite3.Connection, campaign_id: int) -> str:
    """Vì sao đợt này không thay tệp được; rỗng là thay được."""
    row = campaign(conn, campaign_id)
    if row is not None and is_single(row):
        return "Danh sách này gồm bệnh nhân nhập từng người, không có tệp để thay. Muốn sửa ai thì mở trang của người đó."
    followed = conn.execute("SELECT COUNT(*) FROM people WHERE campaign_id = ? AND (status != ? OR follow_note != '' OR first_step != '' OR done_steps != '{}' "
                            "OR EXISTS (SELECT 1 FROM readings WHERE person_id = people.id))",
                            (campaign_id, STATUS_NEW)).fetchone()[0]
    if not followed:
        return ""
    return (f"Đợt này đã ghi nhận theo dõi cho {so(followed)} người, nên không thay tệp được (thay tệp sẽ xoá các "
            "ghi nhận đó). Hãy tạo một đợt khám mới với tệp đã sửa.")


def replace_file(database: storage.Database, engine: PredictionEngine, campaign_id: int, *, user: Any, filename: str,
                 data: bytes, environment: Mapping[str, Any] | None = None) -> dict[str, int]:
    """Chấm lại một đợt khám bằng tệp đã sửa, khi chưa ai được ghi nhận theo dõi. Giữ tên, ngày, ghi chú của đợt.

    ``environment``: ``None`` giữ số đo môi trường đang lưu của đợt; một dict (kể cả rỗng) thay cho số đang lưu.
    """
    if not data:
        raise ServiceError("Hãy chọn tệp đã sửa (.csv hoặc .xlsx).")
    digest = file_digest(data)
    with database.connect() as conn:
        current = conn.execute("SELECT source_sha256, environment, population FROM campaigns WHERE id = ?",
                               (campaign_id,)).fetchone()
        if environment is None:
            environment = stored_environment(current) if current is not None else {}
        unchanged = current is not None and environment == stored_environment(current)
        if current is not None and current["source_sha256"] == digest and unchanged:
            raise ServiceError("Tệp này giống hệt tệp đang dùng cho đợt khám, chưa có gì thay đổi. "
                               "Hãy sửa các dòng lỗi, lưu tệp rồi tải lại.")
        existing = _same_file(conn, digest, user, other_than=campaign_id)
    if existing is not None:
        raise _duplicate(existing)
    if current is not None:                   # chấm lại bằng đúng bộ ngưỡng của đợt
        engine = engine.for_population(current["population"])
    result = _score_upload(engine, filename, data, environment)
    rows = _people_rows(result)
    meta = engine.metadata
    with database.connect() as conn:
        # Giữ khoá ghi từ lúc kiểm tra "đã ai được theo dõi chưa" đến lúc thay xong: một trạng thái hay phiếu khám
        # được lưu xen vào giữa hai bước sẽ không bị xoá mất.
        conn.execute("BEGIN IMMEDIATE")
        before = stats(conn, campaign_id)
        reason = replace_blocked_reason(conn, campaign_id)
        if reason:
            raise ServiceError(reason)
        conn.execute("DELETE FROM people WHERE campaign_id = ?", (campaign_id,))
        conn.executemany(_INSERT_PEOPLE, [(campaign_id, *row) for row in rows])
        conn.execute(
            "UPDATE campaigns SET source_name = ?, source_sha256 = ?, replaced_at = ?, n_total = ?, n_scored = ?,"
            " model_label = ?, trained_on = ?, threshold_screening = ?, threshold_high = ?, environment = ?,"
            " notices = ? WHERE id = ?",
            (filename, digest, storage.stamp(), result.n_total, result.n_scored, str(meta.get("model_label", "")),
             str(meta.get("trained_on", "")), engine.thresholds["screening"], engine.thresholds["high"],
             _environment_json(environment), _notices_json(result), campaign_id),
        )
        refresh_plan(conn, campaign_id)
    return {"errors_before": before["total"] - before["scored"], "errors_after": result.n_errors,
            "total": result.n_total, "scored": result.n_scored}


# --- Số suất khám: ai được mời -------------------------------------------------------------------
# Câu hỏi của cả phần mềm là "suất khám có hạn thì mời ai trước". Diện mời khám (people.in_plan) là câu trả lời đang
# lưu của một đợt, và là thứ duy nhất mà tiến độ, danh sách của bác sĩ và tệp mời khám dựa vào:
#   * có số suất: đúng chừng ấy người đứng đầu danh sách; ai không tham gia thì suất của họ sang người kế tiếp;
#   * chưa có số suất: mọi người vượt ngưỡng sàng lọc.
# Hai nhóm luôn được mời trước, không xét theo con số: người đã từng đột quỵ, rồi người có rung nhĩ (mô hình không biết bệnh này).
MAX_SLOTS = 1_000_000
AFTER_CUT = 3             # số người hiện thêm ngay dưới vạch "hết suất"
# ``aged``: điểm có tính thêm tuổi, chỉ có ở đợt mà nhân viên bấm "Xếp lại, tính thêm tuổi"; các đợt khác xếp theo con số.
_PLACE = "COALESCE(aged, risk)"
_PRIORITY = f"prior_stroke DESC, atrial_fibrillation DESC, {_PLACE} DESC, row_no"
AHEAD = {"prior_stroke": "Đã từng đột quỵ", guidelines.AFIB: guidelines.AFIB_LABEL}
_AHEAD = f"({' OR '.join(f'{name} = 1' for name in AHEAD)})"
_SLOTS_FORMAT = re.compile(r"[0-9]+|[0-9]{1,3}(\.[0-9]{3})+")       # "1200" hoặc "1.200", không nhận "1.5"


def parse_slots(value: Any) -> int | None:
    """Ô "Số suất khám": để trống là mời theo ngưỡng sàng lọc."""
    text = str(value if value is not None else "").replace(" ", "")
    if not text:
        return None
    if _SLOTS_FORMAT.fullmatch(text):
        slots = int(text.replace(".", ""))
        if 1 <= slots <= MAX_SLOTS:
            return slots
    raise ServiceError("Số suất khám phải là một số nguyên từ 1 trở lên. Để trống nếu muốn mời mọi người vượt ngưỡng.")


def refresh_plan(conn: sqlite3.Connection, campaign_id: int) -> None:
    """Tính lại ai trong diện mời khám. Gọi sau mỗi thay đổi về danh sách, số suất hay trạng thái."""
    row = conn.execute("SELECT slots, by_age FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
    if row is None:
        return
    if row["by_age"]:
        _count_age_in(conn, campaign_id)
    if row["slots"] is None:
        conn.execute(f"UPDATE people SET in_plan = CASE WHEN ok = 1 THEN (flagged = 1 OR {_AHEAD}) END"
                     " WHERE campaign_id = ?", (campaign_id,))
        return
    conn.execute(
        "UPDATE people SET in_plan = CASE WHEN ok = 1 THEN id IN (SELECT id FROM people WHERE campaign_id = ?"
        f" AND ok = 1 AND status != ? ORDER BY {_PRIORITY} LIMIT ?) END WHERE campaign_id = ?",
        (campaign_id, STATUS_DECLINED, row["slots"], campaign_id))


def rank_of(conn: sqlite3.Connection, campaign_id: int, person_id: int) -> int | None:
    """Người này đứng thứ mấy trong đợt khám của họ, theo đúng thứ tự của bảng; None với dòng không chấm được."""
    row = conn.execute(f"SELECT place FROM (SELECT id, ROW_NUMBER() OVER (ORDER BY {_PRIORITY}) AS place FROM people"
                       " WHERE campaign_id = ? AND ok = 1) WHERE id = ?", (campaign_id, person_id)).fetchone()
    return int(row["place"]) if row is not None else None


def set_slots(conn: sqlite3.Connection, campaign_id: int, slots: int | None) -> None:
    conn.execute("UPDATE campaigns SET slots = ? WHERE id = ?", (slots, campaign_id))
    refresh_plan(conn, campaign_id)


def age_step(engine: Any) -> dict[str, float] | None:
    """Bước tuổi học ở ``ceiling.mixed_ages``; ``None`` khi máy đang chạy một mô hình khác, hoặc phép thử không qua luật đã hẹn: lúc đó không có nút xếp lại."""
    try:
        evidence = ceiling.stored()
    except (OSError, ValueError):
        return None
    tried = evidence.get("mixed")
    return dict(tried["step"]) if tried and evidence["model"] == goal.fingerprint(engine) and ceiling.worth_a_button(tried) else None


def _count_age_in(conn: sqlite3.Connection, campaign_id: int) -> None:
    """Tính điểm có thêm tuổi cho ai của đợt chưa có (người mới, hồ sơ vừa sửa). Chỉ để xếp: con số (``risk``, tính bằng phần trăm) và nhóm của từng người giữ nguyên."""
    rows = conn.execute("SELECT id, json_extract(profile, '$.age') AS age, risk FROM people WHERE campaign_id = ? AND ok = 1 AND aged IS NULL", (campaign_id,)).fetchall()
    if rows:
        scores = ceiling.with_age([row["age"] for row in rows], [min(max(row["risk"] / 100, 1e-6), 1 - 1e-6) for row in rows], ceiling.stored()["mixed"]["step"])
        conn.executemany("UPDATE people SET aged = ? WHERE id = ?", [(float(score), row["id"]) for score, row in zip(scores, rows)])


def set_by_age(conn: sqlite3.Connection, campaign_id: int, on: bool) -> None:
    """Bật hoặc tắt "xếp có tính thêm tuổi" cho một đợt khám lẫn nhiều lứa tuổi."""
    conn.execute("UPDATE campaigns SET by_age = ? WHERE id = ?", (int(on), campaign_id))
    conn.execute("UPDATE people SET aged = NULL WHERE campaign_id = ?", (campaign_id,))
    refresh_plan(conn, campaign_id)


def mark_invited(conn: sqlite3.Connection, campaign_id: int, user: Any) -> int:
    """Ghi "Đã mời khám" cho mọi người trong diện mời mà chưa ai liên hệ; trả về số người vừa ghi."""
    return conn.execute(
        "UPDATE people SET status = ?, updated_by = ?, updated_at = ?"
        " WHERE campaign_id = ? AND in_plan = 1 AND status = ?",
        (STATUS_INVITED, user["id"], storage.stamp(), campaign_id, STATUS_NEW)).rowcount


def last_planned(conn: sqlite3.Connection, campaign_id: int) -> int | None:
    """Mã của người cuối cùng còn trong diện mời: vạch "hết suất" trong bảng nằm ngay dưới người này."""
    row = conn.execute("SELECT id FROM people WHERE campaign_id = ? AND in_plan = 1 ORDER BY "
                       f"prior_stroke, atrial_fibrillation, {_PLACE}, row_no DESC LIMIT 1", (campaign_id,)).fetchone()
    return int(row["id"]) if row is not None else None


def own_outcome(conn: sqlite3.Connection, campaign_id: int) -> local_check.Outcome:
    """Phần mềm tự chấm mình trên đúng danh sách này: làm như không biết ai từng đột quỵ thì con số gặp được mấy người trong số họ."""
    rows = conn.execute("SELECT profile, risk, prior_stroke FROM people WHERE campaign_id = ? AND ok = 1", (campaign_id,)).fetchall()
    if not any(row["prior_stroke"] for row in rows):
        return local_check.pool([])
    profiles = pd.DataFrame([json.loads(row["profile"]) for row in rows])
    return local_check.measure([row["prior_stroke"] for row in rows], local_check.rankings(profiles, [row["risk"] for row in rows]))


def own_outcomes(conn: sqlite3.Connection, known: dict[tuple[Any, ...], local_check.Outcome], viewer: Any) -> local_check.Outcome:
    """Gộp mọi danh sách tải lên có ghi ai từng đột quỵ mà ``viewer`` được mở, mới nhất trước. Danh sách cũ của cùng nhóm người thì bỏ, bệnh nhân nhập
    tay thì không tính vì họ không phải một danh sách. ``known`` giữ kết quả đã tính của từng tệp."""
    counted: list[set[str]] = []
    parts = []
    for row in conn.execute("SELECT id, created_at, replaced_at FROM campaigns WHERE source_name != ? AND EXISTS (SELECT 1 FROM people"
                            f" WHERE campaign_id = campaigns.id AND ok = 1 AND prior_stroke = 1) AND {access.seen(viewer, 'id')} ORDER BY id DESC", (SINGLES_SOURCE,)).fetchall():
        codes = {found[0] for found in conn.execute("SELECT code FROM people WHERE campaign_id = ? AND code != ''", (row["id"],))}
        if local_check.seen_before(codes, counted):
            continue
        counted.append(codes)
        key = tuple(row)
        if key not in known:
            known[key] = own_outcome(conn, row["id"])
        parts.append(known[key])
    return local_check.pool(parts)


def ahead_words(counts: Mapping[str, int]) -> str:
    """"đã từng đột quỵ", "có rung nhĩ" hoặc cả hai: ai trong đợt này được mời trước, không xét theo con số. Rỗng khi không có ai."""
    return " hoặc ".join(words for key, words in (("prior", "đã từng đột quỵ"), ("afib", "có rung nhĩ")) if counts[key])


def planner(row: Any, counts: Mapping[str, int], evidence: Mapping[str, Any] | None) -> dict[str, Any]:
    """Khung "số suất khám" của trang đợt khám: đang mời bao nhiêu người, và mức mời đó đáng giá tới đâu.

    ``reach``: khi thử lại, mời chừng ấy phần danh sách thì mỗi cách xếp gặp bao nhiêu phần số người từng đột quỵ. Rỗng
    khi chưa có bằng chứng đo trên đúng mô hình đang chạy (``goal.load`` trả về ``None``): khung vẫn dùng được, chỉ là
    không nói thay bằng chứng. Người được mời trước (:data:`_AHEAD`) không tính vào phép so này.
    """
    planned, scored, known = counts["planned"], counts["scored"], counts["ahead_planned"]
    pool = scored - counts["ahead"]
    share = max(0, planned - known) / pool if pool > 0 else 0.0
    view: dict[str, Any] = {
        "slots": row["slots"], "planned": planned, "scored": scored, "known": known, "ahead": ahead_words(counts), "pool": pool,
        "left_out": counts["left_out"], "declined": counts["declined"], "share": share, "share_text": pct(share, 0),
        "waiting": planned - counts["contacted"], "reach": [], "curve": "", "basis": "", "verdict": "",
    }
    if row["by_age"]:          # thứ tự đã khác, nên không dùng số đo của cách xếp thường
        found = ceiling.stored()
        tried = found["mixed"]["stroke"]
        view.update(basis=f"{so(found['groups'][mortality.EVERYONE]['people'])} người Hoa Kỳ đủ mọi lứa tuổi từ 20, theo dõi tới 20 năm", reach=[{"key": key, "label": label, "share": tried["found"][ranking] / tried["cases"], "text": pct(tried["found"][ranking] / tried["cases"], 0)}
                           for key, ranking, label in (("model", ceiling.NUMBER_AGE, "Tính thêm tuổi"), ("plain", goal.MODEL, "Cách xếp thường"), ("age", goal.AGE_ONLY, "Chỉ xếp theo tuổi"))])
    elif evidence and pool > 0:
        population = row["population"] if row["population"] in evidence["populations"] else goal.EVERYONE
        block = evidence["populations"][population]
        reached = goal.expected(evidence, population, share)
        view.update(
            reach=[{"key": key, "label": label, "share": reached[key], "text": pct(reached[key], 0)}
                   for key, label in goal.RANKING_LABELS.items()],
            curve=json.dumps({key: [round(found / block["strokes"], 4) for found in block["curve"][key]]
                              for key in goal.RANKING_LABELS}, separators=(",", ":")),
            basis=(f"{vi_number(block['n'], 0)} "
                   + ("người đang đi làm" if population == goal.EMPLOYED else "người trưởng thành")
                   + f" ở Hoa Kỳ năm {evidence['test_year']}"),
            verdict=goal.verdict(reached),
        )
    return view


# Số yếu tố cần xử lý theo khuyến cáo, tính ngay trong SQL. Mỗi điều kiện ứng với một mục của
# ``guidelines.personal_action_items`` (cùng mốc: BMI từ 25); bộ kiểm thử so hai cách đếm. Bụi mịn vượt chuẩn là
# việc của cả địa bàn (``guidelines.AREA_ACTIONS``): không tính vào đây, nếu không cả đợt khám ở một thành phố ô
# nhiễm sẽ cùng rơi vào nhóm "Nên tư vấn" và nhóm này hết ý nghĩa.
def _field(name: str) -> str:
    return f"json_extract(profile, '$.{name}')"


_ACTION_TERMS = (
    "prior_stroke = 1",
    "atrial_fibrillation = 1",
    f"{_field('hypertension')} = 1",
    f"{_field('heart_attack')} = 1",
    f"{_field('coronary_disease')} = 1 AND COALESCE({_field('heart_attack')}, 0) != 1",
    f"{_field('diabetes')} IN ('yes', 'prediabetes')",
    f"{_field('high_cholesterol')} = 'yes'",
    f"{_field('kidney_disease')} = 1",
    f"{_field('copd')} = 1",
    f"{_field('depression')} = 1",
    f"{_field('smoking_status')} = 'smokes'",
    f"{_field('heavy_drinking')} = 'yes'",
    f"{_field('physical_activity')} = 'no'",
    f"{_field('bmi')} >= 25",
)
_ACTIONS_SQL = "(" + " + ".join(f"COALESCE({term}, 0)" for term in _ACTION_TERMS) + ")"
ADVISE_SQL = f"ok = 1 AND flagged = 0 AND {_ACTIONS_SQL} >= 2"
# Số đo huyết áp từ 140/90 nhưng tệp ghi "không tăng huyết áp": cần đo lại, có thể chưa được chẩn đoán.
BP_UNRECORDED_SQL = (f"ok = 1 AND (sbp >= {batch.BP_HIGH[0]} OR dbp >= {batch.BP_HIGH[1]})"
                     " AND json_extract(profile, '$.hypertension') = 0")

_STATS_SQL = """
SELECT COUNT(*) AS total,
       COALESCE(SUM(ok), 0) AS scored,
       COALESCE(SUM(band = 'high'), 0) AS high,
       COALESCE(SUM(band = 'moderate'), 0) AS moderate,
       COALESCE(SUM(band = 'low'), 0) AS low,
       COALESCE(SUM(flagged = 1), 0) AS flagged,
       COALESCE(SUM(in_plan = 1), 0) AS planned,
       COALESCE(SUM(in_plan = 1 AND status != 'chua_lien_he'), 0) AS contacted,
       COALESCE(SUM(in_plan = 1 AND status = 'da_kham'), 0) AS examined,
       COALESCE(SUM(in_plan = 0 AND flagged = 1 AND status != 'khong_tham_gia'), 0) AS left_out,
       COALESCE(SUM(ok = 1 AND status = 'khong_tham_gia'), 0) AS declined,
       COALESCE(SUM(prior_stroke = 1), 0) AS prior,
       COALESCE(SUM(atrial_fibrillation = 1), 0) AS afib,
       COALESCE(SUM(__AHEAD__), 0) AS ahead,
       COALESCE(SUM(in_plan = 1 AND __AHEAD__), 0) AS ahead_planned,
       COALESCE(SUM(__ADVISE__), 0) AS advise,
       COALESCE(SUM(__BP__), 0) AS bp_unrecorded
FROM people WHERE campaign_id = ?
""".replace("__ADVISE__", ADVISE_SQL).replace("__BP__", BP_UNRECORDED_SQL).replace("__AHEAD__", _AHEAD)


def campaign(conn: sqlite3.Connection, campaign_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT campaigns.*, users.full_name AS creator FROM campaigns"
        " LEFT JOIN users ON users.id = campaigns.created_by WHERE campaigns.id = ?", (campaign_id,),
    ).fetchone()


def stats(conn: sqlite3.Connection, campaign_id: int) -> dict[str, int]:
    return dict(conn.execute(_STATS_SQL, (campaign_id,)).fetchone())


def duplicate_codes(conn: sqlite3.Connection, campaign_id: int) -> list[str]:
    """Mã xuất hiện hơn một lần trong tệp: thường là dán trùng dòng, một người bị tính hai lần."""
    return [row[0] for row in conn.execute(
        "SELECT code FROM people WHERE campaign_id = ? AND code != '' GROUP BY code HAVING COUNT(*) > 1 ORDER BY code",
        (campaign_id,))]


MIXED = 0.05


def oldest_mixed_in(conn: sqlite3.Connection, campaign_id: int) -> int:
    """Số người từ 75 tuổi, khi đợt có cả họ lẫn người dưới 60 (mỗi bên từ 5%); không thì 0. Chỉ ở danh sách lẫn như vậy thì xếp theo tuổi
    mới gặp nhiều người về sau chết hơn con số của phần mềm (docs/02, mục 8.5 và 8.6)."""
    age = "CAST(json_extract(profile, '$.age') AS REAL)"
    total, old, young = conn.execute(f"SELECT COUNT(*), COALESCE(SUM({age} >= 75), 0), COALESCE(SUM({age} < 60), 0) FROM people WHERE campaign_id = ? AND ok = 1",
                                     (campaign_id,)).fetchone()
    return int(old) if total and min(old, young) >= MIXED * total else 0


def campaigns_overview(conn: sqlite3.Connection, viewer: Any) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT campaigns.*, users.full_name AS creator FROM campaigns"
        f" LEFT JOIN users ON users.id = campaigns.created_by WHERE {access.seen(viewer, 'campaigns.id')} ORDER BY campaigns.id DESC"
    ).fetchall()
    return [{**dict(row), **stats(conn, row["id"])} for row in rows]


def search_clause(query: str) -> tuple[str, list[Any]]:
    """Điều kiện SQL tìm ``query`` trong mã, họ tên và *giá trị* các cột thêm của tệp gốc.

    So khớp chuỗi con sau khi bỏ dấu và chữ hoa (hàm ``fold`` đăng ký trong ``db.connect``). Không dùng LIKE: "%" hay
    "_" người dùng gõ vào bị hiểu là ký tự đại diện, và tìm trên chuỗi JSON thô thì gõ tên cột hay dấu " cũng khớp
    mọi dòng.
    """
    needle = fold_text(query)
    if not needle:                    # chỉ có dấu "_", "-" hay khoảng trắng: không khớp gì, thay vì khớp mọi dòng
        return "0", []
    clause = ("(instr(fold(code), ?) > 0 OR instr(fold(name), ?) > 0 OR EXISTS "
              "(SELECT 1 FROM json_each(extra) WHERE instr(fold(json_each.value), ?) > 0))")
    return clause, [needle, needle, needle]


@dataclass(frozen=True)
class PeopleFilter:
    group: str = ""     # "" | "plan" | "left_out" | "flagged" | high | moderate | low | "errors" | "advise" | "bp"
    status: str = ""
    query: str = ""
    page: int = 1

    def where(self, campaign_id: int) -> tuple[str, list[Any]]:
        clauses, params = ["campaign_id = ?"], [campaign_id]
        if self.group == "plan":
            clauses.append("in_plan = 1")
        elif self.group == "left_out":
            clauses.append(f"in_plan = 0 AND flagged = 1 AND status != '{STATUS_DECLINED}'")
        elif self.group == "flagged":
            clauses.append("flagged = 1")
        elif self.group in BAND_LABELS:
            clauses.append("band = ?")
            params.append(self.group)
        elif self.group == "errors":
            clauses.append("ok = 0")
        elif self.group == "advise":
            clauses.append(ADVISE_SQL)
        elif self.group == "bp":
            clauses.append(BP_UNRECORDED_SQL)
        if self.status in STATUS_LABELS:
            clauses.append("status = ?")
            params.append(self.status)
        if self.query.strip():
            clause, values = search_clause(self.query)
            clauses.append(clause)
            params += values
        return " AND ".join(clauses), params


def people(conn: sqlite3.Connection, campaign_id: int, chosen: PeopleFilter) -> tuple[list[dict[str, Any]], int]:
    """Một trang danh sách theo thứ tự mời khám; dòng lỗi ở cuối."""
    where, params = chosen.where(campaign_id)
    total = int(conn.execute(f"SELECT COUNT(*) FROM people WHERE {where}", params).fetchone()[0])
    page = max(1, chosen.page)
    # Thứ tự luôn là thứ tự trong cả đợt khám, dù đang lọc hay tìm: một người có một thứ hạng duy nhất ở mọi trang.
    rows = conn.execute(
        f"SELECT * FROM (SELECT *, ROW_NUMBER() OVER (ORDER BY ok DESC, {_PRIORITY}) AS place FROM people WHERE campaign_id = ?)"
        f" WHERE {where} ORDER BY place LIMIT ? OFFSET ?",
        [campaign_id, *params, PER_PAGE, (page - 1) * PER_PAGE],
    ).fetchall()
    return [person_view(row, row["place"]) for row in rows], total


_LABEL_TO_FEATURE = {FEATURES[name].label: name for name in FEATURE_NAMES}


# Tên ngắn của yếu tố cần xử lý, cho cột lý do trong danh sách (trang một người ghi đầy đủ).
ACTION_SHORT = {
    guidelines.PRIOR: "từng đột quỵ", guidelines.AFIB: "rung nhĩ",
    "hypertension": "huyết áp", "heart_attack": "nhồi máu cơ tim", "coronary_disease": "mạch vành",
    "diabetes": "đường huyết", "high_cholesterol": "mỡ máu", "kidney_disease": "thận", "copd": "phổi",
    "depression": "trầm cảm", "smoking_status": "hút thuốc", "heavy_drinking": "rượu bia",
    "physical_activity": "ít vận động", "bmi": "BMI", "pm25": "bụi mịn",
}


def factor_names(text: str) -> str:
    """'Tuổi (61 tuổi): +3.2; ...' -> 'Tuổi (61 tuổi); ...': người dùng chỉ cần thứ tự, không cần số tác động."""
    return "; ".join(part.rsplit(": ", 1)[0] for part in text.split("; ") if part)


def visible_factors(text: str, profile: dict[str, Any]) -> str:
    """Lọc lý do đã lưu theo quy tắc hiện hành (``guidelines.shown_as_reason``).

    Biến bối cảnh (ozone, nhiệt độ), giá trị bỏ trống và đóng góp đi ngược khuyến cáo không bao giờ được nêu, kể
    cả khi đợt khám được lưu trước khi quy tắc thay đổi.
    """
    model_profile = profile_for_model(profile)
    kept = []
    for part in filter(None, (text or "").split("; ")):
        head, _, number = part.rpartition(": ")
        name = _LABEL_TO_FEATURE.get(head.rsplit(" (", 1)[0])
        try:
            contribution = float(number.replace("−", "-").replace(",", ".")) / 100
        except ValueError:
            kept.append(part)
            continue
        if name is None or guidelines.shown_as_reason(name, model_profile[name], contribution):
            kept.append(part)
    return "; ".join(kept)


def reason_name(name: str, value: Any, label: str = "") -> str:
    """Tên gọn của một yếu tố đang đẩy con số lên, như nói với người được khám: 'đang hút thuốc', '61 tuổi', 'béo phì'."""
    if name == "age":
        return f"{_text(value)} tuổi"
    if name == "gender":
        return format_value(name, value).lower()
    return "béo phì" if name == "bmi" else content.CHIPS[name][0] if name in content.CHIPS else label or name


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:]


def short_reasons(text: str, profile: Mapping[str, Any], limit: int = 3) -> str:
    """'Bệnh thận mạn (Có): +7,1; Tuổi (61 tuổi): +2,0' -> 'Bệnh thận mạn, 61 tuổi': lý do gọn cho một dòng của bảng."""
    labels = [(part.rpartition(": ")[0] or part).rsplit(" (", 1)[0] for part in (text or "").split("; ") if part]
    names = [(_LABEL_TO_FEATURE.get(label, ""), label) for label in labels[:limit]]
    return _sentence(", ".join(reason_name(name, profile.get(name), label) for name, label in names))


def beyond(source: Any) -> dict[str, int]:
    """Hai điều chỉ người khám ghi được, mô hình không dùng: đã từng đột quỵ, rung nhĩ (:data:`guidelines.OUTSIDE`). ``source``: một dòng người, hay biểu mẫu."""
    known = source.keys() if source is not None else ()
    return {key: int(str(source[key]).strip() in ("1", "True")) if key in known else 0 for key in guidelines.OUTSIDE}


def health(profile: Mapping[str, Any], source: Any) -> dict[str, Any]:
    """Hồ sơ cho lời khuyên và hình 3D: các thông tin mô hình dùng, thêm hai điều chỉ người khám ghi được."""
    return {**profile_for_model(profile), **beyond(source)}


def chosen_step(known: Mapping[str, Any], name: str) -> tuple[str, guidelines.FirstStep] | None:
    """(tình trạng, việc) mà bệnh nhân chọn làm trước; None khi chưa chọn, hoặc hồ sơ đã sửa và không còn việc đó.
    ``known``: hồ sơ từ :func:`health`."""
    if not name:
        return None
    return next(((state, step) for key, state, step in guidelines.first_steps(known) if key == name), None)


def step_name(name: str) -> str:
    """Tên ngắn của một việc trong tuần, theo điều nó chữa: 'Huyết áp', 'Hút thuốc'."""
    return _sentence(ACTION_SHORT.get(name, name))


def actions_text(known: Mapping[str, Any]) -> str:
    """Các yếu tố cần xử lý theo khuyến cáo, một dòng (cột của tệp xuất)."""
    return "; ".join(state for _, state, _ in guidelines.action_items(known))


def bp_text(systolic: float | None, diastolic: float | None) -> str:
    if systolic is None and diastolic is None:
        return ""
    return f"{systolic:g}/{diastolic:g} mmHg" if None not in (systolic, diastolic) else (
        f"tâm thu {systolic:g} mmHg" if systolic is not None else f"tâm trương {diastolic:g} mmHg")


def is_current(profile: Mapping[str, Any]) -> bool:
    """Hồ sơ có đủ mọi trường của lược đồ hiện hành. Đợt khám chấm bằng phiên bản cũ (10 thông tin) thì không:
    vẫn xem được danh sách, nhưng muốn giải thích hay thử thay đổi thì phải chấm lại bằng tệp."""
    return all(name in profile for name in FEATURE_NAMES)


def _bmi_text(value: Any) -> str:
    """BMI một chữ số thập phân; trống nếu hồ sơ không có."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    return "" if math.isnan(number) else vi_number(number, 1)


def person_view(row: sqlite3.Row, rank: int | None = None) -> dict[str, Any]:
    """Một dòng người, kèm các giá trị đã định dạng sẵn cho giao diện."""
    profile = json.loads(row["profile"])
    item = dict(row)
    ok = bool(row["ok"])
    if ok:
        item.update(top_increase=visible_factors(row["top_increase"], profile),
                    top_decrease=visible_factors(row["top_decrease"], profile))
    known = health(profile, row)
    actions = guidelines.action_items(known) if ok else []
    item.update(
        rank=rank,
        profile=profile,
        extra=json.loads(row["extra"]),
        legacy=ok and not is_current(profile),
        label=row["name"] or row["code"] or f"Dòng {row['row_no']}",
        band_label=BAND_LABELS.get(row["band"], ""),
        status_label=STATUS_LABELS.get(row["status"], row["status"]),
        outcome_label=OUTCOME_LABELS.get(row["outcome"], ""),
        bp_text=bp_text(row["sbp"], row["dbp"]),
        bp_high=batch.bp_is_high(row["sbp"], row["dbp"]),
        bp_unrecorded=ok and batch.bp_is_high(row["sbp"], row["dbp"]) and profile.get("hypertension") == 0,
        risk_text=pct(row["risk"] / 100) if row["risk"] is not None else "",
        # Cột ``risk`` lưu theo phần trăm (3,2); thước ngưỡng và hai ngưỡng dùng tỉ lệ (0,032).
        risk_share=row["risk"] / 100 if row["risk"] is not None else None,
        age_text=_text(profile.get("age")),
        bmi_text=_bmi_text(profile.get("bmi")) if ok else "",
        gender_text=format_value("gender", profile.get("gender")) if ok else _text(profile.get("gender")),
        first_increase=(item["top_increase"] or "").split("; ")[0].rsplit(": ", 1)[0],
        # Được mời trước, không xét theo con số: vì sao.
        ahead=", ".join(label for name, label in AHEAD.items() if row[name]),
        short_reasons=short_reasons(item["top_increase"], profile) if ok else "",
        action_states=", ".join(ACTION_SHORT.get(feature, state) for feature, state, _ in actions),
        actions=actions,
        chosen=chosen_step(known, row["first_step"]) if ok else None,
        done=[(step_name(name), at) for name, at in json.loads(row["done_steps"]).items()],
        recall=mechanism.recalled(json.loads(row["recall"])),
    )
    return item


def invite_note(item: Mapping[str, Any], row: Any) -> str:
    """Một câu: vì sao người này được mời, hoặc vì sao chưa. ``item`` từ :func:`person_view`, ``row`` là đợt khám."""
    cut = pct(row["threshold_screening"])
    if item["prior_stroke"]:
        return "Hồ sơ ghi người này đã từng đột quỵ nên được mời trước, không xét theo con số."
    if item[guidelines.AFIB]:
        return "Hồ sơ ghi rung nhĩ nên người này được mời trước: mô hình không biết bệnh này, con số chưa tính tới nó."
    if item["flagged"]:
        if item["in_plan"] or item["status"] == STATUS_DECLINED:
            return f"Vượt ngưỡng sàng lọc ({cut})."
        return f"Vượt ngưỡng sàng lọc ({cut}) nhưng chưa có suất trong đợt này."
    if item["in_plan"]:
        return f"Dưới ngưỡng sàng lọc ({cut}); được mời vì đợt này còn suất khám."
    return f"Dưới ngưỡng sàng lọc ({cut})."


def person(conn: sqlite3.Connection, person_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM people WHERE id = ?", (person_id,)).fetchone()
    return person_view(row) if row is not None else None


def profile_for_model(stored: Mapping[str, Any]) -> dict[str, Any]:
    """Hồ sơ đã lưu (JSON; ô số bỏ trống là null) -> hồ sơ cho mô hình (ô số bỏ trống là NaN).

    Áp dụng cho mọi ô số được phép bỏ trống: BMI và năm số đo môi trường.
    """
    def value(name: str) -> Any:
        feature = FEATURES[name]
        if stored.get(name) is None and feature.kind == "numeric" and feature.nullable:
            return float("nan")
        return stored.get(name)

    return {name: value(name) for name in FEATURE_NAMES}


def set_status(conn: sqlite3.Connection, campaign_id: int, person_ids: list[int], status: str, user: Any,
               note: str | None = None, outcome: str | None = None) -> int:
    """``outcome``: None giữ nguyên; "" xoá; một khoá của OUTCOME_LABELS thì ghi và chuyển sang "Đã khám chuyên sâu"."""
    if outcome:
        if outcome not in OUTCOME_LABELS:
            raise ServiceError("Kết quả khám không hợp lệ.")
        status = STATUS_EXAMINED
    elif status != STATUS_EXAMINED:
        outcome = ""       # chưa khám (kể cả khi đổi hàng loạt) thì không thể còn kết quả khám
    if status not in STATUS_LABELS:
        raise ServiceError("Trạng thái không hợp lệ.")
    if not person_ids:
        raise ServiceError("Hãy đánh dấu ít nhất một người trong bảng.")
    marks = ",".join("?" * len(person_ids))
    assignments = "status = ?, updated_by = ?, updated_at = ?" + (", follow_note = ?" if note is not None else "")
    values: list[Any] = [status, user["id"], storage.stamp()] + ([note.strip()[:1000]] if note is not None else [])
    if outcome is not None:
        assignments += ", outcome = ?"
        values.append(outcome)
    cursor = conn.execute(
        f"UPDATE people SET {assignments} WHERE campaign_id = ? AND ok = 1 AND id IN ({marks})",
        [*values, campaign_id, *person_ids],
    )
    refresh_plan(conn, campaign_id)          # người không tham gia trả lại suất cho người kế tiếp
    if cursor.rowcount == 0:     # không để trang và nhật ký báo "đã lưu" khi thực ra không ghi được gì
        raise ServiceError("Không ghi được: dòng này có lỗi dữ liệu nên chưa được chấm. Hãy sửa tệp và chấm lại "
                           "đợt khám trước khi ghi trạng thái theo dõi." if len(person_ids) == 1 else
                           "Không ghi được: những dòng đã chọn đều có lỗi dữ liệu hoặc không thuộc đợt khám này.")
    return cursor.rowcount


def delete_campaign(conn: sqlite3.Connection, campaign_id: int) -> None:
    conn.execute("DELETE FROM campaigns WHERE id = ?", (campaign_id,))


# --- Phòng khám: danh sách khám và phiếu khám của bác sĩ --------------------------------------
# Bác sĩ không cần cả bảng xếp ưu tiên: họ cần biết ai đang chờ, người đang ngồi trước mặt vì sao được mời, và
# một chỗ ghi kết quả rồi sang người kế tiếp. Người cần khám là người trong diện mời; thứ tự là thứ tự mời.
WAITING_STATUSES = (STATUS_NEW, STATUS_INVITED)
EXAM_VIEWS = {"cho": "Chờ khám", "da-kham": "Đã khám", "tat-ca": "Tất cả"}
_EXAM_ORDER = f"ORDER BY {_PRIORITY}"


def exam_progress(conn: sqlite3.Connection, campaign_id: int) -> dict[str, int]:
    """Trong diện mời khám của một đợt: bao nhiêu người đã khám, còn chờ; và bao nhiêu người không tham gia.

    Đợt có số suất: người không tham gia đã nhường suất nên không còn trong ``total``, nhưng vẫn được đếm để báo lại.
    """
    row = conn.execute(
        "SELECT COALESCE(SUM(in_plan = 1), 0) AS total, COALESCE(SUM(in_plan = 1 AND status = ?), 0) AS examined,"
        " COALESCE(SUM(in_plan = 1 AND status = ?), 0) AS declined_in_plan,"
        " COALESCE(SUM(ok = 1 AND in_plan = 0 AND status = ? AND campaigns.slots IS NOT NULL), 0) AS gave_up"
        " FROM people JOIN campaigns ON campaigns.id = campaign_id WHERE campaign_id = ?",
        (STATUS_EXAMINED, STATUS_DECLINED, STATUS_DECLINED, campaign_id)).fetchone()
    total, examined, declined = int(row["total"]), int(row["examined"]), int(row["declined_in_plan"])
    return {"total": total, "examined": examined, "declined": declined + int(row["gave_up"]),
            "waiting": total - examined - declined}


def exam_list(conn: sqlite3.Connection, campaign_id: int, view: str = "cho", query: str = "",
              page: int = 1) -> tuple[list[dict[str, Any]], int]:
    """Một trang của danh sách khám. Có ``query`` thì tìm trong cả đợt (ai đến phòng khám cũng tra được, kể cả
    người ngoài diện mời); không thì chỉ người trong diện mời, lọc theo ``view``."""
    clauses, params = ["campaign_id = ?", "ok = 1"], [campaign_id]
    if query.strip():
        clause, values = search_clause(query)
        clauses.append(clause)
        params += values
    else:
        clauses.append("in_plan = 1")
        if view == "cho":
            clauses.append(f"status IN ({','.join('?' * len(WAITING_STATUSES))})")
            params += list(WAITING_STATUSES)
        elif view == "da-kham":
            clauses.append("status = ?")
            params.append(STATUS_EXAMINED)
    where = " AND ".join(clauses)
    total = int(conn.execute(f"SELECT COUNT(*) FROM people WHERE {where}", params).fetchone()[0])
    page = max(1, page)
    rows = conn.execute(f"SELECT * FROM people WHERE {where} {_EXAM_ORDER} LIMIT ? OFFSET ?",
                        [*params, PER_PAGE, (page - 1) * PER_PAGE]).fetchall()
    return [person_view(row) for row in rows], total


def exam_position(conn: sqlite3.Connection, campaign_id: int, person_id: int) -> dict[str, Any]:
    """Vị trí của một người trong danh sách khám và người kế tiếp còn chờ.

    ``index``/``total``: thứ tự trong diện mời khám (None nếu người này ở ngoài diện mời).
    ``next_waiting_id``: người còn chờ đứng ngay sau trong thứ tự mời; hết thì quay lại người còn chờ đứng đầu.
    """
    queue = conn.execute(
        f"SELECT id, status FROM people WHERE campaign_id = ? AND in_plan = 1 {_EXAM_ORDER}",
        (campaign_id,)).fetchall()
    ids = [row["id"] for row in queue]
    order = {pid: place for place, pid in enumerate(ids)}
    waiting = [row["id"] for row in queue if row["status"] in WAITING_STATUSES and row["id"] != person_id]
    index = order.get(person_id)
    later = [pid for pid in waiting if index is not None and order[pid] > index]
    next_waiting = later[0] if later else (waiting[0] if waiting else None)
    return {
        "index": index + 1 if index is not None else None, "total": len(ids), "waiting": len(waiting),
        "prev_id": ids[index - 1] if index else None,
        "next_id": ids[index + 1] if index is not None and index + 1 < len(ids) else None,
        "next_waiting_id": next_waiting,
    }


def exam_campaigns(conn: sqlite3.Connection, viewer: Any) -> list[dict[str, Any]]:
    """Các đợt khám kèm tiến độ khám, đợt mới nhất trước (trang chọn đợt của Phòng khám)."""
    rows = conn.execute(f"SELECT id, name, exam_date, created_at FROM campaigns WHERE {access.seen(viewer, 'id')} ORDER BY id DESC").fetchall()
    return [{**dict(row), **exam_progress(conn, row["id"])} for row in rows]


def record_exam(conn: sqlite3.Connection, person: Mapping[str, Any], user: Any, outcome: str, note: str,
                absent: bool = False) -> None:
    """Ghi kết quả từ phiếu khám. ``absent``: người này không đến (chuyển sang "Không tham gia")."""
    if absent:
        set_status(conn, person["campaign_id"], [person["id"]], STATUS_DECLINED, user, note=note, outcome="")
        return
    if outcome not in OUTCOME_LABELS:
        raise ServiceError("Hãy chọn một kết quả khám trước khi lưu.")
    set_status(conn, person["campaign_id"], [person["id"]], STATUS_EXAMINED, user, note=note, outcome=outcome)


# --- Giải thích một hồ sơ (trang một người, trang "Chấm một người") ------------------------
_DIRECTION_LABELS = {"increase": "Làm tăng", "decrease": "Làm giảm", "neutral": "Không đáng kể"}


def _reason(item: Any) -> dict[str, Any]:
    return {"name": item.feature, "label": item.label, "value_text": item.value_text,
            "short": _sentence(reason_name(item.feature, item.value, item.label)), "contribution_text": signed_pp(item.contribution)}


def input_value(value: Any) -> str:
    """Giá trị đặt vào ô nhập của biểu mẫu: None/NaN -> '', 58.0 -> '58', 29.5 -> '29.5'.

    Số thực đọc từ tệp có thể mang đuôi của kiểu 32 bit (25.399999618530277): làm tròn hai chữ số để ô nhập hiện 25.4.
    """
    if isinstance(value, float) and not math.isnan(value) and value != int(value):
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return _text(value)


def profile_groups(profile: Mapping[str, Any], explanation: Any = None, raw: bool = False) -> list[dict[str, Any]]:
    """Mọi thông tin của một hồ sơ theo nhóm của lược đồ; số đo môi trường là một nhóm riêng (``environment``).

    Có ``explanation`` thì mỗi dòng kèm tác động mà mô hình gán cho yếu tố đó:
    ``contribution_text`` (điểm phần trăm có dấu), ``direction`` (increase | decrease | neutral),
    ``check_label`` (đối chiếu với khuyến cáo y khoa), ``reason`` (có được nêu là lý do cho người dùng không).
    ``context``: biến bối cảnh (ozone, nhiệt độ) - luôn hiện trong bảng nhưng không bao giờ là lý do hay việc cần làm.
    ``raw``: dòng không chấm được, giá trị là chữ nguyên văn trong tệp (chưa qua kiểm tra) nên chỉ in lại.
    """
    contributions = {item.feature: item for item in explanation.contributions} if explanation is not None else {}
    groups = []
    for title in GROUPS:
        rows = []
        for feature in features_in_group(title):
            value = profile.get(feature.name)
            if raw:
                value_text = _text(value)
            else:
                value_text = format_value(feature.name, value) if feature.kind == "numeric" or value is not None else ""
            row: dict[str, Any] = {
                "name": feature.name, "label": feature.label, "value_text": value_text,
                "context": feature.name in guidelines.PROXY_FEATURES,
            }
            item = contributions.get(feature.name)
            if item is not None:
                row.update(
                    contribution=item.contribution, contribution_text=signed_pp(item.contribution),
                    direction=item.direction, direction_label=_DIRECTION_LABELS[item.direction],
                    check=item.concordance, check_label=guidelines.STATUS_LABELS[item.concordance],
                    reason=guidelines.shown_as_reason(feature.name, item.value, item.contribution),
                )
            rows.append(row)
        groups.append({"title": title, "environment": title == GROUP_ENVIRONMENT, "rows": rows})
    return groups


def explain_profile(engine: PredictionEngine, profile: Mapping[str, Any], top: int = 3,
                    explanation: Any = None, source: Any = None) -> dict[str, Any]:
    """Lời giải thích cho một hồ sơ hợp lệ: bảng mọi yếu tố theo nhóm, lý do tăng/giảm, việc nên làm.

    Lý do chỉ gồm yếu tố qua được ``guidelines.shown_as_reason`` (không có ozone, nhiệt độ, giá trị bỏ trống,
    đóng góp trái khuyến cáo). Việc nên làm lấy từ ``guidelines.action_items``: dựa vào hồ sơ, không dựa vào mô hình.
    ``explanation``: kết quả ``engine.explain`` đã tính sẵn (trang có biểu đồ dùng chung một lần tính). ``source``: xem :func:`beyond`.
    """
    if explanation is None:
        explanation = engine.explain(profile)
    return {
        "groups": profile_groups(profile, explanation),
        "reasons_up": [_reason(item) for item in explanation.reasons_up[:top]],
        "reasons_down": [_reason(item) for item in explanation.reasons_down[:top]],
        "actions": guidelines.action_items(health(profile, source)),
        "base_text": pct(explanation.base_value),
    }


def engine_notes(engine: PredictionEngine, profile: Mapping[str, Any], assessment: RiskAssessment | None = None,
                 remarks: list[str] | None = None) -> list[str]:
    """:func:`profile_notes` với những gì chỉ engine biết: giá trị ngoài khoảng đã học, hồ sơ hiếm gặp."""
    assessment = assessment or engine.assess(profile)
    return profile_notes(profile, tuple(assessment.out_of_range), remarks, rare=engine.rare_note(profile))


def profile_notes(profile: Mapping[str, Any], out_of_range: tuple[str, ...] = (),
                  remarks: list[str] | None = None, rare: str | None = None) -> list[str]:
    """Những điều cần biết khi đọc kết quả của một hồ sơ chấm lẻ: hồ sơ hiếm gặp (``rare``, đứng đầu vì nó quyết
    định có nên tin con số hay không), ``remarks`` (những gì phần mềm tự quy ước khi nhận hồ sơ, xem
    :func:`parse_form_profile`), ô số bỏ trống, giá trị ngoài khoảng đã học."""
    notes = [rare] if rare else []
    notes += list(remarks or [])
    if isinstance(profile.get("bmi"), float) and math.isnan(profile["bmi"]):
        notes.append("BMI bỏ trống: phần mềm tạm dùng mức BMI ở giữa của dữ liệu đã học, kết quả kém chính xác hơn.")
    blank = [FEATURES[name].label for name in ENVIRONMENT_FEATURES
             if isinstance(profile.get(name), float) and math.isnan(profile[name])]
    if blank:
        notes.append("Số đo môi trường bỏ trống (" + ", ".join(blank) + "): phần mềm tạm dùng mức ở giữa của dữ liệu "
                     "đã học (các vùng đô thị Hoa Kỳ).")
    if out_of_range:
        labels = ", ".join(FEATURES[name].label for name in out_of_range)
        note = f"Nằm ngoài khoảng phần mềm đã học: {labels}; kết quả kém tin cậy hơn."
        if any(name in ENVIRONMENT_FEATURES for name in out_of_range):
            note += " Phần mềm học từ các vùng đô thị Hoa Kỳ, nơi không khí sạch hơn nhiều thành phố châu Á."
        notes.append(note)
    return notes


# --- Thử thay đổi (what-if) trên trang một người ---------------------------------------------
WHAT_IF_PREFIX = "neu_"   # tham số đường dẫn: neu_<tên yếu tố>=<giá trị mới>


def _same_value(left: Any, right: Any) -> bool:
    def missing(value: Any) -> bool:
        return isinstance(value, float) and math.isnan(value)

    return (missing(left) and missing(right)) or left == right


def what_if(engine: PredictionEngine, profile: Mapping[str, Any], query: Mapping[str, Any]) -> dict[str, Any] | None:
    """Kịch bản "nếu thay đổi" của trang một người. ``None`` khi đường dẫn không mang tham số ``neu_...`` nào.

    Trả về dict: ``form`` (giá trị đang chọn của từng ô), ``error`` (câu báo lỗi, rỗng nếu không lỗi), và khi tính
    được: ``changes`` [(nhãn, trước, sau)], ``before_text``/``after_text`` (nguy cơ), ``band_before``/``band_after``
    (nhãn nhóm), ``delta_text`` (điểm phần trăm có dấu), ``direction`` (increase | decrease | same) và ``cautions``:
    mọi lưu ý của ``WhatIfResult.cautions`` (ngoài khoảng dữ liệu, trái khuyến cáo, không thể xảy ra...), phải hiện đủ.
    """
    raw = {name: query[WHAT_IF_PREFIX + name] for name in FEATURE_NAMES if WHAT_IF_PREFIX + name in query}
    if not raw:
        return None
    view: dict[str, Any] = {"form": {**{name: _clean(value) for name, value in profile.items()}, **raw},
                            "error": "", "changes": [], "cautions": []}
    try:
        changes = {name: parse_value(name, text) for name, text in raw.items()}
    except ProfileError as error:
        view["error"] = str(error)
        return view
    changes = {name: value for name, value in changes.items() if not _same_value(profile[name], value)}
    if not changes:
        view["error"] = "Chưa thay đổi yếu tố nào so với hồ sơ hiện tại."
        return view
    try:
        result = engine.what_if(profile, changes)
    except ProfileError as error:
        view["error"] = str(error)
        return view
    delta = result.delta
    view.update(
        changes=[{"name": name, "label": FEATURES[name].label, "before": format_value(name, profile[name]),
                  "after": format_value(name, value)} for name, value in changes.items()],
        before_text=result.baseline.risk_text, after_text=result.scenario.risk_text,
        before=float(result.baseline.probability), after=float(result.scenario.probability),
        band_after_key=result.scenario.band,
        band_before=result.baseline.band_label, band_after=result.scenario.band_label,
        band_changed=result.baseline.band != result.scenario.band,
        delta_text=signed_pp(delta),
        direction="same" if abs(delta) < 0.0005 else "increase" if delta > 0 else "decrease",
        cautions=[{"kind": caution.kind, "feature": caution.feature, "text": caution.text}
                  for caution in result.cautions],
    )
    return view


# --- Xuất tệp -------------------------------------------------------------------------
def _plain_number(value: Any) -> Any:
    """Số đo để phần mềm khác đọc: 67.0 -> 67, None giữ nguyên (ô trống)."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def export_frame(conn: sqlite3.Connection, campaign_id: int, only_plan: bool = False,
                 plain_numbers: bool = False) -> pd.DataFrame:
    """Bảng xuất ra Excel/CSV theo thứ tự mời khám, giữ mọi cột gốc, kèm trạng thái theo dõi.

    ``plain_numbers`` (tệp CSV cho phần mềm khác): tuổi, BMI, số đo môi trường là số thuần, đơn vị ghi ở tiêu đề cột.
    """
    query = "SELECT * FROM people WHERE campaign_id = ?" + (" AND in_plan = 1" if only_plan else "")
    from . import pressure                           # nhập ở đây vì pressure cần mô-đun này

    rows, home = conn.execute(query + f" ORDER BY ok DESC, {_PRIORITY}", (campaign_id,)).fetchall(), pressure.told(conn, campaign_id)
    records = []
    for rank, row in enumerate(rows, start=1):
        profile, extra = json.loads(row["profile"]), json.loads(row["extra"])
        model_profile, known = profile_for_model(profile), health(profile, row)
        record: dict[str, Any] = {"Thứ tự ưu tiên": rank if row["ok"] else None, "Dòng trong tệp gốc": row["row_no"]}
        record.update(extra)
        for name in FEATURE_NAMES:
            feature, value = FEATURES[name], profile.get(name)
            if plain_numbers and feature.kind == "numeric":
                header = feature.label if feature.unit == "tuổi" else f"{feature.label} ({feature.unit})"
                record[header] = _plain_number(value) if row["ok"] else value
            elif row["ok"] and (feature.kind == "numeric" or value is not None):
                record[feature.label] = format_value(name, model_profile[name])
            else:
                record[feature.label] = value
        record.update({
            "Nguy cơ (%)": row["risk"],
            "Nhóm nguy cơ": BAND_LABELS.get(row["band"], "Lỗi"),
            "Vượt ngưỡng sàng lọc": {1: "Có", 0: "Không"}.get(row["flagged"], ""),
            "Trong diện mời khám": {1: "Có", 0: "Không"}.get(row["in_plan"], ""),
            "Yếu tố làm tăng nguy cơ": factor_names(visible_factors(row["top_increase"], profile)) if row["ok"] else "",
            "Yếu tố làm giảm nguy cơ": factor_names(visible_factors(row["top_decrease"], profile)) if row["ok"] else "",
            "Nên xử lý theo khuyến cáo": actions_text(known) if row["ok"] else "",
            "Bệnh nhân chọn làm trước": (chosen_step(known, row["first_step"]) or ("",))[0] if row["ok"] else "",
            "Nên nói lại với bệnh nhân": "; ".join((mechanism.recalled(json.loads(row["recall"])) or {"again": []})["again"]),
            "Việc bệnh nhân đã làm": "; ".join(step_name(name) for name in json.loads(row["done_steps"])),
            "Huyết áp đo ở nhà": home.get(row["id"], ""),
            "Trạng thái theo dõi": STATUS_LABELS.get(row["status"], row["status"]) if row["ok"] else "",
            "Kết quả khám chuyên sâu": OUTCOME_LABELS.get(row["outcome"], ""),
            "Ghi chú theo dõi": row["follow_note"],
            "Ghi chú khi đọc tệp": row["row_note"],
        })
        records.append(record)
    frame = pd.DataFrame(records)
    if len(frame):
        frame["Thứ tự ưu tiên"] = frame["Thứ tự ưu tiên"].astype("Int64")   # dòng lỗi để trống, không thành 1.0
    return frame


def plan_text(row: Any, counts: Mapping[str, int]) -> str:
    """Một câu: diện mời khám của đợt gồm ai."""
    if row["slots"] is None:
        text = f"{so(counts['planned'])} người: mọi người vượt ngưỡng sàng lọc"
        return text + (f", và người {ahead_words(counts)}." if counts["ahead"] else ".")
    text = f"{so(counts['planned'])} người đứng đầu danh sách, theo {so(row['slots'])} suất khám chuyên sâu"
    if counts["ahead_planned"]:
        text += f"; {so(counts['ahead_planned'])} người {ahead_words(counts)} được mời trước"
    if counts["left_out"]:
        text += f". Còn {so(counts['left_out'])} người vượt ngưỡng chưa có suất"
    return text + "."


def info_rows(conn: sqlite3.Connection, campaign_id: int, engine: PredictionEngine) -> list[tuple[str, str]]:
    """Trang "Ghi chú" đi kèm tệp: đợt khám, môi trường đã khai, ngưỡng, hiệu quả khi thử lại, lưu ý."""
    row, counts = campaign(conn, campaign_id), stats(conn, campaign_id)
    environment = stored_environment(row)
    lines = [
        ("Đợt khám", row["name"]),
        ("Ngày khám", row["exam_date"] or "không ghi"),
        ("Tệp gốc", row["source_name"]),
        ("Thời điểm chấm", storage.local_text(row["created_at"])),
        ("Phiên bản chấm điểm", f"lập ngày {row['trained_on']}"),
        ("Bộ ngưỡng", content.population_note(engine.metadata, row["population"])),
        ("Môi trường khai cho cả đợt", environment_text(environment) or "không khai (dòng không có số riêng thì phần "
                                                                       "mềm dùng mức ở giữa của dữ liệu đã học)"),
        ("Tóm tắt", f"Đã chấm {so(counts['scored'])}/{so(counts['total'])} người. Cao {so(counts['high'])}, Cần lưu ý "
                    f"{so(counts['moderate'])}, Thấp {so(counts['low'])}. Vượt ngưỡng sàng lọc: {so(counts['flagged'])} người."),
        ("Diện mời khám", plan_text(row, counts)),
        *([("Thứ tự", "Có tính thêm tuổi, vì danh sách lẫn cả người trẻ và người từ 75 tuổi. Con số của từng người giữ nguyên.")] if row["by_age"] else []),
        ("Nhóm Thấp", f"Nguy cơ dưới {pct(row['threshold_screening'])} (dưới ngưỡng sàng lọc)."),
        ("Nhóm Cần lưu ý", f"Nguy cơ từ {pct(row['threshold_screening'])} đến dưới {pct(row['threshold_high'])}."),
        ("Nhóm Cao", f"Nguy cơ từ {pct(row['threshold_high'])} trở lên."),
    ]
    lines += [("Ghi chú khi đọc tệp", notice) for notice in stored_notices(row)]
    # Đợt của người đang đi làm đã có hiệu quả đo trên đúng nhóm đó ở dòng "Bộ ngưỡng"; câu dưới đây nói về mọi người
    # trưởng thành nên chỉ đi kèm bộ ngưỡng chung.
    effect = content.plain_effect(engine.metadata) if row["population"] == POPULATION_ALL else ""
    if effect:
        lines.append(("Hiệu quả khi thử lại", effect))
    lines += [("Con số nghĩa là gì", SCORE_MEANING), ("Dữ liệu phần mềm đã học", DATA_ORIGIN),
              ("Khung thời gian", PLAIN_NOTES[0]), ("Lưu ý", batch.DISCLAIMER)]
    return lines


def export_bytes(conn: sqlite3.Connection, campaign_id: int, engine: PredictionEngine, fmt: str,
                 only_plan: bool = False, viewer: Any = None) -> bytes:
    frame = export_frame(conn, campaign_id, only_plan, plain_numbers=fmt == "csv")
    if fmt == "csv":
        return batch.csv_safe(frame).to_csv(index=False).encode("utf-8-sig")
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    info = pd.DataFrame(info_rows(conn, campaign_id, engine), columns=["Mục", "Nội dung"])
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        sheet_name = "Danh sách mời khám" if only_plan else "Kết quả"
        frame.to_excel(writer, sheet_name=sheet_name, index=False)
        if not only_plan:
            from . import analysis

            summary = pd.DataFrame(analysis.sheet_rows(analysis.campaign_analysis(conn, campaign_id, engine, viewer)),
                                   columns=["Phần", "Mục", "Số người", "Tỷ lệ", "Ghi chú và nguồn"])
            summary.to_excel(writer, sheet_name="Phân tích", index=False)
            page = writer.sheets["Phân tích"]
            page.freeze_panes = "A2"
            for letter, width in zip("ABCDE", (34, 58, 12, 10, 100)):
                page.column_dimensions[letter].width = width
            for cells in page.iter_rows(min_row=2):
                cells[1].alignment = cells[4].alignment = Alignment(wrap_text=True, vertical="top")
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
        batch.xlsx_text_only(writer.book)
    return buffer.getvalue()


# --- Chấm lẻ (trang "Chấm một người" và API) ---------------------------------------------
def complete_profile(item: Mapping[str, Any]) -> tuple[dict[str, Any], list[str], list[str]]:
    """Hồ sơ gửi lên có thể chỉ gồm tuổi và giới tính: phần còn lại theo quy ước bỏ trống của lược đồ.

    * Ô số bỏ trống (BMI, số đo môi trường) giữ trống: mô hình tự điền mức ở giữa của dữ liệu đã học.
    * Biến có mức "Không rõ" (mỡ máu, hút thuốc, rượu bia, vận động) bỏ trống thành "Không rõ".
    * Bệnh nền và đái tháo đường không có mức "Không rõ": bỏ trống được coi là "Không" (giá trị mặc định của
      lược đồ); tên các trường đó được trả về để báo lại cho người gửi.
    * Riêng Bệnh mạch vành bỏ trống mà hồ sơ khai đã từng nhồi máu cơ tim thì ghi là "Có" (nhồi máu cơ tim là
      một thể của bệnh mạch vành), giống cách đọc tệp của ``batch``; không để quy ước "trống = Không" tạo mâu thuẫn.
    * Tuổi và giới tính không bao giờ được điền thay: thiếu thì hồ sơ bị từ chối.

    Trả về (hồ sơ thô đủ mọi trường, tên các trường được coi là "Không", ghi chú về trường được suy ra).
    """
    raw: dict[str, Any] = {}
    assumed: list[str] = []
    remarks: list[str] = []
    for name, feature in FEATURES.items():
        value = item.get(name)
        if name not in REQUIRED_FIELDS and is_blank(value):
            value = None
            if feature.kind == "categorical" and feature.blank is None:
                value = feature.default
                assumed.append(name)
        raw[name] = value
    if "coronary_disease" in assumed and _is_yes("heart_attack", raw["heart_attack"]):
        raw["coronary_disease"] = 1
        assumed.remove("coronary_disease")
        remarks.append(batch.CORONARY_NOTE)
    return raw, assumed, remarks


def _is_yes(name: str, value: Any) -> bool:
    try:
        return parse_value(name, value) == 1
    except ProfileError:
        return False


def assumed_note(assumed: list[str]) -> str:
    return ("Không khai nên được coi là \"Không\": " + ", ".join(FEATURES[name].label for name in assumed) + "."
            if assumed else "")


def score_profiles(engine: PredictionEngine, items: list[Mapping[str, Any]], explain: bool = True,
                   environment: Mapping[str, Any] | None = None) -> tuple[list[dict[str, Any]], list[str]]:
    """Chấm danh sách hồ sơ dạng JSON. Hồ sơ sai trả về lỗi riêng, không làm hỏng các hồ sơ khác.

    Chỉ ``age`` và ``gender`` là bắt buộc (xem :func:`complete_profile`). ``environment``: số đo môi trường dùng
    chung cho những hồ sơ không có số riêng. Trả về (kết quả từng hồ sơ, ghi chú chung của lần chấm).
    """
    if not items:
        raise ServiceError("Danh sách hồ sơ trống.")
    if len(items) > MAX_API_PROFILES:
        raise ServiceError(f"Tối đa {MAX_API_PROFILES} hồ sơ mỗi lần gọi; hãy chia nhỏ danh sách.")
    completed = [complete_profile(item) for item in items]
    frame = pd.DataFrame([raw for raw, _, _ in completed], columns=FEATURE_NAMES)
    try:
        result = batch.score_frame(engine, frame, explain=explain, require_bmi=False,
                                   environment=dict(environment) if environment else None)
    except batch.BatchError as error:
        raise ServiceError(str(error)) from error
    output = []
    for item, (_, assumed, remarks), record in zip(items, completed, result.table.to_dict("records")):
        ok = record["status"] == batch.STATUS_OK
        note = record["note"] or ""
        entry: dict[str, Any] = {"id": item.get("id"), "ok": ok, "note": note}
        if ok:
            profile = {name: record[name] for name in FEATURE_NAMES}
            entry.update(
                note=" ".join(filter(None, (note, *remarks, assumed_note(assumed)))),
                assumed=assumed,
                risk_percent=_clean(record["risk_percent"]),
                band=record["band"],
                band_label=BAND_LABELS[record["band"]],
                flagged=bool(record["flagged"]),
                higher_than_percent=_clean(record["percentile"]),
                rare_profile=is_rare(profile, engine.support_table),   # con số dựa trên quá ít người giống hồ sơ
            )
            if explain:
                entry.update(top_increase=record["top_increase"], top_decrease=record["top_decrease"])
            first = [name for name in AHEAD if str(item.get(name) or "").strip().casefold() in ("1", "true", "có", "yes")]
            entry["invite_first"] = first          # được mời trước, không xét theo con số
            entry["actions"] = [{"factor": state, "advice": advice}
                                for _, state, advice in guidelines.action_items({**profile, **{key: int(key in first) for key in guidelines.OUTSIDE}})]
        output.append(entry)
    return output, [str(notice) for notice in result.notices]


def parse_form_profile(form: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Hồ sơ từ biểu mẫu "Chấm một người": chỉ tuổi và giới tính là bắt buộc (xem :func:`complete_profile`).

    Trả về (hồ sơ hợp lệ, các ghi chú về những gì phần mềm tự quy ước cho hồ sơ này).
    """
    raw, assumed, remarks = complete_profile(form)
    try:
        profile = parse_profile(raw)
    except ProfileError as error:
        raise ServiceError(str(error)) from error
    # Điểm nên xem lại (ví dụ nhồi máu cơ tim nhưng ghi không có bệnh mạch vành) là lời nhắc: vẫn chấm như đã khai.
    return profile, [*remarks, *consistency_issues(profile), *filter(None, [assumed_note(assumed)])]


# --- Nhập từng bệnh nhân, và trang riêng của họ -----------------------------------------------------
SINGLES_NAME, SINGLES_SOURCE = "Bệnh nhân nhập từng người", "nhập tay"


# Yếu tố có thêm mức ở giữa hoặc mức "Không rõ": khi không bấm nút thì mức nào là do ô chi tiết quyết định.
GRADED_CHIPS = tuple(name for name in content.CHIPS if len(FEATURES[name].options) > 2)


def form_values(form: Any) -> dict[str, Any]:
    """Biểu mẫu "Nhập một bệnh nhân" -> giá trị theo lược đồ. Không báo lỗi: biểu mẫu nhập dở vẫn hiện lại được đủ.

    Nút bệnh nền (tên ô ``co``) đang bấm nghĩa là có. Không bấm một bệnh chỉ có hai mức là "Không"; các yếu tố trong
    :data:`GRADED_CHIPS` thì theo ô chi tiết. ``nut`` cho biết đây là biểu mẫu có nút, không phải lời gọi thiếu trường.
    """
    values = {key: form.get(key) for key in dict(form) if key != "co"}
    pressed = set(form.getlist("co") if hasattr(form, "getlist") else form.get("co", ()))
    for name, (_, present, absent) in content.CHIPS.items():
        if name in pressed:
            values[name] = present
        elif values.get("nut") and name not in GRADED_CHIPS:
            values[name] = absent
    return values


def fill_bmi(values: dict[str, Any]) -> None:
    """Chiều cao (cm) và cân nặng (kg) -> BMI. Có đủ hai số này thì chúng thay ô BMI."""
    if is_blank(values.get("height")) and is_blank(values.get("weight")):
        return
    try:
        height, weight = (float(str(values.get(key) or "").replace(",", ".")) for key in ("height", "weight"))
    except ValueError as error:
        raise ServiceError("Chiều cao và cân nặng phải là số, ví dụ 165 và 62.") from error
    if not 100 <= height <= 230 or not 25 <= weight <= 300:
        raise ServiceError("Hãy xem lại chiều cao (cm) và cân nặng (kg).")
    values["bmi"] = round(weight / (height / 100) ** 2, 1)


# Chiều cao, cân nặng, số điện thoại của bệnh nhân nhập tay được giữ như các cột của một tệp, để lần sửa sau còn thấy.
_MEASURED = {**{key: batch.VI_TEMPLATE_HEADERS[key] for key in ("height", "weight")}, "phone": "Số điện thoại"}


def _score_person(engine: PredictionEngine, form: Mapping[str, Any]) -> tuple[batch.BatchResult, tuple[Any, ...]]:
    """Chấm một bệnh nhân nhập tay: (kết quả chấm, giá trị cho các cột _PERSON_COLUMNS)."""
    parse_form_profile(form)                      # báo lỗi bằng lời của biểu mẫu trước khi chấm
    raw, assumed, remarks = complete_profile(form)
    name, code = (str(form.get(key) or "").strip()[:80] for key in ("label", "code"))
    if not name and not code:
        raise ServiceError("Hãy ghi tên hoặc mã, để tìm lại được bệnh nhân này.")
    if not is_blank(form.get("phone")) and not re.fullmatch(r"\+?\d{8,15}", re.sub(r"[\s.()-]", "", str(form["phone"]))):
        raise ServiceError("Số điện thoại chỉ gồm chữ số, ví dụ 0912 345 678.")
    history = {"Đã từng đột quỵ": form.get("prior_stroke"), "Có rung nhĩ": form.get(guidelines.AFIB)}
    measured = {header: str(form[key]).strip()[:20] for key, header in _MEASURED.items() if not is_blank(form.get(key))}
    frame = pd.DataFrame([{"Mã": code, "Họ tên": name, **measured, **raw, **{header: "Có" if str(value or "") == "1" else "Không" for header, value in history.items()}}])
    try:
        result = batch.score_frame(engine, frame, explain=True, require_bmi=False)
    except batch.BatchError as error:
        raise ServiceError(str(error)) from error
    values = dict(zip(_PERSON_COLUMNS, _people_rows(result)[0][1:]))
    if not values["ok"]:
        raise ServiceError(values["row_note"] or "Hồ sơ này chưa chấm được. Hãy xem lại các ô vừa nhập.")
    values["row_note"] = " ".join(filter(None, [values["row_note"], *remarks, assumed_note(assumed)]))
    return result, tuple(values.values())


def _check_code(conn: sqlite3.Connection, code: str, viewer: Any, person_id: int = 0) -> None:
    """Mỗi mã chỉ thuộc về một bệnh nhân nhập tay: nhập lại người cũ thì sửa hồ sơ của họ, không lập thêm một người nữa."""
    row = conn.execute("SELECT people.id, people.name FROM people JOIN campaigns ON campaigns.id = people.campaign_id WHERE campaigns.source_name = ?"
                       f" AND people.code = ? COLLATE NOCASE AND people.code != '' AND people.id != ? AND {access.seen(viewer)}", (SINGLES_SOURCE, code, person_id)).fetchone()
    if row is not None:
        raise DuplicatePerson(f"Mã {code} đang là của {row['name'] or 'một bệnh nhân khác'}.", int(row["id"]))


def add_person(database: storage.Database, engine: PredictionEngine, *, user: Any, form: Mapping[str, Any]) -> int:
    """Lưu một bệnh nhân nhập tay; trả về mã người. Mọi bệnh nhân nhập tay nằm chung một đợt khám, lập khi chưa có, nên
    cũng được xếp thứ tự và có số suất như một danh sách tải lên. Phải có sự đồng ý của họ (``dong_y``) mới lưu."""
    result, values = _score_person(engine, form)
    if form.get("dong_y") != "1":
        raise ServiceError("Hãy hỏi bệnh nhân có đồng ý lưu hồ sơ không, rồi đánh dấu ô đồng ý. Họ không đồng ý thì chỉ bấm xem thử.")
    with database.connect() as conn:
        _check_code(conn, values[0], user)
        found = conn.execute(f"SELECT id FROM campaigns WHERE source_name = ? AND trained_on = ? AND population = ? AND {access.seen(user, 'id')} ORDER BY id DESC LIMIT 1",
                             (SINGLES_SOURCE, str(engine.metadata.get("trained_on", "")), engine.population)).fetchone()
    if found is None:
        campaign_id = save_campaign(database, engine, result, user=user, name=SINGLES_NAME, exam_date="", note="", source_name=SINGLES_SOURCE)
    with database.connect() as conn:
        if found is not None:
            campaign_id = int(found["id"])
            last = conn.execute("SELECT COALESCE(MAX(row_no), 1) FROM people WHERE campaign_id = ?", (campaign_id,)).fetchone()[0]
            conn.execute(_INSERT_PEOPLE, (campaign_id, int(last) + 1, *values))
            conn.execute("UPDATE campaigns SET n_total = n_total + 1, n_scored = n_scored + 1 WHERE id = ?", (campaign_id,))
            refresh_plan(conn, campaign_id)
        person_id = int(conn.execute("SELECT MAX(id) FROM people WHERE campaign_id = ?", (campaign_id,)).fetchone()[0])
        conn.execute("UPDATE people SET row_note = ?, consent_at = ? WHERE id = ?", (values[_PERSON_COLUMNS.index("row_note")], storage.stamp(), person_id))
    return person_id


def person_form(item: Mapping[str, Any]) -> dict[str, Any]:
    """Hồ sơ đã lưu -> giá trị ban đầu của biểu mẫu sửa."""
    return {**item["profile"], **{key: item["extra"].get(header) for key, header in _MEASURED.items()},
            "label": item["name"], "code": item["code"], **{key: "1" if item[key] else "" for key in ("prior_stroke", guidelines.AFIB)}}


def update_person(database: storage.Database, engine: PredictionEngine, item: Mapping[str, Any], form: Mapping[str, Any], user: Any) -> None:
    """Sửa một bệnh nhân nhập tay rồi chấm lại. Trạng thái theo dõi và đường dẫn trang riêng giữ nguyên."""
    _, values = _score_person(engine, form)
    with database.connect() as conn:
        _check_code(conn, values[0], user, item["id"])
        conn.execute(f"UPDATE people SET {', '.join(f'{name} = ?' for name in _PERSON_COLUMNS)}, aged = NULL, updated_by = ?, updated_at = ? WHERE id = ?", (*values, user["id"], storage.stamp(), item["id"]))
        if item["first_step"] and person(conn, item["id"])["chosen"] is None:          # hồ sơ sửa lại không còn bệnh đó thì cũng không còn việc đó
            conn.execute("UPDATE people SET first_step = '', first_step_at = '', asked = '', asked_at = '' WHERE id = ?", (item["id"],))
        refresh_plan(conn, item["campaign_id"])


def remove_person(conn: sqlite3.Connection, item: Mapping[str, Any]) -> None:
    """Xoá một người cùng mọi ghi nhận và trang riêng của họ. Xoá người cuối cùng thì xoá luôn đợt khám đang trống."""
    conn.execute("DELETE FROM people WHERE id = ?", (item["id"],))
    left = conn.execute("SELECT COUNT(*) FROM people WHERE campaign_id = ?", (item["campaign_id"],)).fetchone()[0]
    if not left:
        return delete_campaign(conn, item["campaign_id"])
    conn.execute("UPDATE campaigns SET n_total = n_total - 1, n_scored = n_scored - ? WHERE id = ?", (int(bool(item["ok"])), item["campaign_id"]))
    refresh_plan(conn, item["campaign_id"])


def illnesses(engine: PredictionEngine, profile: Mapping[str, Any], explanation: Any = None, source: Any = None) -> list[tuple[str, float]]:
    """Bệnh của một hồ sơ để kể trên cơ thể 3D: (khoá câu chuyện, phần góp vào con số), mạnh trước yếu sau; đã từng đột quỵ và rung nhĩ, nếu có, đứng đầu."""
    explanation = explanation or engine.explain(profile)
    return mechanism.present_stories(health(profile, source), {item.feature: item.contribution for item in explanation.contributions})


# --- Thước ngưỡng -----------------------------------------------------------------------------
# Mọi trang vẽ con số trên cùng một cây thước: hai ngưỡng luôn nằm ở cùng một chỗ, nên người dùng nhìn là biết
# một người (hay cả đợt khám) đứng ở đâu so với tiêu chí mời khám.
RULER_SCREENING = 40.0    # vị trí (%) của ngưỡng sàng lọc trên thước
RULER_HIGH = 70.0         # vị trí (%) của ngưỡng nhóm Cao
RULER_CAP = 0.5           # con số ứng với đầu phải của thước
RULER_BINS = 20           # số ô khi vẽ phân bố của cả đợt (ranh giới ô trùng với hai ngưỡng)


def ruler_position(risk: Any, screening: Any, high: Any) -> float:
    """Vị trí (0-100) của một con số trên thước ngưỡng. Cả ba tham số là tỉ lệ (0,032), không phải phần trăm.

    Ba đoạn có độ rộng cố định: Thấp 40%, Cần lưu ý 30%, Cao 30%. Trong hai đoạn đầu con số chạy đều giữa hai
    mốc; trong đoạn Cao chạy theo thang log từ ngưỡng Cao tới ``RULER_CAP``. Thước chỉ để so với ngưỡng, không
    phải trục tỉ lệ đều.
    """
    try:
        risk, screening, high = float(risk), float(screening), float(high)
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(risk) or not 0 < screening < high:
        return 0.0
    risk = max(0.0, risk)
    if risk < screening:
        return round(RULER_SCREENING * risk / screening, 2)
    if risk < high:
        return round(RULER_SCREENING + (RULER_HIGH - RULER_SCREENING) * (risk - screening) / (high - screening), 2)
    top = max(RULER_CAP, high * 1.05)
    share = min(1.0, math.log(risk / high) / math.log(top / high))
    return round(RULER_HIGH + (100.0 - RULER_HIGH) * share, 2)


def risk_histogram(conn: sqlite3.Connection, campaign_id: int, screening: Any, high: Any) -> list[dict[str, Any]]:
    """Số người của đợt khám theo từng ô của thước ngưỡng; rỗng khi chưa ai được chấm."""
    counts = [0] * RULER_BINS
    rows = conn.execute("SELECT risk FROM people WHERE campaign_id = ? AND ok = 1 AND risk IS NOT NULL", (campaign_id,))
    for (risk,) in rows:
        position = ruler_position(risk / 100.0, screening, high)       # cột risk lưu theo phần trăm
        counts[min(RULER_BINS - 1, int(position / 100.0 * RULER_BINS))] += 1
    if not any(counts):
        return []
    top, width = max(counts), 100.0 / RULER_BINS
    bars = []
    for index, n in enumerate(counts):
        middle = (index + 0.5) * width
        band = BAND_LOW if middle < RULER_SCREENING else BAND_MODERATE if middle < RULER_HIGH else BAND_HIGH
        bars.append({"left": round(index * width, 3), "width": round(width, 3), "n": n,
                     "height": round(n / top * 100.0, 1) if n else 0.0, "band": band})
    return bars


def band_summary(counts: dict[str, int]) -> list[tuple[str, str, int]]:
    """(khoá nhóm, nhãn, số người) theo thứ tự Cao → Cần lưu ý → Thấp."""
    return [(band, BAND_LABELS[band], counts[band]) for band in (BAND_HIGH, BAND_MODERATE, BAND_LOW)]


DEMO_FILE = "danh-sach-thu-50-nguoi.csv"
DEMO_SLOTS = 10            # đợt thử 50 người chỉ có 10 suất: thấy ngay vạch "hết suất" và người chưa có suất


def demo_upload(engine: PredictionEngine, rows: int = 50) -> tuple[str, bytes]:
    """Tệp thử: 50 hồ sơ mẫu đi kèm phần mềm, kèm cột mã nhân viên và họ tên giả định."""
    frame = batch.demo_frame(engine, rows, working_age=True).rename(columns={batch.ID_TEMPLATE_COLUMN: "Mã nhân viên"})
    frame.insert(1, "Họ tên", [f"Nhân viên thử {index:02d}" for index in range(1, len(frame) + 1)])
    return DEMO_FILE, frame.to_csv(index=False).encode("utf-8-sig")
