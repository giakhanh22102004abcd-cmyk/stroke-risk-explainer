"""Bước 3 - Huấn luyện, so sánh và đóng gói mô hình (Giai đoạn 1).

Chạy:  python scripts/03_train.py [--trials 30]
Ghi:   models/prediction_engine.joblib, reports/model_card.md,
       reports/tables/model_comparison.csv, reports/figures/07..12_*.png
"""

import argparse

from stroke_advisor import config, training

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=config.OPTUNA_TRIALS,
                        help="Số phép thử Optuna cho mỗi mô hình boosting (0 = dùng tham số mặc định).")
    training.run(n_trials=parser.parse_args().trials)
