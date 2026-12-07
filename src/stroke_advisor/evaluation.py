"""Thước đo và biểu đồ đánh giá cho bài toán mất cân bằng lớp.

Accuracy không được dùng ở bất kỳ đâu: với ~5% ca dương tính, một mô hình luôn
đoán "không đột quỵ" đã đạt ~95% accuracy mà không bắt được ca nào.

* AUC-PR (average precision)  thước đo chính - chất lượng xếp hạng trên lớp hiếm
* ROC-AUC                     khả năng phân biệt tổng quát
* Brier score                 độ chính xác của *xác suất* (ứng dụng hiển thị xác suất)
* Recall / Precision / F1     tại ngưỡng quyết định đã chọn, không phải tại 0,5
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)

from . import config, viz
from .formatting import pct, vi_number


# --- Thước đo ----------------------------------------------------------------
def ranking_metrics(y_true, proba) -> dict[str, float]:
    """Các thước đo không phụ thuộc ngưỡng."""
    return {
        "auc_pr": float(average_precision_score(y_true, proba)),
        "roc_auc": float(roc_auc_score(y_true, proba)),
        "brier": float(brier_score_loss(y_true, proba)),
    }


def threshold_for_recall(y_true, proba, target_recall: float) -> float:
    """Ngưỡng cao nhất mà recall vẫn đạt mục tiêu (dự đoán dương khi p >= ngưỡng)."""
    _, recall, thresholds = precision_recall_curve(y_true, proba)
    eligible = np.where(recall[:-1] >= target_recall)[0]
    return float(thresholds[eligible[-1]]) if len(eligible) else float(thresholds[0])


def precision_at_recall(y_true, proba, target_recall: float) -> float:
    """Precision tốt nhất có thể đạt khi vẫn giữ recall >= mục tiêu."""
    precision, recall, _ = precision_recall_curve(y_true, proba)
    return float(precision[recall >= target_recall].max())


def threshold_metrics(y_true, proba, threshold: float) -> dict[str, float]:
    """Ma trận nhầm lẫn và các thước đo tại một ngưỡng cụ thể."""
    y_true = np.asarray(y_true).astype(int)
    predicted = (np.asarray(proba) >= threshold).astype(int)
    tp = int(((predicted == 1) & (y_true == 1)).sum())
    fp = int(((predicted == 1) & (y_true == 0)).sum())
    fn = int(((predicted == 0) & (y_true == 1)).sum())
    tn = int(((predicted == 0) & (y_true == 0)).sum())
    recall = tp / (tp + fn) if tp + fn else 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "threshold": float(threshold),
        "recall": recall,
        "precision": precision,
        "f1": f1,
        "specificity": tn / (tn + fp) if tn + fp else 0.0,
        "flagged_share": (tp + fp) / len(y_true),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
    }


AGE_SPLIT = 60   # mốc tuổi để báo hiệu quả sàng lọc theo nhóm tuổi


def age_group_metrics(y_true, proba, ages, threshold: float, cut: int = AGE_SPLIT) -> dict[str, Any]:
    """Hiệu quả tại ngưỡng sàng lọc ở người dưới ``cut`` tuổi và từ ``cut`` tuổi trở lên.

    Người dùng cần biết mô hình tìm ca đột quỵ ở người trẻ kém hơn hẳn: phần lớn ca trong dữ liệu là người cao tuổi.
    """
    y_true = np.asarray(y_true).astype(int)
    flagged = np.asarray(proba) >= threshold
    ages = np.asarray(ages, dtype=float)
    groups = []
    for key, mask in (("under", ages < cut), ("over", ages >= cut)):
        groups.append({
            "group": key,
            "n": int(mask.sum()),
            "strokes": int(y_true[mask].sum()),
            "caught": int((flagged & (y_true == 1) & mask).sum()),
            "flagged_share": float(flagged[mask].mean()) if mask.any() else 0.0,
        })
    return {"cut": cut, "threshold": float(threshold), "groups": groups}


def bootstrap_ci(y_true, proba, n_boot: int = 1000, seed: int = config.RANDOM_STATE) -> pd.DataFrame:
    """Khoảng tin cậy 95% bằng bootstrap phân tầng trên tập kiểm thử.

    Tập kiểm thử chỉ có khoảng 50 ca dương tính nên ước lượng điểm dao động
    mạnh; khoảng tin cậy cho biết mức độ chắc chắn thực sự của con số.
    """
    y_true, proba = np.asarray(y_true), np.asarray(proba)
    rng = np.random.default_rng(seed)
    positives, negatives = np.where(y_true == 1)[0], np.where(y_true == 0)[0]
    samples = []
    for _ in range(n_boot):
        index = np.concatenate(
            [rng.choice(positives, len(positives)), rng.choice(negatives, len(negatives))]
        )
        samples.append(ranking_metrics(y_true[index], proba[index]))
    boot = pd.DataFrame(samples)
    point = ranking_metrics(y_true, proba)
    return pd.DataFrame(
        {
            "estimate": point,
            "ci_lower": boot.quantile(0.025),
            "ci_upper": boot.quantile(0.975),
        }
    ).rename_axis("metric")


def calibration_table(y_true, proba, n_bins: int = 8) -> pd.DataFrame:
    """So sánh xác suất dự đoán với tần suất quan sát theo nhóm phân vị."""
    frame = pd.DataFrame({"y": np.asarray(y_true), "p": np.asarray(proba)})
    frame["bin"] = pd.qcut(frame["p"], q=n_bins, duplicates="drop")
    table = frame.groupby("bin", observed=True).agg(
        n=("y", "size"), mean_predicted=("p", "mean"), observed_rate=("y", "mean")
    )
    return table.reset_index(drop=True).rename_axis("group")


def risk_band_table(y_true, proba, low_cut: float, high_cut: float) -> pd.DataFrame:
    """Tần suất đột quỵ quan sát được trong từng nhóm nguy cơ."""
    y_true, proba = np.asarray(y_true), np.asarray(proba)
    masks = {
        "low": proba < low_cut,
        "moderate": (proba >= low_cut) & (proba < high_cut),
        "high": proba >= high_cut,
    }
    total_strokes = max(int(y_true.sum()), 1)
    rows = []
    for band, mask in masks.items():
        n, strokes = int(mask.sum()), int(y_true[mask].sum())
        rows.append(
            {
                "band": band,
                "n": n,
                "share_of_people": n / len(y_true),
                "strokes": strokes,
                "observed_rate": strokes / n if n else 0.0,
                "share_of_strokes": strokes / total_strokes,
            }
        )
    return pd.DataFrame(rows).set_index("band")


# --- Biểu đồ -----------------------------------------------------------------
def _curve_figure(curves: Mapping[str, tuple], final: str, baseline: str, kind: str):
    """Đường PR hoặc ROC: nhấn mạnh mô hình được chọn, các mô hình khác làm nền."""
    viz.apply_style()
    fig, ax = plt.subplots(figsize=(6.4, 4.6))
    others_labelled = False
    for name, (y_true, proba) in curves.items():
        if kind == "pr":
            precision, recall, _ = precision_recall_curve(y_true, proba)
            xs, ys = recall, precision
        else:
            xs, ys, _ = roc_curve(y_true, proba)
        if name == final:
            style = dict(color=viz.ACCENT, linewidth=2.4, zorder=4, label=f"{name} (mô hình được chọn)")
        elif name == baseline:
            style = dict(color=viz.INK_MUTED, linewidth=1.6, zorder=3, label=f"{name} (mốc so sánh)")
        else:
            style = dict(color=viz.DEEMPHASIS, linewidth=1.2, zorder=2,
                         label=None if others_labelled else "Các mô hình khác")
            others_labelled = True
        ax.plot(xs, ys, **style)

    y_ref = next(iter(curves.values()))[0]
    prevalence = float(np.mean(y_ref))
    if kind == "pr":
        ax.axhline(prevalence, color=viz.AXIS, linewidth=1)
        ax.text(0.03, prevalence + 0.012, f"Đoán ngẫu nhiên = tỉ lệ đột quỵ ({pct(prevalence)})",
                ha="left", va="bottom", fontsize=8.5, color=viz.INK_MUTED)
        ax.set(xlabel="Recall (tỉ lệ ca đột quỵ được phát hiện)", ylabel="Precision",
               title="Đường Precision-Recall trên tập kiểm thử")
    else:
        ax.plot([0, 1], [0, 1], color=viz.AXIS, linewidth=1)
        ax.text(0.62, 0.56, "Đoán ngẫu nhiên", rotation=38, fontsize=8.5, color=viz.INK_MUTED,
                ha="center", va="center")
        ax.set(xlabel="Tỉ lệ báo động giả (1 − specificity)", ylabel="Recall",
               title="Đường ROC trên tập kiểm thử")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    viz.comma_ticks(ax)
    handles, labels = ax.get_legend_handles_labels()
    order = sorted(range(len(labels)), key=lambda i: ("được chọn" not in labels[i], "mốc" not in labels[i]))
    ax.legend([handles[i] for i in order], [labels[i] for i in order],
              loc="upper right" if kind == "pr" else "lower right")
    return fig


def plot_pr_curves(curves, final, baseline, path: Path) -> Path:
    return viz.save(_curve_figure(curves, final, baseline, "pr"), path)


def plot_roc_curves(curves, final, baseline, path: Path) -> Path:
    return viz.save(_curve_figure(curves, final, baseline, "roc"), path)


def plot_model_comparison(table: pd.DataFrame, final: str, path: Path) -> Path:
    """AUC-PR trung bình qua kiểm định chéo của từng mô hình (± 1 độ lệch chuẩn)."""
    viz.apply_style()
    ordered = table.sort_values("cv_auc_pr_mean")
    fig, ax = plt.subplots(figsize=(6.8, 0.42 * len(ordered) + 1.3))
    colors = [viz.ACCENT if name == final else viz.DEEMPHASIS for name in ordered["model"]]
    positions = np.arange(len(ordered))
    upper = (ordered["cv_auc_pr_mean"] + ordered["cv_auc_pr_std"]).max()
    ax.set_xlim(0, upper * 1.22)
    ax.set_ylim(-0.6, len(ordered) - 0.4)
    bars = ax.barh(positions, ordered["cv_auc_pr_mean"], height=viz.bar_height(ax), color=colors, zorder=2)
    ax.errorbar(ordered["cv_auc_pr_mean"], positions, xerr=ordered["cv_auc_pr_std"], fmt="none",
                ecolor=viz.INK_MUTED, elinewidth=1, capsize=0, zorder=3)
    for pos, (_, row) in zip(positions, ordered.iterrows()):
        ax.text(row["cv_auc_pr_mean"] + row["cv_auc_pr_std"] + upper * 0.015, pos,
                vi_number(row["cv_auc_pr_mean"], 3), va="center", fontsize=9, color=viz.INK)
    ax.set_yticks(positions, ordered["model"])
    ax.grid(axis="y", visible=False)
    viz.comma_ticks(ax, digits=2, axis="x")
    ax.set(xlabel="AUC-PR trung bình qua kiểm định chéo (vạch: ± 1 độ lệch chuẩn)",
           title="So sánh các mô hình - thước đo chính AUC-PR")
    viz.round_bar_ends(ax, bars)
    return viz.save(fig, path)


def plot_calibration(y_true, proba, path: Path, title: str) -> Path:
    """Biểu đồ hiệu chuẩn: xác suất dự đoán có khớp tần suất thật không."""
    viz.apply_style()
    table = calibration_table(y_true, proba)
    limit = max(table["mean_predicted"].max(), table["observed_rate"].max()) * 1.15
    fig, ax = plt.subplots(figsize=(5.2, 4.6))
    ax.plot([0, limit], [0, limit], color=viz.AXIS, linewidth=1)
    ax.text(limit * 0.97, limit * 0.9, "Hiệu chuẩn hoàn hảo", ha="right", fontsize=8.5,
            color=viz.INK_MUTED)
    ax.plot(table["mean_predicted"], table["observed_rate"], color=viz.ACCENT, marker="o",
            markersize=7, markeredgecolor=viz.SURFACE, markeredgewidth=1.5, zorder=3)
    ax.set_xlim(0, limit)
    ax.set_ylim(0, limit)
    ticks = ax.get_xticks()
    ax.set_xticks(ticks, [pct(t, 0) for t in ticks])
    ax.set_yticks(ticks, [pct(t, 0) for t in ticks])
    ax.set_xlim(0, limit)
    ax.set_ylim(0, limit)
    ax.set(xlabel="Nguy cơ mô hình dự đoán (trung bình mỗi nhóm)",
           ylabel="Tỉ lệ đột quỵ quan sát được", title=title)
    return viz.save(fig, path)


def plot_threshold_tradeoff(y_true, proba, threshold: float, path: Path) -> Path:
    """Recall và precision theo ngưỡng - cơ sở để chọn ngưỡng sàng lọc."""
    viz.apply_style()
    precision, recall, thresholds = precision_recall_curve(y_true, proba)
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    ax.plot(thresholds, recall[:-1], color=viz.SERIES[0], label="Recall")
    ax.plot(thresholds, precision[:-1], color=viz.SERIES[1], label="Precision")
    ax.axvline(threshold, color=viz.INK_MUTED, linewidth=1)
    ax.text(threshold, 1.03, f"Ngưỡng sàng lọc {pct(threshold)}", ha="left", va="bottom",
            fontsize=8.5, color=viz.INK_MUTED)
    x_max = float(np.quantile(proba, 0.995))
    ax.set_xlim(0, x_max)
    ax.set_ylim(0, 1.0)
    ticks = [t for t in ax.get_xticks() if 0 <= t <= x_max]
    ax.set_xticks(ticks, [pct(t, 0) for t in ticks])
    viz.comma_ticks(ax, axis="y")
    ax.set(xlabel="Ngưỡng quyết định (nguy cơ dự đoán)", ylabel="Giá trị thước đo",
           title="Đánh đổi recall - precision theo ngưỡng (dự đoán ngoài mẫu trên tập huấn luyện)")
    ax.legend(loc="upper right")
    return viz.save(fig, path)


def plot_confusion(metrics: Mapping[str, float], path: Path) -> Path:
    """Ma trận nhầm lẫn trên tập kiểm thử tại ngưỡng sàng lọc."""
    viz.apply_style()
    matrix = np.array([[metrics["tn"], metrics["fp"]], [metrics["fn"], metrics["tp"]]])
    names = np.array([["Âm tính đúng", "Báo động giả"], ["Bỏ sót", "Phát hiện đúng"]])
    fig, ax = plt.subplots(figsize=(4.8, 3.9))
    ax.imshow(matrix, cmap=viz.SEQUENTIAL_CMAP, vmin=0, vmax=matrix.max() * 1.15)
    for (i, j), value in np.ndenumerate(matrix):
        ink = viz.SURFACE if value > matrix.max() * 0.6 else viz.INK
        ax.text(j, i - 0.08, f"{value:,}".replace(",", "."), ha="center", va="center",
                fontsize=15, fontweight="semibold", color=ink)
        ax.text(j, i + 0.22, names[i, j], ha="center", va="center", fontsize=8.5, color=ink)
    ax.set_xticks([0, 1], ["Dự đoán: nguy cơ thấp", "Dự đoán: cần lưu ý"])
    ax.set_yticks([0, 1], ["Thực tế: không đột quỵ", "Thực tế: đột quỵ"])
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title(f"Ma trận nhầm lẫn tại ngưỡng {pct(metrics['threshold'])}")
    return viz.save(fig, path)
