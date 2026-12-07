"""Chấm điểm hàng loạt: một bảng nhiều hồ sơ (CSV/Excel) -> bảng kết quả.

Dùng chung lược đồ, mô hình và phép giải thích với màn hình một hồ sơ, nên cùng một
hồ sơ cho cùng một con số dù đi qua ứng dụng web, dòng lệnh hay tệp CSV.

    result = score_frame(engine, read_table("ho_so.csv"))
    write_result(result, "ho_so_ket_qua.xlsx", engine)

Mọi dòng của tệp gốc đều có mặt trong kết quả, đúng thứ tự: dòng hợp lệ có nguy cơ,
nhóm nguy cơ và các yếu tố ảnh hưởng chính; dòng lỗi có ghi chú nói rõ cần sửa gì.
Dữ liệu chỉ được xử lý trên máy đang chạy - không có lời gọi mạng nào ở đây.
"""

from __future__ import annotations

import io
import math
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from datetime import date
from typing import Any, Iterable, Mapping

import numpy as np
import pandas as pd

from . import __version__, guidelines
from .formatting import pct, signed_pp, vi_number
from .prediction_engine import BAND_LABELS, BAND_ORDER, PredictionEngine, out_of_training_range
from .schema import (
    FEATURE_NAMES,
    FEATURES,
    SAMPLE_PROFILES,
    ProfileError,
    coerce_frame,
    consistency_issues,
    fold_text,
    format_value,
    parse_value,
)

MAX_ROWS = 20_000     # giới hạn một lần chấm (phần giải thích mất khoảng 2 ms mỗi hồ sơ)
TOP_FACTORS = 3       # số yếu tố tăng / giảm được nêu cho mỗi hồ sơ

STATUS_OK, STATUS_ERROR = "ok", "error"
ID_TEMPLATE_COLUMN = "ma_ho_so"

# Khoá nội bộ của các cột kết quả -> tiêu đề tiếng Việt khi xuất tệp.
VI_HEADERS = {
    "row": "Dòng",
    "risk_percent": "Nguy cơ (%)",
    "band": "Nhóm nguy cơ",
    "flagged": "Vượt ngưỡng sàng lọc",
    "percentile": "Cao hơn (% hồ sơ tham chiếu)",
    "top_increase": "Yếu tố làm tăng nguy cơ (điểm %)",
    "top_decrease": "Yếu tố làm giảm nguy cơ (điểm %)",
    "status": "Trạng thái",
    "note": "Ghi chú",
}
_VI_STATUS = {STATUS_OK: "Đã chấm", STATUS_ERROR: "Lỗi"}
_VI_FLAG = {True: "Có", False: "Không"}

DISCLAIMER = (
    "Kết quả do một mô hình học thuật ước tính từ 10 thông tin cơ bản; dùng để tham khảo và sắp xếp "
    "ưu tiên, không phải chẩn đoán y khoa và không thay thế đánh giá của bác sĩ."
)

# Tên cột thường gặp ngoài tên gốc của bộ dữ liệu và nhãn tiếng Việt trong lược đồ.
_EXTRA_ALIASES = {
    "sex": "gender",
    "huyet ap": "hypertension",
    "cao huyet ap": "hypertension",
    "tim mach": "heart_disease",
    "hon nhan": "ever_married",
    "married": "ever_married",
    "cong viec": "work_type",
    "nghe nghiep": "work_type",
    "residence": "Residence_type",
    "cu tru": "Residence_type",
    "glucose": "avg_glucose_level",
    "avg glucose": "avg_glucose_level",
    "duong huyet": "avg_glucose_level",
    "chi so bmi": "bmi",
    "chi so khoi co the": "bmi",
    "duong huyet luc doi": "avg_glucose_level",
    "khu vuc lam viec": "work_type",
    "noi o": "Residence_type",
    "smoking": "smoking_status",
    "hut thuoc la": "smoking_status",
}
_COLUMN_LOOKUP = {
    **_EXTRA_ALIASES,
    **{fold_text(feature.label): name for name, feature in FEATURES.items()},
    **{fold_text(name): name for name in FEATURE_NAMES},
}


class BatchError(ValueError):
    """Không chấm được cả tệp (sai định dạng, thiếu cột, quá nhiều dòng...)."""


# --- Kết quả -----------------------------------------------------------------
@dataclass(frozen=True)
class BatchResult:
    """Bảng kết quả theo đúng thứ tự dòng của tệp gốc; cột kết quả dùng khoá nội bộ."""

    table: pd.DataFrame
    explained: bool

    @property
    def scored(self) -> pd.DataFrame:
        return self.table[self.table["status"] == STATUS_OK]

    @property
    def errors(self) -> pd.DataFrame:
        """Các dòng lỗi kèm lý do - đủ để người dùng mở tệp gốc và sửa."""
        failed = self.table[self.table["status"] == STATUS_ERROR]
        return failed[["row", "note"]].rename(columns=VI_HEADERS).reset_index(drop=True)

    @property
    def n_total(self) -> int:
        return len(self.table)

    @property
    def n_scored(self) -> int:
        return len(self.scored)

    @property
    def n_errors(self) -> int:
        return self.n_total - self.n_scored

    @property
    def n_flagged(self) -> int:
        return int(self.scored["flagged"].astype(bool).sum())

    @property
    def band_counts(self) -> dict[str, int]:
        counts = self.scored["band"].value_counts()
        return {band: int(counts.get(band, 0)) for band in BAND_ORDER}

    @property
    def mean_risk(self) -> float:
        """Nguy cơ trung bình (0..1) của các hồ sơ đã chấm; NaN nếu không có hồ sơ nào."""
        return float(self.scored["risk_percent"].mean() / 100) if self.n_scored else float("nan")

    def export(self, headers: str = "vi", sort: bool = False) -> pd.DataFrame:
        """Bảng để ghi ra tệp. ``headers="vi"``: tiêu đề và giá trị tiếng Việt cho người đọc;
        ``headers="en"``: giữ khoá nội bộ (low/moderate/high, True/False) cho máy đọc."""
        if headers not in ("vi", "en"):
            raise ValueError("headers phải là 'vi' hoặc 'en'.")
        frame = self.table.copy()
        if sort:
            frame = frame.sort_values("risk_percent", ascending=False, na_position="last", kind="stable")
        if headers == "vi":
            frame["band"] = frame["band"].map(BAND_LABELS)
            frame["flagged"] = frame["flagged"].map(_VI_FLAG)
            frame["status"] = frame["status"].map(_VI_STATUS)
            frame = frame.rename(columns=VI_HEADERS)
        return frame.reset_index(drop=True)

    def summary_lines(self) -> list[str]:
        """Vài dòng tóm tắt tiếng Việt (dùng cho dòng lệnh và trang ghi chú của tệp Excel)."""
        lines = [f"Đã chấm {self.n_scored} trên {self.n_total} hồ sơ."]
        if self.n_scored:
            counts = self.band_counts
            lines.append(
                "Theo nhóm nguy cơ: "
                + ", ".join(f"{BAND_LABELS[band]} {counts[band]}" for band in reversed(BAND_ORDER))
                + f". Vượt ngưỡng sàng lọc: {self.n_flagged} hồ sơ."
            )
            lines.append(f"Nguy cơ ước tính trung bình: {pct(self.mean_risk)}.")
        if self.n_errors:
            lines.append(f"{self.n_errors} dòng không chấm được - xem cột \"{VI_HEADERS['note']}\".")
        return lines


# --- Đọc tệp -----------------------------------------------------------------
def read_table(source: str | Path | bytes, name: str | None = None) -> pd.DataFrame:
    """Đọc CSV (tự nhận dấu phân cách , ; hoặc tab) hoặc Excel (.xlsx).

    ``source`` là đường dẫn hoặc nội dung tệp; khi là nội dung, ``name`` cho biết phần mở rộng.
    """
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.is_file():
            raise BatchError(f"Không tìm thấy tệp: {path}")
        name, data = path.name, path.read_bytes()
    else:
        data = bytes(source)
    suffix = Path(name or "").suffix.lower()
    try:
        if suffix in (".xlsx", ".xlsm"):
            return _keep_text(pd.read_excel(io.BytesIO(data)), pd.read_excel(io.BytesIO(data), dtype=str))
        if suffix in ("", ".csv", ".txt", ".tsv"):
            for encoding in ("utf-8-sig", "cp1258", "latin-1"):
                try:
                    return _keep_text(
                        pd.read_csv(io.BytesIO(data), sep=None, engine="python", encoding=encoding),
                        pd.read_csv(io.BytesIO(data), sep=None, engine="python", encoding=encoding, dtype=str))
                except UnicodeDecodeError:
                    continue
    except (pd.errors.ParserError, pd.errors.EmptyDataError, ValueError, OSError, KeyError, zipfile.BadZipFile) as error:
        raise BatchError(f"Không đọc được tệp {name or ''}: {error}") from error
    raise BatchError(f"Định dạng '{suffix}' chưa được hỗ trợ. Hãy dùng tệp .csv hoặc .xlsx.")


def _keep_text(frame: pd.DataFrame, as_text: pd.DataFrame) -> pd.DataFrame:
    """Cột không dùng để chấm (mã nhân viên, số điện thoại...) giữ nguyên chữ như trong tệp, kể cả số 0 ở đầu."""
    if list(frame.columns) != list(as_text.columns) or len(frame) != len(as_text):
        return frame
    for column in frame.columns:
        if resolve_column(column) is None:
            frame[column] = as_text[column]
    return frame


_UNIT_SUFFIX = re.compile(r"\s*(\(.*?\)|\[.*?\]|\b(?:mmol/l|mmol l|mmol|mg/dl|mg dl|kg/m2)\b)\s*")


def resolve_column(text: Any) -> str | None:
    """Tên cột / tên yếu tố do người dùng gõ -> tên đặc trưng chuẩn (None nếu không nhận ra).

    Bỏ qua đơn vị ghi kèm, ví dụ "Đường huyết (mmol/L)" hay "BMI [kg/m2]".
    """
    folded = fold_text(text)
    if folded in _COLUMN_LOOKUP:
        return _COLUMN_LOOKUP[folded]
    return _COLUMN_LOOKUP.get(" ".join(_UNIT_SUFFIX.sub(" ", folded).split()))


# Đường huyết: tệp có thể ghi theo mmol/L (1 mmol/L = 18 mg/dL, như biểu mẫu "Chấm một người").
MMOL_TO_MG = 18


def _number(value: Any) -> float | None:
    """Số trong một ô (nhận dấu phẩy thập phân); None nếu ô không phải một số."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float, np.integer, np.floating)):
        number = float(value)
    elif isinstance(value, str):
        text = value.strip()
        text = text.replace(",", ".") if "," in text and "." not in text else text
        try:
            number = float(text)
        except ValueError:
            return None
    else:
        return None
    return number if math.isfinite(number) else None


def _short(number: float) -> str:
    """5.6 -> '5,6'; 100.8 -> '100,8'; 6.0 -> '6'."""
    return vi_number(number, 2).rstrip("0").rstrip(",")


def glucose_in_mg(value: Any, mmol_column: bool = False) -> tuple[Any, str]:
    """Đổi một ô đường huyết ghi theo mmol/L sang mg/dL. Trả về (giá trị, ghi chú cho người dùng).

    Đổi khi tiêu đề cột ghi mmol, hoặc khi giá trị dưới 40 mà nhân 18 ra một mức hợp lệ
    (dưới 40 mg/dL thì không thể là đường huyết của người còn tỉnh táo, nên chỉ có thể là mmol/L).
    """
    number = _number(value)
    if number is None:
        return value, ""
    glucose = FEATURES["avg_glucose_level"]
    converted = round(number * MMOL_TO_MG, 1)
    in_range = glucose.minimum <= converted <= glucose.maximum
    if mmol_column and not in_range:
        raise ProfileError(
            f"Cột đường huyết ghi theo mmol/L, giá trị phải nằm trong khoảng "
            f"{_short(math.ceil(glucose.minimum / MMOL_TO_MG * 10) / 10)}-"
            f"{_short(math.floor(glucose.maximum / MMOL_TO_MG * 10) / 10)} mmol/L "
            f"({glucose.minimum:g}-{glucose.maximum:g} mg/dL), nhận được: {value!r}."
        )
    if mmol_column or (number < glucose.minimum and in_range):
        return converted, f"Đường huyết {_short(number)} mmol/L đã đổi thành {_short(converted)} mg/dL."
    return value, ""


def match_columns(columns: Iterable[Any]) -> dict[str, Any]:
    """Tên đặc trưng -> tên cột thực tế trong tệp (so khớp không phân biệt hoa/thường, dấu)."""
    mapping: dict[str, Any] = {}
    for column in columns:
        feature = resolve_column(column)
        if feature is not None and feature not in mapping:
            mapping[feature] = column
    missing = [name for name in FEATURE_NAMES if name not in mapping]
    if missing:
        listed = ", ".join(f"{name} ({FEATURES[name].label})" for name in missing)
        raise BatchError(
            f"Tệp thiếu cột: {listed}. Tải tệp mẫu để xem đủ {len(FEATURE_NAMES)} cột cần có."
        )
    return mapping


# --- BMI từ chiều cao và cân nặng ---------------------------------------------
_HEIGHT_COLUMNS = {"chieu cao", "cao", "height"}
_WEIGHT_COLUMNS = {"can nang", "can", "weight"}


def _plain_name(column: Any) -> str:
    return " ".join(_UNIT_SUFFIX.sub(" ", fold_text(column)).split())


def bmi_from(height: Any, weight: Any) -> float | None:
    """BMI từ chiều cao (cm, hoặc m nếu nhỏ hơn 3) và cân nặng (kg); None nếu thiếu hoặc vô lý."""
    height, weight = _number(height), _number(weight)
    if height is None or weight is None:
        return None
    metres = height if height < 3 else height / 100
    if not (1.0 <= metres <= 2.3 and 25 <= weight <= 300):
        return None
    return round(weight / metres ** 2, 1)


def fill_bmi(frame: pd.DataFrame) -> pd.DataFrame:
    """Tệp có cột Chiều cao và Cân nặng: tính BMI cho những dòng chưa có BMI (thêm cột BMI nếu tệp không có)."""
    height = next((column for column in frame.columns if _plain_name(column) in _HEIGHT_COLUMNS), None)
    weight = next((column for column in frame.columns if _plain_name(column) in _WEIGHT_COLUMNS), None)
    if height is None or weight is None:
        return frame
    frame = frame.copy()
    target = next((column for column in frame.columns if resolve_column(column) == "bmi"), None)
    if target is None:
        target = VI_TEMPLATE_HEADERS["bmi"]
        frame[target] = None
    frame[target] = frame[target].astype(object)
    for index in frame.index:
        current = frame.at[index, target]
        if current is None or (isinstance(current, float) and math.isnan(current)) or str(current).strip() == "":
            computed = bmi_from(frame.at[index, height], frame.at[index, weight])
            if computed is not None:
                frame.at[index, target] = computed
    return frame


# --- Tuổi từ năm sinh hoặc ngày sinh ---------------------------------------------
_BIRTH_YEAR_COLUMNS = {"nam sinh", "birth year", "year of birth"}
_BIRTH_DATE_COLUMNS = {"ngay sinh", "ngay thang nam sinh", "date of birth", "dob", "birthday"}


def fill_age(frame: pd.DataFrame, today: date | None = None) -> pd.DataFrame:
    """Tệp không có cột Tuổi nhưng có Năm sinh hoặc Ngày sinh: thêm cột Tuổi (tính đến hôm nay)."""
    if any(resolve_column(column) == "age" for column in frame.columns):
        return frame
    today = today or date.today()
    year_column = next((column for column in frame.columns if _plain_name(column) in _BIRTH_YEAR_COLUMNS), None)
    date_column = next((column for column in frame.columns if _plain_name(column) in _BIRTH_DATE_COLUMNS), None)
    if year_column is None and date_column is None:
        return frame
    frame = frame.copy()
    ages: list[Any] = []
    if date_column is not None:
        born = pd.to_datetime(frame[date_column], dayfirst=True, errors="coerce")
        for moment, raw in zip(born, frame[date_column]):
            if pd.isna(moment):
                year = _number(raw)       # ô chỉ ghi năm
                ages.append(today.year - int(year) if year is not None and 1900 <= year <= today.year else None)
            else:
                ages.append(today.year - moment.year - ((today.month, today.day) < (moment.month, moment.day)))
    else:
        for raw in frame[year_column]:
            year = _number(raw)
            ages.append(today.year - int(year) if year is not None and 1900 <= year <= today.year else None)
    frame["Tuổi"] = pd.Series(ages, index=frame.index, dtype=object)
    return frame


# --- Huyết áp đo được (không bắt buộc) ------------------------------------------
# Phần mềm KHÔNG dùng trị số này để xếp thứ tự; chỉ dùng để chỉ ra người có số đo cao cần đo lại.
_SBP_COLUMNS = {"huyet ap tam thu", "ha tam thu", "tam thu", "sbp", "systolic"}
_DBP_COLUMNS = {"huyet ap tam truong", "ha tam truong", "tam truong", "dbp", "diastolic"}
_BP_COLUMNS = {"huyet ap do", "huyet ap do duoc", "chi so huyet ap", "so do huyet ap", "blood pressure", "bp",
               "huyet ap", "ha"}
_BP_PAIR = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*/\s*(\d+(?:[.,]\d+)?)")
BP_READING_COLUMN = "Chỉ số huyết áp"


def _is_reading(value: Any) -> bool:
    return isinstance(value, str) and _BP_PAIR.match(value) is not None


def split_bp_column(frame: pd.DataFrame) -> pd.DataFrame:
    """Cột tên "Huyết áp" mà ô ghi dạng 130/80 là SỐ ĐO: đổi tên để không bị đọc thành mục có/không tăng huyết áp."""
    renames = {}
    for column in frame.columns:
        if resolve_column(column) == "hypertension":
            values = frame[column].dropna()
            if len(values) and sum(_is_reading(value) for value in values) > len(values) / 2:
                renames[column] = BP_READING_COLUMN if BP_READING_COLUMN not in frame.columns else f"{column} (số đo)"
    return frame.rename(columns=renames) if renames else frame
BP_HIGH = (140, 90)   # mmHg; cùng mốc với định nghĩa tăng huyết áp trong nghiên cứu INTERSTROKE


def _pressure(value: Any, low: float, high: float) -> float | None:
    number = _number(value)
    return number if number is not None and low <= number <= high else None


def measured_bp(row: Mapping[str, Any]) -> tuple[float | None, float | None]:
    """(tâm thu, tâm trương) đọc từ các cột huyết áp của một dòng; None nếu không có hoặc vô lý."""
    systolic = diastolic = None
    for column, value in row.items():
        name = _plain_name(column)
        if name in _SBP_COLUMNS:
            systolic = _pressure(value, 60, 300)
        elif name in _DBP_COLUMNS:
            diastolic = _pressure(value, 30, 200)
        elif (name in _BP_COLUMNS or name.endswith("so do")) and _is_reading(value):
            first, second = _BP_PAIR.match(value).groups()
            systolic, diastolic = _pressure(first, 60, 300), _pressure(second, 30, 200)
            if systolic is None or diastolic is None:      # một nửa vô lý thì bỏ cả cặp, không giữ nửa còn lại
                systolic = diastolic = None
    return systolic, diastolic


def bp_is_high(systolic: float | None, diastolic: float | None) -> bool:
    return (systolic is not None and systolic >= BP_HIGH[0]) or (diastolic is not None and diastolic >= BP_HIGH[1])


# --- Chấm điểm ---------------------------------------------------------------
def _factor_text(profile: dict[str, Any], contributions: np.ndarray, top_k: int) -> tuple[str, str]:
    """Các yếu tố đẩy nguy cơ lên / kéo xuống mạnh nhất của một hồ sơ, dạng một dòng chữ.

    Chỉ nêu yếu tố đi đúng hướng khuyến cáo y khoa (xem ``guidelines.shown_as_reason``): không nêu hôn
    nhân, công việc, nơi ở, giá trị bỏ trống, hay đường huyết cao "kéo nguy cơ xuống".
    """
    def describe(index: int) -> str:
        name = FEATURE_NAMES[index]
        return f"{FEATURES[name].label} ({format_value(name, profile[name])}): {signed_pp(contributions[index])}"

    def shown(index: int) -> bool:
        name = FEATURE_NAMES[index]
        return guidelines.shown_as_reason(name, profile[name], float(contributions[index]))

    order = np.argsort(contributions)
    up = [i for i in order[::-1] if contributions[i] > 0 and shown(i)][:top_k]
    down = [i for i in order if contributions[i] < 0 and shown(i)][:top_k]
    return "; ".join(map(describe, up)), "; ".join(map(describe, down))


MISSING_BMI = ("Thiếu BMI: hãy bổ sung, hoặc thêm hai cột Chiều cao (cm) và Cân nặng (kg) để phần mềm tự tính "
               "(BMI = cân nặng kg chia bình phương chiều cao m; ví dụ 65 kg, 1,65 m là 23,9). Chưa xếp hạng người này vì điền tạm một BMI sẽ làm sai thứ tự mời khám.")


def _blank_bmi(profile: dict[str, Any]) -> bool:
    value = profile.get("bmi")
    return isinstance(value, float) and math.isnan(value)


def _row_note(profile: dict[str, Any]) -> str:
    notes = []
    outside = out_of_training_range(profile)
    if outside:
        labels = ", ".join(FEATURES[name].label for name in outside)
        notes.append(f"Nằm ngoài khoảng phần mềm đã học: {labels}; kết quả kém tin cậy hơn.")
    if _blank_bmi(profile):
        notes.append("BMI bỏ trống: kết quả chỉ là tạm tính (mô hình điền tạm một BMI trung bình, có thể đẩy "
                     "người này lên hoặc xuống trong danh sách); nên bổ sung BMI rồi chấm lại.")
    return " ".join(notes)


def score_frame(
    engine: PredictionEngine,
    frame: pd.DataFrame,
    *,
    explain: bool = True,
    top_k: int = TOP_FACTORS,
    require_bmi: bool = False,
) -> BatchResult:
    """Chấm mọi dòng của ``frame``. Dòng không hợp lệ được giữ lại kèm lý do, không làm hỏng cả tệp.

    ``require_bmi`` (web doanh nghiệp): dòng bỏ trống BMI không được chấm mà ghi "Thiếu BMI", vì một BMI
    điền tạm làm lệch thứ tự mời khám. Mặc định (ứng dụng Streamlit, dòng lệnh) vẫn chấm tạm và ghi chú.
    """
    if frame.empty:
        raise BatchError("Tệp không có dòng dữ liệu nào.")
    if len(frame) > MAX_ROWS:
        raise BatchError(
            f"Tệp có {len(frame)} dòng, vượt giới hạn {MAX_ROWS} dòng mỗi lần. Hãy tách thành nhiều tệp."
        )
    frame = fill_bmi(fill_age(split_bp_column(frame.reset_index(drop=True))))
    mapping = match_columns(frame.columns)
    used = set(mapping.values())
    reserved = set(VI_HEADERS) | set(VI_HEADERS.values())   # chấm lại tệp kết quả cũ: thay cột kết quả
    extra = [column for column in frame.columns if column not in used and str(column) not in reserved]

    raw = frame[[mapping[name] for name in FEATURE_NAMES]].to_numpy(dtype=object)
    mmol_column = "mmol" in fold_text(mapping["avg_glucose_level"])
    profiles: list[dict[str, Any] | None] = []
    notes: list[str] = []
    for values in raw:
        profile, problems, converted = {}, [], ""
        for name, value in zip(FEATURE_NAMES, values):
            try:
                if name == "avg_glucose_level":
                    value, converted = glucose_in_mg(value, mmol_column)
                profile[name] = parse_value(name, value)
            except ProfileError as error:
                problems.append(str(error))
        problems = problems or consistency_issues(profile)
        if require_bmi and _blank_bmi(profile):
            problems.append(MISSING_BMI)
        profiles.append(None if problems else profile)
        notes.append(" ".join(problems) if problems else " ".join(filter(None, (converted, _row_note(profile)))))

    valid = [index for index, profile in enumerate(profiles) if profile is not None]
    count = len(frame)
    table = pd.DataFrame({"row": np.arange(2, count + 2)})    # dòng 1 của tệp là tiêu đề
    for column in extra:
        table[column] = frame[column].to_numpy()
    for position, name in enumerate(FEATURE_NAMES):           # dòng hợp lệ: giá trị đã chuẩn hoá
        table[name] = [raw[i, position] if profiles[i] is None else profiles[i][name] for i in range(count)]

    risk = np.full(count, np.nan)
    percentile = np.full(count, np.nan)
    band = np.full(count, None, dtype=object)
    flagged = np.full(count, None, dtype=object)
    increase = np.full(count, "", dtype=object)
    decrease = np.full(count, "", dtype=object)
    if valid:
        features = coerce_frame(pd.DataFrame([profiles[i] for i in valid], columns=FEATURE_NAMES))
        proba = engine.predict_proba_frame(features)
        risk[valid] = np.round(proba * 100, 1)
        percentile[valid] = [round(engine.percentile(p)) for p in proba]
        band[valid] = [engine.risk_band(p) for p in proba]
        flagged[valid] = [bool(p >= engine.thresholds["screening"]) for p in proba]
        if explain:
            contributions, _ = engine.explainer.shap_values(features)
            for index, row in zip(valid, contributions):
                increase[index], decrease[index] = _factor_text(profiles[index], row, top_k)

    table["risk_percent"] = risk
    table["band"] = band
    table["flagged"] = flagged
    table["percentile"] = percentile
    if explain:
        table["top_increase"] = increase
        table["top_decrease"] = decrease
    table["status"] = [STATUS_ERROR if profile is None else STATUS_OK for profile in profiles]
    table["note"] = notes
    return BatchResult(table=table, explained=explain)


# --- Ghi tệp -----------------------------------------------------------------
def to_csv_bytes(result: BatchResult, headers: str = "vi", sort: bool = False) -> bytes:
    """CSV UTF-8 có BOM để Excel hiển thị đúng tiếng Việt."""
    return result.export(headers, sort).to_csv(index=False).encode("utf-8-sig")


def info_rows(result: BatchResult, engine: PredictionEngine, now: datetime | None = None) -> list[tuple[str, str]]:
    """Ngữ cảnh cần đi kèm một bảng kết quả: mô hình, ngưỡng, ý nghĩa các nhóm, lưu ý."""
    meta, cuts = engine.metadata, engine.thresholds
    now = now or datetime.now()
    rates = engine.band_rates
    rows = [
        ("Công cụ", f"Stroke Risk Explainer {__version__}"),
        ("Mô hình", str(meta.get("model_label", "không rõ"))),
        ("Ngày huấn luyện", str(meta.get("trained_on", "không rõ"))),
        ("Thời điểm chấm", now.strftime("%d/%m/%Y %H:%M")),
        ("Tóm tắt", " ".join(result.summary_lines())),
        ("Nhóm Thấp", f"Nguy cơ dưới {pct(cuts['screening'])} (dưới ngưỡng sàng lọc)."),
        ("Nhóm Cần lưu ý", f"Nguy cơ từ {pct(cuts['screening'])} đến dưới {pct(cuts['high'])}."),
        ("Nhóm Cao", f"Nguy cơ từ {pct(cuts['high'])} trở lên."),
    ]
    if all(band in rates for band in BAND_ORDER):
        rows.append((
            "Tần suất đột quỵ thật trên tập kiểm thử",
            "; ".join(f"{BAND_LABELS[band]}: {pct(float(rates[band]))}" for band in BAND_ORDER),
        ))
    rows.append((
        "Cách đọc cột yếu tố",
        "Mỗi yếu tố kèm số điểm phần trăm mà nó cộng vào (+) hoặc trừ đi (−) so với nguy cơ trung bình "
        "của nhóm tham chiếu, tính bằng SHAP.",
    ))
    rows.append(("Lưu ý", DISCLAIMER))
    return rows


def to_excel_bytes(
    result: BatchResult,
    engine: PredictionEngine,
    headers: str = "vi",
    sort: bool = False,
    now: datetime | None = None,
) -> bytes:
    """Tệp .xlsx gồm trang "Kết quả" (cố định tiêu đề, có bộ lọc) và trang "Ghi chú"."""
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    exported = result.export(headers, sort)
    info = pd.DataFrame(info_rows(result, engine, now), columns=["Mục", "Nội dung"])
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        exported.to_excel(writer, sheet_name="Kết quả", index=False)
        info.to_excel(writer, sheet_name="Ghi chú", index=False)
        sheet = writer.sheets["Kết quả"]
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for index, column in enumerate(exported.columns, start=1):
            longest = max([len(str(column))] + [len(str(value)) for value in exported[column].head(200)])
            sheet.column_dimensions[get_column_letter(index)].width = min(max(longest + 2, 8), 60)
        notes = writer.sheets["Ghi chú"]
        notes.column_dimensions["A"].width = 38
        notes.column_dimensions["B"].width = 110
        for row in notes.iter_rows(min_row=2):
            row[0].font = Font(bold=True)
            row[1].alignment = Alignment(wrap_text=True, vertical="top")
    return buffer.getvalue()


def write_result(
    result: BatchResult,
    path: str | Path,
    engine: PredictionEngine,
    headers: str = "vi",
    sort: bool = False,
) -> Path:
    """Ghi kết quả ra ``path``; định dạng theo phần mở rộng (.xlsx hoặc .csv)."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        data = to_excel_bytes(result, engine, headers, sort)
    elif suffix == ".csv":
        data = to_csv_bytes(result, headers, sort)
    else:
        raise BatchError(f"Tệp kết quả phải có đuôi .xlsx hoặc .csv, nhận được: '{path.name}'.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


# --- Tệp mẫu và hướng dẫn cột --------------------------------------------------
def template_frame() -> pd.DataFrame:
    """Tệp mẫu: đủ 10 cột bắt buộc và một cột mã hồ sơ tuỳ ý, điền sẵn ba hồ sơ ví dụ."""
    frame = pd.DataFrame(list(SAMPLE_PROFILES.values()), columns=FEATURE_NAMES)
    frame.insert(0, ID_TEMPLATE_COLUMN, [f"HS{index:03d}" for index in range(1, len(frame) + 1)])
    return frame


def template_frame_vi(id_header: str = "Mã nhân viên") -> pd.DataFrame:
    """Tệp mẫu tiếng Việt: tên cột và giá trị như người làm nhân sự, y tế vẫn ghi; đọc lại được nguyên vẹn."""
    names = list(SAMPLE_PROFILES)
    rows = []
    for index, profile in enumerate(SAMPLE_PROFILES.values(), start=1):
        row: dict[str, Any] = {id_header: f"NV{index:03d}", "Họ tên": f"Ví dụ {index} (xoá dòng này)"}
        for name in FEATURE_NAMES:
            feature = FEATURES[name]
            header = feature.label if feature.kind != "numeric" or name == "age" else VI_TEMPLATE_HEADERS[name]
            row[header] = profile[name] if feature.kind == "numeric" else format_value(name, profile[name])
        rows.append(row)
    assert len(rows) == len(names)
    return pd.DataFrame(rows)


VI_TEMPLATE_HEADERS = {"avg_glucose_level": "Đường huyết lúc đói (mg/dL)", "bmi": "BMI (kg/m²)"}


def template_excel_bytes(id_header: str = "Mã nhân viên") -> bytes:
    """Tệp mẫu .xlsx tiếng Việt: cột chọn sẵn giá trị (danh sách thả xuống) và một trang hướng dẫn."""
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    frame = template_frame_vi(id_header)
    guide = pd.DataFrame(
        [{"Cột": id_header + ", Họ tên", "Cách ghi": "Tuỳ ý; được giữ nguyên khi xuất kết quả. Có thể thêm cột khác."}]
        + [{"Cột": frame.columns[2 + position],
            "Cách ghi": (f"Số từ {FEATURES[name].minimum:g} đến {FEATURES[name].maximum:g}"
                         + ("; ghi theo mmol/L cũng được, phần mềm tự đổi" if name == "avg_glucose_level" else "")
                         + ("; bắt buộc, hoặc để trống và thêm hai cột Chiều cao (cm), Cân nặng (kg) để phần mềm tự tính" if name == "bmi" else "")
                         if FEATURES[name].kind == "numeric"
                         else "Chọn trong ô: " + ", ".join(_choices(name)))}
           for position, name in enumerate(FEATURE_NAMES)]
        + [{"Cột": "Ba dòng ví dụ", "Cách ghi": "Xoá trước khi tải lên."}])
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        frame.to_excel(writer, sheet_name="Danh sách", index=False)
        guide.to_excel(writer, sheet_name="Hướng dẫn", index=False)
        sheet = writer.sheets["Danh sách"]
        sheet.freeze_panes = "A2"
        for index, column in enumerate(frame.columns, start=1):
            letter = get_column_letter(index)
            sheet.column_dimensions[letter].width = max(len(str(column)) + 4, 16)
            name = resolve_column(column)
            if name and FEATURES[name].kind != "numeric":
                rule = DataValidation(type="list", formula1='"' + ",".join(_choices(name)) + '"', allow_blank=True)
                rule.error, rule.errorTitle = "Hãy chọn một giá trị trong danh sách.", "Giá trị chưa đúng"
                sheet.add_data_validation(rule)
                rule.add(f"{letter}2:{letter}{MAX_ROWS + 1}")
        notes = writer.sheets["Hướng dẫn"]
        notes.column_dimensions["A"].width = 34
        notes.column_dimensions["B"].width = 100
        for row in notes.iter_rows(min_row=2):
            row[0].font = Font(bold=True)
            row[1].alignment = Alignment(wrap_text=True, vertical="top")
    return buffer.getvalue()


def _choices(name: str) -> list[str]:
    """Giá trị cho ô chọn sẵn của một cột (nhãn tiếng Việt; bỏ 'Trẻ em' vì danh sách là nhân viên)."""
    if name in ("hypertension", "heart_disease"):
        return ["Không", "Có"]
    return [label for value, label in FEATURES[name].options.items() if value != "children"]


def template_csv_bytes() -> bytes:
    return template_frame().to_csv(index=False).encode("utf-8-sig")


def column_guide(bmi_required: bool = False) -> pd.DataFrame:
    """Bảng tra cứu: mỗi cột nghĩa là gì và nhận những giá trị nào (sinh từ lược đồ).

    ``bmi_required``: web doanh nghiệp không chấm dòng thiếu BMI (xem ``score_frame``).
    """
    rows = []
    for name, feature in FEATURES.items():
        if feature.kind == "numeric":
            allowed = f"Số từ {feature.minimum:g} đến {feature.maximum:g} ({feature.unit})"
            if name == "avg_glucose_level":
                allowed += "; giá trị ghi theo mmol/L (khoảng 2,3-22,2) được tự đổi sang mg/dL"
            if name == "bmi" and bmi_required:
                allowed += ("; bắt buộc (dòng thiếu BMI chưa được xếp hạng), hoặc thêm hai cột Chiều cao (cm) và "
                            "Cân nặng (kg) để phần mềm tự tính")
            elif feature.nullable:
                allowed += "; có thể bỏ trống"
        elif name in ("hypertension", "heart_disease"):
            allowed = "0 = Không; 1 = Có (cũng nhận Có/Không)"
        else:
            allowed = "; ".join(f"{value} = {label}" for value, label in feature.options.items())
            if name == "ever_married":
                allowed += " (cũng nhận Có/Không, 1/0)"
            if name == "smoking_status":
                allowed += "; bỏ trống = Không rõ; cũng nhận Có (đang hút), Không (chưa bao giờ hút); đã bỏ thuốc ghi Đã bỏ"
            if name == "work_type":
                allowed += "; nhân viên của doanh nghiệp ghi Khu vực tư nhân (cũng nhận Văn phòng, Công nhân)"
        rows.append({"Cột": name, "Ý nghĩa": feature.label, "Giá trị hợp lệ": allowed})
    return pd.DataFrame(rows)


WORKING_AGE = (18, 65)


def demo_frame(engine: PredictionEngine, rows: int = 50, working_age: bool = False) -> pd.DataFrame:
    """Một bảng hồ sơ có sẵn (lấy từ quần thể tham chiếu của mô hình) để xem thử tính năng.

    ``working_age``: chỉ lấy người 18 đến 65 tuổi, cho đợt thử của doanh nghiệp (danh sách nhân viên).
    """
    frame = engine.background[FEATURE_NAMES]
    if working_age:
        frame = frame[frame["age"].between(*WORKING_AGE)]
    frame = frame.head(rows).reset_index(drop=True)
    frame.insert(0, ID_TEMPLATE_COLUMN, [f"MAU{index:03d}" for index in range(1, len(frame) + 1)])
    return frame
