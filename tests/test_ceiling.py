"""Trần của bộ câu hỏi: mô hình học thẳng từ người về sau chết có đúng là chưa thấy ai mà nó xếp hạng không, và câu chữ có nói quá kết quả không."""

from __future__ import annotations

import copy
import re

import numpy as np
import pandas as pd
import pytest

from stroke_advisor import ceiling, config, goal, mortality
from stroke_advisor.goal import AGE_ONLY, MODEL, RISK_COUNT
from test_mortality import goal_evidence

EVIDENCE = ceiling.stored()


def crowd(size: int = 9_000, seed: int = 3) -> pd.DataFrame:
    """Người giả lập, ba đợt: chết nhiều hơn khi già, khi hút thuốc và khi huyết áp đo được cao."""
    rng = np.random.default_rng(seed)
    people = pd.DataFrame({"cycle": np.repeat(["a", "b", "c"], size // 3), "age": rng.integers(20, 80, size).astype(float), "gender": rng.choice(["Male", "Female"], size),
                           "bmi": np.where(rng.random(size) < 0.05, np.nan, rng.normal(26, 4, size)), "smoking_status": rng.choice(["never smoked", "formerly smoked", "smokes"], size),
                           "systolic": np.where(rng.random(size) < 0.1, np.nan, rng.normal(125, 18, size)), "treated": rng.random(size) < 0.2,
                           "high_cholesterol": rng.choice(["no", "yes", "Unknown"], size), "diabetes": rng.choice(["no", "yes"], size, p=[0.9, 0.1]), "heavy_drinking": "no", "physical_activity": "yes",
                           **{name: 0 for name in ("hypertension", "heart_attack", "coronary_disease", "kidney_disease", "copd", "depression")}})
    hazard = 0.002 * np.exp(0.06 * (people["age"] - 40)) * np.where(people["smoking_status"] == "smokes", 4, 1) * np.exp(0.03 * (people["systolic"].fillna(125) - 125))
    until = rng.exponential(1 / hazard)
    return people.assign(years=np.minimum(until, 10.0), died_heart_or_stroke=until < 10)


# --- Phép tính ----------------------------------------------------------------------------------------
def test_nobody_is_ranked_by_a_model_that_has_seen_them():
    """Đổi hết số phận của một đợt: điểm của chính đợt ấy không được đổi, điểm của các đợt khác thì phải đổi."""
    people = crowd()
    here = (people["cycle"] == "b").to_numpy()
    table, other = ceiling.answers(people), people.copy()
    other.loc[here, "died_heart_or_stroke"] = ~other.loc[here, "died_heart_or_stroke"]
    before, after = ceiling.learned(table, people), ceiling.learned(table, other)
    assert np.allclose(before[here], after[here]) and np.abs(before[~here] - after[~here]).max() > 1e-3


def test_the_ceiling_uses_the_answers_and_the_measurement_raises_it():
    people = crowd()
    died, table = people["died_heart_or_stroke"].to_numpy(bool), ceiling.answers(people)
    assert "systolic" not in table and {"systolic", "systolic_unknown", "treated"} <= set(ceiling.answers(people, pressure=True)) and not table.isna().any().any()

    def found(score) -> int:
        return int(died[np.argsort(-score)[:900]].sum())

    by_age, by_answers, by_pressure = found(people["age"].to_numpy()), found(ceiling.learned(table, people)), found(ceiling.learned(ceiling.answers(people, pressure=True), people))
    assert by_age * 1.1 < by_answers and by_answers * 1.02 < by_pressure


def test_the_same_columns_are_made_for_every_group_of_people():
    """Một nhóm không có ai trả lời "có" thì cột ấy vẫn phải có mặt, nếu không hai đợt sẽ lệch cột."""
    people = crowd()
    assert list(ceiling.answers(people.head(1))) == list(ceiling.answers(people)) and ceiling.answers(people.head(1)).shape == (1, 29)


# --- Con số đã công bố -----------------------------------------------------------------------------------
def test_what_is_published_is_what_was_measured():
    readme, training = goal.README_PATH.read_text(encoding="utf-8"), goal.TRAINING_PATH.read_text(encoding="utf-8")
    assert ceiling.readme_line(EVIDENCE) in readme and ceiling.table_markdown(EVIDENCE) in training and ceiling.reading_markdown(EVIDENCE) in training
    later = mortality.stored()
    assert EVIDENCE["model"] == later["model"] and list(EVIDENCE["groups"]) == list(ceiling.GROUPS)
    for key, group in EVIDENCE["groups"].items():
        if key in later["groups"]:                                                             # cùng người, cùng ca, cùng cách đếm với phép thử "nhìn về sau"
            item = later["groups"][key]["outcomes"][ceiling.OUTCOME]
            assert (group["people"], group["cases"]) == (later["groups"][key]["people"], item["cases"])
            assert {ranking: group["found"][ranking][ceiling.MAIN] for ranking in (MODEL, RISK_COUNT, AGE_ONLY)} == item["found"]
        for ranking, other in ceiling.AGAINST.items():
            for at, (value, low, high) in enumerate(group["gain"][ranking]):
                assert value == pytest.approx((group["found"][ranking][at] - group["found"][other][at]) / group["cases"], abs=1e-5) and low < value < high
        assert all(counts == sorted(counts) for counts in group["found"].values())             # mời nhiều hơn thì không thể gặp ít hơn


def test_the_words_never_say_more_than_the_numbers():
    """Khoảng tin cậy còn chứa 0 thì mới được nói là gần sát trần; chỗ nào trần hơn rõ thì phải nói ra."""
    words, young = ceiling.reading_markdown(EVIDENCE), EVIDENCE["groups"][mortality.WORKING_AGE]
    assert ceiling.near(EVIDENCE) == (young["gain"][ceiling.CEILING][ceiling.MAIN][1] <= 0) and ("gần sát trần" in words) == ceiling.near(EVIDENCE)
    clear = [at for at, value in enumerate(young["gain"][ceiling.CEILING]) if value[1] > 0 and at != ceiling.MAIN]
    assert ("Vẫn còn chỗ để tốt lên" in words) == bool(clear)
    elder = {ranking: counts[ceiling.MAIN] for ranking, counts in EVIDENCE["groups"][ceiling.ELDER]["found"].items()}
    assert ("không kém hai cách kia" in words) == (elder[MODEL] >= max(elder[RISK_COUNT], elder[AGE_ONLY]))
    ahead = copy.deepcopy(EVIDENCE)
    ahead["groups"][mortality.WORKING_AGE]["gain"][ceiling.CEILING][ceiling.MAIN] = [0.08, 0.03, 0.13]
    assert "chưa sát trần" in ceiling.reading_markdown(ahead) and "Chưa sát trần" in ceiling.readme_line(ahead) and "hơn rõ" in ceiling.reading_markdown(ahead)
    assert ceiling.differences(EVIDENCE, EVIDENCE) == []
    moved = copy.deepcopy(EVIDENCE)
    moved["groups"][mortality.EMPLOYED]["found"][MODEL][0] += 5
    moved["price"][goal.EVERYONE][2] -= 400
    assert len(ceiling.differences(moved, EVIDENCE)) == 2


def test_the_price_of_adding_age_is_told_with_the_gain():
    """Cộng thêm tuổi thì gặp nhiều người về sau chết hơn, nhưng gặp ít người từng đột quỵ hơn. Nói một bên mà giấu bên kia là sai."""
    measured = goal_evidence()
    for key, (cases, ours, with_age) in EVIDENCE["price"].items():
        point = goal.point(measured, 0.10, key)
        assert cases == measured["populations"][key]["strokes"] and ours / cases == pytest.approx(point[MODEL]["recall"], abs=1e-3) and with_age < ours
        assert ceiling._swap(EVIDENCE["price"][key]) in ceiling.reading_markdown(EVIDENCE)


def test_the_picture_draws_each_bar_as_long_as_its_number(tmp_path):
    figure = ceiling.draw(EVIDENCE, tmp_path / "hinh.svg").read_text(encoding="utf-8")
    assert figure == (config.FIGURES_DIR / ceiling.FIGURE).read_text(encoding="utf-8") and ceiling.FIGURE in goal.TRAINING_PATH.read_text(encoding="utf-8")
    bars = [float(end) - float(start) for start, end in re.findall(r'<path d="M([\d.]+) \d+H([\d.]+)V', figure)]
    numbers = [int(number) for number in re.findall(r'font-size="33"[^>]*>(\d+)<', figure)]
    assert len(bars) == len(numbers) == 5 and all(abs(bar / 11.4 - number) <= 0.51 for bar, number in zip(bars, numbers))


def test_the_step_from_nha_trang_only_moves_people_of_different_ages():
    """Người cùng tuổi vẫn xếp đúng như phần mềm; người lớn tuổi hơn mà nguy cơ chỉ bằng mức quen thuộc của tuổi mình thì đứng trước, đúng bằng số ca đếm được."""
    usual, knots = EVIDENCE["nha_trang"]["usual"], list(ceiling.FIRST_STROKES)
    number = np.array([0.01, 0.03, 0.02, 0.2])
    assert list(np.argsort(ceiling.by_nha_trang(np.full(4, 57.0), number, usual))) == list(np.argsort(number))
    typical = np.array(usual) / (1 + np.array(usual))                                          # odds quen thuộc của mỗi tuổi, đổi lại thành xác suất
    score = ceiling.by_nha_trang(knots, typical, usual)
    assert np.allclose(np.exp(score), list(ceiling.FIRST_STROKES.values())) and np.all(np.diff(score) > 0)
    edge = ceiling.by_nha_trang([20, 80, 90], [0.05] * 3, usual)
    assert edge[0] < edge[1] == edge[2]                                                        # dưới 30 còn thấp hơn nữa; trên 80 đi ngang vì hai phía đều không đếm riêng


def test_a_failed_attempt_is_told_as_failed():
    tried, words, training = EVIDENCE["nha_trang"], ceiling.nha_trang_markdown(EVIDENCE), goal.TRAINING_PATH.read_text(encoding="utf-8")
    assert words in training and ceiling.NHA_TRANG_SOURCE[1] in training and not ceiling.passed(tried) and "Không qua, nên không dùng" in words
    later = mortality.stored()["groups"]
    for key, group, outcome in (("stroke", mortality.EVERYONE, "stroke"), ("either", mortality.EVERYONE, ceiling.OUTCOME), ("young", mortality.WORKING_AGE, ceiling.OUTCOME)):
        known = later[group]["outcomes"][outcome]                                              # vẫn những người ấy, đếm như phép thử "nhìn về sau"
        assert tried[key]["cases"] == known["cases"] and all(tried[key]["found"][ranking] == count for ranking, count in known["found"].items())
    for part in ("stroke", "either", "young", "job"):
        for other, (value, low, high) in tried[part]["gain"].items():
            assert value == pytest.approx((tried[part]["found"][ceiling.NHA_TRANG] - tried[part]["found"][other]) / tried[part]["cases"], abs=1e-5) and low < value < high
    better = copy.deepcopy(EVIDENCE)
    better["nha_trang"]["stroke"]["gain"] = {MODEL: [0.05, 0.02, 0.08], AGE_ONLY: [0.0, -0.05, 0.05]}
    assert not ceiling.passed(better["nha_trang"])                                             # còn rào chắn của người đang đi làm
    better["nha_trang"]["job"]["gain"][MODEL] = [-0.005, -0.02, 0.01]
    assert ceiling.passed(better["nha_trang"]) and "Không qua" not in ceiling.nha_trang_markdown(better)
    moved = copy.deepcopy(EVIDENCE)
    moved["nha_trang"]["job"]["found"][ceiling.NHA_TRANG] += 9
    assert len(ceiling.differences(moved, EVIDENCE)) == 1


# --- Danh sách lẫn nhiều lứa tuổi ---------------------------------------------------------------------
def test_the_button_follows_the_rule_set_before_counting():
    """Luật: rõ là hơn phần mềm, và không kém xếp theo tuổi, tính riêng ca chết vì đột quỵ. Trượt một trong hai thì không có nút, và tài liệu nói đúng như vậy."""
    tried = EVIDENCE["mixed"]
    assert ceiling.worth_a_button(tried) and 'nút "Xếp lại, tính thêm tuổi"' in ceiling.mixed_reading(tried)
    for ranking, worse in ((MODEL, [0.1, -0.001, 0.2]), (AGE_ONLY, [-0.001, -0.05, 0.05])):
        failed = copy.deepcopy(tried)
        failed["stroke"]["gain"][ranking] = worse
        assert not ceiling.worth_a_button(failed) and "chỉ nhắc nhân viên" in ceiling.mixed_reading(failed)


def test_the_mixed_list_counts_are_the_ones_measured_elsewhere():
    """Ba cách xếp có sẵn phải ra đúng số đã ghi ở phép thử về sau; cách cộng thêm tuổi phải ra đúng số ở bảng trần."""
    saved, tried = mortality.stored()["groups"][mortality.EVERYONE]["outcomes"], EVIDENCE["mixed"]
    for outcome in ("stroke", "heart_or_stroke"):
        assert tried[outcome]["cases"] == saved[outcome]["cases"] and {key: tried[outcome]["found"][key] for key in (MODEL, AGE_ONLY, RISK_COUNT)} == saved[outcome]["found"]
    every = EVIDENCE["groups"][mortality.EVERYONE]
    assert tried["heart_or_stroke"]["found"][ceiling.NUMBER_AGE] == every["found"][ceiling.NUMBER_AGE][ceiling.MAIN]
    said, stroke = ceiling.told(), tried["stroke"]
    ours, plain = (round(stroke["found"][key] / stroke["cases"] * 100) for key in (ceiling.NUMBER_AGE, MODEL))
    assert f"trong 100 người về sau chết vì đột quỵ gặp được {ours} thay vì {plain}" in said and "41.306 người" in said


def test_adding_age_only_moves_people_of_different_ages():
    """Cùng tuổi thì ai có con số cao hơn vẫn đứng trước; cùng con số thì người già hơn đứng trước. Trên 85 tuổi thì tính như 85: khảo sát không ghi riêng."""
    step = EVIDENCE["mixed"]["step"]
    assert (np.diff(ceiling.with_age([60] * 5, [0.01, 0.03, 0.1, 0.3, 0.6], step)) > 0).all()
    assert (np.diff(ceiling.with_age([20, 40, 55, 70, 80, 85], [0.05] * 6, step)) > 0).all()
    assert np.ptp(ceiling.with_age([85, 99], [0.05, 0.05], step)) == 0


def test_a_changed_count_in_the_mixed_list_is_reported():
    other = copy.deepcopy(EVIDENCE)
    other["mixed"]["stroke"]["found"][AGE_ONLY] += 5
    assert ceiling.differences(EVIDENCE, EVIDENCE) == [] and any("nhiều lứa tuổi" in line for line in ceiling.differences(other, EVIDENCE))
