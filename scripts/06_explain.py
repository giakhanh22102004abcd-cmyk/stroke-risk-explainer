"""Giai đoạn 2: giải thích mô hình đã lưu bằng SHAP trên một mẫu của tập kiểm định ngoài 2025.

    python scripts/06_explain.py            # mẫu 5.000 hồ sơ (cần mô hình do scripts/04_train.py lưu)
    python scripts/06_explain.py --fast     # chạy thử: 1.000 hồ sơ

Ghi: reports/explanation_report.md, reports/tables/shap_global_importance.csv,
     reports/tables/shap_guideline_concordance.csv, reports/tables/local_explanation_examples.json,
     reports/figures/19..21_*.png
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
warnings.filterwarnings("ignore")

from stroke_advisor import explain_report  # noqa: E402

if __name__ == "__main__":
    explain_report.run(fast="--fast" in sys.argv)
