"""Fixture dùng chung: một Prediction Engine nhỏ, huấn luyện nhanh, độc lập với thư mục models/."""

from __future__ import annotations

import os
from pathlib import Path

# Đặt trước khi nạp gói: bộ kiểm thử không bao giờ đọc tệp .env thật (nơi có thể chứa khoá API).
os.environ["STROKE_ADVISOR_ENV_FILE"] = ""

import pytest  # noqa: E402

from stroke_advisor import config, data, evaluation  # noqa: E402
from stroke_advisor.modeling import MODEL_SPECS, fit_model, positive_proba  # noqa: E402
from stroke_advisor.prediction_engine import PredictionEngine  # noqa: E402
from stroke_advisor.schema import SAMPLE_PROFILES, TARGET, YEAR_COLUMN, coerce_frame  # noqa: E402

ANTHROPIC_VARIABLES = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL")
# Mẫu ngẫu nhiên 40.000 hồ sơ (hạt giống 0) của data/processed/dataset.parquet, giữ đủ mọi cột: đủ để mô hình có
# hành vi hợp lý, đủ nhỏ để bộ kiểm thử chạy nhanh và không phụ thuộc vào việc đã dựng bộ dữ liệu đầy đủ hay chưa.
SAMPLE_PATH = Path(__file__).parent / "data" / "sample.parquet"


@pytest.fixture(autouse=True)
def no_real_credentials(monkeypatch):
    """Thông tin đăng nhập có sẵn trong môi trường không bao giờ lọt vào một bài kiểm thử."""
    for name in ANTHROPIC_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("CLAUDECODE", raising=False)


@pytest.fixture(scope="session")
def dataset():
    """Mẫu của bộ dữ liệu đã ghép (BRFSS + EPA), giữ đủ mọi cột."""
    return data.load_dataset(SAMPLE_PATH)


@pytest.fixture(scope="session")
def splits(dataset):
    """(X_train, X_test, y_train, y_test): các năm phát triển để huấn luyện, năm 2025 để kiểm định."""
    dev = dataset[dataset[YEAR_COLUMN].isin(config.DEV_YEARS)].reset_index(drop=True)
    test = dataset[dataset[YEAR_COLUMN] == config.TEST_YEAR].reset_index(drop=True)
    return coerce_frame(dev), coerce_frame(test), dev[TARGET].astype(int), test[TARGET].astype(int)


@pytest.fixture(scope="session")
def engine(splits) -> PredictionEngine:
    X_train, X_test, y_train, y_test = splits
    pipeline = fit_model(MODEL_SPECS["lightgbm_monotone"].make({"n_estimators": 150, "num_leaves": 15}), X_train, y_train)
    train_proba = positive_proba(pipeline, X_train)
    thresholds = {
        "screening": evaluation.threshold_for_recall(y_train, train_proba, config.TARGET_RECALL),
        "high": evaluation.threshold_for_recall(y_train, train_proba, config.HIGH_BAND_RECALL),
    }
    test_proba = positive_proba(pipeline, X_test)
    bands = evaluation.risk_band_table(y_test, test_proba, low_cut=thresholds["screening"], high_cut=thresholds["high"])
    at = evaluation.threshold_metrics(y_test, test_proba, thresholds["screening"])
    return PredictionEngine(
        pipeline=pipeline,
        metadata={
            "model_label": "LightGBM (test)", "model_key": "lightgbm_monotone", "trained_on": "2026-01-01",
            "n_train": len(X_train), "n_test": len(X_test), "test_year": config.TEST_YEAR,
            "prevalence": float(y_train.mean()), "test_strokes": int(y_test.sum()),
            "test_at_screening": at,
            "test_by_age": evaluation.age_group_metrics(y_test, test_proba, X_test["age"], thresholds["screening"]),
            "bands": bands.reset_index().to_dict(orient="records"),
            "gains": evaluation.gains_table(y_test, test_proba).reset_index().to_dict(orient="records"),
        },
        thresholds=thresholds,
        background=X_train.sample(100, random_state=0),
        reference_proba=train_proba,
        band_rates=bands["observed_rate"].to_dict(),
    )


@pytest.fixture(scope="session")
def engine_with_sets(engine) -> PredictionEngine:
    """Engine thử có thêm bộ ngưỡng cho người đang đi làm, dựng như ``training.attach_support`` dựng cho engine thật.

    Mẫu thử không có dự đoán ngoài fold, nên dùng dự đoán trên chính dữ liệu học thay cho chúng: đủ để kiểm tra luồng
    dữ liệu, không dùng để đánh giá mô hình. Engine gốc của conftest giữ nguyên (không có bộ theo quần thể).
    """
    import copy

    from stroke_advisor import training

    dev, test = data.load_splits(SAMPLE_PATH)
    sets = training.threshold_sets(dev, engine.predict_proba_frame(dev.X), test, engine.predict_proba_frame(test.X),
                                   engine.thresholds)
    twin = copy.copy(engine)
    twin.metadata = {**engine.metadata, "threshold_sets": sets}
    return twin


@pytest.fixture
def profile() -> dict:
    return dict(SAMPLE_PROFILES["Nam 58 tuổi, tăng huyết áp, đang hút thuốc"])
