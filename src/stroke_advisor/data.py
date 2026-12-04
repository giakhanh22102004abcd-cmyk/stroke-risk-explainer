"""Giai đoạn 0 - Nạp, làm sạch và chia dữ liệu.

Dữ liệu gốc trong ``data/raw`` không bao giờ bị sửa. Mọi bước làm sạch đều là
mã chạy lại được, và tập kiểm thử được tách ra ngay từ đầu để không rò rỉ thông
tin vào các bước chọn chiến lược, tinh chỉnh hay chọn ngưỡng.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

from . import config
from .schema import FEATURE_NAMES, FEATURES, ID_COLUMN, TARGET, coerce_frame


def load_raw(path: Path | str = config.RAW_DATA_PATH) -> pd.DataFrame:
    """Đọc file CSV gốc; chuỗi 'N/A' được hiểu là giá trị thiếu."""
    return pd.read_csv(path, na_values=["N/A"])


def quality_report(raw: pd.DataFrame) -> pd.DataFrame:
    """Bảng chất lượng dữ liệu: kiểu, số giá trị thiếu, số giá trị khác nhau."""
    report = pd.DataFrame(
        {
            "dtype": raw.dtypes.astype(str),
            "missing_count": raw.isna().sum(),
            "missing_percent": (raw.isna().mean() * 100).round(2),
            "n_unique": raw.nunique(dropna=False),
        }
    )
    report.index.name = "column"
    return report


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Làm sạch tối thiểu, có lý do rõ ràng cho từng bước.

    * Bỏ cột ``id``: chỉ là mã hồ sơ, không mang thông tin dự báo.
    * Bỏ các dòng có giá trị phân loại nằm ngoài lược đồ. Thực tế chỉ có đúng
      1 dòng ``gender = "Other"`` - quá ít để mô hình học được điều gì.
    * Giữ nguyên giá trị thiếu của ``bmi``: việc điền khuyết thuộc về pipeline
      huấn luyện (chỉ học từ tập train) để tránh rò rỉ dữ liệu.
    """
    frame = raw.drop(columns=[ID_COLUMN], errors="ignore").copy()
    for name, feature in FEATURES.items():
        if feature.kind == "categorical":
            frame = frame[frame[name].isin(feature.values)]
    frame = frame.reset_index(drop=True)
    cleaned = coerce_frame(frame)
    cleaned[TARGET] = frame[TARGET].astype(int).to_numpy()
    return cleaned


def load_dataset(path: Path | str = config.RAW_DATA_PATH) -> pd.DataFrame:
    """Dữ liệu đã làm sạch, sẵn sàng cho phân tích và huấn luyện."""
    return clean(load_raw(path))


def split(
    dataset: pd.DataFrame,
    test_size: float = config.TEST_SIZE,
    random_state: int = config.RANDOM_STATE,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Chia train/test có phân tầng theo nhãn để giữ nguyên tỉ lệ ~5% dương tính."""
    X = dataset[FEATURE_NAMES]
    y = dataset[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, stratify=y, random_state=random_state
    )
    return (
        X_train.reset_index(drop=True),
        X_test.reset_index(drop=True),
        y_train.reset_index(drop=True),
        y_test.reset_index(drop=True),
    )


def load_split() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Nạp dữ liệu, chia train/test và lưu hai tập vào ``data/processed``."""
    config.ensure_dirs()
    X_train, X_test, y_train, y_test = split(load_dataset())
    X_train.assign(**{TARGET: y_train}).to_csv(config.PROCESSED_DIR / "train.csv", index=False)
    X_test.assign(**{TARGET: y_test}).to_csv(config.PROCESSED_DIR / "test.csv", index=False)
    return X_train, X_test, y_train, y_test
