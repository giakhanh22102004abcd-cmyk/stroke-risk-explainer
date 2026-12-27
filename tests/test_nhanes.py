"""Thử mô hình trên khảo sát thứ hai (NHANES): đổi mã trả lời thành hồ sơ có đúng không, và con số đã công bố có khớp bằng chứng không."""

from __future__ import annotations

import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from stroke_advisor import config, goal, local_check, nhanes
from stroke_advisor.schema import FEATURE_NAMES, coerce_frame

# Một người khoẻ, trả lời đủ câu. Mỗi dòng thử chỉ sửa câu cần thử.
OLD = {"DEMO": {"RIDAGEYR": 50, "RIAGENDR": 1, "RIDRETH3": 3, "RIDEXPRG": np.nan, "SDMVSTRA": 100, "SDMVPSU": 1, "WTINT2YR": 1000.0},
       "MCQ": {name: 2 for name in ("MCQ160C", "MCQ160D", "MCQ160E", "MCQ160F", "MCQ160G", "MCQ160K", "MCQ160O")},
       "BPQ": {"BPQ020": 2, "BPQ080": 2}, "DIQ": {"DIQ010": 2}, "SMQ": {"SMQ020": 2, "SMQ040": np.nan}, "KIQ_U": {"KIQ022": 2},
       "DPQ": {f"DPQ0{item}0": 0 for item in range(1, 10)}, "PAQ": {"PAQ650": 2, "PAQ665": 2},
       "ALQ": {"ALQ101": 1, "ALQ110": np.nan, "ALQ120Q": 1, "ALQ120U": 1, "ALQ130": 1}, "BMX": {"BMXBMI": 24.0}, "OCQ": {"OCD150": 4}}
NEW = {**OLD, "DEMO": {**{k: v for k, v in OLD["DEMO"].items() if k != "WTINT2YR"}, "WTINTPRP": 1000.0},
       "MCQ": {**{k: v for k, v in OLD["MCQ"].items() if k not in ("MCQ160G", "MCQ160K", "MCQ160O")}, "MCQ160P": 2},
       "ALQ": {"ALQ111": 1, "ALQ121": 5, "ALQ130": 1}}


def ask(*answers: dict[str, float], base=OLD) -> pd.DataFrame:
    """Mỗi ``answers`` là một người; trả về hồ sơ sau khi đổi mã."""
    tables = {name: pd.DataFrame([{"SEQN": number, **{key: answer.get(key, value) for key, value in default.items()}}
                                  for number, answer in enumerate(answers, start=1)]) for name, default in base.items()}
    return nhanes.read_cycle(tables)


def test_answers_become_the_profile_the_model_knows():
    healthy, ill = ask({}, {"RIAGENDR": 2, "RIDAGEYR": 71, "RIDRETH3": 6, "BPQ020": 1, "BPQ080": 1, "DIQ010": 1, "MCQ160E": 1, "MCQ160D": 1, "KIQ022": 1,
                                "MCQ160K": 1, "MCQ160F": 1, "SMQ020": 1, "SMQ040": 3, "PAQ665": 1, "OCD150": 1, "DPQ010": 3, "DPQ020": 3, "DPQ030": 3, "DPQ040": 1}).to_dict("records")
    assert healthy["gender"] == "Male" and healthy["age"] == 50 and healthy["bmi"] == 24
    assert all(healthy[name] == 0 for name in ("hypertension", "heart_attack", "coronary_disease", "kidney_disease", "copd", "depression", "stroke"))
    assert (healthy["high_cholesterol"], healthy["diabetes"], healthy["smoking_status"], healthy["physical_activity"]) == ("no", "no", "never smoked", "no")
    assert not healthy["working"] and not healthy["asian"]
    assert ill["gender"] == "Female" and all(ill[name] == 1 for name in ("hypertension", "heart_attack", "coronary_disease", "kidney_disease", "copd", "depression", "stroke"))
    assert (ill["high_cholesterol"], ill["diabetes"], ill["smoking_status"], ill["physical_activity"]) == ("yes", "yes", "formerly smoked", "yes")
    assert ill["working"] and ill["asian"]
    profile = pd.DataFrame([healthy, ill]).assign(**{name: np.nan for name in ("pm25", "ozone", "no2", "unhealthy_days", "temperature")})
    assert list(coerce_frame(profile[list(FEATURE_NAMES)]).columns) == list(FEATURE_NAMES)                # đủ 19 thông tin, đúng lược đồ


def test_refusing_or_not_knowing_is_never_read_as_an_answer():
    """7 và 9 là "từ chối" và "không biết". Câu bắt buộc mà không có câu trả lời thì không tính người đó; câu khác thì ghi là không rõ."""
    assert len(ask({"MCQ160F": 9}, {"BPQ020": 7}, {"DIQ010": 9}, {"KIQ022": np.nan}, {"RIDAGEYR": 19})) == 0
    unsure, = ask({"BPQ080": 9, "SMQ020": 1, "SMQ040": 9, "PAQ650": 9, "ALQ130": 777, "DPQ010": 9}).to_dict("records")
    assert (unsure["high_cholesterol"], unsure["smoking_status"], unsure["physical_activity"], unsure["heavy_drinking"]) == ("Unknown",) * 4
    # Bệnh phổi hỏi bằng nhiều câu: một câu "có" là có, nhưng "không biết" ở một câu thì không được coi là "không".
    assert len(ask({"MCQ160G": 9})) == 0 and ask({"MCQ160G": 9, "MCQ160O": 1})["copd"].tolist() == [1]


def test_heavy_drinking_is_counted_the_way_the_training_survey_does():
    """Nam trên 14 ly, nữ trên 7 ly mỗi tuần. NHANES hỏi số ngày uống và số ly mỗi ngày, đổi cách hỏi từ năm 2017."""
    old = [({"ALQ120Q": 5, "ALQ130": 3}, "yes"), ({"ALQ120Q": 7, "ALQ130": 2}, "no"), ({"ALQ120Q": 7, "ALQ130": 2, "RIAGENDR": 2}, "yes"),
           ({"ALQ120Q": 20, "ALQ120U": 2, "ALQ130": 4}, "yes"), ({"ALQ120Q": 0, "ALQ120U": np.nan, "ALQ130": np.nan}, "no"),
           ({"ALQ101": 2, "ALQ110": 2, "ALQ120Q": np.nan, "ALQ120U": np.nan, "ALQ130": np.nan}, "no"), ({"ALQ120Q": 777}, "Unknown")]
    assert ask(*(answer for answer, _ in old))["heavy_drinking"].tolist() == [told for _, told in old]
    new = [({"ALQ121": 1, "ALQ130": 3}, "yes"), ({"ALQ121": 5, "ALQ130": 6}, "no"), ({"ALQ121": 0, "ALQ130": np.nan}, "no"),
           ({"ALQ111": 2, "ALQ121": np.nan, "ALQ130": np.nan}, "no"), ({"ALQ121": 99}, "Unknown")]
    assert ask(*(answer for answer, _ in new), base=NEW)["heavy_drinking"].tolist() == [told for _, told in new]


def test_a_pregnant_woman_keeps_her_record_but_not_her_bmi():
    people = ask({"RIAGENDR": 2, "RIDEXPRG": 1, "RIDAGEYR": 30}, {"RIAGENDR": 2, "RIDEXPRG": 2, "RIDAGEYR": 30})
    assert np.isnan(people["bmi"][0]) and people["bmi"][1] == 24


def test_equal_weights_give_the_plain_auc():
    rng = np.random.default_rng(3)
    had, score = rng.random(400) < 0.2, rng.random(400)
    assert nhanes._weighted_auc(had, score, np.ones(400)) == pytest.approx(local_check.auc([(had, score)])[0])
    assert nhanes._weighted_auc(had, had.astype(float), rng.random(400) + 0.1) == pytest.approx(1.0)


def test_a_changed_table_is_refused(tmp_path):
    for name in nhanes.names():
        (tmp_path / f"{name}.csv.xz").write_bytes(b"khong phai bang goc")
    with pytest.raises(ValueError, match="không đúng bản đã dùng"):
        nhanes.fetch(tmp_path)


# --- Con số đã công bố ------------------------------------------------------------------------------
EVIDENCE = nhanes.stored()


def test_what_is_published_is_what_was_measured():
    """Mục của README, bảng của tài liệu và hình đều đọc từ bằng chứng; kết luận theo đúng luật đã chốt trước."""
    text = nhanes.readme_section(EVIDENCE)
    for key in (nhanes.EMPLOYED, nhanes.BOTH_EMPLOYED):
        found, cases = EVIDENCE["groups"][key]["invite"]["0.1"]["found"], EVIDENCE["groups"][key]["cases"]
        assert f"phần mềm {round(found[goal.MODEL] / cases * 100)}, " in text and f"xếp theo tuổi {round(found[goal.AGE_ONLY] / cases * 100)}" in text
    assert text in goal.README_PATH.read_text(encoding="utf-8") and nhanes.table_markdown(EVIDENCE) in goal.TRAINING_PATH.read_text(encoding="utf-8")
    assert nhanes.FIGURE in text and (config.FIGURES_DIR / nhanes.FIGURE).is_file()
    for key, group in EVIDENCE["groups"].items():
        item = group["invite"][f"{local_check.SHARE:g}"]
        assert sum(cases for _, cases in group["per_cycle"]) == group["cases"] and sum(size for size, _ in group["per_cycle"]) == group["people"]
        assert (item["verdict"] == local_check.FEW) == (0 < group["cases"] < local_check.ENOUGH), key
        assert (item["verdict"] == local_check.AHEAD) == (group["cases"] >= local_check.ENOUGH and item["gain_age"][1] > 0), key
        assert item["found"][goal.MODEL] / group["cases"] - item["found"][goal.AGE_ONLY] / group["cases"] == pytest.approx(item["gain_age"][0], abs=1e-5)


def test_the_picture_draws_each_bar_as_long_as_its_number(tmp_path):
    figure = nhanes.draw(EVIDENCE, goal_evidence(), tmp_path / "hinh.svg").read_text(encoding="utf-8")
    assert figure == (config.FIGURES_DIR / nhanes.FIGURE).read_text(encoding="utf-8")
    bars = [(float(start), float(end)) for start, end in re.findall(r'<path d="M([\d.]+) \d+H([\d.]+)V', figure)]
    numbers = [int(number) for number in re.findall(r'font-size="33"[^>]*>(\d+)<', figure)]
    assert len(bars) == len(numbers) == 9 and all(abs((end - start) / 3.1 - number) <= 0.51 for (start, end), number in zip(bars, numbers))
    assert numbers[3:6] == [nhanes._of_hundred(EVIDENCE, nhanes.EMPLOYED, key) for key in goal.RANKING_LABELS]


def test_the_section_does_not_claim_more_than_it_found():
    """Nhóm nào kết quả chưa rõ thì câu chữ phải nói chưa rõ, và người gốc Á ở Hoa Kỳ không bao giờ được tính là người Việt Nam."""
    group = EVIDENCE["groups"][nhanes.BOTH_EMPLOYED]
    unclear = {**group, "invite": {**group["invite"], "0.1": {**group["invite"]["0.1"], "verdict": local_check.UNCLEAR}}}
    worse = {**EVIDENCE, "groups": {**EVIDENCE["groups"], nhanes.BOTH_EMPLOYED: unclear}}
    assert "chưa rõ" in nhanes.readme_section(worse).splitlines()[0] and "vẫn hơn" in nhanes.readme_section(EVIDENCE).splitlines()[0]
    vietnam = next(item for item in goal.criteria(goal_evidence()) if item.key == "vietnam")
    assert vietnam.verdict == goal.OPEN and vietnam.glance == "chưa có dữ liệu" and "người gốc Á" in vietnam.result
    assert nhanes.nearest(goal_evidence()["model"]) and nhanes.nearest({**goal_evidence()["model"], "trained_on": "2030-01-01"}) == {}      # mô hình khác thì không mượn kết quả này


def goal_evidence():
    import json

    return json.loads(config.GOAL_EVIDENCE_PATH.read_text(encoding="utf-8"))


def test_the_evidence_was_measured_on_this_model():
    assert {key: EVIDENCE["model"][key] for key in ("key", "trained_on")} == {key: goal_evidence()["model"][key] for key in ("key", "trained_on")}


@pytest.mark.skipif(not os.environ.get("CI") or sys.platform != "linux" or sys.version_info[:2] != (3, 12), reason="tải 4 MB và tính lại hai phút: chỉ chạy một lần, trên GitHub")
def test_the_second_survey_can_be_worked_out_again():
    done = subprocess.run([sys.executable, str(config.PROJECT_ROOT / "scripts" / "11_nhanes.py"), "--check"], capture_output=True, text=True, encoding="utf-8", timeout=1200)
    if "URLError" in done.stderr or "HTTPError" in done.stderr:
        pytest.skip("không tải được bảng NHANES")
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
