"""Lược đồ dữ liệu - nguồn sự thật duy nhất về các đặc trưng.

Tên cột, nhãn tiếng Việt, miền giá trị và quy tắc kiểm tra đầu vào chỉ được
khai báo ở đây. Tiền xử lý, mô hình, giải thích, trợ lý LLM và giao diện đều
đọc từ lược đồ này, nên không thể lệch nhau.
"""

from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

import numpy as np
import pandas as pd

from .formatting import vi_number

TARGET = "stroke"
ID_COLUMN = "id"

GROUP_BASIC = "Thông tin cơ bản"
GROUP_CONDITIONS = "Bệnh nền"
GROUP_VITALS = "Chỉ số sức khỏe"
GROUP_LIFESTYLE = "Lối sống và hoàn cảnh"
GROUPS = (GROUP_BASIC, GROUP_CONDITIONS, GROUP_VITALS, GROUP_LIFESTYLE)


class ProfileError(ValueError):
    """Hồ sơ đầu vào không hợp lệ (thiếu trường, sai kiểu hoặc ngoài miền giá trị)."""


@dataclass(frozen=True)
class NumericFeature:
    name: str
    label: str
    unit: str
    minimum: float            # giới hạn chấp nhận ở giao diện
    maximum: float
    default: float
    step: float
    train_min: float          # khoảng giá trị có trong dữ liệu huấn luyện
    train_max: float
    help: str
    group: str
    modifiable: bool = False  # người dùng có thể thay đổi bằng lối sống/điều trị
    nullable: bool = False    # cho phép bỏ trống (pipeline tự điền trung vị)
    decimals: int = 1

    kind = "numeric"


@dataclass(frozen=True)
class CategoricalFeature:
    name: str
    label: str
    options: Mapping[Any, str]  # giá trị trong dữ liệu -> nhãn tiếng Việt
    default: Any
    help: str
    group: str
    modifiable: bool = False

    kind = "categorical"

    @property
    def values(self) -> list[Any]:
        return list(self.options)


Feature = NumericFeature | CategoricalFeature

_YES_NO = {0: "Không", 1: "Có"}

# Thứ tự khai báo = thứ tự cột của bộ dữ liệu gốc (và của ma trận mô hình).
_FEATURE_LIST: tuple[Feature, ...] = (
    CategoricalFeature(
        name="gender",
        label="Giới tính",
        options={"Female": "Nữ", "Male": "Nam"},
        default="Female",
        help="Giới tính sinh học được ghi nhận trong hồ sơ.",
        group=GROUP_BASIC,
    ),
    NumericFeature(
        name="age",
        label="Tuổi",
        unit="tuổi",
        minimum=1,
        maximum=100,
        default=50,
        step=1,
        train_min=0.08,
        train_max=82,
        help="Tuổi tính theo năm. Dữ liệu huấn luyện chỉ có đến 82 tuổi.",
        group=GROUP_BASIC,
        decimals=0,
    ),
    CategoricalFeature(
        name="hypertension",
        label="Tăng huyết áp",
        options=_YES_NO,
        default=0,
        help="Đã được bác sĩ chẩn đoán tăng huyết áp.",
        group=GROUP_CONDITIONS,
    ),
    CategoricalFeature(
        name="heart_disease",
        label="Bệnh tim",
        options=_YES_NO,
        default=0,
        help="Đã được chẩn đoán bệnh tim (bệnh mạch vành, rung nhĩ, bệnh van tim...).",
        group=GROUP_CONDITIONS,
    ),
    CategoricalFeature(
        name="ever_married",
        label="Tình trạng hôn nhân",
        options={"No": "Chưa từng kết hôn", "Yes": "Đã từng kết hôn"},
        default="Yes",
        help="Biến có sẵn trong bộ dữ liệu; chủ yếu phản ánh độ tuổi, không phải yếu tố y khoa.",
        group=GROUP_LIFESTYLE,
    ),
    CategoricalFeature(
        name="work_type",
        label="Loại công việc",
        options={
            "Private": "Khu vực tư nhân",
            "Self-employed": "Tự kinh doanh",
            "Govt_job": "Cơ quan nhà nước",
            "children": "Trẻ em",
            "Never_worked": "Chưa từng đi làm",
        },
        default="Private",
        help="Biến có sẵn trong bộ dữ liệu; chủ yếu phản ánh độ tuổi và hoàn cảnh sống.",
        group=GROUP_LIFESTYLE,
    ),
    CategoricalFeature(
        name="Residence_type",
        label="Nơi cư trú",
        options={"Rural": "Nông thôn", "Urban": "Thành thị"},
        default="Urban",
        help="Khu vực sinh sống.",
        group=GROUP_LIFESTYLE,
    ),
    NumericFeature(
        name="avg_glucose_level",
        label="Đường huyết trung bình",
        unit="mg/dL",
        minimum=40,
        maximum=400,
        default=95,
        step=1,
        train_min=55.12,
        train_max=271.74,
        help="Mức đường huyết trung bình (mg/dL). Muốn đổi từ mmol/L, nhân với 18.",
        group=GROUP_VITALS,
        modifiable=True,
    ),
    NumericFeature(
        name="bmi",
        label="Chỉ số khối cơ thể (BMI)",
        unit="kg/m²",
        minimum=10,
        maximum=70,
        default=24,
        step=0.1,
        train_min=10.3,
        train_max=97.6,
        help="BMI = cân nặng (kg) chia cho bình phương chiều cao (m).",
        group=GROUP_VITALS,
        modifiable=True,
        nullable=True,
    ),
    CategoricalFeature(
        name="smoking_status",
        label="Hút thuốc",
        options={
            "never smoked": "Chưa bao giờ hút",
            "formerly smoked": "Đã bỏ thuốc",
            "smokes": "Đang hút",
            "Unknown": "Không rõ",
        },
        default="never smoked",
        help="Tình trạng hút thuốc lá hiện tại.",
        group=GROUP_LIFESTYLE,
        modifiable=True,
    ),
)

FEATURES: dict[str, Feature] = {f.name: f for f in _FEATURE_LIST}
FEATURE_NAMES: list[str] = list(FEATURES)

NUMERIC_FEATURES = [f.name for f in _FEATURE_LIST if f.kind == "numeric"]
BINARY_FEATURES = ["hypertension", "heart_disease"]            # đã ở dạng 0/1
NOMINAL_FEATURES = [
    f.name for f in _FEATURE_LIST if f.kind == "categorical" and f.name not in BINARY_FEATURES
]


def features_in_group(group: str) -> list[Feature]:
    return [f for f in _FEATURE_LIST if f.group == group]


# --- Kiểm tra và chuẩn hoá hồ sơ ---------------------------------------------
def _coerce(feature: Feature, value: Any) -> Any:
    if feature.kind == "numeric":
        if value is None or (isinstance(value, float) and math.isnan(value)):
            if feature.nullable:
                return float("nan")
            raise ProfileError(f"Thiếu giá trị cho '{feature.label}'.")
        try:
            if isinstance(value, bool):          # True/False không phải là một số đo
                raise TypeError
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ProfileError(f"'{feature.label}' phải là một số, nhận được: {value!r}.") from None
        if not math.isfinite(number) or not feature.minimum <= number <= feature.maximum:
            raise ProfileError(
                f"'{feature.label}' phải nằm trong khoảng {feature.minimum:g}-{feature.maximum:g} "
                f"{feature.unit}, nhận được: {value!r}."
            )
        return number

    if feature.name in BINARY_FEATURES:
        if isinstance(value, str) and value.strip() in {"0", "1"}:
            value = int(value)
        if isinstance(value, (float, np.floating)) and value in (0.0, 1.0):
            value = int(value)                   # JSON đôi khi mang 0.0 / 1.0 thay cho 0 / 1
        if isinstance(value, (bool, int, np.integer)) and int(value) in (0, 1):
            return int(value)
        raise ProfileError(f"'{feature.label}' chỉ nhận 0 (Không) hoặc 1 (Có), nhận được: {value!r}.")

    if isinstance(value, str) and value in feature.options:   # danh sách/đối tượng không bao giờ hợp lệ
        return value
    allowed = ", ".join(repr(v) for v in feature.options)
    raise ProfileError(f"'{feature.label}' phải là một trong: {allowed}; nhận được: {value!r}.")


def validate_profile(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Kiểm tra một hồ sơ đầy đủ và trả về bản đã chuẩn hoá kiểu dữ liệu."""
    missing = [name for name in FEATURE_NAMES if name not in raw]
    if missing:
        labels = ", ".join(FEATURES[name].label for name in missing)
        raise ProfileError(f"Hồ sơ thiếu các trường: {labels}.")
    return {name: _coerce(FEATURES[name], raw[name]) for name in FEATURE_NAMES}


def validate_changes(changes: Mapping[str, Any]) -> dict[str, Any]:
    """Kiểm tra một tập thay đổi what-if (chỉ gồm vài trường)."""
    if not isinstance(changes, Mapping) or not changes:
        raise ProfileError("Cần chỉ ra ít nhất một yếu tố cần thay đổi.")
    unknown = [name for name in changes if name not in FEATURES]
    if unknown:
        raise ProfileError(
            f"Yếu tố không tồn tại: {', '.join(map(str, unknown))}. "
            f"Các yếu tố hợp lệ: {', '.join(FEATURE_NAMES)}."
        )
    return {name: _coerce(FEATURES[name], value) for name, value in changes.items()}


# --- Đọc giá trị do người dùng gõ (tệp CSV/Excel, dòng lệnh) -------------------
def fold_text(text: Any) -> str:
    """Chuẩn hoá để so khớp lỏng: bỏ dấu, chữ thường, coi '_' và '-' như khoảng trắng."""
    decomposed = unicodedata.normalize("NFD", str(text).casefold().replace("đ", "d"))
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(plain.replace("_", " ").replace("-", " ").split())


_BLANK = {"", "na", "n/a", "nan", "none", "null", "unknown", "khong ro"}
_TRUE = {"1", "1.0", "co", "yes", "y", "true", "x"}
_FALSE = {"0", "0.0", "khong", "no", "n", "false"}

# Cách ghi khác thường gặp trong tệp của doanh nghiệp, ngoài giá trị gốc và nhãn tiếng Việt.
_OPTION_ALIASES: dict[str, dict[str, str]] = {
    "ever_married": {
        **dict.fromkeys(("co", "1", "1.0", "x", "y", "true", "da ket hon", "ket hon", "co gia dinh",
                         "da lap gia dinh", "roi", "ly hon", "ly than", "goa"), "Yes"),
        **dict.fromkeys(("khong", "0", "0.0", "n", "false", "chua", "chua ket hon",
                         "chua lap gia dinh", "doc than"), "No"),
    },
    # Danh sách nhân viên thường ghi vị trí thay cho khu vực làm việc. Nhân viên hưởng lương của một doanh
    # nghiệp thuộc "Khu vực tư nhân"; cơ quan, đơn vị nhà nước thuộc "Cơ quan nhà nước".
    "work_type": {
        **dict.fromkeys(("tu nhan", "van phong", "nhan vien van phong", "nhan vien", "cong nhan", "cong ty",
                         "doanh nghiep", "lam cong", "lam thue"), "Private"),
        **dict.fromkeys(("nha nuoc", "cong chuc", "vien chuc", "co quan nha nuoc"), "Govt_job"),
        **dict.fromkeys(("tu do", "kinh doanh", "tu kinh doanh", "buon ban", "ho kinh doanh"), "Self-employed"),
    },
    "Residence_type": {**dict.fromkeys(("thanh pho", "do thi", "tp"), "Urban"),
                       **dict.fromkeys(("nong thon", "que", "ngoai thanh"), "Rural")},
    "gender": {**dict.fromkeys(("m", "nam gioi", "trai"), "Male"), **dict.fromkeys(("f", "nu gioi", "gai"), "Female")},
    "smoking_status": {
        # "Không" trong cột hút thuốc: người làm nhân sự ghi vậy cho người không hút; người đã bỏ thuốc ghi "Đã bỏ".
        **dict.fromkeys(("chua tung hut", "chua hut", "khong hut", "khong hut thuoc", "khong", "chua bao gio",
                         "chua tung"), "never smoked"),
        **dict.fromkeys(("da bo", "bo thuoc", "da cai", "cai thuoc", "da cai thuoc", "tung hut"), "formerly smoked"),
        **dict.fromkeys(("co", "co hut", "hut", "dang hut thuoc"), "smokes"),
    },
}
# Ô số 0/1 trong Excel cho biến phân loại có hai giá trị.
_NUMERIC_OPTIONS: dict[str, dict[int, str]] = {"ever_married": {0: "No", 1: "Yes"}}

# Với mỗi biến phân loại: cả giá trị gốc ("Male") lẫn nhãn tiếng Việt ("Nam") đều được chấp nhận.
_OPTION_LOOKUP: dict[str, dict[str, Any]] = {
    name: {
        **_OPTION_ALIASES.get(name, {}),
        **{fold_text(key): value for value, label in FEATURES[name].options.items() for key in (value, label)},
    }
    for name in NOMINAL_FEATURES
}


def is_blank(value: Any) -> bool:
    """Ô trống theo nghĩa của người dùng: None, NaN, chuỗi rỗng, 'N/A', 'Không rõ'..."""
    if value is None:
        return True
    if isinstance(value, str):
        return fold_text(value) in _BLANK
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def parse_value(name: str, value: Any) -> Any:
    """Đọc một giá trị do người dùng gõ rồi kiểm tra theo lược đồ.

    Rộng rãi hơn :func:`validate_profile` ở đầu vào, chặt như nhau ở đầu ra: chấp nhận
    dấu phẩy thập phân ("28,5"), Có/Không cho biến nhị phân và tình trạng hôn nhân, nhãn
    tiếng Việt hoặc chữ hoa/thường bất kỳ cho biến phân loại ("nam", "Đang hút", "dang hut"). Ô trống chỉ hợp
    lệ với BMI (mô hình tự điền trung vị) và tình trạng hút thuốc (hiểu là "Không rõ").
    """
    if name not in FEATURES:
        raise ProfileError(f"Yếu tố không tồn tại: {name}. Các yếu tố hợp lệ: {', '.join(FEATURE_NAMES)}.")
    feature = FEATURES[name]
    if is_blank(value):
        if name == "smoking_status":
            return "Unknown"
        if feature.kind == "numeric" and feature.nullable:
            return float("nan")
        raise ProfileError(f"Thiếu giá trị cho '{feature.label}'.")
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, str):
        text = value.strip()
        if feature.kind == "numeric":
            value = text.replace(",", ".") if "," in text and "." not in text else text
        elif name in BINARY_FEATURES:
            key = fold_text(text)
            value = 1 if key in _TRUE else 0 if key in _FALSE else text
        else:
            value = _OPTION_LOOKUP[name].get(fold_text(text), text)
    elif name in BINARY_FEATURES and isinstance(value, float) and value in (0.0, 1.0):
        value = int(value)
    elif name in _NUMERIC_OPTIONS and isinstance(value, (int, float)) and value in (0, 1):
        value = _NUMERIC_OPTIONS[name][int(value)]
    if name in NOMINAL_FEATURES and not (isinstance(value, str) and value in feature.options):
        allowed = ", ".join(feature.options.values())     # nhãn tiếng Việt, dễ đọc hơn mã gốc
        if name == "smoking_status":
            allowed += " (hoặc để trống)"
        raise ProfileError(f"'{feature.label}' phải là một trong: {allowed}; nhận được: {value!r}.")
    return _coerce(feature, value)


def parse_profile(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Như :func:`validate_profile` nhưng đọc giá trị bằng :func:`parse_value`."""
    missing = [name for name in FEATURE_NAMES if name not in raw]
    if missing:
        labels = ", ".join(FEATURES[name].label for name in missing)
        raise ProfileError(f"Hồ sơ thiếu các trường: {labels}.")
    return {name: parse_value(name, raw[name]) for name in FEATURE_NAMES}


def consistency_issues(profile: Mapping[str, Any]) -> list[str]:
    """Mâu thuẫn giữa các trường mà phép kiểm tra từng trường không phát hiện được."""
    issues = []
    if profile["age"] >= 18 and profile["work_type"] == "children":
        issues.append('Loại công việc "Trẻ em" chỉ áp dụng cho người dưới 18 tuổi.')
    return issues


def profiles_to_frame(profiles: Mapping[str, Any] | Iterable[Mapping[str, Any]]) -> pd.DataFrame:
    """Một hoặc nhiều hồ sơ -> DataFrame đúng thứ tự cột và kiểu dữ liệu của mô hình."""
    if isinstance(profiles, Mapping):
        profiles = [profiles]
    frame = pd.DataFrame([validate_profile(p) for p in profiles], columns=FEATURE_NAMES)
    return coerce_frame(frame)


def coerce_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Ép kiểu các cột đặc trưng của một DataFrame về đúng lược đồ."""
    frame = frame[FEATURE_NAMES].copy()
    for name in NUMERIC_FEATURES:
        frame[name] = frame[name].astype(float)
    for name in BINARY_FEATURES:
        frame[name] = frame[name].astype(int)
    for name in NOMINAL_FEATURES:
        frame[name] = frame[name].astype(object)
    return frame


# --- Hiển thị ----------------------------------------------------------------
def format_value(name: str, value: Any) -> str:
    """Giá trị thô -> chuỗi hiển thị tiếng Việt, ví dụ ('age', 67) -> '67 tuổi'."""
    feature = FEATURES[name]
    if feature.kind == "numeric":
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return "Không rõ"
        return f"{vi_number(float(value), feature.decimals)} {feature.unit}"
    return str(feature.options.get(value, value))


def describe_profile(profile: Mapping[str, Any]) -> dict[str, str]:
    """Hồ sơ -> {nhãn tiếng Việt: giá trị hiển thị} theo thứ tự nhóm trên giao diện."""
    ordered = [f for group in GROUPS for f in features_in_group(group)]
    return {f.label: format_value(f.name, profile[f.name]) for f in ordered}


# --- Mã hoá thứ tự (dùng cho LIME và Anchor) -----------------------------------
ORDINAL_CATEGORICAL_INDICES = [i for i, f in enumerate(_FEATURE_LIST) if f.kind == "categorical"]
ORDINAL_CATEGORICAL_NAMES = {
    i: [str(label) for label in f.options.values()]
    for i, f in enumerate(_FEATURE_LIST)
    if f.kind == "categorical"
}


def to_ordinal(frame: pd.DataFrame) -> np.ndarray:
    """DataFrame đặc trưng -> ma trận số; biến phân loại thành chỉ số của lựa chọn."""
    columns = []
    for feature in _FEATURE_LIST:
        column = frame[feature.name]
        if feature.kind == "categorical":
            mapping = {value: index for index, value in enumerate(feature.options)}
            columns.append(column.map(mapping).astype(float).to_numpy())
        else:
            columns.append(column.astype(float).to_numpy())
    return np.column_stack(columns)


def from_ordinal(matrix: np.ndarray) -> pd.DataFrame:
    """Phép ngược của :func:`to_ordinal`."""
    matrix = np.atleast_2d(np.asarray(matrix, dtype=float))
    data: dict[str, Any] = {}
    for index, feature in enumerate(_FEATURE_LIST):
        column = matrix[:, index]
        if feature.kind == "categorical":
            values = feature.values
            codes = np.clip(np.rint(column).astype(int), 0, len(values) - 1)
            data[feature.name] = [values[code] for code in codes]
        else:
            data[feature.name] = column
    return coerce_frame(pd.DataFrame(data, columns=FEATURE_NAMES))


# --- Hồ sơ mẫu để dùng thử nhanh trên giao diện -------------------------------
SAMPLE_PROFILES: dict[str, dict[str, Any]] = {
    "Nữ 35 tuổi, không bệnh nền": {
        "gender": "Female", "age": 35, "hypertension": 0, "heart_disease": 0,
        "ever_married": "Yes", "work_type": "Private", "Residence_type": "Urban",
        "avg_glucose_level": 85, "bmi": 22.5, "smoking_status": "never smoked",
    },
    "Nam 58 tuổi, tăng huyết áp, đang hút thuốc": {
        "gender": "Male", "age": 58, "hypertension": 1, "heart_disease": 0,
        "ever_married": "Yes", "work_type": "Self-employed", "Residence_type": "Rural",
        "avg_glucose_level": 140, "bmi": 29.5, "smoking_status": "smokes",
    },
    "Nam 76 tuổi, bệnh tim, đường huyết cao": {
        "gender": "Male", "age": 76, "hypertension": 1, "heart_disease": 1,
        "ever_married": "Yes", "work_type": "Private", "Residence_type": "Urban",
        "avg_glucose_level": 228, "bmi": 31.0, "smoking_status": "formerly smoked",
    },
}
