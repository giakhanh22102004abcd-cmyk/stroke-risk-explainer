"""Tiền xử lý đặc trưng dùng chung cho mọi mô hình.

Bộ tiền xử lý luôn nằm *bên trong* pipeline nên chỉ học tham số (trung vị,
trung bình, độ lệch chuẩn) từ phần dữ liệu huấn luyện của từng fold.
"""

from __future__ import annotations

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .schema import BINARY_FEATURES, FEATURES, NOMINAL_FEATURES, NUMERIC_FEATURES


def build_preprocessor() -> ColumnTransformer:
    """Tạo bộ tiền xử lý chưa huấn luyện.

    * Biến số: điền khuyết bằng trung vị (chỉ ``bmi`` có giá trị thiếu) rồi chuẩn
      hoá. Mô hình cây không cần chuẩn hoá, nhưng SMOTE/ADASYN (dựa trên khoảng
      cách) và hồi quy logistic thì cần - chuẩn hoá sẵn giúp mọi mô hình và mọi
      chiến lược dùng chung đúng một pipeline.
    * Biến nhị phân 0/1: giữ nguyên.
    * Biến định danh: one-hot với danh mục cố định lấy từ lược đồ, nhờ đó số cột
      không phụ thuộc vào fold nào đang được huấn luyện.

    Không dùng cột "bmi bị thiếu" làm đặc trưng: trong bộ dữ liệu này việc thiếu
    BMI gắn với ca đột quỵ (một dạng rò rỉ do cách thu thập), và người dùng ứng
    dụng luôn có thể tự nhập BMI.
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


def encoded_feature_groups(preprocessor: ColumnTransformer) -> list[str]:
    """Với mỗi cột sau mã hoá, trả về tên đặc trưng gốc sinh ra cột đó.

    Dùng để cộng gộp đóng góp SHAP của các cột one-hot về lại một đặc trưng gốc
    (ví dụ 4 cột ``smoking_status_*`` -> ``smoking_status``).
    """
    groups = list(NUMERIC_FEATURES) + list(BINARY_FEATURES)
    encoder: OneHotEncoder = preprocessor.named_transformers_["nominal"]
    drop_idx = encoder.drop_idx_ if encoder.drop_idx_ is not None else [None] * len(NOMINAL_FEATURES)
    for name, categories, dropped in zip(NOMINAL_FEATURES, encoder.categories_, drop_idx):
        groups += [name] * (len(categories) - (0 if dropped is None else 1))
    return groups
