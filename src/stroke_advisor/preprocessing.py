"""Tiền xử lý đặc trưng dùng chung cho mọi mô hình bảng.

Bộ tiền xử lý luôn nằm *bên trong* pipeline nên chỉ học tham số (trung vị, trung bình, độ lệch chuẩn) từ phần
dữ liệu huấn luyện của từng fold.
"""

from __future__ import annotations

from typing import Sequence

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .schema import BINARY_FEATURES, FEATURES, NOMINAL_FEATURES, NUMERIC_FEATURES


def build_preprocessor() -> ColumnTransformer:
    """Tạo bộ tiền xử lý chưa huấn luyện.

    * Biến số: điền khuyết bằng trung vị rồi chuẩn hoá. BMI thiếu ở khoảng 10% hồ sơ (9,0% đến 11,4% tuỳ năm;
      người trả lời không khai cân nặng hoặc chiều cao), chỉ số môi trường thiếu ở các vùng không có trạm quan trắc. Mô hình cây không cần chuẩn hoá,
      nhưng hồi quy logistic và SMOTE thì cần - chuẩn hoá sẵn giúp mọi mô hình dùng chung đúng một pipeline.
    * Biến nhị phân 0/1: giữ nguyên.
    * Biến định danh: one-hot với danh mục cố định lấy từ lược đồ, nhờ đó số cột không phụ thuộc vào fold nào
      đang được huấn luyện. "Không rõ" là một danh mục thật (người trả lời từ chối hoặc chưa từng xét nghiệm).

    Không dùng cột "giá trị bị thiếu" làm đặc trưng: việc thiếu một chỉ số phản ánh cách thu thập dữ liệu chứ
    không phải sinh học, và người dùng ứng dụng luôn có thể tự nhập chỉ số đó.
    """
    numeric = Pipeline(
        [("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]
    )
    nominal = OneHotEncoder(
        categories=[FEATURES[name].values for name in NOMINAL_FEATURES],
        drop="if_binary",
        handle_unknown="error",
        sparse_output=False,
        dtype=float,
    )
    return ColumnTransformer(
        [
            ("numeric", numeric, NUMERIC_FEATURES),
            ("binary", "passthrough", BINARY_FEATURES),
            ("nominal", nominal, NOMINAL_FEATURES),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def build_generic_preprocessor(columns: Sequence[str]) -> ColumnTransformer:
    """Bộ tiền xử lý cho một tập cột bất kỳ - chỉ dùng trong *phân tích độ nhạy* (thêm/bớt nhóm biến).

    Cột thuộc lược đồ được xử lý như trên; cột phụ ``x_*`` (học vấn, chủng tộc, sức khỏe tự đánh giá...) là
    biến phân loại, được one-hot với danh mục học từ dữ liệu.
    """
    numeric = [c for c in columns if c in NUMERIC_FEATURES]
    binary = [c for c in columns if c in BINARY_FEATURES]
    nominal = [c for c in columns if c in NOMINAL_FEATURES]
    extra = [c for c in columns if c not in FEATURES]
    steps = []
    if numeric:
        steps.append(("numeric", Pipeline([("impute", SimpleImputer(strategy="median")),
                                           ("scale", StandardScaler())]), numeric))
    if binary:
        steps.append(("binary", "passthrough", binary))
    if nominal:
        steps.append(("nominal", OneHotEncoder(categories=[FEATURES[name].values for name in nominal],
                                               drop="if_binary", sparse_output=False, dtype=float), nominal))
    if extra:
        steps.append(("extra", Pipeline([
            ("impute", SimpleImputer(strategy="constant", fill_value="Unknown")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=float)),
        ]), extra))
    return ColumnTransformer(steps, remainder="drop", verbose_feature_names_out=False)


def encoded_feature_groups(preprocessor: ColumnTransformer) -> list[str]:
    """Với mỗi cột sau mã hoá, trả về tên đặc trưng gốc sinh ra cột đó.

    Dùng để cộng gộp đóng góp SHAP của các cột one-hot về lại một đặc trưng gốc
    (ví dụ 3 cột ``smoking_status_*`` -> ``smoking_status``).
    """
    groups = list(NUMERIC_FEATURES) + list(BINARY_FEATURES)
    encoder: OneHotEncoder = preprocessor.named_transformers_["nominal"]
    drop_idx = encoder.drop_idx_ if encoder.drop_idx_ is not None else [None] * len(NOMINAL_FEATURES)
    for name, categories, dropped in zip(NOMINAL_FEATURES, encoder.categories_, drop_idx):
        groups += [name] * (len(categories) - (0 if dropped is None else 1))
    return groups
