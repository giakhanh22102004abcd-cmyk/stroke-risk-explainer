"""Thử mô hình trên NHANES, một khảo sát khác hẳn khảo sát nó đã học.

    python scripts/11_nhanes.py            # tải 44 bảng (4 MB), tính (khoảng hai phút), ghi bằng chứng, hình và các bảng
    python scripts/11_nhanes.py --check    # tính lại và so với kết quả đã ghi

Cần: models/prediction_engine.joblib và data/processed/dataset.parquet, đều có sẵn trong repo. Kế hoạch được chốt trước khi chạy nằm ở
đầu src/stroke_advisor/nhanes.py.
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
warnings.filterwarnings("ignore")

from stroke_advisor import goal, nhanes  # noqa: E402
from stroke_advisor.data import load_splits  # noqa: E402
from stroke_advisor.prediction_engine import PredictionEngine  # noqa: E402

if __name__ == "__main__":
    engine, (dev, test) = PredictionEngine.load(), load_splits()
    evidence = nhanes.build(engine, nhanes.load(nhanes.fetch()), dev, test, goal.rebuild_oof(engine, dev))
    print("\n".join(nhanes.lines(evidence)))
    if "--check" in sys.argv:
        wrong = nhanes.differences(evidence, nhanes.stored())
        raise SystemExit("Khác kết quả đã ghi: " + "; ".join(wrong) if wrong else 0)
    print(f"Đã ghi {nhanes.save(evidence).name}, {nhanes.draw(evidence, goal.load(engine)).name}")
    for page in (goal.README_PATH, goal.TRAINING_PATH):
        goal.write_readme(goal.load(engine), page)
