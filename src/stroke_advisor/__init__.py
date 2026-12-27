"""Stroke Risk Explainer (trước đây: AI Stroke Risk Advisor).

Tên gói ``stroke_advisor`` và lệnh ``stroke-advisor`` giữ nguyên để không phá vỡ cài đặt có sẵn.

Cả dự án trả lời một câu hỏi, viết ở ``goal.QUESTION``: khi số suất khám chuyên sâu có hạn, nên mời ai trước và vì sao.
``goal.py`` giữ câu hỏi, bảy tiêu chí và bằng chứng; mọi nơi khác (README, ứng dụng, trang xem thử) lấy từ đó.

Gói mã nguồn được tổ chức theo đúng trình tự các giai đoạn của dự án:

    Giai đoạn 0  sources.py, data.py, eda.py,       Dữ liệu CDC BRFSS + EPA, khám phá, mất cân bằng lớp
                 imbalance.py
    Giai đoạn 1  modeling.py, deep.py, training.py, Huấn luyện có kiểm định theo vùng và theo năm, so sánh
                 evaluation.py, sensitivity.py,     boosting với học sâu, phân tích độ nhạy, đóng gói mô hình
                 prediction_engine.py
    Giai đoạn 2  explanation_engine.py,             Giải thích (SHAP, LIME, Anchor) và đối chiếu khuyến cáo
                 guidelines.py, explain_report.py
    Giai đoạn 3  agent.py                           Trợ lý LLM và mô phỏng what-if
    Giai đoạn 4  web/                               Web doanh nghiệp (FastAPI): đợt khám, ưu tiên, giải thích
    Mục tiêu     goal.py, verify.py                 Đo mục tiêu theo số suất khám; tính lại mọi con số đã công bố
                 demo_page/                         Trang xem thử docs/index.html, mô hình chạy trong trình duyệt
                 mechanism.py                       Hình 3D về cơ chế đột quỵ: chữ từng bước, yếu tố, nguồn

Công cụ làm việc hằng ngày (dùng lại các lớp trên, không thêm logic mô hình):

    batch.py     Chấm điểm nhiều hồ sơ từ tệp CSV/Excel
    report.py    Báo cáo một hồ sơ (HTML/Markdown) để lưu hoặc in
    cli.py       Lệnh `stroke-advisor`: app, predict, score, chat, template, goal, verify, pipeline...
"""

__version__ = "2.47.0"
