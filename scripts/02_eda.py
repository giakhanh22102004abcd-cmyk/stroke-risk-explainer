"""Giai đoạn 0: khám phá dữ liệu phát triển 2019-2023 (luồng chọn hồ sơ, nhãn, chất lượng, cá nhân, môi trường).

    python scripts/02_eda.py            # toàn bộ dữ liệu phát triển
    python scripts/02_eda.py --fast     # chạy thử trên mẫu con, chỉ để kiểm tra pipeline

Ghi: reports/eda_report.md, reports/tables/eda_*.csv, reports/figures/01..05_*.png
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
warnings.filterwarnings("ignore")

from stroke_advisor import eda  # noqa: E402

if __name__ == "__main__":
    eda.run(fast="--fast" in sys.argv)
