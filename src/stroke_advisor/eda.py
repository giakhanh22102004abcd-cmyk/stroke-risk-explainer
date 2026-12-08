"""Giai đoạn 0b - Phân tích khám phá dữ liệu (EDA) trên bộ dữ liệu 2.0 (CDC SMART BRFSS × EPA AQS).

Mỗi hàm trả lời một câu hỏi cụ thể và trả về một bảng "gọn" (tidy) có thể lưu thẳng ra CSV. Hàm :func:`run` chạy
toàn bộ, ghi bảng vào ``reports/tables/eda_*.csv``, hình ``01``-``05`` vào ``reports/figures`` và một báo cáo ngắn
``reports/eda_report.md``.

Hai nguyên tắc chi phối mọi bảng ở đây:

* **EDA chỉ mô tả các năm phát triển (2019, 2021, 2023).** Năm 2025 là tập kiểm định ngoài: nó chỉ xuất hiện ở
  bảng luồng dữ liệu và bảng tỉ lệ theo năm, không được phép ảnh hưởng tới bất kỳ quyết định mô hình nào.
* **Môi trường là số đo cấp vùng đô thị.** Mọi người trong cùng một vùng và cùng năm khảo sát mang cùng một giá
  trị, nên phân bố của các chỉ số môi trường được mô tả trên đơn vị *vùng × năm*, không phải trên từng hồ sơ.

Nhãn là câu trả lời tự khai "đã từng được bác sĩ cho biết bị đột quỵ" trong một khảo sát cắt ngang: mọi con số ở
đây là *tỉ lệ hiện mắc* và *mối liên hệ thô*, không phải nguy cơ mắc mới và không phải quan hệ nhân quả.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Callable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter, MaxNLocator

from . import config, data, guidelines, viz
from .formatting import vi_number
from .schema import ENVIRONMENT_FEATURES, FEATURES, GROUP_COLUMN, NUMERIC_FEATURES, TARGET, YEAR_COLUMN

Logger = Callable[[str], None]

REPORT_PATH = config.REPORTS_DIR / "eda_report.md"
FLOW_PATH = config.TABLES_DIR / "dataset_flow.json"   # do sources.build() ghi khi dựng bộ dữ liệu
FAST_ROWS = 60_000                                    # chế độ nhanh: mẫu con ngẫu nhiên, chỉ để chạy thử

CATEGORICAL = [name for name, f in FEATURES.items() if f.kind == "categorical"]
# Tuổi trong dữ liệu bị chặn ở 80 (mọi tuổi từ 80 trở lên mang giá trị 80), nên nhóm cuối là "80+".
AGE_BINS = [18, 30, 40, 50, 60, 70, 80, 200]
AGE_LABELS = ["18-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+"]
PM25_GROUPS = 5                                       # ngũ phân vị của PM2.5

ROLE_DEV, ROLE_TEST = "Phát triển", "Kiểm định ngoài"
GENDER_ALL = "all"
_GENDER_LABELS = {"Female": "Nữ", "Male": "Nam", GENDER_ALL: "Cả hai giới"}
_GENDER_COLORS = {"Female": viz.SERIES[6], "Male": viz.SERIES[2]}   # không dùng cặp xanh/cam dành cho nhãn
# Mốc tham chiếu vẽ trên phân bố của các chỉ số môi trường (nguồn: guidelines.py).
_REFERENCES = {
    "pm25": ((guidelines.PM25_WHO, "WHO"), (guidelines.PM25_EPA, "EPA")),
    "no2": ((guidelines.NO2_WHO, "WHO"),),
}


def _say(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def _role(year: int) -> str:
    if year in config.DEV_YEARS:
        return ROLE_DEV
    return ROLE_TEST if year == config.TEST_YEAR else "Khác"


def _rate(strokes, count) -> Any:
    """Tỉ lệ phần trăm, làm tròn 2 chữ số (NaN nếu nhóm rỗng)."""
    return (strokes / count * 100).round(2)


def _age_bands(ages: pd.Series) -> pd.Series:
    return pd.cut(ages, bins=AGE_BINS, labels=AGE_LABELS, right=False)


# --- Bảng số liệu: luồng dữ liệu và nhãn ---------------------------------------
def dataset_flow(path: Path | str = FLOW_PATH) -> pd.DataFrame:
    """Số hồ sơ còn lại sau từng bước chọn, theo năm khảo sát (đọc ``dataset_flow.json``).

    ``raw``: người trả lời trong tệp SMART BRFSS; ``stroke_answered``: có trả lời câu hỏi về đột quỵ;
    ``core_complete``: đủ các trường bắt buộc - đây là số hồ sơ được giữ trong bộ dữ liệu; ``with_pm25``: trong
    đó, số hồ sơ thuộc vùng có số đo PM2.5. Trả về bảng rỗng nếu chưa dựng bộ dữ liệu trên máy này.
    """
    columns = ["year", "role", "raw", "stroke_answered", "core_complete", "with_pm25", "strokes", "mmsa",
               "kept_percent", "pm25_coverage_percent", "stroke_rate_percent"]
    try:
        flow = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return pd.DataFrame(columns=columns)
    rows = []
    for year, steps in sorted(flow.items()):
        kept = steps["core_complete"]
        rows.append({
            "year": int(year), "role": _role(int(year)),
            **{key: int(steps[key]) for key in ("raw", "stroke_answered", "core_complete", "with_pm25", "strokes", "mmsa")},
            "kept_percent": round(kept / steps["raw"] * 100, 2),
            "pm25_coverage_percent": round(steps["with_pm25"] / kept * 100, 2),
            "stroke_rate_percent": round(steps["strokes"] / kept * 100, 2),
        })
    return pd.DataFrame(rows, columns=columns)


def prevalence_by_year(dataset: pd.DataFrame) -> pd.DataFrame:
    """Tỉ lệ từng đột quỵ theo năm khảo sát - bảng duy nhất của EDA có mặt năm kiểm định ngoài.

    ``weighted_rate_percent`` dùng trọng số khảo sát của BRFSS (ước lượng cho dân số của các vùng đô thị được
    khảo sát); mô hình học trên hồ sơ không trọng số, nên cột không trọng số mới là "tỉ lệ nền" của mô hình.
    Tuổi trung bình có và không có trọng số được đặt cạnh nhau để thấy người trả lời lệch tuổi ra sao.
    """
    rows = []
    for year, part in dataset.groupby(YEAR_COLUMN, sort=True):
        weights = part["weight"].to_numpy(dtype=float)
        valid = np.isfinite(weights) & (weights > 0)
        weighted = np.average(part[TARGET].to_numpy(dtype=float)[valid], weights=weights[valid]) if valid.any() else np.nan
        weighted_age = np.average(part["age"].to_numpy(dtype=float)[valid], weights=weights[valid]) if valid.any() else np.nan
        rows.append({
            "year": int(year), "role": _role(int(year)), "n": int(len(part)), "strokes": int(part[TARGET].sum()),
            "stroke_rate_percent": round(float(part[TARGET].mean() * 100), 2),
            "weighted_rate_percent": round(float(weighted * 100), 2),
            "areas": int(part[GROUP_COLUMN].nunique()),
            "mean_age": round(float(part["age"].mean()), 1),
            "weighted_mean_age": round(float(weighted_age), 1),
        })
    return pd.DataFrame(rows)


def target_distribution(dataset: pd.DataFrame) -> pd.DataFrame:
    counts = dataset[TARGET].value_counts().reindex([0, 1], fill_value=0)
    return pd.DataFrame(
        {
            "label": ["Chưa từng đột quỵ", "Từng đột quỵ"],
            "count": counts.to_numpy(),
            "percent": (counts / counts.sum() * 100).round(2).to_numpy(),
        },
        index=pd.Index([0, 1], name=TARGET),
    )


# --- Bảng số liệu: yếu tố cá nhân ------------------------------------------------
def numeric_summary(dataset: pd.DataFrame) -> pd.DataFrame:
    """Thống kê mô tả của biến số *trên từng hồ sơ*, kèm tỉ lệ thiếu và số giá trị ngoài miền của lược đồ.

    Lưu ý khi đọc dòng của các chỉ số môi trường: ở mức hồ sơ, vùng đông người trả lời được tính nhiều lần.
    Phân bố giữa các vùng nằm ở :func:`environment_summary`.
    """
    table = dataset[NUMERIC_FEATURES].astype(float).describe().T.round(2)
    table.insert(0, "label", [FEATURES[name].label for name in table.index])
    table["missing_percent"] = (dataset[NUMERIC_FEATURES].isna().mean() * 100).round(2)
    table["schema_min"] = [FEATURES[name].minimum for name in table.index]
    table["schema_max"] = [FEATURES[name].maximum for name in table.index]
    table["outside_schema_range"] = [
        int(((dataset[name] < FEATURES[name].minimum) | (dataset[name] > FEATURES[name].maximum)).sum())
        for name in table.index
    ]
    return table.rename_axis("feature")


def numeric_by_stroke(dataset: pd.DataFrame) -> pd.DataFrame:
    """Trung bình / trung vị của biến số theo nhãn (so sánh thô, chưa hiệu chỉnh gì)."""
    table = dataset.groupby(TARGET)[NUMERIC_FEATURES].agg(["mean", "median"]).round(2)
    tidy = table.stack(level=0, future_stack=True).rename_axis([TARGET, "feature"]).reset_index()
    return tidy.sort_values(["feature", TARGET]).reset_index(drop=True)


def categorical_stroke_rates(dataset: pd.DataFrame) -> pd.DataFrame:
    """Tỉ lệ từng đột quỵ theo từng giá trị của mọi biến phân loại (một dòng = một giá trị, theo thứ tự lược đồ)."""
    rows = []
    for name in CATEGORICAL:
        feature = FEATURES[name]
        grouped = dataset.groupby(name, observed=True)[TARGET].agg(["size", "sum"])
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
                    "share_percent": round(count / len(dataset) * 100, 2),
                    "strokes": strokes,
                    "stroke_rate_percent": round(strokes / count * 100, 2),
                }
            )
    return pd.DataFrame(rows)


def age_sex_stroke_rates(dataset: pd.DataFrame) -> pd.DataFrame:
    """Tỉ lệ từng đột quỵ theo nhóm tuổi và giới (kèm dòng gộp cả hai giới cho mỗi nhóm tuổi)."""
    frame = pd.DataFrame({"age_band": _age_bands(dataset["age"]), "gender": dataset["gender"].astype(str),
                          TARGET: dataset[TARGET].to_numpy()})
    by_sex = frame.groupby(["age_band", "gender"], observed=False)[TARGET].agg(count="size", strokes="sum").reset_index()
    both = frame.groupby("age_band", observed=False)[TARGET].agg(count="size", strokes="sum").reset_index()
    both["gender"] = GENDER_ALL
    table = pd.concat([by_sex, both], ignore_index=True)
    table["gender_label"] = table["gender"].map(_GENDER_LABELS)
    table["stroke_rate_percent"] = _rate(table["strokes"], table["count"].where(table["count"] > 0))
    return table[["age_band", "gender", "gender_label", "count", "strokes", "stroke_rate_percent"]]


def missingness_vs_stroke(dataset: pd.DataFrame) -> pd.DataFrame:
    """Việc thiếu một giá trị có ngẫu nhiên không? So tỉ lệ đột quỵ giữa nhóm thiếu và nhóm có giá trị.

    Xét mọi biến số được phép bỏ trống (BMI, năm chỉ số môi trường) và mọi biến phân loại có mức "Không rõ".
    Chỉ là so sánh thô: nhóm thiếu có thể khác về tuổi, vùng sống... chứ không riêng gì việc thiếu.
    """
    rows = []
    for name, feature in FEATURES.items():
        if feature.kind == "numeric" and feature.nullable:
            missing, labels = dataset[name].isna(), ("Thiếu", "Có giá trị")
        elif feature.kind == "categorical" and feature.blank is not None:
            missing, labels = dataset[name] == feature.blank, ("Không rõ", "Có trả lời")
        else:
            continue
        for flag, status in ((True, labels[0]), (False, labels[1])):
            part = dataset.loc[missing == flag, TARGET]
            rows.append({
                "feature": name, "label": feature.label, "status": status, "missing": flag, "count": int(len(part)),
                "share_percent": round(len(part) / len(dataset) * 100, 2), "strokes": int(part.sum()),
                "stroke_rate_percent": round(float(part.mean() * 100), 2) if len(part) else np.nan,
            })
    return pd.DataFrame(rows)


# --- Bảng số liệu: môi trường (cấp vùng) -----------------------------------------
def environment_by_area(dataset: pd.DataFrame) -> pd.DataFrame:
    """Một dòng cho mỗi *vùng đô thị × năm khảo sát*: năm chỉ số môi trường, số hồ sơ, tuổi trung bình, tỉ lệ thô.

    Các chỉ số môi trường là hằng số trong một vùng × năm (trung bình 3 năm liền trước năm khảo sát).
    """
    grouped = dataset.groupby([GROUP_COLUMN, YEAR_COLUMN], observed=True, sort=True)
    table = grouped[ENVIRONMENT_FEATURES].first().astype(float)
    table["n"] = grouped.size()
    table["strokes"] = grouped[TARGET].sum().astype(int)
    table["mean_age"] = grouped["age"].mean().round(2)
    table["stroke_rate_percent"] = _rate(table["strokes"], table["n"])
    return table.reset_index()


def environment_summary(area: pd.DataFrame) -> pd.DataFrame:
    """Phân bố của từng chỉ số môi trường *giữa các vùng × năm* (mỗi vùng × năm tính một lần).

    Với PM2.5 và NO2 có thêm tỉ lệ vùng × năm vượt hai mốc tham chiếu của ``guidelines.py`` (WHO 2021; chuẩn
    năm của EPA cho PM2.5, mục tiêu tạm thời 3 của WHO cho NO2).
    """
    references = {"pm25": (guidelines.PM25_WHO, guidelines.PM25_EPA), "no2": (guidelines.NO2_WHO, guidelines.NO2_HIGH)}

    def share_from(values: pd.Series, mark: float) -> float:
        """Tỉ lệ % vùng × năm có giá trị từ mốc ``mark`` trở lên (NaN nếu chỉ số không có mốc tham chiếu)."""
        return round(float((values >= mark).mean() * 100), 1) if len(values) and not np.isnan(mark) else np.nan

    rows = []
    for name in ENVIRONMENT_FEATURES:
        values = area[name].dropna().astype(float)
        low, high = references.get(name, (np.nan, np.nan))
        points = values.quantile([0.0, 0.25, 0.5, 0.75, 1.0]).round(2).tolist() if len(values) else [np.nan] * 5
        rows.append({
            "feature": name, "label": FEATURES[name].label, "unit": FEATURES[name].unit,
            "area_years": int(len(values)), "missing_area_years": int(area[name].isna().sum()),
            **dict(zip(("min", "p25", "median", "p75", "max"), points)),
            "reference_low": low, "reference_high": high,
            "above_reference_low_percent": share_from(values, low),
            "above_reference_high_percent": share_from(values, high),
        })
    return pd.DataFrame(rows).set_index("feature")


def pm25_quintiles(dataset: pd.DataFrame) -> pd.DataFrame:
    """Tỉ lệ đột quỵ *thô* theo ngũ phân vị PM2.5, đặt cạnh tuổi trung bình của từng nhóm.

    Mục đích là làm lộ yếu tố gây nhiễu, không phải ước lượng tác động của bụi mịn: các vùng khác nhau về cơ
    cấu tuổi (và nhiều thứ không đo được). ``age_standardised_rate_percent`` là tỉ lệ sau khi chuẩn hoá trực
    tiếp theo cơ cấu tuổi chung của các hồ sơ có số đo PM2.5 - nó chỉ gỡ được *một* yếu tố gây nhiễu là tuổi.
    Người cùng vùng × năm có cùng PM2.5 nên luôn nằm cùng một nhóm; các nhóm vì thế không bằng nhau tuyệt đối.
    """
    known = dataset.loc[dataset["pm25"].notna(), ["pm25", "age", TARGET, GROUP_COLUMN]].copy()
    if known.empty:
        return pd.DataFrame(columns=["quintile", "pm25_min", "pm25_max", "n", "areas", "strokes", "stroke_rate_percent",
                                     "mean_age", "share_65_plus_percent", "age_standardised_rate_percent"])
    known["group"] = pd.qcut(known["pm25"], PM25_GROUPS, labels=False, duplicates="drop")
    known["age_band"] = _age_bands(known["age"])
    standard = known["age_band"].value_counts(normalize=True)          # cơ cấu tuổi chuẩn
    rows = []
    for group, part in known.groupby("group", sort=True):
        by_band = part.groupby("age_band", observed=True)[TARGET].mean()
        weights = standard.reindex(by_band.index)
        rows.append({
            "quintile": f"Q{int(group) + 1}",
            "pm25_min": round(float(part["pm25"].min()), 2), "pm25_max": round(float(part["pm25"].max()), 2),
            "n": int(len(part)), "areas": int(part[GROUP_COLUMN].nunique()), "strokes": int(part[TARGET].sum()),
            "stroke_rate_percent": round(float(part[TARGET].mean() * 100), 2),
            "mean_age": round(float(part["age"].mean()), 1),
            "share_65_plus_percent": round(float((part["age"] >= 65).mean() * 100), 1),
            "age_standardised_rate_percent": round(float((by_band * weights).sum() / weights.sum() * 100), 2),
        })
    return pd.DataFrame(rows)


def environment_correlations(area: pd.DataFrame) -> pd.DataFrame:
    """Tương quan hạng Spearman giữa năm chỉ số môi trường và tuổi trung bình của người trả lời, ở cấp vùng × năm."""
    return area[ENVIRONMENT_FEATURES + ["mean_age"]].astype(float).corr(method="spearman").round(3)


# --- Biểu đồ -----------------------------------------------------------------
def _percent_axis(ax, axis: str = "y", digits: int = 0) -> None:
    formatter = FuncFormatter(lambda value, _: f"{vi_number(value, digits)}%")
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(formatter)


def _short(label: str) -> str:
    return label.replace("Chỉ số khối cơ thể (BMI)", "BMI").replace("Nhiệt độ trung bình năm", "Nhiệt độ")


def plot_prevalence_by_year(table: pd.DataFrame, path) -> None:
    """Tỉ lệ từng đột quỵ theo năm khảo sát; năm kiểm định ngoài được tô màu trung tính."""
    viz.apply_style()
    fig, ax = plt.subplots(figsize=(6.6, 3.8))
    positions = np.arange(len(table))
    top = float(table["stroke_rate_percent"].max())
    ax.set_xlim(-0.6, len(table) - 0.4)
    ax.set_ylim(0, top * 1.25)
    colors = [viz.ACCENT if role == ROLE_DEV else viz.INK_MUTED for role in table["role"]]
    bars = ax.bar(positions, table["stroke_rate_percent"], width=viz.bar_height(ax, pixels=30, horizontal=False),
                  color=colors, zorder=2)
    for position, (_, row) in zip(positions, table.iterrows()):
        ax.text(position, row["stroke_rate_percent"] + top * 0.03, f"{vi_number(row['stroke_rate_percent'], 2)}%",
                ha="center", fontsize=9.5, color=viz.INK)
    ax.set_xticks(positions, [f"{int(row['year'])}\n{row['role']}\n{vi_number(row['n'], 0)} hồ sơ"
                              for _, row in table.iterrows()])
    ax.grid(axis="x", visible=False)
    _percent_axis(ax)
    ax.set(ylabel="Tỉ lệ từng được chẩn đoán đột quỵ (tự khai)", title="Tỉ lệ từng đột quỵ theo năm khảo sát")
    viz.round_bar_ends(ax, bars, horizontal=False)
    viz.save(fig, path)


def plot_categorical_rates(rates: pd.DataFrame, overall_percent: float, path) -> None:
    """Tỉ lệ từng đột quỵ theo từng mức của mọi biến phân loại; đường dọc là tỉ lệ chung để so sánh."""
    viz.apply_style()
    names = list(dict.fromkeys(rates["feature"]))
    columns = 4
    n_rows = math.ceil(len(names) / columns)
    slots = int(rates.groupby("feature").size().max())               # mọi ô có cùng số "khe" -> thanh dày như nhau
    fig, axes = plt.subplots(n_rows, columns, figsize=(13.5, 2.2 * n_rows + 0.7), layout="constrained", squeeze=False)
    limit = max(float(rates["stroke_rate_percent"].max()), overall_percent) * 1.28
    drawn = []
    for ax, name in zip(axes.ravel(), names):
        subset = rates[rates["feature"] == name].iloc[::-1]          # thứ tự lược đồ, đọc từ trên xuống
        positions = np.arange(len(subset)) + (slots - len(subset))
        ax.set_xlim(0, limit)
        ax.set_ylim(-0.6, slots - 0.4)
        bars = ax.barh(positions, subset["stroke_rate_percent"], height=0.46, color=viz.ACCENT, zorder=2)
        ax.axvline(overall_percent, color=viz.INK_MUTED, linewidth=1, zorder=1)
        for position, (_, row) in zip(positions, subset.iterrows()):
            ax.text(row["stroke_rate_percent"] + limit * 0.025, position, f"{vi_number(row['stroke_rate_percent'], 1)}%",
                    va="center", fontsize=8.5, color=viz.INK, bbox=viz.label_box(), zorder=3)
        ax.set_yticks(positions, subset["category_label"])
        ax.grid(axis="y", visible=False)
        ax.set_title(subset["feature_label"].iloc[0])
        _percent_axis(ax, "x")
        drawn.append((ax, bars))
    for ax in axes.ravel()[len(names):]:
        ax.axis("off")
    fig.suptitle(f"Tỉ lệ từng đột quỵ theo từng nhóm, dữ liệu phát triển (đường dọc: tỉ lệ chung "
                 f"{vi_number(overall_percent, 1)}%)", x=0.01, ha="left", fontsize=12, fontweight="semibold")
    for ax, bars in drawn:
        viz.round_bar_ends(ax, bars)
    viz.save(fig, path)


def plot_age_sex(table: pd.DataFrame, overall_percent: float, path) -> None:
    """Tỉ lệ từng đột quỵ theo nhóm tuổi, tách theo giới."""
    viz.apply_style()
    bands = list(dict.fromkeys(table["age_band"].astype(str)))
    positions = np.arange(len(bands))
    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    top = 0.0
    for gender, color in _GENDER_COLORS.items():
        part = table[table["gender"] == gender].assign(age_band=lambda t: t["age_band"].astype(str))
        values = part.set_index("age_band")["stroke_rate_percent"].reindex(bands).astype(float)
        if values.notna().sum() == 0:
            continue
        ax.plot(positions, values, color=color, marker="o", markersize=6.5, markeredgecolor=viz.SURFACE,
                markeredgewidth=1.4, label=_GENDER_LABELS[gender], zorder=3)
        top = max(top, float(values.max()))
    ax.axhline(overall_percent, color=viz.INK_MUTED, linewidth=1, zorder=1)
    ax.text(-0.4, overall_percent + top * 0.02, f"Tỉ lệ chung {vi_number(overall_percent, 1)}%", fontsize=8.5,
            color=viz.INK_MUTED, va="bottom")
    ax.set_xlim(-0.5, len(bands) - 0.5)
    ax.set_ylim(0, max(top, overall_percent) * 1.15)
    ax.set_xticks(positions, bands)
    ax.grid(axis="x", visible=False)
    _percent_axis(ax)
    ax.set(xlabel="Nhóm tuổi (80+ là mức gộp của dữ liệu)", ylabel="Tỉ lệ từng đột quỵ",
           title="Tỉ lệ từng đột quỵ theo nhóm tuổi và giới, dữ liệu phát triển")
    ax.legend(loc="upper left")
    viz.save(fig, path)


def plot_environment_distributions(area: pd.DataFrame, path) -> None:
    """Phân bố của năm chỉ số môi trường giữa các vùng đô thị × năm khảo sát (mỗi vùng × năm một giá trị)."""
    viz.apply_style()
    fig, axes = plt.subplots(1, len(ENVIRONMENT_FEATURES), figsize=(13.5, 3.2), layout="constrained")
    for ax, name in zip(axes, ENVIRONMENT_FEATURES):
        feature = FEATURES[name]
        values = area[name].dropna().to_numpy(dtype=float)
        ax.set_title(_short(feature.label))
        ax.set_xlabel(feature.unit)
        if len(values) == 0:
            continue
        ax.hist(values, bins=18, color=viz.ACCENT, edgecolor=viz.SURFACE, linewidth=0.6, zorder=2)
        height = ax.get_ylim()[1]
        ax.set_ylim(0, height * 1.22)
        median = float(np.median(values))
        ax.axvline(median, color=viz.INK, linewidth=1.2, zorder=3)
        ax.text(median, height * 1.19, f" trung vị {vi_number(median, 1)}", fontsize=8, color=viz.INK, va="top")
        for mark, source in _REFERENCES.get(name, ()):
            ax.axvline(mark, color=viz.INK_MUTED, linewidth=1, linestyle=(0, (3, 3)), zorder=3)
            ax.text(mark, height * 1.07, f" {source} {vi_number(mark, 1)}", fontsize=8, color=viz.INK_MUTED, va="top")
        ax.grid(axis="x", visible=False)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        viz.comma_ticks(ax, digits=0, axis="x")
    axes[0].set_ylabel("Số vùng × năm")
    fig.suptitle("Phân bố các chỉ số môi trường giữa các vùng đô thị (mỗi vùng × năm khảo sát một giá trị)",
                 x=0.01, ha="left", fontsize=12, fontweight="semibold")
    viz.save(fig, path)


def plot_environment_confounding(quintiles: pd.DataFrame, corr: pd.DataFrame, path) -> None:
    """Ba ô: tỉ lệ thô theo ngũ phân vị PM2.5 - tuổi trung bình của từng nhóm - tương quan giữa các biến cấp vùng."""
    viz.apply_style()
    fig, (ax_rate, ax_age, ax_corr) = plt.subplots(1, 3, figsize=(13.5, 4.1), layout="constrained",
                                                   gridspec_kw={"width_ratios": [1.15, 1.0, 1.25]})
    positions = np.arange(len(quintiles))
    ticks = [f"{row['quintile']}\n{vi_number(row['pm25_min'], 1)}–{vi_number(row['pm25_max'], 1)}"
             for _, row in quintiles.iterrows()]
    bars = None
    if len(quintiles):
        top = float(quintiles[["stroke_rate_percent", "age_standardised_rate_percent"]].max().max())
        ax_rate.set_xlim(-0.6, len(quintiles) - 0.4)
        ax_rate.set_ylim(0, top * 1.3)
        bars = ax_rate.bar(positions, quintiles["stroke_rate_percent"], width=0.42, color=viz.ACCENT, zorder=2,
                           label="Tỉ lệ thô")
        ax_rate.scatter(positions, quintiles["age_standardised_rate_percent"], s=42, color=viz.INK, zorder=4,
                        edgecolor=viz.SURFACE, linewidth=1.2, label="Chuẩn hoá theo tuổi")
        for position, value in zip(positions, quintiles["stroke_rate_percent"]):
            ax_rate.text(position, top * 0.04, f"{vi_number(value, 2)}%", ha="center", fontsize=8.5, color=viz.SURFACE,
                         zorder=5)
        ax_rate.set_xticks(positions, ticks)
        ax_rate.legend(loc="upper left", ncol=2)
        ages = quintiles["mean_age"].to_numpy(dtype=float)
        pad = max(0.5, float(ages.max() - ages.min()) * 0.6)
        ax_age.plot(positions, ages, color=viz.INK_MUTED, marker="o", markersize=7, markeredgecolor=viz.SURFACE,
                    markeredgewidth=1.4, zorder=3)
        for position, value in zip(positions, ages):
            ax_age.text(position, value + pad * 0.18, vi_number(value, 1), ha="center", fontsize=8.5, color=viz.INK)
        ax_age.set_xlim(-0.6, len(quintiles) - 0.4)
        ax_age.set_ylim(float(ages.min()) - pad, float(ages.max()) + pad)
        ax_age.set_xticks(positions, ticks)
        viz.comma_ticks(ax_age, digits=0, axis="y")
    ax_rate.grid(axis="x", visible=False)
    ax_age.grid(axis="x", visible=False)
    _percent_axis(ax_rate)
    ax_rate.set(xlabel="Ngũ phân vị PM2.5 (µg/m³)", ylabel="Tỉ lệ từng đột quỵ", title="Tỉ lệ thô theo ngũ phân vị PM2.5")
    ax_age.set(xlabel="Ngũ phân vị PM2.5 (µg/m³)", ylabel="Tuổi trung bình", title="Tuổi trung bình của từng nhóm PM2.5")

    labels = [_short(FEATURES[name].label) if name in FEATURES else "Tuổi trung bình của vùng" for name in corr.columns]
    matrix = corr.to_numpy(dtype=float)
    image = ax_corr.imshow(np.nan_to_num(matrix), cmap=viz.DIVERGING_CMAP, vmin=-1, vmax=1)
    for (i, j), value in np.ndenumerate(matrix):
        ax_corr.text(j, i, "-" if np.isnan(value) else vi_number(value, 2), ha="center", va="center", fontsize=8.5,
                     color=viz.SURFACE if abs(np.nan_to_num(value)) > 0.7 else viz.INK)
    ax_corr.set_xticks(range(len(labels)), labels, rotation=35, ha="right")
    ax_corr.set_yticks(range(len(labels)), labels)
    ax_corr.grid(False)
    for spine in ax_corr.spines.values():
        spine.set_visible(False)
    bar = fig.colorbar(image, ax=ax_corr, fraction=0.046, pad=0.04)
    bar.outline.set_visible(False)
    bar.set_label("Tương quan hạng Spearman")
    ax_corr.set_title("Tương quan ở cấp vùng × năm")
    if bars is not None:
        viz.round_bar_ends(ax_rate, bars, horizontal=False)
    viz.save(fig, path)


# --- Báo cáo -------------------------------------------------------------------
def _md_table(header: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header), *("| " + " | ".join(row) + " |" for row in rows)]


def _lower_first(text: str) -> str:
    """Hạ chữ cái đầu để ghép nhãn vào giữa câu mà không làm hỏng kí hiệu (PM2.5, NO2, BMI)."""
    return text[:1].lower() + text[1:]


def _n(value: float) -> str:
    return vi_number(value, 0)


def _p(value: float, digits: int = 2) -> str:
    return "-" if pd.isna(value) else f"{vi_number(value, digits)}%"


def write_report(*, flow, by_year, quality, numeric, by_stroke, rates, ages, missing, env, quintiles, corr,
                 summary: dict[str, Any], fast: bool) -> Path:
    """Viết ``reports/eda_report.md`` từ các bảng đã tính - không con số nào gõ tay."""
    dev_years = ", ".join(map(str, config.DEV_YEARS))
    if summary["weighted_below_unweighted"]:
        weighting = ("Ở mọi năm phát triển, tỉ lệ có trọng số khảo sát thấp hơn tỉ lệ không trọng số và tuổi trung bình có "
                     "trọng số cũng thấp hơn: người trả lời lớn tuổi hơn dân số mà khảo sát đại diện. Mô hình học trên hồ "
                     "sơ không trọng số, nên \"tỉ lệ nền\" của nó là cột không trọng số.")
    else:
        weighting = ("Tỉ lệ có trọng số khảo sát là ước lượng cho dân số của các vùng được khảo sát; mô hình học trên hồ sơ "
                     "không trọng số, nên \"tỉ lệ nền\" của nó là cột không trọng số.")
    lines = [
        "# Báo cáo Giai đoạn 0 - Khám phá dữ liệu (EDA)",
        "",
        "*Tệp này do `scripts/02_eda.py` sinh ra; mọi con số lấy từ `reports/tables/eda_*.csv`"
        + (f" - **CHẾ ĐỘ CHẠY THỬ (mẫu con {_n(summary['sampled_rows'])} hồ sơ, không dùng để báo cáo)**" if fast else "")
        + ".*",
        "",
        "Nguồn: khảo sát CDC SMART BRFSS (hồ sơ cá nhân, tự khai qua điện thoại) ghép theo vùng đô thị (CBSA) với số đo "
        "chất lượng không khí của EPA AQS (trung bình 3 năm liền trước năm khảo sát). Nhãn là câu trả lời *đã từng được "
        "bác sĩ cho biết bị đột quỵ*: đây là **tỉ lệ hiện mắc** trong một khảo sát cắt ngang, không phải nguy cơ mắc mới. "
        f"EDA chỉ mô tả các năm phát triển ({dev_years}); năm {config.TEST_YEAR} là tập kiểm định ngoài, chỉ xuất hiện ở "
        "mục 1 và 2 để đối chiếu quy mô và không tham gia bất kỳ quyết định mô hình nào.",
        "",
        "## 1. Luồng chọn hồ sơ",
        "",
    ]
    if len(flow):
        lines += _md_table(
            ["Năm", "Vai trò", "Người trả lời", "Có trả lời câu hỏi đột quỵ", "Đủ trường bắt buộc (giữ lại)",
             "Trong đó có số đo PM2.5", "Ca từng đột quỵ", "Vùng (MMSA)"],
            [[str(int(r["year"])), r["role"], _n(r["raw"]), _n(r["stroke_answered"]),
              f"{_n(r['core_complete'])} ({_p(r['kept_percent'], 1)})",
              f"{_n(r['with_pm25'])} ({_p(r['pm25_coverage_percent'], 1)})", _n(r["strokes"]), _n(r["mmsa"])]
             for _, r in flow.iterrows()])
        lines += [
            "",
            "Bảng trên đếm trên **toàn bộ** bộ dữ liệu (đọc từ `reports/tables/dataset_flow.json`). Hồ sơ chỉ bị loại khi "
            "thiếu nhãn hoặc thiếu một trường bắt buộc (tuổi, giới, các bệnh nền); hồ sơ ở vùng không có trạm quan trắc "
            "vẫn được giữ, chỉ số môi trường để trống.",
        ]
    else:
        lines.append("Chưa có `reports/tables/dataset_flow.json` (bộ dữ liệu chưa được dựng trên máy này).")
    lines += [
        "",
        "## 2. Nhãn: tỉ lệ từng đột quỵ theo năm khảo sát",
        "",
        *_md_table(
            ["Năm", "Vai trò", "Hồ sơ", "Ca từng đột quỵ", "Tỉ lệ", "Tỉ lệ có trọng số khảo sát", "Vùng đô thị (CBSA)",
             "Tuổi trung bình", "Tuổi trung bình có trọng số"],
            [[str(int(r["year"])), r["role"], _n(r["n"]), _n(r["strokes"]), _p(r["stroke_rate_percent"]),
              _p(r["weighted_rate_percent"]), _n(r["areas"]), vi_number(r["mean_age"], 1),
              vi_number(r["weighted_mean_age"], 1)] for _, r in by_year.iterrows()]),
        "",
        "![Tỉ lệ theo năm](figures/01_prevalence_by_year.png)",
        "",
        f"Dữ liệu phát triển gộp các năm {dev_years}: **{_n(summary['rows'])} hồ sơ, {_n(summary['strokes'])} ca từng đột "
        f"quỵ ({_p(summary['stroke_rate_percent'])})**, tức khoảng 1 ca trên {vi_number(summary['imbalance_ratio'] + 1, 0)} "
        f"hồ sơ, thuộc {_n(summary['areas'])} vùng đô thị. Với mức mất cân bằng này accuracy không có ý nghĩa; cách xử lý "
        "được so sánh trong `reports/imbalance_report.md`. " + weighting,
        "",
        "## 3. Chất lượng dữ liệu",
        "",
    ]
    gaps = quality.loc[[name for name in FEATURES if name in quality.index]]
    gaps = gaps[gaps["missing_count"] > 0]
    if len(gaps):
        lines.append("Trong 19 đặc trưng của mô hình, các biến có giá trị để trống (pipeline tự điền trung vị của phần huấn luyện):")
        lines.append("")
        lines += [f"- {FEATURES[name].label}: {_n(row['missing_count'])} hồ sơ ({_p(row['missing_percent'])})"
                  for name, row in gaps.iterrows()]
    else:
        lines.append("Không đặc trưng nào của mô hình có giá trị để trống.")
    unknown = rates[rates["category"] == "Unknown"]
    if len(unknown):
        lines += ["", "Mức \"Không rõ\" (từ chối trả lời hoặc chưa từng xét nghiệm) được giữ như một danh mục thật: "
                  + "; ".join(f"{_lower_first(r['feature_label'])} {_p(r['share_percent'], 1)}" for _, r in unknown.iterrows()) + "."]
    outside = numeric[numeric["outside_schema_range"] > 0]
    if len(outside):
        lines += ["", "Giá trị nằm ngoài miền mà biểu mẫu chấp nhận (vẫn được giữ trong dữ liệu huấn luyện): "
                  + "; ".join(f"{row['label']} {_n(row['outside_schema_range'])} hồ sơ (miền {vi_number(row['schema_min'], 0)}–"
                              f"{vi_number(row['schema_max'], 0)}, lớn nhất trong dữ liệu {vi_number(row['max'], 1)})"
                              for _, row in outside.iterrows()) + "."]
    lines += [
        "",
        "Thiếu có ngẫu nhiên không? Tỉ lệ đột quỵ thô ở nhóm thiếu so với nhóm có giá trị:",
        "",
    ]
    pairs = []
    for _, part in missing.groupby("feature", sort=False):
        absent, present = part[part["missing"]].iloc[0], part[~part["missing"]].iloc[0]
        if absent["count"] == 0:
            continue
        pairs.append([absent["label"], f"{absent['status']}: {_n(absent['count'])} ({_p(absent['share_percent'], 1)})",
                      _p(absent["stroke_rate_percent"]), _p(present["stroke_rate_percent"])])
    lines += _md_table(["Biến", "Nhóm thiếu / không rõ", "Tỉ lệ đột quỵ ở nhóm đó", "Tỉ lệ ở nhóm còn lại"], pairs)
    lines += [
        "",
        "Đây là so sánh thô (nhóm thiếu còn khác về tuổi và vùng sống). Mô hình không dùng cột \"có bị thiếu hay không\" "
        "làm đặc trưng: việc thiếu phản ánh cách thu thập dữ liệu, và người dùng ứng dụng luôn có thể tự nhập chỉ số đó. "
        "Bảng đầy đủ cho mọi cột (kể cả các cột phụ `x_*` không bao giờ là đầu vào của mô hình): "
        "`reports/tables/eda_data_quality.csv`.",
        "",
        "## 4. Yếu tố cá nhân",
        "",
    ]
    stat = by_stroke.set_index(["feature", TARGET])
    for name in ("age", "bmi"):
        if (name, 1) in stat.index and (name, 0) in stat.index:
            feature = FEATURES[name]
            lines.append(f"- {feature.label}: trung bình {vi_number(stat.loc[(name, 1), 'mean'], 1)} {feature.unit} ở người "
                         f"từng đột quỵ so với {vi_number(stat.loc[(name, 0), 'mean'], 1)} ở người chưa từng "
                         f"(trung vị {vi_number(stat.loc[(name, 1), 'median'], 1)} so với "
                         f"{vi_number(stat.loc[(name, 0), 'median'], 1)}).")
    both = ages[ages["gender"] == GENDER_ALL].dropna(subset=["stroke_rate_percent"])
    if len(both) >= 2:
        first, last = both.iloc[0], both.iloc[-1]
        lines.append(f"- Theo nhóm tuổi (cả hai giới): từ {_p(first['stroke_rate_percent'])} ở nhóm {first['age_band']} đến "
                     f"{_p(last['stroke_rate_percent'])} ở nhóm {last['age_band']}.")
    lines += [
        "",
        "![Tỉ lệ theo tuổi và giới](figures/03_stroke_rate_by_age_sex.png)",
        "",
        "Tỉ lệ từng đột quỵ theo từng mức của mọi biến phân loại (bảng: `eda_categorical_stroke_rates.csv`):",
        "",
    ]
    contrast = []
    for _, part in rates.groupby("feature", sort=False):
        known = part[part["category"] != "Unknown"]
        if len(known) < 2:
            continue
        low, high = known.loc[known["stroke_rate_percent"].idxmin()], known.loc[known["stroke_rate_percent"].idxmax()]
        contrast.append([part["feature_label"].iloc[0], f"{high['category_label']}: {_p(high['stroke_rate_percent'])}",
                         f"{low['category_label']}: {_p(low['stroke_rate_percent'])}",
                         f"{vi_number(high['stroke_rate_percent'] / low['stroke_rate_percent'], 1)}×"
                         if low["stroke_rate_percent"] > 0 else "-"])
    lines += _md_table(["Biến", "Mức có tỉ lệ cao nhất", "Mức có tỉ lệ thấp nhất", "Tỉ số thô"], contrast)
    lines += [
        "",
        "![Tỉ lệ theo nhóm](figures/02_stroke_rate_by_category.png)",
        "",
        "Các tỉ số trên là **thô**: bệnh nền, lối sống và tuổi đi cùng nhau (người có bệnh mạch vành thường lớn tuổi hơn), "
        "và nhãn là *đã từng* đột quỵ nên một số yếu tố có thể đã thay đổi *sau* biến cố (ví dụ bỏ thuốc lá, ít vận động "
        "hơn). Chúng mô tả dữ liệu, không đo tác động của từng yếu tố.",
        "",
        "## 5. Môi trường (cấp vùng đô thị)",
        "",
        f"Mỗi vùng đô thị × năm khảo sát mang một giá trị cho mỗi chỉ số; bảng dưới mô tả {_n(summary['area_years'])} "
        "vùng × năm của dữ liệu phát triển (mỗi vùng × năm tính một lần, không nhân theo số người trả lời).",
        "",
        *_md_table(
            ["Chỉ số", "Vùng × năm có số đo", "Thiếu", "Nhỏ nhất", "Phân vị 25", "Trung vị", "Phân vị 75", "Lớn nhất"],
            [[f"{row['label']} ({row['unit']})", _n(row["area_years"]), _n(row["missing_area_years"]),
              *(("-" if pd.isna(row[key]) else vi_number(row[key], 1)) for key in ("min", "p25", "median", "p75", "max"))]
             for _, row in env.iterrows()]),
        "",
    ]
    for name, source_low, source_high in (("pm25", "khuyến nghị của WHO", "chuẩn năm của EPA"),
                                          ("no2", "khuyến nghị của WHO", "mục tiêu tạm thời 3 của WHO")):
        row = env.loc[name]
        if row["area_years"]:
            lines.append(f"- {row['label']}: {_p(row['above_reference_low_percent'], 1)} số vùng × năm từ mức {source_low} "
                         f"({vi_number(row['reference_low'], 1)} {row['unit']}) trở lên, "
                         f"{_p(row['above_reference_high_percent'], 1)} từ mức {source_high} "
                         f"({vi_number(row['reference_high'], 1)} {row['unit']}) trở lên.")
    lines += [
        "",
        "![Phân bố chỉ số môi trường](figures/04_environment_distributions.png)",
        "",
        "Khoảng giá trị hẹp là một giới hạn cần nhớ: đây là các vùng đô thị Hoa Kỳ, sạch hơn nhiều thành phố châu Á, nên "
        "mô hình không học được gì về mức ô nhiễm nằm ngoài khoảng này.",
        "",
    ]
    if len(quintiles) >= 2:
        low, high = quintiles.iloc[0], quintiles.iloc[-1]
        lines += [
            "### Tỉ lệ thô theo mức PM2.5 và yếu tố gây nhiễu",
            "",
            *_md_table(
                ["Nhóm", "PM2.5 (µg/m³)", "Hồ sơ", "Vùng", "Tuổi trung bình", "Từ 65 tuổi", "Tỉ lệ thô", "Chuẩn hoá theo tuổi"],
                [[r["quintile"], f"{vi_number(r['pm25_min'], 1)}–{vi_number(r['pm25_max'], 1)}", _n(r["n"]), _n(r["areas"]),
                  vi_number(r["mean_age"], 1), _p(r["share_65_plus_percent"], 1), _p(r["stroke_rate_percent"]),
                  _p(r["age_standardised_rate_percent"])] for _, r in quintiles.iterrows()]),
            "",
            "![PM2.5, tuổi và tương quan](figures/05_environment_confounding.png)",
            "",
            f"Tỉ lệ thô là {_p(low['stroke_rate_percent'])} ở nhóm PM2.5 thấp nhất và {_p(high['stroke_rate_percent'])} ở nhóm "
            f"cao nhất; tuổi trung bình của hai nhóm là {vi_number(low['mean_age'], 1)} và {vi_number(high['mean_age'], 1)}. "
            f"Sau khi chuẩn hoá theo tuổi, hai con số là {_p(low['age_standardised_rate_percent'])} và "
            f"{_p(high['age_standardised_rate_percent'])}. Các nhóm PM2.5 khác nhau về cơ cấu tuổi - và về thu nhập, học "
            "vấn, khí hậu, mức đô thị hoá mà bảng này không hiệu chỉnh - nên **không thể đọc chênh lệch thô (theo chiều "
            "nào cũng vậy) như tác động của bụi mịn**. Câu hỏi có hiệu chỉnh được trả lời riêng trong "
            "`reports/sensitivity_report.md`.",
            "",
        ]
    pairs = [(a, b, corr.loc[a, b]) for i, a in enumerate(ENVIRONMENT_FEATURES) for b in ENVIRONMENT_FEATURES[i + 1:]
             if not pd.isna(corr.loc[a, b])]
    if pairs:
        a, b, strongest = max(pairs, key=lambda item: abs(item[2]))
        with_age = [(name, corr.loc[name, "mean_age"]) for name in ENVIRONMENT_FEATURES if not pd.isna(corr.loc[name, "mean_age"])]
        lines += [
            f"Tương quan hạng Spearman ở cấp vùng × năm: cặp chỉ số môi trường gắn với nhau chặt nhất là "
            f"{_lower_first(FEATURES[a].label)} và {_lower_first(FEATURES[b].label)} ({vi_number(strongest, 2)}); với tuổi trung bình của "
            "người trả lời trong vùng: "
            + ", ".join(f"{_lower_first(FEATURES[name].label)} {vi_number(value, 2)}" for name, value in with_age)
            + ". Các chỉ số môi trường tương quan với nhau nên đóng góp riêng của từng chỉ số khó tách bạch; bảng đầy đủ: "
            "`eda_environment_correlations.csv`.",
            "",
        ]
    lines += [
        "## 6. Hệ quả cho các bước sau",
        "",
        "- **Mất cân bằng lớp:** thước đo chính là AUC-PR; ngưỡng quyết định được chọn theo độ nhạy mục tiêu thay vì 0,5.",
        "- **Biến cấp vùng:** kiểm định chéo phải chia fold theo vùng đô thị, nếu không mô hình có thể \"nhớ mặt\" từng "
        "thành phố qua giá trị môi trường của nó.",
        "- **Giá trị thiếu:** BMI và chỉ số môi trường được điền trung vị bên trong pipeline (chỉ học từ phần huấn luyện của "
        "mỗi fold); \"Không rõ\" là một danh mục.",
        f"- **Năm {config.TEST_YEAR}:** được cất riêng làm kiểm định ngoài theo thời gian và không xuất hiện trong bất kỳ phân "
        "tích nào ở mục 3-5.",
        "- **Diễn giải:** dữ liệu cắt ngang, tự khai, của người trưởng thành ở các vùng đô thị Hoa Kỳ - mọi mối liên hệ ở "
        "đây là liên hệ thống kê với việc *đã từng* đột quỵ, không phải quan hệ nhân quả và chưa chắc đúng cho quần thể khác.",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    return REPORT_PATH


# --- Chạy toàn bộ ------------------------------------------------------------
def run(fast: bool = False, log: Logger = _say, dataset_path: Path | str = config.DATASET_PATH) -> dict[str, Any]:
    """Chạy EDA: ghi bảng ``eda_*.csv``, hình 01-05 và ``reports/eda_report.md``; trả về bảng tóm tắt.

    ``fast=True``: lấy mẫu con ngẫu nhiên ``FAST_ROWS`` hồ sơ - chỉ để chạy thử, báo cáo ghi rõ điều đó.
    """
    config.ensure_dirs()
    dataset = data.load_dataset(dataset_path)
    sampled = len(dataset)
    if fast and len(dataset) > FAST_ROWS:
        keep = np.sort(np.random.default_rng(config.RANDOM_STATE).choice(len(dataset), FAST_ROWS, replace=False))
        dataset = dataset.iloc[keep].reset_index(drop=True)
        sampled = len(dataset)
    tables, figures = config.TABLES_DIR, config.FIGURES_DIR

    # Năm kiểm định ngoài chỉ được nhìn ở đúng hai bảng này; mọi thứ phía dưới chỉ dùng các năm phát triển.
    flow = dataset_flow()
    by_year = prevalence_by_year(dataset)
    dev = dataset[dataset[YEAR_COLUMN].isin(config.DEV_YEARS)].reset_index(drop=True)
    del dataset
    log(f"EDA trên dữ liệu phát triển: {len(dev):,} hồ sơ, {int(dev[TARGET].sum()):,} ca từng đột quỵ, "
        f"{dev[GROUP_COLUMN].nunique()} vùng đô thị" + (" (chế độ chạy thử)" if fast else ""))

    quality = data.quality_report(dev)
    target = target_distribution(dev)
    numeric = numeric_summary(dev)
    by_stroke = numeric_by_stroke(dev)
    rates = categorical_stroke_rates(dev)
    ages = age_sex_stroke_rates(dev)
    missing = missingness_vs_stroke(dev)
    area = environment_by_area(dev)
    env = environment_summary(area)
    quintiles = pm25_quintiles(dev)
    corr = environment_correlations(area)
    overall = float(dev[TARGET].mean() * 100)

    written = {
        "eda_dataset_flow.csv": (flow, False), "eda_prevalence_by_year.csv": (by_year, False),
        "eda_data_quality.csv": (quality, True), "eda_target_distribution.csv": (target, True),
        "eda_numeric_summary.csv": (numeric, True), "eda_numeric_by_stroke.csv": (by_stroke, False),
        "eda_categorical_stroke_rates.csv": (rates, False), "eda_age_sex_stroke_rates.csv": (ages, False),
        "eda_missingness_vs_stroke.csv": (missing, False), "eda_environment_by_area.csv": (area, False),
        "eda_environment_summary.csv": (env, True), "eda_pm25_quintiles.csv": (quintiles, False),
        "eda_environment_correlations.csv": (corr, True),
    }
    for name, (table, keep_index) in written.items():
        table.to_csv(tables / name, index=keep_index)
    log(f"Đã ghi {len(written)} bảng eda_*.csv")

    plots = {
        "01_prevalence_by_year.png": lambda p: plot_prevalence_by_year(by_year, p),
        "02_stroke_rate_by_category.png": lambda p: plot_categorical_rates(rates, overall, p),
        "03_stroke_rate_by_age_sex.png": lambda p: plot_age_sex(ages, overall, p),
        "04_environment_distributions.png": lambda p: plot_environment_distributions(area, p),
        "05_environment_confounding.png": lambda p: plot_environment_confounding(quintiles, corr, p),
    }
    for name, draw in plots.items():
        draw(figures / name)
    log(f"Đã vẽ {len(plots)} hình 01-05")

    strokes = int(dev[TARGET].sum())
    dev_years = by_year[by_year["role"] == ROLE_DEV]
    test_year = by_year[by_year["role"] == ROLE_TEST]
    summary: dict[str, Any] = {
        "fast": fast,
        "sampled_rows": int(sampled),
        "rows": int(len(dev)),
        "strokes": strokes,
        "stroke_rate_percent": round(overall, 2),
        "imbalance_ratio": round(float((len(dev) - strokes) / max(strokes, 1)), 1),
        "areas": int(dev[GROUP_COLUMN].nunique()),
        "area_years": int(len(area)),
        "weighted_below_unweighted": bool(((dev_years["weighted_rate_percent"] < dev_years["stroke_rate_percent"])
                                           & (dev_years["weighted_mean_age"] < dev_years["mean_age"])).all()),
        "by_year": by_year.set_index("year")["stroke_rate_percent"].to_dict(),
        "test_rows": int(test_year["n"].sum()),
        "missing_percent": {name: float(quality.loc[name, "missing_percent"]) for name in FEATURES
                            if quality.loc[name, "missing_count"] > 0},
        "pm25_quintiles": quintiles[["quintile", "stroke_rate_percent", "age_standardised_rate_percent", "mean_age"]]
        .to_dict(orient="records"),
        "tables": sorted(written),
        "figures": sorted(plots),
    }
    report = write_report(flow=flow, by_year=by_year, quality=quality, numeric=numeric, by_stroke=by_stroke, rates=rates,
                          ages=ages, missing=missing, env=env, quintiles=quintiles, corr=corr, summary=summary, fast=fast)
    summary["report"] = str(report)
    log(f"Tỉ lệ từng đột quỵ {vi_number(overall, 2)}% (1:{vi_number(summary['imbalance_ratio'], 1)}) -> {report}")
    return summary
