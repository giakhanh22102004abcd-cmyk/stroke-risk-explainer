"""Bước 2 - So sánh chiến lược xử lý mất cân bằng lớp (Giai đoạn 0b).

Chạy:  python scripts/02_imbalance.py
Ghi:   reports/imbalance_report.md, reports/tables/imbalance_*.{csv,json},
       reports/figures/06_imbalance_strategies.png
"""

from stroke_advisor import imbalance

if __name__ == "__main__":
    imbalance.run()
