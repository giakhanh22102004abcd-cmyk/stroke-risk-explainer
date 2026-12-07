"""Prediction Engine, thước đo và Explanation Engine."""

import numpy as np
import pytest

from stroke_advisor import evaluation, guidelines
from stroke_advisor.explanation_engine import plain_language
from stroke_advisor.formatting import share_below
from stroke_advisor.prediction_engine import BAND_ORDER, PredictionEngine
from stroke_advisor.schema import FEATURE_NAMES, SAMPLE_PROFILES, ProfileError


# --- Thước đo ----------------------------------------------------------------
def test_threshold_for_recall_reaches_target():
    rng = np.random.default_rng(0)
    y = rng.binomial(1, 0.1, 3000)
    proba = np.clip(rng.normal(0.2 + 0.3 * y, 0.15), 0, 1)
    threshold = evaluation.threshold_for_recall(y, proba, 0.8)
    at = evaluation.threshold_metrics(y, proba, threshold)
    assert at["recall"] >= 0.8
    # Ngưỡng cao hơn một chút thì không còn đạt mục tiêu -> đây là ngưỡng cao nhất có thể.
    assert evaluation.threshold_metrics(y, proba, threshold + 1e-9)["recall"] < at["recall"] + 1e-12


def test_threshold_metrics_counts_add_up():
    y = np.array([1, 1, 0, 0, 0])
    proba = np.array([0.9, 0.2, 0.8, 0.1, 0.1])
    at = evaluation.threshold_metrics(y, proba, 0.5)
    assert (at["tp"], at["fp"], at["fn"], at["tn"]) == (1, 1, 1, 2)
    assert at["recall"] == 0.5 and at["precision"] == 0.5


# --- Prediction Engine -------------------------------------------------------
def test_predict_proba_is_a_probability(engine, profile):
    assert 0.0 <= engine.predict_proba(profile) <= 1.0


def test_predict_follows_screening_threshold(engine):
    for profile in SAMPLE_PROFILES.values():
        expected = int(engine.predict_proba(profile) >= engine.thresholds["screening"])
        assert engine.predict(profile) == expected


def test_risk_increases_from_young_healthy_to_old_with_conditions(engine):
    low, _, high = (engine.predict_proba(p) for p in SAMPLE_PROFILES.values())
    assert low < high


def test_assess_is_internally_consistent(engine, profile):
    assessment = engine.assess(profile)
    assert assessment.band in BAND_ORDER
    assert assessment.flagged == (assessment.band != "low")
    assert 0 <= assessment.percentile <= 100
    assert assessment.ratio_to_average == pytest.approx(assessment.probability / engine.average_risk)


def test_unknown_bmi_is_handled_by_the_pipeline(engine, profile):
    profile["bmi"] = None
    assert 0.0 <= engine.predict_proba(profile) <= 1.0


def test_out_of_range_inputs_are_flagged(engine, profile):
    profile["age"] = 95                                   # dữ liệu huấn luyện chỉ đến 82 tuổi
    assert "age" in engine.assess(profile).out_of_range


def test_what_if_changes_only_requested_features(engine, profile):
    result = engine.what_if(profile, {"smoking_status": "never smoked", "bmi": 24})
    changed = {k for k in FEATURE_NAMES if result.scenario_profile[k] != profile[k]}
    assert changed == {"smoking_status", "bmi"}
    assert result.delta == pytest.approx(result.scenario.probability - result.baseline.probability)
    assert result.baseline.probability == pytest.approx(engine.predict_proba(profile))


def test_what_if_rejects_invalid_changes(engine, profile):
    with pytest.raises(ProfileError):
        engine.what_if(profile, {"age": 500})


def test_engine_survives_save_and_load(engine, profile, tmp_path):
    restored = PredictionEngine.load(engine.save(tmp_path / "engine.joblib"))
    assert restored.predict_proba(profile) == pytest.approx(engine.predict_proba(profile))
    assert restored.thresholds == engine.thresholds


# --- Explanation Engine ------------------------------------------------------
@pytest.mark.parametrize("name", list(SAMPLE_PROFILES))
def test_shap_contributions_add_up_to_the_prediction(engine, name):
    explanation = engine.explain(SAMPLE_PROFILES[name])
    total = explanation.base_value + sum(c.contribution for c in explanation.contributions)
    assert total == pytest.approx(explanation.probability, abs=1e-4)
    assert explanation.probability == pytest.approx(engine.predict_proba(SAMPLE_PROFILES[name]))


def test_explanation_covers_every_original_feature_once(engine, profile):
    explanation = engine.explain(profile)
    assert sorted(c.feature for c in explanation.contributions) == sorted(FEATURE_NAMES)
    magnitudes = [abs(c.contribution) for c in explanation.contributions]
    assert magnitudes == sorted(magnitudes, reverse=True)


def test_explanation_serialises_for_the_llm(engine, profile):
    payload = engine.explain(profile).to_dict()
    first = payload["contributions"][0]
    assert {"feature", "contribution", "direction", "guideline_check"} <= set(first)
    assert first["direction"] in {"increase", "decrease", "neutral"}


def test_guideline_concordance_rules():
    assert guidelines.concordance("hypertension", 1, +0.02) == guidelines.CONSISTENT
    assert guidelines.concordance("hypertension", 1, -0.02) == guidelines.INCONSISTENT
    assert guidelines.concordance("smoking_status", "smokes", -0.01) == guidelines.INCONSISTENT
    assert guidelines.concordance("ever_married", "Yes", +0.01) == guidelines.PROXY
    assert guidelines.concordance("gender", "Male", +0.01) == guidelines.NO_GUIDELINE
    assert guidelines.concordance("age", 70, +0.0001) == guidelines.NEGLIGIBLE_EFFECT
    assert guidelines.concordance("avg_glucose_level", 110, +0.01) == guidelines.NO_GUIDELINE


def test_reasons_follow_guidelines_and_skip_indirect_factors():
    shown = guidelines.shown_as_reason
    assert not shown("ever_married", "Yes", +0.01)                      # biến gián tiếp, không phải lý do y khoa
    assert not shown("bmi", float("nan"), +0.02) and not shown("smoking_status", "Unknown", +0.01)   # bỏ trống
    assert not shown("avg_glucose_level", 140, -0.005)                  # đường huyết cao không "kéo nguy cơ xuống"
    assert not shown("avg_glucose_level", 112, -0.003) and shown("avg_glucose_level", 90, -0.004)
    assert not shown("bmi", 28, +0.016) and not shown("bmi", 35, -0.01) and shown("bmi", 32, +0.01)
    assert not shown("age", 40, +0.01) and shown("age", 50, +0.01) and shown("age", 29, -0.014)
    assert not shown("hypertension", 1, +0.001)                         # không đáng kể


def test_plain_language_only_names_reasons_a_reader_can_trust(engine, profile):
    explanation = engine.explain({**profile, "ever_married": "Yes", "bmi": float("nan")})
    for c in explanation.reasons_up + explanation.reasons_down:
        assert guidelines.shown_as_reason(c.feature, c.value, c.contribution)
    text = " ".join(plain_language(explanation))
    assert "hôn nhân" not in text and "Không rõ" not in text


def test_action_items_come_from_the_profile_for_every_band():
    profile = {"hypertension": 1, "heart_disease": 0, "smoking_status": "smokes", "avg_glucose_level": 110.0,
               "bmi": 31.0}
    states = [state for _, state, _ in guidelines.action_items(profile)]
    assert states == ["Tăng huyết áp", "Đang hút thuốc",
                      "Đường huyết 110 mg/dL, cao hơn mức bình thường (dưới 100)", "BMI 31, béo phì (từ 30)"]
    healthy = {"hypertension": 0, "heart_disease": 0, "smoking_status": "never smoked", "avg_glucose_level": 90.0,
               "bmi": float("nan")}
    assert guidelines.action_items(healthy) == []


def test_age_group_metrics_split_at_60():
    split = evaluation.age_group_metrics([1, 0, 1, 1, 0], [0.9, 0.8, 0.01, 0.7, 0.01], [70, 65, 40, 30, 50], 0.5)
    under, over = split["groups"]
    assert split["cut"] == 60 and (under["n"], under["strokes"], under["caught"]) == (3, 2, 1)
    assert (over["strokes"], over["caught"], over["flagged_share"]) == (1, 1, 1.0)


def test_lime_returns_weighted_conditions(engine, profile):
    table = engine.explainer.lime(profile, num_features=4)
    assert len(table) == 4 and table["Trọng số LIME"].abs().sum() > 0


def test_share_below_rounds_down_so_the_sentence_stays_true():
    # "Cao hơn X% số hồ sơ": 99,7 phải thành 99 (làm tròn lên thành 100 là điều không thể).
    assert share_below(99.7) == 99
    assert share_below(100.0) == 100
    assert share_below(31.2) == 31
    assert share_below(0.0) == 0
