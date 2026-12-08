"""Giai đoạn 0b - So sánh các chiến lược xử lý mất cân bằng lớp.

Câu hỏi: với khoảng 3-4% hồ sơ từng đột quỵ, nên huấn luyện trên phân bố gốc, dùng trọng số lớp, hay lấy mẫu
lại (SMOTE / giảm mẫu lớp đa số)?

Cách so sánh: cùng một bộ học tham chiếu (LightGBM tham số mặc định), cùng các fold kiểm định chéo **chia theo
vùng đô thị**, chỉ thay đổi chiến lược. Phép so sánh chạy trên một mẫu con ngẫu nhiên cố định của dữ liệu phát
triển (2019-2023); năm 2025 không tham gia.

Luật quyết định được ấn định TRƯỚC khi xem số (xem :func:`choose_strategy`):

1. Ứng viên là chiến lược có AUC-PR trung bình qua các fold cao nhất.
2. Nếu ứng viên không hơn "Giữ nguyên phân bố" quá một độ lệch chuẩn giữa các fold thì chọn "Giữ nguyên phân
   bố": chênh lệch cỡ đó không phân biệt được với dao động giữa các vùng, còn phân bố gốc giữ cho xác suất
   đúng thang đo (ứng dụng hiển thị *xác suất tuyệt đối*). Nhu cầu "bắt nhiều ca" được xử lý bằng cách chọn
   ngưỡng theo độ nhạy mục tiêu, không phải bằng cách làm méo dữ liệu huấn luyện.
3. Ngược lại chọn ứng viên - và khi đó xác suất phải được hiệu chuẩn lại trước khi hiển thị.

Giai đoạn 1 (:mod:`stroke_advisor.training`) hiện luôn huấn luyện với "Giữ nguyên phân bố"; báo cáo sinh ra ở
đây là căn cứ (hoặc lời phản biện, nếu số liệu nói khác) cho lựa chọn đó.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import config, viz
from .evaluation import calibration_summary, precision_at_recall, ranking_metrics, threshold_metrics
from .formatting import pct, vi_number
from .modeling import MODEL_SPECS, REFERENCE_MODEL, STRATEGIES, build_pipeline, cross_validate, grouped_folds
from .schema import FEATURE_NAMES, GROUP_COLUMN, TARGET, YEAR_COLUMN, coerce_frame

Logger = Callable[[str], None]

DECISION_PATH = config.TABLES_DIR / "imbalance_decision.json"
TABLE_PATH = config.TABLES_DIR / "imbalance_strategies.csv"
FIGURE_PATH = config.FIGURES_DIR / "06_imbalance_strategies.png"
REPORT_PATH = config.REPORTS_DIR / "imbalance_report.md"

SAMPLE_ROWS = 200_000        # mẫu con cố định của dữ liệu phát triển (hạt giống config.RANDOM_STATE)
FAST_ROWS = 30_000           # chế độ chạy thử
FAST_FOLDS = 3
BASELINE = "none"            # chiến lược mặc định của luật quyết định, cũng là chiến lược training.py đang dùng
TRAINING_STRATEGY = "none"


def _say(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def _development(path: Path | str) -> pd.DataFrame:
    """Dữ liệu phát triển, chỉ nạp các cột cần cho phép so sánh (đặc trưng, nhãn, vùng, năm)."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Chưa có {path}. Chạy: python scripts/00_download_data.py rồi python scripts/01_build_dataset.py"
        )
    frame = pd.read_parquet(path, columns=[*FEATURE_NAMES, TARGET, GROUP_COLUMN, YEAR_COLUMN])
    return frame[frame[YEAR_COLUMN].isin(config.DEV_YEARS)].reset_index(drop=True)


def _subsample(frame: pd.DataFrame, rows: int, seed: int = config.RANDOM_STATE) -> pd.DataFrame:
    """Mẫu con ngẫu nhiên cố định (giữ nguyên thứ tự gốc); lấy hết nếu dữ liệu nhỏ hơn ``rows``."""
    if len(frame) <= rows:
        return frame.reset_index(drop=True)
    keep = np.sort(np.random.default_rng(seed).choice(len(frame), rows, replace=False))
    return frame.iloc[keep].reset_index(drop=True)


def _reference_model(strategy: str):
    """Bộ học tham chiếu chưa huấn luyện, ghép với bước lấy mẫu lại của ``strategy`` (nếu có)."""
    spec = MODEL_SPECS[REFERENCE_MODEL]
    return build_pipeline(spec.build(dict(spec.defaults)), strategy)


def compare_strategies(
    X: pd.DataFrame,
    y: pd.Series,
    folds: list[tuple[np.ndarray, np.ndarray]],
    log: Logger | None = None,
) -> pd.DataFrame:
    """Chạy kiểm định chéo theo vùng cho từng chiến lược và gom các thước đo vào một bảng.

    Mỗi dòng gồm: thước đo theo fold (trung bình ± độ lệch chuẩn), thước đo trên dự đoán ngoài mẫu gộp lại
    (``oof_*``), tóm tắt hiệu chuẩn của dự đoán ngoài mẫu và vài con số tại ngưỡng 0,5 để minh hoạ vì sao
    không nên dùng ngưỡng mặc định.
    """
    rows = []
    for strategy, label in STRATEGIES.items():
        started = time.time()
        result = cross_validate(lambda s=strategy: _reference_model(s), X, y, folds, strategy=strategy)
        pooled = ranking_metrics(y, result.oof)
        calibration = calibration_summary(y, result.oof)
        at_half = threshold_metrics(y, result.oof, 0.5)
        rows.append(
            {
                "strategy": strategy,
                "label": label,
                **result.summary(),
                "n_folds": len(result.folds),
                "auc_pr_min_fold": float(result.folds["auc_pr"].min()),
                "auc_pr_max_fold": float(result.folds["auc_pr"].max()),
                **{f"oof_{name}": value for name, value in pooled.items()},
                "mean_predicted": calibration["mean_predicted"],
                "observed_rate": calibration["observed_rate"],
                "observed_expected": calibration["observed_expected"],
                "calibration_slope": calibration["slope"],
                "calibration_intercept": calibration["intercept"],
                "ece": calibration["ece"],
                "precision_at_target_recall": precision_at_recall(y, result.oof, config.TARGET_RECALL),
                "recall_at_0.5": at_half["recall"],
                "precision_at_0.5": at_half["precision"],
                "flagged_share_at_0.5": at_half["flagged_share"],
                "seconds": round(time.time() - started, 1),
            }
        )
        if log:
            row = rows[-1]
            log(f"  {label:<26} AUC-PR {row['auc_pr_mean']:.4f} ± {row['auc_pr_std']:.4f} | Brier "
                f"{row['brier_mean']:.4f} | O/E {row['observed_expected']:.2f} | {row['seconds']:.0f} giây")
    return pd.DataFrame(rows).set_index("strategy")


def choose_strategy(table: pd.DataFrame) -> dict[str, Any]:
    """Luật quyết định đã ấn định trước.

    Ứng viên = AUC-PR trung bình cao nhất. Dung sai = một độ lệch chuẩn giữa các fold của AUC-PR ứng viên.
    Ứng viên chỉ thay được "Giữ nguyên phân bố" khi hơn nó nhiều hơn dung sai.
    """
    best = str(table["auc_pr_mean"].idxmax())
    tolerance = float(table.loc[best, "auc_pr_std"])
    gap = float(table.loc[best, "auc_pr_mean"] - table.loc[BASELINE, "auc_pr_mean"])
    within = best == BASELINE or gap <= tolerance
    chosen = BASELINE if within else best
    return {
        "strategy": chosen,
        "label": STRATEGIES[chosen],
        "best_auc_pr_strategy": best,
        "best_auc_pr": float(table.loc[best, "auc_pr_mean"]),
        "baseline_auc_pr": float(table.loc[BASELINE, "auc_pr_mean"]),
        "gap_to_baseline": gap,
        "tolerance_one_fold_sd": tolerance,
        "within_tolerance": bool(within),
        "rule": "AUC-PR trung bình cao nhất; nếu không hơn 'Giữ nguyên phân bố' quá một độ lệch chuẩn giữa các "
                "fold thì chọn 'Giữ nguyên phân bố'",
        "reference_model": MODEL_SPECS[REFERENCE_MODEL].label,
        "training_strategy": TRAINING_STRATEGY,
        "agrees_with_training": chosen == TRAINING_STRATEGY,
    }


def plot_comparison(table: pd.DataFrame, chosen: str, prevalence: float, path) -> None:
    """Ba thước đo cạnh nhau: xếp hạng (AUC-PR), xác suất (Brier), mức nguy cơ dự đoán trung bình."""
    viz.apply_style()
    panels = [
        ("auc_pr_mean", "auc_pr_std", "AUC-PR (cao hơn = tốt hơn)", 3, None),
        ("brier_mean", "brier_std", "Brier (thấp hơn = tốt hơn)", 4, None),
        ("mean_predicted", None, "Nguy cơ dự đoán trung bình", None, prevalence),
    ]
    ordered = table.iloc[::-1]
    positions = np.arange(len(ordered))
    colors = [viz.ACCENT if key == chosen else viz.DEEMPHASIS for key in ordered.index]
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.4), sharey=True)
    drawn = []
    for ax, (column, error, title, digits, reference) in zip(axes, panels):
        values = ordered[column].to_numpy(dtype=float)
        errors = np.nan_to_num(ordered[error].to_numpy(dtype=float)) if error else np.zeros(len(ordered))
        upper = float((values + errors).max())
        ax.set_xlim(0, upper * 1.32)
        ax.set_ylim(-0.6, len(ordered) - 0.4)
        bars = ax.barh(positions, values, height=viz.bar_height(ax), color=colors, zorder=2)
        if error:
            ax.errorbar(values, positions, xerr=errors, fmt="none", ecolor=viz.INK_MUTED, elinewidth=1, zorder=3)
        if reference is not None:
            ax.axvline(reference, color=viz.INK_MUTED, linewidth=1, zorder=1)
            ax.text(reference, -0.62, f" Tỉ lệ thật trong mẫu {pct(reference)}", fontsize=8.5,
                    color=viz.INK_MUTED, va="top")
        for position, value, err in zip(positions, values, errors):
            text = vi_number(value, digits) if digits else pct(value)
            ax.text(value + err + upper * 0.02, position, text, va="center", fontsize=9,
                    color=viz.INK, bbox=viz.label_box(), zorder=3)
        ax.set_yticks(positions, ordered["label"])
        ax.grid(axis="y", visible=False)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.set_title(title)
        drawn.append((ax, bars))
    fig.suptitle("Bốn chiến lược xử lý mất cân bằng, cùng bộ học và cùng các fold theo vùng "
                 "(thanh sai số: độ lệch chuẩn giữa các fold)", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    for ax, bars in drawn:
        viz.round_bar_ends(ax, bars)
    viz.save(fig, path)


def _n(value: float) -> str:
    return vi_number(value, 0)


def write_report(table: pd.DataFrame, decision: dict[str, Any], sample: dict[str, Any]) -> Path:
    """Sinh báo cáo Markdown từ số liệu thật (không gõ tay con số nào)."""
    fast = bool(sample["fast"])
    chosen_key, best_key = decision["strategy"], decision["best_auc_pr_strategy"]
    baseline = table.loc[BASELINE]
    others = table.drop(index=BASELINE)
    prevalence = float(sample["prevalence"])
    years = ", ".join(str(year) for year in config.DEV_YEARS)
    whole = sample["rows"] >= sample["development_rows"]
    lines = [
        "# Báo cáo Giai đoạn 0 - Xử lý mất cân bằng lớp",
        "",
        "*Tệp này do `scripts/03_imbalance.py` sinh ra; mọi con số lấy từ `reports/tables/imbalance_strategies.csv` "
        "và `reports/tables/imbalance_decision.json`"
        + (f" - **CHẾ ĐỘ CHẠY THỬ (mẫu con {_n(sample['rows'])} hồ sơ, {sample['folds']} fold, không dùng để báo "
           "cáo)**" if fast else "") + ".*",
        "",
        "## 1. Câu hỏi",
        "",
        f"Trong mẫu so sánh, **{pct(prevalence, 2)}** hồ sơ có nhãn dương (đã từng được bác sĩ cho biết bị đột "
        f"quỵ), tức khoảng 1 trên {_n(1 / prevalence)} hồ sơ. Với mức mất cân bằng này accuracy không có ý "
        "nghĩa. Câu hỏi của bước này: nên huấn luyện trên phân bố gốc, đặt trọng số lớp, hay lấy mẫu lại?",
        "",
        "## 2. Thiết kế so sánh",
        "",
        "- **Dữ liệu:** " + (
            f"toàn bộ {_n(sample['development_rows'])} hồ sơ phát triển ({years})" if whole else
            f"mẫu con ngẫu nhiên cố định {_n(sample['rows'])} hồ sơ (hạt giống {config.RANDOM_STATE}) rút từ "
            f"{_n(sample['development_rows'])} hồ sơ phát triển ({years})"
        ) + f": {_n(sample['strokes'])} ca từng đột quỵ, {_n(sample['areas'])} vùng đô thị. "
        + ("" if whole else "Dùng mẫu con vì phép so sánh phải huấn luyện lại "
           f"{len(table)} chiến lược × {sample['folds']} fold và SMOTE phải tìm láng giềng gần nhất cho mọi ca dương "
           "tính; kết luận vì thế là kết luận *trên mẫu con này*, không phải trên toàn bộ dữ liệu. ")
        + f"Khảo sát năm {config.TEST_YEAR} (kiểm định ngoài) không tham gia.",
        f"- **Bộ học tham chiếu:** {decision['reference_model']} với tham số mặc định cố định, giống nhau cho mọi "
        "chiến lược (không tinh chỉnh riêng cho chiến lược nào).",
        f"- **Kiểm định chéo:** {sample['folds']} fold phân tầng theo nhãn và *chia theo vùng đô thị* - mỗi vùng "
        "nằm trọn trong một fold, nên mỗi fold chấm điểm trên những vùng mô hình chưa thấy. Mọi chiến lược dùng "
        "đúng cùng các fold.",
        "- **Không rò rỉ:** bước lấy mẫu lại nằm trong pipeline nên chỉ tác động lên phần huấn luyện của mỗi "
        "fold; phần kiểm định luôn giữ phân bố gốc. Trọng số lớp được thực hiện bằng trọng số mẫu \"balanced\".",
        "- **Thước đo:** AUC-PR (thước đo chính), ROC-AUC và Brier tính trên từng fold rồi lấy trung bình ± độ "
        "lệch chuẩn giữa các fold. Hiệu chuẩn tính trên dự đoán ngoài mẫu gộp lại: tỉ số quan sát/kỳ vọng (O/E, "
        "1 = đúng về tổng thể), hệ số góc hiệu chuẩn (1 = đúng) và sai lệch hiệu chuẩn kỳ vọng (ECE, 0 = đúng).",
        "",
        "## 3. Luật quyết định (ấn định trước khi xem số)",
        "",
        "1. Ứng viên là chiến lược có AUC-PR trung bình qua các fold cao nhất.",
        f"2. Nếu ứng viên không hơn \"{STRATEGIES[BASELINE]}\" quá **một độ lệch chuẩn giữa các fold** (của AUC-PR "
        f"ứng viên) thì chọn \"{STRATEGIES[BASELINE]}\": chênh lệch cỡ đó không phân biệt được với dao động giữa "
        "các vùng, còn phân bố gốc giữ cho xác suất đúng thang đo. Mất cân bằng khi đó được xử lý bằng cách chọn "
        "ngưỡng.",
        "3. Ngược lại chọn ứng viên, kèm điều kiện phải hiệu chuẩn lại xác suất trước khi hiển thị.",
        "",
        "Luật này nằm trong mã (`imbalance.choose_strategy`), không được chỉnh sau khi có kết quả.",
        "",
        "## 4. Kết quả",
        "",
        "| Chiến lược | AUC-PR (TB ± ĐLC fold) | ROC-AUC | Brier | Nguy cơ dự đoán TB | O/E | Hệ số góc | ECE "
        f"| Precision tại recall {pct(config.TARGET_RECALL, 0)} |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for key, row in table.iterrows():
        name = f"**{row['label']}**" if key == chosen_key else row["label"]
        lines.append(
            f"| {name} | {vi_number(row['auc_pr_mean'], 4)} ± {vi_number(row['auc_pr_std'], 4)} "
            f"| {vi_number(row['roc_auc_mean'], 4)} ± {vi_number(row['roc_auc_std'], 4)} "
            f"| {vi_number(row['brier_mean'], 4)} ± {vi_number(row['brier_std'], 4)} "
            f"| {pct(row['mean_predicted'])} | {vi_number(row['observed_expected'], 2)} "
            f"| {vi_number(row['calibration_slope'], 2)} | {vi_number(row['ece'], 4)} "
            f"| {pct(row['precision_at_target_recall'])} |"
        )
    lines += [
        "",
        f"Tỉ lệ thật trong mẫu: {pct(prevalence, 2)}. In đậm: chiến lược được luật chọn.",
        "",
        "![So sánh chiến lược](figures/06_imbalance_strategies.png)",
        "",
        "## 5. Quyết định",
        "",
        f"- Ứng viên (AUC-PR trung bình cao nhất): **{STRATEGIES[best_key]}**, "
        f"{vi_number(decision['best_auc_pr'], 4)}.",
    ]
    if best_key == BASELINE:
        lines.append(f"- Ứng viên chính là \"{STRATEGIES[BASELINE]}\": không chiến lược nào xếp hạng tốt hơn phân bố "
                     "gốc trên các fold này, nên không cần xét đến dung sai.")
    else:
        lines.append(
            f"- \"{STRATEGIES[BASELINE]}\" đạt {vi_number(decision['baseline_auc_pr'], 4)}: kém ứng viên "
            f"{vi_number(decision['gap_to_baseline'], 4)}, so với dung sai một độ lệch chuẩn giữa các fold là "
            f"{vi_number(decision['tolerance_one_fold_sd'], 4)} - "
            + ("**nằm trong dung sai**." if decision["within_tolerance"] else "**vượt dung sai**.")
        )
    lines += [
        "",
        f"**Chiến lược được chọn theo luật: {decision['label']}.**",
        "",
    ]
    if decision["agrees_with_training"]:
        lines.append(
            f"Giai đoạn 1 (`training.py`) huấn luyện mọi mô hình với \"{STRATEGIES[TRAINING_STRATEGY]}\". Kết quả "
            "trên **khớp** với lựa chọn đó" + (" (trong phạm vi một lần chạy thử trên mẫu nhỏ)." if fast else ".")
        )
    else:
        lines.append(
            f"**Lưu ý:** Giai đoạn 1 (`training.py`) hiện huấn luyện mọi mô hình với "
            f"\"{STRATEGIES[TRAINING_STRATEGY]}\", **không khớp** với kết quả của luật ở trên. Báo cáo này không tự "
            "đổi cách huấn luyện; cần xem xét lại lựa chọn ở Giai đoạn 1 (và nếu đổi thì phải hiệu chuẩn lại xác "
            "suất) trước khi coi mô hình là đã chốt."
        )
    spread = float(table["auc_pr_mean"].max() - table["auc_pr_mean"].min())
    inflated = others["mean_predicted"]
    lines += [
        "",
        "## 6. Diễn giải",
        "",
        f"- **Xếp hạng:** AUC-PR trung bình của bốn chiến lược nằm trong khoảng "
        f"{vi_number(table['auc_pr_mean'].min(), 4)}-{vi_number(table['auc_pr_mean'].max(), 4)} (chênh nhau "
        f"{vi_number(spread, 4)}), trong khi độ lệch chuẩn giữa các fold của từng chiến lược là "
        f"{vi_number(table['auc_pr_std'].min(), 4)}-{vi_number(table['auc_pr_std'].max(), 4)}. "
        + ("Lấy mẫu lại hay đặt trọng số không giúp mô hình phân biệt tốt hơn một cách đáng tin trên các fold này."
           if decision["within_tolerance"] else
           "Ở đây chiến lược tốt nhất vượt phân bố gốc nhiều hơn mức dao động giữa các fold."),
        f"- **Xác suất:** với \"{STRATEGIES[BASELINE]}\", nguy cơ dự đoán trung bình là "
        f"{pct(baseline['mean_predicted'], 2)} so với tỉ lệ thật {pct(prevalence, 2)} (O/E "
        f"{vi_number(baseline['observed_expected'], 2)}, hệ số góc {vi_number(baseline['calibration_slope'], 2)}). "
        f"Ba chiến lược còn lại cho nguy cơ dự đoán trung bình {pct(inflated.min())}-{pct(inflated.max())} (O/E "
        f"{vi_number(others['observed_expected'].min(), 2)}-{vi_number(others['observed_expected'].max(), 2)}): "
        "chúng thay đổi tỉ lệ lớp mà mô hình nhìn thấy, nên con số phần trăm không còn là ước lượng của tỉ lệ thật "
        "và không thể hiển thị cho người dùng nếu chưa hiệu chuẩn lại.",
        f"- **Ngưỡng:** tại ngưỡng mặc định 0,5, \"{STRATEGIES[BASELINE]}\" chỉ bắt được "
        f"{pct(baseline['recall_at_0.5'])} số ca (đánh dấu {pct(baseline['flagged_share_at_0.5'], 2)} số hồ sơ). "
        "Đó là hệ quả của việc dùng sai ngưỡng, không phải điểm yếu của mô hình: khi cùng yêu cầu recall "
        f"{pct(config.TARGET_RECALL, 0)}, precision của bốn chiến lược là "
        + ", ".join(f"{pct(row['precision_at_target_recall'])} ({row['label']})" for _, row in table.iterrows())
        + f". Dự án vì vậy chọn ngưỡng theo recall mục tiêu {pct(config.TARGET_RECALL, 0)} trên dự đoán ngoài mẫu "
        "(Giai đoạn 1) thay vì thay đổi dữ liệu huấn luyện.",
        "",
        "## 7. Giới hạn",
        "",
        "- " + ("Kết quả tính trên một mẫu con và một hạt giống" if not whole else "Kết quả tính với một hạt giống")
        + "; chỉ một bộ học (LightGBM mặc định) được dùng làm tham chiếu - mô hình tuyến tính hay mạng nơ-ron có "
        "thể phản ứng khác với trọng số lớp.",
        f"- Độ lệch chuẩn tính trên {sample['folds']} fold là ước lượng thô của độ bất định; luật quyết định vì thế "
        "cố ý thận trọng (mặc định giữ phân bố gốc).",
        "- SMOTE nội suy trên các cột đã mã hoá nên tạo ra giá trị \"lai\" ở biến nhị phân và one-hot (ví dụ 0,4 "
        "\"tăng huyết áp\"); một biến thể dành cho biến phân loại (SMOTENC) có thể cho kết quả khác.",
        "- Nhãn là câu trả lời tự khai *đã từng* bị đột quỵ trong một khảo sát cắt ngang của người trưởng thành "
        "Hoa Kỳ: phép so sánh này chỉ nói về khả năng nhận diện nhãn đó, không nói về nguy cơ mắc mới hay quan hệ "
        "nhân quả.",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    return REPORT_PATH


def load_decision() -> dict[str, Any]:
    """Đọc quyết định đã lưu; nếu chưa chạy bước này thì mặc định giữ nguyên phân bố."""
    if DECISION_PATH.exists():
        return json.loads(DECISION_PATH.read_text(encoding="utf-8"))
    return {"strategy": BASELINE, "label": STRATEGIES[BASELINE]}


def run(fast: bool = False, log: Logger = _say, dataset_path: Path | str = config.DATASET_PATH) -> dict[str, Any]:
    """So sánh các chiến lược, áp dụng luật quyết định, ghi bảng + hình + báo cáo; trả về quyết định.

    ``fast=True``: mẫu con 30.000 hồ sơ và 3 fold - chỉ để kiểm tra pipeline, không dùng để báo cáo.
    """
    config.ensure_dirs()
    started = time.time()
    development = _development(dataset_path)
    frame = _subsample(development, FAST_ROWS if fast else SAMPLE_ROWS)
    development_rows = len(development)
    del development
    X = coerce_frame(frame[FEATURE_NAMES])
    y = frame[TARGET].astype(int)
    groups = frame[GROUP_COLUMN].to_numpy()
    n_folds = FAST_FOLDS if fast else config.CV_FOLDS
    folds = grouped_folds(y, groups, n_splits=n_folds)
    sample = {
        "fast": bool(fast),
        "rows": len(frame),
        "development_rows": int(development_rows),
        "strokes": int(y.sum()),
        "prevalence": float(y.mean()),
        "areas": int(pd.Series(groups).nunique()),
        "folds": n_folds,
        "seed": config.RANDOM_STATE,
    }
    log(f"So sánh {len(STRATEGIES)} chiến lược với {MODEL_SPECS[REFERENCE_MODEL].label}: {len(frame):,} hồ sơ "
        f"(trong {development_rows:,} hồ sơ phát triển), {sample['strokes']:,} ca, {sample['areas']} vùng, "
        f"{n_folds} fold theo vùng" + (" (chế độ chạy thử)" if fast else ""))

    table = compare_strategies(X, y, folds, log=log)
    decision = {**choose_strategy(table), "sample": sample}

    table.to_csv(TABLE_PATH)
    DECISION_PATH.write_text(json.dumps(decision, ensure_ascii=False, indent=2), encoding="utf-8")
    plot_comparison(table, decision["strategy"], sample["prevalence"], FIGURE_PATH)
    report = write_report(table, decision, sample)
    log(f"Chọn theo luật: {decision['label']} (ứng viên {STRATEGIES[decision['best_auc_pr_strategy']]}, chênh "
        f"{decision['gap_to_baseline']:.4f} so với dung sai {decision['tolerance_one_fold_sd']:.4f}) -> {report} "
        f"({(time.time() - started) / 60:.1f} phút)")
    return {
        **decision,
        "table": str(TABLE_PATH),
        "decision_file": str(DECISION_PATH),
        "figure": str(FIGURE_PATH),
        "report": str(report),
    }
