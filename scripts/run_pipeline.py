"""Chạy toàn bộ pipeline theo đúng thứ tự: EDA -> mất cân bằng -> huấn luyện -> giải thích.

Chạy:  python scripts/run_pipeline.py [--trials 30] [--quick] [--steps train explain]

Tương đương lệnh ``stroke-advisor pipeline`` (cùng một phần cài đặt trong ``stroke_advisor.cli``).
Sau khi chạy xong, mở ứng dụng bằng:  stroke-advisor app   (hoặc: streamlit run app.py)
"""

import sys

from stroke_advisor.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["pipeline", *sys.argv[1:]]))
