"""Stroke Risk Explainer - ứng dụng web (Giai đoạn 4).

Chạy:  streamlit run app.py

File này chỉ điều phối: nạp mô hình, vẽ thanh trên cùng (chế độ một hồ sơ / nhiều hồ sơ), rồi
hiển thị màn hình nhập hồ sơ hoặc màn hình kết quả. Toàn bộ logic nằm trong gói ``stroke_advisor``.
"""

import logging
import threading

import streamlit as st

from stroke_advisor import agent
from stroke_advisor.prediction_engine import PredictionEngine
from stroke_advisor.ui import sections, theme

st.set_page_config(
    page_title="Stroke Risk Explainer",
    page_icon=":material/monitor_heart:",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _warm_up(engine: PredictionEngine) -> None:
    """Chuẩn bị sẵn những phần nạp chậm của màn hình kết quả, chạy ở nền trong lúc người dùng nhập hồ sơ.

    Lần đầu dựng bộ giải thích SHAP mất khoảng 2 giây, và nạp thư viện Anthropic (để biết trợ lý AI đã được
    cấu hình hay chưa) mất thêm vài giây. Làm sẵn ở nền thì lần xem kết quả đầu tiên hiện ra ngay.
    """
    try:
        _ = engine.explainer
        agent.has_credentials()
    except Exception:  # chỉ là tối ưu: nếu có lỗi thật, màn hình kết quả sẽ báo như bình thường
        logging.getLogger(__name__).debug("Không chuẩn bị sẵn được màn hình kết quả", exc_info=True)


@st.cache_resource(show_spinner="Đang nạp mô hình...")
def load_engine() -> PredictionEngine:
    engine = PredictionEngine.load()
    threading.Thread(target=_warm_up, args=(engine,), name="stroke-advisor-warm-up", daemon=True).start()
    return engine


def main() -> None:
    theme.inject()
    try:
        engine = load_engine()
    except FileNotFoundError:
        sections.missing_model()
        return

    mode = sections.top_bar()
    if mode == sections.MODE_BATCH:
        sections.keep_form_values()
        sections.batch_section(engine)
        return

    profile = st.session_state["profile"]
    if profile is None or st.session_state["view"] == sections.VIEW_FORM:
        sections.profile_form(engine)
        return

    sections.keep_form_values()
    sections.result_view(engine, profile, engine.assess(profile), engine.explain(profile))


main()
