"""Giai đoạn 0-1 - Danh mục mô hình, kiểm định chéo theo vùng và tinh chỉnh siêu tham số.

Mọi mô hình bảng (tuyến tính, cây) đi qua *cùng một* pipeline

    tiền xử lý  ->  [lấy mẫu lại]  ->  bộ phân loại

còn mô hình học sâu (:mod:`stroke_advisor.deep`) tự lo phần mã hoá của nó. Dù thuộc họ nào, mô hình cũng
được chấm bằng đúng một giao thức: **GroupKFold phân tầng theo vùng đô thị** - mỗi fold kiểm định trên những
vùng mô hình chưa từng thấy. Đây là điều kiện bắt buộc khi có đặc trưng môi trường: mọi người trong cùng một
vùng mang cùng giá trị PM2.5, nên chia fold ngẫu nhiên sẽ cho phép mô hình "nhớ mặt" thành phố.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable

import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline
from imblearn.under_sampling import RandomUnderSampler
from lightgbm import LGBMClassifier
from sklearn.base import BaseEstimator
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.utils.class_weight import compute_sample_weight

from . import config
from .evaluation import ranking_metrics
from .preprocessing import build_preprocessor, encoded_feature_groups
from .schema import FEATURE_NAMES

if TYPE_CHECKING:   # optuna, xgboost, catboost, torch chỉ cần khi huấn luyện lại: nạp lúc dùng để bản
    import optuna   # triển khai (web) không phải cài chúng
    from xgboost import XGBClassifier

RS = config.RANDOM_STATE

# Các chiến lược xử lý mất cân bằng được so sánh ở Giai đoạn 0.
STRATEGIES: dict[str, str] = {
    "none": "Giữ nguyên phân bố",
    "class_weight": "Trọng số lớp (cân bằng)",
    "smote": "SMOTE",
    "undersample": "Giảm mẫu lớp đa số",
}

# Hướng tác động đã được y văn xác lập (xem guidelines.py). Mô hình "ràng buộc đơn điệu" bị cấm học ngược các
# hướng này: nguy cơ không được giảm khi tuổi tăng, khi có thêm bệnh nền, hay khi không khí bẩn hơn. BMI, ozone
# và nhiệt độ để tự do vì quan hệ với đột quỵ không đơn điệu hoặc bằng chứng chưa thống nhất.
MONOTONE_INCREASING = (
    "age", "hypertension", "heart_attack", "coronary_disease", "kidney_disease", "copd", "depression",
    "pm25", "no2", "unhealthy_days",
)
# Mức ràng buộc nhẹ hơn: chỉ ba biến ô nhiễm không khí. Đây là nhóm biến có tín hiệu yếu nhất (đo ở cấp vùng đô
# thị) nên dễ bị mô hình học ngược nhất, và cũng là nhóm người dùng hay đem ra mô phỏng "nếu... thì" nhất.
MONOTONE_ENVIRONMENT = ("pm25", "no2", "unhealthy_days")
# Mức ở giữa: thêm tuổi. Bản chỉ ràng buộc ô nhiễm cho con số *giảm* khi tuổi tăng ở hồ sơ có rất nhiều bệnh nền
# (cùng một hồ sơ: 66% ở tuổi 21, 46% ở tuổi 80), vì dữ liệu khảo sát có những người trẻ trả lời "có" cho mọi câu
# hỏi, kể cả câu hỏi đột quỵ. Tuổi là yếu tố có bằng chứng mạnh nhất nên được cấm học ngược trước các bệnh nền.
MONOTONE_AGE_ENVIRONMENT = ("age", *MONOTONE_ENVIRONMENT)
# Bậc thang ràng buộc, mức chặt nhất đứng trước. training.select() chọn mức chặt nhất còn nằm trong dung sai.
MONOTONE_LADDER: dict[str, tuple[str, ...]] = {
    "lightgbm_monotone": MONOTONE_INCREASING,
    "lightgbm_age_env_monotone": MONOTONE_AGE_ENVIRONMENT,
    "lightgbm_env_monotone": MONOTONE_ENVIRONMENT,
}


# --- Pipeline ----------------------------------------------------------------
def _sampler(strategy: str, random_state: int):
    if strategy == "smote":
        return SMOTE(random_state=random_state)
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


def fit_model(model, X: pd.DataFrame, y: pd.Series, strategy: str = "none"):
    """Huấn luyện một mô hình (pipeline bảng hoặc mô hình học sâu).

    Chiến lược ``class_weight`` được thực hiện bằng trọng số mẫu "balanced" để áp dụng thống nhất cho mọi bộ
    phân loại (không phải mô hình nào cũng có tham số ``class_weight``).
    """
    if strategy == "class_weight":
        model.fit(X, y, clf__sample_weight=compute_sample_weight("balanced", y))
    else:
        model.fit(X, y)
    return model


def positive_proba(model, X: pd.DataFrame) -> np.ndarray:
    """Xác suất thuộc lớp dương (đột quỵ)."""
    return np.asarray(model.predict_proba(X))[:, 1]


def monotone_vector(features: tuple[str, ...] = MONOTONE_INCREASING) -> list[int]:
    """Véc-tơ ràng buộc (+1/0) theo đúng thứ tự cột sau tiền xử lý."""
    groups = encoded_feature_groups(build_preprocessor().fit(_schema_probe()))
    return [1 if name in features else 0 for name in groups]


def _schema_probe() -> pd.DataFrame:
    """Vài hồ sơ mẫu đủ để dựng bộ tiền xử lý (danh mục one-hot cố định theo lược đồ, không phụ thuộc dữ liệu)."""
    from .schema import SAMPLE_PROFILES, profiles_to_frame

    return profiles_to_frame(list(SAMPLE_PROFILES.values()))


# --- Kiểm định chéo ----------------------------------------------------------
def grouped_folds(y, groups, n_splits: int = config.CV_FOLDS, random_state: int = RS) -> list[tuple[np.ndarray, np.ndarray]]:
    """Các fold phân tầng theo nhãn và *không chia cắt vùng đô thị*: một vùng chỉ nằm ở đúng một fold."""
    cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=random_state)
    return list(cv.split(np.zeros(len(y)), y, groups))


@dataclass
class CVResult:
    oof: np.ndarray        # dự đoán ngoài mẫu (out-of-fold): mỗi hồ sơ được chấm bởi mô hình chưa thấy vùng của nó
    folds: pd.DataFrame    # thước đo của từng fold

    def summary(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for metric in ("auc_pr", "roc_auc", "brier"):
            out[f"{metric}_mean"] = float(self.folds[metric].mean())
            out[f"{metric}_std"] = float(self.folds[metric].std(ddof=1))
        return out


def cross_validate(
    make: Callable[[], Any],
    X: pd.DataFrame,
    y: pd.Series,
    folds: list[tuple[np.ndarray, np.ndarray]],
    strategy: str = "none",
    log: Callable[[str], None] | None = None,
) -> CVResult:
    """Chấm một mô hình trên các fold đã cho; ``make()`` trả về một mô hình mới chưa huấn luyện."""
    oof = np.full(len(y), np.nan)
    rows = []
    for fold, (train_idx, valid_idx) in enumerate(folds):
        model = fit_model(make(), X.iloc[train_idx], y.iloc[train_idx], strategy)
        proba = positive_proba(model, X.iloc[valid_idx])
        oof[valid_idx] = proba
        rows.append({"fold": fold, "n": len(valid_idx), "strokes": int(y.iloc[valid_idx].sum()),
                     **ranking_metrics(y.iloc[valid_idx], proba)})
        if log:
            log(f"    fold {fold + 1}/{len(folds)}: AUC-PR {rows[-1]['auc_pr']:.4f}  ROC-AUC {rows[-1]['roc_auc']:.4f}")
        del model
    return CVResult(oof=oof, folds=pd.DataFrame(rows))


# --- Danh mục mô hình --------------------------------------------------------
@dataclass(frozen=True)
class ModelSpec:
    key: str
    label: str
    family: str                                   # "linear" | "tree" | "deep"
    build: Callable[[dict[str, Any]], Any]        # tham số -> bộ phân loại (bảng) hoặc mô hình đầy đủ (học sâu)
    defaults: dict[str, Any]
    space: Callable[[optuna.Trial], dict[str, Any]] | None = None  # None = không tinh chỉnh
    note: str = ""
    trials: int = config.OPTUNA_TRIALS

    def make(self, params: dict[str, Any] | None = None):
        """Mô hình mới chưa huấn luyện, nhận thẳng DataFrame đúng lược đồ."""
        built = self.build({**self.defaults, **(params or {})})
        return built if self.family == "deep" else build_pipeline(built)


def _lgbm(params: dict[str, Any]) -> LGBMClassifier:
    return LGBMClassifier(random_state=RS, n_jobs=config.N_JOBS, verbose=-1, subsample_freq=1, **params)


def _lgbm_monotone(params: dict[str, Any]) -> LGBMClassifier:
    return _lgbm({**params, "monotone_constraints": monotone_vector(), "monotone_constraints_method": "advanced"})


def _lgbm_env_monotone(params: dict[str, Any]) -> LGBMClassifier:
    return _lgbm({**params, "monotone_constraints": monotone_vector(MONOTONE_ENVIRONMENT),
                  "monotone_constraints_method": "advanced"})


def _lgbm_age_env_monotone(params: dict[str, Any]) -> LGBMClassifier:
    return _lgbm({**params, "monotone_constraints": monotone_vector(MONOTONE_AGE_ENVIRONMENT),
                  "monotone_constraints_method": "advanced"})


def _xgb(params: dict[str, Any]) -> XGBClassifier:
    from xgboost import XGBClassifier

    return XGBClassifier(random_state=RS, n_jobs=config.N_JOBS, tree_method="hist", eval_metric="logloss", **params)


def _catboost(params: dict[str, Any]):
    from catboost import CatBoostClassifier

    return CatBoostClassifier(random_seed=RS, thread_count=config.N_JOBS, verbose=0, allow_writing_files=False, **params)


def _deep(arch: str) -> Callable[[dict[str, Any]], Any]:
    def build(params: dict[str, Any]):
        from .deep import TabularNetClassifier

        return TabularNetClassifier(arch=arch, random_state=RS, **params)

    return build


def _lgbm_space(trial: optuna.Trial) -> dict[str, Any]:
    return {
        "n_estimators": trial.suggest_int("n_estimators", 200, 1200, step=100),
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.15, log=True),
        "num_leaves": trial.suggest_int("num_leaves", 8, 96, log=True),
        "min_child_samples": trial.suggest_int("min_child_samples", 50, 1000, log=True),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.4, 1.0),
        "reg_lambda": trial.suggest_float("reg_lambda", 0.1, 50.0, log=True),
    }


def _xgb_space(trial: optuna.Trial) -> dict[str, Any]:
    return {
        "n_estimators": trial.suggest_int("n_estimators", 200, 1200, step=100),
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.15, log=True),
        "max_depth": trial.suggest_int("max_depth", 3, 8),
        "min_child_weight": trial.suggest_float("min_child_weight", 5.0, 300.0, log=True),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.4, 1.0),
        "reg_lambda": trial.suggest_float("reg_lambda", 0.1, 50.0, log=True),
    }


def _catboost_space(trial: optuna.Trial) -> dict[str, Any]:
    return {
        "iterations": trial.suggest_int("iterations", 300, 1200, step=100),
        "learning_rate": trial.suggest_float("learning_rate", 0.02, 0.2, log=True),
        "depth": trial.suggest_int("depth", 4, 8),
        "l2_leaf_reg": trial.suggest_float("l2_leaf_reg", 1.0, 30.0, log=True),
    }


_LGBM_DEFAULTS = {"n_estimators": 400, "learning_rate": 0.05, "num_leaves": 31, "min_child_samples": 200,
                  "subsample": 0.8, "colsample_bytree": 0.8, "reg_lambda": 5.0}

MODEL_SPECS: dict[str, ModelSpec] = {
    spec.key: spec
    for spec in (
        ModelSpec(
            key="logistic_regression",
            label="Logistic Regression",
            family="linear",
            build=lambda p: LogisticRegression(max_iter=1000, random_state=RS, **p),
            defaults={"C": 1.0},
            note="Mốc tuyến tính: mọi mô hình phức tạp hơn phải thắng được nó mới đáng dùng.",
        ),
        ModelSpec(
            key="hist_gradient_boosting",
            label="HistGradientBoosting",
            family="tree",
            build=lambda p: HistGradientBoostingClassifier(random_state=RS, early_stopping=False, **p),
            defaults={"max_iter": 300, "learning_rate": 0.06, "max_leaf_nodes": 31, "min_samples_leaf": 200,
                      "l2_regularization": 1.0},
            note="Boosting theo histogram của scikit-learn, dùng tham số mặc định hợp lý (không tinh chỉnh).",
        ),
        ModelSpec(
            key="lightgbm",
            label="LightGBM",
            family="tree",
            build=_lgbm,
            defaults=_LGBM_DEFAULTS,
            space=_lgbm_space,
            note="Gradient boosting theo lá, tinh chỉnh bằng Optuna.",
        ),
        ModelSpec(
            key="lightgbm_monotone",
            label="LightGBM ràng buộc đơn điệu",
            family="tree",
            build=_lgbm_monotone,
            defaults=_LGBM_DEFAULTS,
            space=_lgbm_space,
            trials=max(6, config.OPTUNA_TRIALS // 2),
            note="LightGBM bị cấm học ngược y văn ở 10 yếu tố (tuổi, bệnh nền, ô nhiễm), tinh chỉnh bằng Optuna.",
        ),
        ModelSpec(
            key="lightgbm_age_env_monotone",
            label="LightGBM ràng buộc đơn điệu (tuổi + môi trường)",
            family="tree",
            build=_lgbm_age_env_monotone,
            defaults=_LGBM_DEFAULTS,
            space=_lgbm_space,
            note="LightGBM bị cấm học ngược ở tuổi và 3 biến ô nhiễm: con số không được giảm khi tuổi tăng hay khi "
                 "không khí xấu hơn; bệnh nền và lối sống để tự do. Tinh chỉnh bằng Optuna.",
        ),
        ModelSpec(
            key="lightgbm_env_monotone",
            label="LightGBM ràng buộc đơn điệu (môi trường)",
            family="tree",
            build=_lgbm_env_monotone,
            defaults=_LGBM_DEFAULTS,
            space=_lgbm_space,
            note="LightGBM chỉ bị cấm học ngược ở 3 biến ô nhiễm (PM2.5, NO2, số ngày không khí xấu); các yếu tố "
                 "cá nhân để tự do. Tinh chỉnh bằng Optuna.",
        ),
        ModelSpec(
            key="xgboost",
            label="XGBoost",
            family="tree",
            build=_xgb,
            defaults={"n_estimators": 400, "learning_rate": 0.05, "max_depth": 5, "min_child_weight": 50.0,
                      "subsample": 0.8, "colsample_bytree": 0.8, "reg_lambda": 5.0},
            space=_xgb_space,
            note="Gradient boosting có điều chuẩn, tinh chỉnh bằng Optuna.",
        ),
        ModelSpec(
            key="catboost",
            label="CatBoost",
            family="tree",
            build=_catboost,
            defaults={"iterations": 600, "learning_rate": 0.08, "depth": 6, "l2_leaf_reg": 5.0},
            space=_catboost_space,
            trials=max(6, config.OPTUNA_TRIALS // 2),
            note="Boosting trên cây đối xứng, tinh chỉnh bằng Optuna (ít phép thử hơn vì mỗi lần huấn luyện lâu hơn).",
        ),
        ModelSpec(
            key="mlp",
            label="MLP + embedding (PyTorch)",
            family="deep",
            build=_deep("mlp"),
            defaults={},
            note="Mạng nơ-ron nhiều tầng; biến phân loại đi qua embedding học được.",
        ),
        ModelSpec(
            key="ft_transformer",
            label="FT-Transformer (PyTorch)",
            family="deep",
            build=_deep("ft_transformer"),
            defaults={},
            note="Transformer cho dữ liệu bảng: mỗi đặc trưng là một token, self-attention học tương tác.",
        ),
    )
}

REFERENCE_MODEL = "lightgbm"            # bộ học tham chiếu để so sánh chiến lược và làm phân tích độ nhạy
BASELINE_MODEL = "logistic_regression"
TREE_MODELS = [key for key, spec in MODEL_SPECS.items() if spec.family == "tree"]
DEEP_MODELS = [key for key, spec in MODEL_SPECS.items() if spec.family == "deep"]


def reference_pipeline(columns: list[str] | None = None) -> Pipeline:
    """LightGBM tham số mặc định; ``columns`` khác lược đồ thì dùng bộ tiền xử lý tổng quát (phân tích độ nhạy)."""
    estimator = _lgbm(_LGBM_DEFAULTS)
    if columns is None or list(columns) == FEATURE_NAMES:
        return build_pipeline(estimator)
    from .preprocessing import build_generic_preprocessor

    return Pipeline([("preprocess", build_generic_preprocessor(columns)), ("clf", estimator)])


# --- Tinh chỉnh siêu tham số -------------------------------------------------
def tune(
    spec: ModelSpec,
    X: pd.DataFrame,
    y: pd.Series,
    groups,
    n_trials: int | None = None,
    random_state: int = RS,
    log: Callable[[str], None] | None = None,
    warm: dict[str, Any] | None = None,
    sampler_seed: int | None = None,
) -> tuple[dict[str, Any], float]:
    """Tìm siêu tham số bằng Optuna (TPE), tối đa hoá AUC-PR trung bình qua các fold theo vùng.

    Các fold tinh chỉnh dùng hạt giống khác với các fold chấm điểm cuối, và phép thử đầu tiên luôn là bộ tham
    số mặc định - nên kết quả tinh chỉnh không bao giờ kém hơn mặc định trên cùng các fold.

    ``sampler_seed`` đổi hạt giống của bộ lấy mẫu TPE mà vẫn giữ nguyên các fold tinh chỉnh: vòng tinh chỉnh sâu
    dùng nó để thăm dò vùng tham số mới thay vì lặp lại đúng các phép thử của vòng đầu.
    """
    if spec.space is None:
        raise ValueError(f"Mô hình {spec.label} không khai báo không gian tìm kiếm.")
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    folds = grouped_folds(y, groups, n_splits=config.TUNING_FOLDS, random_state=random_state + 1)

    def objective(trial: optuna.Trial) -> float:
        params = spec.space(trial)
        scores: list[float] = []
        for step, (train_idx, valid_idx) in enumerate(folds):
            model = fit_model(spec.make(params), X.iloc[train_idx], y.iloc[train_idx])
            scores.append(average_precision_score(y.iloc[valid_idx], positive_proba(model, X.iloc[valid_idx])))
            trial.report(float(np.mean(scores)), step)
            if trial.should_prune():
                raise optuna.TrialPruned()
        return float(np.mean(scores))

    def report(study: optuna.Study, trial: optuna.trial.FrozenTrial) -> None:
        if log and trial.value is not None:
            log(f"    phép thử {trial.number + 1}: AUC-PR {trial.value:.4f} (tốt nhất {study.best_value:.4f})")

    study = optuna.create_study(
        direction="maximize",
        sampler=optuna.samplers.TPESampler(seed=random_state if sampler_seed is None else sampler_seed),
        pruner=optuna.pruners.MedianPruner(n_startup_trials=3, n_warmup_steps=0),
    )
    study.enqueue_trial(spec.defaults)
    if warm:   # điểm xuất phát thứ hai: tham số tốt nhất của một mô hình họ hàng đã tinh chỉnh xong
        study.enqueue_trial({**spec.defaults, **warm})
    study.optimize(objective, n_trials=n_trials or spec.trials, show_progress_bar=False, callbacks=[report])
    return dict(study.best_params), float(study.best_value)
