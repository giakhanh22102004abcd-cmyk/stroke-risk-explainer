"""Stroke Risk Explainer - ứng dụng web (Giai đoạn 4).

Chạy:  streamlit run app.py

File này chỉ điều phối: nạp mô hình, chọn chế độ (một hồ sơ / nhiều hồ sơ), nhận hồ sơ
từ thanh bên rồi gọi từng phần giao diện theo đúng thứ tự các bước. Toàn bộ logic nằm
trong gói ``stroke_advisor``.
"""

import streamlit as st

from stroke_advisor.prediction_engine import PredictionEngine
from stroke_advisor.ui import sections, theme

st.set_page_config(
    page_title="Stroke Risk Explainer",
    page_icon=":material/monitor_heart:",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource(show_spinner="Đang nạp mô hình...")
def load_engine() -> PredictionEngine:
    return PredictionEngine.load()


def main() -> None:
    theme.inject()
    try:
        engine = load_engine()
    except FileNotFoundError:
        sections.missing_model()
        return

    mode = sections.mode_switch()
    if mode == sections.MODE_BATCH:
        sections.header()
        sections.batch_section(engine)
        return

    profile = sections.sidebar_form()
    sections.header()
    if profile is None:
        sections.welcome()
        return

    assessment = engine.assess(profile)
    explanation = engine.explain(profile)
    result, why, what_if, chat, about = st.tabs(
        ["Bước 2 · Kết quả", "Bước 3 · Vì sao?", "Bước 4 · Thử thay đổi", "Bước 5 · Hỏi trợ lý AI",
         "Về mô hình và dữ liệu"]
    )
    with result:
        sections.result_section(engine, profile, assessment)
        sections.report_download(engine, profile, assessment, explanation)
    with why:
        sections.explanation_section(engine, profile, explanation)
    with what_if:
        sections.what_if_section(engine, profile)
    with chat:
        sections.chat_section(engine, profile, assessment, explanation)
    with about:
        sections.about_section(engine)


main()
