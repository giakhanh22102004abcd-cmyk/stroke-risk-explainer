"""Giả lập: nếu người đi làm có tuổi, thuốc lá, huyết áp, cân nặng như người Việt thì ba cách xếp ra sao.

    python scripts/12_vietnam.py            # tính (khoảng một phút), ghi bằng chứng và các bảng
    python scripts/12_vietnam.py --check    # tính lại và so với kết quả đã ghi

Cần: models/prediction_engine.joblib và data/processed/dataset.parquet, đều có sẵn trong repo. Kế hoạch được chốt trước khi chạy nằm ở
đầu src/stroke_advisor/vietnam.py.
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
warnings.filterwarnings("ignore")

from stroke_advisor import goal, vietnam  # noqa: E402
from stroke_advisor.data import load_splits  # noqa: E402
from stroke_advisor.prediction_engine import PredictionEngine  # noqa: E402

if __name__ == "__main__":
    engine = PredictionEngine.load()
    evidence = vietnam.build(engine, load_splits()[1])
    print("\n".join(vietnam.lines(evidence)))
    if "--check" in sys.argv:
        wrong = vietnam.differences(evidence, vietnam.stored())
        raise SystemExit("Khác kết quả đã ghi: " + "; ".join(wrong) if wrong else 0)
    print(f"Đã ghi {vietnam.save(evidence).name}")
    for page in goal.PAGES:
        goal.write_readme(goal.load(engine), page)
