"""Giai đoạn 2 - Phân tích giải thích ở mức toàn cục và báo cáo.

Trả lời ba câu hỏi về mô hình cuối:

1. Yếu tố nào chi phối dự đoán? ............ tầm quan trọng SHAP toàn cục
2. Mô hình phản ứng thế nào theo giá trị? .. biểu đồ phụ thuộc SHAP
3. Hành vi đó có hợp lý về y khoa không? ... đối chiếu khuyến cáo
"""

from __future__ import annotations

import json
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import config, guidelines, viz
from .explanation_engine import METHOD_LABELS, TREE_SHAP, Explanation
from .formatting import pct, signed_pp, vi_number
from .prediction_engine import PredictionEngine
from .schema import FEATURE_NAMES, FEATURES, NUMERIC_FEATURES, SAMPLE_PROFILES, TARGET, coerce_frame

REPORT_PATH = config.REPORTS_DIR / "explanation_report.md"
PERMUTATION_SAMPLE = 300  # SHAP hoán vị chậm hơn nên chỉ tính trên một mẫu


def global_importance(values: np.ndarray) -> pd.DataFrame:
    """Tầm quan trọng toàn cục = trung bình |đóng góp| (điểm phần trăm)."""
    table = pd.DataFrame(
        {
            "feature": FEATURE_NAMES,
            "label": [FEATURES[name].label for name in FEATURE_NAMES],
            "mean_abs_pp": np.abs(values).mean(axis=0) * 100,
            "proxy": [name in guidelines.PROXY_FEATURES for name in FEATURE_NAMES],
        }
    )
    table["share_percent"] = table["mean_abs_pp"] / table["mean_abs_pp"].sum() * 100
    return table.sort_values("mean_abs_pp", ascending=False).reset_index(drop=True)


def concordance_summary(frame: pd.DataFrame, values: np.ndarray) -> pd.DataFrame:
    """Với mỗi yếu tố: bao nhiêu % hồ sơ có hướng tác động phù hợp / trái khuyến cáo."""
    rows = []
    for column, name in enumerate(FEATURE_NAMES):
        statuses = pd.Series(
            [guidelines.concordance(name, value, contribution)
             for value, contribution in zip(frame[name], values[:, column])]
        )
        shares = statuses.value_counts(normalize=True)
        rows.append({"feature": name, "label": FEATURES[name].label,
                     **{status: float(shares.get(status, 0.0)) for status in guidelines.STATUS_LABELS}})
    return pd.DataFrame(rows)


def plot_importance(table: pd.DataFrame, path) -> None:
    viz.apply_style()
    ordered = table.iloc[::-1]
    labels = [f"{row['label']} (gián tiếp)" if row["proxy"] else row["label"] for _, row in ordered.iterrows()]
    positions = np.arange(len(ordered))
    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    ax.set_xlim(0, ordered["mean_abs_pp"].max() * 1.2)
    ax.set_ylim(-0.6, len(ordered) - 0.4)
    bars = ax.barh(positions, ordered["mean_abs_pp"], height=viz.bar_height(ax, pixels=18),
                   color=viz.ACCENT, zorder=2)
    for position, value in zip(positions, ordered["mean_abs_pp"]):
        ax.text(value + ordered["mean_abs_pp"].max() * 0.02, position, vi_number(value, 2),
                va="center", fontsize=9, color=viz.INK)
    ax.set_yticks(positions, labels)
    ax.grid(axis="y", visible=False)
    ax.set(xlabel="Trung bình |đóng góp SHAP| (điểm phần trăm nguy cơ)",
           title="Yếu tố nào chi phối dự đoán của mô hình?")
    viz.round_bar_ends(ax, bars)
    viz.save(fig, path)


def plot_dependence(frame: pd.DataFrame, values: np.ndarray, path) -> None:
    """Đóng góp SHAP theo giá trị của ba biến số."""
    viz.apply_style()
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.5), sharey=True)
    for ax, name in zip(axes, NUMERIC_FEATURES):
        feature = FEATURES[name]
        ax.axhline(0, color=viz.AXIS, linewidth=1, zorder=1)
        ax.scatter(frame[name], values[:, FEATURE_NAMES.index(name)] * 100, s=14, color=viz.ACCENT,
                   alpha=0.35, linewidths=0, zorder=2)
        ax.set(xlabel=f"{feature.label} ({feature.unit})", title=feature.label)
    axes[0].set_ylabel("Đóng góp vào nguy cơ (điểm %)")
    fig.tight_layout()
    viz.save(fig, path)


def plot_local(explanation: Explanation, title: str, path) -> None:
    """Giải thích cho một hồ sơ: thanh đỏ làm tăng, thanh xanh làm giảm nguy cơ."""
    viz.apply_style()
    items = list(explanation.contributions)[::-1]
    values = np.array([c.contribution * 100 for c in items])
    positions = np.arange(len(items))
    colors = [viz.DIVERGING_POS if v > 0 else viz.DIVERGING_NEG for v in values]
    span = max(np.abs(values).max(), 0.5)
    fig, ax = plt.subplots(figsize=(7.4, 4.4))
    ax.set_xlim(-span * 1.35, span * 1.35)
    ax.set_ylim(-0.6, len(items) - 0.4)
    bars = ax.barh(positions, values, height=viz.bar_height(ax, pixels=18), color=colors, zorder=2)
    ax.axvline(0, color=viz.AXIS, linewidth=1, zorder=1)
    for position, value, item in zip(positions, values, items):
        offset = span * 0.03 * (1 if value >= 0 else -1)
        ax.text(value + offset, position, signed_pp(item.contribution, 1), va="center",
                ha="left" if value >= 0 else "right", fontsize=9, color=viz.INK)
    ax.set_yticks(positions, [f"{c.label}: {c.value_text}" for c in items])
    ax.grid(axis="y", visible=False)
    ax.set(xlabel="← giảm nguy cơ · Đóng góp (điểm phần trăm) · tăng nguy cơ →", title=title)
    viz.round_bar_ends(ax, bars)
    viz.save(fig, path)


def local_examples(engine: PredictionEngine) -> dict[str, Any]:
    """SHAP, LIME và Anchor cho các hồ sơ mẫu, để đối chứng ba phương pháp."""
    examples: dict[str, Any] = {}
    for name, profile in SAMPLE_PROFILES.items():
        explanation = engine.explain(profile)
        entry: dict[str, Any] = {"shap": explanation.to_dict()}
        try:
            entry["lime"] = engine.explainer.lime(profile).round(4).to_dict(orient="records")
        except Exception as error:  # thư viện đối chứng lỗi không được làm hỏng báo cáo chính
            entry["lime_error"] = str(error)
        try:
            entry["anchor"] = engine.explainer.anchor(profile)
        except Exception as error:
            entry["anchor_error"] = str(error)
        examples[name] = entry
    return examples


def write_report(engine, importance, concordance, examples, gap: float, n: int) -> None:
    meta = engine.metadata
    top = importance.iloc[0]
    proxy_share = importance.loc[importance["proxy"], "share_percent"].sum()
    lines = [
        "# Báo cáo Giai đoạn 2 - Giải thích mô hình",
        "",
        "> File này được sinh tự động bởi `scripts/04_explain.py`. Đừng sửa tay; hãy chạy lại script.",
        "",
        "## 1. Phương pháp",
        "",
        f"- Mô hình được giải thích: **{meta['model_label']}**.",
        f"- Phương pháp chính: **{METHOD_LABELS[engine.explainer.method]}**, quần thể nền gồm "
        f"{len(engine.background)} hồ sơ lấy ngẫu nhiên từ tập huấn luyện.",
        "- Đơn vị: điểm phần trăm nguy cơ. Với mọi hồ sơ, `mức nền + tổng đóng góp = nguy cơ dự đoán`; "
        f"sai lệch lớn nhất đo được trên {n} hồ sơ kiểm thử là {vi_number(gap * 100, 4)} điểm %.",
        "- Các cột one-hot được cộng gộp về đặc trưng gốc trước khi báo cáo.",
        "",
        "## 2. Tầm quan trọng toàn cục",
        "",
        "| Hạng | Yếu tố | Trung bình \\|đóng góp\\| (điểm %) | Tỉ trọng |",
        "|---|---|---|---|",
    ]
    for rank, row in importance.iterrows():
        label = f"{row['label']} *(biến gián tiếp)*" if row["proxy"] else row["label"]
        lines.append(f"| {rank + 1} | {label} | {vi_number(row['mean_abs_pp'], 2)} "
                     f"| {vi_number(row['share_percent'], 0)}% |")
    lines += [
        "",
        "![Tầm quan trọng SHAP](figures/13_shap_importance.png)",
        "",
        f"**Nhận xét.** {top['label']} chiếm {vi_number(top['share_percent'], 0)}% tổng tác động - mô hình "
        "chủ yếu là một hàm của tuổi, phù hợp với EDA (tỉ lệ đột quỵ tăng dốc sau 50 tuổi). Các biến gián "
        f"tiếp (hôn nhân, công việc, nơi cư trú) chiếm tổng cộng {vi_number(proxy_share, 0)}% và được gắn "
        "nhãn riêng trong ứng dụng.",
        "",
        "## 3. Mô hình phản ứng thế nào theo giá trị",
        "",
        "![Phụ thuộc SHAP](figures/14_shap_dependence.png)",
        "",
        "Mỗi chấm là một hồ sơ kiểm thử. Chấm nằm trên đường 0 nghĩa là giá trị đó đẩy nguy cơ lên so với "
        "mức trung bình của nhóm tham chiếu.",
        "",
        "## 4. Đối chiếu với khuyến cáo y khoa",
        "",
        "Với mỗi hồ sơ kiểm thử, hướng đóng góp của từng yếu tố được so với hướng mà y văn kỳ vọng "
        "(định nghĩa trong `src/stroke_advisor/guidelines.py`).",
        "",
        "| Yếu tố | Phù hợp | Trái khuyến cáo | Không có kỳ vọng rõ | Không đáng kể | Nguồn |",
        "|---|---|---|---|---|---|",
    ]
    for _, row in concordance.iterrows():
        guide = guidelines.GUIDELINES[row["feature"]]
        if row["feature"] in guidelines.PROXY_FEATURES:
            lines.append(f"| {row['label']} | - | - | *biến gián tiếp* ({pct(row[guidelines.PROXY], 0)}) "
                         f"| {pct(row[guidelines.NEGLIGIBLE_EFFECT], 0)} | {guide.source} |")
            continue
        lines.append(
            f"| {row['label']} | {pct(row[guidelines.CONSISTENT], 0)} | {pct(row[guidelines.INCONSISTENT], 0)} "
            f"| {pct(row[guidelines.NO_GUIDELINE], 0)} | {pct(row[guidelines.NEGLIGIBLE_EFFECT], 0)} "
            f"| {guide.source} |"
        )
    lines += [
        "",
        "Cách đọc: tỉ lệ \"trái khuyến cáo\" cao ở một yếu tố là dấu hiệu mô hình học từ đặc thù của bộ dữ "
        "liệu (hoặc từ tương tác với yếu tố khác) chứ không phải từ quan hệ y khoa trực tiếp; ứng dụng hiển "
        "thị nhãn này cho từng dự đoán để người dùng không hiểu nhầm.",
        "",
        "## 5. Ví dụ cục bộ và đối chứng SHAP - LIME - Anchor",
        "",
    ]
    for name, entry in examples.items():
        shap_part = entry["shap"]
        lines += [
            f"### {name}",
            "",
            f"Nguy cơ ước tính **{pct(shap_part['predicted_risk'])}** "
            f"(mức nền {pct(shap_part['reference_average_risk'])}).",
            "",
            "- **SHAP (3 yếu tố mạnh nhất):** " + "; ".join(
                f"{c['label']} = {c['value']} ({signed_pp(c['contribution'])} điểm %)"
                for c in shap_part["contributions"][:3]
            ) + ".",
        ]
        if "lime" in entry:
            lines.append("- **LIME (3 điều kiện mạnh nhất):** " + "; ".join(
                f"{row['Điều kiện']} ({row['Trọng số LIME']:+.3f})" for row in entry["lime"][:3]) + ".")
        if "anchor" in entry:
            anchor = entry["anchor"]
            rule = " VÀ ".join(anchor["rule"]) or "(không cần điều kiện nào)"
            lines.append(
                f"- **Anchor:** NẾU {rule} THÌ mô hình xếp \"{anchor['decision']}\" "
                f"(độ chính xác {pct(anchor['precision'], 0)}, độ phủ {pct(anchor['coverage'], 0)})."
            )
        lines.append("")
    lines += [
        "![Ví dụ giải thích cục bộ](figures/15_local_explanation.png)",
        "",
        "## 6. Giới hạn của lời giải thích",
        "",
        "- SHAP giải thích **mô hình**, không giải thích **cơ thể người**: đóng góp lớn không có nghĩa là "
        "nguyên nhân gây bệnh.",
        "- SHAP can thiệp giả định các yếu tố độc lập khi thay thế giá trị; với các biến tương quan mạnh "
        "(tuổi - hôn nhân - công việc) tác động có thể được chia sẻ giữa chúng.",
        "- LIME và Anchor phụ thuộc vào lấy mẫu ngẫu nhiên; kết quả dao động nhẹ giữa các lần chạy và chỉ "
        "dùng để đối chứng.",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def run() -> dict[str, Any]:
    config.ensure_dirs()
    engine = PredictionEngine.load()
    test = pd.read_csv(config.PROCESSED_DIR / "test.csv")
    frame = coerce_frame(test.drop(columns=[TARGET]))
    explainer = engine.explainer
    if explainer.method != TREE_SHAP and len(frame) > PERMUTATION_SAMPLE:
        frame = frame.sample(PERMUTATION_SAMPLE, random_state=config.RANDOM_STATE).reset_index(drop=True)
    print(f"[Giải thích] {METHOD_LABELS[explainer.method]} trên {len(frame)} hồ sơ kiểm thử...")

    values, base = explainer.shap_values(frame)
    gap = float(np.abs(values.sum(axis=1) + base - engine.predict_proba_frame(frame)).max())
    importance = global_importance(values)
    concordance = concordance_summary(frame, values)
    examples = local_examples(engine)

    tables, figures = config.TABLES_DIR, config.FIGURES_DIR
    importance.to_csv(tables / "shap_global_importance.csv", index=False)
    concordance.to_csv(tables / "shap_guideline_concordance.csv", index=False)
    (tables / "local_explanation_examples.json").write_text(
        json.dumps(examples, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    plot_importance(importance, figures / "13_shap_importance.png")
    plot_dependence(frame, values, figures / "14_shap_dependence.png")
    example_name = list(SAMPLE_PROFILES)[1]
    explanation = engine.explain(SAMPLE_PROFILES[example_name])
    plot_local(explanation, f"Vì sao mô hình ước tính {pct(explanation.probability)}? ({example_name})",
               figures / "15_local_explanation.png")
    write_report(engine, importance, concordance, examples, gap, len(frame))
    print(f"[Giải thích] Sai lệch cộng tính lớn nhất: {gap:.2e} -> {REPORT_PATH.relative_to(config.PROJECT_ROOT)}")
    return {"method": explainer.method, "additivity_gap": gap, "importance": importance}
