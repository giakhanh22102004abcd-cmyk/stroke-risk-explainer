"""Chấm điểm hàng loạt: một bảng nhiều hồ sơ (CSV/Excel) -> bảng kết quả.

Dùng chung lược đồ, mô hình và phép giải thích với màn hình một hồ sơ, nên cùng một
hồ sơ cho cùng một con số dù đi qua web, dòng lệnh hay tệp CSV.

    result = score_frame(engine, read_table("ho_so.csv"), environment={"pm25": 25, "no2": 20})
    write_result(result, "ho_so_ket_qua.xlsx", engine)

Tệp đầu vào là phiếu khám sức khỏe định kỳ như doanh nghiệp vẫn có, không phải bảng 19 cột của mô hình:

* Chỉ Tuổi (hoặc Năm sinh / Ngày sinh) và Giới tính là bắt buộc.
* BMI: cột BMI, hoặc Chiều cao + Cân nặng, hoặc bỏ trống (mô hình tự điền mức ở giữa).
* Tăng huyết áp, Đái tháo đường, Mỡ máu cao: ô chẩn đoán đã điền thì dùng; để trống thì suy ra từ số đo
  (huyết áp, đường huyết lúc đói / HbA1c, cholesterol toàn phần) nếu tệp có.
* Các bệnh nền khác để trống hoặc không có cột: coi là "Không" và báo một lần ở mức tệp (``notices``).
* Môi trường sống: cột riêng từng dòng nếu có, nếu không thì số khai chung cho cả đợt (``environment``),
  nếu không nữa thì để trống.
* Tiền sử đột quỵ: không phải đầu vào của mô hình. Ai được tệp ghi là đã từng đột quỵ thì đứng đầu danh sách mời,
  không xét theo con số (con số chỉ đo mức *giống* người từng đột quỵ, nên không nói thêm gì cho họ).

Mọi dòng của tệp gốc đều có mặt trong kết quả, đúng thứ tự: dòng hợp lệ có nguy cơ,
nhóm nguy cơ và các yếu tố ảnh hưởng chính; dòng lỗi có ghi chú nói rõ cần sửa gì.
Dữ liệu chỉ được xử lý trên máy đang chạy - không có lời gọi mạng nào ở đây.
"""

from __future__ import annotations

import csv
import io
import math
import re
import unicodedata
import zipfile
from dataclasses import dataclass, replace
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Mapping

import numpy as np
import pandas as pd
from pandas.api.types import is_datetime64_any_dtype, is_numeric_dtype

from . import __version__, config, guidelines, history, layout
from .formatting import pct, signed_pp, so, vi_number
from .prediction_engine import BAND_LABELS, BAND_ORDER, PredictionEngine, out_of_training_range, shown_percent
from .schema import (
    BINARY_FEATURES,
    ENVIRONMENT_FEATURES,
    FEATURE_NAMES,
    FEATURES,
    INDIVIDUAL_FEATURES,
    SAMPLE_PROFILES,
    ProfileError,
    coerce_frame,
    consistency_issues,
    fold_text,
    format_value,
    is_blank,
    parse_value,
)
from .support import is_rare, rare_note

MAX_ROWS = 20_000     # giới hạn một lần chấm (phần giải thích mất khoảng 2 ms mỗi hồ sơ)
SPARE_ROWS = 1_000    # đọc thêm chừng này, vì trong tệp có dòng trống và dòng tên phòng ban không tính là người
TOP_FACTORS = 3       # số yếu tố tăng / giảm được nêu cho mỗi hồ sơ

STATUS_OK, STATUS_ERROR = "ok", "error"
ID_TEMPLATE_COLUMN = "ma_ho_so"

# Hai cột duy nhất tệp bắt buộc phải có (Tuổi có thể thay bằng Năm sinh / Ngày sinh).
REQUIRED_COLUMNS = ("age", "gender")
# Bệnh nền không có mức "Không rõ": ô để trống (hoặc tệp không có cột) được coi là "Không" - không ghi nhận bệnh.
ASSUMED_NO_FEATURES = tuple(
    name for name, feature in FEATURES.items()
    if feature.kind == "categorical" and feature.blank is None and name not in REQUIRED_COLUMNS
)

# Khoá nội bộ của các cột kết quả -> tiêu đề tiếng Việt khi xuất tệp.
VI_HEADERS = {
    "row": "Dòng",
    "risk_percent": "Nguy cơ (%)",
    "band": "Nhóm nguy cơ",
    "flagged": "Vượt ngưỡng sàng lọc",
    "percentile": "Cao hơn (% hồ sơ tham chiếu)",
    "prior_stroke": "Đã từng đột quỵ",
    guidelines.AFIB: "Có rung nhĩ",
    "in_plan": "Trong diện mời khám",
    "top_increase": "Yếu tố làm tăng nguy cơ (điểm %)",
    "top_decrease": "Yếu tố làm giảm nguy cơ (điểm %)",
    "status": "Trạng thái",
    "note": "Ghi chú",
}
_VI_STATUS = {STATUS_OK: "Đã chấm", STATUS_ERROR: "Lỗi"}
_VI_FLAG = {True: "Có", False: "Không"}

DISCLAIMER = (
    f"Kết quả do phần mềm ước tính từ {len(FEATURE_NAMES)} thông tin về sức khỏe, lối sống và môi trường sống; dùng "
    "để tham khảo và sắp xếp ưu tiên, không phải chẩn đoán y khoa và không thay thế đánh giá của bác sĩ. Phần mềm "
    "được xây dựng từ dữ liệu khảo sát người trưởng thành ở Hoa Kỳ và chưa được kiểm chứng trên dữ liệu Việt Nam."
)

# Tiêu đề tiếng Việt của tệp mẫu cho các cột không lấy nhãn trong lược đồ (BMI và các số đo của phiếu khám).
VI_TEMPLATE_HEADERS = {
    "bmi": "BMI (kg/m²)",
    "height": "Chiều cao (cm)",
    "weight": "Cân nặng (kg)",
    "systolic": "Huyết áp tâm thu (mmHg)",
    "diastolic": "Huyết áp tâm trương (mmHg)",
    "glucose": "Đường huyết lúc đói (mmol/L)",
    "cholesterol": "Cholesterol toàn phần (mmol/L)",
}
# Tên các cột số đo trong tệp mẫu CSV dùng khoá tiếng Anh (cùng kiểu với tên đặc trưng của lược đồ).
TEMPLATE_KEYS = {
    "systolic": "systolic_bp",
    "diastolic": "diastolic_bp",
    "glucose": "fasting_glucose_mmol_l",
    "cholesterol": "total_cholesterol_mmol_l",
}

# Tên cột thường gặp ngoài tên đặc trưng và nhãn tiếng Việt trong lược đồ (đã bỏ dấu, chữ thường).
# "Bệnh tim" / heart_disease là cột của lược đồ cũ (v1): nay được đọc thành Bệnh mạch vành.
_ALIASES: dict[str, tuple[str, ...]] = {
    "age": ("so tuoi",),
    "gender": ("sex", "gioi", "phai", "nam/nu", "nam / nu"),
    "bmi": ("chi so bmi", "chi so khoi co the", "chi so khoi"),
    "hypertension": ("huyet ap", "cao huyet ap", "tien su tang huyet ap", "benh tang huyet ap", "tha",
                     "high blood pressure"),
    "high_cholesterol": ("mo mau", "roi loan mo mau", "roi loan lipid mau", "roi loan lipid", "tang mo mau",
                         "mau nhiem mo", "cholesterol cao", "tang cholesterol"),
    "diabetes": ("tieu duong", "benh tieu duong", "benh dai thao duong", "tien su dai thao duong", "dtd"),
    "heart_attack": ("nhoi mau co tim", "tien su nhoi mau co tim", "da tung nhoi mau co tim", "nmct",
                     "myocardial infarction"),
    "coronary_disease": ("mach vanh", "benh tim thieu mau cuc bo", "thieu mau co tim", "dau that nguc",
                         "coronary heart disease", "chd", "angina",
                         "heart disease", "benh tim", "benh tim mach", "tim mach"),
    "kidney_disease": ("benh than", "suy than", "suy than man", "benh than man tinh", "than man", "ckd",
                       "chronic kidney disease"),
    "copd": ("phoi tac nghen", "benh phoi tac nghen", "benh phoi man tinh", "khi phe thung", "viem phe quan man",
             "viem phe quan man tinh"),
    "depression": ("tram cam", "benh tram cam"),
    "smoking_status": ("smoking", "smoker", "hut thuoc la", "tinh trang hut thuoc", "thuoc la"),
    "heavy_drinking": ("ruou bia", "ruou", "bia ruou", "uong ruou", "uong ruou bia", "uong nhieu ruou bia",
                       "lam dung ruou", "lam dung ruou bia", "alcohol", "drinking"),
    "physical_activity": ("van dong", "tap the duc", "the duc", "the duc the thao", "the thao", "tap luyen",
                          "hoat dong the luc", "exercise"),
    "pm25": ("pm2.5", "pm 2.5", "pm2,5", "bui min", "nong do pm2.5", "nong do bui min"),
    "ozone": ("o3", "ozon"),
    "no2": ("nito dioxit", "nitrogen dioxide", "nong do no2"),
    "unhealthy_days": ("ngay o nhiem", "so ngay o nhiem", "ti le ngay o nhiem", "ty le ngay o nhiem",
                       "ti le ngay khong khi xau", "ty le ngay khong khi xau"),
    # Không nhận "Nhiệt độ" trơn: trong phiếu khám đó là thân nhiệt.
    "temperature": ("nhiet do trung binh", "nhiet do moi truong", "nhiet do khong khi", "nhiet do ngoai troi"),
}
_COLUMN_LOOKUP = {
    **{alias: name for name, aliases in _ALIASES.items() for alias in aliases},
    **{fold_text(feature.label): name for name, feature in FEATURES.items()},
    **{fold_text(name): name for name in FEATURE_NAMES},
}


class BatchError(ValueError):
    """Không chấm được cả tệp (sai định dạng, thiếu cột, quá nhiều dòng...)."""


# --- Kết quả -----------------------------------------------------------------
@dataclass(frozen=True)
class BatchResult:
    """Bảng kết quả theo đúng thứ tự dòng của tệp gốc; cột kết quả dùng khoá nội bộ.

    ``notices``: các câu tiếng Việt ở mức tệp, nói những gì phần mềm đã tự quy ước khi đọc tệp (cột bệnh nền
    vắng mặt được coi là "Không", chẩn đoán suy ra từ số đo, số đo môi trường lấy từ đâu và có nằm trong khoảng
    mô hình đã học không). Giao diện cần hiện các câu này cạnh kết quả.
    """

    table: pd.DataFrame
    explained: bool
    notices: tuple[str, ...] = ()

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
            frame = frame.loc[self.priority_order()]
        if headers == "vi":
            frame["band"] = frame["band"].map(BAND_LABELS)
            for column in ("flagged", "prior_stroke", guidelines.AFIB, "in_plan"):
                if column in frame.columns:
                    frame[column] = frame[column].map(_VI_FLAG)
            frame["status"] = frame["status"].map(_VI_STATUS)
            frame = frame.rename(columns=VI_HEADERS)
        return frame.reset_index(drop=True)

    def priority_order(self) -> pd.Index:
        """Thứ tự mời khám: người đã từng đột quỵ, người có rung nhĩ, rồi con số từ cao xuống thấp; dòng lỗi ở cuối."""
        keys = pd.DataFrame({"risk": self.table["risk_percent"]}, index=self.table.index)
        for column in ("prior_stroke", guidelines.AFIB):
            keys[column] = self.table[column].eq(True) if column in self.table.columns else False
        return keys.sort_values(["prior_stroke", guidelines.AFIB, "risk"], ascending=False, na_position="last", kind="stable").index

    def with_slots(self, slots: int) -> "BatchResult":
        """Bản sao có thêm cột ``in_plan``: ai được mời khi chỉ có ``slots`` suất khám chuyên sâu."""
        if slots < 1:
            raise BatchError("Số suất khám phải là một số nguyên từ 1 trở lên.")
        scored = [index for index in self.priority_order() if self.table.at[index, "status"] == STATUS_OK]
        chosen = set(scored[:slots])
        table = self.table.copy()
        flags = [index in chosen if table.at[index, "status"] == STATUS_OK else None for index in table.index]
        table.insert(table.columns.get_loc("flagged") + 1, "in_plan", pd.Series(flags, index=table.index, dtype=object))
        return replace(self, table=table)

    def headline_lines(self) -> list[str]:
        """Số hồ sơ đã chấm, số hồ sơ theo nhóm, nguy cơ trung bình, số dòng lỗi."""
        lines = [f"Đã chấm {so(self.n_scored)} trên {so(self.n_total)} hồ sơ."]
        if self.n_scored:
            counts = self.band_counts
            lines.append(
                "Theo nhóm nguy cơ: "
                + ", ".join(f"{BAND_LABELS[band]} {so(counts[band])}" for band in reversed(BAND_ORDER))
                + f". Vượt ngưỡng sàng lọc: {so(self.n_flagged)} hồ sơ."
            )
            lines.append(f"Nguy cơ ước tính trung bình: {pct(self.mean_risk)}.")
        if "in_plan" in self.table.columns:
            planned = self.table["in_plan"].eq(True)
            waiting = int((self.table["flagged"].eq(True) & ~planned).sum())
            lines.append(f"{so(planned.sum())} người được mời khám chuyên sâu, từ trên xuống theo thứ tự ưu tiên."
                         + (f" Còn {so(waiting)} người vượt ngưỡng chưa có suất." if waiting else ""))
        if self.n_errors:
            lines.append(f"{so(self.n_errors)} dòng không chấm được - xem cột \"{VI_HEADERS['note']}\".")
        return lines

    def summary_lines(self) -> list[str]:
        """Tóm tắt tiếng Việt cho dòng lệnh và trang ghi chú của tệp Excel: các con số, rồi các ghi chú ở mức tệp."""
        return self.headline_lines() + list(self.notices)


# --- Đọc tệp -----------------------------------------------------------------
TOO_LONG = f"Tệp có hơn {so(MAX_ROWS)} dòng, vượt giới hạn mỗi lần. Hãy tách thành nhiều tệp."
ROW = "dòng trong tệp"          # tên chỉ mục của bảng đọc bằng read_table: số dòng thật của từng người, để báo lỗi đúng chỗ
ONE_SHEET = "Chỉ đọc trang tính"   # câu này được đưa lên đầu trang đợt khám: có thể cả một bộ phận chưa được đọc
_OLE = b"\xd0\xcf\x11\xe0"      # tệp .xls kiểu cũ, và tệp .xlsx đặt mật khẩu


def read_table(source: str | Path | bytes, name: str | None = None) -> pd.DataFrame:
    """Đọc CSV (tự nhận dấu phân cách , ; hoặc tab) hoặc Excel (.xlsx).

    ``source`` là đường dẫn hoặc nội dung tệp; khi là nội dung, ``name`` cho biết phần mở rộng.

    Bảng không cần bắt đầu ở dòng 1 hay ở trang tính đầu: xem ``layout``. Chỉ mục của kết quả là số dòng thật trong tệp;
    ``attrs["layout"]`` là các câu nói phần mềm đã đọc từ đâu và bỏ qua dòng nào.
    """
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.is_file():
            raise BatchError(f"Không tìm thấy tệp: {path}")
        name, data = path.name, path.read_bytes()
    else:
        data = bytes(source)
    suffix = Path(name or "").suffix.lower()
    # Chỉ đọc quá giới hạn một ít: một tệp nhỏ mà rất nhiều dòng không bắt máy chủ phân tích hết trước khi bị từ chối.
    # Còn dòng chưa đọc thì ``_people`` từ chối cả tệp; đọc hết mà vẫn quá số người thì score_frame từ chối.
    limit = MAX_ROWS + SPARE_ROWS
    zipped = data.startswith(b"PK")                                     # nội dung mới là Excel thật; đuôi tệp có khi bị đổi tay
    if suffix in (".xls", ".xlsx", ".xlsm") and not zipped:             # .xls do phần mềm bệnh viện xuất ra thường là trang web hay chữ đổi đuôi
        raise BatchError("Tệp đang đặt mật khẩu nên không mở được. Mở bằng Excel, bỏ mật khẩu, lưu lại rồi tải lên." if suffix != ".xls" and data.startswith(_OLE) else
                         "Đây chưa phải tệp Excel kiểu mới. Mở bằng Excel, chọn Lưu thành, kiểu .xlsx, rồi tải lại.")
    try:
        if zipped and suffix in (".xls", ".xlsx", ".xlsm", "", ".csv", ".txt", ".tsv"):
            _check_unpacked_size(data)
            with pd.ExcelFile(io.BytesIO(data)) as book:
                top = {sheet: book.parse(sheet, header=None, dtype=str, nrows=layout.SEARCH + 3).to_numpy(dtype=object).tolist() for sheet in book.sheet_names[:12]}
                lists = {sheet: found for sheet, rows in top.items() if (found := layout.find(rows, _column_kind))}
                sheet = next(iter(lists), book.sheet_names[0])
                found, how = lists.get(sheet), {"nrows": limit, **_skipped(lists.get(sheet))}
                frame = _people(_keep_text(book.parse(sheet, **how), book.parse(sheet, dtype=str, **how)), found, "" if sheet == book.sheet_names[0] else sheet)
                if len(lists) > 1:                                      # không để ai bị sót mà không ai biết
                    others = ", ".join(f'"{name}"' for name in list(lists)[1:])
                    frame.attrs["layout"] = [f'{ONE_SHEET} "{sheet}". Trang {others} cũng có danh sách: hãy gộp vào một trang, hoặc tải thành đợt riêng.',
                                             *frame.attrs["layout"]]
                return frame
        if suffix in ("", ".csv", ".txt", ".tsv"):
            if data.startswith((b"\xff\xfe", b"\xfe\xff")):      # "Unicode Text" của Excel: UTF-16 có BOM
                encodings: tuple[str, ...] = ("utf-16",)
            else:
                data = data.replace(b"\x00", b"")                 # byte NUL lạc trong tệp xuất từ phần mềm khác
                encodings = ("utf-8-sig", "cp1258", "latin-1")
            for encoding in encodings:
                try:
                    content = unicodedata.normalize("NFC", data.decode(encoding))     # cp1258 và máy Mac tách dấu khỏi chữ
                    content = content.replace("\r\n", "\n").replace("\r", "\n")       # máy Mac đời cũ xuống dòng bằng một mình \r
                except UnicodeDecodeError:
                    continue
                found, separator = _find_in_text(content)
                how = {"sep": separator, "engine": "python", "nrows": limit, **_skipped(found)}
                if found:
                    how["skip_blank_lines"] = False                     # dòng trống vẫn được đếm, để số dòng khớp với tệp
                return _people(_keep_text(pd.read_csv(io.StringIO(content), **how), pd.read_csv(io.StringIO(content), dtype=str, **how)), found)
            raise ValueError("chữ trong tệp bị hỏng")
    except BatchError:
        raise
    except Exception as error:                                          # tệp hỏng làm pandas và openpyxl ném đủ loại lỗi, kể cả TypeError
        raise BatchError(f"Không đọc được tệp {name or ''}: tệp hỏng hoặc sai kiểu. Mở bằng Excel, chọn Lưu thành, kiểu .xlsx, rồi tải lại. "
                         f"Chi tiết: {error}") from error
    raise BatchError(f"Định dạng '{suffix}' chưa được hỗ trợ. Hãy dùng tệp .csv hoặc .xlsx.")


def _column_kind(column: str) -> str | None:
    """Một tên cột là tuổi (kể cả năm sinh, ngày sinh), giới tính, cột khác phần mềm biết, hay không biết."""
    feature = resolve_column(column)
    if feature in REQUIRED_COLUMNS:
        return feature
    plain = _plain_name(column)
    if plain in _BIRTH_YEAR_COLUMNS or plain in _BIRTH_DATE_COLUMNS:
        return layout.AGE
    return layout.KNOWN if feature or plain in _SBP_COLUMNS | _DBP_COLUMNS | _BP_COLUMNS | _HEIGHT_COLUMNS | _WEIGHT_COLUMNS else None


def _find_in_text(content: str) -> tuple[layout.Layout | None, str | None]:
    """Dòng tiêu đề và dấu phân cách của một tệp chữ. Không thấy thì để pandas tự đoán dấu phân cách như trước."""
    top = "".join(content.splitlines(keepends=True)[:4 * layout.SEARCH])
    for separator in (",", ";", "\t", "|"):
        try:
            rows = [row for row, _ in zip(csv.reader(io.StringIO(top), delimiter=separator), range(layout.SEARCH + 3))]
        except csv.Error:
            continue
        if found := layout.find(rows, _column_kind):
            return found, separator
    return None, None


def _skipped(found: layout.Layout | None) -> dict[str, Any]:
    """Những dòng phải bỏ khi đọc: phần trên tiêu đề, và phần giữa tiêu đề với người đầu tiên."""
    return {} if found is None else {"skiprows": [*range(found.top), *range(found.top + 1, found.data)], "header": 0}


def _people(frame: pd.DataFrame, found: layout.Layout | None, sheet: str = "") -> pd.DataFrame:
    """Đặt tên cột đã ghép, gộp hai cột Nam và Nữ, bỏ những dòng không phải một người, và ghi số dòng thật vào chỉ mục."""
    if len(frame) >= MAX_ROWS + SPARE_ROWS:                             # còn dòng chưa đọc: thà từ chối còn hơn bỏ sót người
        raise BatchError(TOO_LONG)
    if found is None:
        frame.index = pd.RangeIndex(2, len(frame) + 2, name=ROW)
        return frame
    if found.data > 1 or found.pair:
        names = [found.names[at] if at < len(found.names) else "" for at in range(frame.shape[1])]
        used = [bool(name) or frame.iloc[:, at].notna().any() for at, name in enumerate(names)]                 # cột không tên mà trống thì bỏ
        names = [name or str(column) for name, column in zip(names, frame.columns)]
        frame.columns = [name if names.index(name) == at else f"{name}.{names[:at].count(name)}" for at, name in enumerate(names)]
        if found.pair is None:
            frame = frame.loc[:, used]
    frame.index = pd.RangeIndex(found.data + 1, found.data + 1 + len(frame), name=ROW)
    if found.pair:
        frame = _one_gender_column(frame, *found.pair)
    kinds = [_column_kind(str(column)) for column in frame.columns]
    ages, sexes = (frame.iloc[:, kinds.index(kind)] for kind in (layout.AGE, layout.GENDER))
    drop, told, gap = [], [], False
    for number, row, years, sex in zip(frame.index, frame.to_numpy(dtype=object).tolist(), map(layout.text, ages), map(layout.text, sexes)):
        if not any(map(layout.text, row)):
            drop.append(number)
            gap = True
        elif words := layout.not_a_person(row, any(map(str.isdigit, years)), _is_gender(sex), gap):
            drop.append(number)
            told.append(f'dòng {number} "{words}"')
        else:
            gap = False
    frame = frame.drop(index=drop)
    said = []
    if sheet or found.top:
        where = f"tiêu đề bảng ở dòng {found.top + 1}" if found.top else ""
        said.append(f'Đọc trang tính "{sheet}"{", " + where if where else ""}.' if sheet else f"{where.capitalize()} của tệp.")
    if told:
        said.append(f"Bỏ qua {so(len(told))} dòng không phải một người: {', '.join(told[:4])}{' và các dòng tương tự' if len(told) > 4 else ''}.")
    frame.attrs["layout"] = said
    return frame


def _is_gender(cell: str) -> bool:
    try:
        return bool(cell) and parse_value("gender", cell) is not None
    except ProfileError:
        return False


def _one_gender_column(frame: pd.DataFrame, male: int, female: int) -> pd.DataFrame:
    """Phiếu Việt Nam hay ghi giới tính bằng cách chọn cột: đánh dấu, hoặc viết luôn năm sinh, vào cột Nam hay cột Nữ."""
    marked = lambda cell: "" if layout.text(cell).casefold() in ("0", "0.0", "không", "-") else layout.text(cell)  # noqa: E731
    pairs = [(marked(a), marked(b)) for a, b in zip(frame.iloc[:, male], frame.iloc[:, female])]
    label = str(frame.columns[male]).removesuffix(" Nam")
    rest = frame.drop(columns=[frame.columns[male], frame.columns[female]])
    rest["Giới tính"] = [None if bool(a) == bool(b) else "Nam" if a else "Nữ" for a, b in pairs]
    if _column_kind(label) == layout.AGE:
        rest[label] = pd.Series([(a or b) if bool(a) != bool(b) else None for a, b in pairs], index=rest.index, dtype=object)
    return rest


MAX_UNPACKED_BYTES = 200 * 1024 * 1024   # tệp .xlsx là tệp nén; giải nén quá mức này thì từ chối


def _check_unpacked_size(data: bytes) -> None:
    """Từ chối tệp .xlsx mà nội dung giải nén quá lớn (một tệp vài trăm KB có thể nở thành nhiều GB)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            unpacked = sum(item.file_size for item in archive.infolist())
    except zipfile.BadZipFile:
        return                                   # để pandas báo lỗi "không đọc được tệp" như cũ
    if unpacked > MAX_UNPACKED_BYTES:
        raise BatchError("Tệp Excel quá lớn khi mở ra. Hãy tách danh sách thành nhiều tệp, mỗi tệp tối đa "
                         f"{so(MAX_ROWS)} dòng.")


def _keep_text(frame: pd.DataFrame, as_text: pd.DataFrame) -> pd.DataFrame:
    """Cột không dùng để chấm (mã nhân viên, số điện thoại...) giữ nguyên chữ như trong tệp, kể cả số 0 ở đầu."""
    if list(frame.columns) != list(as_text.columns) or len(frame) != len(as_text):
        return frame
    for column in frame.columns:
        if resolve_column(column) is None:
            frame[column] = as_text[column]
    return frame


_UNIT_SUFFIX = re.compile(r"\s*(\(.*?\)|\[.*?\]|\b(?:mmol/l|mmol l|mmol|mg/dl|mg dl|kg/m2|mmhg|cm|kg)\b)\s*")


def resolve_column(text: Any) -> str | None:
    """Tên cột / tên yếu tố do người dùng gõ -> tên đặc trưng chuẩn (None nếu không nhận ra).

    Bỏ qua đơn vị ghi kèm, ví dụ "BMI [kg/m2]" hay "Bụi mịn PM2.5 (µg/m³)". Cột số đo của phiếu khám (huyết áp,
    đường huyết, cholesterol, chiều cao, cân nặng) không phải đặc trưng nên trả về None; chúng được nhận theo
    tên ở bước chấm.
    """
    folded = fold_text(text)
    if folded in _COLUMN_LOOKUP:
        return _COLUMN_LOOKUP[folded]
    return _COLUMN_LOOKUP.get(" ".join(_UNIT_SUFFIX.sub(" ", folded).split()))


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


def match_columns(columns: Iterable[Any]) -> dict[str, Any]:
    """Tên đặc trưng -> tên cột thực tế trong tệp (so khớp không phân biệt hoa/thường, dấu).

    Chỉ Tuổi và Giới tính là bắt buộc; đặc trưng nào tệp không có cột thì vắng mặt trong kết quả và được xử lý
    theo quy ước bỏ trống ở :func:`score_frame`.
    """
    mapping: dict[str, Any] = {}
    for column in columns:
        feature = resolve_column(column)
        if feature is not None and feature not in mapping:
            mapping[feature] = column
    missing = [name for name in REQUIRED_COLUMNS if name not in mapping]
    if missing:
        if any(re.search(r"\w\?|\?\w", str(column)) for column in columns):
            raise BatchError("Tệp này đã mất chữ có dấu: những chữ ấy thành dấu ? khi lưu. Trong Excel, chọn Lưu thành, kiểu .xlsx hoặc CSV UTF-8, rồi tải lại.")
        listed = ", ".join(f"{name} ({FEATURES[name].label})" for name in missing)
        raise BatchError(
            f"Tệp thiếu cột: {listed}. Tuổi (hoặc Năm sinh, Ngày sinh) và Giới tính là hai cột bắt buộc; "
            "tải tệp mẫu để xem các cột nên có."
        )
    return mapping


@lru_cache(maxsize=4096)
def _plain_name(column: Any) -> str:
    """Tên cột đã bỏ dấu, chữ thường, bỏ đơn vị ghi kèm: "Huyết áp tâm thu (mmHg)" -> "huyet ap tam thu"."""
    return " ".join(_UNIT_SUFFIX.sub(" ", fold_text(column)).replace(",", " ").split())


def _find_column(columns: Iterable[Any], names: set[str]) -> Any | None:
    return next((column for column in columns if _plain_name(column) in names), None)


# --- BMI từ chiều cao và cân nặng ---------------------------------------------
_HEIGHT_COLUMNS = {"chieu cao", "cao", "height"}
_WEIGHT_COLUMNS = {"can nang", "can", "weight"}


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
    height = _find_column(frame.columns, _HEIGHT_COLUMNS)
    weight = _find_column(frame.columns, _WEIGHT_COLUMNS)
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
_BIRTH_DATE_COLUMNS = {"ngay sinh", "ngay thang nam sinh", "date of birth", "birth date", "dob", "birthday"}


_ISO_DATE = re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[ T].*)?")
_DAY_FIRST_DATE = re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})")


def _birth_date(raw: Any, today: date | None = None) -> date | None:
    """Ngày sinh trong một ô, đọc riêng từng ô (một cột có thể trộn 15/03/1975, 1975-03-15 và 03/15/1975).

    Ngày/tháng/năm là cách ghi mặc định; chỉ khi số thứ hai lớn hơn 12 mới hiểu là tháng/ngày/năm. Năm hai chữ số
    lớn hơn năm hiện tại (hai chữ số cuối) thuộc thế kỷ 20. Ô chỉ có năm trả về None (xử lý riêng ở ``fill_age``).
    """
    if isinstance(raw, (datetime, pd.Timestamp)):
        return None if pd.isna(raw) else raw.date()
    if isinstance(raw, date):
        return raw
    text = str(raw).strip()
    match = _ISO_DATE.fullmatch(text)
    if match:
        year, month, day = (int(part) for part in match.groups())
    else:
        match = _DAY_FIRST_DATE.fullmatch(text)
        if not match:
            return None
        day, month, year = (int(part) for part in match.groups())
        if month > 12 and day <= 12:
            day, month = month, day
        if year < 100:
            current = (today or date.today()).year % 100
            year += 1900 if year > current else 2000
    try:
        return date(year, month, day)
    except ValueError:
        return None


def fill_age(frame: pd.DataFrame, today: date | None = None) -> pd.DataFrame:
    """Tệp không có cột Tuổi nhưng có Năm sinh hoặc Ngày sinh: thêm cột Tuổi (tính đến hôm nay)."""
    if any(resolve_column(column) == "age" for column in frame.columns):
        return frame
    today = today or date.today()
    year_column = _find_column(frame.columns, _BIRTH_YEAR_COLUMNS)
    date_column = _find_column(frame.columns, _BIRTH_DATE_COLUMNS)
    if year_column is None and date_column is None:
        return frame
    frame = frame.copy()
    ages: list[Any] = []
    if date_column is not None:
        for raw in frame[date_column]:
            moment = _birth_date(raw, today)
            if moment is None:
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
# Trị số huyết áp không phải đầu vào của mô hình. Nó chỉ được dùng khi ô chẩn đoán Tăng huyết áp để trống
# (xem ``score_frame``); ô chẩn đoán đã điền thì số đo không làm đổi kết quả, và web dùng số đo để chỉ ra người
# đo cao mà tệp ghi không tăng huyết áp.
_SBP_COLUMNS = {"huyet ap tam thu", "ha tam thu", "tam thu", "huyet ap toi da", "sbp", "systolic", "systolic bp",
                "systolic blood pressure"}
_DBP_COLUMNS = {"huyet ap tam truong", "ha tam truong", "tam truong", "huyet ap toi thieu", "dbp", "diastolic",
                "diastolic bp", "diastolic blood pressure"}
_BP_COLUMNS = {"huyet ap do", "huyet ap do duoc", "chi so huyet ap", "so do huyet ap", "blood pressure", "bp",
               "huyet ap", "ha"}
_BP_PAIR = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*/\s*(\d+(?:[.,]\d+)?)")
BP_READING_COLUMN = "Chỉ số huyết áp"
BP_HIGH = (140, 90)   # mmHg; cùng mốc với định nghĩa tăng huyết áp trong nghiên cứu INTERSTROKE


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


def _pressure(value: Any, low: float, high: float) -> float | None:
    number = _number(value)
    return number if number is not None and low <= number <= high else None


def _is_pressure_column(column: Any) -> bool:
    name = _plain_name(column)
    return name in _SBP_COLUMNS or name in _DBP_COLUMNS or name in _BP_COLUMNS or name.endswith("so do")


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


def _bp_text(systolic: float | None, diastolic: float | None) -> str:
    if systolic is not None and diastolic is not None:
        return f"{_short(systolic)}/{_short(diastolic)} mmHg"
    return f"tâm thu {_short(systolic)} mmHg" if systolic is not None else f"tâm trương {_short(diastolic)} mmHg"


# --- Tiền sử đột quỵ (không bắt buộc) --------------------------------------------
_STROKE_COLUMNS = {
    "dot quy", "dot qui", "tung dot quy", "da tung dot quy", "tien su dot quy", "tien su dot qui", "benh su dot quy",
    "tai bien", "tien su tai bien", "tai bien mach mau nao", "tien su tai bien mach mau nao", "tbmmn", "tbmmn cu",
    "tia", "thieu mau nao thoang qua", "con thieu mau nao thoang qua", "tien su dot quy hoac tia", "dot quy hoac tia",
    "stroke", "prior stroke", "previous stroke", "history of stroke", "stroke history",
}
_NO_STROKE = {"n", "no", "false", "am tinh", "binh thuong"}
_NO_STROKE_START = ("khong", "chua")          # "Không", "Không có tiền sử", "Chưa ghi nhận"...


def _is_stroke_column(column: Any) -> bool:
    return _plain_name(column) in _STROKE_COLUMNS


def _says_yes(value: Any, no_start: tuple[str, ...] = _NO_STROKE_START) -> bool:
    """Ô trống, "Không", "Chưa", 0 là không; mọi nội dung khác ("Có", "x", "2019", tên bệnh) là có."""
    if is_blank(value):
        return False
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    text = fold_text(value)
    return not (_number(value) == 0 or text in _NO_STROKE or text.startswith(no_start))


def had_stroke(row: Mapping[Any, Any]) -> bool:
    """Tệp có ghi người này đã từng đột quỵ (hoặc thiếu máu não thoáng qua) không.

    Ô nào không nói rõ là không thì hiểu là có ("nhồi máu não 2021", "2019"): thà để bác sĩ xem thừa một người còn hơn xếp
    nhầm người từng đột quỵ xuống cuối danh sách.
    """
    return any(_is_stroke_column(column) and _says_yes(value) for column, value in row.items())


STROKE_NOTE = "Tệp ghi đã từng đột quỵ: đứng đầu danh sách mời, không xét theo con số."
STROKE_TEMPLATE_HEADER = "Tiền sử đột quỵ"


# --- Rung nhĩ (không bắt buộc) ---------------------------------------------------
# Hai chỗ có thể ghi: cột riêng, hoặc cột kết luận điện tim mà phiếu khám nào cũng có.
_AFIB_COLUMNS = {"rung nhi", "co rung nhi", "tien su rung nhi", "benh rung nhi", "rung nhi, cuong nhi", "rung nhi/cuong nhi", "rung/cuong nhi", "rung cuong nhi",
                 "rung tam nhi", "atrial fibrillation", "afib", "af"}
_ECG_COLUMNS = {"dien tim", "dien tam do", "ket qua dien tim", "ket luan dien tim", "ket qua dien tam do", "ket luan dien tam do", "dien tim do", "do dien tim",
                "ecg", "ekg", "ket qua ecg", "ket luan ecg"}
_AFIB_WORDS = r"(?:rung (?:tam )?nhi|atrial fibrillation)"
_AFIB_DENIED = re.compile(r"\b(?:khong|chua|loai tru|no)(?: (?:co|thay|phat hien|ghi nhan|bi|hinh anh|dau hieu|bieu hien|evidence|of)){0,4} " + _AFIB_WORDS)
_AFIB_DOUBTED = re.compile(r"\b(?:theo doi|nghi|nghi ngo|t/d|td|co the)(?: co| la)? " + _AFIB_WORDS + "|" + _AFIB_WORDS + r" ?\?")


def _is_afib_column(column: Any) -> bool:
    return _plain_name(column) in _AFIB_COLUMNS


def _is_ecg_column(column: Any) -> bool:
    return _plain_name(column) in _ECG_COLUMNS


def has_afib(row: Mapping[Any, Any]) -> bool | None:
    """Tệp có ghi người này bị rung nhĩ không. ``None``: điện tim chỉ ghi nghi ngờ, cần bác sĩ xem lại.

    Cột riêng đọc như cột tiền sử đột quỵ. Cột điện tim là câu chữ tự do nên chỉ tính khi có đúng chữ "rung nhĩ" và không bị
    phủ định; "nhịp xoang" hay "bình thường" là không.
    """
    doubted = False
    for column, value in row.items():
        if _is_afib_column(column) and _says_yes(value, (*_NO_STROKE_START, "nhip xoang")):
            return True
        if _is_ecg_column(column) and not is_blank(value):
            text = fold_text(value)
            if not re.search(_AFIB_WORDS, text) or _AFIB_DENIED.search(text):
                continue
            if not _AFIB_DOUBTED.search(text):
                return True
            doubted = True
    return None if doubted else False


AFIB_NOTE = "Tệp ghi rung nhĩ: được mời trước, vì mô hình không biết bệnh này."
AFIB_DOUBT_NOTE = "Điện tim ghi nghi rung nhĩ: nhờ bác sĩ xem lại."
AFIB_TEMPLATE_HEADER = guidelines.AFIB_LABEL


# --- Xét nghiệm của phiếu khám (không bắt buộc) ----------------------------------
# Đường huyết và cholesterol cũng không phải đầu vào của mô hình: chỉ dùng để suy ra Đái tháo đường / Mỡ máu
# cao khi ô chẩn đoán để trống. Mốc phân loại: ADA (đường huyết lúc đói, HbA1c) và NCEP ATP III (cholesterol).
MMOL_TO_MG = 18                 # đường huyết: 1 mmol/L = 18 mg/dL
CHOLESTEROL_MMOL_TO_MG = 38.67  # cholesterol: 1 mmol/L = 38,67 mg/dL


@dataclass(frozen=True)
class Lab:
    """Một xét nghiệm ghi theo mg/dL hoặc mmol/L, và các mốc xếp mức của nó."""

    label: str                       # tên trong ghi chú
    mmol_to_mg: float
    mmol_below: float                # cột không ghi đơn vị: giá trị nhỏ hơn mức này chỉ có thể là mmol/L
    limits: tuple[float, float]      # khoảng hợp lý theo mg/dL; ngoài khoảng là nhập nhầm, không dùng
    cuts_mg: tuple[float, ...]       # mốc xếp mức theo mg/dL ...
    cuts_mmol: tuple[float, ...]     # ... và theo mmol/L (mốc quen dùng, không phải phép đổi chính xác từng số)

    def read(self, value: Any, mmol_column: bool = False) -> tuple[float, str] | None:
        """(giá trị, đơn vị) của một ô; None nếu ô không phải số hoặc ngoài khoảng hợp lý."""
        number = _number(value)
        if number is None:
            return None
        low, high = self.limits
        if mmol_column or number < self.mmol_below:
            return (number, "mmol/L") if low <= number * self.mmol_to_mg <= high else None
        return (number, "mg/dL") if low <= number <= high else None

    def grade(self, number: float, unit: str) -> int:
        """Số mốc mà giá trị đạt tới: 0 = bình thường. Xếp theo đúng đơn vị của ô, không đổi rồi mới xếp."""
        return sum(number >= cut for cut in (self.cuts_mmol if unit == "mmol/L" else self.cuts_mg))


GLUCOSE = Lab("đường huyết lúc đói", MMOL_TO_MG, 40, (40, 600), (100, 126), (5.6, 7.0))
CHOLESTEROL = Lab("cholesterol toàn phần", CHOLESTEROL_MMOL_TO_MG, 15, (50, 800), (240,), (6.2,))
HBA1C_LIMITS, HBA1C_CUTS = (3.0, 20.0), (5.7, 6.5)   # %; tiền đái tháo đường từ 5,7%, đái tháo đường từ 6,5%
_DIABETES_LEVELS = ("no", "prediabetes", "yes")

_GLUCOSE_COLUMNS = {"duong huyet", "duong huyet luc doi", "duong huyet doi", "duong mau", "duong mau luc doi",
                    "glucose", "glucose mau", "glucose luc doi", "fasting glucose", "fasting blood glucose",
                    "blood glucose", "fbg", "fpg"}
_HBA1C_COLUMNS = {"hba1c", "hb a1c", "a1c"}
_CHOLESTEROL_COLUMNS = {"cholesterol", "cholesterol toan phan", "cholesterol tp", "cholesterol mau",
                        "total cholesterol", "chol"}


def _is_mmol(column: Any) -> bool:
    return "mmol" in fold_text(column)


def _hba1c(value: Any) -> float | None:
    number = _number(value.replace("%", "") if isinstance(value, str) else value)
    return number if number is not None and HBA1C_LIMITS[0] <= number <= HBA1C_LIMITS[1] else None


# --- Đọc một dòng thành hồ sơ ----------------------------------------------------
# Nguồn của một giá trị trong hồ sơ; dùng để đếm và viết ghi chú ở mức tệp.
_GIVEN = "given"          # ô của tệp đã điền
_TOLD = "told"            # đọc từ cột Tiền sử bệnh viết tự do (history)
_DERIVED = "derived"      # ô chẩn đoán trống, suy ra từ số đo của phiếu khám
_INFERRED = "inferred"    # Bệnh mạch vành suy ra từ tiền sử nhồi máu cơ tim
_ASSUMED = "assumed"      # bệnh nền trống, coi là "Không"
_UNKNOWN = "unknown"      # biến có mức "Không rõ" để trống
_CAMPAIGN = "campaign"    # số đo môi trường khai chung cho cả đợt
_MISSING = "missing"      # ô số để trống: mô hình tự điền mức ở giữa của dữ liệu đã học

CORONARY_NOTE = "Bệnh mạch vành: ghi là Có vì hồ sơ có tiền sử nhồi máu cơ tim và ô này để trống."


def _derived_note(name: str, value: Any, evidence: str) -> str:
    return (f"{FEATURES[name].label}: ghi là {format_value(name, value)}, suy ra từ số đo {evidence} vì ô chẩn đoán "
            "để trống; cần bác sĩ xác nhận.")


def _unreadable_note(label: str, value: Any) -> str:
    return f"Không đọc được số đo {label} ({str(value).strip()!r}) nên không dùng số đo này."


def _campaign_environment(environment: Mapping[str, Any] | None) -> dict[str, float]:
    """Số đo môi trường khai chung cho cả đợt -> {tên đặc trưng: số}. Mục để trống bị bỏ qua; mục sai: BatchError."""
    if environment is None:
        return {}
    if not isinstance(environment, Mapping):
        raise BatchError("Số đo môi trường của đợt phải có dạng {tên: giá trị}, ví dụ {\"pm25\": 25}.")
    values: dict[str, float] = {}
    for key, raw in environment.items():
        name = resolve_column(key)
        if name not in ENVIRONMENT_FEATURES:
            allowed = ", ".join(f"{item} ({FEATURES[item].label})" for item in ENVIRONMENT_FEATURES)
            raise BatchError(f"'{key}' không phải một số đo môi trường. Các mục hợp lệ: {allowed}.")
        if is_blank(raw):
            continue
        try:
            values[name] = float(parse_value(name, raw))
        except ProfileError as error:
            raise BatchError(f"Số đo môi trường của đợt không hợp lệ. {error}") from error
    return values


class _Reader:
    """Đọc từng dòng của tệp thành hồ sơ đủ mọi trường.

    Thứ tự ưu tiên cho mỗi trường: ô của tệp đã điền -> số đo của phiếu khám (huyết áp, đường huyết, HbA1c,
    cholesterol) hoặc số đo môi trường của đợt -> quy ước bỏ trống của lược đồ.
    """

    def __init__(self, columns: Iterable[Any], mapping: Mapping[str, Any], campaign: Mapping[str, float]):
        columns = list(columns)
        self.mapping = dict(mapping)
        self.campaign = dict(campaign)
        self.pressure = [column for column in columns if _is_pressure_column(column)]
        self.glucose = _find_column(columns, _GLUCOSE_COLUMNS)
        self.hba1c = _find_column(columns, _HBA1C_COLUMNS)
        self.cholesterol = _find_column(columns, _CHOLESTEROL_COLUMNS)

    def read(self, record: Mapping[Any, Any], told: Mapping[str, tuple[str, str, str]] | None = None) -> tuple[dict[str, Any], list[str], list[str], dict[str, str]]:
        """(hồ sơ, lỗi của dòng, ghi chú của dòng, nguồn của từng trường). Có lỗi thì hồ sơ có thể chưa đủ trường.

        ``told``: những bệnh đọc được từ cột Tiền sử bệnh của dòng này (:func:`history.read`).
        """
        told = told or {}
        profile: dict[str, Any] = {}
        origins: dict[str, str] = {}
        problems: list[str] = []
        remarks: list[str] = []
        for name in FEATURE_NAMES:
            try:
                profile[name], origins[name], remark = self._with_history(name, record, told)
            except ProfileError as error:
                problems.append(str(error))
                continue
            if remark:
                remarks.append(remark)
        if not problems and profile["heart_attack"] == 1 and origins["coronary_disease"] == _ASSUMED:
            # Nhồi máu cơ tim là một thể của bệnh mạch vành: không để quy ước "trống = Không" tạo ra mâu thuẫn.
            profile["coronary_disease"], origins["coronary_disease"] = 1, _INFERRED
            remarks.append(CORONARY_NOTE)
        return profile, problems, remarks, origins

    def _with_history(self, name: str, record: Mapping[Any, Any], told: Mapping[str, tuple[str, str, str]]) -> tuple[Any, str, str]:
        """Cột riêng của bệnh đã điền thì dùng cột riêng; để trống thì xét cột viết tự do, rồi mới tới số đo và quy ước bỏ trống."""
        level = "prediabetes" if name == "diabetes" and "diabetes" not in told and "prediabetes" in told else name
        if level not in told:
            return self._value(name, record)
        state, words, column = told[level]
        label = FEATURES[name].label
        given = name in self.mapping and not is_blank(record[self.mapping[name]])
        if state == history.YES and not given:
            value = level if level == "prediabetes" else 1 if name in BINARY_FEATURES else "yes"
            return value, _TOLD, f'{label}: ghi là {format_value(name, value)} theo chữ "{words}" ở cột {column}.'
        value, origin, remark = self._value(name, record)
        if value in (0, "no", FEATURES[name].blank):
            doubt = f'Cột {column} ghi "{words}" ' + (f"nhưng cột {label} ghi Không" if state == history.YES else f"nên chưa coi là {label}") + ": nhờ bác sĩ xem lại."
            remark = " ".join(filter(None, (remark, doubt)))
        return value, origin, remark

    def _value(self, name: str, record: Mapping[Any, Any]) -> tuple[Any, str, str]:
        """(giá trị đã chuẩn hoá, nguồn, ghi chú) của một trường."""
        cell = record[self.mapping[name]] if name in self.mapping else None
        if not is_blank(cell):
            return parse_value(name, cell), _GIVEN, ""
        if name == "hypertension":
            return self._hypertension(record)
        if name == "diabetes":
            return self._diabetes(record)
        if name == "high_cholesterol":
            return self._high_cholesterol(record)
        if name in ASSUMED_NO_FEATURES:
            return FEATURES[name].default, _ASSUMED, ""
        if name in ENVIRONMENT_FEATURES and name in self.campaign:
            return self.campaign[name], _CAMPAIGN, ""
        value = parse_value(name, cell)                     # Tuổi, Giới tính để trống: ProfileError
        return value, _UNKNOWN if FEATURES[name].kind == "categorical" else _MISSING, ""

    def _hypertension(self, record: Mapping[Any, Any]) -> tuple[Any, str, str]:
        cells = {column: record[column] for column in self.pressure}
        systolic, diastolic = measured_bp(cells)
        if systolic is None and diastolic is None:
            written = [str(value).strip() for value in cells.values() if not is_blank(value)]
            return 0, _ASSUMED, _unreadable_note("huyết áp", "/".join(written)) if written else ""
        if not bp_is_high(systolic, diastolic):
            return 0, _DERIVED, ""
        evidence = f"huyết áp {_bp_text(systolic, diastolic)} (từ {BP_HIGH[0]}/{BP_HIGH[1]} mmHg trở lên)"
        return 1, _DERIVED, _derived_note("hypertension", 1, evidence)

    def _diabetes(self, record: Mapping[Any, Any]) -> tuple[Any, str, str]:
        grades: list[tuple[int, str]] = []
        remarks: list[str] = []
        if self.glucose is not None and not is_blank(record[self.glucose]):
            reading = GLUCOSE.read(record[self.glucose], _is_mmol(self.glucose))
            if reading is None:
                remarks.append(_unreadable_note(GLUCOSE.label, record[self.glucose]))
            else:
                grades.append((GLUCOSE.grade(*reading), f"{GLUCOSE.label} {_short(reading[0])} {reading[1]}"))
        if self.hba1c is not None and not is_blank(record[self.hba1c]):
            level = _hba1c(record[self.hba1c])
            if level is None:
                remarks.append(_unreadable_note("HbA1c", record[self.hba1c]))
            else:
                grades.append((sum(level >= cut for cut in HBA1C_CUTS), f"HbA1c {_short(level)}%"))
        if not grades:
            return "no", _ASSUMED, " ".join(remarks)
        worst = max(grade for grade, _ in grades)           # hai xét nghiệm lệch nhau: lấy mức nặng hơn
        value = _DIABETES_LEVELS[worst]
        if worst:
            evidence = " và ".join(text for grade, text in grades if grade == worst)
            remarks.append(_derived_note("diabetes", value, evidence))
        return value, _DERIVED, " ".join(remarks)

    def _high_cholesterol(self, record: Mapping[Any, Any]) -> tuple[Any, str, str]:
        blank = FEATURES["high_cholesterol"].blank
        if self.cholesterol is None or is_blank(record[self.cholesterol]):
            return blank, _UNKNOWN, ""
        reading = CHOLESTEROL.read(record[self.cholesterol], _is_mmol(self.cholesterol))
        if reading is None:
            return blank, _UNKNOWN, _unreadable_note(CHOLESTEROL.label, record[self.cholesterol])
        if not CHOLESTEROL.grade(*reading):
            return "no", _DERIVED, ""
        evidence = (f"{CHOLESTEROL.label} {_short(reading[0])} {reading[1]} (từ {_short(CHOLESTEROL.cuts_mg[0])} "
                    f"mg/dL, tức {_short(CHOLESTEROL.cuts_mmol[0])} mmol/L, trở lên)")
        return "yes", _DERIVED, _derived_note("high_cholesterol", "yes", evidence)


# --- Ghi chú ở mức tệp -------------------------------------------------------------
def _count(origins: list[dict[str, str]], names: Iterable[str], kind: str) -> dict[str, int]:
    """Tên đặc trưng -> số hồ sơ mà giá trị đến từ nguồn ``kind`` (bỏ các đặc trưng không có hồ sơ nào)."""
    counts = {name: sum(origin[name] == kind for origin in origins) for name in names}
    return {name: count for name, count in counts.items() if count}


def _listed(counts: Mapping[str, int]) -> str:
    return ", ".join(f"{FEATURES[name].label} ({so(count)} hồ sơ)" for name, count in counts.items())


def _missing_effect_text(absent: Iterable[str], effect: Mapping[str, Any] | None) -> str:
    """Câu đo mức bỏ sót khi thiếu cột bệnh nền, theo bảng ``support.missing_columns_effect`` lưu trong engine."""
    if not effect:
        return ""
    each, absent = effect.get("each", {}), [name for name in absent if name in effect.get("each", {})]
    if not absent:
        return ""
    if len(absent) == 1:
        lost = f"thiếu riêng cột {FEATURES[absent[0]].label} thì còn {pct(each[absent[0]], 0)}"
    else:                                  # mức bỏ sót cộng dồn, không cộng được từ từng cột riêng lẻ
        lost = f"thiếu cả 8 cột bệnh nền chỉ còn {pct(effect['all'], 0)}"
        if "diagnoses" in effect:
            lost = (f"thiếu nhiều cột cùng lúc thì bỏ sót cộng dồn: thiếu 5 cột nhồi máu cơ tim, bệnh mạch vành, "
                    f"bệnh thận, bệnh phổi tắc nghẽn và trầm cảm còn {pct(effect['diagnoses'], 0)}, {lost}")
    return (f" Đo trên dữ liệu kiểm định năm 2025: có đủ các cột, phần mềm tìm được {pct(effect['full'], 0)} số người "
            f"từng đột quỵ; {lost}.")


def _file_notices(profiles: list[dict[str, Any]], origins: list[dict[str, str]], outside: list[list[str]],
                  mapping: Mapping[str, Any], campaign: Mapping[str, float],
                  effect: Mapping[str, Any] | None = None, prior: int = 0, afib: int = 0, doubt: int = 0,
                  free_text: Iterable[str] = (), unsure: int = 0) -> tuple[str, ...]:
    """Những điều phần mềm đã tự quy ước khi đọc tệp, đếm trên các hồ sơ đã chấm. Viết cho người không chuyên."""
    if not profiles:
        return ()
    notices: list[str] = []
    if prior:
        notices.append(f"{so(prior)} hồ sơ được tệp ghi là đã từng đột quỵ: những người này đứng đầu danh sách mời, không "
                       "xét theo con số. Con số chỉ đo mức giống người từng đột quỵ nên không nói thêm gì cho họ; họ "
                       "cần được bác sĩ theo dõi để phòng tái phát.")
    if afib:
        notices.append(f"{so(afib)} hồ sơ được tệp ghi có rung nhĩ: những người này được mời ngay sau người đã từng đột quỵ. "
                       "Mô hình không biết bệnh này nên con số của họ thấp hơn thực tế; họ cần được khám tim mạch để xét "
                       "thuốc chống đông.")
    if doubt:
        notices.append(f"{so(doubt)} hồ sơ có điện tim ghi nghi rung nhĩ. Phần mềm chưa coi là rung nhĩ; nhờ bác sĩ xem lại những người này trước.")

    told = _count(origins, INDIVIDUAL_FEATURES, _TOLD)
    if told or unsure:
        notices.append(f"Đọc từ cột viết tự do ({', '.join(free_text)}): " + (_listed(told) if told else "không có bệnh nào ghi rõ")
                       + ". Mỗi hồ sơ có ghi chú trích đúng chữ trong tệp."
                       + (f" {so(unsure)} hồ sơ có chỗ viết chưa chắc (theo dõi, nghi, hoặc nằm sau chữ \"không\") nên chưa được tính; ghi chú ở hồ sơ nói rõ chỗ nào." if unsure else ""))

    assumed = _count(origins, ASSUMED_NO_FEATURES, _ASSUMED)
    absent = {name: count for name, count in assumed.items() if name not in mapping}
    blank = {name: count for name, count in assumed.items() if name in mapping}
    if absent:
        notices.append(
            f"Tệp không có cột {_listed(absent)}" + (f", và cột {', '.join(free_text)} cũng không nhắc tới" if free_text else "")
            + ". Phần mềm coi các hồ sơ này là \"Không\" (không ghi nhận bệnh); nếu "
            "thực tế có bệnh thì nguy cơ bị ước tính thấp hơn, nên bổ sung cột rồi chấm lại."
            + ("" if told else _missing_effect_text(absent, effect)))
    if blank:
        notices.append(f"Ô bệnh nền để trống được coi là \"Không\" (không ghi nhận bệnh): {_listed(blank)}.")

    derived = []
    rows = [profile for profile, origin in zip(profiles, origins) if origin["hypertension"] == _DERIVED]
    if rows:
        derived.append(f"Tăng huyết áp: {so(len(rows))} hồ sơ được xét theo số đo huyết áp, trong đó "
                       f"{so(sum(row['hypertension'] == 1 for row in rows))} hồ sơ từ {BP_HIGH[0]}/{BP_HIGH[1]} mmHg trở "
                       "lên được ghi là Có")
    rows = [profile for profile, origin in zip(profiles, origins) if origin["diabetes"] == _DERIVED]
    if rows:
        derived.append(f"Đái tháo đường: {so(len(rows))} hồ sơ được xét theo đường huyết lúc đói hoặc HbA1c, trong đó "
                       f"{so(sum(row['diabetes'] == 'yes' for row in rows))} hồ sơ được ghi là Có và "
                       f"{so(sum(row['diabetes'] == 'prediabetes' for row in rows))} hồ sơ là Tiền đái tháo đường")
    rows = [profile for profile, origin in zip(profiles, origins) if origin["high_cholesterol"] == _DERIVED]
    if rows:
        derived.append(f"Mỡ máu cao: {so(len(rows))} hồ sơ được xét theo cholesterol toàn phần, trong đó "
                       f"{so(sum(row['high_cholesterol'] == 'yes' for row in rows))} hồ sơ từ "
                       f"{_short(CHOLESTEROL.cuts_mg[0])} mg/dL ({_short(CHOLESTEROL.cuts_mmol[0])} mmol/L) trở lên "
                       "được ghi là Có")
    if derived:
        notices.append("Ô chẩn đoán để trống nhưng tệp có số đo nên phần mềm suy ra từ số đo. " + "; ".join(derived)
                       + ". Một lần đo không thay cho chẩn đoán của bác sĩ; hồ sơ nào được ghi là Có đều có ghi chú "
                         "ở dòng của hồ sơ đó. Số đo bình thường không có nghĩa là chưa từng mắc bệnh: người đang dùng "
                         "thuốc hạ áp, thuốc tiểu đường hay thuốc mỡ máu thường đo ra bình thường nhưng vẫn là người có "
                         "bệnh, và phần mềm sẽ xếp họ thấp hơn thực tế. Có cột chẩn đoán hoặc cột thuốc đang dùng thì "
                         "nên bổ sung vào tệp.")
    inferred = sum(origin["coronary_disease"] == _INFERRED for origin in origins)
    if inferred:
        notices.append(f"{so(inferred)} hồ sơ có tiền sử nhồi máu cơ tim mà không có thông tin về Bệnh mạch vành: phần "
                       "mềm ghi Bệnh mạch vành là Có, vì nhồi máu cơ tim là một thể của bệnh mạch vành.")

    unknown = _count(origins, INDIVIDUAL_FEATURES, _UNKNOWN)
    if unknown:
        notices.append("Không có thông tin (tệp không có cột hoặc ô để trống) nên được ghi \"Không rõ\": "
                       f"{_listed(unknown)}.")

    used = _count(origins, ENVIRONMENT_FEATURES, _CAMPAIGN)
    if used:
        notices.append(
            "Số đo môi trường khai chung cho cả đợt được dùng cho các hồ sơ không có số riêng trong tệp: "
            + "; ".join(f"{FEATURES[name].label} {format_value(name, campaign[name])} ({so(count)} hồ sơ)"
                        for name, count in used.items()) + ".")
    missing = _count(origins, ENVIRONMENT_FEATURES, _MISSING)
    if missing:
        notices.append(
            f"Không có số đo môi trường: {_listed(missing)}. Ở các mục này phần mềm dùng mức ở giữa của dữ liệu nó "
            "đã học (các vùng đô thị Hoa Kỳ), nên kết quả chưa phản ánh môi trường nơi người trong tệp đang sống.")
    beyond = []
    for name in ENVIRONMENT_FEATURES:
        values = [float(profile[name]) for profile, names in zip(profiles, outside) if name in names]
        if not values:
            continue
        feature = FEATURES[name]
        low, high = min(values), max(values)
        shown = (format_value(name, low) if low == high
                 else f"từ {vi_number(low, feature.decimals)} đến {format_value(name, high)}")
        beyond.append(f"{feature.label} {shown} ({so(len(values))} hồ sơ; khoảng đã học "
                      f"{vi_number(feature.train_min, feature.decimals)}–"
                      f"{vi_number(feature.train_max, feature.decimals)} {feature.unit})")
    if beyond:
        notices.append(
            "Số đo môi trường nằm ngoài khoảng phần mềm đã học: " + "; ".join(beyond) + ". Phần mềm được xây dựng "
            "từ dữ liệu các vùng đô thị Hoa Kỳ và coi giá trị vượt khoảng như giá trị ở mép khoảng, nên kết quả "
            "kém tin cậy hơn và không phản ánh hết mức chênh lệch so với khoảng đó.")
    return tuple(notices)


# --- Chấm điểm ---------------------------------------------------------------
def _factor_text(profile: dict[str, Any], contributions: np.ndarray, top_k: int) -> tuple[str, str]:
    """Các yếu tố đẩy nguy cơ lên / kéo xuống mạnh nhất của một hồ sơ, dạng một dòng chữ.

    Chỉ nêu yếu tố đi đúng hướng khuyến cáo y khoa (xem ``guidelines.shown_as_reason``): không nêu biến bối
    cảnh (ozone, nhiệt độ), giá trị bỏ trống hay "Không rõ", hay một bệnh nền "kéo nguy cơ xuống".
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


def _blank_bmi(profile: Mapping[str, Any]) -> bool:
    value = profile.get("bmi")
    return isinstance(value, float) and math.isnan(value)


def _row_note(profile: Mapping[str, Any], outside: Iterable[str]) -> str:
    """Ghi chú của một dòng đã chấm. Số đo môi trường ngoài khoảng thường chung cho cả tệp nên được báo ở mức tệp."""
    notes = []
    personal = [name for name in outside if name not in ENVIRONMENT_FEATURES]
    if personal:
        labels = ", ".join(FEATURES[name].label for name in personal)
        notes.append(f"Nằm ngoài khoảng phần mềm đã học: {labels}; kết quả kém tin cậy hơn.")
    if _blank_bmi(profile):
        notes.append("BMI bỏ trống: kết quả chỉ là tạm tính (phần mềm điền tạm một BMI ở mức giữa, có thể đẩy "
                     "người này lên hoặc xuống trong danh sách); nên bổ sung BMI rồi chấm lại.")
    return " ".join(notes)


def score_frame(
    engine: PredictionEngine,
    frame: pd.DataFrame,
    *,
    explain: bool = True,
    top_k: int = TOP_FACTORS,
    require_bmi: bool = False,
    environment: Mapping[str, Any] | None = None,
) -> BatchResult:
    """Chấm mọi dòng của ``frame``. Dòng không hợp lệ được giữ lại kèm lý do, không làm hỏng cả tệp.

    Tệp chỉ cần cột Tuổi (hoặc Năm sinh, Ngày sinh) và Giới tính; các cột khác thiếu hay để trống được xử lý như
    mô tả ở đầu mô-đun, và những gì phần mềm tự quy ước được ghi vào ``BatchResult.notices``.

    ``require_bmi``: dòng bỏ trống BMI không được chấm mà ghi "Thiếu BMI", vì một BMI điền tạm làm lệch thứ tự
    mời khám. Mặc định vẫn chấm tạm và ghi chú ở dòng đó.

    ``environment``: số đo môi trường của địa bàn, khai một lần cho cả đợt (``{"pm25": 25, "no2": 20}``; tên
    theo lược đồ hoặc nhãn tiếng Việt). Dùng cho những dòng không có số riêng trong tệp. Giá trị không hợp lệ:
    :class:`BatchError`.
    """
    if frame.empty:
        raise BatchError("Tệp không có dòng dữ liệu nào.")
    lines = frame.index.to_numpy() if frame.index.name == ROW else np.arange(2, len(frame) + 2)     # dòng 1 của tệp là tiêu đề
    told = list(frame.attrs.get("layout", ()))
    if len(frame) > MAX_ROWS:
        raise BatchError(TOO_LONG)
    campaign = _campaign_environment(environment)
    frame = fill_bmi(fill_age(split_bp_column(frame.reset_index(drop=True))))
    mapping = match_columns(frame.columns)
    used = set(mapping.values())
    # Tệp là một tệp kết quả cũ đem chấm lại (có cột Nguy cơ): bỏ các cột kết quả cũ để thay bằng cột mới. Tệp thường
    # có cột trùng tên một cột kết quả (ví dụ "Ghi chú" của phòng nhân sự): giữ lại, đổi tên để không đè lên nhau.
    reserved = set(VI_HEADERS) | set(VI_HEADERS.values())
    old_result = any(str(column) in ("risk_percent", VI_HEADERS["risk_percent"]) for column in frame.columns)
    extra = [column for column in frame.columns
             if column not in used and not (old_result and str(column) in reserved)]
    extra_names = {column: f"{column} (tệp gốc)" if str(column) in reserved else column for column in extra}

    reader = _Reader(frame.columns, mapping, campaign)
    records = frame.to_dict("records")
    profiles: list[dict[str, Any] | None] = []
    origins: list[dict[str, str]] = []
    outside: list[list[str]] = []
    notes: list[str] = []
    free_text = [column for column in extra if history.is_history(column)]
    stories = [history.read(record, free_text) if free_text else {} for record in records]
    says = lambda story, name: story.get(name, ("",))[0]  # noqa: E731
    asks_stroke = any(_is_stroke_column(column) for column in extra) or any(says(story, history.STROKE) for story in stories)
    prior = [asks_stroke and (had_stroke(record) or says(story, history.STROKE) == history.YES) for record, story in zip(records, stories)]
    asks_afib = any(_is_afib_column(column) or _is_ecg_column(column) for column in extra) or any(says(story, history.AFIB) for story in stories)
    afib = [True if says(story, history.AFIB) == history.YES else has_afib(record) if asks_afib else False for record, story in zip(records, stories)]
    unsure = 0
    for record, story, stroke, rhythm in zip(records, stories, prior, afib):
        profile, problems, remarks, origin = reader.read(record, story)
        if not problems:                                            # lời nhắc đi kèm dòng, không chặn việc chấm
            maybe = [f'Cột {story[name][2]} ghi "{story[name][1]}" nên chưa coi là {what}: nhờ bác sĩ xem lại.'
                     for name, what, sure in ((history.STROKE, "từng đột quỵ", stroke), (history.AFIB, "rung nhĩ", rhythm)) if says(story, name) == history.DOUBT and not sure]
            unsure += any(state == history.DOUBT for state, _, _ in story.values())
            remarks = [*filter(None, [STROKE_NOTE if stroke else "", AFIB_NOTE if rhythm else AFIB_DOUBT_NOTE if rhythm is None else "",
                                      rare_note(profile, engine.support_table, short=True)]), *maybe, *remarks,
                       *consistency_issues(profile)]
        if require_bmi and _blank_bmi(profile):
            problems.append(MISSING_BMI)
        if problems:
            profiles.append(None)
            notes.append(" ".join(problems))
            continue
        beyond = out_of_training_range(profile)
        profiles.append(profile)
        origins.append(origin)
        outside.append(beyond)
        notes.append(" ".join(filter(None, (*remarks, _row_note(profile, beyond)))))

    valid = [index for index, profile in enumerate(profiles) if profile is not None]
    count = len(frame)
    table = pd.DataFrame({"row": lines})
    for column in extra:
        table[extra_names[column]] = frame[column].to_numpy()
    for name in FEATURE_NAMES:                                # dòng hợp lệ: giá trị đã chuẩn hoá; dòng lỗi: ô gốc
        column = mapping.get(name)
        table[name] = [(records[i][column] if column is not None else None) if profiles[i] is None
                       else profiles[i][name] for i in range(count)]

    risk = np.full(count, np.nan)
    percentile = np.full(count, np.nan)
    band = np.full(count, None, dtype=object)
    flagged = np.full(count, None, dtype=object)
    increase = np.full(count, "", dtype=object)
    decrease = np.full(count, "", dtype=object)
    if valid:
        features = coerce_frame(pd.DataFrame([profiles[i] for i in valid], columns=FEATURE_NAMES))
        proba = engine.predict_proba_frame(features)
        risk[valid] = [shown_percent(p, engine.thresholds) for p in proba]   # không mâu thuẫn với nhóm
        percentile[valid] = [round(engine.percentile(p)) for p in proba]
        band[valid] = [engine.risk_band(p) for p in proba]
        flagged[valid] = [bool(p >= engine.thresholds["screening"]) for p in proba]
        if explain:
            contributions, _ = engine.explainer.shap_values(features)
            for index, row in zip(valid, contributions):
                increase[index], decrease[index] = _factor_text(profiles[index], row, top_k)

    table["risk_percent"] = risk
    # Kiểu object nói rõ ra: để pandas 3 tự đoán thì cột nhóm thành kiểu chữ và None của dòng lỗi bị đổi thành NaN.
    table["band"] = pd.Series(band, index=table.index, dtype=object)
    table["flagged"] = pd.Series(flagged, index=table.index, dtype=object)
    table["percentile"] = percentile
    if asks_stroke:                      # chỉ có cột này khi tệp có hỏi; tệp khác giữ nguyên dạng kết quả cũ
        table["prior_stroke"] = pd.Series([bool(value) if profile is not None else None
                                           for value, profile in zip(prior, profiles)], index=table.index, dtype=object)
    if asks_afib:
        table[guidelines.AFIB] = pd.Series([bool(value) if profile is not None else None
                                            for value, profile in zip(afib, profiles)], index=table.index, dtype=object)
    if explain:
        table["top_increase"] = increase
        table["top_decrease"] = decrease
    table["status"] = [STATUS_ERROR if profile is None else STATUS_OK for profile in profiles]
    table["note"] = notes
    scored = [profiles[i] for i in valid]
    return BatchResult(table=table, explained=explain,
                       notices=(*told, *_file_notices(scored, origins, outside, mapping, campaign,
                                                      engine.metadata.get("missing_columns"),
                                                      free_text=[" ".join(str(column).split()) for column in free_text], unsure=unsure,
                                                      prior=sum(prior[i] for i in valid), afib=sum(bool(afib[i]) for i in valid), doubt=sum(afib[i] is None for i in valid))))


# --- Ghi tệp -----------------------------------------------------------------
# Ô chữ bắt đầu bằng các ký tự này bị Excel hiểu là công thức. Tệp xuất chứa chữ do người khác nhập (cột của tệp gốc,
# ghi chú theo dõi), nên một ô "=HYPERLINK(...)" có thể gửi dữ liệu nhân viên ra ngoài khi phòng nhân sự mở tệp.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(frame: pd.DataFrame) -> pd.DataFrame:
    """Bản sao của bảng mà mọi ô chữ trông như công thức được thêm dấu ' ở đầu (cách Excel hiểu là chữ thường).

    Tên cột cũng được chặn: tệp gốc do người khác soạn, một tiêu đề "=HYPERLINK(...)" chạy được y như một ô.
    """
    def guard(value: Any) -> Any:
        return "'" + value if isinstance(value, str) and value.startswith(FORMULA_START) else value

    frame = frame.rename(columns=guard)
    for column in frame.columns:
        # Không hỏi "dtype có phải object không": từ pandas 3, cột chữ mang kiểu ``str`` riêng nên phép hỏi đó bỏ sót
        # đúng những cột cần chặn. Chỉ bỏ qua những cột chắc chắn không chứa chữ.
        kind = frame[column].dtype
        if not (is_numeric_dtype(kind) or is_datetime64_any_dtype(kind)):
            frame[column] = frame[column].map(guard)
    return frame


def xlsx_text_only(workbook: Any) -> None:
    """Mọi ô openpyxl đang coi là công thức (chữ bắt đầu bằng "=") được ghi lại thành chữ: tệp xuất không có công thức."""
    for sheet in workbook.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    cell.data_type = "s"


def to_csv_bytes(result: BatchResult, headers: str = "vi", sort: bool = False) -> bytes:
    """CSV UTF-8 có BOM để Excel hiển thị đúng tiếng Việt."""
    return csv_safe(result.export(headers, sort)).to_csv(index=False).encode("utf-8-sig")


def info_rows(result: BatchResult, engine: PredictionEngine, now: datetime | None = None) -> list[tuple[str, str]]:
    """Ngữ cảnh cần đi kèm một bảng kết quả: mô hình, ngưỡng, ý nghĩa các nhóm, ghi chú của tệp, lưu ý."""
    meta, cuts = engine.metadata, engine.thresholds
    now = now or datetime.now()
    rates = engine.band_rates
    rows = [
        ("Công cụ", f"Stroke Risk Explainer {__version__}"),
        ("Mô hình", str(meta.get("model_label", "không rõ"))),
        ("Ngày huấn luyện", str(meta.get("trained_on", "không rõ"))),
    ]
    if meta.get("data_source"):
        rows.append(("Dữ liệu huấn luyện", str(meta["data_source"])))
    rows += [
        ("Thời điểm chấm", now.strftime("%d/%m/%Y %H:%M")),
        ("Tóm tắt", " ".join(result.headline_lines())),
        ("Nhóm Thấp", f"Nguy cơ dưới {pct(cuts['screening'])} (dưới ngưỡng sàng lọc)."),
        ("Nhóm Cần lưu ý", f"Nguy cơ từ {pct(cuts['screening'])} đến dưới {pct(cuts['high'])}."),
        ("Nhóm Cao", f"Nguy cơ từ {pct(cuts['high'])} trở lên."),
    ]
    if all(band in rates for band in BAND_ORDER):
        rows.append((
            "Tỉ lệ người đã từng đột quỵ ở từng nhóm (dữ liệu kiểm định)",
            "; ".join(f"{BAND_LABELS[band]}: {pct(float(rates[band]))}" for band in BAND_ORDER),
        ))
    rows += [("Ghi chú khi đọc tệp", notice) for notice in result.notices]
    rows.append((
        "Cách đọc cột yếu tố",
        "Mỗi yếu tố kèm số điểm phần trăm mà nó cộng vào (+) hoặc trừ đi (−) so với mức trung bình của các hồ sơ "
        "mẫu. Ozone và nhiệt độ (thông tin bối cảnh của nơi sống) cùng các ô để trống không được nêu.",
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
        xlsx_text_only(writer.book)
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
# Số đo của ba hồ sơ mẫu, khớp với chẩn đoán trong ``SAMPLE_PROFILES`` (chiều cao cm, cân nặng kg, huyết áp
# mmHg, đường huyết lúc đói và cholesterol toàn phần mmol/L). Tệp mẫu không có cột môi trường: số đo môi trường
# được khai một lần cho cả đợt.
_TEMPLATE_READINGS = (
    {"height": 160, "weight": 57.6, "systolic": 112, "diastolic": 70, "glucose": 4.9, "cholesterol": 4.5},
    {"height": 170, "weight": 85.3, "systolic": 150, "diastolic": 95, "glucose": 6.1, "cholesterol": 6.5},
    {"height": 165, "weight": 84.4, "systolic": 160, "diastolic": 90, "glucose": 8.2, "cholesterol": 6.8},
)
_READING_KEYS = ("systolic", "diastolic", "glucose", "cholesterol")


def template_frame() -> pd.DataFrame:
    """Tệp mẫu dùng tên cột của lược đồ: mã hồ sơ, 14 thông tin cá nhân, các số đo thường có trong phiếu khám (huyết
    áp, đường huyết, cholesterol), tiền sử đột quỵ và rung nhĩ, điền sẵn ba hồ sơ ví dụ."""
    rows = []
    for index, (profile, readings) in enumerate(zip(SAMPLE_PROFILES.values(), _TEMPLATE_READINGS), start=1):
        row: dict[str, Any] = {ID_TEMPLATE_COLUMN: f"HS{index:03d}"}
        for name in INDIVIDUAL_FEATURES:
            row[name] = profile[name]
            if name == "bmi":
                row.update({TEMPLATE_KEYS[key]: readings[key] for key in _READING_KEYS})
        row["prior_stroke"] = row[guidelines.AFIB] = 0
        rows.append(row)
    return pd.DataFrame(rows)


def template_frame_vi(id_header: str = "Mã nhân viên") -> pd.DataFrame:
    """Tệp mẫu tiếng Việt: tên cột và giá trị như người làm nhân sự, y tế vẫn ghi; đọc lại được nguyên vẹn."""
    rows = []
    for index, (profile, readings) in enumerate(zip(SAMPLE_PROFILES.values(), _TEMPLATE_READINGS), start=1):
        row: dict[str, Any] = {id_header: f"NV{index:03d}", "Họ tên": f"Ví dụ {index} (xoá dòng này)"}
        for name in INDIVIDUAL_FEATURES:
            feature = FEATURES[name]
            if name == "bmi":
                row[VI_TEMPLATE_HEADERS["height"]] = readings["height"]
                row[VI_TEMPLATE_HEADERS["weight"]] = readings["weight"]
                row[VI_TEMPLATE_HEADERS["bmi"]] = profile[name]
                row.update({VI_TEMPLATE_HEADERS[key]: readings[key] for key in _READING_KEYS})
            else:
                row[feature.label] = profile[name] if feature.kind == "numeric" else format_value(name, profile[name])
        row[STROKE_TEMPLATE_HEADER] = row[AFIB_TEMPLATE_HEADER] = "Không"
        rows.append(row)
    return pd.DataFrame(rows)


def _choices(name: str) -> list[str]:
    """Giá trị cho ô chọn sẵn của một cột phân loại (nhãn tiếng Việt)."""
    return list(FEATURES[name].options.values())


def _allowed(name: str) -> str:
    """Giá trị hợp lệ của một đặc trưng, theo cách ghi trong tệp dùng tên cột của lược đồ."""
    feature = FEATURES[name]
    if feature.kind == "numeric":
        return f"Số từ {feature.minimum:g} đến {feature.maximum:g} ({feature.unit})"
    if name in BINARY_FEATURES:
        return "0 = Không; 1 = Có (cũng nhận Có/Không)"
    return "; ".join(f"{value} = {label}" for value, label in feature.options.items())


def _blank_rule(name: str, bmi_required: bool = False) -> str:
    """Điều xảy ra khi ô (hoặc cả cột) của một đặc trưng để trống - cùng một lời cho bảng hướng dẫn và tệp mẫu."""
    feature = FEATURES[name]
    glucose = (f"từ {_short(GLUCOSE.cuts_mg[1])} mg/dL, tức {_short(GLUCOSE.cuts_mmol[1])} mmol/L, là Có; từ "
               f"{_short(GLUCOSE.cuts_mg[0])} mg/dL, tức {_short(GLUCOSE.cuts_mmol[0])} mmol/L, là Tiền đái tháo đường")
    rules = {
        "age": "bắt buộc; có thể thay bằng cột Năm sinh hoặc Ngày sinh",
        "gender": "bắt buộc; cũng nhận Nam/Nữ",
        "bmi": ("bắt buộc (dòng thiếu BMI chưa được xếp hạng), hoặc thêm hai cột Chiều cao (cm) và Cân nặng (kg) để "
                "phần mềm tự tính" if bmi_required else
                "có thể bỏ trống (kết quả khi đó chỉ là tạm tính), hoặc thêm hai cột Chiều cao (cm) và Cân nặng "
                "(kg) để phần mềm tự tính"),
        "hypertension": (f"bỏ trống: suy ra từ số đo huyết áp nếu tệp có (từ {BP_HIGH[0]}/{BP_HIGH[1]} mmHg trở lên "
                         "là Có), không có số đo thì coi là Không"),
        "high_cholesterol": (f"bỏ trống: suy ra từ cholesterol toàn phần nếu tệp có (từ "
                             f"{_short(CHOLESTEROL.cuts_mg[0])} mg/dL, tức {_short(CHOLESTEROL.cuts_mmol[0])} "
                             "mmol/L, trở lên là Có), không có thì ghi Không rõ"),
        "diabetes": (f"bỏ trống: suy ra từ đường huyết lúc đói ({glucose}) hoặc HbA1c (từ "
                     f"{_short(HBA1C_CUTS[1])}% là Có; từ {_short(HBA1C_CUTS[0])}% là Tiền đái tháo đường) nếu tệp "
                     "có, không có thì coi là Không"),
        "coronary_disease": ("bỏ trống hoặc không có cột: coi là Không (không ghi nhận bệnh), riêng người đã từng "
                             "nhồi máu cơ tim thì ghi là Có"),
        "smoking_status": ("bỏ trống = Không rõ; cũng nhận Có (đang hút), Không (chưa bao giờ hút); đã bỏ thuốc "
                           "ghi Đã bỏ"),
        "heavy_drinking": ("Có nghĩa là uống nhiều (nam trên 14 đơn vị rượu mỗi tuần, nữ trên 7); uống ít hoặc xã "
                           "giao ghi Không; bỏ trống = Không rõ"),
        "physical_activity": ("Có nghĩa là trong 30 ngày qua có tập thể dục hay vận động ngoài công việc; bỏ trống "
                              "= Không rõ"),
    }
    if name in rules:
        return rules[name]
    if name in ENVIRONMENT_FEATURES:
        learned = (f"{vi_number(feature.train_min, feature.decimals)}–"
                   f"{vi_number(feature.train_max, feature.decimals)} {feature.unit}")
        context = "; chỉ dùng làm bối cảnh, không nêu thành lý do" if name in guidelines.PROXY_FEATURES else ""
        return ("không bắt buộc: thường khai một lần cho cả đợt, chỉ thêm cột này khi người trong tệp sống ở các "
                "địa bàn khác nhau; bỏ trống thì phần mềm dùng mức ở giữa của dữ liệu đã học (khoảng đã học: "
                f"{learned}; giá trị ngoài khoảng vẫn chấm được nhưng kém tin cậy hơn){context}")
    return "bỏ trống hoặc không có cột: coi là Không (không ghi nhận bệnh)"


# Các cột số đo của phiếu khám: (tên cột dùng khoá, tên cột tiếng Việt, cách ghi và cách phần mềm dùng).
_HELPER_GUIDE = (
    ("birth_year", "Năm sinh (hoặc Ngày sinh)",
     "Thay cho cột Tuổi: năm sinh (1975) hoặc ngày sinh (15/03/1975); phần mềm tự tính tuổi đến hôm nay."),
    ("height, weight", "Chiều cao (cm), Cân nặng (kg)",
     "Dùng để tính BMI cho dòng chưa có BMI; chiều cao ghi theo cm (165) hoặc m (1,65)."),
    ("systolic_bp, diastolic_bp", "Huyết áp tâm thu, Huyết áp tâm trương (mmHg)",
     "Số đo huyết áp; cũng nhận một cột Huyết áp ghi dạng 130/80. Chỉ dùng để suy ra Tăng huyết áp khi ô chẩn "
     "đoán để trống; ô chẩn đoán đã điền thì số đo không làm đổi kết quả."),
    ("fasting_glucose", "Đường huyết lúc đói",
     "Ghi theo mmol/L hoặc mg/dL (giá trị dưới 40 được hiểu là mmol/L; nên ghi đơn vị trong tên cột, ví dụ Đường "
     "huyết lúc đói (mmol/L)). Chỉ dùng để suy ra Đái tháo đường khi ô chẩn đoán để trống."),
    ("hba1c", "HbA1c (%)", "Ghi theo %. Chỉ dùng để suy ra Đái tháo đường khi ô chẩn đoán để trống."),
    ("total_cholesterol", "Cholesterol toàn phần",
     "Ghi theo mmol/L hoặc mg/dL (giá trị dưới 15 được hiểu là mmol/L). Chỉ dùng để suy ra Mỡ máu cao khi ô chẩn "
     "đoán để trống."),
    ("prior_stroke", "Tiền sử đột quỵ",
     "Có hoặc Không. Không phải đầu vào của mô hình: người ghi Có đứng đầu danh sách mời khám, không xét theo con số. "
     "Ghi đủ thì phần mềm tự đo được nó đúng tới đâu ở nơi của bạn."),
    (guidelines.AFIB, guidelines.AFIB_LABEL,
     "Có hoặc Không. Không phải đầu vào của mô hình: người ghi Có được mời ngay sau người đã từng đột quỵ. Tệp có cột Điện "
     "tim ghi \"rung nhĩ\" thì cũng được nhận ra."),
    ("medical_history", "Tiền sử bệnh (hoặc Bệnh nền), viết tự do",
     "Dùng khi tệp không tách mỗi bệnh một cột, ví dụ \"THA 5 năm, ĐTĐ type 2\". Chỉ bệnh ghi rõ mới được nhận; câu có chữ "
     "không, theo dõi, nghi, và bệnh của người nhà thì không tính. Cột riêng của từng bệnh đã điền thì được ưu tiên."),
)


def column_guide(bmi_required: bool = False) -> pd.DataFrame:
    """Bảng tra cứu: mỗi cột nghĩa là gì, nhận những giá trị nào, có bắt buộc không và để trống thì sao.

    Thứ tự: 14 thông tin cá nhân (theo lược đồ), các cột số đo của phiếu khám, rồi 5 số đo môi trường (không
    bắt buộc, có thể thêm cho từng dòng). Tên ở cột "Cột" lẫn "Ý nghĩa" đều dùng được làm tiêu đề cột của tệp.

    ``bmi_required``: nơi gọi không chấm dòng thiếu BMI (xem ``score_frame(require_bmi=True)``).
    """
    def feature_row(name: str) -> dict[str, str]:
        return {"Cột": name, "Ý nghĩa": FEATURES[name].label,
                "Giá trị hợp lệ": f"{_allowed(name)}; {_blank_rule(name, bmi_required)}"}

    rows = [feature_row(name) for name in INDIVIDUAL_FEATURES]
    rows += [{"Cột": key, "Ý nghĩa": label, "Giá trị hợp lệ": text} for key, label, text in _HELPER_GUIDE]
    rows += [feature_row(name) for name in ENVIRONMENT_FEATURES]
    return pd.DataFrame(rows)


def _template_guide(frame: pd.DataFrame, id_header: str) -> pd.DataFrame:
    """Trang "Hướng dẫn" của tệp mẫu Excel: cách ghi từng cột của trang "Danh sách"."""
    helpers = {
        VI_TEMPLATE_HEADERS["height"]: "Ghi theo cm (165) hoặc m (1,65); dùng để tính BMI cho dòng chưa có BMI.",
        VI_TEMPLATE_HEADERS["weight"]: "Ghi theo kg; dùng để tính BMI cho dòng chưa có BMI.",
        VI_TEMPLATE_HEADERS["systolic"]: _HELPER_GUIDE[2][2],
        VI_TEMPLATE_HEADERS["diastolic"]: _HELPER_GUIDE[2][2],
        VI_TEMPLATE_HEADERS["glucose"]: _HELPER_GUIDE[3][2] + " Có HbA1c thì thêm cột HbA1c (%).",
        VI_TEMPLATE_HEADERS["cholesterol"]: _HELPER_GUIDE[5][2],
        STROKE_TEMPLATE_HEADER: "Chọn trong ô: " + _HELPER_GUIDE[6][2],
        AFIB_TEMPLATE_HEADER: "Chọn trong ô: " + _HELPER_GUIDE[7][2],
    }
    rows = [{"Cột": f"{id_header}, Họ tên",
             "Cách ghi": "Tuỳ ý; được giữ nguyên khi xuất kết quả. Có thể thêm cột khác (Phòng ban, Ghi chú...)."}]
    for column in frame.columns[2:]:
        name = resolve_column(column)
        if name is None:
            text = helpers[column]
        elif FEATURES[name].kind == "numeric":
            text = f"Số từ {FEATURES[name].minimum:g} đến {FEATURES[name].maximum:g}; {_blank_rule(name)}."
        else:
            text = "Chọn trong ô: " + ", ".join(_choices(name)) + f"; {_blank_rule(name)}."
        rows.append({"Cột": column, "Cách ghi": text})
    rows.append({"Cột": "Môi trường sống",
                 "Cách ghi": "Không có trong tệp này: khai một lần cho cả đợt. Khi người trong danh sách sống ở các "
                             "địa bàn khác nhau, có thể thêm cột cho từng người: "
                             + ", ".join(f"{FEATURES[name].label} ({FEATURES[name].unit})"
                                         for name in ENVIRONMENT_FEATURES) + "."})
    rows.append({"Cột": "Ba dòng ví dụ", "Cách ghi": "Xoá trước khi tải lên."})
    return pd.DataFrame(rows)


def template_excel_bytes(id_header: str = "Mã nhân viên") -> bytes:
    """Tệp mẫu .xlsx tiếng Việt: cột chọn sẵn giá trị (danh sách thả xuống) và một trang hướng dẫn."""
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    frame = template_frame_vi(id_header)
    guide = _template_guide(frame, id_header)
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
            asked = _is_stroke_column(column) or _is_afib_column(column)
            if asked or (name and FEATURES[name].kind != "numeric"):
                choices = ["Không", "Có"] if asked else _choices(name)
                rule = DataValidation(type="list", formula1='"' + ",".join(choices) + '"', allow_blank=True)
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


def template_csv_bytes() -> bytes:
    return template_frame().to_csv(index=False).encode("utf-8-sig")


WORKING_AGE = (18, 65)


def demo_frame(engine: PredictionEngine, rows: int = 50, working_age: bool = False) -> pd.DataFrame:
    """Một bảng hồ sơ có sẵn (lấy từ quần thể tham chiếu của mô hình) để xem thử tính năng.

    Gồm mã hồ sơ và 14 thông tin cá nhân, không có cột môi trường (khai chung cho cả đợt) hay cột số đo. Hồ sơ
    được lấy cách đều trên cả quần thể tham chiếu, nên có đủ người nguy cơ thấp lẫn cao; cùng một mô hình luôn
    cho cùng một bảng. ``working_age``: chỉ lấy người 18 đến 65 tuổi, cho đợt thử của doanh nghiệp.

    Hồ sơ hiếm gặp (tổ hợp tuổi và số bệnh nền mà dữ liệu đã học có quá ít người, xem ``support.py``) bị loại: chúng
    thường đứng đầu danh sách với con số cực cao, đúng chỗ người xem thử nhìn đầu tiên, dù con số kém tin cậy nhất.
    """
    frame = engine.background[INDIVIDUAL_FEATURES]
    if working_age:
        frame = frame[frame["age"].between(*WORKING_AGE)]
    if engine.support_table:
        frame = frame[[not is_rare(row, engine.support_table) for row in frame.to_dict("records")]]
    if 1 < rows < len(frame):
        frame = frame.iloc[[index * (len(frame) - 1) // (rows - 1) for index in range(rows)]]
    else:
        frame = frame.head(max(rows, 0))
    frame = frame.reset_index(drop=True).copy()
    # Bảng thử phải chấm được trọn vẹn kể cả khi đợt bắt buộc BMI: BMI trống được điền bằng BMI của một người khác
    # trong bảng. Các mục còn lại giữ nguyên như hồ sơ khảo sát gốc (người từng nhồi máu cơ tim mà ghi không có bệnh
    # mạch vành vẫn được chấm, kèm lời nhắc kiểm tra lại).
    missing = frame["bmi"].isna()
    if missing.any():
        known = frame.loc[~missing, "bmi"].to_numpy()
        generator = np.random.default_rng(config.RANDOM_STATE)
        frame.loc[missing, "bmi"] = (generator.choice(known, size=int(missing.sum())) if len(known)
                                     else FEATURES["bmi"].default)
    frame.insert(0, ID_TEMPLATE_COLUMN, [f"MAU{index:03d}" for index in range(1, len(frame) + 1)])
    return frame
