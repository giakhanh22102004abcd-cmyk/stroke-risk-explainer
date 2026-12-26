"""Chạy lại toàn bộ pipeline bằng một lệnh.

    python scripts/run_pipeline.py            # tương đương: python -m stroke_advisor pipeline
    python scripts/run_pipeline.py --help     # các tuỳ chọn (được chuyển nguyên cho lệnh pipeline)

Muốn chạy từng bước thì dùng các script đánh số, theo đúng thứ tự:

    python scripts/00_download_data.py     # tải dữ liệu gốc CDC SMART BRFSS + EPA AQS (một lần)
    python scripts/01_build_dataset.py     # ghép thành data/processed/dataset.parquet (một lần)
    python scripts/02_eda.py               # khám phá dữ liệu
    python scripts/03_imbalance.py         # so sánh chiến lược xử lý mất cân bằng lớp
    python scripts/04_train.py             # huấn luyện, chọn mô hình, kiểm định ngoài 2025, lưu Prediction Engine
    python scripts/05_sensitivity.py       # phân tích độ nhạy của các yếu tố môi trường
    python scripts/06_explain.py           # giải thích mô hình (SHAP)
    python scripts/07_goal.py              # đo mục tiêu: cùng số suất, mô hình hơn cách xếp đơn giản bao nhiêu
    python scripts/08_demo_page.py         # dựng trang xem thử docs/index.html từ mô hình vừa đo

Lưới của hình 3D (scripts/09_anatomy.py) không phụ thuộc mô hình nên không nằm trong pipeline.

Các bước 02-06 nhận ``--fast`` để chạy thử trên mẫu con. Khi đã có mô hình, mở ứng dụng web bằng:

    python -m stroke_advisor.web serve
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from stroke_advisor.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(["pipeline", *sys.argv[1:]]))
