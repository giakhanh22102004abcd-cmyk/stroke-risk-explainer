"""Tính lại các con số đã công bố từ mô hình và dữ liệu trong repo, rồi so với những gì README và báo cáo đang viết.

    stroke-advisor verify           # vài giây: dữ liệu, mô hình, năm 2025, đường sức khám, lời giải thích, README
    stroke-advisor verify --full    # thêm khoảng một phút: huấn luyện lại 5 lượt kiểm định chéo và chọn lại bốn ngưỡng

Mỗi phép kiểm so một con số *tính lại từ đầu* với một con số *đã lưu*. Không phép nào chỉ so hai tệp đã lưu với nhau, trừ
phần tài liệu ở cuối: các bảng trong README và trang xem thử phải đúng từng chữ với bằng chứng vừa được tính lại.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

import numpy as np
import pandas as pd

from . import config, goal
from .formatting import pct, vi_number

if TYPE_CHECKING:
    from .data import Split
    from .prediction_engine import PredictionEngine

README_PATH = config.PROJECT_ROOT / "README.md"
AUDIT_ROWS = 400            # số hồ sơ dùng để thử lại phép cộng của lời giải thích
METRIC_TOLERANCE = 1e-6     # chỉ số tính lại trên cùng mô hình, cùng dữ liệu
# Huấn luyện lại trên máy khác có thể lệch chút ít (bộ xử lý, phiên bản LightGBM): cho phép lệch chừng này.
REFIT_TOLERANCE, REFIT_THRESHOLD_TOLERANCE = 0.002, 0.03


@dataclass
class Report:
    """Kết quả từng phép kiểm; ``say`` nhận từng dòng ngay khi có để người chạy lệnh không phải chờ tới cuối."""

    say: Callable[[str], None] = print
    failed: list[str] = field(default_factory=list)
    done: int = 0

    def check(self, ok: bool, text: str) -> None:
        self.done += 1
        if not ok:
            self.failed.append(text)
        self.say(f"  [{'KHỚP' if ok else 'LỆCH'}] {text}")

    def same_count(self, label: str, now: int, saved: int) -> None:
        text = f"{label}: {vi_number(now, 0)}"
        self.check(int(now) == int(saved), text if int(now) == int(saved) else f"{text}, đã công bố {vi_number(saved, 0)}")

    def close(self, label: str, now: float, saved: float, tolerance: float, digits: int = 4) -> None:
        ok, text = abs(now - saved) <= tolerance, f"{label}: {vi_number(now, digits)}"
        self.check(ok, text if ok else f"{text}, đã công bố {vi_number(saved, digits)}")


def _data(report: Report, engine: "PredictionEngine", dev: "Split", test: "Split") -> None:
    meta = engine.metadata
    report.same_count("Hồ sơ để học (2019, 2021, 2023)", len(dev), meta["n_train"])
    report.same_count("  trong đó từng đột quỵ", int(dev.y.sum()), meta["train_strokes"])
    report.same_count(f"Hồ sơ thử lại ({config.TEST_YEAR})", len(test), meta["n_test"])
    report.same_count("  trong đó từng đột quỵ", int(test.y.sum()), meta["test_strokes"])
    report.check(not set(dev.year) & set(test.year), "Không năm nào nằm ở cả hai phần")


def _published(report: Report, y: np.ndarray, scores: dict[str, np.ndarray], working: np.ndarray, screening: float,
               tables: Path) -> None:
    """Hai bảng đã công bố từ bản 2.0: theo tình trạng việc làm, và so với cách xếp đơn giản."""
    proba, groups = scores[goal.MODEL], {"Tất cả người trưởng thành": np.ones(len(y), dtype=bool), "Đang đi làm (1-2)": working}
    jobs = pd.read_csv(tables / "test_2025_by_employment.csv").set_index("group")
    for name, mask in groups.items():
        row, invited = jobs.loc[name], proba[mask] >= screening
        report.same_count(f"{name}: đạt ngưỡng {pct(screening)}", int(invited.sum()), round(row["n"] * row["invite_share"]))
        report.same_count("  trong đó từng đột quỵ", int(y[mask][invited].sum()), round(row["strokes"] * row["recall"]))
    simple = pd.read_csv(tables / "baseline_comparison.csv")
    simple = simple[simple["population"] == "Tất cả người trưởng thành"].set_index("key")
    for key, label in goal.RANKING_LABELS.items():
        row = simple.loc[key]
        found = goal.capacity_points(y, {goal.MODEL: scores[key]}, np.zeros(len(y)), (row["invited"] / row["n"],), 1)
        report.same_count(f"{label}: cùng {vi_number(row['invited'], 0)} suất, gặp", found[0][goal.MODEL]["found"], row["found"])


def _capacity(report: Report, evidence: dict[str, Any], engine: "PredictionEngine", y: np.ndarray,
              scores: dict[str, np.ndarray], working: np.ndarray, ages: np.ndarray) -> None:
    """Đường sức khám: đếm lại số ca ở từng mức mời, cho ba cách xếp, hai quần thể và nhóm dưới 60 tuổi."""
    total = 0
    for key, mask in ((goal.EMPLOYED, working), (goal.EVERYONE, np.ones(len(y), dtype=bool))):
        block, cases = evidence["populations"][key], y[mask]
        younger = cases * (ages[mask] < goal.YOUNGER)
        off = []
        for ranking in goal.RANKING_LABELS:
            score = scores[ranking][mask]
            off += [share for share, (now, saved) in enumerate(zip(goal.capacity_curve(cases, score),
                                                                   block["curve"][ranking]), start=1) if now != saved]
            order = np.argsort(-score, kind="stable")
            for labels, points in ((cases, block["points"]), (younger, block["younger"]["points"])):
                found = np.cumsum(labels[order])
                off += [item["share"] for item in points if int(found[item["invited"] - 1]) != item[ranking]["found"]]
                total += len(points)
            total += len(block["curve"][ranking])
        among = "người đang đi làm" if key == goal.EMPLOYED else "mọi người trưởng thành"
        report.check(not off, f"Đường sức khám, {among}: số ca ở mọi mức mời" + (f"; lệch ở {len(off)} mức" if off else ""))
        if key == goal.EMPLOYED:                 # hai hình của trang xem thử: tuổi của người được tìm ra, và vị trí trong 1.000 người
            mine = {name: values[mask] for name, values in scores.items()}
            report.check(goal.found_ages(cases, mine, ages[mask]) == block["found_ages"], "  tuổi của từng người được tìm ra khi mời 5%")
            report.check(goal.places(mine[goal.MODEL]) == block["places"], "  con số của từng vị trí trong 1.000 người")
        third = evidence["at_screening"][key]
        threshold = float(engine.for_population(key).thresholds["screening"])
        invited = scores[goal.MODEL][mask] >= threshold
        report.same_count(f"  mời từ {pct(threshold)}: số người", int(invited.sum()), third["invited"])
        report.same_count("  trong đó từng đột quỵ", int(cases[invited].sum()), third[goal.MODEL]["found"])
    report.say(f"         (đã đếm lại {vi_number(total, 0)} mức)")


def _explanations(report: Report, engine: "PredictionEngine", X: pd.DataFrame) -> None:
    sample = X.sample(min(AUDIT_ROWS, len(X)), random_state=config.RANDOM_STATE + 1)
    parts = [engine.explainer.shap_values(sample.iloc[start:start + 200]) for start in range(0, len(sample), 200)]
    values, base = np.vstack([part for part, _ in parts]), parts[0][1]
    gap = float(np.abs(values.sum(axis=1) + base - engine.predict_proba_frame(sample)).max()) * 100
    report.check(gap < 1e-4, f"Các lý do cộng lại bằng con số trên {len(sample)} hồ sơ mới rút "
                             f"(lệch nhiều nhất {goal._tiny(gap)} điểm phần trăm)")


def _refit(report: Report, engine: "PredictionEngine", dev: "Split") -> None:
    """Huấn luyện lại 5 lượt theo vùng, rồi chọn lại bốn ngưỡng bằng đúng luật đã công bố."""
    from .evaluation import ranking_metrics, threshold_for_recall

    oof = goal.rebuild_oof(engine, dev, lambda message: report.say(f"         {message}"))
    folds = engine.metadata["cv_folds"]
    from .modeling import grouped_folds

    scored = [ranking_metrics(dev.y.iloc[test], oof[test])["auc_pr"] for _, test in grouped_folds(dev.y, dev.groups)]
    report.close("AUC-PR trung bình của 5 lượt", float(np.mean(scored)), float(np.mean([f["auc_pr"] for f in folds])),
                 REFIT_TOLERANCE)
    y, working = dev.y.to_numpy(), goal.employed_mask(dev)
    for key, mask in ((goal.EVERYONE, np.ones(len(y), dtype=bool)), (goal.EMPLOYED, working)):
        cuts = engine.for_population(key).thresholds
        label = "Mọi người trưởng thành" if key == goal.EVERYONE else "Người đang đi làm"
        for name, target, text in (("screening", config.TARGET_RECALL, "ngưỡng mời"),
                                   ("high", config.HIGH_BAND_RECALL, "ngưỡng nhóm Cao")):
            now = threshold_for_recall(y[mask], oof[mask], target) * 100
            report.close(f"{label}, {text} (%)", now, cuts[name] * 100, cuts[name] * 100 * REFIT_THRESHOLD_TOLERANCE, 3)


def _demo(report: Report, engine: "PredictionEngine", evidence: dict[str, Any]) -> None:
    """Trang xem thử mang theo cả mô hình: dựng lại từ đầu rồi so từng ký tự với bản trong docs/."""
    from . import demo_page

    stale = demo_page.published(demo_page.build(engine, evidence))
    report.check(not stale, "Trang xem thử docs/index.html đúng với mô hình này"
                            + (f"; đã cũ: {', '.join(stale)} (chạy scripts/08_demo_page.py)" if stale else ""))


def _documents(report: Report, evidence: dict[str, Any], path: Path) -> None:
    text, blocks = path.read_text(encoding="utf-8"), goal.PAGES.get(path, goal.README_BLOCKS)
    missing = goal.missing_blocks(text, blocks)
    report.check(not missing, f"{path.name} có đủ các bảng tự sinh" + (f"; thiếu {', '.join(missing)}" if missing else ""))
    report.check(goal.sync_markdown(text, evidence, blocks) == text, f"Các bảng trong {path.name} đúng với kết quả vừa tính lại")


def run(full: bool = False, say: Callable[[str], None] = print, readme: Path | str = README_PATH,
        tables: Path = config.TABLES_DIR) -> Report:
    """Chạy mọi phép kiểm; ``Report.failed`` rỗng là khớp hết."""
    from .data import load_splits
    from .evaluation import ranking_metrics
    from .prediction_engine import PredictionEngine

    started, report = time.perf_counter(), Report(say)
    engine = PredictionEngine.load()
    dev, test = load_splits()
    say("Dữ liệu")
    _data(report, engine, dev, test)

    y, working, ages = test.y.to_numpy(), goal.employed_mask(test), test.X["age"].to_numpy()
    scores = goal._scores(test, engine.predict_proba_frame(test.X))
    say(f"Mô hình trên năm {config.TEST_YEAR}")
    now, saved = ranking_metrics(y, scores[goal.MODEL]), engine.metadata["test"]
    for name, label in (("auc_pr", "AUC-PR"), ("roc_auc", "ROC-AUC"), ("brier", "Brier")):
        report.close(label, now[name], saved[name]["estimate"], METRIC_TOLERANCE)
    _published(report, y, scores, working, float(engine.thresholds["screening"]), tables)

    say("Mục tiêu")
    evidence = goal.load(engine)
    report.check(evidence is not None, "Bằng chứng đi kèm được đo trên đúng mô hình này")
    if evidence is not None:
        _capacity(report, evidence, engine, y, scores, working, ages)
    say("Lời giải thích")
    _explanations(report, engine, test.X[working])
    if full:
        say("Huấn luyện lại")
        _refit(report, engine, dev)
    if evidence is not None:
        say("Tài liệu")
        for page in (Path(readme), goal.ENGLISH_PATH, goal.TRAINING_PATH):
            _documents(report, evidence, page)
        _demo(report, engine, evidence)
    say(f"{report.done - len(report.failed)}/{report.done} phép kiểm khớp, {time.perf_counter() - started:.0f} giây."
        + ("" if full else " Thêm --full để huấn luyện lại."))
    return report
