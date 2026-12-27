"""Phép thử "nhìn về sau" (NHANES nối giấy chứng tử): đọc tệp có đúng không, công thức có đúng không, và câu chữ có nói quá kết quả không."""

from __future__ import annotations

import copy
import json
import math
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from stroke_advisor import config, goal, local_check, mortality, nhanes
from test_nhanes import OLD

EVIDENCE = mortality.stored()


# --- Đọc tệp ----------------------------------------------------------------------------------------
def line(seqn: int, eligible: str = "1", dead: str = "0", cause: str = "   ", interview: str = "  .") -> str:
    """Một dòng của tệp chứng tử công khai: cột 1-6 là số người, 15 đủ điều kiện nối, 16 còn hay mất, 17-19 nguyên nhân, 43-45 số tháng."""
    return f"{seqn:05d} {'':8}{eligible}{dead}{cause:>3}00{'':21}{interview:>3}{interview:>3}"


def test_the_death_file_is_read_by_its_columns_and_checked_against_the_official_size(tmp_path):
    rows = [line(1, "2", "."), line(2, cause="  .", interview="177"), line(3, dead="1", cause="005", interview=" 42"), line(4, dead="1", cause="001", interview="  0")]
    windows = "\r\n".join(rows) + "\r\n"
    for name, text in (("cdc.dat", windows), ("github.dat", windows.replace("\r\n", "\n"))):                # bản sao chỉ khác ở dấu xuống dòng
        (tmp_path / name).write_bytes(text.encode())
        people = mortality.read_deaths(tmp_path / name, len(windows))
        assert people["seqn"].tolist() == [1, 2, 3, 4] and people["eligible"].tolist() == [2, 1, 1, 1]
        assert people["cause"].fillna(0).tolist() == [0, 0, mortality.STROKE, mortality.HEART] and people["months"].fillna(-1).tolist() == [-1, 177, 42, 0]
        with pytest.raises(ValueError, match="không cùng cỡ"):
            mortality.read_deaths(tmp_path / name, len(windows) + 1)


def test_older_cycles_are_brought_to_the_same_questions():
    """1999 đến 2006 đặt tên cột khác, chưa hỏi trầm cảm, chưa tách người gốc Á. "Không vận động nổi" là không vận động."""
    names = {"KIQ022": "KIQ020", "ALQ101": "ALQ100", "OCD150": "OCQ150", "PAQ650": "PAD200", "PAQ665": "PAD320"}
    tables = {table: pd.DataFrame([{"SEQN": 1, **{names.get(key, key): value for key, value in answers.items() if key != "RIDRETH3"}}]) for table, answers in OLD.items() if table != "DPQ"}
    tables["PAQ"].loc[0, ["PAD200", "PAD320"]] = [3, 2]
    person, = nhanes.read_cycle(mortality.modern(tables)).to_dict("records")
    assert (person["kidney_disease"], person["depression"], person["physical_activity"], person["heavy_drinking"], person["seqn"]) == (0, 0, "no", "no", 1)
    assert not person["asian"] and not person["working"]
    tables["PAQ"].loc[0, "PAD320"] = 1
    assert nhanes.read_cycle(mortality.modern(tables))["physical_activity"].tolist() == ["yes"]
    assert [mortality.tables_of(cycle).get("KIQ_U") for cycle in ("1999-2000", "2013-2014")] == ["KIQ", "KIQ_U_H"]
    assert "DPQ" not in mortality.tables_of("2003-2004") and mortality.tables_of("2005-2006")["DPQ"] == "DPQ_D" and len(mortality.names()) == 101


# --- Công thức ---------------------------------------------------------------------------------------
def test_the_ratio_is_the_textbook_mantel_haenszel_ratio():
    # Nhóm 0: nửa trên 2 ca trong 10 năm, nửa dưới 1 ca trong 10 năm. Nhóm 1: 3 ca trong 20 năm và 1 ca trong 5 năm.
    group, high = np.array([0, 0, 0, 1, 1, 1, 1]), np.array([True, True, False, True, True, True, False])
    died, years = np.array([True, True, True, True, True, True, True]), np.array([4.0, 6, 10, 5, 5, 10, 5])
    ratio, above, below = mortality.rate_ratio(group, high, died, years, np.ones(7))
    assert ratio == pytest.approx((2 * 10 / 20 + 3 * 5 / 25) / (1 * 10 / 20 + 1 * 20 / 25)) and above / below == pytest.approx(ratio)
    assert mortality.rate_ratio(group, high, died, years, np.full(7, 3.0))[0] == pytest.approx(ratio)       # cùng một trọng số thì không đổi gì


def people_at_random(size: int = 60_000, seed: int = 1) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Người giả lập: nguy cơ tăng theo tuổi, và cao hơn hẳn ở người có ``ill``."""
    rng = np.random.default_rng(seed)
    age, ill = rng.integers(40, 80, size).astype(float), rng.random(size) < 0.5
    hazard = 0.0004 * np.exp(0.09 * (age - 40)) * np.where(ill, 2.0, 1.0)
    until = rng.exponential(1 / hazard)
    people = pd.DataFrame({"cycle": np.where(rng.random(size) < 0.5, "A", "B"), "gender": np.where(rng.random(size) < 0.5, "Male", "Female"), "age": age,
                           "years": np.minimum(until, 15), "died": until < 15})
    return people, ill, rng.random(size)


def test_age_alone_can_never_look_like_foresight():
    """Con số chỉ phụ thuộc tuổi, giới và đợt thì trong một nhóm mọi người bằng nhau: không ai ở nửa trên, không có gì để khoe."""
    people, ill, noise = people_at_random()
    high, group = mortality.upper_half(people, people["age"].to_numpy() / 100)
    assert not high.any() and group.max() + 1 == 2 * 2 * 40
    died, years, ones = people["died"].to_numpy(), people["years"].to_numpy(), np.ones(len(people))
    by_luck, _ = mortality.upper_half(people, noise)                                                         # con số ngẫu nhiên thì tỉ số quanh 1
    assert mortality.rate_ratio(group, by_luck, died, years, ones)[0] == pytest.approx(1, abs=0.06)
    # Hai cách tính không chung công thức phải ra cùng một số.
    seen, _ = mortality.upper_half(people, ill + noise * 0.01)
    ratio, (value, low, high_) = mortality.rate_ratio(group, seen, died, years, ones)[0], mortality.cox(group, seen.astype(float), died, years)
    assert value == pytest.approx(ratio, abs=0.02) and 1.5 < low < ratio < high_ < 2.5


def test_twice_the_deaths_at_the_same_age_reads_as_twice():
    """Dựng sẵn, không ngẫu nhiên: tuổi nào nửa trên cũng có gấp đôi số ca trong cùng số năm. Tuổi già nhiều ca hơn hẳn cũng không làm lệch tỉ số."""
    rows = [{"cycle": "A", "gender": "Male", "age": float(age), "years": 10.0, "risk": 0.1 * ill + age / 1000, "died": number < deaths * (2 if ill else 1)}
            for age, deaths in ((40, 1), (60, 5), (79, 20)) for ill in (0, 1) for number in range(50)]
    people = pd.DataFrame(rows)
    high, group = mortality.upper_half(people, people["risk"].to_numpy())
    ratio, above, below = mortality.rate_ratio(group, high, people["died"].to_numpy(), people["years"].to_numpy(), np.ones(len(people)))
    assert high.sum() == 150 and ratio == pytest.approx(2) and above == pytest.approx(2 * below)


def test_the_framingham_score_is_the_published_formula():
    base = {"gender": "Male", "age": 55, "bmi": 27.0, "treated": False, "systolic": 140.0, "smoking_status": "smokes", "diabetes": "no"}
    changes = [{}, {"systolic": 160.0}, {"treated": True}, {"diabetes": "yes"}, {"age": 65}, {"smoking_status": "never smoked"}, {"gender": "Female"}, {"systolic": np.nan}]
    plain, pressed, treated, sweet, older, clean, woman, unknown = mortality.framingham(pd.DataFrame([{**base, **change} for change in changes]))
    score = 3.11296 * math.log(55) + 0.79277 * math.log(27) + 1.85508 * math.log(140) + 0.70953
    assert plain == pytest.approx(1 - 0.88431 ** math.exp(score - 23.9388)) and clean < plain < min(pressed, treated, sweet, older)
    assert 0 < woman < plain < 1 and np.isnan(unknown)


# --- Con số đã công bố ----------------------------------------------------------------------------------
def goal_evidence():
    return json.loads(config.GOAL_EVIDENCE_PATH.read_text(encoding="utf-8"))


def test_what_is_published_is_what_was_measured():
    readme, training = goal.README_PATH.read_text(encoding="utf-8"), goal.TRAINING_PATH.read_text(encoding="utf-8")
    assert mortality.readme_section(EVIDENCE) in readme and all(part(EVIDENCE) in training for part in (mortality.table_markdown, mortality.reading_markdown, mortality.clinic_markdown))
    assert mortality.english(EVIDENCE["model"]) in goal.ENGLISH_PATH.read_text(encoding="utf-8")
    assert {key: EVIDENCE["model"][key] for key in ("key", "trained_on")} == {key: goal_evidence()["model"][key] for key in ("key", "trained_on")}
    for key, group in EVIDENCE["groups"].items():
        assert sum(size for size, _ in group["per_cycle"]) == group["people"] and sum(cases for _, cases in group["per_cycle"]) == group["outcomes"]["stroke"]["cases"]
        for item in group["outcomes"].values():
            _, low, high = item["gain"][goal.AGE_ONLY]
            expected = local_check.FEW if item["cases"] < local_check.ENOUGH else local_check.AHEAD if low > 0 else local_check.BEHIND if high < 0 else local_check.UNCLEAR
            assert item["verdict"] == expected, key
            assert (item["found"][goal.MODEL] - item["found"][goal.AGE_ONLY]) / item["cases"] == pytest.approx(item["gain"][goal.AGE_ONLY][0], abs=1e-5)
            assert item["halves"]["plain"]["rates"][0] / item["halves"]["plain"]["rates"][1] == pytest.approx(item["halves"]["plain"]["ratio"][0], abs=1e-2)


def test_the_words_never_say_more_than_the_numbers():
    """Chỗ nào kém thì nói là kém. Khoảng tin cậy chạm 1 thì không được viết là nhìn trước được."""
    everyone = EVIDENCE["groups"][mortality.EVERYONE]["outcomes"]["stroke"]
    assert everyone["verdict"] == local_check.BEHIND and "mọi lứa tuổi thì kém cả hai" in mortality.readme_section(EVIDENCE) and "still finds more of them" in mortality.english(EVIDENCE["model"])
    unsure = copy.deepcopy(EVIDENCE)
    unsure["groups"][mortality.EVERYONE]["outcomes"]["stroke"]["halves"]["plain"]["ratio"] = [1.2, 0.95, 1.5]
    assert not mortality.foresees(unsure) and "Chưa thấy" in mortality.readme_section(unsure).splitlines()[0] and "Chưa thấy nhìn trước được" in mortality.reading_markdown(unsure)
    future = next(item for item in goal.criteria(goal_evidence()) if item.key == "future")
    assert future.verdict == goal.OPEN and future.glance == "chưa theo dõi" and "cùng tuổi" in future.result       # vẫn chưa đo việc mời khám có làm bớt đột quỵ không
    assert mortality.told({**EVIDENCE["model"], "trained_on": "2030-01-01"}) == mortality.english({**EVIDENCE["model"], "trained_on": "2030-01-01"}) == ""


def test_the_picture_draws_each_bar_as_long_as_its_number(tmp_path):
    figure = mortality.draw(EVIDENCE, tmp_path / "hinh.svg").read_text(encoding="utf-8")
    assert figure == (config.FIGURES_DIR / mortality.FIGURE).read_text(encoding="utf-8") and mortality.FIGURE in mortality.readme_section(EVIDENCE)
    bars = [(float(start), float(end)) for start, end in re.findall(r'<path d="M([\d.]+) \d+H([\d.]+)V', figure)]
    numbers = [float(number.replace(",", ".")) for number in re.findall(r'font-size="33"[^>]*>([\d,]+)<', figure)]
    assert len(bars) == len(numbers) == 8
    assert all(abs((end - start) / (20 if at < 2 else 3.1) - number) <= 0.51 for at, ((start, end), number) in enumerate(zip(bars, numbers)))


@pytest.mark.skipif(not os.environ.get("CI") or sys.platform != "linux" or sys.version_info[:2] != (3, 12), reason="tải 15 MB và tính lại: chỉ chạy một lần, trên GitHub")
def test_the_follow_up_can_be_worked_out_again():
    done = subprocess.run([sys.executable, str(config.PROJECT_ROOT / "scripts" / "13_mortality.py"), "--check"], capture_output=True, text=True, encoding="utf-8", timeout=1200)
    if "URLError" in done.stderr or "HTTPError" in done.stderr:
        pytest.skip("không tải được bảng NHANES hoặc tệp chứng tử")
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
