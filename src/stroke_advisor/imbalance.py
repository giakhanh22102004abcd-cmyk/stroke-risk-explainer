"""Giai đoạn 0b - So sánh các chiến lược xử lý mất cân bằng lớp.

Câu hỏi: với ~5% ca dương tính, nên huấn luyện trên phân bố gốc, dùng trọng số
lớp, hay lấy mẫu lại (SMOTE / ADASYN / undersampling)?

Cách so sánh: cùng một bộ học tham chiếu, cùng các fold kiểm định chéo phân tầng
lặp lại, chỉ thay đổi chiến lược. Quy tắc chọn được nêu rõ trước khi xem số:

1. Giữ lại các chiến lược có AUC-PR nằm trong 1 sai số chuẩn so với chiến lược
   tốt nhất (khác biệt nhỏ hơn mức đó không đáng tin trên ~200 ca dương tính).
2. Trong số đó chọn chiến lược có Brier score thấp nhất - vì ứng dụng hiển thị
   *xác suất tuyệt đối* cho người dùng, và lấy mẫu lại / trọng số lớp làm méo
   xác suất này.
"""

from __future__ import annotations

import json
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import config, data, viz
from .evaluation import precision_at_recall, threshold_metrics
from .formatting import pct, vi_number
from .modeling import MODEL_SPECS, REFERENCE_MODEL, STRATEGIES, cross_validate

DECISION_PATH = config.TABLES_DIR / "imbalance_decision.json"
REPORT_PATH = config.REPORTS_DIR / "imbalance_report.md"


def compare_strategies(X: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
    """Chạy kiểm định chéo cho từng chiến lược và gom các thước đo vào một bảng."""
    estimator = MODEL_SPECS[REFERENCE_MODEL].estimator()
    rows = []
    for strategy, label in STRATEGIES.items():
        result = cross_validate(estimator, X, y, strategy)
        at_half = threshold_metrics(y, result.oof, 0.5)
        rows.append(
            {
                "strategy": strategy,
                "label": label,
                **result.summary(),
                "n_folds": len(result.folds),
                "mean_predicted_risk": float(result.oof.mean()),
                "recall_at_0.5": at_half["recall"],
                "precision_at_0.5": at_half["precision"],
                "f1_at_0.5": at_half["f1"],
                "precision_at_recall_80": precision_at_recall(y, result.oof, config.TARGET_RECALL),
            }
        )
        print(f"  {label:<28} AUC-PR {rows[-1]['auc_pr_mean']:.3f} ± {rows[-1]['auc_pr_std']:.3f}"
              f" | Brier {rows[-1]['brier_mean']:.4f}")
    return pd.DataFrame(rows).set_index("strategy")


def choose_strategy(table: pd.DataFrame) -> dict[str, Any]:
    """Áp dụng quy tắc 1 sai số chuẩn trên AUC-PR, rồi chọn Brier thấp nhất."""
    best = table["auc_pr_mean"].idxmax()
    standard_error = table.loc[best, "auc_pr_std"] / np.sqrt(table.loc[best, "n_folds"])
    cutoff = table.loc[best, "auc_pr_mean"] - standard_error
    shortlist = table[table["auc_pr_mean"] >= cutoff]
    chosen = shortlist["brier_mean"].idxmin()
    return {
        "strategy": chosen,
        "label": STRATEGIES[chosen],
        "best_auc_pr_strategy": best,
        "auc_pr_cutoff": float(cutoff),
        "shortlist": list(shortlist.index),
        "reference_model": MODEL_SPECS[REFERENCE_MODEL].label,
    }


def plot_comparison(table: pd.DataFrame, chosen: str, prevalence: float, path) -> None:
    """Ba thước đo cạnh nhau: xếp hạng (AUC-PR), xác suất (Brier), mức nguy cơ trung bình."""
    viz.apply_style()
    panels = [
        ("auc_pr_mean", "auc_pr_std", "AUC-PR (cao hơn = tốt hơn)", 3, None),
        ("brier_mean", "brier_std", "Brier score (thấp hơn = tốt hơn)", 3, None),
        ("mean_predicted_risk", None, "Nguy cơ dự đoán trung bình", None, prevalence),
    ]
    ordered = table.iloc[::-1]
    positions = np.arange(len(ordered))
    colors = [viz.ACCENT if key == chosen else viz.DEEMPHASIS for key in ordered.index]
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.3), sharey=True)
    drawn = []
    for ax, (column, error, title, digits, reference) in zip(axes, panels):
        values = ordered[column]
        errors = ordered[error] if error else None
        upper = (values + (errors if errors is not None else 0)).max()
        ax.set_xlim(0, upper * 1.3)
        ax.set_ylim(-0.6, len(ordered) - 0.4)
        bars = ax.barh(positions, values, height=viz.bar_height(ax), color=colors, zorder=2)
        if errors is not None:
            ax.errorbar(values, positions, xerr=errors, fmt="none", ecolor=viz.INK_MUTED,
                        elinewidth=1, zorder=3)
        if reference is not None:
            ax.axvline(reference, color=viz.INK_MUTED, linewidth=1, zorder=1)
            ax.text(reference, -0.62, f" Tỉ lệ đột quỵ thật {pct(reference)}", fontsize=8.5,
                    color=viz.INK_MUTED, va="top")
        for position, value, err in zip(positions, values, errors if errors is not None else values * 0):
            text = vi_number(value, digits) if digits else pct(value)
            ax.text(value + err + upper * 0.02, position, text, va="center", fontsize=9,
                    color=viz.INK, bbox=viz.label_box(), zorder=3)
        ax.set_yticks(positions, ordered["label"])
        ax.grid(axis="y", visible=False)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.set_title(title)
        drawn.append((ax, bars))
    fig.tight_layout()
    for ax, bars in drawn:
        viz.round_bar_ends(ax, bars)
    viz.save(fig, path)


def write_report(table: pd.DataFrame, decision: dict[str, Any], prevalence: float) -> None:
    """Sinh báo cáo Markdown từ số liệu thật (không gõ tay con số nào)."""
    lines = [
        "# Báo cáo Giai đoạn 0 - Xử lý mất cân bằng lớp",
        "",
        "> File này được sinh tự động bởi `scripts/02_imbalance.py`. Đừng sửa tay; hãy chạy lại script.",
        "",
        "## 1. Bối cảnh",
        "",
        f"Tỉ lệ đột quỵ trong tập huấn luyện là **{pct(prevalence, 2)}**. Với mức mất cân bằng này, "
        "accuracy không có ý nghĩa; các chiến lược được so sánh bằng AUC-PR (chất lượng xếp hạng trên "
        "lớp hiếm) và Brier score (độ chính xác của xác suất).",
        "",
        "## 2. Thiết kế so sánh",
        "",
        f"- Bộ học tham chiếu: **{decision['reference_model']}** với tham số cố định, đã điều chuẩn.",
        f"- Kiểm định chéo phân tầng {config.CV_FOLDS} fold, lặp lại {config.CV_REPEATS} lần "
        f"(tổng {config.CV_FOLDS * config.CV_REPEATS} fold), chỉ trên tập huấn luyện.",
        "- Bước lấy mẫu lại nằm trong pipeline nên chỉ áp dụng cho phần huấn luyện của mỗi fold.",
        "",
        "## 3. Kết quả",
        "",
        "| Chiến lược | AUC-PR | ROC-AUC | Brier | Nguy cơ dự đoán TB | Recall @0,5 | Precision @0,5 | Precision @Recall 80% |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key, row in table.iterrows():
        name = f"**{row['label']}**" if key == decision["strategy"] else row["label"]
        lines.append(
            f"| {name} | {vi_number(row['auc_pr_mean'], 3)} ± {vi_number(row['auc_pr_std'], 3)} "
            f"| {vi_number(row['roc_auc_mean'], 3)} | {vi_number(row['brier_mean'], 4)} "
            f"| {pct(row['mean_predicted_risk'])} | {pct(row['recall_at_0.5'])} "
            f"| {pct(row['precision_at_0.5'])} | {pct(row['precision_at_recall_80'])} |"
        )
    chosen = table.loc[decision["strategy"]]
    shortlist = ", ".join(STRATEGIES[key] for key in decision["shortlist"])
    lines += [
        "",
        "![So sánh chiến lược](figures/06_imbalance_strategies.png)",
        "",
        "## 4. Quyết định",
        "",
        f"- Chiến lược có AUC-PR cao nhất: {STRATEGIES[decision['best_auc_pr_strategy']]}.",
        f"- Các chiến lược nằm trong 1 sai số chuẩn (AUC-PR ≥ {vi_number(decision['auc_pr_cutoff'], 3)}): "
        f"{shortlist}.",
        f"- Trong nhóm đó, Brier thấp nhất thuộc về **{decision['label']}** "
        f"({vi_number(chosen['brier_mean'], 4)}).",
        "",
        f"**Chiến lược được chọn cho Giai đoạn 1: {decision['label']}.**",
        "",
        "## 5. Diễn giải",
        "",
        f"- **Xếp hạng:** AUC-PR của các chiến lược nằm trong khoảng {vi_number(table['auc_pr_mean'].min(), 3)}"
        f"-{vi_number(table['auc_pr_mean'].max(), 3)}. " + (
            "Khoảng cách giữa chiến lược tốt nhất và \"Giữ nguyên phân bố\" nhỏ hơn 1 sai số chuẩn, tức "
            "là lấy mẫu lại hay đặt trọng số **không giúp mô hình phân biệt tốt hơn** một cách đáng tin."
            if "none" in decision["shortlist"] else
            "Chiến lược tốt nhất vượt \"Giữ nguyên phân bố\" hơn 1 sai số chuẩn, nên được ưu tiên dù phải "
            "hiệu chuẩn lại xác suất ở Giai đoạn 1."
        ),
        f"- **Xác suất:** nguy cơ dự đoán trung bình của \"Giữ nguyên phân bố\" là "
        f"{pct(table.loc['none', 'mean_predicted_risk'])} (tỉ lệ thật {pct(prevalence)}), trong khi các "
        f"chiến lược còn lại đẩy con số này lên {pct(table['mean_predicted_risk'].drop('none').min())}"
        f"-{pct(table['mean_predicted_risk'].drop('none').max())}. Mô hình khi đó vẫn xếp hạng được, nhưng "
        "con số phần trăm hiển thị cho người dùng sẽ bị **thổi phồng nhiều lần**.",
        "- Recall thấp tại ngưỡng 0,5 của chiến lược giữ nguyên phân bố không phải là điểm yếu của mô "
        "hình mà là hệ quả của việc dùng sai ngưỡng. Dự án xử lý nhu cầu \"bắt nhiều ca\" bằng cách **chọn "
        f"ngưỡng theo recall mục tiêu {pct(config.TARGET_RECALL, 0)}** trên dự đoán ngoài mẫu (Giai đoạn 1), "
        "thay vì bóp méo dữ liệu huấn luyện.",
        "- Hạn chế của phép so sánh: SMOTE/ADASYN nội suy trên các cột one-hot nên tạo ra giá trị phân "
        "loại \"lai\"; SMOTENC có thể công bằng hơn với biến phân loại. Sai số chuẩn tính trên các fold "
        "lặp lại (không độc lập hoàn toàn) nên chỉ là ước lượng gần đúng.",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def load_decision() -> dict[str, Any]:
    """Đọc quyết định đã lưu; nếu chưa chạy Giai đoạn 0 thì mặc định giữ nguyên phân bố."""
    if DECISION_PATH.exists():
        return json.loads(DECISION_PATH.read_text(encoding="utf-8"))
    return {"strategy": "none", "label": STRATEGIES["none"]}


def run() -> dict[str, Any]:
    config.ensure_dirs()
    X_train, _, y_train, _ = data.load_split()
    prevalence = float(y_train.mean())
    print(f"[Mất cân bằng] So sánh {len(STRATEGIES)} chiến lược với {MODEL_SPECS[REFERENCE_MODEL].label}...")
    table = compare_strategies(X_train, y_train)
    decision = choose_strategy(table)

    table.to_csv(config.TABLES_DIR / "imbalance_strategies.csv")
    DECISION_PATH.write_text(json.dumps(decision, ensure_ascii=False, indent=2), encoding="utf-8")
    plot_comparison(table, decision["strategy"], prevalence, config.FIGURES_DIR / "06_imbalance_strategies.png")
    write_report(table, decision, prevalence)
    print(f"[Mất cân bằng] Chọn: {decision['label']} -> {REPORT_PATH.relative_to(config.PROJECT_ROOT)}")
    return decision
