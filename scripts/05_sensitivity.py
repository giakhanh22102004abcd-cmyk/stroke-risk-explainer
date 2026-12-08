"""Phân tích độ nhạy: môi trường đóng góp bao nhiêu, và cái giá của những biến đã chủ động loại khỏi mô hình.

    python scripts/05_sensitivity.py            # đầy đủ (cần mô hình do scripts/04_train.py lưu)
    python scripts/05_sensitivity.py --fast     # chạy thử trên mẫu con

Ghi: reports/sensitivity_report.md, các bảng độ nhạy trong reports/tables/, reports/figures/16..18_*.png,
     và gắn phần tóm tắt môi trường vào metadata của mô hình đã lưu.
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
warnings.filterwarnings("ignore")

from stroke_advisor import sensitivity  # noqa: E402

if __name__ == "__main__":
    sensitivity.run(fast="--fast" in sys.argv)
