"""Sinh và chạy ba notebook trình bày từ mã nguồn của gói (tuỳ chọn).

Chạy:  python scripts/build_notebooks.py        (cần: pip install -e ".[dev]")

Notebook chỉ *gọi* các hàm trong ``stroke_advisor`` rồi hiển thị kết quả, nên
logic không bị chép lại hai nơi. Sửa nội dung notebook ở file này rồi chạy lại.
"""

from __future__ import annotations

import sys
from pathlib import Path

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

ROOT = Path(__file__).resolve().parents[1]
KERNEL = "stroke-advisor"

SETUP = """\
import json
import warnings

import pandas as pd
from IPython.display import Image, display

warnings.filterwarnings("ignore")
pd.set_option("display.max_columns", 30)
pd.set_option("display.float_format", "{:.3f}".format)

from stroke_advisor import config
FIG, TAB = config.FIGURES_DIR, config.TABLES_DIR"""

NOTEBOOKS: dict[str, list[tuple[str, str]]] = {
    "00_eda_imbalance.ipynb": [
        ("md", "# Giai đoạn 0 - Khám phá dữ liệu và xử lý mất cân bằng lớp\n\n"
               "**Câu hỏi cần trả lời**\n\n"
               "1. Dữ liệu có gì, chất lượng ra sao, cần làm sạch những gì?\n"
               "2. Yếu tố nào liên quan tới đột quỵ?\n"
               "3. Với ~5% ca dương tính, nên huấn luyện theo chiến lược nào?\n\n"
               "Notebook chỉ gọi các hàm trong gói `stroke_advisor` (`data.py`, `eda.py`, `imbalance.py`)."),
        ("code", SETUP + "\nfrom stroke_advisor import data, eda, imbalance"),
        ("md", "## A. Khám phá dữ liệu\n\n### A1. Nạp dữ liệu gốc"),
        ("code", "raw = data.load_raw()\nprint(raw.shape)\nraw.head()"),
        ("md", "### A2. Chất lượng dữ liệu\n\nChỉ `bmi` có giá trị thiếu (chuỗi `N/A` trong file gốc)."),
        ("code", "data.quality_report(raw)"),
        ("md", "### A3. Làm sạch\n\nBỏ cột `id` và 1 hồ sơ `gender = Other`. Giá trị thiếu của `bmi` được "
               "**giữ nguyên** - việc điền khuyết nằm trong pipeline huấn luyện để tránh rò rỉ dữ liệu."),
        ("code", "dataset = data.clean(raw)\nsummary = eda.run()   # ghi toàn bộ bảng và hình vào reports/\nsummary"),
        ("md", "### A4. Nhãn mất cân bằng mạnh"),
        ("code", "display(eda.target_distribution(dataset))\nImage(filename=str(FIG / '01_target_distribution.png'), width=620)"),
        ("md", "### A5. Biến số theo nhãn\n\nNgười bị đột quỵ lớn tuổi hơn rõ rệt và có đường huyết cao hơn; "
               "BMI gần như không khác biệt."),
        ("code", "display(eda.numeric_by_stroke(dataset))\nImage(filename=str(FIG / '02_numeric_distributions.png'))"),
        ("md", "### A6. Tỉ lệ đột quỵ theo nhóm"),
        ("code", "display(eda.categorical_stroke_rates(dataset)[['feature_label', 'category_label', 'count', 'strokes', 'stroke_rate_percent']])\n"
                 "Image(filename=str(FIG / '03_stroke_rate_by_category.png'))"),
        ("md", "### A7. Tuổi là yếu tố chi phối\n\n`ever_married` và `work_type` có vẻ liên quan tới đột quỵ, "
               "nhưng chủ yếu vì chúng phản ánh tuổi (trẻ em chưa kết hôn, chưa đi làm). Dự án coi đây là "
               "**biến gián tiếp**."),
        ("code", "display(eda.age_band_stroke_rates(dataset))\nImage(filename=str(FIG / '04_stroke_rate_by_age.png'), width=620)"),
        ("md", "### A8. BMI thiếu không ngẫu nhiên\n\nNhóm thiếu BMI có tỉ lệ đột quỵ cao hơn hẳn - dấu hiệu "
               "của cách thu thập dữ liệu, không phải quan hệ y khoa. Vì vậy mô hình **không** dùng cột "
               "\"BMI bị thiếu\" làm đặc trưng."),
        ("code", "eda.bmi_missing_vs_stroke(dataset)"),
        ("md", "### A9. Tương quan"),
        ("code", "Image(filename=str(FIG / '05_correlations.png'), width=560)"),
        ("md", "## B. Xử lý mất cân bằng lớp\n\nSo sánh 5 chiến lược với cùng một bộ học tham chiếu và cùng "
               "các fold kiểm định chéo (5 fold × 3 lần lặp). Quy tắc chọn được nêu trước khi xem số:\n\n"
               "1. giữ các chiến lược có AUC-PR trong vòng 1 sai số chuẩn so với chiến lược tốt nhất;\n"
               "2. trong số đó chọn Brier score thấp nhất, vì ứng dụng hiển thị xác suất tuyệt đối."),
        ("code", "X_train, X_test, y_train, y_test = data.load_split()\n"
                 "table = imbalance.compare_strategies(X_train, y_train)\n"
                 "table[['label', 'auc_pr_mean', 'auc_pr_std', 'roc_auc_mean', 'brier_mean', 'mean_predicted_risk', 'recall_at_0.5', 'precision_at_recall_80']]"),
        ("code", "decision = imbalance.choose_strategy(table)\ndecision"),
        ("code", "imbalance.plot_comparison(table, decision['strategy'], float(y_train.mean()), FIG / '06_imbalance_strategies.png')\n"
                 "Image(filename=str(FIG / '06_imbalance_strategies.png'))"),
        ("md", "### Kết luận Giai đoạn 0\n\n"
               "- Lấy mẫu lại và trọng số lớp **không cải thiện khả năng xếp hạng** nhưng **thổi phồng xác "
               "suất** lên nhiều lần (cột `mean_predicted_risk` so với tỉ lệ thật ~4,9%).\n"
               "- Nhu cầu \"bắt được nhiều ca\" được giải quyết bằng **chọn ngưỡng theo recall mục tiêu** ở "
               "Giai đoạn 1, không phải bằng cách bóp méo dữ liệu huấn luyện.\n"
               "- Báo cáo đầy đủ: `reports/imbalance_report.md`."),
    ],
    "01_model_training.ipynb": [
        ("md", "# Giai đoạn 1 - Huấn luyện, so sánh và đóng gói mô hình\n\n"
               "**Trình tự**: tinh chỉnh (Optuna) → kiểm định chéo lặp lại → chọn mô hình theo AUC-PR → chọn "
               "ngưỡng theo recall mục tiêu → đánh giá **một lần** trên tập kiểm thử → đóng gói "
               "`PredictionEngine`.\n\n"
               "Việc huấn luyện đầy đủ (khoảng 3 phút) do `scripts/03_train.py` thực hiện; notebook này trình "
               "bày phương pháp và đọc lại kết quả đã lưu."),
        ("code", SETUP + "\nfrom stroke_advisor import data, evaluation, imbalance\n"
                         "from stroke_advisor.modeling import MODEL_SPECS, build_pipeline, cross_validate\n"
                         "from stroke_advisor.prediction_engine import PredictionEngine\n"
                         "from stroke_advisor.schema import SAMPLE_PROFILES"),
        ("md", "## 1. Dữ liệu và chiến lược\n\nTập kiểm thử (20%) được tách ngay từ đầu và không tham gia "
               "bất kỳ quyết định nào."),
        ("code", "X_train, X_test, y_train, y_test = data.load_split()\n"
                 "strategy = imbalance.load_decision()['strategy']\n"
                 "print(f'train={len(X_train)} ({y_train.sum()} ca), test={len(X_test)} ({y_test.sum()} ca), chiến lược={strategy}')"),
        ("md", "## 2. Một pipeline thống nhất cho mọi mô hình\n\n"
               "`tiền xử lý → [lấy mẫu lại] → bộ phân loại`. Tiền xử lý nằm trong pipeline nên chỉ học tham số "
               "từ phần huấn luyện của mỗi fold."),
        ("code", "pipeline = build_pipeline(MODEL_SPECS['decision_tree'].estimator(), strategy)\npipeline"),
        ("md", "Ví dụ: kiểm định chéo cho mô hình mốc (Decision Tree)."),
        ("code", "baseline = cross_validate(MODEL_SPECS['decision_tree'].estimator(), X_train, y_train, strategy)\n"
                 "pd.Series(baseline.summary())"),
        ("md", "## 3. Tinh chỉnh siêu tham số bằng Optuna\n\nBa mô hình boosting được tinh chỉnh với TPE "
               "(30 phép thử, tối đa hoá AUC-PR trung bình 5 fold). Tham số tốt nhất:"),
        ("code", "pd.DataFrame(json.loads((TAB / 'best_params.json').read_text())).T.fillna('')"),
        ("md", "## 4. So sánh mô hình\n\nThước đo chính là **AUC-PR** qua kiểm định chéo. Accuracy không được "
               "dùng: mô hình luôn đoán \"không đột quỵ\" đã đạt ~95%."),
        ("code", "comparison = pd.read_csv(TAB / 'model_comparison.csv', index_col=0)\n"
                 "comparison[['model', 'tuned', 'cv_auc_pr_mean', 'cv_auc_pr_std', 'cv_roc_auc_mean', 'cv_brier_mean', 'test_auc_pr', 'test_roc_auc', 'test_recall', 'test_precision']].sort_values('cv_auc_pr_mean', ascending=False)"),
        ("code", "Image(filename=str(FIG / '07_model_comparison.png'), width=640)"),
        ("code", "display(Image(filename=str(FIG / '08_pr_curves.png'), width=560))\nImage(filename=str(FIG / '09_roc_curves.png'), width=560)"),
        ("md", "## 5. Chọn ngưỡng theo mục tiêu sàng lọc\n\nNgưỡng 0,5 vô nghĩa với bệnh hiếm. Ngưỡng sàng lọc "
               "là ngưỡng cao nhất mà recall trên dự đoán ngoài mẫu vẫn đạt 80%."),
        ("code", "engine = PredictionEngine.load()\nprint(engine.metadata['model_label'], engine.thresholds)\n"
                 "Image(filename=str(FIG / '11_threshold_tradeoff.png'), width=600)"),
        ("md", "## 6. Đánh giá cuối cùng trên tập kiểm thử"),
        ("code", "display(pd.read_csv(TAB / 'final_model_test_metrics.csv', index_col=0))\n"
                 "pd.Series(engine.metadata['test_at_screening'])"),
        ("code", "display(Image(filename=str(FIG / '12_confusion_matrix.png'), width=440))\nImage(filename=str(FIG / '10_calibration.png'), width=480)"),
        ("md", "### Ba nhóm nguy cơ\n\nTần suất đột quỵ thật trong từng nhóm trên tập kiểm thử - đây là con số "
               "ứng dụng hiển thị cho người dùng."),
        ("code", "pd.read_csv(TAB / 'risk_bands_test.csv', index_col=0)"),
        ("md", "## 7. Prediction Engine - giao diện duy nhất tới mô hình"),
        ("code", "profile = SAMPLE_PROFILES['Nam 58 tuổi, tăng huyết áp, đang hút thuốc']\n"
                 "print('predict_proba:', round(engine.predict_proba(profile), 4))\n"
                 "print('predict      :', engine.predict(profile))\n"
                 "engine.assess(profile)"),
        ("code", "engine.what_if(profile, {'smoking_status': 'never smoked', 'bmi': 24}).to_dict()"),
        ("md", "### Kết luận Giai đoạn 1\n\n"
               "- Các mô hình boosting dẫn đầu nhưng khoảng cách tới các mô hình khác nhỏ hơn độ lệch chuẩn "
               "giữa các fold; với ~200 ca dương tính, không nên diễn giải quá mức thứ hạng.\n"
               "- Mô hình cuối và mọi con số: `reports/model_card.md`."),
    ],
    "02_shap_analysis.ipynb": [
        ("md", "# Giai đoạn 2 - Giải thích mô hình bằng SHAP, LIME và Anchor\n\n"
               "**Câu hỏi**: yếu tố nào chi phối dự đoán, mô hình phản ứng thế nào theo từng giá trị, và hành "
               "vi đó có hợp lý về y khoa không?"),
        ("code", SETUP + "\nimport numpy as np\nfrom stroke_advisor import explain_report, guidelines\n"
                         "from stroke_advisor.prediction_engine import PredictionEngine\n"
                         "from stroke_advisor.schema import SAMPLE_PROFILES, TARGET, coerce_frame"),
        ("md", "## 1. SHAP trong không gian xác suất\n\nĐóng góp được tính bằng TreeSHAP can thiệp với "
               "`model_output=\"probability\"`, sau đó cộng gộp các cột one-hot về đặc trưng gốc."),
        ("code", "engine = PredictionEngine.load()\n"
                 "frame = coerce_frame(pd.read_csv(config.PROCESSED_DIR / 'test.csv').drop(columns=[TARGET]))\n"
                 "values, base = engine.explainer.shap_values(frame)\n"
                 "print(engine.explainer.method, values.shape, 'mức nền =', round(base, 4))"),
        ("md", "### Kiểm tra tính cộng\n\n`mức nền + tổng đóng góp` phải bằng đúng xác suất mô hình dự đoán - "
               "nhờ vậy lời giải thích luôn khớp với con số hiển thị."),
        ("code", "gap = np.abs(values.sum(axis=1) + base - engine.predict_proba_frame(frame)).max()\nprint(f'Sai lệch lớn nhất: {gap:.2e}')"),
        ("md", "## 2. Tầm quan trọng toàn cục"),
        ("code", "importance = explain_report.global_importance(values)\ndisplay(importance)\n"
                 "Image(filename=str(FIG / '13_shap_importance.png'), width=640)"),
        ("md", "## 3. Mô hình phản ứng thế nào theo giá trị"),
        ("code", "Image(filename=str(FIG / '14_shap_dependence.png'))"),
        ("md", "## 4. Đối chiếu khuyến cáo y khoa\n\nTỉ lệ hồ sơ kiểm thử mà hướng đóng góp của mô hình phù hợp "
               "/ trái với kỳ vọng của y văn (CDC, AHA/ASA 2024, WHO)."),
        ("code", "explain_report.concordance_summary(frame, values).rename(columns=guidelines.STATUS_LABELS).drop(columns=['feature'])"),
        ("md", "## 5. Giải thích cho một hồ sơ cụ thể"),
        ("code", "profile = SAMPLE_PROFILES['Nam 58 tuổi, tăng huyết áp, đang hút thuốc']\n"
                 "explanation = engine.explain(profile)\ndisplay(explanation.to_frame())\n"
                 "Image(filename=str(FIG / '15_local_explanation.png'), width=680)"),
        ("md", "### Đầu ra có cấu trúc cho trợ lý LLM (Giai đoạn 3)"),
        ("code", "print(json.dumps(explanation.to_dict(), ensure_ascii=False, indent=2)[:900], '...')"),
        ("md", "## 6. Đối chứng bằng LIME và Anchor"),
        ("code", "engine.explainer.lime(profile)"),
        ("code", "engine.explainer.anchor(profile)"),
        ("md", "### Kết luận Giai đoạn 2\n\n"
               "- Tuổi chi phối dự đoán; tăng huyết áp, đường huyết và bệnh tim đóng góp theo đúng hướng y văn.\n"
               "- BMI là yếu tố mô hình xử lý **kém nhất quán** với khuyến cáo - ứng dụng gắn nhãn \"Trái với "
               "khuyến cáo\" cho từng trường hợp.\n"
               "- Ba phương pháp (SHAP, LIME, Anchor) nhất trí về các yếu tố chính.\n"
               "- Báo cáo đầy đủ: `reports/explanation_report.md`."),
    ],
}


def build(name: str, cells: list[tuple[str, str]]) -> None:
    notebook = new_notebook(
        cells=[new_markdown_cell(text) if kind == "md" else new_code_cell(text) for kind, text in cells],
        metadata={
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
    )
    ExecutePreprocessor(timeout=900, kernel_name=KERNEL).preprocess(
        notebook, {"metadata": {"path": str(ROOT / "notebooks")}}
    )
    target = ROOT / "notebooks" / name
    nbformat.write(notebook, target)
    print(f"Đã ghi {target.relative_to(ROOT)}")


if __name__ == "__main__":
    from ipykernel.kernelspec import install

    # Đăng ký kernel trỏ vào đúng môi trường đang chạy script (để notebook thấy gói stroke_advisor).
    install(prefix=sys.prefix, kernel_name=KERNEL, display_name="Python (stroke-advisor)")
    (ROOT / "notebooks").mkdir(exist_ok=True)
    for notebook_name, notebook_cells in NOTEBOOKS.items():
        build(notebook_name, notebook_cells)
