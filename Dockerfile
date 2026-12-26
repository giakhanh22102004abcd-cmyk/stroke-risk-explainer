# Web doanh nghiệp của Stroke Risk Explainer (FastAPI + uvicorn), một máy chủ, dữ liệu trong một tệp SQLite.
#
# Mô hình đã huấn luyện (models/prediction_engine.joblib) nằm sẵn trong kho mã; huấn luyện lại bằng: run pipeline.
#   docker compose up -d --build
#   docker compose run --rm web python -m stroke_advisor.web create-admin --username quantri --full-name "Quản trị"
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=Asia/Ho_Chi_Minh \
    STROKE_WEB_DB=/app/instance/stroke_web.db

# LightGBM cần thư viện OpenMP của hệ thống.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Gói được cài kiểu editable: mã nguồn ở /app/src và mô hình ở /app/models, đúng chỗ config.py tìm.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install -e ".[web]"

COPY models ./models
RUN test -f models/prediction_engine.joblib \
 || (echo "Thiếu models/prediction_engine.joblib. Chạy '.\\run pipeline' trên máy rồi build lại." && exit 1)

# Chạy bằng người dùng thường; cơ sở dữ liệu nằm trong volume /app/instance.
RUN useradd --create-home --uid 1000 app && mkdir -p /app/instance && chown app:app /app/instance
USER app
VOLUME ["/app/instance"]

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"

CMD ["python", "-m", "stroke_advisor.web", "serve", "--host", "0.0.0.0", "--port", "8000"]
