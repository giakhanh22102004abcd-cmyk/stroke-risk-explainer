"""Giai đoạn 0-1 - Xây dựng pipeline, kiểm định chéo và tinh chỉnh mô hình.

Mọi mô hình và mọi chiến lược xử lý mất cân bằng đều đi qua *cùng một* pipeline

    tiền xử lý  ->  [lấy mẫu lại]  ->  bộ phân loại

Bước lấy mẫu lại (SMOTE, ADASYN, undersampling) nằm trong pipeline của
imbalanced-learn nên chỉ tác động lên phần huấn luyện của từng fold; dữ liệu
kiểm định luôn giữ nguyên phân bố thật.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
import optuna
import pandas as pd
import sklearn
from imblearn.over_sampling import ADASYN, SMOTE
from imblearn.pipeline import Pipeline
from imblearn.under_sampling import RandomUnderSampler
from lightgbm import LGBMClassifier
from sklearn.base import BaseEstimator, clone
from sklearn.ensemble import AdaBoostClassifier, GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

from . import config
from .evaluation import ranking_metrics
from .preprocessing import build_preprocessor

RS = config.RANDOM_STATE

# Các chiến lược xử lý mất cân bằng được so sánh ở Giai đoạn 0.
STRATEGIES: dict[str, str] = {
    "none": "Giữ nguyên phân bố",
    "class_weight": "Trọng số lớp (cân bằng)",
    "smote": "SMOTE",
    "adasyn": "ADASYN",
    "undersample": "Giảm mẫu lớp đa số",
}


# --- Pipeline ----------------------------------------------------------------
def _sampler(strategy: str, random_state: int):
    if strategy == "smote":
        return SMOTE(random_state=random_state)
    if strategy == "adasyn":
        return ADASYN(random_state=random_state)
    if strategy == "undersample":
        return RandomUnderSampler(random_state=random_state)
    return None


def build_pipeline(estimator: BaseEstimator, strategy: str = "none", random_state: int = RS) -> Pipeline:
    """Ghép tiền xử lý, bước lấy mẫu lại (nếu có) và bộ phân loại."""
    if strategy not in STRATEGIES:
        raise ValueError(f"Chiến lược không hợp lệ: {strategy!r}. Chọn một trong {list(STRATEGIES)}.")
    steps: list[tuple[str, Any]] = [("preprocess", build_preprocessor())]
    sampler = _sampler(strategy, random_state)
    if sampler is not None:
        steps.append(("sample", sampler))
    steps.append(("clf", estimator))
    return Pipeline(steps)


def fit_pipeline(pipeline: Pipeline, X: pd.DataFrame, y: pd.Series, strategy: str = "none") -> Pipeline:
    """Huấn luyện pipeline.

    Chiến lược ``class_weight`` được thực hiện bằng trọng số mẫu "balanced" để áp
    dụng thống nhất cho mọi bộ phân loại (không phải mô hình nào cũng có tham số
    ``class_weight``).
    """
    if strategy == "class_weight":
        pipeline.fit(X, y, clf__sample_weight=compute_sample_weight("balanced", y))
    else:
        pipeline.fit(X, y)
    return pipeline


def positive_proba(pipeline: Pipeline, X: pd.DataFrame) -> np.ndarray:
    """Xác suất thuộc lớp dương (đột quỵ)."""
    return pipeline.predict_proba(X)[:, 1]


# --- Kiểm định chéo ----------------------------------------------------------
@dataclass
class CVResult:
    oof: np.ndarray        # dự đoán ngoài mẫu (out-of-fold), trung bình qua các lần lặp
    folds: pd.DataFrame    # thước đo của từng fold

    def summary(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for metric in ("auc_pr", "roc_auc", "brier"):
            out[f"{metric}_mean"] = float(self.folds[metric].mean())
            out[f"{metric}_std"] = float(self.folds[metric].std(ddof=1))
        return out


def cross_validate(
    estimator: BaseEstimator,
    X: pd.DataFrame,
    y: pd.Series,
    strategy: str = "none",
    n_splits: int = config.CV_FOLDS,
    n_repeats: int = config.CV_REPEATS,
    random_state: int = RS,
) -> CVResult:
    """Kiểm định chéo phân tầng lặp lại; trả về dự đoán ngoài mẫu và thước đo từng fold."""
    cv = RepeatedStratifiedKFold(n_splits=n_splits, n_repeats=n_repeats, random_state=random_state)
    oof_sum = np.zeros(len(y))
    rows = []
    for fold, (train_idx, valid_idx) in enumerate(cv.split(X, y)):
        pipeline = build_pipeline(clone(estimator), strategy, random_state + fold)
        fit_pipeline(pipeline, X.iloc[train_idx], y.iloc[train_idx], strategy)
        proba = positive_proba(pipeline, X.iloc[valid_idx])
        oof_sum[valid_idx] += proba
        rows.append({"fold": fold, **ranking_metrics(y.iloc[valid_idx], proba)})
    return CVResult(oof=oof_sum / n_repeats, folds=pd.DataFrame(rows))


# --- Danh mục mô hình --------------------------------------------------------
@dataclass(frozen=True)
class ModelSpec:
    key: str
    label: str
    family: str                                   # "tree" hoặc "linear"
    build: Callable[[dict[str, Any]], BaseEstimator]
    defaults: dict[str, Any]
    space: Callable[[optuna.Trial], dict[str, Any]] | None = None  # None = không tinh chỉnh
    note: str = ""

    def estimator(self, params: dict[str, Any] | None = None) -> BaseEstimator:
        return self.build({**self.defaults, **(params or {})})


def _adaboost(params: dict[str, Any]) -> AdaBoostClassifier:
    kwargs: dict[str, Any] = dict(
        estimator=DecisionTreeClassifier(max_depth=1, random_state=RS), random_state=RS, **params
    )
    # scikit-learn < 1.6 mặc định dùng SAMME.R (đã bị loại bỏ); từ 1.6 chỉ còn SAMME.
    if tuple(int(part) for part in sklearn.__version__.split(".")[:2]) < (1, 6):
        kwargs["algorithm"] = "SAMME"
    return AdaBoostClassifier(**kwargs)


def _gb_space(trial: optuna.Trial) -> dict[str, Any]:
    return {
        "n_estimators": trial.suggest_int("n_estimators", 100, 500, step=50),
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
        "max_depth": trial.suggest_int("max_depth", 2, 4),
        "subsample": trial.suggest_float("subsample", 0.6, 1.0),
        "min_samples_leaf": trial.suggest_int("min_samples_leaf", 10, 60),
    }


def _xgb_space(trial: optuna.Trial) -> dict[str, Any]:
    return {
        "n_estimators": trial.suggest_int("n_estimators", 100, 600, step=50),
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
        "max_depth": trial.suggest_int("max_depth", 2, 5),
        "min_child_weight": trial.suggest_float("min_child_weight", 1.0, 15.0),
        "subsample": trial.suggest_float("subsample", 0.6, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
        "reg_lambda": trial.suggest_float("reg_lambda", 0.1, 10.0, log=True),
    }


def _lgbm_space(trial: optuna.Trial) -> dict[str, Any]:
    return {
        "n_estimators": trial.suggest_int("n_estimators", 100, 600, step=50),
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
        "num_leaves": trial.suggest_int("num_leaves", 4, 24),
        "min_child_samples": trial.suggest_int("min_child_samples", 15, 80),
        "subsample": trial.suggest_float("subsample", 0.6, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
        "reg_lambda": trial.suggest_float("reg_lambda", 0.1, 10.0, log=True),
    }


MODEL_SPECS: dict[str, ModelSpec] = {
    spec.key: spec
    for spec in (
        ModelSpec(
            key="decision_tree",
            label="Decision Tree",
            family="tree",
            build=lambda p: DecisionTreeClassifier(random_state=RS, **p),
            defaults={"max_depth": 5, "min_samples_leaf": 20},
            note="Mốc so sánh: một cây đơn, dễ diễn giải.",
        ),
        ModelSpec(
            key="random_forest",
            label="Random Forest",
            family="tree",
            build=lambda p: RandomForestClassifier(random_state=RS, n_jobs=-1, **p),
            defaults={"n_estimators": 400, "min_samples_leaf": 10, "max_features": "sqrt"},
            note="Bagging: giảm phương sai bằng cách lấy trung bình nhiều cây.",
        ),
        ModelSpec(
            key="adaboost",
            label="AdaBoost",
            family="tree",
            build=_adaboost,
            defaults={"n_estimators": 300, "learning_rate": 0.5},
            note="Boosting cổ điển trên các gốc cây (stump).",
        ),
        ModelSpec(
            key="gradient_boosting",
            label="Gradient Boosting",
            family="tree",
            build=lambda p: GradientBoostingClassifier(random_state=RS, **p),
            defaults={"n_estimators": 200, "learning_rate": 0.05, "max_depth": 3,
                      "subsample": 0.8, "min_samples_leaf": 20},
            space=_gb_space,
            note="Gradient boosting của scikit-learn, tinh chỉnh bằng Optuna.",
        ),
        ModelSpec(
            key="xgboost",
            label="XGBoost",
            family="tree",
            build=lambda p: XGBClassifier(
                random_state=RS, n_jobs=1, tree_method="hist", eval_metric="logloss", **p
            ),
            defaults={"n_estimators": 200, "learning_rate": 0.05, "max_depth": 3,
                      "min_child_weight": 5.0, "subsample": 0.8, "colsample_bytree": 0.8,
                      "reg_lambda": 1.0},
            space=_xgb_space,
            note="Gradient boosting có điều chuẩn, tinh chỉnh bằng Optuna.",
        ),
        ModelSpec(
            key="lightgbm",
            label="LightGBM",
            family="tree",
            build=lambda p: LGBMClassifier(
                random_state=RS, n_jobs=1, verbose=-1, subsample_freq=1, **p
            ),
            defaults={"n_estimators": 200, "learning_rate": 0.05, "num_leaves": 8,
                      "min_child_samples": 30, "subsample": 0.8, "colsample_bytree": 0.8,
                      "reg_lambda": 1.0},
            space=_lgbm_space,
            note="Gradient boosting theo lá (leaf-wise), tinh chỉnh bằng Optuna.",
        ),
        ModelSpec(
            key="logistic_regression",
            label="Logistic Regression",
            family="linear",
            build=lambda p: LogisticRegression(max_iter=2000, random_state=RS, **p),
            defaults={"C": 1.0},
            note="Mô hình tuyến tính tham chiếu (không thuộc họ cây).",
        ),
    )
}

REFERENCE_MODEL = "lightgbm"      # bộ học tham chiếu dùng để so sánh chiến lược ở Giai đoạn 0
BASELINE_MODEL = "decision_tree"


# --- Tinh chỉnh siêu tham số -------------------------------------------------
def tune(
    spec: ModelSpec,
    X: pd.DataFrame,
    y: pd.Series,
    strategy: str = "none",
    n_trials: int = config.OPTUNA_TRIALS,
    random_state: int = RS,
) -> tuple[dict[str, Any], float]:
    """Tìm siêu tham số bằng Optuna (TPE), tối đa hoá AUC-PR trung bình qua 5 fold.

    Phép thử đầu tiên luôn là bộ tham số mặc định, nên kết quả tinh chỉnh không
    bao giờ kém hơn mặc định trên cùng các fold.
    """
    if spec.space is None:
        raise ValueError(f"Mô hình {spec.label} không khai báo không gian tìm kiếm.")
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    folds = list(
        StratifiedKFold(n_splits=config.CV_FOLDS, shuffle=True, random_state=random_state).split(X, y)
    )

    def objective(trial: optuna.Trial) -> float:
        params = spec.space(trial)
        scores: list[float] = []
        for step, (train_idx, valid_idx) in enumerate(folds):
            pipeline = build_pipeline(spec.estimator(params), strategy, random_state)
            fit_pipeline(pipeline, X.iloc[train_idx], y.iloc[train_idx], strategy)
            scores.append(
                average_precision_score(y.iloc[valid_idx], positive_proba(pipeline, X.iloc[valid_idx]))
            )
            trial.report(float(np.mean(scores)), step)
            if trial.should_prune():
                raise optuna.TrialPruned()
        return float(np.mean(scores))

    study = optuna.create_study(
        direction="maximize",
        sampler=optuna.samplers.TPESampler(seed=random_state),
        pruner=optuna.pruners.MedianPruner(n_startup_trials=8, n_warmup_steps=1),
    )
    study.enqueue_trial(spec.defaults)
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    return dict(study.best_params), float(study.best_value)
