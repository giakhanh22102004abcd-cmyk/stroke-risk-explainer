"""Giai đoạn 0a - Dựng bộ dữ liệu 2.0 (CDC SMART BRFSS × EPA AQS) -> data/processed/dataset.parquet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from stroke_advisor import sources  # noqa: E402

if __name__ == "__main__":
    sources.build()
