"""Phép giả lập theo bệnh nền và thuốc lá của người Việt: tỉ lệ có đúng như bài báo in không, trọng số có khớp không, và câu kết luận có nói quá không."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

import numpy as np
import pytest

from stroke_advisor import config, goal, local_check, nhanes, vietnam
from stroke_advisor.data import load_splits
from stroke_advisor.prediction_engine import PredictionEngine
from stroke_advisor.schema import ENVIRONMENT_FEATURES, FEATURE_NAMES

EVIDENCE = vietnam.stored()


@pytest.fixture(scope="module")
def people():
    return vietnam.like_vietnam(load_splits()[1])


def test_the_shares_worked_backwards_give_the_printed_totals():
    """Bài báo không in phần của mỗi giới, mỗi nhóm tuổi. Suy ngược ra thì phải dựng lại được đúng các tỉ lệ chung in trong bài."""
    share = vietnam.implied_shares()
    for names in ((vietnam.MEN, vietnam.WOMEN), tuple(vietnam.AGES)):
        assert sum(share[name] for name in names) == pytest.approx(1) and all(0.15 < share[name] < 0.55 for name in names)
        for table, whole in ((vietnam.PRESSURE, 28.33), (vietnam.SUGAR, 6.96), (vietnam.HEAVY, 20.57), (vietnam.FAT, 15.63), (vietnam.BOTH, 3.92)):
            assert sum(share[name] * table[name] for name in names) == pytest.approx(whole, abs=0.03)


def test_every_table_is_a_whole_group_of_people():
    for names, wanted in vietnam.targets():
        assert sum(wanted.values()) == pytest.approx(1, abs=1e-9), names
        assert min(wanted.values()) >= 0, names


def test_after_weighting_the_group_has_the_published_rates(people):
    weight = vietnam.rake(people)
    assert weight.mean() == pytest.approx(1) and weight.min() > 0
    cells = vietnam._cells(people)
    for names, wanted in vietnam.targets():
        for key, value in wanted.items():
            inside = np.logical_and.reduce([cells[name] == part for name, part in zip(names, key)])
            assert (weight * inside).sum() / weight.sum() == pytest.approx(value, abs=6e-4), (names, key)
    had = people["stroke"].to_numpy() == 1
    group = EVIDENCE["groups"]["vn"]
    assert (len(people), int(had.sum())) == (EVIDENCE["people"], EVIDENCE["cases"])
    assert vietnam.effective(weight) == pytest.approx(group["effective"], rel=1e-3) and vietnam.effective(weight[had]) == pytest.approx(group["effective_cases"], rel=1e-3)


def test_only_what_a_clinic_here_would_know_is_used(people):
    assert people[list(ENVIRONMENT_FEATURES)].isna().all(axis=None) and (people["depression"] == 0).all()
    assert people["age"].between(25, 64).all() and set(FEATURE_NAMES) <= set(people)


def test_the_published_numbers_come_out_again_without_resampling(people):
    """Phần gặp được khi mời 10%, tính lại từ mô hình đang dùng, không cần 1.000 lần rút lại."""
    risk, had = PredictionEngine.load().predict_proba_frame(people[list(FEATURE_NAMES)]), people["stroke"].to_numpy() == 1
    scores = local_check.rankings(people[list(FEATURE_NAMES)], risk)
    for name, weight in (("us", np.ones(len(people))), ("vn", vietnam.rake(people))):
        found = nhanes._by_cluster(people.assign(weight=weight), [(had, scores, risk)], weighted=True, rounds=1)
        for key in ("auc", "gain_age", "gain_count", *(f"found_{ranking}" for ranking in goal.RANKING_LABELS)):
            assert found[key][0] == pytest.approx(EVIDENCE["groups"][name]["result"][key][0], abs=2e-3), (name, key)


def test_the_words_follow_the_rule_and_never_call_it_vietnamese_data():
    """Đủ 100 ca hiệu dụng và cận dưới trên 0 thì mới nói "hơn"; và dù hơn, tiêu chí "Đúng với người Việt Nam" vẫn để ngỏ."""
    group = EVIDENCE["groups"]["vn"]
    changed = lambda **new: {**EVIDENCE, "groups": {**EVIDENCE["groups"], "vn": {**group, **new}}}  # noqa: E731
    assert vietnam.conclusion(EVIDENCE) == vietnam.AHEAD and group["effective_cases"] >= local_check.ENOUGH and group["result"]["gain_age"][1] > 0
    assert "chưa đủ" in vietnam.conclusion(changed(effective_cases=local_check.ENOUGH - 1))
    assert "chưa rõ" in vietnam.conclusion(changed(result={**group["result"], "gain_age": [0.1, -0.01, 0.2]}))
    main = json.loads(config.GOAL_EVIDENCE_PATH.read_text(encoding="utf-8"))
    assert EVIDENCE["model"] == nhanes.stored()["model"] and EVIDENCE["model"]["trained_on"] == main["model"]["trained_on"]
    assert next(item for item in goal.criteria(main) if item.key == "vietnam").verdict == goal.OPEN
    readme, training = goal.README_PATH.read_text(encoding="utf-8"), goal.TRAINING_PATH.read_text(encoding="utf-8")
    assert "giả lập bệnh nền người Việt" in readme and "Chưa phải dữ liệu Việt Nam" in readme
    section = training[training.index("### 8.4."):training.index("## 9.")]
    assert vietnam.table_markdown(EVIDENCE) in section and "chưa đo" in section and "chưa thấy hơn" in section
    assert group["result"]["gain_count"][1] < 0 < group["result"]["gain_count"][2]                         # "chưa thấy hơn đếm yếu tố nguy cơ" còn đúng
    assert all(link in section for _, link in vietnam.SOURCES.values())


def test_the_section_quotes_the_numbers_it_should(people):
    section = re.sub(r"\s+", " ", goal.TRAINING_PATH.read_text(encoding="utf-8").split("### 8.4.")[1].split("## 9.")[0])
    share, weight = vietnam.implied_shares(), vietnam.rake(people)
    tell = lambda name: f"{share[name] * 100:.1f}%".replace(".", ",")  # noqa: E731
    assert f"nam {tell(vietnam.MEN)}; bốn nhóm tuổi lần lượt " + ", ".join(tell(name) for name in vietnam.AGES) in section
    assert f"nhân trọng số tới {weight.max():.0f} lần" in section and f"{EVIDENCE['cases']} ca thật co lại còn {EVIDENCE['groups']['vn']['effective_cases']:.0f}" in section


@pytest.mark.skipif(not os.environ.get("CI") or sys.platform != "linux" or sys.version_info[:2] != (3, 12), reason="tính lại cả khoảng tin cậy mất hơn một phút: chỉ chạy một lần, trên GitHub")
def test_the_whole_check_can_be_worked_out_again():
    done = subprocess.run([sys.executable, str(config.PROJECT_ROOT / "scripts" / "12_vietnam.py"), "--check"], capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
