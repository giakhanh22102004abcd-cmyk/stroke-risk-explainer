"""Mục tiêu của dự án, viết thành tiêu chí đo được.

Dự án trả lời đúng một câu hỏi: **khi số suất khám chuyên sâu có hạn, nên mời ai trước và vì sao**. Mọi nơi khác
(README, trang giới thiệu, trang Tiêu chí, trang xem thử) lấy câu hỏi, tiêu chí và con số từ mô-đun này, nên không
thể kể mỗi nơi một câu chuyện.

Thước đo của câu hỏi đó là *đường sức khám*: mời X% danh sách theo một cách xếp hạng thì gặp bao nhiêu phần trăm số
người từng đột quỵ. Ba cách xếp được so ở cùng số suất: mô hình, đếm yếu tố nguy cơ (việc một bảng tính làm được) và
xếp theo tuổi.

    python scripts/07_goal.py        # tính lại và ghi models/goal_evidence.json, reports/goal_report.md
    stroke-advisor goal              # in mục tiêu, tiêu chí và kết quả đang lưu

Tệp ``models/goal_evidence.json`` đi kèm mô hình. Nó mang dấu của mô hình đã sinh ra nó; mô hình đổi mà tệp chưa
tính lại thì :func:`load` trả về ``None`` và ứng dụng ẩn phần này thay vì hiện con số cũ.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Mapping

import numpy as np

from . import config
from .formatting import pct, vi_number

if TYPE_CHECKING:
    import pandas as pd

    from .data import Split
    from .prediction_engine import PredictionEngine

SCHEMA_VERSION = 4

QUESTION = "Khi số suất khám chuyên sâu có hạn, nên mời ai trước và vì sao?"
AUDIENCE = "Phòng y tế hoặc nhân sự của một doanh nghiệp, ngay sau đợt khám sức khỏe định kỳ."
DECISION = "Chọn số người vừa đủ suất ở đầu danh sách để mời khám, kèm lý do của từng người cho bác sĩ."
NOT_FOR = ("Chẩn đoán một người.",
           "Dự báo ai sẽ đột quỵ trong những năm tới.",
           "Quyết định tuyển dụng, bố trí công việc hay bảo hiểm.")

MODEL, RISK_COUNT, AGE_ONLY = "model", "risk_count", "age_only"
RANKING_LABELS = {MODEL: "Phần mềm này", RISK_COUNT: "Đếm yếu tố nguy cơ", AGE_ONLY: "Xếp theo tuổi"}
ENGLISH_LABELS = {MODEL: "This software", RISK_COUNT: "Counting risk factors", AGE_ONLY: "Oldest first"}      # cho README.en.md
EMPLOYED, EVERYONE = "employed", "all"      # trùng khoá quần thể của PredictionEngine.for_population

# Các mức mời được báo cáo kèm khoảng tin cậy. Đường đầy đủ (từng 1%) dùng cho ứng dụng.
SHARES = (0.01, 0.02, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50)
# Vùng mà tiêu chí 1 và 2 phải đạt: từ "chỉ vài phần trăm" tới gần một phần ba danh sách.
CLAIM_SHARES = (0.05, 0.10, 0.15, 0.20, 0.25, 0.30)
AUDIT_PROFILES = 5_000      # số hồ sơ năm 2025 dùng để soi lời giải thích (tiêu chí 4 và 5)
YOUNGER = 60                # "dưới 60 tuổi": nhóm mà hai cách xếp đơn giản hay bỏ qua
SHOWN_SHARE = 0.05          # mức mời của câu kết quả chính và của các hình mở đầu
PLACES = 1_000              # vị trí của một hồ sơ được nói theo danh sách 1.000 người đi làm
AGES = range(18, 81)        # tuổi trong khảo sát; 80 gồm mọi người từ 80 tuổi trở lên

MET, MISSED, OPEN = "met", "missed", "open"
VERDICT_LABELS = {MET: "Đạt", MISSED: "Chưa đạt", OPEN: "Chưa đo"}

Logger = Callable[[str], None]


def _say(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


# --- Hai cách xếp không cần mô hình -----------------------------------------------
_RULE_FLAGS = ("hypertension", "heart_attack", "coronary_disease")


def simple_scores(X: "pd.DataFrame", seed: int = config.RANDOM_STATE) -> dict[str, np.ndarray]:
    """Hai cách xếp hạng một doanh nghiệp có thể tự làm mà không cần mô hình.

    * ``age_only``: người lớn tuổi hơn được mời trước.
    * ``risk_count``: đếm số yếu tố nguy cơ kinh điển (từ 65 tuổi, tăng huyết áp, đái tháo đường, mỡ máu cao, từng
      nhồi máu cơ tim, bệnh mạch vành, đang hút thuốc); bằng điểm thì người lớn tuổi hơn đứng trước.

    Người cùng điểm được xếp ngẫu nhiên (hạt giống cố định) để phép so "cùng số người được mời" có nghĩa.
    """
    jitter = np.random.default_rng(seed).random(len(X)) * 1e-3
    age = X["age"].to_numpy(dtype=float)
    count = (age >= 65).astype(float)
    for name in _RULE_FLAGS:
        count += X[name].to_numpy(dtype=float)
    count += (X["diabetes"] == "yes").to_numpy(dtype=float)
    count += (X["high_cholesterol"] == "yes").to_numpy(dtype=float)
    count += (X["smoking_status"] == "smokes").to_numpy(dtype=float)
    return {"age_only": age + jitter, "risk_count": count + age / 1000 + jitter}


# --- Đường sức khám ----------------------------------------------------------------
def capacity_curve(y, score) -> np.ndarray:
    """Số ca gặp được khi mời 1%, 2%, ..., 100% danh sách, người điểm cao mời trước."""
    y = np.asarray(y).astype(int)
    found = np.cumsum(y[np.argsort(-np.asarray(score, dtype=float), kind="stable")])
    return np.array([int(found[invited_count(share / 100, len(y)) - 1]) for share in range(1, 101)])


def invited_count(share: float, n: int) -> int:
    """Số người được mời khi mời ``share`` của ``n`` người (ít nhất một người)."""
    return max(1, min(n, int(round(share * n))))


def _resampled_recalls(y, score, groups, shares, draws: np.ndarray) -> np.ndarray:
    """Recall tại từng mức mời trong mỗi lần rút lại các vùng (hàng: lần rút, cột: mức mời).

    ``draws[b, k]`` là số lần vùng ``k`` được rút ở lần ``b``. Thứ tự theo điểm không đổi giữa các lần rút, nên chỉ cần
    cộng dồn trọng số thay vì xếp hạng lại.
    """
    order = np.argsort(-np.asarray(score, dtype=float), kind="stable")
    y, groups = np.asarray(y, dtype=float)[order], np.asarray(groups)[order]
    out = np.empty((len(draws), len(shares)))
    for b, counts in enumerate(draws):
        weight = counts[groups]
        people, cases = np.cumsum(weight), np.cumsum(weight * y)
        at = np.searchsorted(people, np.asarray(shares) * people[-1])
        out[b] = cases[np.minimum(at, len(cases) - 1)] / cases[-1]
    return out


def capacity_points(y, scores: Mapping[str, np.ndarray], groups, shares=SHARES, rounds: int = config.BOOTSTRAP_ROUNDS,
                    seed: int = config.RANDOM_STATE) -> list[dict[str, Any]]:
    """Từng mức mời: số ca mỗi cách xếp gặp được, và mô hình hơn hai cách kia bao nhiêu.

    Khoảng tin cậy 95% lấy mẫu lại *theo vùng đô thị* (người cùng vùng giống nhau nên không độc lập), cùng một lần rút
    cho cả ba cách xếp để phép so là so cặp.
    """
    y = np.asarray(y).astype(int)
    _, codes = np.unique(np.asarray(groups), return_inverse=True)
    n_groups = int(codes.max()) + 1
    rng = np.random.default_rng(seed)
    draws = np.stack([np.bincount(rng.integers(0, n_groups, n_groups), minlength=n_groups) for _ in range(rounds)])
    boot = {key: _resampled_recalls(y, score, codes, shares, draws) for key, score in scores.items()}
    order = {key: np.cumsum(y[np.argsort(-np.asarray(score, dtype=float), kind="stable")])
             for key, score in scores.items()}
    total, points = int(y.sum()), []

    def interval(values: np.ndarray) -> list[float]:
        return [round(float(np.quantile(values, q)), 4) for q in (0.025, 0.975)]

    for column, share in enumerate(shares):
        invited = invited_count(share, len(y))
        point: dict[str, Any] = {"share": float(share), "invited": invited}
        for key in scores:
            found = int(order[key][invited - 1])
            point[key] = {"found": found, "recall": round(found / total, 4), "ci": interval(boot[key][:, column])}
            if key != MODEL:
                gain = (int(order[MODEL][invited - 1]) - found) / total
                point[key].update(gain=round(gain, 4), gain_ci=interval(boot[MODEL][:, column] - boot[key][:, column]))
        points.append(point)
    return points


def found_ages(y, scores: Mapping[str, np.ndarray], ages, share: float = SHOWN_SHARE) -> dict[str, list[int]]:
    """Mời ``share`` danh sách thì mỗi cách xếp gặp những người từng đột quỵ ở tuổi nào: số người ở tuổi 18, 19, ..., 80."""
    y, ages, invited = np.asarray(y).astype(int), np.asarray(ages, dtype=float), invited_count(share, len(y))
    out = {}
    for key, score in scores.items():
        top = np.argsort(-np.asarray(score, dtype=float), kind="stable")[:invited]
        at = np.clip(ages[top][y[top] == 1], AGES[0], AGES[-1]).astype(int) - AGES[0]
        out[key] = [int(count) for count in np.bincount(at, minlength=len(AGES))]
    return out


def places(score) -> list[float]:
    """Con số của người thứ 1, 2, ..., 1.000 nếu cô cả danh sách thành một danh sách 1.000 người."""
    ordered = np.sort(np.asarray(score, dtype=float))[::-1]
    at = np.minimum(((np.arange(PLACES) + 0.5) / PLACES * len(ordered)).astype(int), len(ordered) - 1)
    return [round(float(value), 6) for value in ordered[at]]


def _population(y, scores: Mapping[str, np.ndarray], groups, ages, shares, rounds: int,
                curve: bool = True) -> dict[str, Any]:
    y, younger = np.asarray(y).astype(int), np.asarray(ages, dtype=float) < YOUNGER
    block: dict[str, Any] = {
        "n": int(len(y)), "strokes": int(y.sum()), "areas": int(len(np.unique(groups))),
        "points": capacity_points(y, scores, groups, shares, rounds),
        # Vẫn những người được mời đó, nhưng chỉ đếm ca ở người dưới 60 tuổi: chỗ mà ba cách xếp khác nhau nhiều nhất.
        "younger": {"below": YOUNGER, "n": int(younger.sum()), "strokes": int(y[younger].sum()),
                    "points": capacity_points(y * younger, scores, groups, shares, rounds)},
    }
    if curve:
        for part, cases in ((block, y), (block["younger"], y * younger)):
            part["curve"] = {key: [int(v) for v in capacity_curve(cases, score)] for key, score in scores.items()}
    return block


def at_threshold(y, scores: Mapping[str, np.ndarray], groups, ages, threshold: float, rounds: int) -> dict[str, Any]:
    """Tại một ngưỡng: mời mọi người có con số từ ngưỡng trở lên, rồi cho hai cách kia đúng chừng ấy suất."""
    from .evaluation import age_group_metrics

    share = float((np.asarray(scores[MODEL]) >= threshold).mean())
    return {"threshold": float(threshold), **capacity_points(y, scores, groups, (share,), rounds)[0],
            "by_age": age_group_metrics(y, scores[MODEL], ages, threshold, YOUNGER)}


# --- Dựng bằng chứng ------------------------------------------------------------------
def fingerprint(engine: "PredictionEngine") -> dict[str, Any]:
    """Dấu của mô hình: đủ để biết bằng chứng này được đo trên đúng mô hình đang chạy."""
    meta = engine.metadata
    return {"key": str(meta.get("model_key", "")), "trained_on": str(meta.get("trained_on", "")),
            "screening": float(engine.thresholds["screening"]), "high": float(engine.thresholds["high"])}


def rebuild_oof(engine: "PredictionEngine", dev: "Split", log: Logger = _say) -> np.ndarray:
    """Dự đoán ngoài fold của mô hình đang dùng, dựng lại từ bộ dữ liệu trong repo (khoảng một phút trên hai nhân)."""
    from .modeling import MODEL_SPECS, cross_validate, grouped_folds

    spec = MODEL_SPECS[engine.metadata["model_key"]]
    log("Dựng lại dự đoán ngoài fold trên dữ liệu 2019-2023 (5 lượt, chia theo vùng đô thị)")
    result = cross_validate(lambda: spec.make(engine.metadata["params"]), dev.X, dev.y, grouped_folds(dev.y, dev.groups))
    return result.oof


def employed_mask(split: "Split") -> np.ndarray:
    from .training import EMPLOYED_CODES

    return np.isin(split.extra["x_employment"].to_numpy(), EMPLOYED_CODES)


def _scores(split: "Split", proba: np.ndarray) -> dict[str, np.ndarray]:
    simple = simple_scores(split.X)
    return {MODEL: np.asarray(proba, dtype=float), RISK_COUNT: simple[RISK_COUNT], AGE_ONLY: simple[AGE_ONLY]}


def _explanation_audit(engine: "PredictionEngine", X, size: int = AUDIT_PROFILES) -> dict[str, Any]:
    """Soi lời giải thích trên một mẫu người đang đi làm: có cộng đúng không, có nêu lý do trái khuyến cáo không."""
    from . import guidelines
    from .schema import FEATURE_NAMES

    sample = X.sample(min(size, len(X)), random_state=config.RANDOM_STATE)
    # Từng lô nhỏ: thư viện shap tự in thanh tiến độ ra màn hình khi một lần gọi kéo dài.
    parts = [engine.explainer.shap_values(sample.iloc[start:start + 250]) for start in range(0, len(sample), 250)]
    values, base = np.vstack([part for part, _ in parts]), parts[0][1]
    gap = float(np.abs(values.sum(axis=1) + base - engine.predict_proba_frame(sample)).max())
    judged = agreed = shown = shown_against = hidden = 0
    for row, record in zip(values, sample.to_dict("records")):
        for name, value in zip(FEATURE_NAMES, row):
            verdict = guidelines.concordance(name, record[name], float(value))
            against = verdict == guidelines.INCONSISTENT
            judged += verdict in (guidelines.CONSISTENT, guidelines.INCONSISTENT)
            agreed += verdict == guidelines.CONSISTENT
            if guidelines.shown_as_reason(name, record[name], float(value)):
                shown += 1
                shown_against += against
            else:
                hidden += against
    return {"profiles": int(len(sample)), "max_gap_points": gap * 100, "judged": judged, "agreed": agreed,
            "reasons_shown": shown, "reasons_against": shown_against, "hidden_against": hidden}


def build(engine: "PredictionEngine", dev: "Split", test: "Split", oof: np.ndarray, rounds: int = config.BOOTSTRAP_ROUNDS,
          log: Logger = _say) -> dict[str, Any]:
    """Toàn bộ bằng chứng cho mục tiêu, dạng ghi được thành JSON."""
    test_scores, y = _scores(test, engine.predict_proba_frame(test.X)), test.y.to_numpy()
    working, ages = employed_mask(test), test.X["age"].to_numpy()
    cut = lambda scores, mask: {key: value[mask] for key, value in scores.items()}  # noqa: E731
    evidence: dict[str, Any] = {
        "schema": SCHEMA_VERSION, "model": fingerprint(engine), "test_year": config.TEST_YEAR, "rounds": rounds,
        "populations": {}, "at_screening": {},
    }
    for key, mask in ((EMPLOYED, working), (EVERYONE, np.ones(len(y), dtype=bool))):
        scores, groups = cut(test_scores, mask), test.groups[mask]
        evidence["populations"][key] = _population(y[mask], scores, groups, ages[mask], SHARES, rounds)
        threshold = float(engine.for_population(key).thresholds["screening"])
        evidence["at_screening"][key] = at_threshold(y[mask], scores, groups, ages[mask], threshold, rounds)
        log(f"Đường sức khám năm {config.TEST_YEAR}, {key}: {int(mask.sum())} người, {int(y[mask].sum())} ca")
    scores = cut(test_scores, working)          # hai thứ mà trang xem thử và trang giới thiệu cần để không phải mang theo dữ liệu
    evidence["populations"][EMPLOYED].update(found_ages=found_ages(y[working], scores, ages[working]), places=places(scores[MODEL]))
    # Năm 2025 đã được nhìn thấy trước khi có câu hỏi này, nên lặp lại trên dự đoán ngoài fold của ba năm phát triển.
    dev_working = employed_mask(dev)
    evidence["replication"] = {
        "years": list(config.DEV_YEARS),
        EMPLOYED: _population(dev.y.to_numpy()[dev_working], cut(_scores(dev, oof), dev_working),
                              dev.groups[dev_working], dev.X["age"].to_numpy()[dev_working], SHARES, rounds, curve=False),
    }
    log(f"Lặp lại trên dữ liệu phát triển: {int(dev_working.sum())} người đang đi làm")
    evidence["explanations"] = _explanation_audit(engine, test.X[working])
    return evidence


# --- Lưu, nạp ---------------------------------------------------------------------------
def save(evidence: Mapping[str, Any], path: Path | str = config.GOAL_EVIDENCE_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(evidence, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return path


def load(engine: "PredictionEngine", path: Path | str = config.GOAL_EVIDENCE_PATH) -> dict[str, Any] | None:
    """Bằng chứng đang lưu, hoặc ``None`` nếu chưa có hay được đo trên một mô hình khác mô hình đang chạy."""
    try:
        evidence = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(evidence, dict) or evidence.get("schema") != SCHEMA_VERSION:
        return None
    return evidence if evidence.get("model") == fingerprint(engine) else None


# --- Đọc bằng chứng -----------------------------------------------------------------------
def expected(evidence: Mapping[str, Any], population: str, share: float) -> dict[str, float]:
    """Mời ``share`` danh sách thì mỗi cách xếp gặp bao nhiêu phần số ca (nội suy giữa hai mức 1% liền nhau)."""
    block = evidence["populations"].get(population) or evidence["populations"][EVERYONE]
    at = min(max(float(share), 0.0), 1.0) * 100
    return {key: float(np.interp(at, range(101), [0, *found])) / block["strokes"]
            for key, found in block["curve"].items()}


# Mức mời này đáng dùng mô hình tới đâu: xét từ trên xuống, dòng đầu tiên đủ mọi điều kiện thì lấy câu đó.
#   reach_from   mô hình gặp được ít nhất chừng này số ca
#   ahead_from   hơn cách đếm yếu tố nguy cơ ít nhất chừng này (tỉ lệ), hoặc
#   ratio_from   gấp ít nhất chừng này lần (mời quá ít thì phần hơn tính bằng điểm luôn nhỏ)
# Trình duyệt dùng đúng bảng này khi người dùng kéo thanh số suất, nên câu chữ và mốc chỉ viết ở đây.
VERDICTS: tuple[dict[str, Any], ...] = (
    {"reach_from": 0.96, "text": "Mời gần hết danh sách thì xếp cách nào cũng gần như nhau."},
    {"ahead_from": 0.04, "ratio_from": 1.25,
     "text": "Ở mức này phần mềm đáng dùng: hơn đếm yếu tố nguy cơ {count} điểm phần trăm, hơn xếp theo tuổi {age} điểm."},
    {"ahead_from": 0.025,
     "text": "Ở mức này phần mềm còn hơn đếm yếu tố nguy cơ {count} điểm phần trăm, hơn xếp theo tuổi {age} điểm."},
    {"text": "Ở mức này phần mềm gần như ngang cách đếm yếu tố nguy cơ (chênh {count} điểm phần trăm): một bảng tính "
             "cũng gần đủ."},
)


def verdict(reached: Mapping[str, float]) -> str:
    """Một câu cho số suất đang chọn: mô hình có đáng dùng ở mức này không (rỗng khi chưa mời ai)."""
    model, count, age = reached[MODEL], reached[RISK_COUNT], reached[AGE_ONLY]
    if model <= 0:
        return ""
    ratio = model / count if count > 0 else float("inf")
    for rule in VERDICTS:
        ahead = model - count >= rule.get("ahead_from", float("-inf")) or ratio >= rule.get("ratio_from", float("inf"))
        if model >= rule.get("reach_from", 0) and ahead:
            return rule["text"].format(count=vi_number((model - count) * 100, 1), age=vi_number((model - age) * 100, 1))
    return ""


def _at(points: list[dict[str, Any]], share: float) -> dict[str, Any]:
    for item in points:
        if abs(item["share"] - share) < 1e-9:
            return item
    raise KeyError(f"Không có mức mời {share:g} trong bằng chứng đã lưu.")


def point(evidence: Mapping[str, Any], share: float, population: str = EMPLOYED) -> dict[str, Any]:
    """Dòng kết quả kèm khoảng tin cậy tại một mức mời có trong ``SHARES``."""
    return _at(evidence["populations"][population]["points"], share)


def youngest_found(evidence: Mapping[str, Any], ranking: str) -> int:
    """Tuổi nhỏ nhất trong số người từng đột quỵ mà một cách xếp gặp được ở mức mời ``SHOWN_SHARE``."""
    counts = evidence["populations"][EMPLOYED]["found_ages"][ranking]
    return AGES[next((index for index, count in enumerate(counts) if count), len(counts) - 1)]


def younger_point(evidence: Mapping[str, Any], share: float, population: str = EMPLOYED) -> dict[str, Any]:
    """Như :func:`point` (cùng những người được mời), nhưng chỉ đếm ca ở người dưới 60 tuổi."""
    return _at(evidence["populations"][population]["younger"]["points"], share)


@dataclass(frozen=True)
class Criterion:
    """Một tiêu chí của mục tiêu: hỏi gì, mốc nào thì đạt, đo được gì."""

    key: str
    question: str
    target: str
    result: str
    verdict: str        # MET | MISSED | OPEN
    short: str = ""     # tên gọn, để nhìn lướt là hiểu
    glance: str = ""    # con số hoặc lý do gọn đi kèm

    @property
    def verdict_label(self) -> str:
        return VERDICT_LABELS[self.verdict]


def _gain_text(item: Mapping[str, Any]) -> str:
    low, high = item["gain_ci"]
    return (f"+{vi_number(item['gain'] * 100, 1)} điểm phần trăm (khoảng tin cậy 95%: "
            f"{vi_number(low * 100, 1)} đến {vi_number(high * 100, 1)})")


def _always_ahead(evidence: Mapping[str, Any], other: str) -> bool:
    return all(point(evidence, share)[other]["gain_ci"][0] > 0 for share in CLAIM_SHARES)


def _of_hundred(item: Mapping[str, Any]) -> str:
    """Trong 100 người từng đột quỵ thì gặp được mấy người."""
    return vi_number(item["recall"] * 100, 0)


def _asian(evidence: Mapping[str, Any]) -> dict[str, int]:
    from . import nhanes

    return nhanes.nearest(evidence["model"])


def _later(evidence: Mapping[str, Any]) -> str:
    from . import mortality

    return mortality.told(evidence["model"])


def criteria(evidence: Mapping[str, Any], here: str = "") -> list[Criterion]:
    """Bảy tiêu chí của mục tiêu và kết quả. Hai tiêu chí cuối cần dữ liệu mà dự án chưa có, nên để ngỏ.

    ``here``: nơi đang dùng phần mềm tự đo được gì (:mod:`local_check`); một nơi thì chưa đủ nói thay cho cả nước.
    """
    five, ten = point(evidence, 0.05), point(evidence, 0.10)
    third = evidence["at_screening"][EMPLOYED]
    audit, target = evidence["explanations"], config.TARGET_RECALL
    recall, (low, high) = third[MODEL]["recall"], third[MODEL]["ci"]
    claim = f"Hơn ở mọi mức mời từ {pct(CLAIM_SHARES[0], 0)} đến {pct(CLAIM_SHARES[-1], 0)} danh sách"
    asian, later = _asian(evidence), _later(evidence)
    return [
        Criterion(
            "beats_age", "Cùng số suất, có gặp nhiều người từng đột quỵ hơn cách xếp theo tuổi không?", claim,
            f"Mời 5%: {pct(five[MODEL]['recall'])} so với {pct(five[AGE_ONLY]['recall'])}, "
            f"{_gain_text(five[AGE_ONLY])}. Mời 10%: {pct(ten[MODEL]['recall'])} so với "
            f"{pct(ten[AGE_ONLY]['recall'])}.",
            MET if _always_ahead(evidence, AGE_ONLY) else MISSED,
            "Hơn xếp theo tuổi", f"{_of_hundred(five[MODEL])} so với {_of_hundred(five[AGE_ONLY])} trên 100 ca"),
        Criterion(
            "beats_count", "Có hơn cách đếm yếu tố nguy cơ trên bảng tính không?", claim,
            f"Mời 5%: {pct(five[MODEL]['recall'])} so với {pct(five[RISK_COUNT]['recall'])}, "
            f"{_gain_text(five[RISK_COUNT])}. Mời {pct(third['share'], 0)}: chỉ còn hơn "
            f"{vi_number(third[RISK_COUNT]['gain'] * 100, 1)} điểm.",
            MET if _always_ahead(evidence, RISK_COUNT) else MISSED,
            "Hơn đếm yếu tố nguy cơ", f"{_of_hundred(five[MODEL])} so với {_of_hundred(five[RISK_COUNT])} trên 100 ca"),
        Criterion(
            "recall_target", "Ngưỡng mời khám có gặp đủ 80% số ca ở người đang đi làm không?",
            f"Từ {pct(target, 0)} số ca",
            f"{pct(recall)} (khoảng tin cậy 95%: {pct(low)} đến {pct(high)}) khi mời {pct(third['share'], 0)} danh sách.",
            MET if recall >= target else MISSED,
            f"Tìm đủ {pct(target, 0)} số ca", f"{'được' if recall >= target else 'mới được'} {pct(recall)}"),
        Criterion(
            "additive", "Các lý do cộng lại có đúng bằng con số không?", "Lệch dưới 0,0001 điểm phần trăm",
            f"Lệch lớn nhất {_tiny(audit['max_gap_points'])} điểm phần trăm trên {vi_number(audit['profiles'], 0)} hồ sơ.",
            MET if audit["max_gap_points"] < 1e-4 else MISSED,
            "Lý do cộng lại đúng bằng con số", f"thử trên {vi_number(audit['profiles'], 0)} hồ sơ"),
        Criterion(
            "guideline", "Lý do nêu cho bác sĩ có trái khuyến cáo y khoa không?", "Không có lý do nào trái khuyến cáo",
            f"{vi_number(audit['reasons_against'], 0)} trên {vi_number(audit['reasons_shown'], 0)} lý do. Phần mềm có "
            f"{vi_number(audit['hidden_against'], 0)} đóng góp trái khuyến cáo; chúng bị giữ lại, không nêu làm lý do.",
            MET if audit["reasons_against"] == 0 else MISSED,
            "Không nêu lý do trái y khoa", f"{vi_number(audit['reasons_against'], 0)} trên {vi_number(audit['reasons_shown'], 0)} lý do"),
        Criterion(
            "vietnam", "Có đúng với người lao động Việt Nam không?", "Kiểm định lại trên dữ liệu trong nước",
            "Dữ liệu hiện có là người trưởng thành ở Hoa Kỳ." + (f" Gần nhất là người gốc Á ở đó: mời 10% gặp {asian[MODEL]} trên 100 ca, "
                                                                 f"xếp theo tuổi gặp {asian[AGE_ONLY]}." if asian else ""), OPEN,
            "Đúng với người Việt Nam", here or "chưa có dữ liệu"),
        Criterion(
            "future", "Người được mời trước có thật sự bớt đột quỵ về sau không?", "Theo dõi sau khi mời khám",
            "Chưa mời ai theo danh sách này." + (f" {later}" if later else ""), OPEN,
            "Giảm được đột quỵ thật", "chưa theo dõi"),
    ]


def by_verdict(items: list[Criterion]) -> list[Criterion]:
    """Đạt đứng trước, rồi chưa đạt, rồi chưa đo."""
    return sorted(items, key=lambda item: list(VERDICT_LABELS).index(item.verdict))


def _tiny(value: float) -> str:
    """Sai số rất nhỏ viết cho người đọc: 3,1e-12 -> 'dưới 0,0001'."""
    return "dưới 0,0001" if value < 1e-4 else vi_number(value, 4)


def in_short(evidence: Mapping[str, Any]) -> str:
    """Câu chốt của cả dự án, cùng con số với hình đầu tiên của trang xem thử."""
    five = point(evidence, 0.05)
    return (f"**Cùng 50 suất cho 1.000 người, phần mềm tìm ra {_of_hundred(five[MODEL])} trong 100 người từng đột quỵ. "
            f"Xếp theo tuổi chỉ tìm ra {_of_hundred(five[AGE_ONLY])}.**")


def in_short_english(evidence: Mapping[str, Any]) -> str:
    """Câu chốt của README.en.md, cùng con số với bản tiếng Việt."""
    five = point(evidence, 0.05)
    return (f"**With 50 slots for 1,000 people, this software finds {_of_hundred(five[MODEL])} of every 100 people who have had a stroke. "
            f"Inviting the oldest first finds {_of_hundred(five[AGE_ONLY])}.**")


def checked_english(evidence: Mapping[str, Any]) -> str:
    """Bảng "đã kiểm, chưa kiểm" của README.en.md. Cả bảng là một khối, vì một dòng ghi chú chen giữa làm vỡ bảng trên GitHub."""
    from . import mortality

    asian, later = _asian(evidence), mortality.english(evidence["model"])
    rows = [("Checked", f"Tested on {evidence['populations'][EMPLOYED]['n']:,} working adults surveyed in {evidence['test_year']}, a year the model never saw"),
            *([("Checked", "Still ahead of inviting by age on a second survey, done in person, and among Asian Americans: "
                           f"{asian[MODEL]} against {asian[AGE_ONLY]} of every 100, with 10% invited")] if asian else []),
            *([("Checked", later)] if later else []),
            ("Checked", "Every published number is worked out again on each change to the code"),
            ("Checked", "The 3D scenes draw in Chrome, Firefox and Safari's engine"),
            ("Not yet", "Nothing has been measured on people in Vietnam"),
            ("Not yet", "No doctor has reviewed the medical text")]
    return "\n".join(["| | |", "| --- | --- |", *(f"| **{state}** | {what} |" for state, what in rows)])


def headline(evidence: Mapping[str, Any]) -> str:
    """Kết quả chính kèm số liệu, một câu."""
    block, five = evidence["populations"][EMPLOYED], point(evidence, 0.05)
    return (f"Trên {vi_number(block['n'], 0)} người đang đi làm năm {evidence['test_year']}, chỉ mời 5% danh sách thì "
            f"phần mềm gặp {pct(five[MODEL]['recall'])} số người từng đột quỵ; đếm yếu tố nguy cơ gặp "
            f"{pct(five[RISK_COUNT]['recall'])}, xếp theo tuổi gặp {pct(five[AGE_ONLY]['recall'])}.")


def where_it_helps(evidence: Mapping[str, Any]) -> str:
    """Phần hơn nằm ở đâu, một câu: người dưới 60 tuổi mà hai cách xếp đơn giản bỏ qua."""
    block, five = evidence["populations"][EMPLOYED]["younger"], younger_point(evidence, 0.05)
    aged = five[AGE_ONLY]["found"]
    return (f"Phần hơn nằm ở người dưới {block['below']} tuổi, nơi có {vi_number(block['strokes'], 0)} trên "
            f"{vi_number(evidence['populations'][EMPLOYED]['strokes'], 0)} ca: cùng 5% suất, phần mềm gặp "
            f"{vi_number(five[MODEL]['found'], 0)} ca trong nhóm này, đếm yếu tố nguy cơ gặp "
            f"{vi_number(five[RISK_COUNT]['found'], 0)}, xếp theo tuổi "
            + (f"gặp {vi_number(aged, 0)}." if aged else "không gặp ca nào."))


def boundary(evidence: Mapping[str, Any]) -> str:
    """Ranh giới của mục tiêu: khi nào không cần mô hình."""
    third = evidence["at_screening"][EMPLOYED]
    return (f"Mời được tới {pct(third['share'], 0)} danh sách thì đếm yếu tố nguy cơ bằng bảng tính cũng gần đủ, chỉ kém "
            f"{vi_number(third[RISK_COUNT]['gain'] * 100, 1)} điểm phần trăm.")


# --- Bảng cho README và báo cáo -----------------------------------------------------------
def capacity_markdown(evidence: Mapping[str, Any], shares=(0.05, 0.10, 0.20, 0.30)) -> str:
    """Bảng "mời bao nhiêu, gặp bao nhiêu" cho người đang đi làm."""
    lines = ["| Mời được | Số người | Phần mềm này | Đếm yếu tố nguy cơ | Xếp theo tuổi |",
             "| --- | ---: | ---: | ---: | ---: |"]
    for item in [*(point(evidence, share) for share in shares), evidence["at_screening"][EMPLOYED]]:
        cells = [f"**{pct(item[MODEL]['recall'])}**", pct(item[RISK_COUNT]["recall"]), pct(item[AGE_ONLY]["recall"])]
        lines.append(f"| {pct(item['share'], 0)} danh sách | {vi_number(item['invited'], 0)} | {' | '.join(cells)} |")
    return "\n".join(lines)


def scorecard_markdown(evidence: Mapping[str, Any]) -> str:
    """Bảy tiêu chí để nhìn lướt: câu chốt là tiêu đề, mỗi dòng một dấu, một tên gọn, một con số."""
    items = criteria(evidence)
    met = sum(item.verdict == MET for item in items)
    rows = [f"| **{item.verdict_label}** | {item.short} | {item.glance} |" for item in by_verdict(items)]
    return "\n".join([f"## Đạt {met} trên {len(items)} tiêu chí, chưa thử ở Việt Nam", "", "| | Tiêu chí | Kết quả |",
                      "| --- | --- | --- |", *rows])


def criteria_markdown(evidence: Mapping[str, Any]) -> str:
    lines = ["| Tiêu chí | Mốc | Kết quả | |", "| --- | --- | --- | --- |"]
    lines += [f"| {item.question} | {item.target} | {item.result} | **{item.verdict_label}** |"
              for item in criteria(evidence)]
    return "\n".join(lines)


def common_threshold_markdown(evidence: Mapping[str, Any]) -> str:
    """Bảng ở ngưỡng chung của bản 2.0 (chọn trên mọi người trưởng thành), đọc từ ``reports/tables``."""
    import pandas as pd

    jobs = pd.read_csv(config.TABLES_DIR / "test_2025_by_employment.csv").set_index("group")
    rows = [jobs.loc[name] for name in ("Tất cả người trưởng thành", "Đang đi làm (1-2)")]
    invited = [round(row["n"] * row["invite_share"]) for row in rows]
    found = [round(row["strokes"] * row["recall"]) for row in rows]

    def line(label: str, *cells: str) -> str:
        return f"| {label} | {' | '.join(cells)} |"

    return "\n".join([
        line(f"Ngưỡng chung {pct(evidence['at_screening'][EVERYONE]['threshold'])}", "Mọi người trưởng thành", "Đang đi làm"),
        "| --- | ---: | ---: |",
        line("Số hồ sơ", *(vi_number(row["n"], 0) for row in rows)),
        line("Đạt ngưỡng", *(f"{vi_number(count, 0)} ({pct(count / row['n'])})" for count, row in zip(invited, rows))),
        line("Độ nhạy: phần người từng đột quỵ đạt ngưỡng",
             *(f"**{pct(count / row['strokes'])}** ({vi_number(count, 0)}/{vi_number(row['strokes'], 0)})"
               for count, row in zip(found, rows))),
        line("Giá trị dự báo dương: phần người đạt ngưỡng từng đột quỵ",
             *(f"{pct(hit / count)} ({vi_number(hit, 0)}/{vi_number(count, 0)})" for hit, count in zip(found, invited))),
    ])


def second_survey(evidence: Mapping[str, Any]) -> str:
    """Mục "đổi sang khảo sát khác" của README: đọc từ bằng chứng riêng của nó (``scripts/11_nhanes.py``)."""
    from . import nhanes

    return nhanes.readme_section(nhanes.stored())


def second_survey_table(evidence: Mapping[str, Any]) -> str:
    from . import nhanes

    return nhanes.table_markdown(nhanes.stored())


def later_deaths(evidence: Mapping[str, Any]) -> str:
    """Mục "nhìn về sau" của README: người chưa đột quỵ, theo dõi tới 20 năm (``scripts/13_mortality.py``)."""
    from . import mortality

    return mortality.readme_section(mortality.stored())


def later_deaths_table(evidence: Mapping[str, Any]) -> str:
    from . import mortality

    return mortality.table_markdown(mortality.stored())


def later_deaths_reading(evidence: Mapping[str, Any]) -> str:
    from . import mortality

    return mortality.reading_markdown(mortality.stored())


def later_deaths_clinic(evidence: Mapping[str, Any]) -> str:
    from . import mortality

    return mortality.clinic_markdown(mortality.stored())


def ceiling_line(evidence: Mapping[str, Any]) -> str:
    """Phần mềm cách trần của bộ câu hỏi bao xa (``scripts/13_mortality.py``)."""
    from . import ceiling

    return ceiling.readme_line(ceiling.stored())


def ceiling_table(evidence: Mapping[str, Any]) -> str:
    from . import ceiling

    return ceiling.table_markdown(ceiling.stored())


def ceiling_reading(evidence: Mapping[str, Any]) -> str:
    from . import ceiling

    return ceiling.reading_markdown(ceiling.stored())


def nha_trang(evidence: Mapping[str, Any]) -> str:
    """Mục 8.7: bước tuổi lấy từ số ca ở Nha Trang, đã thử."""
    from . import ceiling

    return ceiling.nha_trang_markdown(ceiling.stored())


def like_vietnam_table(evidence: Mapping[str, Any]) -> str:
    """Bảng của phép giả lập ở mục 8.4 (``scripts/12_vietnam.py``)."""
    from . import vietnam

    return vietnam.table_markdown(vietnam.stored())


# Mọi con số của mục tiêu trong README nằm giữa cặp dấu <!-- tên:bat-dau --> ... <!-- tên:ket-thuc --> và luôn được sinh
# lại từ bằng chứng; bộ kiểm thử và lệnh ``verify`` báo lỗi khi README lệch với kết quả.
README_BLOCKS: dict[str, Callable[[Mapping[str, Any]], str]] = {
    "ket-qua": in_short, "suat-kham": capacity_markdown, "phan-hon": where_it_helps, "ranh-gioi": boundary,
    "khao-sat-khac": second_survey, "ve-sau": later_deaths, "tieu-chi": scorecard_markdown, "nguong-chung": common_threshold_markdown,
    "tran": ceiling_line,
}
ENGLISH_BLOCKS: dict[str, Callable[[Mapping[str, Any]], str]] = {"ket-qua": in_short_english, "da-kiem": checked_english}
TRAINING_BLOCKS: dict[str, Callable[[Mapping[str, Any]], str]] = {"khao-sat-khac": second_survey_table, "gia-lap": like_vietnam_table,
                                                                 "ve-sau": later_deaths_table, "doc-ve-sau": later_deaths_reading, "thang-framingham": later_deaths_clinic,
                                                                 "tran": ceiling_table, "doc-tran": ceiling_reading, "nha-trang": nha_trang}
README_PATH, ENGLISH_PATH = config.PROJECT_ROOT / "README.md", config.PROJECT_ROOT / "README.en.md"
TRAINING_PATH = config.PROJECT_ROOT / "docs" / "02_huan_luyen_va_kiem_dinh.md"
PAGES = {README_PATH: README_BLOCKS, ENGLISH_PATH: ENGLISH_BLOCKS, TRAINING_PATH: TRAINING_BLOCKS}


def _marks(name: str) -> tuple[str, str]:
    return f"<!-- {name}:bat-dau -->", f"<!-- {name}:ket-thuc -->"


def missing_blocks(text: str, blocks: Mapping[str, Any] = README_BLOCKS) -> list[str]:
    return [name for name in blocks if any(mark not in text for mark in _marks(name))]


def sync_markdown(text: str, evidence: Mapping[str, Any], blocks: Mapping[str, Callable[[Mapping[str, Any]], str]] = README_BLOCKS) -> str:
    """Thay nội dung giữa các cặp dấu bằng bảng sinh từ bằng chứng; khối nào không có trong ``text`` thì bỏ qua."""
    for name, build_block in blocks.items():
        start, end = _marks(name)
        if start in text and end in text:
            before, rest = text.split(start, 1)
            text = f"{before}{start}\n{build_block(evidence)}\n{end}{rest.split(end, 1)[1]}"
    return text


def _points_markdown(block: Mapping[str, Any]) -> str:
    def cell(item: Mapping[str, Any]) -> str:
        low, high = item["ci"]
        return f"{pct(item['recall'])} ({vi_number(low * 100, 1)}–{vi_number(high * 100, 1)})"

    def gain(item: Mapping[str, Any]) -> str:
        low, high = item["gain_ci"]
        return f"{_signed(item['gain'])} ({_signed(low)} đến {_signed(high)})"

    lines = ["| Mời | Số người | Phần mềm này | Đếm yếu tố | Theo tuổi | Hơn đếm yếu tố | Hơn theo tuổi |",
             "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for item in block["points"]:
        lines.append(f"| {pct(item['share'], 0)} | {vi_number(item['invited'], 0)} | {cell(item[MODEL])} | "
                     f"{cell(item[RISK_COUNT])} | {cell(item[AGE_ONLY])} | {gain(item[RISK_COUNT])} | "
                     f"{gain(item[AGE_ONLY])} |")
    return "\n".join(lines)


def _signed(value: float) -> str:
    text = vi_number(abs(value) * 100, 1)
    return text if text == "0,0" else ("+" if value > 0 else "−") + text


def write_report(evidence: Mapping[str, Any], path: Path | str = config.REPORTS_DIR / "goal_report.md") -> Path:
    """Báo cáo của mục tiêu, sinh từ bằng chứng đã lưu."""
    working, everyone = evidence["populations"][EMPLOYED], evidence["populations"][EVERYONE]
    again = evidence["replication"][EMPLOYED]
    years = ", ".join(str(year) for year in evidence["replication"]["years"])
    count = lambda value: vi_number(value, 0)  # noqa: E731
    lines = [
        "# Mục tiêu và kết quả", "",
        "*Tệp này do `scripts/07_goal.py` sinh ra từ mô hình và dữ liệu trong repo.*", "",
        f"**Câu hỏi.** {QUESTION}", "",
        f"**Người dùng.** {AUDIENCE}", "",
        f"**Quyết định được hỗ trợ.** {DECISION}", "",
        "## 1. Kết quả theo tiêu chí", "", criteria_markdown(evidence), "",
        headline(evidence), "", where_it_helps(evidence), "", boundary(evidence), "",
        "Mốc 80% và cách chọn ngưỡng được đặt trên dữ liệu phát triển 2019–2023, trước khi xem kết quả. Hai phép so với "
        "cách xếp đơn giản được thêm sau, khi năm 2025 đã được xem, nên mục 3 lặp lại chúng trên dữ liệu phát triển.", "",
        f"## 2. Người đang đi làm, năm {evidence['test_year']}", "",
        f"{count(working['n'])} người, {count(working['strokes'])} người từng đột quỵ, {working['areas']} vùng đô thị. Mỗi "
        "ô là phần trăm số người từng đột quỵ nằm trong diện được mời.", "",
        _points_markdown(working), "",
        "![Mời bao nhiêu phần danh sách thì gặp bao nhiêu phần số ca, người đang đi làm](figures/22_capacity_employed.png)",
        "", f"## 3. Lặp lại trên dữ liệu phát triển ({years})", "",
        f"{count(again['n'])} người đang đi làm, {count(again['strokes'])} ca, {again['areas']} vùng. Mỗi người được chấm "
        "bởi một mô hình chưa thấy vùng họ sống. Kết quả cùng chiều và cùng cỡ với năm "
        f"{evidence['test_year']}.", "", _points_markdown(again), "",
        f"## 4. Mọi người trưởng thành, năm {evidence['test_year']}", "",
        f"{count(everyone['n'])} người, {count(everyone['strokes'])} ca. Nhóm này gồm cả người đã nghỉ hưu và không thể "
        "làm việc, nên không phải quần thể của một đợt khám doanh nghiệp.", "", _points_markdown(everyone), "",
        f"## 5. Phần hơn nằm ở đâu: người dưới {YOUNGER} tuổi", "",
        f"Cùng những người được mời như mục 2 và 3, chỉ đếm ca ở người dưới {YOUNGER} tuổi đang đi làm. Từ {YOUNGER} tuổi trở "
        "lên, đếm yếu tố nguy cơ gặp được số ca ngang phần mềm. Khác biệt nằm ở nhóm trẻ hơn: khi suất ít, hai cách xếp "
        "đơn giản gần như không mời ai trong nhóm này vì đều đặt tuổi lên trước.", "",
        f"Năm {evidence['test_year']}: {count(working['younger']['n'])} người, {count(working['younger']['strokes'])} ca.", "",
        _points_markdown(working["younger"]), "",
        f"Dữ liệu phát triển ({years}): {count(again['younger']['n'])} người, {count(again['younger']['strokes'])} ca.", "",
        _points_markdown(again["younger"]), "",
        "![Cùng 5% suất: mỗi cách xếp gặp ai](figures/23_who_is_found.png)", "",
        "## 6. Cách tính", "",
        "- Mỗi cách xếp hạng được cấp đúng cùng số suất, rồi đếm số người từng đột quỵ nằm trong đó.",
        "- *Đếm yếu tố nguy cơ*: từ 65 tuổi, tăng huyết áp, đái tháo đường, mỡ máu cao, từng nhồi máu cơ tim, bệnh mạch "
        "vành, đang hút thuốc; bằng điểm thì người lớn tuổi hơn được mời trước.",
        "- *Xếp theo tuổi*: người lớn tuổi hơn được mời trước; cùng tuổi thì rút ngẫu nhiên (hạt giống cố định).",
        f"- Khoảng tin cậy 95% rút lại cả vùng đô thị {count(evidence['rounds'])} lần, cùng một lần rút cho ba cách xếp.",
        "- Nhãn là câu trả lời tự khai *đã từng* được chẩn đoán đột quỵ. Đường này đo khả năng nhận ra hồ sơ giống người "
        "từng đột quỵ, không đo khả năng ngăn được ca mới.", "",
    ]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_table(evidence: Mapping[str, Any], path: Path | str = config.TABLES_DIR / "goal_capacity.csv") -> Path:
    """Mọi dòng của ba bảng trên, dạng máy đọc được."""
    import pandas as pd

    blocks = [("2025", key, block) for key, block in evidence["populations"].items()]
    blocks.append(("2019-2023 ngoài fold", EMPLOYED, evidence["replication"][EMPLOYED]))
    blocks += [(period, f"{population}, dưới {YOUNGER} tuổi", block["younger"]) for period, population, block in blocks]
    rows = []
    for period, population, block in blocks:
        for item in block["points"]:
            row = {"period": period, "cases_among": population, "n": block["n"], "strokes": block["strokes"],
                   "share": item["share"], "invited": item["invited"]}
            for key in RANKING_LABELS:
                row.update({f"{key}_found": item[key]["found"], f"{key}_recall": item[key]["recall"],
                            f"{key}_ci_lower": item[key]["ci"][0], f"{key}_ci_upper": item[key]["ci"][1]})
                if key != MODEL:
                    row.update({f"model_minus_{key}": item[key]["gain"],
                                f"model_minus_{key}_lower": item[key]["gain_ci"][0],
                                f"model_minus_{key}_upper": item[key]["gain_ci"][1]})
            rows.append(row)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def plot_capacity(evidence: Mapping[str, Any], path: Path | str = config.FIGURES_DIR / "22_capacity_employed.png") -> Path:
    """Hình chính của dự án: ba cách xếp ở cùng số suất, trên người đang đi làm."""
    import matplotlib.pyplot as plt

    from . import viz

    viz.apply_style()
    block, limit = evidence["populations"][EMPLOYED], 40
    marks = (point(evidence, 0.05), evidence["at_screening"][EMPLOYED])
    styles = {MODEL: (viz.GOAL_MODEL, 3.0, "-"), RISK_COUNT: (viz.GOAL_COUNT, 2.1, (0, (5, 1.6))),
              AGE_ONLY: (viz.GOAL_AGE, 2.1, (0, (1.6, 1.4)))}
    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    band = [item for item in block["points"] if item["share"] * 100 <= limit]
    ax.fill_between([0, *[item["share"] * 100 for item in band]], [0, *[item[MODEL]["ci"][0] * 100 for item in band]],
                    [0, *[item[MODEL]["ci"][1] * 100 for item in band]], color=viz.GOAL_MODEL, alpha=0.13, linewidth=0)
    ends = {}
    for order, (key, (color, width, dash)) in enumerate(reversed(styles.items()), start=3):
        y = np.array([0, *block["curve"][key][:limit]]) / block["strokes"] * 100
        ax.plot(range(limit + 1), y, color=color, linewidth=width, linestyle=dash, zorder=order)
        ends[key] = float(y[-1])
    # Nhãn ở cuối đường, tách nhau ra khi hai đường gặp nhau.
    height = float("inf")
    for key in sorted(ends, key=ends.get, reverse=True):
        height = min(height - 6.0, ends[key] + 1.5)
        ax.annotate(RANKING_LABELS[key], (limit, height), xytext=(9, 0), textcoords="offset points", va="center",
                    color=styles[key][0], fontweight="semibold", fontsize=10.5, annotation_clip=False)
    # Hai mốc: khi chỉ có ít suất, và tại ngưỡng mặc định của ứng dụng. Con số đặt ở vùng trống dưới ba đường.
    left, columns = 0.36, (0.665, 0.825)
    ax.text(left, 0.33, "Gặp được khi mời", transform=ax.transAxes, color=viz.INK_MUTED, fontsize=9.5)
    for x, mark in zip(columns, marks):
        ax.axvline(mark["share"] * 100, color=viz.AXIS, linewidth=1, zorder=1)
        ax.text(x, 0.33, f"{pct(mark['share'], 0)} danh sách", transform=ax.transAxes, ha="center",
                color=viz.INK_MUTED, fontsize=9.5)
        for row, (key, (color, _, _)) in enumerate(styles.items()):
            ax.scatter([mark["share"] * 100], [mark[key]["recall"] * 100], s=42, color=color, zorder=8,
                       edgecolor=viz.SURFACE, linewidth=1.3)
            ax.text(x, 0.255 - row * 0.075, pct(mark[key]["recall"]), transform=ax.transAxes, ha="center", color=color,
                    fontweight="semibold", fontsize=11)
    for row, (key, (color, _, _)) in enumerate(styles.items()):
        ax.text(left, 0.255 - row * 0.075, RANKING_LABELS[key], transform=ax.transAxes, color=color, fontsize=10.5)
    ax.set_xlim(0, limit)
    ax.set_ylim(0, 90)
    ax.set_xticks(range(0, limit + 1, 5), [f"{value}%" for value in range(0, limit + 1, 5)])
    ax.set_yticks(range(0, 81, 20), [f"{value}%" for value in range(0, 81, 20)])
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("Phần danh sách mời được")
    ax.set_ylabel("Phần số người từng đột quỵ gặp được")
    ax.set_title("Suất ít: phần mềm hơn rõ. Suất nhiều: đếm yếu tố nguy cơ cũng gần đủ", fontsize=13, pad=26)
    ax.text(0, 1.03, f"{vi_number(block['n'], 0)} người đang đi làm năm {evidence['test_year']}, "
                     f"{vi_number(block['strokes'], 0)} người từng đột quỵ. Dải mờ: khoảng tin cậy 95% của mô hình, "
                     "rút lại theo vùng đô thị.", transform=ax.transAxes, color=viz.INK_MUTED, fontsize=9.3)
    return viz.save(fig, path)


def plot_who(evidence: Mapping[str, Any], path: Path | str = config.FIGURES_DIR / "23_who_is_found.png",
             share: float = 0.05) -> Path:
    """Cùng số suất, mỗi cách xếp gặp ai: ca dưới 60 tuổi và ca từ 60 tuổi."""
    import matplotlib.pyplot as plt

    from . import viz

    viz.apply_style()
    everyone, younger = point(evidence, share), younger_point(evidence, share)
    block = evidence["populations"][EMPLOYED]
    fig, ax = plt.subplots(figsize=(8.6, 3.5))
    colors = {MODEL: viz.GOAL_MODEL, RISK_COUNT: viz.GOAL_COUNT, AGE_ONLY: viz.GOAL_AGE}
    for row, key in enumerate(RANKING_LABELS):
        young, total = younger[key]["found"], everyone[key]["found"]
        ax.barh(row, young, height=0.56, color=colors[key])
        ax.barh(row, total - young, left=young, height=0.56, color=colors[key], alpha=0.28)
        if young:
            ax.text(young - 4, row, vi_number(young, 0), va="center", ha="right", color=viz.SURFACE, fontweight="semibold")
        ax.text(total - 4, row, vi_number(total - young, 0), va="center", ha="right", color=viz.INK)
        ax.text(total + 5, row, f"{vi_number(total, 0)} ca ({pct(everyone[key]['recall'])})", va="center",
                color=colors[key], fontweight="semibold")
    top = max(everyone[key]["found"] for key in RANKING_LABELS)
    split = younger[MODEL]["found"]
    ax.text(split / 2, -0.52, f"dưới {YOUNGER} tuổi", ha="center", color=viz.INK_MUTED, fontsize=9.5)
    ax.text((split + everyone[MODEL]["found"]) / 2, -0.52, f"từ {YOUNGER} tuổi", ha="center", color=viz.INK_MUTED, fontsize=9.5)
    ax.set_yticks(range(len(RANKING_LABELS)), list(RANKING_LABELS.values()))
    ax.set_ylim(len(RANKING_LABELS) - 0.55, -0.85)
    ax.set_xlim(0, top * 1.24)
    ax.set_xticks([])
    ax.grid(visible=False)
    for side in ("left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_title(f"Phần hơn nằm ở người dưới {YOUNGER} tuổi", fontsize=13, pad=30)
    ax.text(0, 1.07, f"Số người từng đột quỵ gặp được khi mời {pct(share, 0)} danh sách "
                     f"({vi_number(everyone['invited'], 0)} trong {vi_number(block['n'], 0)} người đang đi làm năm "
                     f"{evidence['test_year']}).", transform=ax.transAxes, color=viz.INK_MUTED, fontsize=9.3)
    return viz.save(fig, path)


def _person() -> list[np.ndarray]:
    """Hình một người trong ô 12 x 24: đầu và thân, dạng đa giác."""
    def arc(x: float, y: float, r: float, start: int, end: int) -> np.ndarray:
        angle = np.radians(np.linspace(start, end, 13))
        return np.column_stack([x + r * np.cos(angle), y + r * np.sin(angle)])

    body = [arc(9, 10.2, 2.6, -90, 0), arc(10.5, 15.6, 1.1, 0, 180), [(9.4, 24), (6.6, 24), (6.6, 17), (5.4, 17), (5.4, 24), (2.6, 24)],
            arc(1.5, 15.6, 1.1, 0, 180), arc(3, 10.2, 2.6, 180, 270)]
    return [arc(6, 3.4, 3.1, 0, 360), np.vstack(body)]


def plot_hundred(evidence: Mapping[str, Any], path: Path | str = config.FIGURES_DIR / "24_hundred_people.png",
                 share: float = 0.05) -> Path:
    """Câu chốt thành hình: trong 100 người từng đột quỵ, mỗi cách xếp tìm ra mấy người. Cùng màu với trang xem thử."""
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection

    from . import viz

    viz.apply_style()
    ground, soft, empty, hot = "#06525c", "#bcd5d7", "#2a6f79", "#ff9b76"
    width, height, left, pitch, columns = 1290, 640, 268, 19.4, 50
    fig = plt.figure(figsize=(width / viz.DPI, height / viz.DPI), facecolor=ground)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_axis_off()
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.text(56, 58, "Trong 100 người từng đột quỵ, mỗi cách xếp tìm ra:", color=soft, fontsize=13.5, va="center")
    for row, (key, label) in enumerate(RANKING_LABELS.items()):
        color, top, found = hot if key == MODEL else soft, 112 + row * 152, round(point(evidence, share)[key]["recall"] * 100)
        ax.text(50, top + 62, str(found), color=color, fontsize=62, fontweight="semibold", va="center")
        ax.text(left, top + 12, label, color=viz.SURFACE if key == MODEL else soft, fontsize=13, fontweight="semibold", va="center")
        shapes = [part * 1.3 + (left + k % columns * pitch, top + 36 + k // columns * 37) for k in range(100) for part in _person()]
        ax.add_collection(PolyCollection(shapes, facecolors=[color if k < found else empty for k in range(100) for _ in _person()],
                                         edgecolors="none"))
    ax.text(56, height - 42, f"Cùng {vi_number(share * 1000, 0)} suất cho 1.000 người đang đi làm. Khảo sát CDC năm {evidence['test_year']}.",
            color=soft, fontsize=10.5, va="center")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor=ground)
    plt.close(fig)
    return path


def draw_hundred_english(evidence: Mapping[str, Any], path: Path | str = config.FIGURES_DIR / "24_hundred_people_en.svg", share: float = 0.05) -> Path:
    """Cùng hình đó cho README.en.md. Vẽ thẳng ra SVG: nhẹ, và chữ nào cũng đọc được trong tệp."""
    found = {key: round(point(evidence, share)[key]["recall"] * 100) for key in ENGLISH_LABELS}
    outline = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in _person()[1]) + "Z"
    told = ", ".join(f"{name.lower()} finds {found[key]}" for key, name in ENGLISH_LABELS.items())

    def text(x: float, y: float, size: int, words: str, more: str = "") -> str:
        return f'<text x="{x}" y="{y}" font-size="{size}"{more}>{words}</text>'

    lines = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1290 640" font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif" fill="#bcd5d7">',
             f"<title>Of 100 people who have had a stroke, {told}.</title>",
             f'<defs><g id="p" transform="scale(1.3)"><circle cx="6" cy="3.4" r="3.1"/><path d="{outline}"/></g>',
             *(f'<pattern id="{name}" width="19.4" height="37" patternUnits="userSpaceOnUse" fill="{shade}"><use href="#p"/></pattern>'
               for name, shade in (("hot", "#ff9b76"), ("soft", "#bcd5d7"), ("empty", "#2a6f79"))),
             '</defs>', '<rect width="1290" height="640" fill="#06525c"/>',
             text(56, 68, 28, "Of 100 people who have had a stroke, each way of choosing finds:")]
    for row, (key, label) in enumerate(ENGLISH_LABELS.items()):
        color, top, bold = "#ff9b76" if key == MODEL else "#bcd5d7", 112 + row * 152, ' font-weight="600"'
        lines += [text(50, top + 104, 126, str(found[key]), f'{bold} fill="{color}"'), text(268, top + 21, 27, label, bold + (' fill="#fff"' if key == MODEL else ""))]
        for line in range(2):                                              # hai hàng, mỗi hàng 50 người
            got = min(max(found[key] - 50 * line, 0), 50)
            lines.append(f'<g transform="translate(268 {top + 36 + 37 * line})"><rect width="{got * 19.4:.1f}" height="37" fill="url(#{"hot" if key == MODEL else "soft"})"/>'
                         f'<rect x="{got * 19.4:.1f}" width="{(50 - got) * 19.4:.1f}" height="37" fill="url(#empty)"/></g>')
    lines += [text(56, 605, 22, f"The same {share * 1000:.0f} slots for 1,000 working adults. CDC survey, United States, {evidence['test_year']}."), "</svg>", ""]
    path = Path(path)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_readme(evidence: Mapping[str, Any], path: Path | str = README_PATH) -> Path:
    path = Path(path)
    path.write_text(sync_markdown(path.read_text(encoding="utf-8"), evidence, PAGES.get(path, README_BLOCKS)), encoding="utf-8")
    return path


def render(evidence: Mapping[str, Any], log: Logger = _say) -> None:
    """Ghi bảng, hình, báo cáo và các bảng của README từ bằng chứng đã có (không tính lại)."""
    for path in (write_table(evidence), plot_capacity(evidence), plot_who(evidence), plot_hundred(evidence),
                 draw_hundred_english(evidence), write_report(evidence), *(write_readme(evidence, page) for page in PAGES)):
        log(f"Đã ghi {path.relative_to(config.PROJECT_ROOT)}")


def run(fast: bool = False, log: Logger = _say) -> dict[str, Any]:
    """Tính lại bằng chứng từ mô hình và dữ liệu trong repo, rồi ghi JSON, bảng, hình, báo cáo và các bảng của README.

    ``fast=True`` (bước cuối của ``pipeline --fast``): đo trên mô hình chạy thử với mẫu con, chỉ ghi vào models/fast;
    báo cáo và README đang công bố không bị động tới.
    """
    from .prediction_engine import PredictionEngine
    from .training import _load

    path = config.engine_path(fast)
    engine = PredictionEngine.load(path)
    dev, test, _ = _load(fast, log)
    evidence = build(engine, dev, test, rebuild_oof(engine, dev, log), 50 if fast else config.BOOTSTRAP_ROUNDS, log)
    saved = save(evidence, path.with_name(config.GOAL_EVIDENCE_PATH.name))
    log(f"Đã ghi {saved.relative_to(config.PROJECT_ROOT)}")
    if not fast:
        render(evidence, log)
    return evidence
