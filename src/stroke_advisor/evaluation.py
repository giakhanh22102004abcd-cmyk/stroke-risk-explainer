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


AGE_AUDIT_STEP = 10   # phép soi hướng tuổi: cùng hồ sơ, thêm ngần này tuổi
AGE_AUDIT_CAP = 80    # BRFSS gộp mọi tuổi từ 80 thành 80, nên chỉ soi hồ sơ mà tuổi sau khi thêm còn trong khoảng đã học


def age_direction_audit(predict, X: pd.DataFrame, low_cut: float, high_cut: float,
                        step: int = AGE_AUDIT_STEP, cap: int = AGE_AUDIT_CAP) -> dict[str, Any]:
    """Cùng một hồ sơ, thêm ``step`` tuổi: con số có giảm không, có tụt nhóm không.

    Mô hình không bị ràng buộc theo tuổi có thể cho con số *giảm* khi tuổi tăng ở hồ sơ nhiều bệnh nền, vì trong
    dữ liệu khảo sát người trẻ khai rất nhiều bệnh lại có tỉ lệ từng đột quỵ cao hơn người lớn tuổi khai như vậy
    (người lớn tuổi từng đột quỵ ít có mặt trong khảo sát hơn). Phép soi này đo hiện tượng đó bằng số, trên dữ liệu
    kiểm định ngoài, để người dùng biết nó ảnh hưởng đến thứ tự ưu tiên ở mức nào.

    ``predict`` nhận một bảng hồ sơ và trả xác suất lớp dương.
    """
    eligible = X[X["age"] + step <= cap]
    if eligible.empty:
        return {}
    before = np.asarray(predict(eligible), dtype=float)
    after = np.asarray(predict(eligible.assign(age=eligible["age"] + step)), dtype=float)
    cuts = [low_cut, high_cut]
    band_before, band_after = np.digitize(before, cuts), np.digitize(after, cuts)
    fell = after < before - 1e-9
    groups = []
    for index, key in enumerate(("low", "moderate", "high")):
        mask = band_before == index
        groups.append({
            "band": key,
            "n": int(mask.sum()),
            "fell": int((fell & mask).sum()),
            "band_down": int(((band_after < band_before) & mask).sum()),
        })
    return {
        "step": int(step), "cap": int(cap), "n": int(len(eligible)),
        "fell": int(fell.sum()), "fell_share": float(fell.mean()),
        "band_down": int((band_after < band_before).sum()),
        "band_down_share": float((band_after < band_before).mean()),
        "largest_drop": float((before - after).max()) if fell.any() else 0.0,
        "median_drop": float(np.median((before - after)[fell])) if fell.any() else 0.0,
        "groups": groups,
    }


PEER_AGE_BANDS = ((18, 29), (30, 39), (40, 49), (50, 59), (60, 69), (70, 80))
PEER_MIN = 200        # nhóm ít người hơn thì không lập bảng: các phân vị ở hai đầu không đủ tin cậy


def peer_reference(X: pd.DataFrame, proba, minimum: int = PEER_MIN) -> dict[str, Any]:
    """Phân bố con số theo giới và nhóm tuổi trên một quần thể đã chấm: 101 phân vị (0 đến 100) của mỗi nhóm.

    Trang phân tích một hồ sơ dùng bảng này để trả lời "so với người cùng giới, cùng lứa tuổi thì con số này cao
    hay thấp". Quần thể là dữ liệu kiểm định ngoài, cùng nguồn với ``reference_proba`` của engine.
    """
    proba = np.asarray(proba, dtype=float)
    gender, age = X["gender"].astype(str).to_numpy(), X["age"].to_numpy(dtype=float)
    groups = []
    for name in sorted(set(gender)):
        for low, high in PEER_AGE_BANDS:
            mask = (gender == name) & (age >= low) & (age <= high)
            if int(mask.sum()) < minimum:
                continue
            quantiles = np.quantile(proba[mask], np.linspace(0, 1, 101))
            groups.append({"gender": name, "age_from": low, "age_to": high, "n": int(mask.sum()),
                           "quantiles": [round(float(value), 5) for value in quantiles]})
    return {"n": int(len(proba)), "groups": groups}


def bootstrap_ci(y_true, proba, n_boot: int = config.BOOTSTRAP_ROUNDS, seed: int = config.RANDOM_STATE) -> pd.DataFrame:
    """Khoảng tin cậy 95% bằng bootstrap phân tầng trên tập kiểm định.

    Ước lượng điểm nào cũng có sai số lấy mẫu; khoảng tin cậy cho biết mức độ chắc chắn thực sự của con số.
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


def calibration_table(y_true, proba, n_bins: int = 10) -> pd.DataFrame:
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


def paired_bootstrap_delta(y_true, proba_new, proba_old, n_boot: int = 500, seed: int = config.RANDOM_STATE,
                           groups=None) -> dict[str, Any]:
    """Chênh lệch (mới − cũ) của AUC-PR và ROC-AUC trên *cùng* các hồ sơ, kèm khoảng tin cậy 95%.

    Lấy mẫu lại theo cặp nên sai số chung của hai mô hình triệt tiêu: đây là phép so sánh công bằng nhất khi
    hai mô hình được chấm trên cùng một tập.

    ``groups`` (ví dụ mã vùng đô thị): lấy mẫu lại *theo cụm* thay vì theo hồ sơ. Cần dùng khi câu hỏi liên quan
    tới biến cấp vùng (môi trường): các hồ sơ cùng vùng có chung giá trị nên không độc lập, lấy mẫu từng hồ sơ
    sẽ cho khoảng tin cậy hẹp giả tạo.
    """
    y_true, a, b = np.asarray(y_true), np.asarray(proba_new), np.asarray(proba_old)
    rng = np.random.default_rng(seed)
    clusters = None
    if groups is not None:
        order = np.argsort(np.asarray(groups), kind="stable")
        _, starts = np.unique(np.asarray(groups)[order], return_index=True)
        clusters = np.split(order, starts[1:])
    rows = []
    for _ in range(n_boot):
        if clusters is None:
            i = rng.integers(0, len(y_true), len(y_true))
        else:
            i = np.concatenate([clusters[k] for k in rng.integers(0, len(clusters), len(clusters))])
        if y_true[i].min() == y_true[i].max():      # mẫu lại không có đủ hai lớp (chỉ xảy ra với tập rất nhỏ)
            continue
        rows.append((average_precision_score(y_true[i], a[i]) - average_precision_score(y_true[i], b[i]),
                     roc_auc_score(y_true[i], a[i]) - roc_auc_score(y_true[i], b[i])))
    boot = np.array(rows)
    out: dict[str, Any] = {}
    for column, name, fn in ((0, "auc_pr", average_precision_score), (1, "roc_auc", roc_auc_score)):
        out[name] = {"delta": float(fn(y_true, a) - fn(y_true, b)),
                     "ci_lower": float(np.quantile(boot[:, column], 0.025)),
                     "ci_upper": float(np.quantile(boot[:, column], 0.975))}
    return out


def calibration_summary(y_true, proba, n_bins: int = 10) -> dict[str, float]:
    """Ba con số tóm tắt độ tin cậy của *xác suất*.

    * ``observed_expected``: số ca quan sát / số ca mô hình kỳ vọng (1 = đúng về tổng thể).
    * ``slope``: hệ số góc hiệu chuẩn (1 = đúng; < 1 = dự đoán quá cực đoan, > 1 = quá dè dặt).
    * ``ece``: sai lệch hiệu chuẩn kỳ vọng trên các nhóm phân vị (càng gần 0 càng tốt).
    """
    from sklearn.linear_model import LogisticRegression

    y_true, proba = np.asarray(y_true).astype(int), np.clip(np.asarray(proba, dtype=float), 1e-6, 1 - 1e-6)
    logit = np.log(proba / (1 - proba)).reshape(-1, 1)
    fit = LogisticRegression(C=1e6, max_iter=1000).fit(logit, y_true)
    table = calibration_table(y_true, proba, n_bins)
    ece = float((table["n"] / table["n"].sum() * (table["mean_predicted"] - table["observed_rate"]).abs()).sum())
    return {
        "mean_predicted": float(proba.mean()),
        "observed_rate": float(y_true.mean()),
        "observed_expected": float(y_true.sum() / proba.sum()),
        "slope": float(fit.coef_[0, 0]),
        "intercept": float(fit.intercept_[0]),
        "ece": ece,
    }


def gains_table(y_true, proba, n_bins: int = 10) -> pd.DataFrame:
    """Bảng "ưu tiên": xếp mọi người theo nguy cơ giảm dần, mỗi nhóm 1/n_bins dân số bắt được bao nhiêu ca.

    Đây là con số doanh nghiệp cần nhất: nếu chỉ đủ ngân sách mời khám 20% nhân sự, chọn theo mô hình sẽ tìm
    được bao nhiêu phần trăm số ca - và gấp mấy lần so với chọn ngẫu nhiên (lift).
    """
    y_true, proba = np.asarray(y_true).astype(int), np.asarray(proba)
    order = np.argsort(-proba, kind="stable")
    y_sorted, total = y_true[order], max(int(y_true.sum()), 1)
    edges = np.linspace(0, len(y_true), n_bins + 1).astype(int)
    rows, captured = [], 0
    for i in range(n_bins):
        chunk = y_sorted[edges[i]:edges[i + 1]]
        captured += int(chunk.sum())
        rows.append({
            "group": i + 1,
            "share_of_people": edges[i + 1] / len(y_true),
            "n": len(chunk),
            "strokes": int(chunk.sum()),
            "observed_rate": float(chunk.mean()) if len(chunk) else 0.0,
            "min_risk": float(proba[order[edges[i + 1] - 1]]) if len(chunk) else 0.0,
            "cumulative_share_of_strokes": captured / total,
            "cumulative_lift": (captured / total) / (edges[i + 1] / len(y_true)),
        })
    return pd.DataFrame(rows).set_index("group")


def decision_curve(y_true, proba, thresholds=None) -> pd.DataFrame:
    """Phân tích đường quyết định (Vickers & Elkin, 2006): lợi ích ròng theo ngưỡng hành động.

    Lợi ích ròng = TP/n − FP/n × pt/(1−pt). Mô hình chỉ đáng dùng ở những ngưỡng mà nó nằm trên cả hai chiến
    lược mặc định: "mời khám tất cả" và "không mời ai".
    """
    y_true, proba = np.asarray(y_true).astype(int), np.asarray(proba)
    thresholds = np.linspace(0.005, 0.30, 60) if thresholds is None else np.asarray(thresholds)
    n, prevalence = len(y_true), float(y_true.mean())
    rows = []
    for pt in thresholds:
        flagged = proba >= pt
        tp, fp = int((flagged & (y_true == 1)).sum()), int((flagged & (y_true == 0)).sum())
        odds = pt / (1 - pt)
        rows.append({"threshold": float(pt), "model": tp / n - fp / n * odds,
                     "treat_all": prevalence - (1 - prevalence) * odds, "treat_none": 0.0})
    return pd.DataFrame(rows)


def subgroup_metrics(y_true, proba, labels, threshold: float, min_strokes: int = 30) -> pd.DataFrame:
    """Hiệu quả trong từng nhóm con (tuổi, giới, chủng tộc...): phân biệt, hiệu chuẩn và hành vi tại ngưỡng.

    Nhóm có quá ít ca đột quỵ bị bỏ qua vì thước đo sẽ không đáng tin.
    """
    frame = pd.DataFrame({"y": np.asarray(y_true).astype(int), "p": np.asarray(proba), "g": np.asarray(labels)})
    rows = []
    for level, part in frame.groupby("g", observed=True, sort=False):
        strokes = int(part["y"].sum())
        if strokes < min_strokes or strokes == len(part):
            continue
        at = threshold_metrics(part["y"], part["p"], threshold)
        rows.append({
            "group": str(level), "n": len(part), "strokes": strokes, "prevalence": float(part["y"].mean()),
            "roc_auc": float(roc_auc_score(part["y"], part["p"])),
            "auc_pr": float(average_precision_score(part["y"], part["p"])),
            "mean_predicted": float(part["p"].mean()),
            "observed_expected": float(strokes / part["p"].sum()),
            "recall": at["recall"], "precision": at["precision"], "flagged_share": at["flagged_share"],
        })
    return pd.DataFrame(rows).set_index("group")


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
               title="Đường Precision-Recall trên dữ liệu năm 2025")
    else:
        ax.plot([0, 1], [0, 1], color=viz.AXIS, linewidth=1)
        ax.text(0.62, 0.56, "Đoán ngẫu nhiên", rotation=38, fontsize=8.5, color=viz.INK_MUTED,
                ha="center", va="center")
        ax.set(xlabel="Tỉ lệ báo động giả (1 − specificity)", ylabel="Recall",
               title="Đường ROC trên dữ liệu năm 2025")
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
    ax.set(xlabel="AUC-PR trung bình qua 5 fold theo vùng đô thị (vạch: ± 1 độ lệch chuẩn)",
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
           title="Đánh đổi recall - precision theo ngưỡng (dự đoán ngoài mẫu 2019-2023)")
    ax.legend(loc="upper right")
    return viz.save(fig, path)


def plot_confusion(metrics: Mapping[str, float], path: Path) -> Path:
    """Ma trận nhầm lẫn trên tập kiểm định ngoài tại ngưỡng sàng lọc."""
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


def plot_gains(table: pd.DataFrame, path: Path) -> Path:
    """Đường tích luỹ: mời khám x% người nguy cơ cao nhất thì bắt được bao nhiêu % số ca."""
    viz.apply_style()
    xs = np.concatenate([[0.0], table["share_of_people"].to_numpy()])
    ys = np.concatenate([[0.0], table["cumulative_share_of_strokes"].to_numpy()])
    fig, ax = plt.subplots(figsize=(6.0, 4.6))
    ax.plot([0, 1], [0, 1], color=viz.AXIS, linewidth=1)
    ax.text(0.72, 0.66, "Chọn ngẫu nhiên", rotation=37, fontsize=8.5, color=viz.INK_MUTED, ha="center", va="center")
    ax.plot(xs, ys, color=viz.ACCENT, marker="o", markersize=6, markeredgecolor=viz.SURFACE, markeredgewidth=1.4, zorder=3)
    for share in (0.1, 0.2, 0.3):
        y = float(np.interp(share, xs, ys))
        ax.annotate(f"{pct(y, 0)} số ca", (share, y), xytext=(8, -12), textcoords="offset points", fontsize=9,
                    color=viz.INK, bbox=viz.label_box())
    ticks = np.linspace(0, 1, 6)
    ax.set_xticks(ticks, [pct(t, 0) for t in ticks])
    ax.set_yticks(ticks, [pct(t, 0) for t in ticks])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.set(xlabel="Tỉ lệ người được mời khám (xếp theo nguy cơ giảm dần)",
           ylabel="Tỉ lệ ca đột quỵ nằm trong nhóm được mời", title="Hiệu quả ưu tiên trên dữ liệu năm 2025")
    return viz.save(fig, path)


def plot_decision_curve(curve: pd.DataFrame, screening: float, path: Path) -> Path:
    """Lợi ích ròng của mô hình so với "mời tất cả" và "không mời ai"."""
    viz.apply_style()
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    ax.plot(curve["threshold"], curve["treat_all"], color=viz.INK_MUTED, linewidth=1.4, label="Mời khám tất cả")
    ax.plot(curve["threshold"], curve["treat_none"], color=viz.AXIS, linewidth=1.2, label="Không mời ai")
    ax.plot(curve["threshold"], curve["model"], color=viz.ACCENT, linewidth=2.4, label="Chọn theo mô hình", zorder=3)
    top = float(curve["model"].max())
    ax.axvline(screening, color=viz.INK_MUTED, linewidth=1, linestyle=(0, (3, 3)))
    ax.text(screening, top * 1.06, f" Ngưỡng sàng lọc {pct(screening)}", fontsize=8.5, color=viz.INK_MUTED, va="bottom")
    ax.set_ylim(-top * 0.25, top * 1.2)
    ax.set_xlim(0, float(curve["threshold"].max()))
    ticks = [t for t in ax.get_xticks() if 0 <= t <= curve["threshold"].max()]
    ax.set_xticks(ticks, [pct(t, 0) for t in ticks])
    viz.comma_ticks(ax, digits=3, axis="y")
    ax.set(xlabel="Ngưỡng nguy cơ bắt đầu hành động", ylabel="Lợi ích ròng (trên mỗi người)",
           title="Đường quyết định trên dữ liệu năm 2025")
    ax.legend(loc="upper right")
    return viz.save(fig, path)


def plot_subgroups(table: pd.DataFrame, overall: float, path: Path, title: str) -> Path:
    """ROC-AUC theo nhóm con so với mức chung - kiểm tra mô hình có "bỏ rơi" nhóm nào không."""
    viz.apply_style()
    ordered = table.iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.8, 0.36 * len(ordered) + 1.4))
    positions = np.arange(len(ordered))
    ax.axvline(overall, color=viz.INK_MUTED, linewidth=1, linestyle=(0, (3, 3)))
    ax.text(overall, len(ordered) - 0.35, f" Chung {vi_number(overall, 3)}", fontsize=8.5, color=viz.INK_MUTED)
    ax.scatter(ordered["roc_auc"], positions, s=46, color=viz.ACCENT, zorder=3, edgecolor=viz.SURFACE, linewidth=1.2)
    for pos, (_, row) in zip(positions, ordered.iterrows()):
        ax.text(row["roc_auc"] + 0.006, pos, vi_number(row["roc_auc"], 3), va="center", fontsize=8.5, color=viz.INK)
    ax.set_yticks(positions, ordered.index)
    ax.set_ylim(-0.6, len(ordered) - 0.1)
    ax.set_xlim(min(0.5, float(ordered["roc_auc"].min()) - 0.03), min(1.0, float(ordered["roc_auc"].max()) + 0.06))
    ax.grid(axis="y", visible=False)
    viz.comma_ticks(ax, digits=2, axis="x")
    ax.set(xlabel="ROC-AUC trong nhóm", title=title)
    return viz.save(fig, path)
