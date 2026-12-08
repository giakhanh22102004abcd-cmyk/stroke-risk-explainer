"""Giai đoạn 2 - Phân tích giải thích ở mức toàn cục và báo cáo.

Trả lời bốn câu hỏi về mô hình đã chốt, trên một mẫu ngẫu nhiên cố định của tập kiểm định ngoài (khảo sát 2025):

1. Yếu tố nào chi phối dự đoán? ................ tầm quan trọng SHAP toàn cục (cá nhân so với môi trường)
2. Mô hình phản ứng thế nào theo giá trị? ...... biểu đồ phụ thuộc SHAP (tuổi, BMI, PM2.5, NO2)
3. Hành vi đó có khớp hiểu biết y khoa không? .. đối chiếu hướng đóng góp với khuyến cáo
4. Một dự đoán cụ thể được giải thích ra sao? .. ba hồ sơ mẫu; SHAP đối chứng với LIME và Anchor

Mô-đun chỉ *đọc* mô hình đã lưu (không huấn luyện, không ghi đè) và mọi con số trong báo cáo được tính tại chỗ.
SHAP giải thích **mô hình**, không giải thích cơ thể người: nhãn là câu trả lời tự khai "đã từng được bác sĩ cho
biết bị đột quỵ" trong một khảo sát cắt ngang của người trưởng thành Hoa Kỳ, nên đóng góp lớn không có nghĩa là
nguyên nhân gây bệnh.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

from . import config, guidelines, viz
from .explanation_engine import METHOD_LABELS, TREE_SHAP, Explanation
from .formatting import pct, share_below, signed_pp, vi_number
from .prediction_engine import PredictionEngine
from .schema import (
    ENVIRONMENT_FEATURES,
    FEATURE_NAMES,
    FEATURES,
    SAMPLE_PROFILES,
    TARGET,
    YEAR_COLUMN,
    coerce_frame,
)

Logger = Callable[[str], None]

REPORT_PATH = config.REPORTS_DIR / "explanation_report.md"
SAMPLE_ROWS = 5_000            # mẫu ngẫu nhiên cố định của tập kiểm định ngoài (hạt giống config.RANDOM_STATE)
FAST_ROWS = 1_000              # chế độ chạy thử
PERMUTATION_SAMPLE = 300       # SHAP hoán vị chậm hơn nhiều nên chỉ tính trên một mẫu nhỏ
CHUNK_ROWS = 1_000             # tính SHAP theo lô để báo tiến độ và giữ bộ nhớ thấp
DEPENDENCE_FEATURES = ("age", "bmi", "pm25", "no2")
LOCAL_TOP = 8                  # số yếu tố mạnh nhất vẽ cho mỗi hồ sơ mẫu; phần còn lại được gộp
COMPARISON_TOP = 6             # số điều kiện LIME / yếu tố SHAP đem so với nhau
NOTABLE_INCONSISTENT = 0.05    # nêu tên yếu tố khi từ 5% hồ sơ trở lên có đóng góp trái khuyến cáo
LOW_AGREEMENT = 0.5            # ... hoặc khi dưới một nửa số hồ sơ đánh giá được đi đúng hướng khuyến cáo
MIN_JUDGED = 20                # (chỉ xét khi có ít nhất chừng này hồ sơ đánh giá được)

GROUP_INDIVIDUAL, GROUP_ENVIRONMENT = "individual", "environment"
GROUP_LABELS = {GROUP_INDIVIDUAL: "Cá nhân", GROUP_ENVIRONMENT: "Môi trường"}
_GROUP_COLORS = {GROUP_INDIVIDUAL: viz.ACCENT, GROUP_ENVIRONMENT: viz.SERIES[2]}
# Mốc tham chiếu vẽ trên biểu đồ phụ thuộc (lấy từ guidelines.py, không gõ lại con số).
_MARKS = {
    "pm25": [(guidelines.PM25_WHO, "WHO"), (guidelines.PM25_EPA, "EPA")],
    "no2": [(guidelines.NO2_WHO, "WHO"), (guidelines.NO2_HIGH, "WHO IT-3")],
}
FIGURE_IMPORTANCE = "19_shap_importance.png"
FIGURE_DEPENDENCE = "20_shap_dependence.png"
FIGURE_LOCAL = "21_local_explanation.png"


def _say(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def _group(name: str) -> str:
    return GROUP_ENVIRONMENT if name in ENVIRONMENT_FEATURES else GROUP_INDIVIDUAL


# --- Dữ liệu và SHAP -----------------------------------------------------------
def load_test_sample(path: Path | str, rows: int, seed: int = config.RANDOM_STATE) -> tuple[pd.DataFrame, pd.Series, int]:
    """Mẫu ngẫu nhiên cố định của tập kiểm định ngoài: (đặc trưng đúng lược đồ, nhãn, số hồ sơ của cả tập)."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Chưa có {path}. Chạy: python scripts/00_download_data.py rồi python scripts/01_build_dataset.py"
        )
    table = pd.read_parquet(path, columns=[*FEATURE_NAMES, TARGET, YEAR_COLUMN])
    test = table[table[YEAR_COLUMN] == config.TEST_YEAR].reset_index(drop=True)
    if test.empty:
        raise ValueError(f"{path} không có hồ sơ nào của năm kiểm định ngoài {config.TEST_YEAR}.")
    total = len(test)
    if total > rows:
        keep = np.sort(np.random.default_rng(seed).choice(total, rows, replace=False))
        test = test.iloc[keep].reset_index(drop=True)
    return coerce_frame(test[FEATURE_NAMES]), test[TARGET].astype(int), total


def shap_matrix(explainer, frame: pd.DataFrame, log: Logger | None = None, chunk: int = CHUNK_ROWS) -> tuple[np.ndarray, float]:
    """Ma trận đóng góp SHAP (hồ sơ × 19 đặc trưng gốc, đơn vị xác suất) và mức nền, tính theo lô."""
    parts: list[np.ndarray] = []
    base = 0.0
    for start in range(0, len(frame), chunk):
        values, base = explainer.shap_values(frame.iloc[start:start + chunk])
        parts.append(np.asarray(values, dtype=float))
        if log and len(frame) > chunk:
            log(f"  SHAP: {min(start + chunk, len(frame)):,}/{len(frame):,} hồ sơ")
    return np.vstack(parts), float(base)


# --- Bảng ------------------------------------------------------------------------
def global_importance(values: np.ndarray) -> pd.DataFrame:
    """Tầm quan trọng toàn cục = trung bình |đóng góp| (điểm phần trăm), kèm nhóm biến và cờ biến bối cảnh."""
    table = pd.DataFrame(
        {
            "feature": FEATURE_NAMES,
            "label": [FEATURES[name].label for name in FEATURE_NAMES],
            "group": [_group(name) for name in FEATURE_NAMES],
            "proxy": [name in guidelines.PROXY_FEATURES for name in FEATURE_NAMES],
            "mean_abs_pp": np.abs(values).mean(axis=0) * 100,
            "mean_pp": values.mean(axis=0) * 100,
        }
    )
    table["share_percent"] = table["mean_abs_pp"] / table["mean_abs_pp"].sum() * 100
    table = table.sort_values("mean_abs_pp", ascending=False).reset_index(drop=True)
    table.insert(0, "rank", np.arange(1, len(table) + 1))
    return table


def group_shares(importance: pd.DataFrame) -> dict[str, float]:
    """Tỉ trọng (%) của nhóm cá nhân, nhóm môi trường và riêng các biến bối cảnh trong tổng |đóng góp|."""
    by_group = importance.groupby("group")["share_percent"].sum()
    return {
        GROUP_INDIVIDUAL: float(by_group.get(GROUP_INDIVIDUAL, 0.0)),
        GROUP_ENVIRONMENT: float(by_group.get(GROUP_ENVIRONMENT, 0.0)),
        "proxy": float(importance.loc[importance["proxy"], "share_percent"].sum()),
    }


def concordance_summary(frame: pd.DataFrame, values: np.ndarray) -> pd.DataFrame:
    """Với mỗi yếu tố: tỉ lệ hồ sơ có hướng đóng góp phù hợp / trái khuyến cáo / không đánh giá được.

    ``agreement`` = phù hợp / (phù hợp + trái), tức chỉ tính những hồ sơ mà y văn có kỳ vọng rõ ràng cho giá
    trị đó và đóng góp của mô hình không nhỏ đến mức không đáng kể (``judged`` là số hồ sơ như vậy).
    """
    rows = []
    for column, name in enumerate(FEATURE_NAMES):
        statuses = pd.Series(
            [guidelines.concordance(name, value, float(contribution))
             for value, contribution in zip(frame[name].tolist(), values[:, column])]
        )
        counts = statuses.value_counts()
        consistent = int(counts.get(guidelines.CONSISTENT, 0))
        inconsistent = int(counts.get(guidelines.INCONSISTENT, 0))
        judged = consistent + inconsistent
        rows.append({
            "feature": name,
            "label": FEATURES[name].label,
            "group": _group(name),
            **{status: float(counts.get(status, 0) / len(statuses)) for status in guidelines.STATUS_LABELS},
            "judged": judged,
            "agreement": consistent / judged if judged else float("nan"),
        })
    return pd.DataFrame(rows)


def overall_agreement(concordance: pd.DataFrame) -> dict[str, float]:
    """Gộp mọi yếu tố: trong các cặp (hồ sơ, yếu tố) đánh giá được, bao nhiêu phần đi đúng hướng khuyến cáo."""
    judged = int(concordance["judged"].sum())
    consistent = float((concordance["agreement"].fillna(0) * concordance["judged"]).sum())
    return {"judged": judged, "agreement": consistent / judged if judged else float("nan")}


def dependence_summary(frame: pd.DataFrame, values: np.ndarray, features=DEPENDENCE_FEATURES) -> pd.DataFrame:
    """Tóm tắt biểu đồ phụ thuộc: trung vị đóng góp ở nhóm 20% giá trị thấp nhất và 20% cao nhất của mỗi biến."""
    rows = []
    for name in features:
        x = frame[name].to_numpy(dtype=float)
        contribution = values[:, FEATURE_NAMES.index(name)] * 100
        known = ~np.isnan(x)
        if not known.any():
            continue
        x, c = x[known], contribution[known]
        low_cut, high_cut = np.quantile(x, [0.2, 0.8])
        rows.append({
            "feature": name,
            "label": FEATURES[name].label,
            "unit": FEATURES[name].unit,
            "n": int(known.sum()),
            "missing": int((~known).sum()),
            "low_cut": float(low_cut),
            "high_cut": float(high_cut),
            "low_median_pp": float(np.median(c[x <= low_cut])),
            "high_median_pp": float(np.median(c[x >= high_cut])),
            "min_pp": float(c.min()),
            "max_pp": float(c.max()),
            "spearman": float(pd.Series(x).corr(pd.Series(c), method="spearman")),
        })
    return pd.DataFrame(rows)


# --- Hình ------------------------------------------------------------------------
def plot_importance(table: pd.DataFrame, path) -> None:
    """Trung bình |đóng góp| của từng yếu tố; màu phân biệt nhóm cá nhân và nhóm môi trường."""
    viz.apply_style()
    ordered = table.iloc[::-1]
    labels = [f"{row['label']} (biến bối cảnh)" if row["proxy"] else row["label"] for _, row in ordered.iterrows()]
    positions = np.arange(len(ordered))
    top = float(ordered["mean_abs_pp"].max())
    fig, ax = plt.subplots(figsize=(7.8, 6.6))
    ax.set_xlim(0, top * 1.18)
    ax.set_ylim(-0.6, len(ordered) - 0.4)
    bars = ax.barh(positions, ordered["mean_abs_pp"], height=viz.bar_height(ax, pixels=14),
                   color=[_GROUP_COLORS[group] for group in ordered["group"]], zorder=2)
    for position, value in zip(positions, ordered["mean_abs_pp"]):
        ax.text(value + top * 0.015, position, vi_number(value, 2), va="center", fontsize=8.5, color=viz.INK)
    ax.set_yticks(positions, labels)
    ax.grid(axis="y", visible=False)
    viz.comma_ticks(ax, digits=1, axis="x")
    ax.set(xlabel="Trung bình |đóng góp SHAP| (điểm phần trăm nguy cơ)",
           title=f"Tầm quan trọng toàn cục của {len(table)} yếu tố trong mô hình")
    ax.legend(handles=[Patch(color=_GROUP_COLORS[key], label=GROUP_LABELS[key]) for key in GROUP_LABELS],
              loc="lower right")
    fig.tight_layout()
    viz.round_bar_ends(ax, bars)
    viz.save(fig, path)


def _trend(x: np.ndarray, c: np.ndarray, bins: int = 12) -> tuple[np.ndarray, np.ndarray]:
    """Trung vị đóng góp theo nhóm giá trị (nhóm theo phân vị; biến ít giá trị thì theo từng giá trị)."""
    points = pd.DataFrame({"x": x, "c": c})
    if points["x"].nunique() <= bins:
        grouped = points.groupby("x")["c"].median()
        return grouped.index.to_numpy(dtype=float), grouped.to_numpy(dtype=float)
    cut = pd.qcut(points["x"], q=bins, duplicates="drop")
    grouped = points.groupby(cut, observed=True).agg(x=("x", "median"), c=("c", "median"))
    return grouped["x"].to_numpy(dtype=float), grouped["c"].to_numpy(dtype=float)


def plot_dependence(frame: pd.DataFrame, values: np.ndarray, path, features=DEPENDENCE_FEATURES) -> None:
    """Đóng góp SHAP theo giá trị của tuổi, BMI, PM2.5 và NO2 (mỗi ô một thang dọc riêng)."""
    viz.apply_style()
    fig, axes = plt.subplots(1, len(features), figsize=(3.5 * len(features), 3.7))
    for ax, name in zip(np.atleast_1d(axes), features):
        feature = FEATURES[name]
        x = frame[name].to_numpy(dtype=float)
        contribution = values[:, FEATURE_NAMES.index(name)] * 100
        known = ~np.isnan(x)
        x, c = x[known], contribution[known]
        ax.axhline(0, color=viz.AXIS, linewidth=1, zorder=1)
        ax.scatter(x, c, s=9, color=viz.ACCENT, alpha=0.28, linewidths=0, zorder=2)
        if len(x) >= 20:
            trend_x, trend_c = _trend(x, c)
            ax.plot(trend_x, trend_c, color=viz.INK, linewidth=1.8, zorder=3)
        for mark, text in _MARKS.get(name, []):
            ax.axvline(mark, color=viz.INK_MUTED, linewidth=1, linestyle=(0, (3, 3)), zorder=1)
            ax.text(mark, 1.0, f" {text}", transform=ax.get_xaxis_transform(), fontsize=8, color=viz.INK_MUTED,
                    va="top")
        span = float(c.max() - c.min()) if len(c) else 1.0
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
        viz.comma_ticks(ax, digits=1 if span >= 2 else 2 if span >= 0.2 else 3, axis="y")
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6, integer=True))
        ax.set(xlabel=f"{feature.label} ({feature.unit})", title=feature.label)
    np.atleast_1d(axes)[0].set_ylabel("Đóng góp vào nguy cơ (điểm %)")
    fig.suptitle("Đóng góp SHAP theo giá trị của yếu tố - mỗi chấm là một hồ sơ, đường đậm là trung vị theo nhóm "
                 "(thang dọc của mỗi ô khác nhau)", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    viz.save(fig, path)


def plot_local(explanations: dict[str, Explanation], path, top: int = LOCAL_TOP) -> None:
    """Giải thích cho từng hồ sơ mẫu: thanh đỏ đẩy nguy cơ lên, thanh xanh kéo xuống (so với mức nền)."""
    viz.apply_style()
    fig, axes = plt.subplots(len(explanations), 1, figsize=(8.6, 3.5 * len(explanations)))
    drawn = []
    for ax, (name, explanation) in zip(np.atleast_1d(axes), explanations.items()):
        shown = list(explanation.contributions[:top])
        rest = explanation.contributions[top:]
        labels = [f"{c.label}: {c.value_text}" for c in shown]
        amounts = [c.contribution * 100 for c in shown]
        if rest:
            labels.append(f"{len(rest)} yếu tố còn lại (gộp)")
            amounts.append(sum(c.contribution for c in rest) * 100)
        labels, amounts = labels[::-1], np.array(amounts[::-1])
        positions = np.arange(len(labels))
        span = max(float(np.abs(amounts).max()), 0.05)
        ax.set_xlim(-span * 1.4, span * 1.4)
        ax.set_ylim(-0.6, len(labels) - 0.4)
        bars = ax.barh(positions, amounts, height=viz.bar_height(ax, pixels=14), zorder=2,
                       color=[viz.DIVERGING_POS if amount > 0 else viz.DIVERGING_NEG for amount in amounts])
        ax.axvline(0, color=viz.AXIS, linewidth=1, zorder=1)
        for position, amount in zip(positions, amounts):
            ax.text(amount + span * 0.03 * (1 if amount >= 0 else -1), position, signed_pp(amount / 100, 2),
                    va="center", ha="left" if amount >= 0 else "right", fontsize=8.5, color=viz.INK)
        ax.set_yticks(positions, labels)
        ax.grid(axis="y", visible=False)
        viz.comma_ticks(ax, digits=1 if span >= 2 else 2, axis="x")
        ax.set_title(f"{name}\nNguy cơ ước tính {pct(explanation.probability)} = mức nền "
                     f"{pct(explanation.base_value)} + tổng các đóng góp")
        drawn.append((ax, bars))
    np.atleast_1d(axes)[-1].set_xlabel("← kéo nguy cơ xuống · Đóng góp (điểm phần trăm) · đẩy nguy cơ lên →")
    fig.tight_layout()
    for ax, bars in drawn:
        viz.round_bar_ends(ax, bars)
    viz.save(fig, path)


# --- Ví dụ cục bộ và đối chứng ---------------------------------------------------
def _condition_feature(condition: str) -> str | None:
    """Đặc trưng mà một điều kiện LIME nói tới (LIME ghi điều kiện bằng nhãn tiếng Việt của đặc trưng)."""
    matches = [name for name in FEATURE_NAMES if FEATURES[name].label in condition]
    return max(matches, key=lambda name: len(FEATURES[name].label)) if matches else None


def compare_methods(explanation: Explanation, lime: list[dict[str, Any]], top: int = COMPARISON_TOP) -> dict[str, Any]:
    """Mức trùng nhau giữa các yếu tố LIME chọn và ``top`` yếu tố SHAP mạnh nhất, và số yếu tố cùng dấu."""
    shap_sign = {c.feature: np.sign(c.contribution) for c in explanation.contributions}
    shap_top = [c.feature for c in explanation.contributions[:top]]
    lime_sign: dict[str, float] = {}
    for row in lime[:top]:
        feature = _condition_feature(str(row["Điều kiện"]))
        if feature is not None and feature not in lime_sign:
            lime_sign[feature] = float(np.sign(row["Trọng số LIME"]))
    shared = [name for name in lime_sign if name in shap_top]
    same_sign = [name for name in lime_sign if lime_sign[name] == shap_sign.get(name)]
    return {
        "top": top,
        "lime_features": list(lime_sign),
        "shap_top_features": shap_top,
        "shared": shared,
        "same_sign": same_sign,
    }


def local_examples(engine: PredictionEngine, log: Logger | None = None) -> tuple[dict[str, Any], dict[str, Explanation]]:
    """SHAP cho ba hồ sơ mẫu; LIME và Anchor cho một hồ sơ (hồ sơ thứ hai) để đối chứng ba phương pháp."""
    names = list(SAMPLE_PROFILES)
    comparison = names[min(1, len(names) - 1)]
    examples: dict[str, Any] = {}
    explanations: dict[str, Explanation] = {}
    for name, profile in SAMPLE_PROFILES.items():
        explanation = engine.explain(profile)
        assessment = engine.assess(profile)
        total = explanation.base_value + sum(c.contribution for c in explanation.contributions)
        entry: dict[str, Any] = {
            "band": assessment.band_label,
            "flagged": bool(assessment.flagged),
            "percentile": float(assessment.percentile),
            "out_of_range": list(assessment.out_of_range),
            "additivity_gap": float(abs(total - explanation.probability)),
            "shap": explanation.to_dict(),
        }
        if name == comparison:
            started = time.time()
            try:
                entry["lime"] = engine.explainer.lime(profile, num_features=COMPARISON_TOP).round(4).to_dict(orient="records")
                entry["shap_vs_lime"] = compare_methods(explanation, entry["lime"])
            except Exception as error:  # thư viện đối chứng lỗi không được làm hỏng báo cáo chính
                entry["lime_error"] = f"{type(error).__name__}: {error}"
            if log:
                log(f"  LIME cho \"{name}\": {time.time() - started:.0f} giây")
            started = time.time()
            try:
                entry["anchor"] = engine.explainer.anchor(profile)
            except Exception as error:
                entry["anchor_error"] = f"{type(error).__name__}: {error}"
            if log:
                log(f"  Anchor cho \"{name}\": {time.time() - started:.0f} giây")
        examples[name] = entry
        explanations[name] = explanation
    return examples, explanations


# --- Báo cáo ---------------------------------------------------------------------
def _n(value: float) -> str:
    return vi_number(value, 0)


def _gap(probability_gap: float) -> str:
    """Sai lệch cộng tính (đơn vị xác suất) -> điểm phần trăm; không in một dãy số 0 vô nghĩa."""
    points = probability_gap * 100
    return "dưới 0,0001" if points < 1e-4 else vi_number(points, 4)


def _labels(names: list[str]) -> str:
    return ", ".join(FEATURES[name].label for name in names) if names else "không có"


def _engine_name(path: Path | str) -> str:
    try:
        return Path(path).resolve().relative_to(config.PROJECT_ROOT).as_posix()
    except ValueError:
        return str(path)


def write_report(*, engine: PredictionEngine, engine_path: Path | str, sample: dict[str, Any],
                 importance: pd.DataFrame, concordance: pd.DataFrame, dependence: pd.DataFrame,
                 examples: dict[str, Any], explanations: dict[str, Explanation], fast: bool) -> Path:
    """Sinh báo cáo Markdown từ số liệu vừa tính (không gõ tay con số nào)."""
    meta = engine.metadata
    method = engine.explainer.method
    shares = group_shares(importance)
    agreement = overall_agreement(concordance)
    top = importance.iloc[0]
    top3 = float(importance["share_percent"].head(3).sum())
    environment = importance[importance["group"] == GROUP_ENVIRONMENT]
    monotone = list(meta.get("monotone") or [])
    lines = [
        "# Báo cáo Giai đoạn 2 - Giải thích mô hình",
        "",
        "*Tệp này do `scripts/06_explain.py` sinh ra; mọi con số được tính lại từ mô hình đã lưu "
        f"(`{_engine_name(engine_path)}`) trên một mẫu của tập kiểm định ngoài"
        + (f" - **CHẾ ĐỘ CHẠY THỬ (mẫu {_n(sample['rows'])} hồ sơ, không dùng để báo cáo)**" if fast else "") + ".*",
        "",
        "Cách đọc toàn bộ báo cáo: SHAP cho biết mô hình **dựa vào** yếu tố nào khi tính điểm, không cho biết yếu "
        "tố nào **gây ra** đột quỵ. Nhãn huấn luyện là câu trả lời tự khai *đã từng được bác sĩ cho biết bị đột "
        "quỵ* (tỉ lệ hiện mắc trong một khảo sát cắt ngang), và mô hình học từ người trưởng thành ở các vùng đô "
        "thị Hoa Kỳ.",
        "",
        "## 1. Phương pháp",
        "",
        f"- Mô hình được giải thích: **{meta.get('model_label', 'không rõ')}**"
        + (f", huấn luyện trên {_n(meta['n_train'])} hồ sơ" if meta.get("n_train") else "")
        + (" - *đây là mô hình của một lần chạy thử, không phải mô hình đã chốt*" if meta.get("fast") else "") + ".",
        f"- Phương pháp chính: **{METHOD_LABELS[method]}**, quần thể nền gồm {_n(len(engine.background))} hồ sơ "
        "lấy ngẫu nhiên từ dữ liệu phát triển. Đóng góp được tính trong không gian xác suất và các cột one-hot "
        "được cộng gộp về đặc trưng gốc.",
        f"- Dữ liệu được giải thích: mẫu ngẫu nhiên cố định **{_n(sample['rows'])} hồ sơ** (hạt giống "
        f"{config.RANDOM_STATE}) trong {_n(sample['test_rows'])} hồ sơ của khảo sát {config.TEST_YEAR} - năm mô "
        f"hình chưa từng thấy; trong mẫu có {_n(sample['strokes'])} ca từng đột quỵ "
        f"({pct(sample['strokes'] / sample['rows'], 2)}).",
        f"- Kiểm tra cộng tính: với mọi hồ sơ, `mức nền + tổng {len(FEATURE_NAMES)} đóng góp = nguy cơ dự đoán`. Mức nền là "
        f"{pct(sample['base_value'], 2)}; sai lệch lớn nhất đo được trên {_n(sample['rows'])} hồ sơ là "
        f"{_gap(sample['additivity_gap'])} điểm phần trăm.",
        "- Giá trị bỏ trống (BMI, chỉ số môi trường ở vùng không có trạm quan trắc) được pipeline điền trung vị; "
        "đóng góp của một ô trống vì thế là đóng góp của giá trị được điền.",
        "",
        "## 2. Tầm quan trọng toàn cục",
        "",
        "| Hạng | Yếu tố | Nhóm | Trung bình \\|đóng góp\\| (điểm %) | Tỉ trọng |",
        "|---|---|---|---|---|",
    ]
    for _, row in importance.iterrows():
        label = f"{row['label']} *(biến bối cảnh)*" if row["proxy"] else row["label"]
        lines.append(f"| {row['rank']} | {label} | {GROUP_LABELS[row['group']]} | {vi_number(row['mean_abs_pp'], 3)} "
                     f"| {vi_number(row['share_percent'], 1)}% |")
    lines += [
        "",
        f"![Tầm quan trọng SHAP](figures/{FIGURE_IMPORTANCE})",
        "",
        f"- **{top['label']}** đứng đầu với {vi_number(top['share_percent'], 1)}% tổng |đóng góp|; ba yếu tố đứng "
        f"đầu ({', '.join(importance['label'].head(3))}) chiếm {vi_number(top3, 1)}%.",
        f"- Theo nhóm: {len(importance) - len(environment)} yếu tố **cá nhân** chiếm "
        f"{vi_number(shares[GROUP_INDIVIDUAL], 1)}%, {len(environment)} chỉ số **môi trường** chiếm "
        f"{vi_number(shares[GROUP_ENVIRONMENT], 1)}%"
        + (f" (cao nhất là {environment.iloc[0]['label']}, hạng {environment.iloc[0]['rank']}/{len(importance)})"
           if len(environment) else "") + ".",
        f"- Các biến bối cảnh ({_labels(sorted(guidelines.PROXY_FEATURES, key=FEATURE_NAMES.index))}) chiếm "
        f"{vi_number(shares['proxy'], 1)}%; ứng dụng không nêu chúng thành \"lý do\" cho người dùng.",
        "",
        "Tỉ trọng của nhóm môi trường cho biết mô hình *dùng* các chỉ số này bao nhiêu khi tính điểm, không cho "
        "biết ô nhiễm gây ra bao nhiêu ca đột quỵ. Chỉ số môi trường là giá trị cấp vùng đô thị, nên còn mang "
        "theo những khác biệt khác giữa các vùng (khí hậu, cơ cấu dân số, kinh tế); phân tích có hiệu chỉnh nằm "
        "trong `reports/sensitivity_report.md`.",
        "",
        "## 3. Mô hình phản ứng thế nào theo giá trị",
        "",
        f"![Phụ thuộc SHAP](figures/{FIGURE_DEPENDENCE})",
        "",
        "Mỗi chấm là một hồ sơ trong mẫu; chấm nằm trên đường 0 nghĩa là giá trị đó đẩy nguy cơ dự đoán lên so "
        "với mức nền. Hồ sơ để trống biến đang xét không được vẽ. PM2.5 và NO2 là giá trị cấp vùng nên các chấm "
        "xếp thành cột dọc (mọi người trong một vùng × năm mang cùng một giá trị).",
        "",
        "| Yếu tố | Hồ sơ có giá trị | Nhóm 20% thấp nhất | Trung vị đóng góp | Nhóm 20% cao nhất | Trung vị đóng góp "
        "| Khoảng đóng góp | Tương quan hạng |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for _, row in dependence.iterrows():
        decimals = FEATURES[row["feature"]].decimals
        lines.append(
            f"| {row['label']} ({row['unit']}) | {_n(row['n'])} | ≤ {vi_number(row['low_cut'], decimals)} "
            f"| {signed_pp(row['low_median_pp'] / 100, 2)} | ≥ {vi_number(row['high_cut'], decimals)} "
            f"| {signed_pp(row['high_median_pp'] / 100, 2)} "
            f"| {signed_pp(row['min_pp'] / 100, 2)} đến {signed_pp(row['max_pp'] / 100, 2)} "
            f"| {vi_number(row['spearman'], 2)} |"
        )
    lines += [
        "",
        "Đơn vị của các cột đóng góp là điểm phần trăm nguy cơ; \"tương quan hạng\" là hệ số Spearman giữa giá "
        "trị của yếu tố và đóng góp SHAP của chính nó trong mẫu. Bảng này mô tả hình dạng hàm mà mô hình đã học, "
        "không phải quan hệ liều lượng - đáp ứng trong cơ thể người.",
        "",
        "## 4. Đối chiếu với khuyến cáo y khoa",
        "",
        "Với mỗi hồ sơ, hướng đóng góp của từng yếu tố được so với hướng mà y văn kỳ vọng cho giá trị đó (định "
        "nghĩa trong `src/stroke_advisor/guidelines.py`; ví dụ tăng huyết áp phải đẩy nguy cơ lên, PM2.5 từ "
        f"{vi_number(guidelines.PM25_EPA, 0)} µg/m³ phải đẩy lên và dưới {vi_number(guidelines.PM25_WHO, 0)} µg/m³ "
        f"phải kéo xuống). Đóng góp nhỏ hơn {vi_number(guidelines.NEGLIGIBLE * 100, 1)} điểm phần trăm được xếp "
        "vào \"không đáng kể\"; giá trị ở vùng trung gian hoặc bỏ trống không có kỳ vọng nên không được đánh giá.",
        "",
        "| Yếu tố | Nhóm | Phù hợp | Trái khuyến cáo | Không có kỳ vọng rõ | Không đáng kể | Phù hợp / đánh giá được "
        "| Nguồn |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for _, row in concordance.iterrows():
        guide = guidelines.GUIDELINES[row["feature"]]
        group = GROUP_LABELS[row["group"]]
        if row["feature"] in guidelines.PROXY_FEATURES:
            lines.append(f"| {row['label']} | {group} | - | - | *biến bối cảnh* ({pct(row[guidelines.PROXY], 0)}) "
                         f"| {pct(row[guidelines.NEGLIGIBLE_EFFECT], 0)} | - | {guide.source} |")
            continue
        ratio = "-" if not row["judged"] else f"{pct(row['agreement'], 0)} ({_n(row['judged'])} hồ sơ)"
        lines.append(
            f"| {row['label']} | {group} | {pct(row[guidelines.CONSISTENT], 0)} | {pct(row[guidelines.INCONSISTENT], 0)} "
            f"| {pct(row[guidelines.NO_GUIDELINE], 0)} | {pct(row[guidelines.NEGLIGIBLE_EFFECT], 0)} | {ratio} "
            f"| {guide.source} |"
        )
    notable = concordance[concordance[guidelines.INCONSISTENT] >= NOTABLE_INCONSISTENT].sort_values(
        guidelines.INCONSISTENT, ascending=False)
    weak = concordance[(concordance["judged"] >= MIN_JUDGED) & (concordance["agreement"] < LOW_AGREEMENT)].sort_values(
        "agreement")
    lines += [
        "",
        f"- Gộp mọi yếu tố: trong {_n(agreement['judged'])} cặp (hồ sơ, yếu tố) đánh giá được, "
        f"**{pct(agreement['agreement'], 1)}** có hướng đóng góp phù hợp khuyến cáo."
        if agreement["judged"] else "- Không có cặp (hồ sơ, yếu tố) nào đánh giá được trong mẫu này.",
        "- Yếu tố có đóng góp trái khuyến cáo ở từ "
        f"{pct(NOTABLE_INCONSISTENT, 0)} số hồ sơ trở lên: "
        + ("; ".join(f"{row['label']} ({pct(row[guidelines.INCONSISTENT], 0)})" for _, row in notable.iterrows())
           if len(notable) else "không có") + ".",
        f"- Yếu tố mà dưới {pct(LOW_AGREEMENT, 0)} số hồ sơ đánh giá được đi đúng hướng khuyến cáo (xét khi có từ "
        f"{MIN_JUDGED} hồ sơ đánh giá được): "
        + ("; ".join(f"{row['label']} ({pct(row['agreement'], 0)} trên {_n(row['judged'])} hồ sơ)"
                     for _, row in weak.iterrows()) if len(weak) else "không có") + ".",
        ("- Mô hình này bị **ràng buộc đơn điệu** ở " + f"{len(monotone)} yếu tố ({_labels(monotone)}): hướng của "
         "các yếu tố đó khớp khuyến cáo một phần là do thiết kế, không hoàn toàn do mô hình tự học được."
         if monotone else
         "- Mô hình này không bị ràng buộc đơn điệu: hướng tác động trong bảng là do mô hình tự học từ dữ liệu."),
        "",
        "Cách đọc: \"phù hợp\" chỉ nói hướng của mô hình trùng với hiểu biết lâm sàng, không chứng minh quan hệ "
        "nhân quả. \"Trái khuyến cáo\" là dấu hiệu mô hình học từ đặc thù của dữ liệu hoặc từ tương tác với yếu "
        "tố khác; với nhãn *đã từng* đột quỵ, một cách giải thích có thể là người bệnh đã thay đổi lối sống *sau* "
        "biến cố (bỏ thuốc, bớt rượu bia), nhưng dữ liệu cắt ngang không cho phép kiểm chứng điều đó. Ứng dụng "
        "gắn nhãn đối chiếu này cho từng dự đoán và không nêu đóng góp trái khuyến cáo thành \"lý do\".",
        "",
        "## 5. Ví dụ cục bộ: ba hồ sơ mẫu",
        "",
    ]
    for name, entry in examples.items():
        explanation = explanations[name]
        up, down = explanation.increasing[:3], explanation.decreasing[:3]
        lines += [
            f"### {name}",
            "",
            f"Nguy cơ ước tính **{pct(explanation.probability)}** (mức nền {pct(explanation.base_value)}), nhóm "
            f"**{entry['band']}**, cao hơn {share_below(entry['percentile'])}% hồ sơ tham chiếu; "
            + ("từ ngưỡng sàng lọc trở lên." if entry["flagged"] else "dưới ngưỡng sàng lọc."),
            "",
            "- Đẩy nguy cơ lên nhiều nhất: " + ("; ".join(
                f"{c.label} = {c.value_text} ({signed_pp(c.contribution, 2)})" for c in up) or "không có") + ".",
            "- Kéo nguy cơ xuống nhiều nhất: " + ("; ".join(
                f"{c.label} = {c.value_text} ({signed_pp(c.contribution, 2)})" for c in down) or "không có") + ".",
            f"- Cộng tính: mức nền + tổng {len(FEATURE_NAMES)} đóng góp lệch nguy cơ dự đoán "
            f"{_gap(entry['additivity_gap'])} điểm phần trăm.",
        ]
        if entry["out_of_range"]:
            lines.append(f"- Giá trị nằm ngoài khoảng dữ liệu huấn luyện: {_labels(entry['out_of_range'])} - mô "
                         "hình đang ngoại suy ở các yếu tố này.")
        lines.append("")
    comparison_name = next((name for name, entry in examples.items()
                            if any(key in entry for key in ("lime", "lime_error", "anchor", "anchor_error"))), None)
    lines += [
        f"![Ví dụ giải thích cục bộ](figures/{FIGURE_LOCAL})",
        "",
        f"Mỗi ô vẽ {LOCAL_TOP} yếu tố mạnh nhất của một hồ sơ và gộp phần còn lại; thang ngang của mỗi ô khác nhau. "
        "Đơn vị trong ngoặc ở trên là điểm phần trăm nguy cơ.",
        "",
        "## 6. Đối chứng SHAP - LIME - Anchor trên một hồ sơ",
        "",
    ]
    if comparison_name is None:
        lines += ["Không có hồ sơ đối chứng.", ""]
    else:
        entry = examples[comparison_name]
        explanation = explanations[comparison_name]
        lines += [
            f"Hồ sơ: *{comparison_name}* (nguy cơ ước tính {pct(explanation.probability)}).",
            "",
            f"- **SHAP ({COMPARISON_TOP} yếu tố mạnh nhất):** " + "; ".join(
                f"{c.label} = {c.value_text} ({signed_pp(c.contribution, 2)})"
                for c in explanation.contributions[:COMPARISON_TOP]) + ".",
        ]
        if "lime" in entry:
            lines.append(f"- **LIME ({len(entry['lime'])} điều kiện mạnh nhất, trọng số của mô hình tuyến tính xấp "
                         "xỉ quanh hồ sơ):** " + "; ".join(
                             f"{row['Điều kiện']} ({vi_number(row['Trọng số LIME'], 4)})" for row in entry["lime"]) + ".")
            versus = entry.get("shap_vs_lime")
            if versus:
                lines.append(
                    f"- **SHAP so với LIME:** {len(versus['shared'])}/{len(versus['lime_features'])} yếu tố LIME chọn "
                    f"cũng nằm trong {versus['top']} yếu tố SHAP mạnh nhất ({_labels(versus['shared'])}); "
                    f"{len(versus['same_sign'])}/{len(versus['lime_features'])} yếu tố LIME chọn có cùng dấu với "
                    "đóng góp SHAP của chính yếu tố đó."
                )
        elif "lime_error" in entry:
            lines.append(f"- **LIME:** không chạy được trong lần này (`{entry['lime_error']}`).")
        if "anchor" in entry:
            anchor = entry["anchor"]
            rule = " VÀ ".join(anchor["rule"]) or "(không cần điều kiện nào)"
            lines.append(
                f"- **Anchor:** NẾU {rule} THÌ mô hình xếp \"{anchor['decision']}\" (độ chính xác "
                f"{pct(anchor['precision'], 0)}, độ phủ {pct(anchor['coverage'], 0)} trên hồ sơ nền)."
            )
        elif "anchor_error" in entry:
            lines.append(f"- **Anchor:** không chạy được trong lần này (`{entry['anchor_error']}`).")
        lines += [
            "",
            "Ba phương pháp trả lời ba câu hỏi khác nhau nên không kỳ vọng trùng khít: SHAP chia chênh lệch so với "
            "mức nền cho từng yếu tố (và cộng lại đúng bằng nguy cơ), LIME xấp xỉ mô hình bằng một đường thẳng "
            "quanh hồ sơ, Anchor tìm điều kiện đủ để quyết định sàng lọc không đổi. LIME và Anchor chỉ dùng để "
            "đối chứng; ứng dụng hiển thị SHAP.",
            "",
        ]
    lines += [
        "## 7. Giới hạn của lời giải thích",
        "",
        "- SHAP giải thích **mô hình**, không giải thích **cơ thể người**: đóng góp lớn không có nghĩa là nguyên "
        "nhân gây bệnh, và thay đổi một yếu tố ngoài đời không bảo đảm nguy cơ thay đổi đúng bằng đóng góp của nó.",
        "- Nhãn là tự khai và mang tính hiện mắc (đã từng đột quỵ, còn sống và trả lời khảo sát); mô hình học từ "
        "người trưởng thành ở các vùng đô thị Hoa Kỳ nên lời giải thích chưa chắc đúng cho quần thể khác.",
        "- SHAP can thiệp giả định các yếu tố độc lập khi thay giá trị. Các yếu tố tương quan (tuổi và bệnh nền; "
        "các chỉ số môi trường với nhau) chia sẻ đóng góp theo cách phụ thuộc vào mô hình, nên thứ hạng giữa "
        "những yếu tố gần nhau không nên đọc quá chi tiết.",
        "- Chỉ số môi trường là giá trị trung bình của cả vùng đô thị, không phải phơi nhiễm của từng người.",
        f"- Kết quả tính trên một mẫu {_n(sample['rows'])} hồ sơ; LIME và Anchor còn phụ thuộc lấy mẫu ngẫu "
        "nhiên nên dao động nhẹ giữa các lần chạy.",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    return REPORT_PATH


def _json_default(value: Any) -> Any:
    return value.item() if hasattr(value, "item") else str(value)


def run(
    fast: bool = False,
    log: Logger = _say,
    engine_path: Path | str | None = None,
    dataset_path: Path | str = config.DATASET_PATH,
) -> dict[str, Any]:
    """Tính SHAP trên mẫu của tập kiểm định ngoài, ghi bảng + hình + báo cáo; trả về bản tóm tắt.

    ``fast=True``: mẫu 1.000 hồ sơ - chỉ để kiểm tra pipeline. Mô hình chỉ được đọc, không bao giờ bị ghi lại.
    """
    config.ensure_dirs()
    started = time.time()
    engine_path = engine_path or config.engine_path(fast)
    engine = PredictionEngine.load(engine_path)
    explainer = engine.explainer
    rows = FAST_ROWS if fast else SAMPLE_ROWS
    if explainer.method != TREE_SHAP:
        rows = min(rows, PERMUTATION_SAMPLE)
    frame, y, test_rows = load_test_sample(dataset_path, rows)
    log(f"{METHOD_LABELS[explainer.method]} cho {engine.metadata.get('model_label', 'mô hình')} trên {len(frame):,} "
        f"hồ sơ (trong {test_rows:,} hồ sơ năm {config.TEST_YEAR})" + (" (chế độ chạy thử)" if fast else ""))

    values, base = shap_matrix(explainer, frame, log=log)
    gaps = np.abs(values.sum(axis=1) + base - engine.predict_proba_frame(frame))
    sample = {
        "rows": len(frame),
        "test_rows": int(test_rows),
        "strokes": int(y.sum()),
        "base_value": float(base),
        "additivity_gap": float(gaps.max()),
        "additivity_mean_gap": float(gaps.mean()),
    }
    log(f"Sai lệch cộng tính lớn nhất: {sample['additivity_gap']:.2e}")

    importance = global_importance(values)
    concordance = concordance_summary(frame, values)
    dependence = dependence_summary(frame, values)
    examples, explanations = local_examples(engine, log=log)

    tables, figures = config.TABLES_DIR, config.FIGURES_DIR
    importance.to_csv(tables / "shap_global_importance.csv", index=False)
    concordance.to_csv(tables / "shap_guideline_concordance.csv", index=False)
    (tables / "local_explanation_examples.json").write_text(
        json.dumps(examples, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8"
    )
    plot_importance(importance, figures / FIGURE_IMPORTANCE)
    plot_dependence(frame, values, figures / FIGURE_DEPENDENCE)
    plot_local(explanations, figures / FIGURE_LOCAL)
    report = write_report(engine=engine, engine_path=engine_path, sample=sample, importance=importance,
                          concordance=concordance, dependence=dependence, examples=examples,
                          explanations=explanations, fast=fast)
    agreement = overall_agreement(concordance)
    log(f"Đứng đầu: {importance.iloc[0]['label']} ({importance.iloc[0]['share_percent']:.1f}%); phù hợp khuyến cáo "
        f"{agreement['agreement']:.1%} -> {report} ({(time.time() - started) / 60:.1f} phút)")
    return {
        "fast": bool(fast),
        "method": explainer.method,
        "model": engine.metadata.get("model_label"),
        **sample,
        "importance": importance,
        "group_shares": group_shares(importance),
        "guideline_agreement": agreement,
        "dependence": dependence.to_dict(orient="records"),
        "tables": ["shap_global_importance.csv", "shap_guideline_concordance.csv", "local_explanation_examples.json"],
        "figures": [FIGURE_IMPORTANCE, FIGURE_DEPENDENCE, FIGURE_LOCAL],
        "report": str(report),
    }
