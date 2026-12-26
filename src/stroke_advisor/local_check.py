"""Phần mềm tự chấm mình trên danh sách của chính nơi dùng nó.

Mô hình học từ người Hoa Kỳ. Có đúng với người ở đây không thì chỉ danh sách ở đây trả lời được. Danh sách nào ghi ai
từng đột quỵ (cột "Tiền sử đột quỵ") thì phần mềm làm như không biết điều đó: xếp cả danh sách theo con số, lấy phần đầu
danh sách, rồi đếm xem gặp được mấy người trong số họ, so với xếp theo tuổi và đếm yếu tố nguy cơ ở cùng số suất.

Luật kết luận được chốt ngày 27/12/2026, trước khi có một ca nào ở Việt Nam, để không ai chọn luật theo kết quả:

* mời :data:`SHARE` (10%) mỗi danh sách;
* từ :data:`ENOUGH` (100) người từng đột quỵ mới kết luận;
* "hơn xếp theo tuổi" khi cận dưới của khoảng tin cậy 95% lớn hơn 0, so cặp trên chính những người đó.

:func:`rehearse` thử luật này trên danh sách giả lập rút từ người đang đi làm trong khảo sát 2025: luật có thấy được phần
hơn khi phần hơn là thật, và có báo nhầm khi hai cách ngang nhau không.

    stroke-advisor validate danh_sach.xlsx      # chấm trên một hay nhiều tệp
    stroke-advisor validate --steps vnm2021.csv # chấm trên khảo sát STEPS của người Việt (tự tải ở trang của WHO)
    stroke-advisor validate --rehearse          # thử chính cái luật
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

import numpy as np
import pandas as pd

from . import config
from .formatting import pct, so, vi_number
from .goal import AGE_ONLY, MODEL, RANKING_LABELS, RISK_COUNT, invited_count, simple_scores
from .schema import ENVIRONMENT_FEATURES, FEATURE_NAMES, coerce_frame

SHARE, ENOUGH, SETTLED_ON = 0.10, 100, "27/12/2026"
SHARES = (0.05, 0.10, 0.20, 0.30)          # các mức in ra cho người kiểm tra; kết luận chỉ đọc mức SHARE
SAME_PEOPLE = 0.5                          # hai danh sách chung từ nửa số mã trở lên là cùng một nhóm người
Z95 = 1.959964

NONE, FEW, AHEAD, UNCLEAR, BEHIND = "none", "few", "ahead", "unclear", "behind"


# --- Một danh sách ------------------------------------------------------------------
def rankings(profiles: pd.DataFrame, risk: Any) -> dict[str, np.ndarray]:
    """Điểm của ba cách xếp cho từng người. Người bằng điểm nhau được xếp ngẫu nhiên (hạt giống cố định), không theo thứ tự
    trong tệp: tệp do chính ứng dụng xuất ra đã đặt người từng đột quỵ lên đầu."""
    simple = simple_scores(profiles)
    jitter = np.random.default_rng(config.RANDOM_STATE + 1).random(len(profiles)) * 1e-6
    return {MODEL: np.asarray(risk, dtype=float) + jitter, RISK_COUNT: simple[RISK_COUNT], AGE_ONLY: simple[AGE_ONLY]}


@dataclass(frozen=True)
class Outcome:
    """Kết quả trên một hay nhiều danh sách. ``met[cách xếp]``: từng người từng đột quỵ có nằm trong phần được mời không."""

    people: int
    met: Mapping[str, np.ndarray]
    lists: int = 1
    share: float = SHARE

    @property
    def cases(self) -> int:
        return len(self.met[MODEL])

    def found(self, ranking: str = MODEL) -> int:
        return int(self.met[ranking].sum())

    def gain(self, other: str = AGE_ONLY) -> tuple[float, float, float]:
        return matched_gain(self.met[MODEL], self.met[other])

    @property
    def verdict(self) -> str:
        """Kết luận theo luật đã chốt ở đầu mô-đun."""
        if not self.cases:
            return NONE
        if self.cases < ENOUGH:
            return FEW
        _, low, high = self.gain()
        return AHEAD if low > 0 else BEHIND if high < 0 else UNCLEAR


def measure(had_stroke: Any, scores: Mapping[str, np.ndarray], share: float = SHARE) -> Outcome:
    """Mời ``share`` của một danh sách theo từng cách xếp thì mỗi người từng đột quỵ có được mời không."""
    cases = np.asarray(had_stroke).astype(bool)
    invited = invited_count(share, len(cases)) if len(cases) else 0
    met = {}
    for ranking, score in scores.items():
        chosen = np.zeros(len(cases), dtype=bool)
        chosen[np.argsort(-np.asarray(score, dtype=float), kind="stable")[:invited]] = True
        met[ranking] = chosen[cases]
    return Outcome(len(cases), met, share=share)


def pool(outcomes: Sequence[Outcome]) -> Outcome:
    """Gộp nhiều danh sách. Mỗi danh sách vẫn được xếp hạng và mời riêng, như ngoài đời."""
    if not outcomes:
        return Outcome(0, {ranking: np.zeros(0, dtype=bool) for ranking in RANKING_LABELS}, 0)
    return Outcome(sum(item.people for item in outcomes), {ranking: np.concatenate([item.met[ranking] for item in outcomes])
                                                           for ranking in outcomes[0].met}, len(outcomes), outcomes[0].share)


def seen_before(codes: set[str], counted: Iterable[set[str]]) -> bool:
    """Danh sách này có phải cùng nhóm người với một danh sách đã đếm không (khám lại năm sau): đếm hai lần là sai."""
    return any(codes and other and len(codes & other) >= SAME_PEOPLE * min(len(codes), len(other)) for other in counted)


# --- Thống kê -----------------------------------------------------------------------
def matched_gain(ours: Any, theirs: Any) -> tuple[float, float, float]:
    """Cách thứ nhất gặp hơn bao nhiêu phần số ca, kèm khoảng tin cậy 95% cho hai tỉ lệ so cặp (Agresti và Min 2005)."""
    ours, theirs = np.asarray(ours, dtype=bool), np.asarray(theirs, dtype=bool)
    if not len(ours):
        return 0.0, -1.0, 1.0
    ahead, behind, padded = int((ours & ~theirs).sum()), int((theirs & ~ours).sum()), len(ours) + 2
    middle = (ahead - behind) / padded
    spread = Z95 * math.sqrt(ahead + behind + 1 - (ahead - behind) ** 2 / padded) / padded
    return (ahead - behind) / len(ours), max(-1.0, middle - spread), min(1.0, middle + spread)


def auc(groups: Sequence[tuple[Any, Any]]) -> tuple[float, float, float] | None:
    """AUC trong từng danh sách rồi gộp theo số cặp, kèm khoảng tin cậy 95% (DeLong 1988). ``groups``: (có ca, điểm)."""
    parts = []
    for had_stroke, score in groups:
        cases, score = np.asarray(had_stroke).astype(bool), np.asarray(score, dtype=float)
        ours, others = np.sort(score[cases]), np.sort(score[~cases])
        if not len(ours) or not len(others):
            continue
        below = (np.searchsorted(others, ours, "left") + np.searchsorted(others, ours, "right")) / 2 / len(others)
        above = 1 - (np.searchsorted(ours, others, "left") + np.searchsorted(ours, others, "right")) / 2 / len(ours)
        variance = sum(float(np.var(part, ddof=1)) / len(part) for part in (below, above) if len(part) > 1)
        parts.append((len(ours) * len(others), float(below.mean()), variance))
    if not parts:
        return None
    weights = np.array([part[0] for part in parts], dtype=float) / sum(part[0] for part in parts)
    value = float(weights @ [part[1] for part in parts])
    spread = Z95 * math.sqrt(float(weights ** 2 @ [part[2] for part in parts]))
    return value, max(0.0, value - spread), min(1.0, value + spread)


# --- Câu chữ: một nơi viết, ứng dụng và dòng lệnh cùng đọc ------------------------------
def headline(outcome: Outcome) -> str:
    """Câu chốt cho nơi đang dùng phần mềm."""
    return {
        NONE: "Ở đây chưa đo được: chưa danh sách nào ghi ai từng đột quỵ.",
        FEW: f"Ở đây mới có {so(outcome.cases)} người từng đột quỵ. Cần {ENOUGH} để kết luận.",
        AHEAD: "Ở đây phần mềm hơn xếp theo tuổi.",
        UNCLEAR: "Ở đây chưa thấy phần mềm hơn xếp theo tuổi.",
        BEHIND: "Ở đây phần mềm kém xếp theo tuổi. Hãy xếp theo tuổi.",
    }[outcome.verdict]


def glance(outcome: Outcome) -> str:
    """Vài chữ cho ô "Đúng với người Việt Nam" trong bảng tiêu chí (rỗng: giữ nguyên "chưa có dữ liệu")."""
    return {NONE: "", FEW: f"ở đây có {outcome.cases} trên {ENOUGH} ca cần đủ", AHEAD: "ở đây hơn xếp theo tuổi",
            UNCLEAR: "ở đây chưa hơn xếp theo tuổi", BEHIND: "ở đây kém xếp theo tuổi"}[outcome.verdict]


def gain_text(outcome: Outcome, other: str = AGE_ONLY) -> str:
    gain, low, high = (value * 100 for value in outcome.gain(other))
    return (f"{'hơn' if gain >= 0 else 'kém'} {RANKING_LABELS[other].lower()} {vi_number(abs(gain), 1)} điểm phần trăm "
            f"(khoảng tin cậy 95%: {vi_number(low, 1)} đến {vi_number(high, 1)})")


def note(outcome: Outcome) -> str:
    """Câu nhỏ dưới hình: đã đủ người để tin con số chưa."""
    if outcome.verdict in (NONE, FEW):
        return f"{so(outcome.cases)} người là quá ít để kết luận, cần {ENOUGH}."
    text = gain_text(outcome)
    return f"{text[0].upper()}{text[1:]}."


def bars(outcome: Outcome) -> list[dict[str, Any]]:
    """Ba thanh: mỗi cách xếp gặp được mấy người từng đột quỵ."""
    return [{"key": key, "label": label, "share": outcome.found(key) / outcome.cases, "text": str(outcome.found(key))}
            for key, label in RANKING_LABELS.items()] if outcome.cases else []


# --- Khảo sát STEPS của người Việt ------------------------------------------------------
STEPS_PAGE = "https://extranet.who.int/ncdsmicrodata/index.php/catalog/948"
STEPS_CASES = "từng đau tim, đau thắt ngực hoặc đột quỵ"        # câu h17 gộp cả ba, không tách riêng đột quỵ được
STEPS_WORKING = (1, 2, 3)                                       # c8: làm cho nhà nước, làm cho tư nhân, tự làm
# BRFSS gọi là uống nhiều khi nam trên 14, nữ trên 7 ly mỗi tuần, mỗi ly 14 g cồn; một đơn vị của STEPS là 10 g.
_HEAVY_GRAMS, _STEPS_DRINK = {"Male": 14 * 14, "Female": 7 * 14}, 10


def read_steps(survey: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Đổi tệp STEPS (tên biến theo bảng mã công khai của WHO) thành hồ sơ của mô hình: (hồ sơ, có biến cố, đang đi làm).

    Bỏ người thiếu tuổi, giới tính hoặc câu h17. Nhồi máu cơ tim và bệnh mạch vành để là "không": h17 gộp chúng với đột quỵ, nên
    dùng chúng làm đầu vào là cho mô hình biết trước đáp án. Bệnh thận, phổi tắc nghẽn, trầm cảm và không khí thì khảo sát không hỏi.
    """
    survey = survey.rename(columns=lambda name: str(name).strip().lower())
    missing = [name for name in ("age", "sex", "h17") if name not in survey]
    if missing:
        raise ValueError(f"Tệp này không giống tệp STEPS: thiếu biến {', '.join(missing)}.")

    def number(name: str) -> pd.Series:
        return pd.to_numeric(survey[name], errors="coerce") if name in survey else pd.Series(np.nan, index=survey.index)

    def said(name: str, answer: int, word: str) -> pd.Series:
        text = survey[name].astype(str).str.strip().str.lower() if name in survey else pd.Series("", index=survey.index)
        return (number(name) == answer) | (text == word)

    yes, no = (lambda name: said(name, 1, "yes")), (lambda name: said(name, 2, "no"))
    gender = pd.Series(np.where(said("sex", 1, "men"), "Male", np.where(said("sex", 2, "women"), "Female", "")), index=survey.index)
    height, weight = number("m11").where(lambda cm: cm.between(100, 230)), number("m12").where(lambda kg: kg.between(25, 250))
    days = pd.concat([number(f"a10{day}").where(lambda drinks: drinks < 77) for day in "abcdefg"], axis=1).sum(axis=1)
    heavy = days * _STEPS_DRINK > gender.map(_HEAVY_GRAMS).astype(float)

    def pick(*rules: tuple[pd.Series, str], other: str = "Unknown") -> np.ndarray:
        return np.select([test for test, _ in rules], [value for _, value in rules], default=other)

    profiles = pd.DataFrame({name: 0 for name in FEATURE_NAMES}, index=survey.index).astype(object)
    profiles[list(ENVIRONMENT_FEATURES)] = np.nan
    profiles = profiles.assign(
        age=number("age"), gender=gender, bmi=(weight / (height / 100) ** 2).mask(yes("m8")),          # đang mang thai thì không tính BMI
        hypertension=yes("h2a").astype(int), diabetes=pick((yes("h7a"), "yes"), other="no"),
        high_cholesterol=pick((yes("h13a"), "yes"), (no("h13a"), "no")),
        smoking_status=pick((yes("t1"), "smokes"), (yes("t8"), "formerly smoked"), (no("t1") & no("t8"), "never smoked")),
        heavy_drinking=pick((heavy, "yes"), (yes("a5") | no("a5") | no("a2") | no("a1"), "no")),
        physical_activity=pick((yes("p10") | yes("p13"), "yes"), (no("p10") & no("p13"), "no")))
    keep = (profiles["age"] >= 18) & (gender != "") & (yes("h17") | no("h17"))
    working = number("c8").isin(STEPS_WORKING)
    return coerce_frame(profiles[keep]).reset_index(drop=True), yes("h17")[keep].to_numpy(), working[keep].to_numpy()


# --- Thử chính cái luật ----------------------------------------------------------------
def rehearse(had_stroke: Any, scores: Mapping[str, np.ndarray], sizes: Sequence[int] = (30, 50, ENOUGH, 200), rounds: int = 1_000,
             people: int = 1_000, seed: int = 20261227) -> list[dict[str, Any]]:
    """Rút danh sách giả lập ``people`` người cho tới khi đủ số ca, áp luật, lặp lại ``rounds`` lần.

    ``seen``: phần số lần luật thấy phần mềm hơn, khi phần hơn đúng như trong khảo sát. ``wrong``: phần số lần luật vẫn nói
    "hơn" khi hai cách thật ra ngang nhau (tráo ngẫu nhiên hai cách ở từng người). ``covered``: phần số lần khoảng tin cậy
    chứa đúng phần hơn thật.
    """
    cases, rng = np.asarray(had_stroke).astype(bool), np.random.default_rng(seed)
    whole = measure(cases, scores)
    truth = (whole.found(MODEL) - whole.found(AGE_ONLY)) / whole.cases
    keys, rows = (MODEL, AGE_ONLY), []
    for size in sizes:
        seen = wrong = covered = 0
        for _ in range(rounds):
            drawn, have = [], 0
            while have < size:
                index = rng.integers(0, len(cases), people)
                part = measure(cases[index], {key: np.asarray(scores[key])[index] + rng.random(people) * 1e-9 for key in keys})
                drawn.append(part)
                have += part.cases
            ours, theirs = (np.concatenate([part.met[key] for part in drawn]) for key in keys)
            _, low, high = matched_gain(ours, theirs)
            seen, covered = seen + (low > 0), covered + (low <= truth <= high)
            swap = rng.random(len(ours)) < 0.5
            wrong += matched_gain(np.where(swap, theirs, ours), np.where(swap, ours, theirs))[1] > 0
        rows.append({"cases": size, "seen": seen / rounds, "wrong": wrong / rounds, "covered": covered / rounds, "truth": truth})
    return rows


def rehearsal_lines(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    return [f"{row['cases']:>4} ca: thấy phần hơn {pct(row['seen'], 0):>4} số lần, báo nhầm {pct(row['wrong'], 1):>5}, "
            f"khoảng tin cậy chứa số thật {pct(row['covered'], 0):>4}" for row in rows]
