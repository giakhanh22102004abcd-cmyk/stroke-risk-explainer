"""Bước 4 - Phân tích giải thích mô hình (Giai đoạn 2).

Chạy:  python scripts/04_explain.py
Ghi:   reports/explanation_report.md, reports/tables/shap_*.csv,
       reports/figures/13..15_*.png
"""

from stroke_advisor import explain_report

if __name__ == "__main__":
    explain_report.run()
