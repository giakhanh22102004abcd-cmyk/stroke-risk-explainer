"""Các phần của trang, theo đúng trình tự người dùng đi qua.

    Bước 1  sidebar_form        nhập hồ sơ
    Bước 2  result_section      con số và ý nghĩa của nó
    Bước 3  explanation_section vì sao mô hình đưa ra con số đó
    Bước 4  what_if_section     thử thay đổi các yếu tố
    Bước 5  chat_section        hỏi trợ lý AI
            about_section       mô hình, dữ liệu và giới hạn

Ngoài luồng năm bước cho một hồ sơ còn có chế độ "Nhiều hồ sơ" (batch_section): tải một
tệp CSV/Excel và nhận bảng kết quả cho cả loạt.
"""

from __future__ import annotations

import logging
import math
from typing import Any

import pandas as pd
import streamlit as st

from .. import agent, batch, config, guidelines, report
from ..explanation_engine import METHOD_LABELS, Explanation, plain_language
from ..formatting import pct, relative_to_average, signed_pp, vi_number
from ..prediction_engine import BAND_HIGH, BAND_LABELS, BAND_LOW, BAND_MODERATE, PredictionEngine, RiskAssessment
from ..schema import (
    BINARY_FEATURES,
    FEATURES,
    SAMPLE_PROFILES,
    ProfileError,
    consistency_issues,
    describe_profile,
    format_value,
    validate_profile,
)
from . import charts, components

_IN = "in_"  # tiền tố khoá session_state của các ô nhập liệu

logger = logging.getLogger(__name__)

MODE_SINGLE, MODE_BATCH = "Một hồ sơ", "Nhiều hồ sơ"

_BADGES = {
    guidelines.CONSISTENT: ":green-badge[:material/check_circle: Phù hợp khuyến cáo]",
    guidelines.INCONSISTENT: ":red-badge[:material/error: Trái với khuyến cáo]",
    guidelines.PROXY: ":gray-badge[:material/link: Biến gián tiếp]",
    guidelines.NO_GUIDELINE: ":blue-badge[:material/help: Không có khuyến cáo định hướng]",
}

_SUGGESTED_QUESTIONS = [
    "Giải thích kết quả này cho tôi bằng lời đơn giản",
    "Yếu tố nào tôi có thể thay đổi để giảm nguy cơ?",
    "Nếu 10 năm nữa các chỉ số vẫn như vậy thì sao?",
]
_THINKING = "_Đang suy nghĩ…_"
_INTERRUPTED = ("Câu trả lời bị gián đoạn nên trợ lý không ghi nhớ lượt hỏi này. Nếu cần, bạn hãy gửi lại câu hỏi.")
_NOT_RECORDED = " Câu hỏi này chưa được trợ lý ghi nhận; sau khi xử lý lỗi, bạn hãy gửi lại câu hỏi."


# --- Bước 1: nhập hồ sơ ------------------------------------------------------
def _init_state() -> None:
    state = st.session_state
    state.setdefault("profile", None)
    state.setdefault("profile_version", 0)
    for name, feature in FEATURES.items():
        key = _IN + name
        if key in state:
            continue
        if name in BINARY_FEATURES:
            state[key] = bool(feature.default)
        elif name == "age":
            state[key] = int(feature.default)
        elif feature.kind == "numeric":
            state[key] = float(feature.default)
        else:
            state[key] = feature.default
    state.setdefault(_IN + "bmi_unknown", False)


def _set_profile(profile: dict[str, Any]) -> None:
    st.session_state["profile"] = validate_profile(profile)
    st.session_state["profile_version"] += 1


def _load_sample(name: str) -> None:
    """Điền hồ sơ mẫu vào biểu mẫu và hiển thị ngay kết quả (dùng làm callback của nút)."""
    profile = SAMPLE_PROFILES[name]
    state = st.session_state
    for key, value in profile.items():
        if key in BINARY_FEATURES:
            state[_IN + key] = bool(value)
        elif key == "age":
            state[_IN + key] = int(value)
        elif FEATURES[key].kind == "numeric":
            state[_IN + key] = float(value)
        else:
            state[_IN + key] = value
    state[_IN + "bmi_unknown"] = False
    _set_profile(profile)


def _choice(name: str, widget, **kwargs) -> None:
    feature = FEATURES[name]
    widget(feature.label, options=feature.values, format_func=lambda v: feature.options[v],
           key=_IN + name, help=feature.help, **kwargs)


def mode_switch() -> str:
    """Công tắc ở đầu thanh bên: làm việc với một hồ sơ hay với cả một tệp nhiều hồ sơ."""
    _init_state()
    with st.sidebar:
        mode = st.radio(
            "Chế độ làm việc", [MODE_SINGLE, MODE_BATCH], horizontal=True, key="mode",
            help="Một hồ sơ: nhập tay, xem giải thích chi tiết và hỏi trợ lý. "
                 "Nhiều hồ sơ: tải một tệp CSV/Excel để chấm cả loạt.",
        )
        if mode == MODE_BATCH:
            # Biểu mẫu không được vẽ ở chế độ này; gán lại để Streamlit không xoá giá trị đang nhập dở.
            for key in [key for key in st.session_state if key.startswith(_IN)]:
                st.session_state[key] = st.session_state[key]
            st.markdown("### Chấm điểm nhiều hồ sơ")
            st.caption("Tải tệp ở khung chính. Mô hình chạy ngay trên máy này; tệp không được gửi đi đâu. "
                       f"Chuyển về **{MODE_SINGLE}** để nhập tay và xem giải thích chi tiết.")
    return mode


def sidebar_form() -> dict[str, Any] | None:
    """Biểu mẫu hồ sơ ở thanh bên; trả về hồ sơ đã gửi gần nhất (hoặc None)."""
    _init_state()
    state = st.session_state
    with st.sidebar:
        st.markdown("### Bước 1 · Hồ sơ sức khỏe")
        st.caption("Điền thông tin rồi bấm **Ước tính nguy cơ**. Mô hình chạy ngay trên máy này.")
        with st.form("profile_form", border=False):
            st.markdown("**Thông tin cơ bản**")
            st.number_input("Tuổi", min_value=1, max_value=100, step=1, key=_IN + "age",
                            help=FEATURES["age"].help)
            _choice("gender", st.radio, horizontal=True)

            st.markdown("**Bệnh nền**")
            st.toggle("Tăng huyết áp", key=_IN + "hypertension", help=FEATURES["hypertension"].help)
            st.toggle("Bệnh tim", key=_IN + "heart_disease", help=FEATURES["heart_disease"].help)

            st.markdown("**Chỉ số sức khỏe**")
            st.number_input("Đường huyết trung bình (mg/dL)", min_value=40.0, max_value=400.0, step=1.0,
                            format="%.0f", key=_IN + "avg_glucose_level",
                            help=FEATURES["avg_glucose_level"].help)
            st.number_input("BMI (kg/m²)", min_value=10.0, max_value=70.0, step=0.1, format="%.1f",
                            key=_IN + "bmi", help=FEATURES["bmi"].help)
            st.checkbox("Tôi không biết BMI của mình", key=_IN + "bmi_unknown",
                        help="Mô hình sẽ dùng giá trị trung vị của dữ liệu huấn luyện.")

            st.markdown("**Lối sống và hoàn cảnh**")
            _choice("smoking_status", st.selectbox)
            _choice("work_type", st.selectbox)
            _choice("ever_married", st.radio, horizontal=True)
            _choice("Residence_type", st.radio, horizontal=True)
            submitted = st.form_submit_button("Ước tính nguy cơ", type="primary", width="stretch")

        if submitted:
            profile = {name: state[_IN + name] for name in FEATURES}
            profile["hypertension"] = int(profile["hypertension"])
            profile["heart_disease"] = int(profile["heart_disease"])
            if state[_IN + "bmi_unknown"]:
                profile["bmi"] = None
            issues = consistency_issues(profile)
            if issues:
                st.error(f"{' '.join(issues)} Hãy chọn lại.")
            else:
                try:
                    _set_profile(profile)
                except ProfileError as error:
                    st.error(str(error))

        with st.expander("Dùng thử hồ sơ mẫu"):
            for name in SAMPLE_PROFILES:
                st.button(name, key=f"sample_side_{name}", on_click=_load_sample, args=(name,),
                          width="stretch")
    return state["profile"]


# --- Đầu trang và trạng thái ban đầu -----------------------------------------
def header() -> None:
    st.title("Stroke Risk Explainer")
    st.markdown(
        "Ước tính nguy cơ đột quỵ bằng mô hình học máy, giải thích **vì sao** mô hình đưa ra con số đó "
        "và cho bạn **thử các thay đổi** để xem nguy cơ dịch chuyển thế nào."
    )
    components.disclaimer()


def welcome() -> None:
    """Trạng thái ban đầu: hướng dẫn ba bước và lối tắt bằng hồ sơ mẫu."""
    st.markdown("#### Bắt đầu như thế nào?")
    steps = [
        ("1 · Nhập hồ sơ", "Điền 10 thông tin ở thanh bên trái: tuổi, bệnh nền, chỉ số sức khỏe, lối sống."),
        ("2 · Xem kết quả", "Nhận nguy cơ ước tính, nhóm nguy cơ và lời giải thích từng yếu tố."),
        ("3 · Thử và hỏi", "Kéo thanh trượt để thử các thay đổi, hoặc hỏi trợ lý AI bằng tiếng Việt."),
    ]
    for column, (title, body) in zip(st.columns(3), steps):
        with column.container(border=True):
            st.markdown(f"**{title}**")
            st.markdown(body)
    st.markdown("Chưa có số liệu trong tay? Xem nhanh với một hồ sơ mẫu:")
    for column, name in zip(st.columns(len(SAMPLE_PROFILES)), SAMPLE_PROFILES):
        column.button(name, key=f"sample_main_{name}", on_click=_load_sample, args=(name,), width="stretch")
    st.caption(f"Cần chấm nhiều hồ sơ cùng lúc? Chọn **{MODE_BATCH}** ở đầu thanh bên trái.")


def missing_model() -> None:
    st.title("Stroke Risk Explainer")
    st.error("Chưa tìm thấy mô hình đã huấn luyện.")
    st.markdown("Hãy chạy pipeline một lần (khoảng 4 phút), sau đó tải lại trang:")
    st.code(".\\run pipeline", language="powershell")


# --- Bước 2: kết quả ---------------------------------------------------------
def result_section(engine: PredictionEngine, profile: dict[str, Any], assessment: RiskAssessment) -> None:
    left, right = st.columns([3, 2], gap="large")
    with left:
        components.hero(assessment, engine.thresholds)
    with right:
        components.icon_array(assessment.probability)

    first, second, third = st.columns(3)
    first.metric("So với mức trung bình", relative_to_average(assessment.ratio_to_average), border=True,
                 help=f"Nguy cơ trung bình của quần thể tham chiếu là {pct(assessment.average_risk)}.")
    second.metric("Vị trí trong quần thể tham chiếu", f"Cao hơn {assessment.percentile:.0f}%", border=True,
                  help="Tỉ lệ hồ sơ trong dữ liệu huấn luyện có nguy cơ ước tính thấp hơn hồ sơ này.")
    third.metric(f"Thực tế ở nhóm \"{assessment.band_label}\"", pct(assessment.band_observed_rate),
                 border=True,
                 help="Tỉ lệ người thực sự bị đột quỵ trong nhóm nguy cơ này, đo trên tập kiểm thử "
                      "mà mô hình chưa từng thấy.")

    components.care_card(assessment.band)
    if assessment.out_of_range:
        labels = ", ".join(FEATURES[name].label.lower() for name in assessment.out_of_range)
        st.warning(f"Giá trị {labels} nằm ngoài khoảng mô hình đã gặp khi huấn luyện; kết quả kém tin cậy hơn.",
                   icon=":material/warning:")
    with st.expander("Hồ sơ đã nhập"):
        described = describe_profile(profile)
        st.dataframe(pd.DataFrame({"Thông tin": described.keys(), "Giá trị": described.values()}),
                     hide_index=True, width="stretch")


def report_download(engine: PredictionEngine, profile: dict[str, Any], assessment: RiskAssessment,
                    explanation: Explanation) -> None:
    """Nút tải báo cáo của hồ sơ đang xem: một tệp HTML tự chứa, in ra PDF được."""
    built = report.build_report(engine, profile, assessment=assessment, explanation=explanation)
    left, right = st.columns([1, 2], vertical_alignment="center")
    left.download_button(
        "Tải báo cáo (HTML)", data=built.to_html(), file_name=f"{built.filename_stem}.html",
        mime="text/html", icon=":material/download:", on_click="ignore", width="stretch",
        key=f"report_html_{st.session_state['profile_version']}",
    )
    right.caption("Gồm kết quả, hồ sơ đã nhập, tác động của từng yếu tố và điều nên trao đổi với bác sĩ. "
                  "Mở bằng trình duyệt; muốn có PDF thì chọn In → Lưu thành PDF.")


# --- Chế độ nhiều hồ sơ --------------------------------------------------------
@st.cache_data(show_spinner="Đang chấm điểm các hồ sơ...", max_entries=4)
def _score_file(_engine: PredictionEngine, content: bytes, name: str, explain: bool,
                model_stamp: str) -> tuple[batch.BatchResult, bytes, bytes]:
    """Kết quả chấm điểm cùng hai tệp tải về; ``model_stamp`` làm mới bộ nhớ đệm khi đổi mô hình."""
    result = batch.score_frame(_engine, batch.read_table(content, name), explain=explain)
    return result, batch.to_excel_bytes(result, _engine), batch.to_csv_bytes(result)


def _use_demo() -> None:
    st.session_state["batch_demo_on"] = True


def batch_section(engine: PredictionEngine) -> None:
    st.markdown("#### Chấm điểm nhiều hồ sơ cùng lúc")
    st.markdown(
        "Tải lên một tệp CSV hoặc Excel, mỗi dòng là một hồ sơ. Ứng dụng trả về nguy cơ ước tính, nhóm "
        "nguy cơ và các yếu tố ảnh hưởng chính của từng dòng. Tệp được xử lý ngay trên máy đang chạy ứng "
        "dụng và **không** được gửi cho trợ lý AI hay bất kỳ dịch vụ nào."
    )
    st.session_state.setdefault("batch_demo_on", False)
    left, right = st.columns([3, 2], gap="large")
    with left:
        uploaded = st.file_uploader("Tệp hồ sơ (.csv hoặc .xlsx)", type=["csv", "xlsx"], key="batch_file",
                                    help=f"Tối đa {vi_number(batch.MAX_ROWS, 0)} dòng mỗi lần.")
        explain = st.checkbox("Kèm các yếu tố ảnh hưởng chính của từng hồ sơ", value=True, key="batch_explain",
                              help="Tính bằng SHAP, mất thêm khoảng 2 giây cho mỗi 1.000 hồ sơ.")
    with right:
        with st.container(border=True):
            st.markdown("**Chưa có tệp?**")
            st.download_button("Tải tệp mẫu (CSV)", data=batch.template_csv_bytes(), file_name="ho_so_mau.csv",
                               mime="text/csv", icon=":material/download:", on_click="ignore",
                               key="batch_template", width="stretch")
            st.button("Xem thử với 50 hồ sơ có sẵn", key="batch_demo", on_click=_use_demo, width="stretch")
    with st.expander("Tệp cần những cột nào?"):
        st.markdown("Tên cột không phân biệt hoa/thường và nhận cả nhãn tiếng Việt (ví dụ *Tuổi*, *Giới tính*). "
                    "Các cột khác trong tệp (mã hồ sơ, họ tên...) được giữ nguyên trong kết quả.")
        st.dataframe(batch.column_guide(), hide_index=True, width="stretch")

    if uploaded is not None:
        content, name = uploaded.getvalue(), uploaded.name
    elif st.session_state["batch_demo_on"]:
        content, name = batch.demo_frame(engine).to_csv(index=False).encode("utf-8-sig"), "50_ho_so_co_san.csv"
    else:
        return
    stamp = f"{engine.metadata.get('model_key', '')}|{engine.metadata.get('trained_on', '')}"
    try:
        result, excel_bytes, csv_bytes = _score_file(engine, content, name, explain, stamp)
    except batch.BatchError as error:
        st.error(str(error), icon=":material/error:")
        return

    st.markdown(f"#### Kết quả · {name}")
    counts = result.band_counts
    tiles = st.columns(4)
    tiles[0].metric("Hồ sơ đã chấm", f"{vi_number(result.n_scored, 0)}/{vi_number(result.n_total, 0)}", border=True)
    for tile, band in zip(tiles[1:], (BAND_HIGH, BAND_MODERATE, BAND_LOW)):
        tile.metric(f"Nhóm {BAND_LABELS[band]}", vi_number(counts[band], 0), border=True)
    if result.n_scored:
        at = engine.metadata.get("test_at_screening")
        context = (f" Trên tập kiểm thử, ngưỡng này phát hiện {at['tp']}/{at['tp'] + at['fn']} ca đột quỵ nhưng "
                   f"chỉ khoảng {pct(at['precision'], 0)} số người được gắn cờ thật sự bị đột quỵ - hãy dùng danh "
                   "sách để sắp xếp ưu tiên tầm soát, không để kết luận về từng người." if at else "")
        st.markdown(f"**{vi_number(result.n_flagged, 0)} hồ sơ** vượt ngưỡng sàng lọc "
                    f"{pct(engine.thresholds['screening'])}; nguy cơ ước tính trung bình của cả tệp là "
                    f"{pct(result.mean_risk)}.{context}")
    if result.n_errors:
        st.warning(f"{vi_number(result.n_errors, 0)} dòng không chấm được. Sửa trong tệp gốc theo ghi chú "
                   "bên dưới rồi tải lại.", icon=":material/warning:")
        with st.expander("Các dòng lỗi"):
            st.dataframe(result.errors, hide_index=True, width="stretch")

    st.dataframe(
        result.export("vi", sort=True), hide_index=True, width="stretch",
        column_config={batch.VI_HEADERS["risk_percent"]: st.column_config.NumberColumn(format="%.1f"),
                       batch.VI_HEADERS["percentile"]: st.column_config.NumberColumn(format="%d")},
    )
    stem = name.rsplit(".", 1)[0]
    first, second, note = st.columns([1, 1, 2], vertical_alignment="center")
    first.download_button("Tải kết quả (Excel)", data=excel_bytes, file_name=f"{stem}_ket_qua.xlsx",
                          mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                          icon=":material/download:", on_click="ignore", key="batch_xlsx", type="primary",
                          width="stretch")
    second.download_button("Tải kết quả (CSV)", data=csv_bytes, file_name=f"{stem}_ket_qua.csv", mime="text/csv",
                           icon=":material/download:", on_click="ignore", key="batch_csv", width="stretch")
    note.caption("Bảng trên xếp theo nguy cơ giảm dần; tệp tải về giữ thứ tự dòng của tệp gốc. Tệp Excel có "
                 "thêm trang Ghi chú về mô hình, ngưỡng và ý nghĩa các nhóm.")
    st.caption(batch.DISCLAIMER)


# --- Bước 3: giải thích ------------------------------------------------------
def explanation_section(engine: PredictionEngine, profile: dict[str, Any], explanation: Explanation) -> None:
    st.markdown("#### Vì sao mô hình đưa ra con số này?")
    for line in plain_language(explanation):
        st.markdown(line)
    st.plotly_chart(charts.contribution_chart(explanation), width="stretch", config=charts.CONFIG)
    st.caption("Thanh đỏ: yếu tố đẩy nguy cơ lên. Thanh xanh: yếu tố kéo nguy cơ xuống. Đơn vị là điểm "
               "phần trăm so với mức trung bình của nhóm tham chiếu.")
    with st.expander("Xem số liệu dạng bảng"):
        st.dataframe(explanation.to_frame(), hide_index=True, width="stretch")

    st.markdown("#### Điều này có hợp lý về mặt y khoa không?")
    st.caption("Mỗi yếu tố được đối chiếu với khuyến cáo của CDC, AHA/ASA 2024 và WHO.")
    shown = [c for c in explanation.contributions if c.concordance != guidelines.NEGLIGIBLE_EFFECT][:6]
    for item in shown:
        guide = guidelines.GUIDELINES[item.feature]
        source = f"[{guide.source}]({guide.url})" if guide.url else guide.source
        note = (" **Ở điểm này mô hình đi ngược hiểu biết y khoa - hãy tin khuyến cáo hơn mô hình.**"
                if item.concordance == guidelines.INCONSISTENT else "")
        st.markdown(f"**{item.label}** ({item.value_text}, {signed_pp(item.contribution)} điểm %) "
                    f"{_BADGES[item.concordance]}  \n{guide.summary}{note}  \n"
                    f"<span class='sa-muted'>Nguồn: {source}</span>", unsafe_allow_html=True)
    if not shown:
        st.markdown("Không có yếu tố nào tác động đáng kể tới kết quả của hồ sơ này.")

    actions = agent.suggested_actions(profile)
    if actions:
        st.markdown("#### Điều bạn có thể trao đổi với bác sĩ")
        st.markdown("\n".join(f"- {action}" for action in actions))

    with st.expander("Dành cho người quan tâm kỹ thuật: phương pháp và đối chứng LIME, Anchor"):
        st.markdown(
            f"Lời giải thích trên dùng **{METHOD_LABELS[explanation.method]}**. Mức nền "
            f"{pct(explanation.base_value)} cộng tổng các đóng góp bằng đúng nguy cơ ước tính "
            f"{pct(explanation.probability)}. LIME và Anchor là hai phương pháp độc lập dùng để kiểm tra chéo."
        )
        key = f"cross_check_{st.session_state['profile_version']}"
        if st.button("Chạy LIME và Anchor cho hồ sơ này", key=f"btn_{key}"):
            with st.spinner("Đang lấy mẫu quanh hồ sơ..."):
                outcome: dict[str, Any] = {}
                try:
                    outcome["lime"] = engine.explainer.lime(profile)
                    outcome["anchor"] = engine.explainer.anchor(profile)
                except Exception as error:  # thư viện đối chứng không được làm hỏng trang
                    outcome["error"] = str(error)
                st.session_state[key] = outcome
        outcome = st.session_state.get(key)
        if outcome and "error" in outcome:
            st.warning(f"Không chạy được phép đối chứng: {outcome['error']}")
        elif outcome:
            st.markdown("**LIME** - mô hình tuyến tính xấp xỉ quanh hồ sơ (trọng số dương = tăng nguy cơ):")
            st.dataframe(outcome["lime"], hide_index=True, width="stretch")
            anchor = outcome["anchor"]
            rule = " **VÀ** ".join(anchor["rule"]) or "(không cần điều kiện nào)"
            st.markdown(
                f"**Anchor** - luật đủ để mô hình giữ nguyên quyết định sàng lọc:  \n"
                f"NẾU {rule} THÌ \"{anchor['decision']}\" "
                f"(đúng với {pct(anchor['precision'], 0)} hồ sơ thoả điều kiện; "
                f"điều kiện bao phủ {pct(anchor['coverage'], 0)} dữ liệu)."
            )


# --- Bước 4: mô phỏng what-if ------------------------------------------------
def what_if_section(engine: PredictionEngine, profile: dict[str, Any]) -> None:
    version = st.session_state["profile_version"]
    st.markdown("#### Nếu thay đổi một vài yếu tố thì sao?")
    st.info("Đây là **mô phỏng trên mô hình**: nó cho biết mô hình ước tính gì cho một người có hồ sơ khác "
            "đi. Nó không chứng minh rằng thay đổi lối sống sẽ làm nguy cơ của bạn giảm đúng bấy nhiêu "
            "(tương quan không phải nhân quả).", icon=":material/info:")

    controls, output = st.columns([2, 3], gap="large")
    changes: dict[str, Any] = {}
    with controls:
        glucose = st.slider("Đường huyết trung bình (mg/dL)", 40, 400,
                            int(round(profile["avg_glucose_level"])), key=f"wi_glucose_{version}")
        if glucose != int(round(profile["avg_glucose_level"])):
            changes["avg_glucose_level"] = float(glucose)

        bmi_known = not (isinstance(profile["bmi"], float) and math.isnan(profile["bmi"]))
        if bmi_known:
            bmi = st.slider("BMI (kg/m²)", 10.0, 70.0, float(round(profile["bmi"] * 2) / 2), 0.5,
                            key=f"wi_bmi_{version}")
            if abs(bmi - profile["bmi"]) >= 0.25:
                changes["bmi"] = bmi
        else:
            st.caption("BMI chưa được nhập nên không mô phỏng được yếu tố này.")

        smoking = FEATURES["smoking_status"]
        choice = st.selectbox("Hút thuốc", smoking.values, index=smoking.values.index(profile["smoking_status"]),
                              format_func=lambda v: smoking.options[v], key=f"wi_smoking_{version}")
        if choice != profile["smoking_status"]:
            changes["smoking_status"] = choice

        years = st.slider("Số năm trôi qua (tuổi tăng thêm)", 0, 20, 0, key=f"wi_years_{version}",
                          help="Giữ nguyên mọi chỉ số khác, chỉ tăng tuổi.")
        if years:
            changes["age"] = min(profile["age"] + years, FEATURES["age"].maximum)

    with output:
        if not changes:
            st.markdown("Điều chỉnh các ô bên trái để tạo một kịch bản. Kết quả cập nhật ngay.")
            return
        result = engine.what_if(profile, changes)
        delta = result.delta
        direction = "không đổi" if abs(delta) < 0.0005 else "tăng" if delta > 0 else "giảm"
        components.comparison(
            result.baseline, result.scenario,
            "Không đổi" if direction == "không đổi"
            else f"{direction.capitalize()} {vi_number(abs(delta) * 100, 1)} điểm %",
        )
        st.plotly_chart(
            charts.what_if_chart(result.baseline.probability, result.scenario.probability,
                                 engine.thresholds["screening"], engine.thresholds["high"]),
            width="stretch", config=charts.CONFIG,
        )
        if result.scenario.band != result.baseline.band:
            st.markdown(f"Nhóm nguy cơ chuyển từ **{result.baseline.band_label}** sang "
                        f"**{result.scenario.band_label}**.")
        else:
            st.markdown(f"Nhóm nguy cơ vẫn là **{result.scenario.band_label}**.")
        for caution in result.cautions:   # ngoài khoảng dữ liệu, trái khuyến cáo, mô hình không phản ứng...
            st.warning(caution.text, icon=":material/warning:")
        st.dataframe(
            pd.DataFrame(
                {
                    "Yếu tố": [FEATURES[name].label for name in changes],
                    "Hiện tại": [format_value(name, profile[name]) for name in changes],
                    "Kịch bản": [format_value(name, value) for name, value in changes.items()],
                }
            ),
            hide_index=True, width="stretch",
        )


# --- Bước 5: trợ lý AI -------------------------------------------------------
def _render_segments(segments: list[tuple[str, str]]) -> None:
    for kind, text in segments:
        if kind == "tool":
            st.caption(f":material/science: {text}")
        elif kind == "error":
            st.error(text)
        elif text.strip():
            st.markdown(text)


def _answer(advisor: agent.StrokeAdvisor, question: str, entry: dict[str, Any]) -> None:
    """Hiển thị câu trả lời dạng dòng chảy (stream) và ghi dần các đoạn vào ``entry`` của lịch sử.

    Ghi dần (thay vì ghi một lần ở cuối) để lịch sử trên màn hình luôn khớp với những gì đã hiện ra,
    kể cả khi Streamlit dừng lần chạy này giữa chừng vì người dùng bấm một nút khác. ``entry["done"]``
    chỉ thành True khi lượt trả lời kết thúc; ``entry["saved"]`` cho biết trợ lý có ghi nhớ lượt này.
    """
    segments: list[tuple[str, str]] = entry["segments"]
    placeholder = st.empty()
    placeholder.markdown(_THINKING)
    buffer, text_open, dropped = "", False, False
    stream = advisor.ask(question)
    try:
        for item in stream:
            if isinstance(item, agent.ToolEvent):
                segments.append(("tool", item.summary()))
                placeholder.markdown(buffer) if buffer.strip() else placeholder.empty()
                st.caption(f":material/science: {item.summary()}")
                placeholder, buffer, text_open = st.empty(), "", False
                placeholder.markdown(_THINKING)
                continue
            if isinstance(item, agent.Notice):
                dropped = dropped or item.dropped
                if item.discard:              # bị từ chối: phần đã hiện ra không còn giá trị
                    segments.clear()
                    buffer, text_open = "", False
            if not text_open:
                segments.append(("text", ""))
                text_open = True
            buffer += item
            segments[-1] = ("text", buffer)
            placeholder.markdown(buffer + " ▌")
        entry["saved"], entry["done"] = not dropped, True
        placeholder.markdown(buffer) if buffer.strip() else placeholder.empty()
    except Exception as error:   # lỗi mạng, đăng nhập, quyền truy cập mô hình...
        logger.exception("Lượt hỏi trợ lý AI thất bại")
        message = agent.describe_error(error, advisor.model) + _NOT_RECORDED
        # Trợ lý không ghi nhớ lượt hỏng, nên các dòng mô phỏng của lượt đó cũng không được giữ lại.
        segments[:] = [segment for segment in segments if segment[0] == "text" and segment[1].strip()]
        segments.append(("error", message))
        entry["done"] = True
        st.error(message)
    finally:
        stream.close()


def _queue_question(text: str) -> None:
    st.session_state["pending_question"] = text


def _new_conversation() -> None:
    st.session_state["chat_version"] = None


def chat_section(engine: PredictionEngine, profile: dict[str, Any], assessment: RiskAssessment,
                 explanation: Explanation) -> None:
    state = st.session_state
    version = state["profile_version"]
    if state.get("chat_version") != version:  # hồ sơ mới (hoặc bấm "Cuộc trò chuyện mới") -> bắt đầu lại
        state["chat_version"] = version
        state["advisor"] = agent.StrokeAdvisor(engine, profile)
        state["chat_history"] = []
        state["chat_round"] = state.get("chat_round", 0) + 1
        state.pop("pending_question", None)
    advisor: agent.StrokeAdvisor = state["advisor"]

    st.markdown("#### Hỏi trợ lý AI về kết quả của bạn")
    st.markdown(agent.opening_summary(assessment, explanation))

    if not agent.has_credentials():
        st.info(agent.SETUP_HINT, icon=":material/key:")
        actions = agent.suggested_actions(profile)
        if actions:
            st.markdown("Trong lúc chưa bật trợ lý AI, đây là các gợi ý dựa trên hồ sơ:")
            st.markdown("\n".join(f"- {action}" for action in actions))
        return

    access = agent.credentials()
    via = f" (dùng {access.label}, máy chủ {access.host})" if access else ""
    st.caption(f"Trợ lý dùng mô hình {advisor.model} qua Anthropic API{via}. Khi bạn gửi câu hỏi, hồ sơ và kết "
               "quả ở trên được gửi tới API để tạo câu trả lời và được tính phí cho tài khoản của thông tin đăng "
               "nhập đó; mọi con số nguy cơ vẫn do mô hình trên máy này tính. Nếu mô hình trên từ chối một yêu "
               "cầu, API có thể chuyển sang một mô hình dự phòng.")
    for warning in (access.warnings if access else []):
        st.warning(warning, icon=":material/warning:")
    others = [model for model in advisor.models_used if not model.startswith(advisor.model)]
    if others:
        st.caption(f":material/swap_horiz: Trong cuộc trò chuyện này API đã trả lời bằng mô hình: "
                   f"{', '.join(advisor.models_used)}.")

    history: list[dict[str, Any]] = state["chat_history"]
    question = state.pop("pending_question", None)
    key = f"{version}_{state['chat_round']}"
    if not history and not question:
        for column, text in zip(st.columns(len(_SUGGESTED_QUESTIONS)), _SUGGESTED_QUESTIONS):
            # Dùng callback: câu hỏi được ghi lại trước khi trang vẽ lại, nên nút không bao giờ nuốt mất lần bấm.
            column.button(text, key=f"suggest_{key}_{text}", width="stretch", on_click=_queue_question, args=(text,))
    elif history:
        st.button("Cuộc trò chuyện mới", key=f"reset_{key}", icon=":material/restart_alt:", type="tertiary",
                  on_click=_new_conversation, help="Xoá cuộc trò chuyện hiện tại và bắt đầu lại với cùng hồ sơ.")

    conversation = st.container()
    # submit_mode="disable": không gửi được câu hỏi thứ hai khi câu trả lời hiện tại còn đang chạy.
    typed = st.chat_input("Ví dụ: Nếu tôi bỏ thuốc lá thì nguy cơ thay đổi thế nào?", key=f"chat_{key}",
                          submit_mode="disable")
    question = typed or question

    with conversation:
        for message in history:
            with st.chat_message(message["role"]):
                _render_segments(message["segments"])
                if not message.get("done", True):
                    st.caption(f":material/history_toggle_off: {_INTERRUPTED}")
        if question:
            with st.chat_message("user"):
                st.markdown(question)
            entry = {"role": "assistant", "segments": [], "saved": False, "done": False}
            history.extend([{"role": "user", "segments": [("text", question)]}, entry])
            with st.chat_message("assistant"):
                _answer(advisor, question, entry)
            st.rerun()   # vẽ lại từ lịch sử: màn hình khớp với những gì đã lưu, các nút gợi ý được thay thế


# --- Về mô hình --------------------------------------------------------------
def about_section(engine: PredictionEngine) -> None:
    meta = engine.metadata
    test, at = meta["test"], meta["test_at_screening"]
    st.markdown("#### Mô hình đứng sau con số")
    st.markdown(
        f"Mô hình **{meta['model_label']}** được huấn luyện ngày "
        f"{'/'.join(reversed(meta['trained_on'].split('-')))} trên "
        f"{vi_number(meta['n_train'], 0)} hồ sơ của bộ dữ liệu Stroke Prediction (Kaggle), trong đó "
        f"{pct(meta['prevalence'])} có đột quỵ. Chất lượng dưới đây đo trên {vi_number(meta['n_test'], 0)} "
        "hồ sơ kiểm thử mà mô hình chưa từng thấy."
    )
    columns = st.columns(4)
    columns[0].metric("AUC-PR", vi_number(test["auc_pr"]["estimate"], 3), border=True,
                      help=f"Thước đo chính cho dữ liệu mất cân bằng. Đoán ngẫu nhiên đạt "
                           f"{vi_number(meta['prevalence'], 3)}. Khoảng tin cậy 95%: "
                           f"{vi_number(test['auc_pr']['ci_lower'], 3)}-{vi_number(test['auc_pr']['ci_upper'], 3)}.")
    columns[1].metric("ROC-AUC", vi_number(test["roc_auc"]["estimate"], 3), border=True,
                      help=f"Khoảng tin cậy 95%: {vi_number(test['roc_auc']['ci_lower'], 3)}-"
                           f"{vi_number(test['roc_auc']['ci_upper'], 3)}.")
    columns[2].metric("Độ nhạy (recall)", pct(at["recall"], 0), border=True,
                      help=f"Tại ngưỡng sàng lọc {pct(at['threshold'])}: phát hiện {at['tp']} trên "
                           f"{at['tp'] + at['fn']} ca đột quỵ.")
    columns[3].metric("Precision", pct(at["precision"], 0), border=True,
                      help="Trong số người bị gắn cờ, tỉ lệ thực sự bị đột quỵ. Thấp là bình thường với "
                           "bệnh hiếm: công cụ dùng để sàng lọc, không để chẩn đoán.")

    st.markdown("**So sánh các mô hình đã thử** (kiểm định chéo trên tập huấn luyện)")
    comparison = pd.DataFrame(meta["comparison"]).sort_values("cv_auc_pr_mean", ascending=False)
    st.dataframe(
        pd.DataFrame(
            {
                "Mô hình": comparison["model"] + comparison["key"].map(
                    lambda key: " (được chọn)" if key == meta["model_key"] else ""),
                "AUC-PR (CV)": comparison["cv_auc_pr_mean"].map(lambda v: vi_number(v, 3)),
                "± độ lệch chuẩn": comparison["cv_auc_pr_std"].map(lambda v: vi_number(v, 3)),
                "ROC-AUC (CV)": comparison["cv_roc_auc_mean"].map(lambda v: vi_number(v, 3)),
                "AUC-PR (kiểm thử)": comparison["test_auc_pr"].map(lambda v: vi_number(v, 3)),
                "Recall (kiểm thử)": comparison["test_recall"].map(lambda v: pct(v, 0)),
            }
        ),
        hide_index=True, width="stretch",
    )

    st.markdown("**Ba nhóm nguy cơ và tần suất thật trên tập kiểm thử**")
    bands = pd.DataFrame(meta["bands"])
    st.dataframe(
        pd.DataFrame(
            {
                "Nhóm": bands["band"].map(BAND_LABELS),
                "Tỉ lệ người": bands["share_of_people"].map(lambda v: pct(v, 0)),
                "Số ca đột quỵ": bands["strokes"].astype(str) + "/" + bands["n"].astype(str),
                "Tần suất đột quỵ thật": bands["observed_rate"].map(pct),
            }
        ),
        hide_index=True, width="stretch",
    )

    st.markdown("**Giới hạn cần biết**")
    st.markdown(
        "- Dữ liệu công khai, không rõ nơi và cách thu thập; chưa được thẩm định lâm sàng và không đại "
        "diện cho người Việt Nam.\n"
        f"- Chỉ có {meta['test_strokes']} ca đột quỵ trong tập kiểm thử nên các thước đo dao động lớn.\n"
        "- Mô hình chủ yếu dựa vào tuổi; mười thông tin đầu vào không đủ để dự đoán chính xác cho từng "
        "cá nhân.\n"
        "- Tình trạng hôn nhân, công việc, nơi cư trú là biến gián tiếp phản ánh tuổi và hoàn cảnh, không "
        "phải nguyên nhân y khoa."
    )
    figures = [("07_model_comparison.png", "So sánh mô hình"), ("13_shap_importance.png", "Tầm quan trọng SHAP"),
               ("10_calibration.png", "Hiệu chuẩn xác suất")]
    available = [(config.FIGURES_DIR / name, caption) for name, caption in figures
                 if (config.FIGURES_DIR / name).exists()]
    if available:
        with st.expander("Biểu đồ đánh giá chi tiết"):
            for path, caption in available:
                st.image(str(path), caption=caption)
    st.caption("Tài liệu đầy đủ: reports/model_card.md, reports/imbalance_report.md, "
               "reports/explanation_report.md và thư mục docs/.")
