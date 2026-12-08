"""Phân tích độ nhạy: môi trường đóng góp bao nhiêu, và điều gì xảy ra nếu thêm những biến đã chủ động loại.

Ba câu hỏi, ba phép thử tách biệt - không phép nào được dùng để chọn mô hình:

1. **Khả năng dự đoán.** Cùng một thuật toán (LightGBM tham số mặc định), cùng các fold theo vùng đô thị và cùng
   năm kiểm định ngoài 2025; chỉ thay *tập biến*. Chênh lệch được đo trên cùng các hồ sơ, khoảng tin cậy lấy
   mẫu lại *theo vùng* (biến môi trường là biến cấp vùng, các hồ sơ cùng vùng không độc lập).
2. **Mối liên hệ.** Hồi quy logistic có hiệu chỉnh theo yếu tố cá nhân, sai số chuẩn vững theo cụm vùng đô thị;
   kết quả là tỉ số chênh (OR) cho mỗi khoảng tứ phân vị (IQR) của từng chỉ số môi trường. Lặp lại trên dữ liệu
   2025 để xem kết quả có tái lập không.
3. **Hành vi của mô hình triển khai.** Giữ nguyên hồ sơ, chỉ đổi chỉ số môi trường: nguy cơ ước tính trung bình
   thay đổi bao nhiêu? Đây là điều người dùng thật sự nhìn thấy trên web.

Các biến bị loại khỏi mô hình triển khai (thuốc đang dùng, hậu quả của đột quỵ, học vấn/chủng tộc...) được thêm
lại ở phép thử 1 để định lượng cái giá của việc loại chúng - con số ấy giải thích vì sao một mô hình "điểm cao
hơn" không phải là mô hình tốt hơn.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from . import config, evaluation, viz
from .data import Split, load_splits
from .formatting import vi_number
from .modeling import cross_validate, fit_model, grouped_folds, positive_proba, reference_pipeline
from .schema import ENVIRONMENT_FEATURES, FEATURE_NAMES, FEATURES, INDIVIDUAL_FEATURES

Logger = Callable[[str], None]

CACHE_DIR = config.MODELS_DIR / "cache"
FAST_ROWS = 120_000
REPORT_PATH = config.REPORTS_DIR / "sensitivity_report.md"

OTHER_CONDITIONS = ["x_asthma", "x_arthritis", "x_cancer"]
SES = ["x_education", "x_race", "x_married", "x_owns_home", "x_employment"]
MEDICATION = ["x_bp_medication", "x_chol_medication"]
CONSEQUENCES = ["x_general_health", "x_difficulty_walking"]
SES_CONFOUNDERS = ["x_education", "x_race", "x_owns_home"]   # hiệu chỉnh trong hồi quy (không lấy việc làm: hậu quả)

REFERENCE_SET = "deployed"


@dataclass(frozen=True)
class FeatureSet:
    key: str
    label: str
    columns: tuple[str, ...]
    verdict: str     # dùng / không dùng trong mô hình triển khai
    why: str


FEATURE_SETS: tuple[FeatureSet, ...] = (
    FeatureSet("individual", "Chỉ yếu tố cá nhân (14 biến)", tuple(INDIVIDUAL_FEATURES), "Đối chứng",
               "Bỏ toàn bộ biến môi trường để đo phần đóng góp của chúng."),
    FeatureSet(REFERENCE_SET, "Cá nhân + môi trường (19 biến)", tuple(FEATURE_NAMES), "Triển khai",
               "Tập biến của mô hình triển khai."),
    FeatureSet("other_conditions", "+ hen, viêm khớp, ung thư", tuple(FEATURE_NAMES + OTHER_CONDITIONS),
               "Không dùng", "Không có cơ chế trực tiếp với đột quỵ; biểu mẫu dài hơn mà lợi ích không đáng kể."),
    FeatureSet("ses", "+ học vấn, chủng tộc, hôn nhân, nhà ở, việc làm", tuple(FEATURE_NAMES + SES), "Không dùng",
               "Chấm điểm một người theo chủng tộc hay hoàn cảnh kinh tế là không công bằng; “không thể làm việc” "
               "còn là hậu quả của đột quỵ."),
    FeatureSet("medication", "+ đang dùng thuốc huyết áp, thuốc mỡ máu", tuple(FEATURE_NAMES + MEDICATION),
               "Không dùng", "Sau đột quỵ gần như ai cũng được kê các thuốc này: biến mang thông tin của chính "
               "kết cục (rò rỉ nhãn)."),
    FeatureSet("consequences", "+ sức khỏe tự đánh giá, khó đi lại", tuple(FEATURE_NAMES + CONSEQUENCES),
               "Không dùng", "Là hậu quả của đột quỵ, không phải yếu tố có trước nó (rò rỉ nhãn)."),
)


def _say(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


# --- Dữ liệu -----------------------------------------------------------------
def _codes_as_category(series: pd.Series) -> pd.Categorical:
    """Cột phụ ``x_*`` là mã số của khảo sát: đổi thành nhãn phân loại, ô trống thành "Unknown"."""
    text = series.round().astype("Int64").astype("string").fillna("Unknown")
    return pd.Categorical(text)


def frame_for(split: Split, columns: tuple[str, ...] | list[str]) -> pd.DataFrame:
    """Ma trận đầu vào cho một tập biến: cột lược đồ giữ nguyên, cột ``x_*`` thành biến phân loại."""
    parts = {name: split.X[name] for name in columns if name in FEATURES}
    parts.update({name: _codes_as_category(split.extra[name]) for name in columns if name not in FEATURES})
    return pd.DataFrame(parts, index=split.X.index)[list(columns)]


def _subsample(split: Split, rows: int, seed: int) -> Split:
    if len(split) <= rows:
        return split
    keep = np.sort(np.random.default_rng(seed).choice(len(split), rows, replace=False))
    return Split(split.X.iloc[keep].reset_index(drop=True), split.y.iloc[keep].reset_index(drop=True),
                 split.groups[keep], split.year[keep], split.extra.iloc[keep].reset_index(drop=True))


# --- 1. Khả năng dự đoán theo tập biến -----------------------------------------
def _stamp(dev: Split, test: Split, columns: tuple[str, ...], n_folds: int) -> str:
    text = f"{len(dev)}|{int(dev.y.sum())}|{len(test)}|{n_folds}|{columns}"
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def _evaluate_set(spec: FeatureSet, dev: Split, test: Split, folds, log: Logger) -> dict[str, Any]:
    """Kiểm định chéo theo vùng + huấn luyện lại trên toàn bộ dữ liệu phát triển để chấm năm 2025 (có lưu tạm)."""
    cache = CACHE_DIR / f"sensitivity_{spec.key}.joblib"
    stamp = _stamp(dev, test, spec.columns, len(folds))
    if cache.is_file():
        saved = joblib.load(cache)
        if saved.get("stamp") == stamp:
            log(f"{spec.label}: dùng lại kết quả đã lưu")
            return saved
    started = time.time()
    columns = list(spec.columns)
    X_dev = frame_for(dev, columns)
    result = cross_validate(lambda: reference_pipeline(columns), X_dev, dev.y, folds)
    model = fit_model(reference_pipeline(columns), X_dev, dev.y)
    del X_dev
    test_proba = positive_proba(model, frame_for(test, columns))
    del model
    saved = {"stamp": stamp, "oof": result.oof.astype(np.float32), "folds": result.folds,
             "test": test_proba.astype(np.float32)}
    joblib.dump(saved, cache, compress=3)
    summary = result.summary()
    log(f"{spec.label}: AUC-PR kiểm định chéo {summary['auc_pr_mean']:.4f} ± {summary['auc_pr_std']:.4f}, "
        f"năm 2025 {evaluation.ranking_metrics(test.y, test_proba)['auc_pr']:.4f} "
        f"({(time.time() - started) / 60:.1f} phút)")
    return saved


def feature_set_table(dev: Split, test: Split, folds, n_boot: int, log: Logger) -> pd.DataFrame:
    """Một dòng cho mỗi tập biến; chênh lệch tính so với tập biến triển khai, trên cùng các hồ sơ."""
    runs = {spec.key: _evaluate_set(spec, dev, test, folds, log) for spec in FEATURE_SETS}
    reference = runs[REFERENCE_SET]
    rows = []
    for spec in FEATURE_SETS:
        run_ = runs[spec.key]
        cv, test_metrics = run_["folds"], evaluation.ranking_metrics(test.y, run_["test"])
        row: dict[str, Any] = {
            "key": spec.key, "feature_set": spec.label, "n_features": len(spec.columns), "verdict": spec.verdict,
            "cv_auc_pr": cv["auc_pr"].mean(), "cv_auc_pr_std": cv["auc_pr"].std(ddof=1),
            "cv_roc_auc": cv["roc_auc"].mean(), "cv_roc_auc_std": cv["roc_auc"].std(ddof=1),
            "test_auc_pr": test_metrics["auc_pr"], "test_roc_auc": test_metrics["roc_auc"],
        }
        if spec.key != REFERENCE_SET:
            fold_delta = cv["auc_pr"].to_numpy() - reference["folds"]["auc_pr"].to_numpy()
            delta = evaluation.paired_bootstrap_delta(test.y, run_["test"], reference["test"], n_boot=n_boot,
                                                      groups=test.groups)
            row.update({
                "cv_delta_auc_pr": fold_delta.mean(), "cv_folds_better": int((fold_delta > 0).sum()),
                "test_delta_auc_pr": delta["auc_pr"]["delta"], "test_delta_auc_pr_lower": delta["auc_pr"]["ci_lower"],
                "test_delta_auc_pr_upper": delta["auc_pr"]["ci_upper"],
                "test_delta_roc_auc": delta["roc_auc"]["delta"], "test_delta_roc_auc_lower": delta["roc_auc"]["ci_lower"],
                "test_delta_roc_auc_upper": delta["roc_auc"]["ci_upper"],
            })
        rows.append(row)
    table = pd.DataFrame(rows).set_index("key")
    table.attrs["n_folds"] = len(folds)
    return table


# --- 2. Mối liên hệ có hiệu chỉnh ----------------------------------------------
_AGE_EDGES = [17, 24, 29, 34, 39, 44, 49, 54, 59, 64, 69, 74, 79, 200]
_BMI_EDGES = [0, 18.5, 25, 30, 35, 200]


def _adjustment_matrix(split: Split, ses: bool) -> np.ndarray:
    """Biến giả cho mọi yếu tố cá nhân (tuổi theo nhóm 5 năm, BMI theo phân loại WHO) và năm khảo sát."""
    X = split.X
    columns: dict[str, Any] = {
        "age_band": pd.cut(X["age"], _AGE_EDGES).astype(str),
        "bmi_band": pd.cut(X["bmi"], _BMI_EDGES, right=False).astype(str),   # BMI trống thành nhóm "nan" riêng
        "year": pd.Series(split.year, index=X.index).astype(str),
    }
    for name in INDIVIDUAL_FEATURES:
        if name not in ("age", "bmi"):
            columns[name] = X[name].astype(str)
    if ses:
        for name in SES_CONFOUNDERS:
            columns[name] = pd.Series(_codes_as_category(split.extra[name]), index=X.index).astype(str)
    dummies = pd.get_dummies(pd.DataFrame(columns), drop_first=True, dtype=np.float32)
    return dummies.to_numpy()


def _cluster_logit(y: np.ndarray, base: np.ndarray, exposure: np.ndarray, groups: np.ndarray):
    """Hồi quy logistic; trả về (hệ số, sai số chuẩn vững theo cụm) của các cột phơi nhiễm."""
    import statsmodels.api as sm

    exog = np.column_stack([np.ones(len(y)), base, exposure]).astype(np.float64)
    fitted = sm.GLM(y, exog, family=sm.families.Binomial()).fit(cov_type="cluster", cov_kwds={"groups": groups})
    k = exposure.shape[1]
    return np.asarray(fitted.params)[-k:], np.asarray(fitted.bse)[-k:]


def _or_rows(beta: np.ndarray, se: np.ndarray, names: list[str], **info: Any) -> list[dict[str, Any]]:
    from scipy.stats import norm

    return [{"feature": name, "odds_ratio": float(np.exp(b)), "ci_lower": float(np.exp(b - 1.96 * s)),
             "ci_upper": float(np.exp(b + 1.96 * s)), "p_value": float(2 * norm.sf(abs(b / s))), **info}
            for name, b, s in zip(names, beta, se)]


def odds_ratio_table(dev: Split, test: Split, log: Logger) -> pd.DataFrame:
    """OR cho mỗi IQR của từng chỉ số môi trường, theo bốn cách dựng mô hình.

    * ``individual``: mỗi chỉ số một mô hình, hiệu chỉnh theo yếu tố cá nhân và năm khảo sát.
    * ``individual_ses``: thêm học vấn, chủng tộc, sở hữu nhà (kinh tế - xã hội là yếu tố gây nhiễu chính của ô nhiễm).
    * ``joint``: PM2.5, NO2, ozone và nhiệt độ cùng lúc (hiệu chỉnh như ``individual_ses``).
    * ``replication_2025``: như ``individual_ses`` nhưng trên dữ liệu 2025, độc lập với dữ liệu phát triển.

    IQR và trung vị luôn lấy từ dữ liệu phát triển để các dòng so sánh được với nhau.
    """
    env_dev = dev.X[ENVIRONMENT_FEATURES].astype(float)
    median, iqr = env_dev.median(), env_dev.quantile(0.75) - env_dev.quantile(0.25)
    rows: list[dict[str, Any]] = []

    def fit(split: Split, base: np.ndarray, names: list[str], model: str) -> None:
        exposure = ((split.X[names].astype(float) - median[names]) / iqr[names]).to_numpy()
        keep = ~np.isnan(exposure).any(axis=1)
        beta, se = _cluster_logit(split.y.to_numpy()[keep], base[keep], exposure[keep], split.groups[keep])
        rows.extend(_or_rows(beta, se, names, model=model, n=int(keep.sum()),
                             areas=int(len(np.unique(split.groups[keep])))))

    for model, split, ses in (("individual", dev, False), ("individual_ses", dev, True),
                              ("replication_2025", test, True)):
        base = _adjustment_matrix(split, ses)
        for name in ENVIRONMENT_FEATURES:
            fit(split, base, [name], model)
        if model == "individual_ses":
            fit(split, base, ["pm25", "no2", "ozone", "temperature"], "joint")
        log(f"Hồi quy hiệu chỉnh ({model}): xong")
        del base
    table = pd.DataFrame(rows)
    table["iqr"] = table["feature"].map(iqr)
    table["label"] = table["feature"].map(lambda name: FEATURES[name].label)
    return table[["model", "feature", "label", "iqr", "odds_ratio", "ci_lower", "ci_upper", "p_value", "n", "areas"]]


# --- 3. Mô hình triển khai phản ứng thế nào --------------------------------------
def model_response(engine, sample: pd.DataFrame, reference: pd.DataFrame, points: int = 9) -> tuple[pd.DataFrame, dict]:
    """Nguy cơ ước tính trung bình của ``sample`` khi đặt một chỉ số môi trường ở từng mức.

    Trả về đường phản ứng và bảng tóm tắt: mức thấp/cao là phân vị 10/90 của dữ liệu phát triển (``reference``);
    ``joint`` đổi cùng lúc ba chỉ số có căn cứ khuyến cáo (PM2.5, NO2, ngày không khí xấu).
    """
    def mean_risk(changes: dict[str, float]) -> float:
        return float(engine.predict_proba_frame(sample.assign(**changes)).mean())

    low, high = reference.quantile(0.10), reference.quantile(0.90)
    curve, summary = [], {}
    for name in ENVIRONMENT_FEATURES:
        feature = FEATURES[name]
        for value in np.linspace(feature.train_min, feature.train_max, points):
            curve.append({"feature": name, "value": float(value), "mean_risk": mean_risk({name: float(value)})})
        at_low, at_high = mean_risk({name: float(low[name])}), mean_risk({name: float(high[name])})
        summary[name] = {"label": feature.label, "unit": feature.unit, "low": float(low[name]),
                         "high": float(high[name]), "risk_low": at_low, "risk_high": at_high,
                         "ratio": at_high / at_low}
    actionable = ["pm25", "no2", "unhealthy_days"]
    at_low = mean_risk({name: float(low[name]) for name in actionable})
    at_high = mean_risk({name: float(high[name]) for name in actionable})
    summary["joint"] = {"features": actionable, "risk_low": at_low, "risk_high": at_high, "ratio": at_high / at_low}
    return pd.DataFrame(curve), summary


# --- 4. So với cách xếp hạng đơn giản --------------------------------------------
WORKING_AGE = (18, 64)
_RULE_FLAGS = ("hypertension", "heart_attack", "coronary_disease")


def simple_scores(X: pd.DataFrame, seed: int = config.RANDOM_STATE) -> dict[str, np.ndarray]:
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


_RANKING_LABELS = {"model": "Mô hình triển khai", "risk_count": "Đếm số yếu tố nguy cơ", "age_only": "Chỉ xếp theo tuổi"}


def baseline_table(test: Split, proba: np.ndarray, thresholds: dict[str, float], n_boot: int) -> pd.DataFrame:
    """Mô hình so với hai cách xếp hạng đơn giản trên dữ liệu 2025: toàn bộ và riêng tuổi lao động.

    ``invited`` = số người mô hình đưa vào diện sàng lọc (vượt ngưỡng) trong nhóm đang xét; mỗi cách xếp hạng được
    mời *đúng chừng ấy người* đứng đầu danh sách của nó, rồi đếm số ca tìm được - phép so công bằng về chi phí.
    """
    y = test.y.to_numpy()
    scores = {"model": np.asarray(proba, dtype=float), **simple_scores(test.X)}
    age = test.X["age"].to_numpy()
    groups = {"Tất cả người trưởng thành": np.ones(len(y), dtype=bool),
              f"Tuổi lao động ({WORKING_AGE[0]}-{WORKING_AGE[1]})": (age >= WORKING_AGE[0]) & (age <= WORKING_AGE[1])}
    rows = []
    for population, mask in groups.items():
        y_g = y[mask]
        invited = int((scores["model"][mask] >= thresholds["screening"]).sum())
        for key, label in _RANKING_LABELS.items():
            score = scores[key][mask]
            top = np.argsort(-score, kind="stable")[:invited]
            found = int(y_g[top].sum())
            row = {"population": population, "ranking": label, "key": key, "n": int(mask.sum()),
                   "strokes": int(y_g.sum()), "auc_pr": float(average_precision_score(y_g, score)),
                   "roc_auc": float(roc_auc_score(y_g, score)), "invited": invited,
                   "found": found, "recall": found / max(1, int(y_g.sum())), "precision": found / max(1, invited)}
            if key != "model":
                delta = evaluation.paired_bootstrap_delta(y_g, scores["model"][mask], score, n_boot=n_boot)
                row.update({"model_minus_roc_auc": delta["roc_auc"]["delta"],
                            "model_minus_roc_auc_lower": delta["roc_auc"]["ci_lower"],
                            "model_minus_roc_auc_upper": delta["roc_auc"]["ci_upper"],
                            "model_minus_auc_pr": delta["auc_pr"]["delta"],
                            "model_minus_auc_pr_lower": delta["auc_pr"]["ci_lower"],
                            "model_minus_auc_pr_upper": delta["auc_pr"]["ci_upper"]})
            rows.append(row)
    return pd.DataFrame(rows)


# --- Hình --------------------------------------------------------------------
def plot_feature_sets(table: pd.DataFrame, path: Path) -> Path:
    """AUC-PR theo tập biến: kiểm định chéo theo vùng (± độ lệch chuẩn) và năm 2025."""
    viz.apply_style()
    ordered = table.iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.6, 0.55 * len(ordered) + 1.6))
    positions = np.arange(len(ordered))
    reference = float(table.loc[REFERENCE_SET, "test_auc_pr"])
    ax.axvline(reference, color=viz.INK_MUTED, linewidth=1, linestyle=(0, (3, 3)))
    ax.errorbar(ordered["cv_auc_pr"], positions + 0.14, xerr=ordered["cv_auc_pr_std"], fmt="o", color=viz.SERIES[0],
                ecolor=viz.SERIES[0], elinewidth=1.4, capsize=0, markersize=6, label="Kiểm định chéo theo vùng (± ĐLC)")
    ax.scatter(ordered["test_auc_pr"], positions - 0.14, s=44, color=viz.SERIES[1], zorder=3,
               label="Kiểm định ngoài 2025")
    for pos, (_, row) in zip(positions, ordered.iterrows()):
        ax.text(row["test_auc_pr"] + 0.0015, pos - 0.14, vi_number(row["test_auc_pr"], 4), va="center", fontsize=8.5,
                color=viz.INK)
    labels = [f"{row['feature_set']}\n({row['verdict'].lower()})" for _, row in ordered.iterrows()]
    ax.set_yticks(positions, labels)
    ax.set_ylim(-0.6, len(ordered) - 0.4)
    ax.grid(axis="y", visible=False)
    viz.comma_ticks(ax, digits=3, axis="x")
    ax.set(xlabel="AUC-PR (cao hơn = xếp hạng tốt hơn)",
           title="Cùng thuật toán, chỉ đổi tập biến: điểm số tăng nhờ biến rò rỉ, không nhờ mô hình giỏi hơn")
    ax.legend(loc="lower right", frameon=False, fontsize=8.5)
    return viz.save(fig, path)


_MODEL_STYLE = {
    "individual": ("Hiệu chỉnh yếu tố cá nhân", viz.SERIES[0], 0.24),
    "individual_ses": ("+ kinh tế - xã hội", viz.SERIES[1], 0.0),
    "replication_2025": ("Lặp lại trên dữ liệu 2025", viz.SERIES[2], -0.24),
}


def plot_odds_ratios(table: pd.DataFrame, path: Path) -> Path:
    """Biểu đồ rừng: OR của đột quỵ cho mỗi IQR của từng chỉ số môi trường."""
    viz.apply_style()
    names = list(reversed(ENVIRONMENT_FEATURES))
    fig, ax = plt.subplots(figsize=(7.6, 0.8 * len(names) + 1.8))
    ax.axvline(1.0, color=viz.INK_MUTED, linewidth=1)
    for model, (label, color, offset) in _MODEL_STYLE.items():
        part = table[table["model"] == model].set_index("feature").reindex(names)
        y = np.arange(len(names)) + offset
        ax.errorbar(part["odds_ratio"], y, xerr=[part["odds_ratio"] - part["ci_lower"],
                                                 part["ci_upper"] - part["odds_ratio"]],
                    fmt="o", color=color, ecolor=color, elinewidth=1.4, capsize=0, markersize=5.5, label=label)
    ticks = [f"{FEATURES[name].label}\n(mỗi {vi_number(float(table[table['feature'] == name]['iqr'].iloc[0]), 1)} "
             f"{FEATURES[name].unit})" for name in names]
    ax.set_yticks(np.arange(len(names)), ticks)
    ax.set_ylim(-0.6, len(names) - 0.4)
    ax.set_xscale("log")
    low = min(0.9, float(table["ci_lower"].min()) * 0.98)
    high = max(1.1, float(table["ci_upper"].max()) * 1.02)
    ax.set_xlim(low, high)
    marks = [t for t in (0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.5) if low <= t <= high]
    ax.set_xticks(marks, [vi_number(t, 1) for t in marks])
    ax.minorticks_off()
    ax.grid(axis="y", visible=False)
    ax.set(xlabel="Tỉ số chênh (OR) của đột quỵ cho mỗi khoảng tứ phân vị, khoảng tin cậy 95% theo cụm vùng",
           title="Môi trường và đột quỵ sau khi hiệu chỉnh yếu tố cá nhân")
    ax.legend(loc="lower right", frameon=False, fontsize=8.5)
    return viz.save(fig, path)


def plot_response(curve: pd.DataFrame, path: Path) -> Path:
    """Mô hình triển khai: nguy cơ ước tính trung bình theo từng chỉ số môi trường (các biến khác giữ nguyên)."""
    viz.apply_style()
    fig, axes = plt.subplots(1, len(ENVIRONMENT_FEATURES), figsize=(12.5, 2.9), sharey=True)
    for ax, name in zip(axes, ENVIRONMENT_FEATURES):
        part = curve[curve["feature"] == name]
        ax.plot(part["value"], part["mean_risk"] * 100, color=viz.ACCENT, linewidth=2)
        ax.set_title(FEATURES[name].label, fontsize=9.5)
        ax.set_xlabel(FEATURES[name].unit, fontsize=8.5)
        viz.comma_ticks(ax, digits=1, axis="y")
    axes[0].set_ylabel("Nguy cơ ước tính trung bình (%)")
    low, high = float(curve["mean_risk"].min()) * 100, float(curve["mean_risk"].max()) * 100
    pad = max(0.15, (high - low) * 0.6)
    axes[0].set_ylim(max(0.0, low - pad), high + pad)
    fig.suptitle("Mô hình triển khai phản ứng thế nào khi chỉ đổi chỉ số môi trường", fontsize=11, y=1.03)
    return viz.save(fig, path)


# --- Báo cáo -----------------------------------------------------------------
def _count(value: float) -> str:
    """Số nguyên kiểu Việt: dấu chấm ngăn hàng nghìn."""
    return f"{int(value):,}".replace(",", ".")


def _signed(value: float, digits: int = 4) -> str:
    return ("+" if value >= 0 else "−") + vi_number(abs(value), digits)


def _interval(low: float, high: float, digits: int = 4) -> str:
    return f"{_signed(low, digits)} đến {_signed(high, digits)}"


def environment_summary(sets: pd.DataFrame, odds: pd.DataFrame, response: dict[str, Any]) -> dict[str, Any]:
    """Các con số về môi trường được gắn vào metadata của engine (web và báo cáo cùng đọc một nguồn)."""
    without = sets.loc["individual"]
    gain = {   # (có môi trường) − (không có môi trường)
        "cv_delta_auc_pr": float(-without["cv_delta_auc_pr"]),
        "cv_folds_better": int(sets.attrs.get("n_folds", config.CV_FOLDS) - without["cv_folds_better"]),
        "cv_folds": int(sets.attrs.get("n_folds", config.CV_FOLDS)),
        "test_delta_auc_pr": float(-without["test_delta_auc_pr"]),
        "test_delta_auc_pr_lower": float(-without["test_delta_auc_pr_upper"]),
        "test_delta_auc_pr_upper": float(-without["test_delta_auc_pr_lower"]),
        "test_delta_roc_auc": float(-without["test_delta_roc_auc"]),
        "test_delta_roc_auc_lower": float(-without["test_delta_roc_auc_upper"]),
        "test_delta_roc_auc_upper": float(-without["test_delta_roc_auc_lower"]),
    }
    if gain["test_delta_auc_pr_lower"] > 0:
        gain["verdict"] = "improves"
    elif gain["test_delta_auc_pr_upper"] < 0:
        gain["verdict"] = "worsens"
    else:
        gain["verdict"] = "no_detectable_change"
    main = odds[odds["model"] == "individual_ses"].set_index("feature")
    replication = odds[odds["model"] == "replication_2025"].set_index("feature")
    ratios = {}
    for name in ENVIRONMENT_FEATURES:
        row, again = main.loc[name], replication.loc[name]
        ratios[name] = {
            "label": FEATURES[name].label, "unit": FEATURES[name].unit, "iqr": float(row["iqr"]),
            "odds_ratio": float(row["odds_ratio"]), "ci_lower": float(row["ci_lower"]),
            "ci_upper": float(row["ci_upper"]), "p_value": float(row["p_value"]),
            "replication_odds_ratio": float(again["odds_ratio"]), "replication_ci_lower": float(again["ci_lower"]),
            "replication_ci_upper": float(again["ci_upper"]),
            "replicated": bool((row["ci_lower"] > 1 and again["ci_lower"] > 1)
                               or (row["ci_upper"] < 1 and again["ci_upper"] < 1)),
        }
    return {"predictive_gain": gain, "odds_ratios": ratios, "model_response": response}


_MONOTONE_NOTE = {
    True: "Mô hình triển khai có ràng buộc đơn điệu với PM2.5, NO2 và tỉ lệ ngày không khí xấu: nó không bao giờ cho "
          "điểm thấp hơn khi không khí xấu hơn. Ozone và nhiệt độ là biến bối cảnh, không bị ràng buộc và không được "
          "trình bày như nguyên nhân. Ngoài khoảng giá trị đã học (các vùng đô thị Hoa Kỳ), mô hình giữ nguyên mức ở "
          "biên và web ghi rõ điều đó.",
    False: "Mô hình triển khai **không** có ràng buộc đơn điệu, nên chiều phản ứng ở bảng trên là chiều mô hình tự học "
           "từ dữ liệu; dòng nào có tỉ lệ dưới 1 nghĩa là mô hình cho điểm thấp hơn khi chỉ số ấy cao hơn - một quan hệ "
           "thống kê của dữ liệu, không phải lợi ích của ô nhiễm. Web gắn cảnh báo cho mọi mô phỏng đi ngược khuyến "
           "cáo. Ozone và nhiệt độ là biến bối cảnh, không được trình bày như nguyên nhân.",
}

_GAIN_SENTENCE = {
    "improves": "Biến môi trường **cải thiện** khả năng xếp hạng trên dữ liệu 2025 (khoảng tin cậy nằm hoàn toàn trên 0), "
                "nhưng mức cải thiện nhỏ so với các yếu tố cá nhân.",
    "worsens": "Biến môi trường **làm giảm nhẹ** khả năng xếp hạng trên dữ liệu 2025 (khoảng tin cậy nằm dưới 0).",
    "no_detectable_change": "**Không phát hiện được thay đổi** về khả năng xếp hạng khi thêm biến môi trường: khoảng tin cậy "
                            "của chênh lệch chứa 0.",
}


def _odds_sentence(name: str, item: dict[str, Any]) -> str:
    ratio = (f"OR {vi_number(item['odds_ratio'], 3)} (KTC 95% {vi_number(item['ci_lower'], 3)}–"
             f"{vi_number(item['ci_upper'], 3)})")
    again = (f"năm 2025: {vi_number(item['replication_odds_ratio'], 3)} "
             f"({vi_number(item['replication_ci_lower'], 3)}–{vi_number(item['replication_ci_upper'], 3)})")
    if item["replicated"]:
        status = "tái lập được trên dữ liệu 2025"
    elif item["ci_lower"] > 1 or item["ci_upper"] < 1:
        status = "có ý nghĩa trên dữ liệu phát triển nhưng **không** tái lập rõ trên dữ liệu 2025"
    else:
        status = "khoảng tin cậy chứa 1 - không kết luận được có liên hệ"
    return (f"- **{item['label']}** (mỗi {vi_number(item['iqr'], 1)} {item['unit']}): {ratio}; {again} - {status}.")


def _excluded_sentence(sets: pd.DataFrame) -> str:
    """Tập biến bị loại nào thật sự nâng điểm số (khoảng tin cậy của chênh lệch nằm trên 0)?"""
    excluded = sets[sets["verdict"] == "Không dùng"]
    raised = [row["feature_set"].lstrip("+ ") for _, row in excluded.iterrows() if row["test_delta_auc_pr_lower"] > 0]
    flat = [row["feature_set"].lstrip("+ ") for _, row in excluded.iterrows() if row["test_delta_auc_pr_lower"] <= 0]
    parts = []
    if raised:
        parts.append("Nâng điểm số rõ rệt (khoảng tin cậy nằm trên 0): " + "; ".join(raised) + ".")
    if flat:
        parts.append("Không đổi đáng kể: " + "; ".join(flat) + ".")
    parts.append("Điểm số cao hơn ở đây không có nghĩa là mô hình tốt hơn: biến là hậu quả của đột quỵ thì vô dụng khi "
                 "sàng lọc người *chưa* đột quỵ, còn biến kinh tế - xã hội thì biến điểm nguy cơ thành điểm hoàn cảnh. "
                 "Mọi con số của mô hình triển khai trong dự án này đều được báo cáo **không** có các biến đó.")
    return " ".join(parts)


def _baseline_sentences(baselines: pd.DataFrame) -> list[str]:
    """Một câu cho mỗi nhóm: mô hình tìm thêm bao nhiêu ca so với chỉ xếp theo tuổi, cùng số người được mời."""
    lines = []
    for population, part in baselines.groupby("population", sort=False):
        part = part.set_index("key")
        model, age = part.loc["model"], part.loc["age_only"]
        extra = int(model["found"] - age["found"])
        gap = (f"ROC-AUC chênh {_signed(age['model_minus_roc_auc'], 3)} (KTC 95% "
               f"{_interval(age['model_minus_roc_auc_lower'], age['model_minus_roc_auc_upper'], 3)})")
        verb = f"tìm thêm **{_count(extra)} ca**" if extra >= 0 else f"tìm ít hơn **{_count(-extra)} ca**"
        lines.append(f"- **{population}**: cùng mời {_count(model['invited'])} người, mô hình {verb} so với chỉ xếp theo "
                     f"tuổi ({_count(model['found'])} so với {_count(age['found'])}); {gap}.")
    return lines


def write_report(sets: pd.DataFrame, odds: pd.DataFrame, baselines: pd.DataFrame, summary: dict[str, Any],
                 fast: bool, n_boot: int) -> Path:
    gain, response = summary["predictive_gain"], summary["model_response"]
    lines = [
        "# Phân tích độ nhạy: môi trường và các biến bị loại",
        "",
        "*Tệp này do `scripts/05_sensitivity.py` sinh ra; mọi con số lấy từ `reports/tables/`"
        + (" - **CHẾ ĐỘ CHẠY THỬ (mẫu con)**" if fast else "") + ".*",
        "",
        "Phân tích này không tham gia chọn mô hình. Nó trả lời ba câu hỏi mà một người thẩm định sẽ hỏi: yếu tố môi "
        "trường thật sự đóng góp bao nhiêu, mối liên hệ ấy có đứng vững sau khi hiệu chỉnh không, và mô hình sẽ "
        "“đẹp” hơn bao nhiêu nếu dùng những biến chúng tôi đã cố ý không dùng.",
        "",
        "## 1. Môi trường có giúp dự đoán tốt hơn không?",
        "",
        "Cùng thuật toán (LightGBM tham số mặc định), cùng các fold theo vùng đô thị, cùng năm kiểm định 2025; "
        "chỉ khác là có hay không có 5 biến môi trường. Chênh lệch = (có môi trường) − (không có môi trường).",
        "",
        "| Thước đo | Chênh lệch | Ghi chú |",
        "|---|---|---|",
        f"| AUC-PR, kiểm định chéo theo vùng | {_signed(gain['cv_delta_auc_pr'])} | tốt hơn ở {gain['cv_folds_better']}"
        f"/{gain['cv_folds']} fold |",
        f"| AUC-PR, năm 2025 | {_signed(gain['test_delta_auc_pr'])} | KTC 95% "
        f"{_interval(gain['test_delta_auc_pr_lower'], gain['test_delta_auc_pr_upper'])} (lấy mẫu lại theo vùng, "
        f"{n_boot} lần) |",
        f"| ROC-AUC, năm 2025 | {_signed(gain['test_delta_roc_auc'])} | KTC 95% "
        f"{_interval(gain['test_delta_roc_auc_lower'], gain['test_delta_roc_auc_upper'])} |",
        "",
        _GAIN_SENTENCE[gain["verdict"]],
        "",
        "Cách đọc: trong y văn, ô nhiễm không khí làm tăng nguy cơ đột quỵ ở mức *quần thể* (tỉ số nguy cơ khoảng "
        "1,1 cho mỗi 5-10 µg/m³ PM2.5 - Yuan và cs. 2019; Alexeeff và cs. 2021), nhỏ hơn nhiều so với tuổi hay tăng "
        "huyết áp ở mức *cá nhân*. Số đo ở đây lại ở cấp vùng đô thị: mọi người cùng vùng nhận cùng một giá trị, nên "
        "biến môi trường không giúp phân biệt hai người sống cạnh nhau. Chúng được giữ trong mô hình để **mô tả bối "
        "cảnh và giải thích**, và phần đóng góp của chúng được báo cáo đúng như đo được ở bảng trên.",
        "",
        "## 2. Mối liên hệ sau khi hiệu chỉnh",
        "",
        "Hồi quy logistic, hiệu chỉnh tuổi (nhóm 5 năm), giới, BMI, mọi bệnh nền và lối sống trong mô hình, năm khảo "
        "sát, cùng học vấn, chủng tộc và sở hữu nhà; sai số chuẩn vững theo cụm vùng đô thị. OR tính cho mỗi khoảng "
        "tứ phân vị (IQR) của chỉ số.",
        "",
        *[_odds_sentence(name, item) for name, item in summary["odds_ratios"].items()],
        "",
        "Đây là dữ liệu cắt ngang, phơi nhiễm đo ở cấp vùng: các OR mô tả **mối liên hệ**, không chứng minh quan hệ "
        "nhân quả. Bảng đầy đủ (kể cả mô hình chỉ hiệu chỉnh yếu tố cá nhân và mô hình nhiều chất ô nhiễm cùng lúc): "
        "`reports/tables/environment_odds_ratios.csv`.",
        "",
        "![OR theo chỉ số môi trường](figures/17_environment_odds_ratios.png)",
        "",
        "## 3. Mô hình triển khai phản ứng thế nào",
        "",
        "Giữ nguyên mọi hồ sơ của mẫu kiểm định 2025, chỉ đổi chỉ số môi trường từ phân vị 10 lên phân vị 90 của dữ "
        "liệu phát triển:",
        "",
        "| Chỉ số | Mức thấp | Mức cao | Nguy cơ trung bình (thấp → cao) | Tỉ lệ |",
        "|---|---|---|---|---|",
    ]
    for name in ENVIRONMENT_FEATURES:
        item = response[name]
        lines.append(
            f"| {item['label']} | {vi_number(item['low'], 1)} {item['unit']} | {vi_number(item['high'], 1)} "
            f"{item['unit']} | {vi_number(item['risk_low'] * 100, 2)}% → {vi_number(item['risk_high'] * 100, 2)}% | "
            f"×{vi_number(item['ratio'], 3)} |")
    joint = response["joint"]
    lines += [
        f"| PM2.5 + NO2 + ngày không khí xấu cùng lúc | phân vị 10 | phân vị 90 | "
        f"{vi_number(joint['risk_low'] * 100, 2)}% → {vi_number(joint['risk_high'] * 100, 2)}% | "
        f"×{vi_number(joint['ratio'], 3)} |",
        "",
        _MONOTONE_NOTE[bool(summary.get("monotone"))],
        "",
        "![Phản ứng của mô hình](figures/18_environment_response.png)",
        "",
        "## 4. Mô hình có hơn cách làm đơn giản không?",
        "",
        "Một doanh nghiệp có thể tự xếp danh sách theo tuổi, hoặc đếm số yếu tố nguy cơ. Mỗi cách được mời đúng số "
        "người mà mô hình đưa vào diện sàng lọc, rồi đếm số ca tìm được trên dữ liệu 2025:",
        "",
        "| Nhóm | Cách xếp hạng | ROC-AUC | AUC-PR | Số người mời | Số ca tìm được | Tỉ lệ tìm được |",
        "|---|---|---|---|---|---|---|",
        *[f"| {row['population']} | {row['ranking']} | {vi_number(row['roc_auc'], 3)} | {vi_number(row['auc_pr'], 3)} | "
          f"{_count(row['invited'])} | {_count(row['found'])}/{_count(row['strokes'])} | "
          f"{vi_number(row['recall'] * 100, 1)}% |" for _, row in baselines.iterrows()],
        "",
        *_baseline_sentences(baselines),
        "",
        "## 5. Nếu dùng cả những biến đã loại?",
        "",
        "Chênh lệch so với tập biến triển khai, trên cùng các hồ sơ 2025 (KTC 95% lấy mẫu lại theo vùng):",
        "",
        "| Tập biến | AUC-PR (CV theo vùng) | AUC-PR 2025 | ROC-AUC 2025 | Δ AUC-PR 2025 | Quyết định | Lý do |",
        "|---|---|---|---|---|---|---|",
    ]
    reasons = {spec.key: spec.why for spec in FEATURE_SETS}
    for key, row in sets.iterrows():
        delta = "-" if key == REFERENCE_SET else (
            f"{_signed(row['test_delta_auc_pr'])} ({_interval(row['test_delta_auc_pr_lower'], row['test_delta_auc_pr_upper'])})")
        lines.append(
            f"| {row['feature_set']} | {vi_number(row['cv_auc_pr'], 4)} ± {vi_number(row['cv_auc_pr_std'], 4)} | "
            f"{vi_number(row['test_auc_pr'], 4)} | {vi_number(row['test_roc_auc'], 4)} | {delta} | {row['verdict']} | "
            f"{reasons[key]} |")
    lines += [
        "",
        _excluded_sentence(sets),
        "",
        "![AUC-PR theo tập biến](figures/16_feature_set_sensitivity.png)",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    return REPORT_PATH


# --- Chạy toàn bộ ------------------------------------------------------------
def run(fast: bool = False, log: Logger = _say, engine_path: Path | str | None = None) -> dict[str, Any]:
    """Chạy ba phép thử, ghi bảng + hình + báo cáo, gắn phần tóm tắt môi trường vào metadata của engine."""
    from .prediction_engine import PredictionEngine

    config.ensure_dirs()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    dev, test = load_splits()
    if fast:
        dev = _subsample(dev, FAST_ROWS, config.RANDOM_STATE)
        test = _subsample(test, FAST_ROWS // 2, config.RANDOM_STATE)
    folds = grouped_folds(dev.y, dev.groups, n_splits=3 if fast else config.CV_FOLDS)
    n_boot = 60 if fast else 500
    tables, figures = config.TABLES_DIR, config.FIGURES_DIR

    log("1/3 Khả năng dự đoán theo tập biến")
    sets = feature_set_table(dev, test, folds, n_boot, log)
    sets.to_csv(tables / "sensitivity_feature_sets.csv")
    plot_feature_sets(sets, figures / "16_feature_set_sensitivity.png")

    log("2/3 Mối liên hệ có hiệu chỉnh (hồi quy logistic, sai số chuẩn theo cụm vùng)")
    odds = odds_ratio_table(dev, test, log)
    odds.to_csv(tables / "environment_odds_ratios.csv", index=False)
    plot_odds_ratios(odds, figures / "17_environment_odds_ratios.png")

    log("3/3 Phản ứng của mô hình triển khai và so sánh với cách xếp hạng đơn giản")
    path = Path(engine_path) if engine_path else config.engine_path(fast)
    engine = PredictionEngine.load(path)
    rng = np.random.default_rng(config.RANDOM_STATE)
    sample = test.X.iloc[np.sort(rng.choice(len(test), min(5000, len(test)), replace=False))]
    curve, response = model_response(engine, sample, dev.X[ENVIRONMENT_FEATURES].astype(float))
    curve.to_csv(tables / "environment_model_response.csv", index=False)
    plot_response(curve, figures / "18_environment_response.png")

    baselines = baseline_table(test, engine.predict_proba_frame(test.X), engine.thresholds, n_boot=min(n_boot, 300))
    baselines.to_csv(tables / "baseline_comparison.csv", index=False)

    summary = environment_summary(sets, odds, response)
    summary["monotone"] = bool(engine.metadata.get("monotone"))
    (tables / "environment_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    engine.metadata["environment_evidence"] = summary
    engine.metadata["sensitivity"] = sets.reset_index().to_dict(orient="records")
    engine.metadata["baselines"] = baselines.to_dict(orient="records")
    engine.save(path)
    report = write_report(sets, odds, baselines, summary, fast, n_boot)
    log(f"Đã ghi {report} và cập nhật metadata của engine ({path})")
    return summary
