"""Dựng lại trang xem thử docs/index.html: cả mô hình nằm trong một tệp HTML, chạy ngay trong trình duyệt.

    python scripts/08_demo_page.py

Ghi: docs/index.html và các tệp của hình 3D trong docs/3d (GitHub Pages phục vụ từ thư mục docs/, xem
docs/03_web_va_quy_trinh.md, mục 12), cùng docs/.nojekyll.
Cần: models/prediction_engine.joblib, models/goal_evidence.json và data/processed/dataset.parquet, đều có sẵn trong repo.
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
warnings.filterwarnings("ignore")

from stroke_advisor import config, demo_page  # noqa: E402

if __name__ == "__main__":
    path = demo_page.run()
    print(f"Đã ghi {path.relative_to(config.PROJECT_ROOT)} ({path.stat().st_size // 1024} KB)")
