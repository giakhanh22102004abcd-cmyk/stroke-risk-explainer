"""Fixture dùng chung: một Prediction Engine nhỏ, huấn luyện nhanh, độc lập với thư mục models/."""

from __future__ import annotations

import os

# Đặt trước khi nạp gói: bộ kiểm thử không bao giờ đọc tệp .env thật (nơi có thể chứa khoá API).
os.environ["STROKE_ADVISOR_ENV_FILE"] = ""

import pytest  # noqa: E402

from stroke_advisor import config, data, evaluation  # noqa: E402
from stroke_advisor.modeling import MODEL_SPECS, build_pipeline, fit_pipeline, positive_proba  # noqa: E402
from stroke_advisor.prediction_engine import PredictionEngine  # noqa: E402
from stroke_advisor.schema import SAMPLE_PROFILES  # noqa: E402

ANTHROPIC_VARIABLES = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL")


@pytest.fixture(autouse=True)
def no_real_credentials(monkeypatch):
    """Thông tin đăng nhập có sẵn trong môi trường không bao giờ lọt vào một bài kiểm thử."""
    for name in ANTHROPIC_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("CLAUDECODE", raising=False)


@pytest.fixture(scope="session")
def dataset():
    return data.load_dataset()


@pytest.fixture(scope="session")
def splits(dataset):
    return data.split(dataset)


@pytest.fixture(scope="session")
def engine(splits) -> PredictionEngine:
    X_train, X_test, y_train, y_test = splits
    pipeline = fit_pipeline(build_pipeline(MODEL_SPECS["lightgbm"].estimator()), X_train, y_train)
    train_proba = positive_proba(pipeline, X_train)
    thresholds = {
        "screening": evaluation.threshold_for_recall(y_train, train_proba, config.TARGET_RECALL),
        "high": evaluation.threshold_for_recall(y_train, train_proba, config.HIGH_BAND_RECALL),
    }
    bands = evaluation.risk_band_table(y_test, positive_proba(pipeline, X_test), **{
        "low_cut": thresholds["screening"], "high_cut": thresholds["high"]})
    return PredictionEngine(
        pipeline=pipeline,
        metadata={"model_label": "LightGBM (test)"},
        thresholds=thresholds,
        background=X_train.sample(100, random_state=0),
        reference_proba=train_proba,
        band_rates=bands["observed_rate"].to_dict(),
    )


@pytest.fixture
def profile() -> dict:
    return dict(SAMPLE_PROFILES["Nam 58 tuổi, tăng huyết áp, đang hút thuốc"])
