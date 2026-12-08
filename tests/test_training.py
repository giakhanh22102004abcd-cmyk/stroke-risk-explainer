"""Luật chọn mô hình, bậc thang ràng buộc đơn điệu, lưu/nạp mô hình học sâu và bootstrap theo cụm."""

from __future__ import annotations

import io

import joblib
import numpy as np
import pandas as pd
import pytest

from stroke_advisor import evaluation, modeling, training
from stroke_advisor.modeling import (
    MODEL_SPECS,
    MONOTONE_ENVIRONMENT,
    MONOTONE_INCREASING,
    MONOTONE_LADDER,
    TREE_MODELS,
    CVResult,
    encoded_feature_groups,
    fit_model,
    monotone_vector,
    positive_proba,
)


def _candidate(key: str, auc_pr: float) -> training.Candidate:
    """Ứng viên giả: chỉ cần điểm kiểm định chéo để thử luật chọn."""
    folds = pd.DataFrame({"auc_pr": [auc_pr] * 3, "roc_auc": [0.8] * 3, "brier": [0.03] * 3})
    spec = MODEL_SPECS[key]
    return training.Candidate(key=key, label=spec.label, family=spec.family, params={}, tuned=True,
                              cv=CVResult(oof=np.zeros(4), folds=folds), test_proba=np.zeros(4))


def _select(scores: dict[str, float]) -> dict:
    return training.select({key: _candidate(key, value) for key, value in scores.items()}, pd.Series([0, 1, 0, 1]))


# --- Bậc thang ràng buộc -------------------------------------------------------
def test_ladder_is_ordered_from_strictest_and_only_names_tree_models():
    sizes = [len(features) for features in MONOTONE_LADDER.values()]
    assert sizes == sorted(sizes, reverse=True)
    assert set(MONOTONE_LADDER) <= set(TREE_MODELS)
    assert set(MONOTONE_ENVIRONMENT) < set(MONOTONE_INCREASING)


def test_monotone_vectors_constrain_exactly_the_declared_features(splits):
    X_train, _, y_train, _ = splits
    sample, target = X_train.head(4000), y_train.head(4000)
    for key, features in MONOTONE_LADDER.items():
        pipeline = fit_model(MODEL_SPECS[key].make({"n_estimators": 5}), sample, target)
        groups = encoded_feature_groups(pipeline.named_steps["preprocess"])
        constrained = {name for name, sign in zip(groups, monotone_vector(features)) if sign == 1}
        assert constrained == set(features)
        assert pipeline.steps[-1][1].get_params()["monotone_constraints"] == monotone_vector(features)


def test_environment_constrained_model_never_lowers_risk_when_air_gets_dirtier(splits):
    X_train, _, y_train, _ = splits
    pipeline = fit_model(MODEL_SPECS["lightgbm_env_monotone"].make({"n_estimators": 120, "num_leaves": 15}),
                         X_train, y_train)
    people = X_train.dropna(subset=list(MONOTONE_ENVIRONMENT)).head(300)
    for feature in MONOTONE_ENVIRONMENT:
        low, high = people.copy(), people.copy()
        low[feature], high[feature] = X_train[feature].quantile(0.05), X_train[feature].quantile(0.95)
        assert (positive_proba(pipeline, high) >= positive_proba(pipeline, low) - 1e-12).all(), feature


# --- Luật chọn -----------------------------------------------------------------
def test_strictest_level_within_tolerance_is_chosen():
    result = _select({"lightgbm": 0.1582, "xgboost": 0.1578, "lightgbm_monotone": 0.1575,
                      "lightgbm_env_monotone": 0.1581})
    assert result["chosen"] == "lightgbm_monotone"
    assert result["best_tree"] == "lightgbm"
    assert [step["within"] for step in result["ladder"]] == [True, True]


def test_lighter_level_is_chosen_when_the_strict_one_costs_too_much():
    result = _select({"lightgbm": 0.1582, "xgboost": 0.1578, "lightgbm_monotone": 0.1550,
                      "lightgbm_env_monotone": 0.1580})
    assert result["chosen"] == "lightgbm_env_monotone"
    assert [step["within"] for step in result["ladder"]] == [False, True]
    assert "vượt dung sai" in result["reason"]          # nêu rõ mức chặt hơn bị loại vì sao
    assert result["ladder"][0]["gap"] == pytest.approx(0.0032)


def test_middle_level_with_age_is_preferred_over_the_pollution_only_level():
    """Bậc 'tuổi + 3 biến ô nhiễm' đứng giữa: mức 10 yếu tố vượt dung sai thì xét tới nó trước bản chỉ ô nhiễm."""
    assert list(modeling.MONOTONE_LADDER) == ["lightgbm_monotone", "lightgbm_age_env_monotone", "lightgbm_env_monotone"]
    assert set(modeling.MONOTONE_ENVIRONMENT) < set(modeling.MONOTONE_AGE_ENVIRONMENT) < set(modeling.MONOTONE_INCREASING)
    result = _select({"lightgbm": 0.1582, "lightgbm_monotone": 0.1550, "lightgbm_age_env_monotone": 0.1578,
                      "lightgbm_env_monotone": 0.1585})
    assert result["chosen"] == "lightgbm_age_env_monotone" and result["best_tree"] == "lightgbm_env_monotone"
    assert [step["within"] for step in result["ladder"]] == [False, True, True]
    worse = _select({"lightgbm": 0.1582, "lightgbm_monotone": 0.1550, "lightgbm_age_env_monotone": 0.1570,
                     "lightgbm_env_monotone": 0.1585})
    assert worse["chosen"] == "lightgbm_env_monotone"            # tuổi tốn quá dung sai: giữ bản chỉ ô nhiễm


def test_unconstrained_model_is_kept_when_no_level_is_within_tolerance():
    result = _select({"lightgbm": 0.1582, "lightgbm_monotone": 0.1550, "lightgbm_env_monotone": 0.1560})
    assert result["chosen"] == "lightgbm"
    assert not any(step["within"] for step in result["ladder"])


def test_constrained_model_that_is_itself_the_best_tree_is_chosen_without_a_gap():
    result = _select({"lightgbm": 0.1580, "lightgbm_monotone": 0.1550, "lightgbm_env_monotone": 0.1585})
    assert result["chosen"] == result["best_tree"] == "lightgbm_env_monotone"
    assert "cao nhất" in result["reason"]


def test_selection_record_carries_the_amendment_note_and_tolerance():
    result = _select({"lightgbm": 0.1582, "lightgbm_env_monotone": 0.1580})
    assert result["tolerance"] == training.MONOTONE_TOLERANCE
    assert "kiểm định chéo" in result["amendment"] and "2025" in result["amendment"]


def test_age_direction_audit_counts_scores_and_bands_that_fall_when_age_rises():
    """Phép soi hướng tuổi: đếm đúng số hồ sơ có con số giảm, số hồ sơ tụt nhóm; bỏ hồ sơ vượt khoảng tuổi đã học."""
    frame = pd.DataFrame({"age": [30, 40, 50, 60, 75], "frail": [0, 1, 1, 0, 1]})

    def falling(rows: pd.DataFrame) -> np.ndarray:   # người "frail": con số giảm 0,02 mỗi 10 tuổi; còn lại tăng
        base = np.where(rows["frail"] == 1, 0.30 - 0.002 * rows["age"], 0.001 * rows["age"])
        return np.asarray(base, dtype=float)

    audit = evaluation.age_direction_audit(falling, frame, low_cut=0.05, high_cut=0.205, step=10, cap=80)
    assert audit["n"] == 4 and audit["step"] == 10            # hồ sơ 75 tuổi bị bỏ: 85 vượt mốc 80
    assert audit["fell"] == 2 and audit["fell_share"] == pytest.approx(0.5)
    assert audit["band_down"] == 1                            # 40 tuổi: 0,22 (Cao) -> 0,20 (Cần lưu ý)
    assert audit["largest_drop"] == pytest.approx(0.02) and audit["median_drop"] == pytest.approx(0.02)
    by_band = {group["band"]: group for group in audit["groups"]}
    assert by_band["high"] == {"band": "high", "n": 1, "fell": 1, "band_down": 1}
    assert by_band["moderate"]["fell"] == 1 and by_band["moderate"]["band_down"] == 0
    assert by_band["low"]["fell"] == 0

    rising = evaluation.age_direction_audit(lambda rows: np.asarray(0.001 * rows["age"], dtype=float), frame, 0.05, 0.2)
    assert rising["fell"] == 0 and rising["band_down"] == 0 and rising["largest_drop"] == 0.0
    assert evaluation.age_direction_audit(falling, frame[frame["age"] > 70], 0.05, 0.2) == {}


def test_age_constrained_model_never_lowers_risk_when_age_rises(splits):
    """Mức 'tuổi + 3 biến ô nhiễm' của bậc thang: thêm tuổi thì con số không giảm ở bất kỳ hồ sơ nào."""
    X_train, _, y_train, _ = splits
    model = fit_model(MODEL_SPECS["lightgbm_age_env_monotone"].make({"n_estimators": 60, "num_leaves": 15}),
                      X_train, y_train)
    audit = evaluation.age_direction_audit(lambda rows: positive_proba(model, rows), X_train.head(3000),
                                           low_cut=0.035, high_cut=0.078)
    assert audit["n"] > 0 and audit["fell"] == 0 and audit["band_down"] == 0


def test_only_tree_models_can_be_deployed():
    result = _select({"lightgbm": 0.1500, "logistic_regression": 0.1900, "mlp": 0.1950})
    assert result["chosen"] == "lightgbm"
    assert result["challenger"] == "mlp"


# --- Học sâu: lưu và nạp -------------------------------------------------------
@pytest.mark.parametrize("arch", ["mlp", "ft_transformer"])
def test_deep_model_survives_a_save_and_load_round_trip(splits, arch):
    pytest.importorskip("torch")
    from stroke_advisor.deep import TabularNetClassifier

    X_train, _, y_train, _ = splits
    sample, target = X_train.head(3000), y_train.head(3000)
    model = TabularNetClassifier(arch, max_epochs=1, device="cpu").fit(sample, target)
    before = model.predict_proba(sample)[:, 1]
    buffer = io.BytesIO()
    joblib.dump(model, buffer)
    buffer.seek(0)
    restored = joblib.load(buffer)
    assert np.allclose(restored.predict_proba(sample)[:, 1], before)
    assert restored.best_epoch_ == model.best_epoch_ and restored.device_ == "cpu"


# --- Bootstrap theo cụm --------------------------------------------------------
def test_cluster_bootstrap_gives_wider_intervals_when_errors_are_shared_within_areas():
    rng = np.random.default_rng(0)
    groups = np.repeat(np.arange(40), 250)
    y = rng.binomial(1, 0.08, len(groups))
    base = np.clip(0.08 + 0.1 * y + rng.normal(0, 0.05, len(groups)), 0.001, 0.999)
    shift = rng.normal(0, 0.03, 40)[groups]            # sai số chung của cả vùng
    new = np.clip(base + shift * (2 * y - 1), 0.001, 0.999)
    plain = evaluation.paired_bootstrap_delta(y, new, base, n_boot=200)["auc_pr"]
    cluster = evaluation.paired_bootstrap_delta(y, new, base, n_boot=200, groups=groups)["auc_pr"]
    assert cluster["ci_upper"] - cluster["ci_lower"] > plain["ci_upper"] - plain["ci_lower"]
    assert plain["delta"] == pytest.approx(cluster["delta"])



def test_employed_threshold_set_is_chosen_on_working_people_of_the_development_years(engine):
    """Bộ ngưỡng cho người đang đi làm: cùng luật chọn với bộ chung, chỉ khác nhóm người (EMPLOY1 = 1-2)."""
    from pathlib import Path

    from stroke_advisor import config, data

    dev, test = data.load_splits(Path(__file__).parent / "data" / "sample.parquet")
    dev_proba, test_proba = engine.predict_proba_frame(dev.X), engine.predict_proba_frame(test.X)
    sets = training.threshold_sets(dev, dev_proba, test, test_proba, engine.thresholds)
    general, employed = sets["all"], sets["employed"]
    assert (general["screening"], general["high"]) == (engine.thresholds["screening"], engine.thresholds["high"])
    working_dev = dev.extra["x_employment"].isin(training.EMPLOYED_CODES).to_numpy()
    working_test = test.extra["x_employment"].isin(training.EMPLOYED_CODES).to_numpy()
    assert employed["dev"]["n"] == working_dev.sum() and employed["test"]["n"] == working_test.sum()
    assert employed["test_with_general"]["n"] == working_test.sum()
    expected = evaluation.threshold_for_recall(dev.y[working_dev], dev_proba[working_dev], config.TARGET_RECALL)
    assert employed["screening"] == pytest.approx(expected)
    assert employed["dev"]["recall"] >= config.TARGET_RECALL - 1e-9
    # Người đang đi làm khỏe hơn mặt bằng chung: bộ riêng hạ ngưỡng, mời nhiều hơn và tìm được nhiều ca hơn bộ chung.
    assert employed["screening"] < general["screening"] and employed["high"] < general["high"]
    assert employed["test"]["recall"] >= employed["test_with_general"]["recall"]
    assert employed["test"]["invite_share"] >= employed["test_with_general"]["invite_share"]
    for view in (general["test"], employed["test"]):              # cùng dạng với metadata["bands"] của engine
        assert [row["band"] for row in view["bands"]] == ["low", "moderate", "high"]
        assert set(view["band_rates"]) == {"low", "moderate", "high"}
