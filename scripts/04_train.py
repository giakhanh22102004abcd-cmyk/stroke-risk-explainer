"""Giai đoạn 1: tinh chỉnh, kiểm định chéo theo vùng, chọn mô hình, kiểm định ngoài 2025 và lưu Prediction Engine.

    python scripts/04_train.py            # đầy đủ (vài giờ trên máy cá nhân; từng mô hình được lưu đệm)
    python scripts/04_train.py --fast     # chạy thử vài phút trên mẫu con, không tinh chỉnh
    python scripts/04_train.py --only mlp,ft_transformer   # chỉ huấn luyện và lưu đệm các mô hình nêu tên
                                                           # (để chạy song song nhiều tiến trình)
    python scripts/04_train.py --refine   # chạy trước vòng tinh chỉnh sâu khi các mô hình cây đã xong
    python scripts/04_train.py --attach-support   # gắn bảng "hồ sơ hiếm gặp", độ nhạy khi tệp thiếu cột bệnh nền, bộ ngưỡng cho người đang đi làm
                                                  # và ghi chú luật chọn mới vào engine đã lưu, rồi viết lại model
                                                  # card; không huấn luyện lại
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
warnings.filterwarnings("ignore")

from stroke_advisor import training  # noqa: E402

if __name__ == "__main__":
    fast = "--fast" in sys.argv
    if "--attach-support" in sys.argv:
        training.attach_support(fast=fast)
    elif "--refine" in sys.argv:
        training.refine()
    elif "--only" in sys.argv:
        training.prepare(sys.argv[sys.argv.index("--only") + 1].split(","), fast=fast)
    else:
        training.run(fast=fast)
