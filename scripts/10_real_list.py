"""Vẽ hình "danh sách như thật" của README: tệp phòng nhân sự gửi, và danh sách mời của phần mềm từ chính tệp ấy.

    python scripts/10_real_list.py

Ghi: reports/figures/25_real_list.svg. Cần: models/prediction_engine.joblib.
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
warnings.filterwarnings("ignore")

from stroke_advisor import config  # noqa: E402
from stroke_advisor.prediction_engine import PredictionEngine  # noqa: E402
from stroke_advisor.web import real_list  # noqa: E402

if __name__ == "__main__":
    print(f"Đã ghi {real_list.draw(PredictionEngine.load()).relative_to(config.PROJECT_ROOT)}")
