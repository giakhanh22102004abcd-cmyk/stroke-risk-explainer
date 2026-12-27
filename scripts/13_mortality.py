"""Người chưa đột quỵ mà phần mềm xếp cao, về sau có chết vì đột quỵ nhiều hơn không: NHANES nối giấy chứng tử, theo dõi tới 20 năm.

    python scripts/13_mortality.py            # tải 101 tệp (15 MB), tính (khoảng hai phút), ghi bằng chứng và các bảng
    python scripts/13_mortality.py --check    # tính lại và so với kết quả đã ghi

Cần: models/prediction_engine.joblib, có sẵn trong repo. Kế hoạch được chốt trước khi chạy nằm ở đầu src/stroke_advisor/mortality.py.
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
warnings.filterwarnings("ignore")

from stroke_advisor import ceiling, goal, mortality  # noqa: E402
from stroke_advisor.prediction_engine import PredictionEngine  # noqa: E402
from stroke_advisor.training import _load  # noqa: E402

if __name__ == "__main__":
    engine = PredictionEngine.load()
    people = mortality.load(mortality.fetch())
    evidence, top = mortality.build(engine, people), ceiling.build(engine, people, *_load(False, print)[:2])
    print("\n".join(mortality.lines(evidence) + ceiling.lines(top)))
    if "--check" in sys.argv:
        wrong = mortality.differences(evidence, mortality.stored()) + ceiling.differences(top, ceiling.stored())
        raise SystemExit("Khác kết quả đã ghi: " + "; ".join(wrong) if wrong else 0)
    print(f"Đã ghi {mortality.save(evidence).name}, {mortality.draw(evidence).name}, {ceiling.save(top).name}, {ceiling.draw(top).name}")
    for page in (goal.README_PATH, goal.TRAINING_PATH):
        goal.write_readme(goal.load(engine), page)
