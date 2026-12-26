"""Phần mềm tự chấm mình trên danh sách của chính nơi dùng: phép so phải công bằng, luật kết luận đã chốt trước thì không được đổi
theo kết quả, và chưa đủ người thì phải nói là chưa đủ."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from stroke_advisor import cli, goal
from stroke_advisor.data import load_splits
from stroke_advisor.local_check import (AHEAD, BEHIND, ENOUGH, FEW, NONE, SHARE, UNCLEAR, Outcome, auc, glance, headline, matched_gain,
                                        measure, note, pool, rankings, read_steps, rehearse, seen_before)
from stroke_advisor.schema import FEATURE_NAMES
from conftest import SAMPLE_PATH


def made(ours: int, theirs: int, both: int, neither: int) -> Outcome:
    """Một kết quả dựng sẵn: chỉ phần mềm gặp, chỉ xếp theo tuổi gặp, cả hai cùng gặp, không ai gặp."""
    model = np.repeat([True, False, True, False], [ours, theirs, both, neither])
    age = np.repeat([False, True, True, False], [ours, theirs, both, neither])
    return Outcome(len(model) * 60, {goal.MODEL: model, goal.RISK_COUNT: age, goal.AGE_ONLY: age})


# --- Luật và thống kê -----------------------------------------------------------------
def test_the_rule_was_settled_before_any_case_here():
    """Đổi một trong các mốc này sau khi đã có dữ liệu là chọn luật theo kết quả."""
    assert (SHARE, ENOUGH) == (0.10, 100)
    assert [item.verdict for item in (made(0, 0, 0, 0), made(40, 2, 20, 37), made(25, 5, 25, 45), made(12, 8, 30, 50), made(5, 25, 25, 45))] \
        == [NONE, FEW, AHEAD, UNCLEAR, BEHIND]           # 99 ca dù hơn hẳn vẫn là chưa đủ
    assert "Cần 100" in headline(made(40, 2, 20, 37)) and "Hãy xếp theo tuổi" in headline(made(5, 25, 25, 45))
    assert glance(made(0, 0, 0, 0)) == "" and "99 trên 100" in glance(made(40, 2, 20, 37)) and "quá ít" in note(made(40, 2, 20, 37))


def test_matched_gain_is_the_agresti_min_interval():
    ours, theirs = made(12, 3, 20, 15).met[goal.MODEL], made(12, 3, 20, 15).met[goal.AGE_ONLY]
    gain, low, high = matched_gain(ours, theirs)
    assert gain == pytest.approx(9 / 50)
    assert (low, high) == pytest.approx((9 / 52 - 1.959964 * (16 - 81 / 52) ** .5 / 52, 9 / 52 + 1.959964 * (16 - 81 / 52) ** .5 / 52))
    back = matched_gain(theirs, ours)
    assert back == pytest.approx((-gain, -high, -low)) and matched_gain([], []) == (0.0, -1.0, 1.0)


def test_auc_matches_scikit_learn_and_pools_by_pairs():
    from sklearn.metrics import roc_auc_score

    rng = np.random.default_rng(1)
    groups = [(rng.random(n) < .2, np.round(rng.normal(size=n), 1)) for n in (300, 80)]        # có người bằng điểm nhau
    groups = [(cases, score + cases) for cases, score in groups]
    singles = [auc([group]) for group in groups]
    for (cases, score), found in zip(groups, singles):
        assert found[0] == pytest.approx(roc_auc_score(cases, score)) and found[1] < found[0] < found[2]
    pairs = np.array([cases.sum() * (~cases).sum() for cases, _ in groups])
    assert auc(groups)[0] == pytest.approx(pairs @ [found[0] for found in singles] / pairs.sum())
    assert auc([(np.zeros(5), np.arange(5))]) is None


# --- Phép so phải công bằng ---------------------------------------------------------------
def test_the_order_of_the_file_gives_nothing_away(splits):
    """Tệp do ứng dụng xuất ra đặt người từng đột quỵ lên đầu; người bằng điểm nhau không được hưởng lợi từ thứ tự đó."""
    X = pd.concat([splits[1].iloc[[0]]] * 400, ignore_index=True)
    had = np.arange(400) < 100
    result = measure(had, rankings(X, np.full(400, 5.0)))
    assert result.cases == 100 and all(2 <= result.found(key) <= 20 for key in goal.RANKING_LABELS)          # khoảng 10, không phải 40
    assert (result.people, result.lists) == (400, 1) and pool([result, result]).cases == 200 and pool([]).verdict == NONE


def test_each_list_is_ranked_on_its_own():
    """Gộp hai danh sách không được biến người đứng đầu danh sách nhỏ thành người đứng giữa danh sách lớn."""
    small = measure([True] + [False] * 9, {key: np.arange(10, 0, -1) for key in goal.RANKING_LABELS})
    large = measure([True] + [False] * 99, {key: np.arange(100) + 100 for key in goal.RANKING_LABELS})
    both = pool([small, large])
    assert (small.found(), large.found(), both.found(), both.people, both.lists) == (1, 0, 1, 110, 2)


def test_the_same_people_examined_again_are_not_counted_twice():
    last_year, this_year, elsewhere = {"A1", "A2", "A3", "A4"}, {"A1", "A2", "A9"}, {"B1", "B2"}
    assert seen_before(last_year, [this_year]) and not seen_before(elsewhere, [this_year]) and not seen_before(set(), [this_year, set()])


@pytest.fixture(scope="module")
def working(engine):
    """Người đang đi làm trong mẫu thử năm 2025, chấm bằng mô hình nhỏ của bộ kiểm thử."""
    _, test = load_splits(SAMPLE_PATH)
    mask = goal.employed_mask(test)
    scores = rankings(test.X, engine.predict_proba_frame(test.X))
    return test.y.to_numpy()[mask], {key: value[mask] for key, value in scores.items()}


def test_the_rule_rarely_cries_wolf(working):
    """Hai cách ngang nhau thì luật nói "hơn" không quá vài phần trăm số lần; ca nhiều hơn thì thấy phần hơn thật rõ hơn."""
    few, many = rehearse(*working, sizes=(30, 100), rounds=150)
    assert few["truth"] == many["truth"] > 0.05 and max(few["wrong"], many["wrong"]) <= 0.07
    assert many["seen"] > few["seen"] and many["covered"] >= 0.88


# --- Dòng lệnh ------------------------------------------------------------------------------
@pytest.fixture()
def listed(splits, engine, tmp_path):
    engine.save(tmp_path / "engine.joblib")
    frame = splits[1].iloc[:600][list(FEATURE_NAMES)].copy()
    frame.insert(0, "Mã", [f"NV{i:04d}" for i in range(len(frame))])
    had = np.where(splits[3].iloc[:600] == 1, "Có", "Không")
    path = tmp_path / "co_tien_su.csv"
    frame.assign(**{"Tiền sử đột quỵ": had}).to_csv(path, index=False, encoding="utf-8-sig")
    frame.to_csv(tmp_path / "thieu_cot.csv", index=False, encoding="utf-8-sig")
    frame.assign(**{"Tiền sử đột quỵ": "Không"}).to_csv(tmp_path / "khong_ai.csv", index=False, encoding="utf-8-sig")
    return tmp_path, int((had == "Có").sum())


def test_validate_command_reports_the_list_it_was_given(listed, capsys):
    folder, cases = listed
    model = ["--model", str(folder / "engine.joblib")]
    assert cli.main(["validate", str(folder / "co_tien_su.csv"), *model]) == 0
    text = capsys.readouterr().out
    assert f"600 người, {cases} người từng đột quỵ" in text and f"mới có {cases} người từng đột quỵ. Cần 100" in text
    assert "AUC" in text and "Xếp theo tuổi" in text and "khoảng tin cậy 95%" in text
    assert cli.main(["validate", str(folder / "khong_ai.csv"), *model]) == 1 and "chưa đo được gì" in capsys.readouterr().out
    assert cli.main(["validate", str(folder / "thieu_cot.csv"), *model]) == 2 and "Tiền sử đột quỵ" in capsys.readouterr().err
    assert cli.main(["validate", *model]) == 2


# --- Khảo sát STEPS của người Việt ---------------------------------------------------------------
STEPS_ROWS = [
    {"sex": "Men", "age": 55, "c8": 3, "h17": 1, "h1": 1, "h2a": 1, "h7a": 2, "h12": 1, "h13a": 1, "t1": 1, "t8": None, "a1": 1, "a2": 1, "a5": 1,
     "a10a": 10, "a10b": 10, "a10c": None, "p10": 2, "p13": 1, "m8": None, "m11": 160.0, "m12": 70.0},
    {"sex": "Women", "age": 40, "c8": 5, "h17": 2, "h1": 2, "h2a": None, "h7a": None, "h12": 2, "h13a": None, "t1": 2, "t8": 2, "a1": 2, "a2": None,
     "a5": None, "p10": 2, "p13": 2, "m8": 1, "m11": 150.0, "m12": 60.0},
    {"sex": "Women", "age": 33, "c8": 1, "h17": 2, "h2a": 2, "h7a": 1, "h13a": 2, "t1": 2, "t8": 1, "a1": 1, "a2": 1, "a5": 1, "a10a": 9, "a10b": 88,
     "p10": 9, "p13": 2, "m8": 2, "m11": 666.6, "m12": 50.0},
    {"sex": "Men", "age": 60, "c8": 2, "h17": 9, "t1": 1}]


def test_the_vietnamese_survey_becomes_profiles_without_giving_the_answer_away():
    """Mã trả lời theo bảng mã công khai của STEPS 2021. Câu h17 gộp đau tim với đột quỵ, nên bệnh tim không được vào hồ sơ."""
    profiles, had, working = read_steps(pd.DataFrame(STEPS_ROWS).rename(columns=str.upper))
    assert had.tolist() == [True, False, False] and working.tolist() == [True, False, True]            # người trả lời "không biết" bị bỏ
    man, pregnant, other = profiles.to_dict("records")
    assert (man["gender"], man["hypertension"], man["diabetes"], man["high_cholesterol"], man["smoking_status"]) == ("Male", 1, "no", "yes", "smokes")
    assert man["bmi"] == pytest.approx(70 / 1.6 ** 2) and (man["heavy_drinking"], man["physical_activity"]) == ("yes", "yes")            # 20 đơn vị 10 g > 196 g
    assert np.isnan(pregnant["bmi"]) and (pregnant["high_cholesterol"], pregnant["smoking_status"], pregnant["heavy_drinking"]) == ("Unknown", "never smoked", "no")
    assert np.isnan(other["bmi"]) and (other["smoking_status"], other["heavy_drinking"], other["physical_activity"]) == ("formerly smoked", "no", "Unknown")
    assert not profiles[["heart_attack", "coronary_disease"]].to_numpy().any() and list(profiles.columns) == list(FEATURE_NAMES)
    in_words = pd.DataFrame(STEPS_ROWS).assign(h2a=["yes", None, "no", None], h17=["yes", "no", "no", "refused"])
    assert read_steps(in_words)[0]["hypertension"].tolist() == [1, 0, 0] and read_steps(in_words)[1].tolist() == [True, False, False]
    with pytest.raises(ValueError, match="h17"):
        read_steps(pd.DataFrame(STEPS_ROWS).drop(columns="h17"))


def test_validate_command_reads_the_vietnamese_survey(listed, capsys):
    folder, _ = listed
    many = pd.DataFrame([{**STEPS_ROWS[i % 3], "age": 25 + i % 40, "h17": 1 if i % 9 == 0 else 2} for i in range(300)])
    many.to_csv(folder / "vnm2021.csv", index=False)
    model = ["--model", str(folder / "engine.joblib")]
    assert cli.main(["validate", "--steps", str(folder / "vnm2021.csv"), *model]) == 0
    text = capsys.readouterr().out
    assert "=== Người đang đi làm ===" in text and "300 người, 34 người từng đau tim, đau thắt ngực hoặc đột quỵ" in text and "phép thử gần đúng" in text
    many.drop(columns="h17").to_csv(folder / "sai.csv", index=False)
    assert cli.main(["validate", "--steps", str(folder / "sai.csv"), *model]) == 2 and "h17" in capsys.readouterr().err
