"""Giai đoạn 0: so sánh bốn chiến lược xử lý mất cân bằng lớp bằng kiểm định chéo theo vùng đô thị.

    python scripts/03_imbalance.py            # mẫu con cố định 200.000 hồ sơ phát triển, 5 fold
    python scripts/03_imbalance.py --fast     # chạy thử: 30.000 hồ sơ, 3 fold

Ghi: reports/imbalance_report.md, reports/tables/imbalance_strategies.csv, reports/tables/imbalance_decision.json,
     reports/figures/06_imbalance_strategies.png
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
warnings.filterwarnings("ignore")

from stroke_advisor import imbalance  # noqa: E402

if __name__ == "__main__":
    imbalance.run(fast="--fast" in sys.argv)
