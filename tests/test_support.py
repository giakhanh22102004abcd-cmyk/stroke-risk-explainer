"""Hồ sơ hiếm gặp: tổ hợp tuổi x số bệnh nền mà dữ liệu đã học có quá ít người."""

from __future__ import annotations

import pandas as pd
import pytest

from stroke_advisor import agent, batch, support
from stroke_advisor.web import service

# Người 21 tuổi mang 6 bệnh nền: trong dữ liệu phát triển thật chỉ có 14 người như vậy.
YOUNG_AND_ILL = {
    "age": 21, "hypertension": 1, "high_cholesterol": "yes", "diabetes": "yes", "heart_attack": 1,
    "coronary_disease": 1, "kidney_disease": 1, "copd": 0, "depression": 0,
}


@pytest.fixture
def counted(engine, splits, monkeypatch):
    """Engine của bộ kiểm thử, gắn bảng đếm tính trên phần dữ liệu huấn luyện của nó."""
    X_train = splits[0]
    monkeypatch.setitem(engine.metadata, "support", support.support_table(X_train))
    return engine


def test_condition_count_and_age_band(profile):
    assert support.condition_count({**profile, **YOUNG_AND_ILL}) == 6
    healthy = {**profile, **{name: 0 for name in support.CONDITIONS}, "high_cholesterol": "no", "diabetes": "no"}
    assert support.condition_count(healthy) == 0
    # Tiền đái tháo đường và "Không rõ" không phải là đã được chẩn đoán.
    assert support.condition_count({**healthy, "diabetes": "prediabetes", "high_cholesterol": "Unknown"}) == 0
    assert [support.age_band(age) for age in (18, 29, 30, 79, 80, 95)] == \
        ["18–29", "18–29", "30–39", "70–79", "từ 80", "từ 80"]


def test_support_table_counts_every_row_once(splits):
    X_train = splits[0]
    table = support.support_table(X_train)
    assert table["n"] == len(X_train) and table["min_support"] == support.MIN_SUPPORT
    assert sum(sum(row) for row in table["counts"].values()) == len(X_train)
    assert list(table["counts"]) == [label for *_, label in support.AGE_BANDS]
    # Bảng đếm khớp với cách đếm từng hồ sơ.
    first = X_train.iloc[0].to_dict()
    band, count = support.age_band(first["age"]), support.condition_count(first)
    assert table["counts"][band][count] == sum(
        support.age_band(row["age"]) == band and support.condition_count(row) == count
        for row in X_train.to_dict("records"))


def test_rare_profile_is_flagged_with_a_note(counted, profile):
    young = {**profile, **YOUNG_AND_ILL}
    assessment = counted.assess(young)
    assert assessment.rare_profile and assessment.support is not None
    assert assessment.support < support.MIN_SUPPORT
    note = counted.rare_note(young)
    assert note.startswith("Hồ sơ hiếm gặp") and "18–29" in note and "6/8 bệnh nền" in note
    assert "kém tin cậy" in support.rare_note(young, counted.support_table, short=True)
    assert assessment.to_dict()["rare_profile"] is True

    common = counted.assess(profile)                     # 58 tuổi, tăng huyết áp: rất nhiều người như vậy
    assert not common.rare_profile and common.support >= support.MIN_SUPPORT
    assert counted.rare_note(profile) is None


def test_engine_without_a_support_table_stays_silent(engine, profile):
    young = {**profile, **YOUNG_AND_ILL}
    assert "support" not in engine.metadata
    assessment = engine.assess(young)
    assert assessment.support is None and not assessment.rare_profile and engine.rare_note(young) is None


def test_rare_note_reaches_the_page_the_batch_and_the_assistant(counted, profile):
    young = {**profile, **YOUNG_AND_ILL}
    notes = service.engine_notes(counted, young, remarks=["Ghi chú khác."])
    assert notes[0].startswith("Hồ sơ hiếm gặp") and notes[1] == "Ghi chú khác."   # cảnh báo đứng đầu
    assert not any(note.startswith("Hồ sơ hiếm gặp") for note in service.engine_notes(counted, profile))

    frame = pd.DataFrame([profile, young])
    table = batch.score_frame(counted, frame, explain=False).table
    assert not table.loc[0, "note"].startswith("Hồ sơ hiếm gặp")
    assert table.loc[1, "note"].startswith("Hồ sơ hiếm gặp")

    results, _ = service.score_profiles(counted, [profile, young], explain=False)
    assert [item["rare_profile"] for item in results] == [False, True]

    context = agent.build_context(counted, young, counted.assess(young), counted.explain(young))
    assert "ho_so_hiem_gap" in context
    assert "ho_so_hiem_gap" not in agent.build_context(counted, profile, counted.assess(profile),
                                                         counted.explain(profile))


def test_demo_list_leaves_out_rare_profiles(counted):
    demo = batch.demo_frame(counted, 60)
    assert not any(support.is_rare(row, counted.support_table) for row in demo.to_dict("records"))
    assert len(demo) == 60


def test_missing_columns_effect_and_the_file_notice(engine, splits, monkeypatch):
    _, X_test, _, y_test = splits
    effect = support.missing_columns_effect(engine.predict_proba_frame, X_test, y_test.to_numpy(),
                                            engine.thresholds["screening"])
    assert set(effect["each"]) == set(support.CONDITIONS) and effect["n"] == len(X_test)
    assert all(0 <= value <= 1 for value in [effect["full"], effect["all"], effect["diagnoses"], *effect["each"].values()])
    # Bỏ hết cột bệnh nền thì không thể tìm được nhiều ca hơn khi có đủ cột.
    assert effect["all"] <= effect["full"]

    # Câu báo: một cột thiếu nêu đúng cột đó; nhiều cột thiếu nêu mức cộng dồn, không cộng từng cột.
    one = batch._missing_effect_text(["kidney_disease"], effect)
    assert "Bệnh thận" in one and batch.pct(effect["each"]["kidney_disease"], 0) in one
    many = batch._missing_effect_text(list(support.DIAGNOSIS_COLUMNS), effect)
    assert "cộng dồn" in many and batch.pct(effect["all"], 0) in many and batch.pct(effect["diagnoses"], 0) in many
    assert batch._missing_effect_text(["kidney_disease"], None) == ""     # engine cũ chưa có bảng: im lặng
    assert batch._missing_effect_text(["age"], effect) == ""                # không phải cột bệnh nền

    # Đi qua cả đường đọc tệp: tệp thiếu năm cột chẩn đoán thì câu báo nằm trong ghi chú mức tệp.
    monkeypatch.setitem(engine.metadata, "missing_columns", effect)
    frame = X_test.head(30).drop(columns=list(support.DIAGNOSIS_COLUMNS))
    notices = batch.score_frame(engine, frame, explain=False).notices
    absent = next(notice for notice in notices if notice.startswith("Tệp không có cột"))
    assert "Đo trên dữ liệu kiểm định năm 2025" in absent and "cộng dồn" in absent
