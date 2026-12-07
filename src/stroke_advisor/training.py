"""Giai đoạn 1 - Huấn luyện, so sánh, chọn mô hình và đóng gói Prediction Engine.

Trình tự (mỗi bước chỉ dùng dữ liệu được phép dùng):

1. Tinh chỉnh siêu tham số bằng Optuna ..................... tập huấn luyện (5 fold)
2. Ước lượng chất lượng bằng kiểm định chéo lặp lại ........ tập huấn luyện (fold khác bước 1)
3. Chọn mô hình cuối theo AUC-PR kiểm định chéo ............ tập huấn luyện
4. Chọn ngưỡng theo recall mục tiêu trên dự đoán ngoài mẫu . tập huấn luyện
5. Đánh giá một lần duy nhất ............................... tập kiểm thử
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression

from . import __version__, config, data, evaluation, imbalance
from .formatting import pct, vi_number
from .modeling import (
    BASELINE_MODEL,
    MODEL_SPECS,
    STRATEGIES,
    build_pipeline,
    cross_validate,
    fit_pipeline,
    positive_proba,
    tune,
)
from .prediction_engine import BAND_LABELS, BAND_ORDER, PredictionEngine, _logit
from .schema import FEATURE_NAMES

MODEL_CARD_PATH = config.REPORTS_DIR / "model_card.md"
EVALUATION_SEED = config.RANDOM_STATE + 1000  # fold đánh giá khác fold tinh chỉnh


def train_candidates(X_train, y_train, X_test, strategy: str, n_trials: int) -> dict[str, dict[str, Any]]:
    """Tinh chỉnh (nếu có), kiểm định chéo và huấn luyện lại từng mô hình ứng viên."""
    results: dict[str, dict[str, Any]] = {}
    for key, spec in MODEL_SPECS.items():
        tuned: dict[str, Any] = {}
        if spec.space is not None and n_trials > 0:
            tuned, _ = tune(spec, X_train, y_train, strategy, n_trials)
        params = {**spec.defaults, **tuned}
        estimator = spec.estimator(params)
        cv = cross_validate(estimator, X_train, y_train, strategy, random_state=EVALUATION_SEED)
        pipeline = fit_pipeline(build_pipeline(clone(estimator), strategy), X_train, y_train, strategy)
        results[key] = {
            "spec": spec,
            "params": params,
            "tuned": bool(tuned),
            "cv": cv,
            "pipeline": pipeline,
            "test_proba": positive_proba(pipeline, X_test),
        }
        summary = cv.summary()
        print(f"  {spec.label:<20} AUC-PR (CV) {summary['auc_pr_mean']:.3f} ± {summary['auc_pr_std']:.3f}"
              f"{'  [Optuna]' if tuned else ''}")
    return results


def comparison_table(results: dict[str, dict[str, Any]], y_train, y_test) -> pd.DataFrame:
    """Một dòng cho mỗi mô hình: thước đo kiểm định chéo và thước đo trên tập kiểm thử."""
    rows = []
    for key, result in results.items():
        cv_summary = result["cv"].summary()
        threshold = evaluation.threshold_for_recall(y_train, result["cv"].oof, config.TARGET_RECALL)
        test_rank = evaluation.ranking_metrics(y_test, result["test_proba"])
        test_at = evaluation.threshold_metrics(y_test, result["test_proba"], threshold)
        rows.append(
            {
                "key": key,
                "model": result["spec"].label,
                "family": result["spec"].family,
                "tuned": result["tuned"],
                **{f"cv_{name}": value for name, value in cv_summary.items()},
                **{f"test_{name}": value for name, value in test_rank.items()},
                "threshold": threshold,
                "test_recall": test_at["recall"],
                "test_precision": test_at["precision"],
                "test_f1": test_at["f1"],
                "test_flagged_share": test_at["flagged_share"],
            }
        )
    return pd.DataFrame(rows).set_index("key")


def select_final(table: pd.DataFrame) -> str:
    """Mô hình họ cây có AUC-PR kiểm định chéo cao nhất."""
    return table[table["family"] == "tree"]["cv_auc_pr_mean"].idxmax()


def run(n_trials: int = config.OPTUNA_TRIALS) -> PredictionEngine:
    config.ensure_dirs()
    X_train, X_test, y_train, y_test = data.load_split()
    decision = imbalance.load_decision()
    strategy = decision["strategy"]
    print(f"[Huấn luyện] Chiến lược mất cân bằng: {STRATEGIES[strategy]}; Optuna {n_trials} phép thử/mô hình.")

    results = train_candidates(X_train, y_train, X_test, strategy, n_trials)
    table = comparison_table(results, y_train, y_test)
    final_key = select_final(table)
    final = results[final_key]

    # Chiến lược làm méo xác suất -> hiệu chuẩn Platt trên dự đoán ngoài mẫu.
    calibrator, oof = None, final["cv"].oof
    if strategy != "none":
        calibrator = LogisticRegression(C=1e6, max_iter=1000).fit(_logit(oof).reshape(-1, 1), y_train)
        oof = calibrator.predict_proba(_logit(oof).reshape(-1, 1))[:, 1]

    thresholds = {
        "screening": evaluation.threshold_for_recall(y_train, oof, config.TARGET_RECALL),
        "high": evaluation.threshold_for_recall(y_train, oof, config.HIGH_BAND_RECALL),
    }
    engine = PredictionEngine(
        pipeline=final["pipeline"],
        metadata={},
        thresholds=thresholds,
        background=X_train.sample(config.SHAP_BACKGROUND_SIZE, random_state=config.RANDOM_STATE),
        reference_proba=oof,
        band_rates={},
        calibrator=calibrator,
    )

    # --- Đánh giá một lần trên tập kiểm thử ---
    test_proba = engine.predict_proba_frame(X_test)
    ci = evaluation.bootstrap_ci(y_test, test_proba)
    at_screening = evaluation.threshold_metrics(y_test, test_proba, thresholds["screening"])
    bands = evaluation.risk_band_table(y_test, test_proba, thresholds["screening"], thresholds["high"])
    calibration = evaluation.calibration_table(y_test, test_proba)
    engine.band_rates = bands["observed_rate"].to_dict()

    engine.metadata = {
        "package_version": __version__,
        "trained_on": date.today().isoformat(),
        "model_key": final_key,
        "model_label": final["spec"].label,
        "params": final["params"],
        "tuned": final["tuned"],
        "strategy": strategy,
        "strategy_label": STRATEGIES[strategy],
        "calibrated": calibrator is not None,
        "features": FEATURE_NAMES,
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "train_strokes": int(y_train.sum()),
        "test_strokes": int(y_test.sum()),
        "prevalence": float(y_train.mean()),
        "target_recall": config.TARGET_RECALL,
        "cv": final["cv"].summary(),
        "test": {metric: row.to_dict() for metric, row in ci.iterrows()},
        "test_at_screening": at_screening,
        "test_by_age": evaluation.age_group_metrics(y_test, test_proba, X_test["age"], thresholds["screening"]),
        "test_mean_predicted": float(test_proba.mean()),
        "bands": bands.reset_index().to_dict(orient="records"),
        "comparison": table.reset_index().to_dict(orient="records"),
        "explanation_method": engine.explainer.method,
        "sklearn_version": sklearn.__version__,
    }
    engine.save()

    # --- Bảng và hình ---
    tables, figures = config.TABLES_DIR, config.FIGURES_DIR
    table.to_csv(tables / "model_comparison.csv")
    ci.to_csv(tables / "final_model_test_metrics.csv")
    bands.to_csv(tables / "risk_bands_test.csv")
    calibration.to_csv(tables / "calibration_test.csv")
    (tables / "best_params.json").write_text(
        json.dumps({key: result["params"] for key, result in results.items()}, indent=2), encoding="utf-8"
    )

    final_label, baseline_label = final["spec"].label, MODEL_SPECS[BASELINE_MODEL].label
    curves = {result["spec"].label: (y_test, result["test_proba"]) for result in results.values()}
    evaluation.plot_model_comparison(table, final_label, figures / "07_model_comparison.png")
    evaluation.plot_pr_curves(curves, final_label, baseline_label, figures / "08_pr_curves.png")
    evaluation.plot_roc_curves(curves, final_label, baseline_label, figures / "09_roc_curves.png")
    evaluation.plot_calibration(y_test, test_proba, figures / "10_calibration.png",
                                f"Hiệu chuẩn của {final_label} trên tập kiểm thử")
    evaluation.plot_threshold_tradeoff(y_train, oof, thresholds["screening"],
                                       figures / "11_threshold_tradeoff.png")
    evaluation.plot_confusion(at_screening, figures / "12_confusion_matrix.png")

    write_model_card(engine.metadata, thresholds)
    print(
        f"[Huấn luyện] Mô hình cuối: {final_label} | kiểm thử: AUC-PR {ci.loc['auc_pr', 'estimate']:.3f}, "
        f"ROC-AUC {ci.loc['roc_auc', 'estimate']:.3f}, recall {at_screening['recall']:.2f} "
        f"tại ngưỡng {thresholds['screening']:.3f} -> {config.ENGINE_PATH.relative_to(config.PROJECT_ROOT)}"
    )
    return engine


# --- Model card --------------------------------------------------------------
def _ci(meta: dict[str, Any], metric: str, digits: int = 3) -> str:
    row = meta["test"][metric]
    return (f"{vi_number(row['estimate'], digits)} "
            f"({vi_number(row['ci_lower'], digits)}-{vi_number(row['ci_upper'], digits)})")


def _test_caveat(meta: dict[str, Any]) -> list[str]:
    """Nêu rõ khi có mô hình khác vượt mô hình được chọn trên tập kiểm thử."""
    final = next(row for row in meta["comparison"] if row["key"] == meta["model_key"])
    better = [row["model"] for row in meta["comparison"] if row["test_auc_pr"] > final["test_auc_pr"]]
    if not better:
        return []
    return [
        f"**Lưu ý trung thực.** Trên tập kiểm thử, {', '.join(better)} đạt AUC-PR cao hơn mô hình được "
        "chọn. Chênh lệch này nằm gọn trong khoảng tin cậy (xem mục 5) vì tập kiểm thử chỉ có "
        f"{meta['test_strokes']} ca dương tính. Mô hình cuối vẫn được chọn theo kiểm định chéo như đã định "
        "trước: chọn lại theo tập kiểm thử sẽ biến nó thành dữ liệu huấn luyện và làm mất giá trị đánh giá "
        "khách quan. Kết luận thực tế: với bộ dữ liệu này các mô hình mạnh gần như tương đương nhau.",
        "",
    ]


def _age_lines(meta: dict[str, Any]) -> list[str]:
    """Hiệu quả tại ngưỡng sàng lọc theo nhóm tuổi (có từ phiên bản ghi ``test_by_age``)."""
    split = meta.get("test_by_age")
    if not split:
        return []
    under, over = split["groups"]
    return [
        f"Theo tuổi, cùng ngưỡng: dưới {split['cut']} tuổi phát hiện {under['caught']}/{under['strokes']} ca "
        f"(gắn cờ {pct(under['flagged_share'], 0)} số người); từ {split['cut']} tuổi phát hiện "
        f"{over['caught']}/{over['strokes']} ca (gắn cờ {pct(over['flagged_share'], 0)}). Mô hình bỏ sót phần lớn "
        f"ca ở người dưới {split['cut']} tuổi, nên nhóm Thấp ở tuổi này không có nghĩa là an toàn.",
        "",
    ]


def write_model_card(meta: dict[str, Any], thresholds: dict[str, float]) -> None:
    """Sinh thẻ mô hình (model card) từ siêu dữ liệu thật của lần huấn luyện."""
    at = meta["test_at_screening"]
    false_alarms_per_hit = at["fp"] / at["tp"] if at["tp"] else float("nan")
    lines = [
        "# Thẻ mô hình (Model Card) - Stroke Risk Explainer",
        "",
        "> File này được sinh tự động bởi `scripts/03_train.py` từ kết quả huấn luyện thật. "
        "Đừng sửa tay; hãy chạy lại script.",
        "",
        "## 1. Tổng quan",
        "",
        f"- **Mô hình:** {meta['model_label']}"
        f"{' (siêu tham số tinh chỉnh bằng Optuna)' if meta['tuned'] else ''}",
        f"- **Ngày huấn luyện:** {meta['trained_on']} · phiên bản mã nguồn {meta['package_version']} "
        f"· scikit-learn {meta['sklearn_version']}",
        f"- **Xử lý mất cân bằng:** {meta['strategy_label']}"
        f"{' + hiệu chuẩn Platt' if meta['calibrated'] else ''} (xem `reports/imbalance_report.md`)",
        f"- **Đầu vào:** {len(meta['features'])} đặc trưng - {', '.join(f'`{f}`' for f in meta['features'])}",
        "- **Đầu ra:** xác suất đột quỵ (0-1), nhóm nguy cơ và đóng góp của từng yếu tố.",
        "",
        "## 2. Mục đích sử dụng",
        "",
        "- **Dùng cho:** minh hoạ học thuật về học máy có giải thích; hỗ trợ trao đổi về các yếu tố nguy cơ.",
        "- **Không dùng cho:** chẩn đoán, quyết định điều trị, hay thay thế đánh giá của nhân viên y tế. "
        "Mô hình chưa được thẩm định lâm sàng trên bất kỳ quần thể nào.",
        "",
        "## 3. Dữ liệu",
        "",
        "- Nguồn: Stroke Prediction Dataset (Kaggle, fedesoriano) - dữ liệu cắt ngang, không rõ nơi thu "
        "thập, thời điểm và định nghĩa chính xác của nhãn.",
        f"- Tập huấn luyện: {vi_number(meta['n_train'], 0)} hồ sơ ({meta['train_strokes']} ca đột quỵ, "
        f"{pct(meta['prevalence'], 2)}); tập kiểm thử: {vi_number(meta['n_test'], 0)} hồ sơ "
        f"({meta['test_strokes']} ca). Chia phân tầng 80/20, seed {config.RANDOM_STATE}.",
        "- Làm sạch: bỏ cột `id`, bỏ 1 hồ sơ `gender = Other`; BMI thiếu được điền trung vị bên trong pipeline.",
        "",
        "## 4. So sánh mô hình",
        "",
        f"Kiểm định chéo phân tầng {config.CV_FOLDS} fold × {config.CV_REPEATS} lần trên tập huấn luyện. "
        "Thước đo chính là AUC-PR; mô hình cuối là mô hình họ cây có AUC-PR kiểm định chéo cao nhất.",
        "",
        "| Mô hình | AUC-PR (CV) | ROC-AUC (CV) | Brier (CV) | AUC-PR (test) | ROC-AUC (test) | Recall (test) | Precision (test) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in sorted(meta["comparison"], key=lambda r: -r["cv_auc_pr_mean"]):
        name = f"**{row['model']}**" if row["key"] == meta["model_key"] else row["model"]
        if row["family"] != "tree":
            name += " *(tham chiếu)*"
        lines.append(
            f"| {name} | {vi_number(row['cv_auc_pr_mean'], 3)} ± {vi_number(row['cv_auc_pr_std'], 3)} "
            f"| {vi_number(row['cv_roc_auc_mean'], 3)} | {vi_number(row['cv_brier_mean'], 4)} "
            f"| {vi_number(row['test_auc_pr'], 3)} | {vi_number(row['test_roc_auc'], 3)} "
            f"| {pct(row['test_recall'], 0)} | {pct(row['test_precision'], 0)} |"
        )
    lines += [
        "",
        f"Recall và precision trên tập kiểm thử được tính tại ngưỡng riêng của từng mô hình, chọn sao cho "
        f"recall ngoài mẫu trên tập huấn luyện đạt {pct(meta['target_recall'], 0)}.",
        "",
        "![So sánh mô hình](figures/07_model_comparison.png)",
        "",
        *_test_caveat(meta),
        "## 5. Chất lượng của mô hình cuối trên tập kiểm thử",
        "",
        "| Thước đo | Giá trị (khoảng tin cậy 95% bootstrap) |",
        "|---|---|",
        f"| AUC-PR | {_ci(meta, 'auc_pr')} - mức đoán ngẫu nhiên là {vi_number(meta['prevalence'], 3)} |",
        f"| ROC-AUC | {_ci(meta, 'roc_auc')} |",
        f"| Brier score | {_ci(meta, 'brier', 4)} |",
        f"| Nguy cơ dự đoán trung bình | {pct(meta['test_mean_predicted'])} "
        f"(tỉ lệ thật trên tập kiểm thử {pct(meta['test_strokes'] / meta['n_test'])}) |",
        "",
        f"Tại **ngưỡng sàng lọc {pct(thresholds['screening'])}**: phát hiện {at['tp']}/{at['tp'] + at['fn']} "
        f"ca đột quỵ (recall {pct(at['recall'], 0)}), precision {pct(at['precision'], 0)}, "
        f"specificity {pct(at['specificity'], 0)}; {pct(at['flagged_share'], 0)} số người bị gắn cờ. "
        f"Nói cách khác, cứ mỗi ca phát hiện đúng có khoảng {vi_number(false_alarms_per_hit, 0)} báo động giả - "
        "chấp nhận được cho sàng lọc ban đầu, không chấp nhận được cho chẩn đoán.",
        "",
        *_age_lines(meta),
        "![Đường Precision-Recall](figures/08_pr_curves.png)",
        "",
        "## 6. Nhóm nguy cơ hiển thị trong ứng dụng",
        "",
        f"Hai ngưỡng được chọn trên dự đoán ngoài mẫu của tập huấn luyện: {pct(thresholds['screening'])} "
        f"(recall {pct(config.TARGET_RECALL, 0)}) và {pct(thresholds['high'])} "
        f"(recall {pct(config.HIGH_BAND_RECALL, 0)}). Tần suất thật trong từng nhóm trên tập kiểm thử:",
        "",
        "| Nhóm | Khoảng nguy cơ dự đoán | Tỉ lệ người | Số ca đột quỵ | Tần suất đột quỵ thật | Tỉ lệ ca đột quỵ rơi vào nhóm |",
        "|---|---|---|---|---|---|",
    ]
    ranges = {
        "low": f"< {pct(thresholds['screening'])}",
        "moderate": f"{pct(thresholds['screening'])} - {pct(thresholds['high'])}",
        "high": f"≥ {pct(thresholds['high'])}",
    }
    for row in meta["bands"]:
        lines.append(
            f"| {BAND_LABELS[row['band']]} | {ranges[row['band']]} | {pct(row['share_of_people'], 0)} "
            f"| {row['strokes']}/{row['n']} | {pct(row['observed_rate'])} | {pct(row['share_of_strokes'], 0)} |"
        )
    lines += [
        "",
        "## 7. Giải thích",
        "",
        f"- Phương pháp chính: {'TreeSHAP can thiệp trong không gian xác suất' if meta['explanation_method'] == 'tree_shap' else 'SHAP hoán vị trên hàm xác suất cuối'}; "
        "tổng đóng góp cộng mức nền bằng đúng nguy cơ hiển thị.",
        "- Đối chứng: LIME và Anchor (tính theo yêu cầu trong ứng dụng).",
        "- Chi tiết: `reports/explanation_report.md`.",
        "",
        "## 8. Hạn chế và lưu ý đạo đức",
        "",
        f"- **Ít ca dương tính.** Tập kiểm thử chỉ có {meta['test_strokes']} ca đột quỵ nên khoảng tin cậy "
        "rộng; khác biệt nhỏ giữa các mô hình không có ý nghĩa thống kê.",
        "- **AUC-PR thấp về tuyệt đối.** Mười đặc trưng nhân khẩu học và lối sống không đủ để dự đoán chính "
        "xác đột quỵ ở từng cá nhân; mô hình chủ yếu xếp hạng theo tuổi và bệnh nền.",
        "- **Biến gián tiếp.** `ever_married` và `work_type` chủ yếu mã hoá độ tuổi; ứng dụng gắn nhãn "
        "\"biến gián tiếp\" cho các yếu tố này thay vì trình bày như yếu tố y khoa.",
        "- **BMI thiếu không ngẫu nhiên.** Trong dữ liệu gốc, hồ sơ thiếu BMI có tỉ lệ đột quỵ cao hơn hẳn; "
        "mô hình cố ý không dùng tín hiệu này vì nó phản ánh cách thu thập dữ liệu.",
        "- **Tương quan, không phải nhân quả.** Mô phỏng \"what-if\" cho biết mô hình dự đoán gì cho một hồ "
        "sơ khác, không chứng minh thay đổi lối sống sẽ giảm nguy cơ đúng bấy nhiêu.",
        "- **Không rõ khả năng khái quát.** Chưa có kiểm định ngoài (external validation); nguy cơ tuyệt đối "
        "có thể sai lệch ở quần thể khác (ví dụ người Việt Nam). Chưa đánh giá công bằng giữa các nhóm.",
        "- **Phạm vi dữ liệu.** Tuổi trong dữ liệu chỉ đến 82; ứng dụng cảnh báo khi giá trị nhập nằm "
        "ngoài khoảng đã huấn luyện.",
        "",
        "Báo cáo theo tinh thần TRIPOD+AI (BMJ 2024) cho mô hình dự đoán lâm sàng dùng học máy.",
        "",
    ]
    MODEL_CARD_PATH.write_text("\n".join(lines), encoding="utf-8")
