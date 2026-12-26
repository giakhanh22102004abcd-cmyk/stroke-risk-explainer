"""Mục tiêu của dự án: với số suất khám có hạn, mô hình hơn cách xếp đơn giản bao nhiêu.

    python scripts/07_goal.py            # tính lại từ mô hình và dữ liệu trong repo (khoảng hai phút)
    python scripts/07_goal.py --render   # chỉ vẽ lại hình, bảng và báo cáo từ bằng chứng đã lưu

Ghi: models/goal_evidence.json (ứng dụng web và trang xem thử đọc), reports/goal_report.md,
     reports/tables/goal_capacity.csv, reports/figures/22 đến 24, và các bảng của README.md.
Cần: models/prediction_engine.joblib và data/processed/dataset.parquet, cả hai có sẵn trong repo.
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
warnings.filterwarnings("ignore")

from stroke_advisor import goal  # noqa: E402
from stroke_advisor.prediction_engine import PredictionEngine  # noqa: E402

if __name__ == "__main__":
    if "--render" in sys.argv:
        saved = goal.load(PredictionEngine.load())
        if saved is None:
            raise SystemExit("Chưa có bằng chứng khớp với mô hình đang dùng; chạy lại không kèm --render.")
        goal.render(saved)
    else:
        goal.run()
