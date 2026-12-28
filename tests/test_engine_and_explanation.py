"""Prediction Engine, thước đo và Explanation Engine."""

import hashlib

import numpy as np
import pandas as pd
import pytest

from stroke_advisor import config, evaluation, guidelines
from stroke_advisor.explanation_engine import METHOD_LABELS, plain_language
from stroke_advisor.formatting import share_below
from stroke_advisor.modeling import MONOTONE_INCREASING
from stroke_advisor.prediction_engine import (
    BAND_LABELS,
    BAND_ORDER,
    CAUTION_AGAINST_GUIDELINE,
    CAUTION_OUT_OF_RANGE,
    CAUTION_UNCHANGED,
    CAUTION_UNREACHABLE,
    PredictionEngine,
)
from stroke_advisor.schema import (
    ENVIRONMENT_FEATURES,
    FEATURE_NAMES,
    FEATURES,
    SAMPLE_PROFILES,
    ProfileError,
    profiles_to_frame,
)

HEALTHY, _, HIGH_RISK = SAMPLE_PROFILES.values()


def _monotone_grid(feature: str) -> list:
    """Các giá trị tăng dần của một yếu tố bị ràng buộc đơn điệu (toàn bộ miền mà lược đồ chấp nhận)."""
    spec = FEATURES[feature]
    if spec.kind == "categorical":
        return [0, 1]
    return np.linspace(spec.minimum, spec.maximum, 30).tolist()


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


def test_age_group_metrics_split_at_60():
    split = evaluation.age_group_metrics([1, 0, 1, 1, 0], [0.9, 0.8, 0.01, 0.7, 0.01], [70, 65, 40, 30, 50], 0.5)
    under, over = split["groups"]
    assert split["cut"] == 60 and (under["n"], under["strokes"], under["caught"]) == (3, 2, 1)
    assert (over["strokes"], over["caught"], over["flagged_share"]) == (1, 1, 1.0)


def test_share_below_rounds_down_so_the_sentence_stays_true():
    # "Cao hơn X% số hồ sơ": 99,7 phải thành 99 (làm tròn lên thành 100 là điều không thể).
    assert share_below(99.7) == 99
    assert share_below(100.0) == 100
    assert share_below(31.2) == 31
    assert share_below(0.0) == 0


# --- Prediction Engine -------------------------------------------------------
def test_predict_proba_is_a_probability(engine, profile):
    assert 0.0 <= engine.predict_proba(profile) <= 1.0


def test_predict_proba_frame_matches_single_predictions(engine):
    frame = profiles_to_frame(list(SAMPLE_PROFILES.values()))
    single = [engine.predict_proba(p) for p in SAMPLE_PROFILES.values()]
    assert engine.predict_proba_frame(frame) == pytest.approx(single)


def test_predict_follows_screening_threshold(engine):
    for profile in SAMPLE_PROFILES.values():
        expected = int(engine.predict_proba(profile) >= engine.thresholds["screening"])
        assert engine.predict(profile) == expected


def test_risk_increases_from_young_healthy_to_old_with_conditions(engine):
    assert engine.predict_proba(HEALTHY) < engine.predict_proba(HIGH_RISK)


def test_risk_bands_follow_the_two_thresholds(engine):
    screening, high = engine.thresholds["screening"], engine.thresholds["high"]
    assert 0 < screening < high < 1
    assert [engine.risk_band(p) for p in (0.0, screening, high, 1.0)] == ["low", "moderate", "high", "high"]
    assert engine.percentile(0.0) == 0.0 and engine.percentile(1.0) == 100.0


def test_assess_is_internally_consistent(engine, profile):
    assessment = engine.assess(profile)
    assert assessment.band in BAND_ORDER and assessment.band_label == BAND_LABELS[assessment.band]
    assert assessment.flagged == (assessment.band != "low")
    assert 0 <= assessment.percentile <= 100
    assert assessment.ratio_to_average == pytest.approx(assessment.probability / engine.average_risk)
    assert assessment.probability == pytest.approx(engine.predict_proba(profile))


def test_unknown_measurements_are_handled_by_the_pipeline(engine, profile):
    # BMI và mọi số đo môi trường đều bỏ trống: pipeline tự điền, không yếu tố nào bị coi là ngoài khoảng.
    blank = {**profile, "bmi": None, **dict.fromkeys(ENVIRONMENT_FEATURES)}
    assessment = engine.assess(blank)
    assert 0.0 <= assessment.probability <= 1.0 and assessment.out_of_range == ()


def test_out_of_range_inputs_are_flagged(engine, profile):
    assert all(engine.assess(sample).out_of_range == () for sample in SAMPLE_PROFILES.values())
    # Không khí bẩn hơn mọi vùng đô thị Hoa Kỳ trong dữ liệu huấn luyện (PM2.5 cao nhất khoảng 11 µg/m³).
    polluted = engine.assess({**profile, "pm25": 30.0, "temperature": 35.0})
    assert set(polluted.out_of_range) == {"pm25", "temperature"}


def test_ages_above_the_survey_cap_share_one_estimate(engine, profile):
    # BRFSS gộp mọi tuổi từ 80: người 95 tuổi nhận đúng ước tính của mức 80+, và không bị coi là ngoài khoảng.
    oldest = engine.assess({**profile, "age": 95})
    assert oldest.probability == pytest.approx(engine.predict_proba({**profile, "age": 80}))
    assert "age" not in oldest.out_of_range


@pytest.mark.parametrize("feature", MONOTONE_INCREASING)
def test_monotone_model_never_lowers_risk_when_a_risk_factor_rises(engine, feature):
    grid = _monotone_grid(feature)
    for sample in SAMPLE_PROFILES.values():
        proba = engine.predict_proba_frame(profiles_to_frame([{**sample, feature: value} for value in grid]))
        assert np.all(np.diff(proba) >= -1e-9), (feature, proba.tolist())


def test_what_if_changes_only_requested_features(engine, profile):
    result = engine.what_if(profile, {"smoking_status": "formerly smoked", "bmi": 24})
    changed = {k for k in FEATURE_NAMES if result.scenario_profile[k] != profile[k]}
    assert changed == {"smoking_status", "bmi"} == set(result.effects)
    assert result.delta == pytest.approx(result.scenario.probability - result.baseline.probability)
    assert result.baseline.probability == pytest.approx(engine.predict_proba(profile))
    for name, effect in result.effects.items():           # tác động riêng: chỉ một yếu tố đổi
        alone = engine.predict_proba({**profile, name: result.changes[name]})
        assert effect == pytest.approx(alone - result.baseline.probability)
    payload = result.to_dict()
    assert set(payload["changes"]) == {"Hút thuốc", "Chỉ số khối cơ thể (BMI)"}
    assert payload["cautions"] == [caution.text for caution in result.cautions]


def test_what_if_rejects_invalid_changes(engine, profile):
    for changes in ({"age": 500}, {"avg_glucose_level": 90}, {"smoking_status": "vape"}, {}):
        with pytest.raises(ProfileError):
            engine.what_if(profile, changes)


def test_what_if_flags_scenarios_that_are_easy_to_misread(engine, profile):
    def cautions(instance, changes):
        return {(caution.kind, caution.feature) for caution in engine.what_if(instance, changes).cautions}

    same = engine.what_if(profile, {"bmi": profile["bmi"]})
    assert [(c.kind, c.feature) for c in same.cautions] == [(CAUTION_UNCHANGED, "bmi")]
    assert same.effects == {} and same.delta == 0
    assert (CAUTION_UNREACHABLE, "smoking_status") in cautions(profile, {"smoking_status": "never smoked"})
    assert (CAUTION_UNREACHABLE, "smoking_status") not in cautions(profile, {"smoking_status": "formerly smoked"})
    assert (CAUTION_UNREACHABLE, "age") in cautions(profile, {"age": 40})
    assert (CAUTION_UNREACHABLE, "hypertension") in cautions(profile, {"hypertension": 0})
    assert (CAUTION_UNREACHABLE, "diabetes") in cautions(HIGH_RISK, {"diabetes": "no"})
    assert (CAUTION_OUT_OF_RANGE, "pm25") in cautions(profile, {"pm25": 30})


def test_monotone_model_never_contradicts_guidelines_on_constrained_factors(engine):
    worse = {feature: _monotone_grid(feature)[-1] for feature in MONOTONE_INCREASING if feature != "age"}
    result = engine.what_if(HEALTHY, {**worse, "age": 70})
    assert set(result.effects) == set(MONOTONE_INCREASING)
    assert all(effect >= -1e-9 for effect in result.effects.values())
    assert CAUTION_AGAINST_GUIDELINE not in {caution.kind for caution in result.cautions}
    assert result.delta > 0


def test_engine_survives_save_and_load(engine, profile, tmp_path):
    restored = PredictionEngine.load(engine.save(tmp_path / "engine.joblib"))
    assert restored.predict_proba(profile) == pytest.approx(engine.predict_proba(profile))
    assert restored.thresholds == engine.thresholds
    assert restored.metadata["model_key"] == engine.metadata["model_key"]
    assert restored.background.equals(engine.background)
    with pytest.raises(FileNotFoundError):
        PredictionEngine.load(tmp_path / "missing.joblib")


def test_a_model_file_that_is_not_the_checked_one_is_never_opened(engine, profile, tmp_path, monkeypatch, capsys):
    """Tệp joblib chạy được mã khi mở: sai dấu SHA-256 thì phải dừng trước khi mở."""
    from stroke_advisor import cli, prediction_engine

    path = engine.save(tmp_path / "engine.joblib")
    seal, whole = prediction_engine.seal_of(path), path.read_bytes()
    assert seal.read_text(encoding="utf-8").split() == [hashlib.sha256(whole).hexdigest(), "engine.joblib"]
    seal.write_bytes(seal.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))          # Git trên Windows đổi kiểu xuống dòng
    assert PredictionEngine.load(path).predict_proba(profile) == pytest.approx(engine.predict_proba(profile))

    with monkeypatch.context() as patch:
        patch.setattr(prediction_engine.joblib, "load", lambda *_: pytest.fail("đã mở tệp sai dấu"))
        for wrong in (whole[:-20], whole + b"x", b""):
            path.write_bytes(wrong)
            with pytest.raises(prediction_engine.WrongModelFile, match="SHA-256"):
                PredictionEngine.load(path)
        assert cli.main(["check", "--model", str(path)]) == 1 and "không khớp mã SHA-256" in capsys.readouterr().out
        assert cli.main(["predict", "--model", str(path), "--sample", "1"]) == 2 and "không khớp mã SHA-256" in capsys.readouterr().err
    path.write_bytes(whole)
    seal.unlink()                                                                              # mô hình lưu bằng bản cũ, chưa có dấu
    assert PredictionEngine.load(path).thresholds == engine.thresholds


def test_the_model_in_the_repo_carries_its_seal():
    from stroke_advisor.prediction_engine import seal_of

    if not config.ENGINE_PATH.is_file():
        pytest.skip("chưa có mô hình")
    assert seal_of(config.ENGINE_PATH).read_text(encoding="utf-8").split() == [hashlib.sha256(config.ENGINE_PATH.read_bytes()).hexdigest(), config.ENGINE_PATH.name]


# --- Explanation Engine ------------------------------------------------------
@pytest.mark.parametrize("name", list(SAMPLE_PROFILES))
def test_shap_contributions_add_up_to_the_prediction(engine, name):
    explanation = engine.explain(SAMPLE_PROFILES[name])
    total = explanation.base_value + sum(c.contribution for c in explanation.contributions)
    assert total == pytest.approx(explanation.probability, abs=1e-4)
    assert explanation.probability == pytest.approx(engine.predict_proba(SAMPLE_PROFILES[name]))
    assert explanation.method in METHOD_LABELS


def test_a_long_list_is_shared_between_processes_with_the_same_numbers(engine, splits, monkeypatch):
    """Danh sách dài chia cho nhiều tiến trình; máy không mở được tiến trình thì tính tại chỗ. Con số luôn y hệt."""
    import joblib

    from stroke_advisor import explanation_engine

    frame = splits[1].iloc[:90]
    alone, base = engine.explainer.shap_values(frame)
    monkeypatch.setattr(explanation_engine, "MANY", 40)
    monkeypatch.setattr(explanation_engine.os, "cpu_count", lambda: 2)
    shared, same_base = engine.explainer.shap_values(frame)
    assert np.array_equal(alone, shared) and base == same_base
    monkeypatch.setattr(joblib, "Parallel", lambda **_: (_ for _ in ()).throw(OSError("không mở được tiến trình")))
    assert np.array_equal(alone, engine.explainer.shap_values(frame)[0])


def test_explaining_a_list_does_not_freeze_the_other_pages(engine, splits):
    """Thư viện shap giữ khoá của Python suốt một lượt gọi: tính cả danh sách một lượt thì mọi trang khác của ứng dụng đứng yên."""
    import threading
    import time

    waits, done, frame = [], threading.Event(), pd.concat([splits[1].iloc[:200]] * 3, ignore_index=True)

    def other_page():
        last = time.perf_counter()
        while not done.is_set():
            time.sleep(0.002)
            now = time.perf_counter()
            waits.append(now - last)
            last = now

    page = threading.Thread(target=other_page)
    page.start()
    started = time.perf_counter()
    engine.explainer.shap_values(frame)
    took = time.perf_counter() - started
    done.set()
    page.join()
    assert max(waits) < max(0.25, took / 4), (max(waits), took)


def test_explanation_covers_every_original_feature_once(engine, profile):
    explanation = engine.explain(profile)
    assert sorted(c.feature for c in explanation.contributions) == sorted(FEATURE_NAMES)
    magnitudes = [abs(c.contribution) for c in explanation.contributions]
    assert magnitudes == sorted(magnitudes, reverse=True)


def test_explanation_labels_each_contribution_against_the_guidelines(engine):
    for sample in SAMPLE_PROFILES.values():
        explanation = engine.explain(sample)
        for c in explanation.contributions:
            assert c.concordance == guidelines.concordance(c.feature, c.value, c.contribution)
            assert (c.direction == "neutral") == (c.concordance == guidelines.NEGLIGIBLE_EFFECT)
        named = {c.feature for c in explanation.reasons_up + explanation.reasons_down}
        assert not named & guidelines.PROXY_FEATURES          # ozone, nhiệt độ: bối cảnh, không phải "lý do"


def test_explanation_serialises_for_the_llm(engine, profile):
    payload = engine.explain(profile).to_dict()
    assert {"predicted_risk", "reference_average_risk", "method", "contributions"} <= set(payload)
    first = payload["contributions"][0]
    assert {"feature", "label", "value", "contribution", "contribution_percentage_points", "direction",
            "guideline_check", "modifiable"} <= set(first)
    assert first["direction"] in {"increase", "decrease", "neutral"}
    assert first["guideline_check"] in guidelines.STATUS_LABELS.values()


def test_plain_language_only_names_reasons_a_reader_can_trust(engine, profile):
    explanation = engine.explain({**profile, "bmi": float("nan"), "smoking_status": "Unknown", "pm25": None})
    total = explanation.base_value + sum(c.contribution for c in explanation.contributions)
    assert total == pytest.approx(explanation.probability, abs=1e-4)     # ô trống không phá tính cộng
    reasons = explanation.reasons_up + explanation.reasons_down
    assert reasons
    for c in reasons:
        assert guidelines.shown_as_reason(c.feature, c.value, c.contribution)
    text = " ".join(plain_language(explanation))
    assert "Không rõ" not in text
    assert not any(FEATURES[name].label.lower() in text for name in guidelines.PROXY_FEATURES)


def test_lime_returns_weighted_conditions(engine, profile):
    table = engine.explainer.lime(profile, num_features=4)
    assert len(table) == 4 and table["Trọng số LIME"].abs().sum() > 0


# --- Đối chiếu khuyến cáo ----------------------------------------------------
def test_every_feature_has_a_guideline_entry_and_constraints_agree_with_it():
    assert set(guidelines.GUIDELINES) == set(FEATURE_NAMES)
    assert guidelines.PROXY_FEATURES <= set(ENVIRONMENT_FEATURES)
    for feature in MONOTONE_INCREASING:                   # mô hình chỉ bị ràng buộc theo hướng y văn kỳ vọng
        low, *_, high = _monotone_grid(feature)
        assert guidelines.expected_change(feature, low, high) == "increase", feature


def test_guideline_concordance_rules():
    check = guidelines.concordance
    assert check("hypertension", 1, +0.02) == guidelines.CONSISTENT
    assert check("hypertension", 1, -0.02) == guidelines.INCONSISTENT
    assert check("smoking_status", "smokes", -0.01) == guidelines.INCONSISTENT
    assert check("physical_activity", "no", +0.01) == guidelines.CONSISTENT
    assert check("heavy_drinking", "yes", +0.01) == guidelines.CONSISTENT
    assert check("heavy_drinking", "no", -0.01) == guidelines.NO_GUIDELINE      # không uống nhiều: không có kỳ vọng
    assert check("diabetes", "prediabetes", +0.01) == guidelines.NO_GUIDELINE
    assert check("gender", "Male", +0.01) == guidelines.NO_GUIDELINE
    assert check("smoking_status", "Unknown", +0.01) == guidelines.NO_GUIDELINE
    assert check("bmi", float("nan"), +0.01) == guidelines.NO_GUIDELINE
    assert check("age", 70, +0.0001) == guidelines.NEGLIGIBLE_EFFECT
    # Môi trường: PM2.5 có mốc WHO (5) và EPA (9); ozone và nhiệt độ chỉ là biến bối cảnh.
    assert check("pm25", 10.0, +0.01) == guidelines.CONSISTENT
    assert check("pm25", 7.0, +0.01) == guidelines.NO_GUIDELINE
    assert check("pm25", 4.0, +0.01) == guidelines.INCONSISTENT
    assert check("no2", 12.0, +0.01) == check("no2", 4.0, -0.01) == guidelines.CONSISTENT
    assert check("unhealthy_days", 20.0, +0.01) == guidelines.NO_GUIDELINE
    assert check("ozone", 45.0, +0.01) == check("temperature", 20.0, -0.01) == guidelines.PROXY
    assert check("ozone", 45.0, +0.0001) == guidelines.NEGLIGIBLE_EFFECT


def test_reasons_follow_guidelines_and_skip_context_variables():
    shown = guidelines.shown_as_reason
    assert not shown("ozone", 45.0, +0.02) and not shown("temperature", 20.0, -0.02)      # biến bối cảnh
    assert not shown("bmi", float("nan"), +0.02) and not shown("smoking_status", "Unknown", +0.01)   # bỏ trống
    assert not shown("bmi", 28, +0.016) and not shown("bmi", 35, -0.01)
    assert shown("bmi", 32, +0.01) and shown("bmi", 22, -0.01)
    assert not shown("age", 40, +0.01) and not shown("age", 70, -0.01)
    assert shown("age", 50, +0.01) and shown("age", 29, -0.014)
    assert shown("pm25", 10.0, +0.01) and not shown("pm25", 7.0, +0.01) and not shown("pm25", 10.0, -0.01)
    assert not shown("unhealthy_days", 20.0, +0.01)                     # không có mốc khuyến cáo định lượng
    assert not shown("heavy_drinking", "no", -0.01) and shown("smoking_status", "never smoked", -0.01)
    assert not shown("hypertension", 1, +0.001)                         # không đáng kể


def test_expected_change_judges_a_step_not_a_value():
    change = guidelines.expected_change
    assert change("smoking_status", "smokes", "formerly smoked") == "decrease"
    assert change("physical_activity", "no", "yes") == "decrease"
    assert change("pm25", 10.0, 6.0) == "decrease" and change("hypertension", 0, 1) == "increase"
    assert change("bmi", 31, 24) == "decrease" and change("bmi", 22, 27) == "increase"
    assert change("bmi", 22, 17) is None                                # thiếu cân cũng bất lợi
    assert change("gender", "Male", "Female") is None and change("ozone", 40.0, 45.0) is None
    assert change("smoking_status", "Unknown", "smokes") is None and change("pm25", 8.0, 8.0) is None

    check = guidelines.change_check
    assert check("hypertension", 0, 1, +0.03) == guidelines.CONSISTENT
    assert check("smoking_status", "smokes", "formerly smoked", +0.01) == guidelines.INCONSISTENT
    assert check("pm25", 10.0, 6.0, +0.0001) == guidelines.NEGLIGIBLE_EFFECT
    assert check("gender", "Male", "Female", +0.05) is None


def test_action_items_come_from_the_profile_for_every_band(profile):
    partial = {"hypertension": 1, "heart_attack": 0, "coronary_disease": 1, "diabetes": "prediabetes",
               "smoking_status": "smokes", "bmi": 31.0, "pm25": 10.5}
    states = [state for _, state, _ in guidelines.action_items(partial)]
    assert states == ["Tăng huyết áp", "Bệnh mạch vành", "Tiền đái tháo đường", "Đang hút thuốc",
                      "BMI 31, béo phì (từ 30)", "Bụi mịn PM2.5 10,5 µg/m³, vượt chuẩn năm 9 µg/m³"]
    # Hồ sơ đầy đủ: thứ tự bệnh nền -> lối sống -> cân nặng; PM2.5 7,5 chưa vượt chuẩn nên không nêu.
    items = guidelines.action_items(profile)
    assert [name for name, _, _ in items] == ["hypertension", "diabetes", "high_cholesterol", "smoking_status",
                                              "heavy_drinking", "physical_activity", "bmi"]
    assert items[-1][1] == "BMI 29,5, thừa cân (25 đến dưới 30)" and all(advice for _, _, advice in items)
    # Đã từng nhồi máu cơ tim thì không nhắc thêm bệnh mạch vành (cùng một việc cần làm).
    assert [name for name, _, _ in guidelines.action_items(HIGH_RISK)][:2] == ["hypertension", "heart_attack"]
    assert "coronary_disease" not in {name for name, _, _ in guidelines.action_items(HIGH_RISK)}
    assert guidelines.action_items(HEALTHY) == []
    assert guidelines.action_items({**HEALTHY, "bmi": float("nan"), "pm25": float("nan")}) == []
    assert [name for name, _ in guidelines.advice_for(profile)] == [
        "hypertension", "high_cholesterol", "smoking_status", "heavy_drinking", "physical_activity"]


# --- Bộ ngưỡng theo quần thể -------------------------------------------------------------------------------------
def test_engine_without_population_sets_always_uses_its_own_thresholds(engine):
    assert engine.threshold_sets == {} and engine.populations() == ["all"]
    for key in ("employed", "all", "", None, "khong-co"):
        assert engine.for_population(key) is engine
    assert engine.population == "all" and engine.population_label == "Mọi người trưởng thành"


def test_population_view_swaps_only_the_band_cuts(engine_with_sets):
    base = engine_with_sets
    chosen = base.threshold_sets["employed"]
    view = base.for_population("employed")
    assert base.populations() == ["all", "employed"]
    assert view is not base and view.population == "employed" and view.population_label == "Người đang đi làm"
    assert view.thresholds == {"screening": chosen["screening"], "high": chosen["high"]}
    assert view.band_rates == chosen["test"]["band_rates"]
    assert base.population == "all"
    assert base.thresholds["screening"] == base.threshold_sets["all"]["screening"]          # engine gốc không đổi
    # Một xác suất nằm giữa hai ngưỡng mời khám: chỉ bộ cho người đang đi làm đánh dấu mời.
    middle = (chosen["screening"] + base.thresholds["screening"]) / 2
    assert chosen["screening"] < base.thresholds["screening"]
    assert view.risk_band(middle) != "low" and base.risk_band(middle) == "low"
    # Con số của từng người, thứ hạng và lời giải thích dùng chung.
    assert view.predict_proba(HIGH_RISK) == base.predict_proba(HIGH_RISK)
    assert view.percentile(middle) == base.percentile(middle)
    assert view.explainer is base.explainer and view.pipeline is base.pipeline
    # Đổi qua lại không chồng bản sao lên bản sao.
    assert view.for_population("employed") is view and view.for_population("all") is base
    assert view.for_population("khong-co") is base and base.for_population("") is base


def test_report_names_the_threshold_set_it_used(engine_with_sets):
    from stroke_advisor import report

    general = report.build_report(engine_with_sets, HIGH_RISK).to_markdown()
    working = report.build_report(engine_with_sets.for_population("employed"), HIGH_RISK).to_markdown()
    assert "Ngưỡng cho người đang đi làm" in working and "Ngưỡng cho" not in general
    assert "đo trên người đang đi làm" in working
