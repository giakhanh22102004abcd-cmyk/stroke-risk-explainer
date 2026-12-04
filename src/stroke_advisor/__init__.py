"""Stroke Risk Explainer (trước đây: AI Stroke Risk Advisor).

Tên gói ``stroke_advisor`` và lệnh ``stroke-advisor`` giữ nguyên để không phá vỡ cài đặt có sẵn.

Gói mã nguồn được tổ chức theo đúng trình tự các giai đoạn của dự án:

    Giai đoạn 0  data.py, eda.py, imbalance.py      Dữ liệu và mất cân bằng lớp
    Giai đoạn 1  modeling.py, training.py,          Huấn luyện, so sánh, đóng gói mô hình
                 prediction_engine.py
    Giai đoạn 2  explanation_engine.py,             Giải thích (SHAP, LIME, Anchor)
                 guidelines.py, explain_report.py
    Giai đoạn 3  agent.py                           Trợ lý LLM và mô phỏng what-if
    Giai đoạn 4  ui/ + app.py                       Ứng dụng web Streamlit

Công cụ làm việc hằng ngày (dùng lại các lớp trên, không thêm logic mô hình):

    batch.py     Chấm điểm nhiều hồ sơ từ tệp CSV/Excel
    report.py    Báo cáo một hồ sơ (HTML/Markdown) để lưu hoặc in
    cli.py       Lệnh `stroke-advisor`: app, predict, score, chat, template, info, check, pipeline...
"""

__version__ = "1.2.0"
