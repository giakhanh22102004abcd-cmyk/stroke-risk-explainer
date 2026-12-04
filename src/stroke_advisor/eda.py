"""Giai đoạn 0a - Phân tích khám phá dữ liệu (EDA).

Mỗi hàm trả lời một câu hỏi cụ thể và trả về một bảng "gọn" (tidy) có thể lưu
thẳng ra CSV. Hàm :func:`run` chạy toàn bộ và ghi kết quả vào ``reports/``.
"""

from __future__ import annotations

from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import config, data, viz
from .formatting import pct, vi_number
from .schema import BINARY_FEATURES, FEATURES, NUMERIC_FEATURES, TARGET

CATEGORICAL = [name for name, f in FEATURES.items() if f.kind == "categorical"]
AGE_BINS = [0, 18, 30, 40, 50, 60, 70, 83]
AGE_LABELS = ["0-17", "18-29", "30-39", "40-49", "50-59", "60-69", "70+"]


# --- Bảng số liệu ------------------------------------------------------------
def target_distribution(dataset: pd.DataFrame) -> pd.DataFrame:
    counts = dataset[TARGET].value_counts().sort_index()
    return pd.DataFrame(
        {
            "label": ["Không đột quỵ", "Đột quỵ"],
            "count": counts.to_numpy(),
            "percent": (counts / counts.sum() * 100).round(2).to_numpy(),
        },
        index=pd.Index([0, 1], name=TARGET),
    )


def numeric_summary(dataset: pd.DataFrame) -> pd.DataFrame:
    return dataset[NUMERIC_FEATURES].describe().T.round(2).rename_axis("feature")


def numeric_by_stroke(dataset: pd.DataFrame) -> pd.DataFrame:
    """Trung bình / trung vị của biến số theo nhãn."""
    table = dataset.groupby(TARGET)[NUMERIC_FEATURES].agg(["mean", "median"]).round(2)
    tidy = table.stack(level=0, future_stack=True).rename_axis([TARGET, "feature"]).reset_index()
    return tidy.sort_values(["feature", TARGET]).reset_index(drop=True)


def categorical_stroke_rates(dataset: pd.DataFrame) -> pd.DataFrame:
    """Tỉ lệ đột quỵ theo từng giá trị của biến phân loại (một dòng = một giá trị)."""
    rows = []
    for name in CATEGORICAL:
        feature = FEATURES[name]
        grouped = dataset.groupby(name)[TARGET].agg(["size", "sum"])
        for value in feature.values:
            if value not in grouped.index:
                continue
            count, strokes = int(grouped.loc[value, "size"]), int(grouped.loc[value, "sum"])
            rows.append(
                {
                    "feature": name,
                    "feature_label": feature.label,
                    "category": value,
                    "category_label": feature.options[value],
                    "count": count,
                    "strokes": strokes,
                    "stroke_rate_percent": round(strokes / count * 100, 2),
                }
            )
    return pd.DataFrame(rows)


def age_band_stroke_rates(dataset: pd.DataFrame) -> pd.DataFrame:
    bands = pd.cut(dataset["age"], bins=AGE_BINS, labels=AGE_LABELS, right=False)
    table = dataset.groupby(bands, observed=False)[TARGET].agg(count="size", strokes="sum")
    table["stroke_rate_percent"] = (table["strokes"] / table["count"] * 100).round(2)
    return table.rename_axis("age_band").reset_index()


def bmi_missing_vs_stroke(dataset: pd.DataFrame) -> pd.DataFrame:
    """Giá trị BMI bị thiếu có ngẫu nhiên không? (Không: nhóm thiếu có tỉ lệ đột quỵ cao hơn hẳn.)"""
    status = np.where(dataset["bmi"].isna(), "Thiếu BMI", "Có BMI")
    table = dataset.groupby(status)[TARGET].agg(count="size", strokes="sum")
    table["stroke_rate_percent"] = (table["strokes"] / table["count"] * 100).round(2)
    return table.rename_axis("bmi_status").reset_index()


def correlations(dataset: pd.DataFrame) -> pd.DataFrame:
    """Tương quan hạng Spearman giữa các biến số, biến nhị phân và nhãn."""
    columns = NUMERIC_FEATURES + BINARY_FEATURES + [TARGET]
    return dataset[columns].corr(method="spearman").round(3)


# --- Biểu đồ -----------------------------------------------------------------
def plot_target_distribution(table: pd.DataFrame, path) -> None:
    viz.apply_style()
    fig, ax = plt.subplots(figsize=(6.4, 2.1))
    ax.set_xlim(0, table["count"].max() * 1.3)
    ax.set_ylim(-0.6, 1.6)
    bars = ax.barh([1, 0], table["count"], height=viz.bar_height(ax),
                   color=[viz.NO_STROKE, viz.STROKE], zorder=2)
    for position, (_, row) in zip([1, 0], table.iterrows()):
        ax.text(row["count"] + table["count"].max() * 0.015, position,
                f"{row['count']:,}".replace(",", ".") + f"  ({vi_number(row['percent'], 1)}%)",
                va="center", fontsize=9.5, color=viz.INK)
    ax.set_yticks([1, 0], table["label"])
    ax.grid(axis="y", visible=False)
    ax.set(xlabel="Số hồ sơ", title="Phân bố nhãn: dữ liệu mất cân bằng mạnh")
    viz.round_bar_ends(ax, bars)
    viz.save(fig, path)


def plot_numeric_distributions(dataset: pd.DataFrame, path) -> None:
    """Phân bố chuẩn hoá của biến số theo nhãn (mỗi nhóm có diện tích bằng 1)."""
    viz.apply_style()
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
    groups = {"Không đột quỵ": (0, viz.NO_STROKE), "Đột quỵ": (1, viz.STROKE)}
    for ax, name in zip(axes, NUMERIC_FEATURES):
        feature = FEATURES[name]
        values = dataset[name].dropna()
        bins = np.linspace(values.min(), values.quantile(0.995), 26)
        for label, (target, color) in groups.items():
            subset = dataset.loc[dataset[TARGET] == target, name].dropna()
            density, edges = np.histogram(subset, bins=bins, density=True)
            centers = (edges[:-1] + edges[1:]) / 2
            ax.plot(centers, density, color=color, label=label)
            ax.fill_between(centers, density, color=color, alpha=0.10, linewidth=0)
        ax.set_ylim(bottom=0)
        ax.set_yticks([])
        ax.grid(axis="y", visible=False)
        ax.set(xlabel=f"{feature.label} ({feature.unit})", title=feature.label)
    axes[0].set_ylabel("Mật độ (chuẩn hoá theo từng nhóm)")
    axes[0].legend(loc="upper left")
    fig.tight_layout()
    viz.save(fig, path)


def plot_categorical_rates(rates: pd.DataFrame, overall_percent: float, path) -> None:
    """Tỉ lệ đột quỵ theo nhóm; đường dọc là tỉ lệ chung để so sánh."""
    viz.apply_style()
    # Hàng trên: 5 biến có 2 giá trị; hàng dưới: 2 biến có nhiều giá trị hơn.
    top = ["gender", "hypertension", "heart_disease", "ever_married", "Residence_type"]
    fig = plt.figure(figsize=(13.5, 5.4), layout="constrained")
    grid = fig.add_gridspec(2, 10, height_ratios=[2.8, 5.0])
    axes = {name: fig.add_subplot(grid[0, 2 * i: 2 * i + 2]) for i, name in enumerate(top)}
    axes["work_type"] = fig.add_subplot(grid[1, 0:4])
    axes["smoking_status"] = fig.add_subplot(grid[1, 4:8])
    note = fig.add_subplot(grid[1, 8:10])
    limit = rates["stroke_rate_percent"].max() * 1.3
    drawn = []
    for name, ax in axes.items():
        subset = rates[rates["feature"] == name].sort_values("stroke_rate_percent")
        positions = np.arange(len(subset))
        ax.set_xlim(0, limit)
        ax.set_ylim(-0.6, len(subset) - 0.4)
        bars = ax.barh(positions, subset["stroke_rate_percent"], height=0.36, color=viz.ACCENT, zorder=2)
        ax.axvline(overall_percent, color=viz.INK_MUTED, linewidth=1, zorder=1)
        for position, (_, row) in zip(positions, subset.iterrows()):
            ax.text(row["stroke_rate_percent"] + limit * 0.025, position,
                    f"{vi_number(row['stroke_rate_percent'], 1)}%", va="center", fontsize=8.5,
                    color=viz.INK, bbox=viz.label_box(), zorder=3)
        ax.set_yticks(positions, subset["category_label"])
        ax.grid(axis="y", visible=False)
        ax.set_title(subset["feature_label"].iloc[0])
        ax.set_xticks([0, 5, 10, 15], ["0%", "5%", "10%", "15%"])
        drawn.append((ax, bars))
    note.axis("off")
    note.text(0.05, 0.95, f"Đường dọc: tỉ lệ đột quỵ chung\ncủa toàn bộ dữ liệu "
              f"({vi_number(overall_percent, 1)}%).", transform=note.transAxes, fontsize=9,
              color=viz.INK_MUTED, va="top")
    fig.suptitle("Tỉ lệ đột quỵ theo từng nhóm", x=0.01, ha="left", fontsize=12, fontweight="semibold")
    for ax, bars in drawn:
        viz.round_bar_ends(ax, bars)
    viz.save(fig, path)


def plot_age_bands(table: pd.DataFrame, overall_percent: float, path) -> None:
    viz.apply_style()
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    positions = np.arange(len(table))
    ax.set_ylim(0, table["stroke_rate_percent"].max() * 1.2)
    ax.set_xlim(-0.6, len(table) - 0.4)
    bars = ax.bar(positions, table["stroke_rate_percent"],
                  width=viz.bar_height(ax, pixels=24, horizontal=False), color=viz.ACCENT, zorder=2)
    ax.axhline(overall_percent, color=viz.INK_MUTED, linewidth=1, zorder=1)
    ax.text(-0.5, overall_percent + 0.35, f"Tỉ lệ chung {vi_number(overall_percent, 1)}%",
            fontsize=8.5, color=viz.INK_MUTED)
    for position, (_, row) in zip(positions, table.iterrows()):
        ax.text(position, row["stroke_rate_percent"] + 0.35,
                f"{vi_number(row['stroke_rate_percent'], 1)}%", ha="center", fontsize=8.5,
                color=viz.INK)
    ax.set_xticks(positions, table["age_band"])
    ax.grid(axis="x", visible=False)
    ticks = np.arange(0, table["stroke_rate_percent"].max() * 1.2, 5)
    ax.set_yticks(ticks, [f"{t:.0f}%" for t in ticks])
    ax.set(xlabel="Nhóm tuổi", ylabel="Tỉ lệ đột quỵ",
           title="Tuổi là yếu tố chi phối: tỉ lệ đột quỵ tăng dốc sau 50 tuổi")
    viz.round_bar_ends(ax, bars, horizontal=False)
    viz.save(fig, path)


def plot_correlations(matrix: pd.DataFrame, path) -> None:
    viz.apply_style()
    labels = [FEATURES[name].label if name in FEATURES else "Đột quỵ (nhãn)" for name in matrix.columns]
    labels = [label.replace(" (BMI)", "").replace("Chỉ số khối cơ thể", "BMI") for label in labels]
    fig, ax = plt.subplots(figsize=(6.2, 5.2))
    image = ax.imshow(matrix.to_numpy(), cmap=viz.DIVERGING_CMAP, vmin=-1, vmax=1)
    for (i, j), value in np.ndenumerate(matrix.to_numpy()):
        ax.text(j, i, vi_number(value, 2), ha="center", va="center", fontsize=8.5,
                color=viz.SURFACE if abs(value) > 0.7 else viz.INK)
    ax.set_xticks(range(len(labels)), labels, rotation=35, ha="right")
    ax.set_yticks(range(len(labels)), labels)
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    bar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    bar.outline.set_visible(False)
    bar.set_label("Tương quan hạng Spearman")
    ax.set_title("Tương quan giữa các biến số và nhãn")
    viz.save(fig, path)


# --- Chạy toàn bộ ------------------------------------------------------------
def run() -> dict[str, Any]:
    """Chạy EDA, ghi bảng vào ``reports/tables`` và hình vào ``reports/figures``."""
    config.ensure_dirs()
    raw = data.load_raw()
    dataset = data.clean(raw)
    tables, figures = config.TABLES_DIR, config.FIGURES_DIR

    quality = data.quality_report(raw)
    target = target_distribution(dataset)
    rates = categorical_stroke_rates(dataset)
    ages = age_band_stroke_rates(dataset)
    bmi_missing = bmi_missing_vs_stroke(dataset)
    corr = correlations(dataset)
    overall = float(dataset[TARGET].mean() * 100)

    quality.to_csv(tables / "eda_data_quality.csv")
    target.to_csv(tables / "eda_target_distribution.csv")
    numeric_summary(dataset).to_csv(tables / "eda_numeric_summary.csv")
    numeric_by_stroke(dataset).to_csv(tables / "eda_numeric_by_stroke.csv", index=False)
    rates.to_csv(tables / "eda_categorical_stroke_rates.csv", index=False)
    ages.to_csv(tables / "eda_age_band_stroke_rates.csv", index=False)
    bmi_missing.to_csv(tables / "eda_bmi_missing_vs_stroke.csv", index=False)
    corr.to_csv(tables / "eda_correlations.csv")

    plot_target_distribution(target, figures / "01_target_distribution.png")
    plot_numeric_distributions(dataset, figures / "02_numeric_distributions.png")
    plot_categorical_rates(rates, overall, figures / "03_stroke_rate_by_category.png")
    plot_age_bands(ages, overall, figures / "04_stroke_rate_by_age.png")
    plot_correlations(corr, figures / "05_correlations.png")

    summary = {
        "raw_rows": int(len(raw)),
        "rows": int(len(dataset)),
        "dropped_rows": int(len(raw) - len(dataset)),
        "strokes": int(dataset[TARGET].sum()),
        "stroke_rate_percent": round(overall, 2),
        "imbalance_ratio": round(float((dataset[TARGET] == 0).sum() / dataset[TARGET].sum()), 1),
        "bmi_missing": int(dataset["bmi"].isna().sum()),
        "bmi_missing_stroke_rate_percent": float(
            bmi_missing.loc[bmi_missing["bmi_status"] == "Thiếu BMI", "stroke_rate_percent"].iloc[0]
        ),
        "smoking_unknown": int((dataset["smoking_status"] == "Unknown").sum()),
    }
    print(
        f"[EDA] {vi_number(summary['rows'], 0)} hồ sơ sau làm sạch (bỏ {summary['dropped_rows']}), "
        f"{summary['strokes']} ca đột quỵ = {pct(overall / 100, 2)}; "
        f"tỉ lệ mất cân bằng 1:{summary['imbalance_ratio']}."
    )
    return summary
