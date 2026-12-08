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
GROUP_COLUMN = "cbsa"     # vùng đô thị (CBSA) nơi người trả lời sống - đơn vị chia fold khi kiểm định chéo
YEAR_COLUMN = "year"      # năm khảo sát - đơn vị tách tập kiểm định ngoài

GROUP_BASIC = "Thông tin cơ bản"
GROUP_VITALS = "Chỉ số sức khỏe"
GROUP_CONDITIONS = "Bệnh nền"
GROUP_LIFESTYLE = "Lối sống"
GROUP_ENVIRONMENT = "Môi trường sống"
GROUPS = (GROUP_BASIC, GROUP_VITALS, GROUP_CONDITIONS, GROUP_LIFESTYLE, GROUP_ENVIRONMENT)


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
    train_min: float          # khoảng mô hình có đủ dữ liệu (phân vị 0,5-99,5 với biến môi trường; BMI: tới 70)
    train_max: float
    help: str
    group: str
    modifiable: bool = False  # người dùng có thể thay đổi bằng lối sống/điều trị
    nullable: bool = False    # cho phép bỏ trống (pipeline tự điền trung vị của dữ liệu huấn luyện)
    decimals: int = 1
    cap: float | None = None  # dữ liệu gốc gộp mọi giá trị từ mức này trở lên (tuổi 80+); mô hình nhận giá trị đã chặn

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
    blank: Any = None           # giá trị dùng khi ô bị bỏ trống (None = bắt buộc nhập)

    kind = "categorical"

    @property
    def values(self) -> list[Any]:
        return list(self.options)


Feature = NumericFeature | CategoricalFeature

_YES_NO = {0: "Không", 1: "Có"}
_YES_NO_UNKNOWN = {"no": "Không", "yes": "Có", "Unknown": "Không rõ"}

# Thứ tự khai báo = thứ tự cột của ma trận mô hình. Nguồn và cách mã hoá từng biến: ``sources.CODEBOOK``.
_FEATURE_LIST: tuple[Feature, ...] = (
    NumericFeature(
        name="age", label="Tuổi", unit="tuổi", minimum=18, maximum=100, default=50, step=1,
        train_min=18, train_max=100, cap=80,
        help="Tuổi tính theo năm, từ 18. Dữ liệu huấn luyện gộp mọi tuổi từ 80 trở lên thành một mức.",
        group=GROUP_BASIC, decimals=0,
    ),
    CategoricalFeature(
        name="gender", label="Giới tính", options={"Female": "Nữ", "Male": "Nam"}, default="Female",
        help="Giới tính sinh học được ghi nhận trong hồ sơ.", group=GROUP_BASIC,
    ),
    NumericFeature(
        # Khảo sát ghi BMI tới 99,8 nên lược đồ nhận tới 100; nhưng chỉ 0,05% hồ sơ huấn luyện vượt 70, nên từ 70
        # trở lên vẫn bị coi là "ngoài khoảng dữ liệu huấn luyện" và kèm cảnh báo.
        name="bmi", label="Chỉ số khối cơ thể (BMI)", unit="kg/m²", minimum=10, maximum=100, default=24, step=0.1,
        train_min=12.0, train_max=70.0,
        help="BMI = cân nặng (kg) chia cho bình phương chiều cao (m).",
        group=GROUP_VITALS, modifiable=True, nullable=True,
    ),
    CategoricalFeature(
        name="hypertension", label="Tăng huyết áp", options=_YES_NO, default=0,
        help="Đã được bác sĩ chẩn đoán tăng huyết áp.", group=GROUP_CONDITIONS,
    ),
    CategoricalFeature(
        name="high_cholesterol", label="Mỡ máu cao", options=_YES_NO_UNKNOWN, default="no", blank="Unknown",
        help="Đã được bác sĩ cho biết cholesterol máu cao. Chọn Không rõ nếu chưa từng xét nghiệm.",
        group=GROUP_CONDITIONS,
    ),
    CategoricalFeature(
        name="diabetes", label="Đái tháo đường",
        options={"no": "Không", "prediabetes": "Tiền đái tháo đường", "yes": "Có"}, default="no",
        help="Chẩn đoán của bác sĩ. Tiền đái tháo đường: đường huyết lúc đói 100-125 mg/dL (5,6-6,9 mmol/L).",
        group=GROUP_CONDITIONS,
    ),
    CategoricalFeature(
        name="heart_attack", label="Từng nhồi máu cơ tim", options=_YES_NO, default=0,
        help="Đã từng được chẩn đoán nhồi máu cơ tim.", group=GROUP_CONDITIONS,
    ),
    CategoricalFeature(
        name="coronary_disease", label="Bệnh mạch vành", options=_YES_NO, default=0,
        help="Đã được chẩn đoán bệnh mạch vành hoặc đau thắt ngực.", group=GROUP_CONDITIONS,
    ),
    CategoricalFeature(
        name="kidney_disease", label="Bệnh thận mạn", options=_YES_NO, default=0,
        help="Đã được chẩn đoán bệnh thận mạn (không tính sỏi thận, nhiễm trùng tiểu).", group=GROUP_CONDITIONS,
    ),
    CategoricalFeature(
        name="copd", label="Bệnh phổi tắc nghẽn mạn tính", options=_YES_NO, default=0,
        help="Đã được chẩn đoán COPD, khí phế thũng hoặc viêm phế quản mạn.", group=GROUP_CONDITIONS,
    ),
    CategoricalFeature(
        name="depression", label="Rối loạn trầm cảm", options=_YES_NO, default=0,
        help="Đã được chẩn đoán một rối loạn trầm cảm.", group=GROUP_CONDITIONS,
    ),
    CategoricalFeature(
        name="smoking_status", label="Hút thuốc",
        options={"never smoked": "Chưa bao giờ hút", "formerly smoked": "Đã bỏ thuốc", "smokes": "Đang hút",
                 "Unknown": "Không rõ"},
        default="never smoked", blank="Unknown",
        help="Tình trạng hút thuốc lá hiện tại.", group=GROUP_LIFESTYLE, modifiable=True,
    ),
    CategoricalFeature(
        name="heavy_drinking", label="Uống rượu bia nhiều", options=_YES_NO_UNKNOWN, default="no", blank="Unknown",
        help="Nam trên 14 đơn vị rượu mỗi tuần, nữ trên 7 (1 đơn vị ≈ 1 lon bia 330 ml).",
        group=GROUP_LIFESTYLE, modifiable=True,
    ),
    CategoricalFeature(
        name="physical_activity", label="Vận động thể lực", options=_YES_NO_UNKNOWN, default="yes", blank="Unknown",
        help="Trong 30 ngày qua có tập thể dục hay vận động ngoài công việc (đi bộ, chạy, làm vườn...).",
        group=GROUP_LIFESTYLE, modifiable=True,
    ),
    NumericFeature(
        name="pm25", label="Bụi mịn PM2.5", unit="µg/m³", minimum=0, maximum=150, default=7.5, step=0.1,
        train_min=4.6, train_max=11.1,
        help="Nồng độ PM2.5 trung bình năm tại nơi sống (trung bình 3 năm gần nhất). Để trống nếu không có số đo.",
        group=GROUP_ENVIRONMENT, nullable=True,
    ),
    NumericFeature(
        name="ozone", label="Ozone mặt đất", unit="ppb", minimum=0, maximum=150, default=41.0, step=0.5,
        train_min=11.0, train_max=51.0,
        help="Trung bình năm của nồng độ ozone 8 giờ lớn nhất mỗi ngày. Để trống nếu không có số đo.",
        group=GROUP_ENVIRONMENT, nullable=True,
    ),
    NumericFeature(
        name="no2", label="Khí NO2", unit="ppb", minimum=0, maximum=100, default=9.0, step=0.5,
        train_min=1.7, train_max=18.9,
        help="Nồng độ NO2 trung bình năm (chủ yếu từ giao thông). Để trống nếu không có số đo.",
        group=GROUP_ENVIRONMENT, nullable=True,
    ),
    NumericFeature(
        name="unhealthy_days", label="Ngày không khí xấu", unit="% số ngày", minimum=0, maximum=100, default=2.0,
        step=0.5, train_min=0.0, train_max=52.6,
        help="Tỉ lệ số ngày trong năm có chỉ số AQI trên 100. Để trống nếu không có số đo.",
        group=GROUP_ENVIRONMENT, nullable=True,
    ),
    NumericFeature(
        name="temperature", label="Nhiệt độ trung bình năm", unit="°C", minimum=-10, maximum=40, default=12.5,
        step=0.5, train_min=3.5, train_max=27.4,
        help="Nhiệt độ không khí trung bình năm tại nơi sống. Để trống nếu không có số đo.",
        group=GROUP_ENVIRONMENT, nullable=True,
    ),
)

FEATURES: dict[str, Feature] = {f.name: f for f in _FEATURE_LIST}
FEATURE_NAMES: list[str] = list(FEATURES)

NUMERIC_FEATURES = [f.name for f in _FEATURE_LIST if f.kind == "numeric"]
# Biến nhị phân: lựa chọn đúng là {0, 1} (đã ở dạng số trong dữ liệu).
BINARY_FEATURES = [f.name for f in _FEATURE_LIST if f.kind == "categorical" and set(f.options) == {0, 1}]
NOMINAL_FEATURES = [
    f.name for f in _FEATURE_LIST if f.kind == "categorical" and f.name not in BINARY_FEATURES
]
ENVIRONMENT_FEATURES = [f.name for f in _FEATURE_LIST if f.group == GROUP_ENVIRONMENT]
INDIVIDUAL_FEATURES = [name for name in FEATURE_NAMES if name not in ENVIRONMENT_FEATURES]
CAPPED = {f.name: f.cap for f in _FEATURE_LIST if f.kind == "numeric" and f.cap is not None}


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
_YES_WORDS = ("co", "1", "1.0", "x", "y", "yes", "true", "bi", "da chan doan")
_NO_WORDS = ("khong", "0", "0.0", "n", "no", "false", "binh thuong", "chua")
_OPTION_ALIASES: dict[str, dict[str, str]] = {
    "gender": {**dict.fromkeys(("m", "nam gioi", "trai"), "Male"), **dict.fromkeys(("f", "nu gioi", "gai"), "Female")},
    "high_cholesterol": {**dict.fromkeys((*_YES_WORDS, "cao", "roi loan mo mau", "mo mau cao"), "yes"),
                         **dict.fromkeys(_NO_WORDS, "no"),
                         **dict.fromkeys(("chua xet nghiem", "chua kiem tra", "chua do"), "Unknown")},
    "diabetes": {**dict.fromkeys((*_YES_WORDS, "dai thao duong", "tieu duong", "type 2", "tuyp 2", "type 1", "tuyp 1"), "yes"),
                 **dict.fromkeys(_NO_WORDS, "no"),
                 **dict.fromkeys(("tien dai thao duong", "tien tieu duong", "ranh gioi", "roi loan duong huyet"), "prediabetes")},
    "smoking_status": {
        # "Không" trong cột hút thuốc: người làm nhân sự ghi vậy cho người không hút; người đã bỏ thuốc ghi "Đã bỏ".
        **dict.fromkeys(("chua tung hut", "chua hut", "khong hut", "khong hut thuoc", "khong", "chua bao gio",
                         "chua tung"), "never smoked"),
        **dict.fromkeys(("da bo", "bo thuoc", "da cai", "cai thuoc", "da cai thuoc", "tung hut"), "formerly smoked"),
        **dict.fromkeys(("co", "co hut", "hut", "dang hut thuoc"), "smokes"),
    },
    "heavy_drinking": {**dict.fromkeys((*_YES_WORDS, "nhieu", "thuong xuyen", "uong nhieu"), "yes"),
                       **dict.fromkeys((*_NO_WORDS, "it", "thinh thoang", "khong uong", "xa giao"), "no")},
    "physical_activity": {**dict.fromkeys((*_YES_WORDS, "thuong xuyen", "deu", "co tap", "co van dong"), "yes"),
                          **dict.fromkeys((*_NO_WORDS, "it van dong", "khong tap", "khong van dong"), "no")},
}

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

    Rộng rãi hơn :func:`validate_profile` ở đầu vào, chặt như nhau ở đầu ra: chấp nhận dấu phẩy thập phân
    ("28,5"), Có/Không cho biến nhị phân, nhãn tiếng Việt hoặc chữ hoa/thường bất kỳ cho biến phân loại
    ("nam", "Đang hút", "dang hut"). Ô trống chỉ hợp lệ với biến số cho phép bỏ trống (BMI, các số đo môi
    trường - mô hình tự điền trung vị) và biến phân loại có mức "Không rõ" (mỡ máu, hút thuốc, rượu bia, vận động).
    """
    if name not in FEATURES:
        raise ProfileError(f"Yếu tố không tồn tại: {name}. Các yếu tố hợp lệ: {', '.join(FEATURE_NAMES)}.")
    feature = FEATURES[name]
    if is_blank(value):
        if feature.kind == "categorical" and feature.blank is not None:
            return feature.blank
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
    elif name in NOMINAL_FEATURES and name != "gender" and isinstance(value, (int, float)) and value in (0, 1):
        value = "yes" if int(value) == 1 else "no"        # ô số 0/1 trong Excel cho biến Có/Không/Không rõ
    if name in NOMINAL_FEATURES and not (isinstance(value, str) and value in feature.options):
        allowed = ", ".join(feature.options.values())     # nhãn tiếng Việt, dễ đọc hơn mã gốc
        if feature.blank is not None:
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
    """Điểm nên xem lại giữa các trường mà phép kiểm tra từng trường không phát hiện được.

    Đây là lời nhắc, không phải lỗi: hồ sơ vẫn được chấm đúng như đã khai. Trong dữ liệu khảo sát dùng để học,
    hơn một nửa số người từng nhồi máu cơ tim trả lời "không" cho câu hỏi bệnh mạch vành, và nhóm đó có tỉ lệ từng
    đột quỵ cao gấp nhiều lần mức chung. Từ chối chấm họ là bỏ đúng những người cần được mời khám nhất.
    """
    issues = []
    if profile["heart_attack"] == 1 and profile["coronary_disease"] == 0:
        issues.append("Hồ sơ ghi từng nhồi máu cơ tim nhưng không có bệnh mạch vành: phần mềm chấm đúng như đã khai; "
                      "nên kiểm tra lại cột Bệnh mạch vành.")
    return issues


def profiles_to_frame(profiles: Mapping[str, Any] | Iterable[Mapping[str, Any]]) -> pd.DataFrame:
    """Một hoặc nhiều hồ sơ -> DataFrame đúng thứ tự cột và kiểu dữ liệu của mô hình."""
    if isinstance(profiles, Mapping):
        profiles = [profiles]
    frame = pd.DataFrame([validate_profile(p) for p in profiles], columns=FEATURE_NAMES)
    return coerce_frame(frame)


def coerce_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Ép kiểu các cột đặc trưng của một DataFrame về đúng lược đồ (và chặn tuổi ở mức gộp của dữ liệu)."""
    frame = frame[FEATURE_NAMES].copy()
    for name in NUMERIC_FEATURES:
        frame[name] = frame[name].astype(float)
    for name, cap in CAPPED.items():
        frame[name] = frame[name].clip(upper=cap)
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
_CLEAN_AIR = {"pm25": 5.5, "ozone": 38.0, "no2": 5.0, "unhealthy_days": 0.5, "temperature": 12.0}
_TYPICAL_AIR = {"pm25": 7.5, "ozone": 41.0, "no2": 9.0, "unhealthy_days": 2.0, "temperature": 12.5}
_POLLUTED_AIR = {"pm25": 10.8, "ozone": 47.0, "no2": 17.0, "unhealthy_days": 18.0, "temperature": 18.0}

SAMPLE_PROFILES: dict[str, dict[str, Any]] = {
    "Nữ 35 tuổi, không bệnh nền, không khí sạch": {
        "age": 35, "gender": "Female", "bmi": 22.5, "hypertension": 0, "high_cholesterol": "no", "diabetes": "no",
        "heart_attack": 0, "coronary_disease": 0, "kidney_disease": 0, "copd": 0, "depression": 0,
        "smoking_status": "never smoked", "heavy_drinking": "no", "physical_activity": "yes", **_CLEAN_AIR,
    },
    "Nam 58 tuổi, tăng huyết áp, đang hút thuốc": {
        "age": 58, "gender": "Male", "bmi": 29.5, "hypertension": 1, "high_cholesterol": "yes", "diabetes": "prediabetes",
        "heart_attack": 0, "coronary_disease": 0, "kidney_disease": 0, "copd": 0, "depression": 0,
        "smoking_status": "smokes", "heavy_drinking": "yes", "physical_activity": "no", **_TYPICAL_AIR,
    },
    "Nam 76 tuổi, từng nhồi máu cơ tim, đái tháo đường, vùng ô nhiễm": {
        "age": 76, "gender": "Male", "bmi": 31.0, "hypertension": 1, "high_cholesterol": "yes", "diabetes": "yes",
        "heart_attack": 1, "coronary_disease": 1, "kidney_disease": 1, "copd": 0, "depression": 0,
        "smoking_status": "formerly smoked", "heavy_drinking": "no", "physical_activity": "no", **_POLLUTED_AIR,
    },
}
