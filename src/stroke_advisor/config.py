"""Cấu hình trung tâm: đường dẫn và các hằng số thí nghiệm.

Mọi mô-đun khác đọc cấu hình từ đây, nhờ vậy một tham số chỉ được khai báo ở
đúng một nơi và toàn bộ pipeline có thể tái lập.
"""

from __future__ import annotations

import os
from pathlib import Path

# --- Đường dẫn -------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"                         # tệp nén gốc của CDC và EPA (không sửa, không đưa lên git)
PROCESSED_DIR = DATA_DIR / "processed"
DATASET_PATH = PROCESSED_DIR / "dataset.parquet"   # bộ dữ liệu đã ghép: cá nhân (BRFSS) + môi trường (EPA)

MODELS_DIR = PROJECT_ROOT / "models"
ENGINE_PATH = MODELS_DIR / "prediction_engine.joblib"
# Mô hình của lần chạy thử (--fast) lưu riêng để không bao giờ ghi đè mô hình đã chốt.
FAST_ENGINE_PATH = MODELS_DIR / "fast" / "prediction_engine.joblib"
# Bằng chứng cho mục tiêu của dự án (goal.py), đi kèm mô hình: ứng dụng web và trang xem thử đọc con số từ đây.
GOAL_EVIDENCE_PATH = MODELS_DIR / "goal_evidence.json"

REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
TABLES_DIR = REPORTS_DIR / "tables"

# --- Thí nghiệm ------------------------------------------------------------
RANDOM_STATE = 42
DEV_YEARS = (2019, 2021, 2023)   # dữ liệu phát triển: huấn luyện, kiểm định chéo, chọn mô hình, chọn ngưỡng
TEST_YEAR = 2025                 # kiểm định ngoài theo thời gian: không tham gia huấn luyện, chọn mô hình hay chọn ngưỡng
CV_FOLDS = 5                     # GroupKFold theo vùng đô thị: mỗi fold kiểm định trên các vùng chưa từng thấy
TUNING_FOLDS = 3                 # số fold (cũng theo vùng) dùng trong vòng lặp Optuna
OPTUNA_TRIALS = 12               # số phép thử Optuna cho mỗi mô hình boosting (mỗi phép thử = 3 lần huấn luyện trên ~430.000 hồ sơ)
BOOTSTRAP_ROUNDS = 1000          # số lần lấy mẫu lại khi tính khoảng tin cậy 95%
# Số luồng cho các thư viện boosting. Mặc định tối đa 8 để máy vẫn dùng được việc khác; đổi bằng STROKE_ADVISOR_JOBS.
N_JOBS = int(os.getenv("STROKE_ADVISOR_JOBS") or max(1, min(8, (os.cpu_count() or 2) - 2)))
# Luật chọn mô hình được ấn định TRƯỚC khi nhìn kết quả: mô hình cây tốt nhất được triển khai (TreeSHAP chính
# xác), trừ khi mô hình học sâu hoặc mô hình ghép hơn nó ít nhất chừng này AUC-PR với khoảng tin cậy không chứa 0.
SWITCH_MARGIN = 0.005

# --- Ngưỡng quyết định -----------------------------------------------------
# Bài toán sàng lọc: bỏ sót ca dương tính nguy hiểm hơn báo động giả, nên ngưỡng
# được chọn theo độ nhạy (recall) mục tiêu thay vì mặc định 0,5.
TARGET_RECALL = 0.80      # ngưỡng sàng lọc: bắt được >= 80% ca đột quỵ
HIGH_BAND_RECALL = 0.50   # ngưỡng nhóm "cao": nhóm chứa khoảng 50% ca đột quỵ

# --- Giải thích ------------------------------------------------------------
SHAP_BACKGROUND_SIZE = 300  # số hồ sơ nền dùng làm quần thể tham chiếu cho SHAP

# --- Tệp .env của dự án ------------------------------------------------------
ENV_FILE = PROJECT_ROOT / ".env"
_OFF_WORDS = {"0", "false", "no", "off", "khong", "không", "tat", "tắt"}


def read_env_file(path: Path | str) -> dict[str, str]:
    """Đọc tệp ``.env``: mỗi dòng ``TÊN=giá trị``; bỏ dòng trống, dòng ``#`` và giá trị rỗng.

    Chỉ dùng thư viện chuẩn và không ghi gì vào ``os.environ``: giá trị được đọc qua
    :func:`setting`, còn khoá API được trao thẳng cho client (xem ``agent.new_client``).
    """
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return {}
    values: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.removeprefix("export ").partition("=")
        name, value = name.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif " #" in value:                      # chú thích cuối dòng
            value = value.split(" #", 1)[0].rstrip()
        if name and value:
            values[name] = value
    return values


def _env_file() -> Path | None:
    """``STROKE_ADVISOR_ENV_FILE`` trỏ tới tệp khác; đặt rỗng để không đọc tệp nào (bộ kiểm thử làm vậy)."""
    override = os.getenv("STROKE_ADVISOR_ENV_FILE")
    if override is None:
        return ENV_FILE
    return Path(override) if override.strip() else None


DOTENV: dict[str, str] = read_env_file(_env_file()) if _env_file() else {}


def setting(name: str, default: str = "") -> str:
    """Giá trị một thiết lập: biến môi trường trước, rồi tệp ``.env``, rồi mặc định."""
    return os.getenv(name) or DOTENV.get(name) or default


# --- Trợ lý LLM (Giai đoạn 3) ----------------------------------------------
LLM_MODEL = setting("STROKE_ADVISOR_MODEL", "claude-opus-5-6")
LLM_EFFORT = setting("STROKE_ADVISOR_EFFORT", "medium")
LLM_MAX_TOKENS = int(setting("STROKE_ADVISOR_MAX_TOKENS", "16000"))
# Nếu mô hình chính từ chối một yêu cầu vì chính sách, API tự chuyển sang mô hình dự phòng.
# Đặt STROKE_ADVISOR_FALLBACKS=0 nếu tài khoản không dùng được tính năng (beta) này.
LLM_FALLBACKS = setting("STROKE_ADVISOR_FALLBACKS", "1").strip().lower() not in _OFF_WORDS


def engine_path(fast: bool = False) -> Path:
    """Tệp mô hình ứng với chế độ chạy: bản chạy thử nằm riêng trong ``models/fast``."""
    return FAST_ENGINE_PATH if fast else ENGINE_PATH


def ensure_dirs() -> None:
    """Tạo các thư mục đầu ra nếu chưa tồn tại."""
    for path in (PROCESSED_DIR, MODELS_DIR, FIGURES_DIR, TABLES_DIR):
        path.mkdir(parents=True, exist_ok=True)
