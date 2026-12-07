"""Các phần của trang, theo đúng trình tự người dùng đi qua.

    top_bar                 tên ứng dụng, công tắc "Một hồ sơ / Nhiều hồ sơ", lời nhắc an toàn
    Bước 1  profile_form        nhập hồ sơ (vùng chính, chia bốn nhóm câu hỏi)
            result_view         dòng tóm tắt hồ sơ + năm thẻ bước
    Bước 2  result_section      con số và ý nghĩa của nó
    Bước 3  explanation_section vì sao mô hình đưa ra con số đó
    Bước 4  what_if_section     thử thay đổi các yếu tố
    Bước 5  chat_section        hỏi trợ lý AI
            about_section       mô hình, dữ liệu và giới hạn

Ngoài luồng cho một hồ sơ còn có chế độ "Nhiều hồ sơ" (batch_section): tải một tệp CSV/Excel và
nhận bảng kết quả cho cả loạt.
"""

from __future__ import annotations

import logging
import math
from typing import Any

import pandas as pd
import streamlit as st

from .. import agent, batch, config, guidelines, report
from ..explanation_engine import METHOD_LABELS, Explanation, plain_language
from ..formatting import pct, signed_pp, vi_number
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
from . import charts, components, content

_IN = "in_"  # tiền tố khoá session_state của các ô nhập liệu

logger = logging.getLogger(__name__)

MODE_SINGLE, MODE_BATCH = "Một hồ sơ", "Nhiều hồ sơ"
VIEW_FORM, VIEW_RESULT = "form", "result"

# Đường huyết nhập được bằng mg/dL (đơn vị của mô hình) hoặc mmol/L (đơn vị trên phiếu xét nghiệm ở Việt Nam).
GLUCOSE_MG, GLUCOSE_MMOL = "mg/dL", "mmol/L"
MG_PER_MMOL = 18.0                       # 1 mmol/L glucose ≈ 18 mg/dL
_MMOL_RANGE = (2.3, 22.2)                # tương ứng 41-400 mg/dL, nằm trong khoảng mô hình chấp nhận
# BMI: nhập thẳng, tính từ chiều cao và cân nặng, hoặc để mô hình dùng giá trị trung vị.
BMI_DIRECT, BMI_BODY, BMI_UNKNOWN = "Nhập số", "Chiều cao, cân nặng", "Không biết"
STEPS = ("Kết quả", "Vì sao?", "Thử thay đổi", "Hỏi trợ lý AI", "Về mô hình")
_STEP_KEY = "step"   # khoá của st.tabs: cho phép nút "Tiếp theo" chuyển thẻ
_NEXT_LABELS = {
    1: "Tiếp theo: vì sao lại là con số này?",
    2: "Tiếp theo: thử thay đổi một vài yếu tố",
    3: "Tiếp theo: hỏi trợ lý AI",
}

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


# --- Trạng thái ------------------------------------------------------------------
def _init_state() -> None:
    state = st.session_state
    state.setdefault("profile", None)
    state.setdefault("profile_version", 0)
    state.setdefault("view", VIEW_FORM)
    state.setdefault("mode", MODE_SINGLE)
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
    state.setdefault(_IN + "glucose_unit", GLUCOSE_MG)
    state.setdefault(_IN + "glucose_mmol", _to_mmol(state[_IN + "avg_glucose_level"]))
    state.setdefault(_IN + "bmi_mode", BMI_DIRECT)
    state.setdefault(_IN + "height", 165.0)
    state.setdefault(_IN + "weight", 65.0)


def keep_form_values() -> None:
    """Giữ giá trị đang nhập khi ô nhập không được vẽ (Streamlit xoá trạng thái của ô không hiện ra).

    Gọi ở mọi màn hình, kể cả biểu mẫu: ở đó mỗi lúc chỉ một trong hai ô đường huyết (mg/dL, mmol/L) và
    một trong hai cách nhập BMI được vẽ.
    """
    for key in [key for key in st.session_state if key.startswith(_IN)]:
        st.session_state[key] = st.session_state[key]


def _to_mmol(mg_per_dl: float) -> float:
    return min(max(round(mg_per_dl / MG_PER_MMOL, 1), _MMOL_RANGE[0]), _MMOL_RANGE[1])


def _to_mg(mmol: float) -> float:
    lowest, highest = FEATURES["avg_glucose_level"].minimum, FEATURES["avg_glucose_level"].maximum
    return min(max(round(mmol * MG_PER_MMOL, 1), lowest), highest)


def _body_bmi() -> float:
    """BMI tính từ chiều cao (cm) và cân nặng (kg) đang nhập."""
    state = st.session_state
    return state[_IN + "weight"] / (state[_IN + "height"] / 100) ** 2


def _bmi_in_range(value: float) -> bool:
    return FEATURES["bmi"].minimum <= value <= FEATURES["bmi"].maximum


def _switch_glucose_unit() -> None:
    """Đổi đơn vị: quy đổi giá trị đang nhập sang ô của đơn vị mới để con số không bị mất."""
    state = st.session_state
    if state[_IN + "glucose_unit"] == GLUCOSE_MMOL:
        state[_IN + "glucose_mmol"] = _to_mmol(state[_IN + "avg_glucose_level"])
    else:
        state[_IN + "avg_glucose_level"] = float(round(_to_mg(state[_IN + "glucose_mmol"])))


def _fill_form(profile: dict[str, Any]) -> None:
    """Điền một hồ sơ vào các ô nhập liệu."""
    state = st.session_state
    for key, value in profile.items():
        feature = FEATURES[key]
        if key in BINARY_FEATURES:
            state[_IN + key] = bool(value)
        elif key == "age":
            state[_IN + key] = int(value)
        elif key == "bmi":
            if value is None or (isinstance(value, float) and math.isnan(value)):
                state[_IN + "bmi_mode"] = BMI_UNKNOWN
                continue
            state[_IN + key] = float(value)
            # Hồ sơ nhập bằng chiều cao và cân nặng vẫn mở lại đúng hai ô đó; còn lại là ô nhập số BMI.
            same_body = (state.get(_IN + "bmi_mode") == BMI_BODY
                         and round(_body_bmi(), 1) == round(float(value), 1))
            state[_IN + "bmi_mode"] = BMI_BODY if same_body else BMI_DIRECT
        elif feature.kind == "numeric":
            state[_IN + key] = float(value)
            if key == "avg_glucose_level":
                state[_IN + "glucose_mmol"] = _to_mmol(float(value))
        else:
            state[_IN + key] = value


def _set_profile(profile: dict[str, Any]) -> None:
    """Ghi hồ sơ mới, mở màn hình kết quả ở thẻ đầu tiên (chỉ gọi trong callback)."""
    state = st.session_state
    state["profile"] = validate_profile(profile)
    state["profile_version"] += 1
    state["view"] = VIEW_RESULT
    state[_STEP_KEY] = STEPS[0]


def _load_sample(name: str) -> None:
    """Điền hồ sơ mẫu vào biểu mẫu và hiển thị ngay kết quả (dùng làm callback của nút)."""
    _fill_form(SAMPLE_PROFILES[name])
    _set_profile(SAMPLE_PROFILES[name])


def _form_issues() -> list[str]:
    """Mâu thuẫn giữa các ô đang nhập (ví dụ người lớn chọn công việc "Trẻ em"), kiểm tra ngay khi nhập."""
    state = st.session_state
    return consistency_issues({"age": state[_IN + "age"], "work_type": state[_IN + "work_type"]})


def _submit_profile() -> None:
    """Callback của nút gửi: quy đổi đơn vị, kiểm tra hồ sơ; lỗi được giữ lại để hiện cạnh nút."""
    state = st.session_state
    if state[_IN + "glucose_unit"] == GLUCOSE_MMOL:
        state[_IN + "avg_glucose_level"] = _to_mg(state[_IN + "glucose_mmol"])
    if state[_IN + "bmi_mode"] == BMI_BODY:
        bmi = _body_bmi()
        if not _bmi_in_range(bmi):
            state["form_error"] = ("Chiều cao và cân nặng cho BMI nằm ngoài khoảng 10-70 kg/m². "
                                   "Hãy kiểm tra lại hai con số này.")
            return
        state[_IN + "bmi"] = round(bmi, 1)
    if _form_issues():   # lỗi đã hiện ngay dưới ô nhập; không tính kết quả
        return
    profile = {name: state[_IN + name] for name in FEATURES}
    profile["hypertension"] = int(profile["hypertension"])
    profile["heart_disease"] = int(profile["heart_disease"])
    if state[_IN + "bmi_mode"] == BMI_UNKNOWN:
        profile["bmi"] = None
    try:
        _set_profile(profile)
    except ProfileError as error:
        state["form_error"] = str(error)


def _edit_profile() -> None:
    st.session_state["view"] = VIEW_FORM


def _back_to_result() -> None:
    """Huỷ các thay đổi chưa gửi: biểu mẫu trở về đúng hồ sơ đang xem."""
    _fill_form(st.session_state["profile"])
    st.session_state["view"] = VIEW_RESULT


def _go_to_step(label: str) -> None:
    st.session_state[_STEP_KEY] = label


def _choice(name: str, widget, **kwargs) -> None:
    feature = FEATURES[name]
    widget(feature.label, options=feature.values, format_func=lambda v: feature.options[v],
           key=_IN + name, help=feature.help, **kwargs)


# --- Thanh trên cùng --------------------------------------------------------------
def top_bar() -> str:
    """Tên ứng dụng và công tắc chế độ; ngay dưới là lời nhắc an toàn. Trả về chế độ đang chọn."""
    _init_state()
    with st.container(key="topbar", horizontal=True, vertical_alignment="center",
                      horizontal_alignment="distribute"):
        components.brand()
        mode = st.segmented_control(
            "Chế độ làm việc", [MODE_SINGLE, MODE_BATCH], key="mode", required=True,
            label_visibility="collapsed",
            format_func=lambda m: f":material/person: {m}" if m == MODE_SINGLE else f":material/table_view: {m}",
        )
    components.safety_strip()
    return mode


# --- Bước 1: nhập hồ sơ ------------------------------------------------------------
def profile_form(engine: PredictionEngine) -> None:
    """Màn hình nhập hồ sơ: bốn nhóm câu hỏi trong một khối, lối tắt bằng hồ sơ mẫu."""
    state = st.session_state
    if state["profile"] is not None:
        st.button("Quay lại kết quả", key="back_to_result", icon=":material/arrow_back:", type="tertiary",
                  on_click=_back_to_result, help="Bỏ qua các thay đổi chưa gửi.")
        st.title("Sửa hồ sơ")
        st.markdown("Đổi những thông tin cần thiết rồi bấm **Xem kết quả**. Kết quả, lời giải thích và cuộc trò "
                    "chuyện với trợ lý sẽ được làm mới theo hồ sơ mới.")
    else:
        st.title("Ước tính nguy cơ đột quỵ")
        components.overview(content.single_overview(engine.metadata), content.source_note())

    st.markdown("**Chưa có số liệu trong tay?** Xem ngay kết quả của một hồ sơ mẫu:")
    with st.container(horizontal=True, gap="small", key="samples"):
        for name in SAMPLE_PROFILES:
            st.button(name, key=f"sample_main_{name}", on_click=_load_sample, args=(name,),
                      icon=":material/person:")

    # Không dùng st.form: đổi đơn vị đường huyết, tính BMI và báo mâu thuẫn cần hiện ngay khi nhập.
    # Kết quả vẫn chỉ được tính khi bấm "Xem kết quả" nên con số không nhảy theo từng lần gõ.
    keep_form_values()
    issues = _form_issues()
    with st.container(key="profile_card"):
        left, right = st.columns(2, gap="large")
        with left:
            components.group_title("Về bạn")
            st.number_input("Tuổi", min_value=1, max_value=100, step=1, key=_IN + "age",
                            help=FEATURES["age"].help)
            _choice("gender", st.segmented_control, required=True)
            st.space("small")
            components.group_title("Bệnh nền", "Chỉ bật khi đã được bác sĩ chẩn đoán.")
            st.toggle("Tăng huyết áp", key=_IN + "hypertension", help=FEATURES["hypertension"].help)
            st.toggle("Bệnh tim", key=_IN + "heart_disease", help=FEATURES["heart_disease"].help)
        with right:
            components.group_title("Chỉ số sức khỏe", "Lấy từ lần khám hoặc xét nghiệm gần nhất.")
            _glucose_input()
            _bmi_input()
        st.space("small")
        components.group_title("Lối sống và hoàn cảnh")
        first, second = st.columns(2, gap="large")
        with first:
            _choice("smoking_status", st.selectbox)
            _choice("work_type", st.selectbox)
        with second:
            _choice("ever_married", st.segmented_control, required=True)
            _choice("Residence_type", st.segmented_control, required=True)
        if issues:
            st.error(f"{' '.join(issues)} Hãy chọn lại.", icon=":material/error:")

        error = state.pop("form_error", None)
        if error:
            st.error(error, icon=":material/error:")
        # Thanh nút dính ở đáy màn hình: nút gửi luôn trong tầm mắt, kể cả khi biểu mẫu dài hơn màn hình.
        with st.container(key="actionbar", horizontal=True, vertical_alignment="center",
                          horizontal_alignment="distribute", gap="small"):
            st.caption(":material/error: Sửa thông tin được báo đỏ ở trên rồi bấm lại." if issues
                       else "Kết quả hiện ngay sau khi bấm. Bạn có thể sửa hồ sơ bất cứ lúc nào.")
            st.button("Xem kết quả", type="primary", icon=":material/arrow_forward:", icon_position="right",
                      on_click=_submit_profile, key="submit_profile")


def _glucose_input() -> None:
    """Ô đường huyết kèm công tắc đơn vị; đổi đơn vị thì con số được quy đổi theo."""
    feature = FEATURES["avg_glucose_level"]
    with st.container(key="glucose_row", horizontal=True, vertical_alignment="bottom", gap="small"):
        if st.session_state[_IN + "glucose_unit"] == GLUCOSE_MMOL:
            st.number_input("Đường huyết trung bình", min_value=_MMOL_RANGE[0], max_value=_MMOL_RANGE[1],
                            step=0.1, format="%.1f", key=_IN + "glucose_mmol",
                            help=f"{feature.help} Quy đổi: 1 mmol/L ≈ 18 mg/dL.")
        else:
            st.number_input("Đường huyết trung bình", min_value=float(feature.minimum),
                            max_value=float(feature.maximum), step=1.0, format="%.0f",
                            key=_IN + "avg_glucose_level", help=f"{feature.help} Quy đổi: 1 mmol/L ≈ 18 mg/dL.")
        st.segmented_control("Đơn vị đường huyết", [GLUCOSE_MG, GLUCOSE_MMOL], key=_IN + "glucose_unit",
                             required=True, label_visibility="collapsed", on_change=_switch_glucose_unit)


def _bmi_input() -> None:
    """BMI: nhập số, tính từ chiều cao và cân nặng, hoặc báo là không biết."""
    feature = FEATURES["bmi"]
    mode = st.segmented_control("BMI (kg/m²)", [BMI_DIRECT, BMI_BODY, BMI_UNKNOWN], key=_IN + "bmi_mode",
                                required=True, help=feature.help)
    if mode == BMI_DIRECT:
        st.number_input("BMI (kg/m²)", min_value=float(feature.minimum), max_value=float(feature.maximum),
                        step=0.1, format="%.1f", key=_IN + "bmi", label_visibility="collapsed")
    elif mode == BMI_BODY:
        with st.container(horizontal=True, gap="small"):
            st.number_input("Chiều cao (cm)", min_value=50.0, max_value=230.0, step=1.0, format="%.0f",
                            key=_IN + "height")
            st.number_input("Cân nặng (kg)", min_value=10.0, max_value=250.0, step=0.5, format="%.1f",
                            key=_IN + "weight")
        bmi = _body_bmi()
        if _bmi_in_range(bmi):
            st.caption(f"BMI tính được: **{vi_number(bmi, 1)} kg/m²**")
        else:
            st.caption(f":material/error: BMI tính được {vi_number(bmi, 1)} kg/m², nằm ngoài khoảng 10-70. "
                       "Hãy kiểm tra lại chiều cao và cân nặng.")
    else:
        st.caption("Không sao: mô hình sẽ dùng giá trị BMI trung vị của dữ liệu huấn luyện.")


# --- Màn hình kết quả ---------------------------------------------------------------
def missing_model() -> None:
    st.title("Chưa có mô hình")
    st.error("Chưa tìm thấy mô hình đã huấn luyện.", icon=":material/error:")
    st.markdown("Hãy chạy pipeline một lần (khoảng 4 phút), sau đó tải lại trang:")
    st.code(".\\run pipeline", language="powershell")


def result_view(engine: PredictionEngine, profile: dict[str, Any], assessment: RiskAssessment,
                explanation: Explanation) -> None:
    """Dòng tóm tắt hồ sơ (kèm nút sửa và tải báo cáo) và năm thẻ bước."""
    with st.container(key="profilebar", horizontal=True, vertical_alignment="center",
                      horizontal_alignment="distribute", gap="medium"):
        components.profile_summary(profile)
        with st.container(horizontal=True, width="content", gap="small"):
            st.button("Sửa hồ sơ", key="edit_profile", icon=":material/edit:", on_click=_edit_profile)
            report_download(engine, profile, assessment, explanation)

    result, why, what_if, chat, about = st.tabs(list(STEPS), key=_STEP_KEY, on_change="rerun")
    with result:
        result_section(engine, profile, assessment)
        _next_button(1)
    with why:
        explanation_section(engine, profile, explanation)
        _next_button(2)
    with what_if:
        what_if_section(engine, profile)
        _next_button(3)
    with chat:
        chat_section(engine, profile, assessment, explanation)
    with about:
        about_section(engine)


def _next_button(index: int) -> None:
    st.space("small")
    st.button(_NEXT_LABELS[index], key=f"next_{index}", icon=":material/arrow_forward:", icon_position="right",
              on_click=_go_to_step, args=(STEPS[index],))


# --- Bước 2: kết quả ---------------------------------------------------------
def result_section(engine: PredictionEngine, profile: dict[str, Any], assessment: RiskAssessment) -> None:
    components.result_panel(assessment, engine.thresholds)
    components.care_card(assessment.band)
    if assessment.out_of_range:
        labels = ", ".join(FEATURES[name].label.lower() for name in assessment.out_of_range)
        st.warning(f"Giá trị {labels} nằm ngoài khoảng mô hình đã gặp khi huấn luyện; kết quả kém tin cậy hơn.",
                   icon=":material/warning:")
    st.markdown("### Để so sánh")
    components.context_list(assessment)
    with st.expander("Xem đầy đủ hồ sơ đã nhập", icon=":material/list_alt:"):
        described = describe_profile(profile)
        st.dataframe(pd.DataFrame({"Thông tin": described.keys(), "Giá trị": described.values()}),
                     hide_index=True, width="stretch")


def report_download(engine: PredictionEngine, profile: dict[str, Any], assessment: RiskAssessment,
                    explanation: Explanation) -> None:
    """Nút tải báo cáo của hồ sơ đang xem: một tệp HTML tự chứa, in ra PDF được.

    Báo cáo chỉ được dựng khi người dùng bấm nút (``data`` là hàm), không phải ở mỗi lượt vẽ trang.
    """
    built = report.build_report(engine, profile, assessment=assessment, explanation=explanation)
    st.download_button(
        "Tải báo cáo", data=built.to_html, file_name=f"{built.filename_stem}.html",
        mime="text/html", icon=":material/download:", on_click="ignore",
        key=f"report_html_{st.session_state['profile_version']}",
        help="Tệp HTML gồm kết quả, hồ sơ đã nhập, tác động của từng yếu tố và điều nên trao đổi với bác sĩ. "
             "Mở bằng trình duyệt; muốn có PDF thì chọn In → Lưu thành PDF.",
    )


# --- Chế độ nhiều hồ sơ --------------------------------------------------------
@st.cache_data(show_spinner="Đang chấm điểm các hồ sơ...", max_entries=4)
def _score_file(_engine: PredictionEngine, data: bytes, name: str, explain: bool,
                model_stamp: str) -> tuple[batch.BatchResult, bytes, bytes]:
    """Kết quả chấm điểm cùng hai tệp tải về; ``model_stamp`` làm mới bộ nhớ đệm khi đổi mô hình."""
    result = batch.score_frame(_engine, batch.read_table(data, name), explain=explain)
    return result, batch.to_excel_bytes(result, _engine), batch.to_csv_bytes(result)


def _use_demo() -> None:
    st.session_state["batch_demo_on"] = True


def batch_section(engine: PredictionEngine) -> None:
    st.title("Chấm điểm nhiều hồ sơ cùng lúc")
    components.overview(content.batch_overview(engine.metadata),
                        "Tệp được xử lý ngay trên máy đang chạy ứng dụng và <strong>không</strong> được gửi cho "
                        "trợ lý AI hay bất kỳ dịch vụ nào.")
    st.session_state.setdefault("batch_demo_on", False)
    left, right = st.columns([3, 2], gap="large")
    with left:
        uploaded = st.file_uploader("Tệp hồ sơ (.csv hoặc .xlsx)", type=["csv", "xlsx"], key="batch_file",
                                    help=f"Tối đa {vi_number(batch.MAX_ROWS, 0)} dòng mỗi lần.")
        explain = st.checkbox("Kèm các yếu tố ảnh hưởng chính của từng hồ sơ", value=True, key="batch_explain",
                              help="Tính bằng SHAP, mất thêm khoảng 2 giây cho mỗi 1.000 hồ sơ.")
    with right:
        with st.container(border=True):
            st.markdown("**Chưa có tệp?** Tải tệp mẫu về điền, hoặc xem thử ngay với dữ liệu có sẵn.")
            st.download_button("Tải tệp mẫu (CSV)", data=batch.template_csv_bytes(), file_name="ho_so_mau.csv",
                               mime="text/csv", icon=":material/download:", on_click="ignore",
                               key="batch_template", width="stretch")
            st.button("Xem thử với 50 hồ sơ có sẵn", key="batch_demo", on_click=_use_demo, width="stretch")
    with st.expander("Tệp cần những cột nào?"):
        st.markdown("Tên cột không phân biệt hoa/thường và nhận cả nhãn tiếng Việt (ví dụ *Tuổi*, *Giới tính*). "
                    "Các cột khác trong tệp (mã hồ sơ, họ tên...) được giữ nguyên trong kết quả.")
        st.dataframe(batch.column_guide(), hide_index=True, width="stretch")

    if uploaded is not None:
        data, name = uploaded.getvalue(), uploaded.name
    elif st.session_state["batch_demo_on"]:
        data, name = batch.demo_frame(engine).to_csv(index=False).encode("utf-8-sig"), "50_ho_so_co_san.csv"
    else:   # chưa có tệp: cho doanh nghiệp thấy quy trình dùng và hiệu quả kỳ vọng
        components.steps(content.BUSINESS_STEPS, "Quy trình gợi ý cho doanh nghiệp, phòng khám")
        effect = content.business_effect(engine.metadata)
        if effect:
            st.html(f'<p class="sa-effect">{effect}</p>')
        return
    stamp = f"{engine.metadata.get('model_key', '')}|{engine.metadata.get('trained_on', '')}"
    try:
        result, excel_bytes, csv_bytes = _score_file(engine, data, name, explain, stamp)
    except batch.BatchError as error:
        st.error(str(error), icon=":material/error:")
        return

    st.markdown(f"## Kết quả · {name}")
    counts = result.band_counts
    tiles = st.columns(4)
    tiles[0].metric("Hồ sơ đã chấm", f"{vi_number(result.n_scored, 0)}/{vi_number(result.n_total, 0)}", border=True)
    for tile, band in zip(tiles[1:], (BAND_HIGH, BAND_MODERATE, BAND_LOW)):
        tile.metric(f"Nhóm {BAND_LABELS[band]}", vi_number(counts[band], 0), border=True)
    if result.n_scored:
        at = engine.metadata.get("test_at_screening")
        facts = content.screening_facts(engine.metadata)
        context = (f" Trên tập kiểm thử, ngưỡng này phát hiện {at['tp']}/{at['tp'] + at['fn']} ca đột quỵ nhưng "
                   f"chỉ khoảng {pct(at['precision'], 0)} số người được gắn cờ thật sự bị đột quỵ (khoảng tin cậy "
                   f"95%: {content.ci_text(facts.precision_ci)}) - hãy dùng danh sách để sắp xếp ưu tiên tầm soát, "
                   "không để kết luận về từng người." if at and facts else "")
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
    st.markdown("## Vì sao mô hình đưa ra con số này?")
    for line in plain_language(explanation):
        st.markdown(line)
    st.plotly_chart(charts.contribution_chart(explanation), width="stretch", config=charts.CONFIG)
    st.caption("Thanh đỏ: yếu tố đẩy nguy cơ lên. Thanh xanh: yếu tố kéo nguy cơ xuống. Đơn vị là điểm "
               "phần trăm so với mức trung bình của nhóm tham chiếu.")
    with st.expander("Xem số liệu dạng bảng"):
        st.dataframe(explanation.to_frame(), hide_index=True, width="stretch")

    st.markdown("## Điều này có hợp lý về mặt y khoa không?")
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
        st.markdown("## Điều bạn có thể trao đổi với bác sĩ")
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
def _wi_key(name: str) -> str:
    """Khoá của một điều khiển mô phỏng; gắn với phiên bản hồ sơ nên hồ sơ mới bắt đầu từ đầu."""
    return f"wi_{name}_{st.session_state['profile_version']}"


def _wi_baseline(profile: dict[str, Any]) -> dict[str, Any]:
    """Giá trị ban đầu của các điều khiển mô phỏng = hồ sơ đang xem (chưa thay đổi gì)."""
    base = {"glucose": int(round(profile["avg_glucose_level"])), "smoking": profile["smoking_status"], "years": 0}
    if not (isinstance(profile["bmi"], float) and math.isnan(profile["bmi"])):
        base["bmi"] = round(float(profile["bmi"]), 1)
    return base


def _wi_apply(values: dict[str, Any]) -> None:
    """Callback của nút kịch bản nhanh: đặt các điều khiển về đúng các giá trị của kịch bản."""
    for name, value in values.items():
        st.session_state[_wi_key(name)] = value


def _wi_presets(profile: dict[str, Any], base: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Các kịch bản nhanh hợp với hồ sơ. Mỗi kịch bản đặt lại mọi điều khiển rồi mới đổi phần của nó,
    nên bấm lần lượt từng nút là so được tác động riêng của từng thay đổi."""
    lifestyle: dict[str, Any] = {}
    presets: list[tuple[str, dict[str, Any]]] = []
    if profile["smoking_status"] == "smokes":
        presets.append(("Bỏ thuốc lá", {"smoking": "formerly smoked"}))
    if base["glucose"] > 110:
        presets.append(("Đường huyết về 100 mg/dL", {"glucose": 100}))
    if base.get("bmi", 0) >= 25:
        presets.append(("BMI về 24,9", {"bmi": 24.9}))
    for _, values in presets:
        lifestyle.update(values)
    if len(presets) > 1:
        presets.append(("Cả " + ("hai" if len(presets) == 2 else "ba") + " thay đổi trên", lifestyle))
    presets.append(("10 năm sau", {"years": 10}))
    return [(label, {**base, **values}) for label, values in presets]


def what_if_section(engine: PredictionEngine, profile: dict[str, Any]) -> None:
    state = st.session_state
    st.markdown("## Nếu thay đổi một vài yếu tố thì sao?")
    st.caption(":material/info: Đây là **mô phỏng trên mô hình**: nó cho biết mô hình ước tính gì cho một người "
               "có hồ sơ khác đi, không chứng minh rằng thay đổi lối sống sẽ làm nguy cơ của bạn giảm đúng bấy "
               "nhiêu (tương quan không phải nhân quả).")

    base = _wi_baseline(profile)
    for name, value in base.items():
        state.setdefault(_wi_key(name), value)
    with st.container(key="wi_presets", horizontal=True, gap="small", vertical_alignment="center"):
        st.html('<span class="sa-presets-label">Thử nhanh:</span>', width="content")
        for label, values in _wi_presets(profile, base):
            st.button(label, key=f"{_wi_key('preset')}_{label}", on_click=_wi_apply, args=(values,))

    # Trên điện thoại hai cột xếp chồng; CSS đưa cột kết quả lên trước để bấm "Thử nhanh" là thấy ngay con số.
    controls, output = st.container(key="wi_body").columns([2, 3], gap="large")
    changes: dict[str, Any] = {}
    with controls.container(border=True):
        glucose = st.slider("Đường huyết trung bình (mg/dL)", 40, 400, key=_wi_key("glucose"))
        if glucose != base["glucose"]:
            changes["avg_glucose_level"] = float(glucose)

        if "bmi" in base:
            bmi = st.slider("BMI (kg/m²)", 10.0, 70.0, step=0.1, format="%.1f", key=_wi_key("bmi"))
            if bmi != base["bmi"]:
                changes["bmi"] = bmi
        else:
            st.caption("BMI chưa được nhập nên không mô phỏng được yếu tố này.")

        smoking = FEATURES["smoking_status"]
        choice = st.selectbox("Hút thuốc", smoking.values, format_func=lambda v: smoking.options[v],
                              key=_wi_key("smoking"))
        if choice != profile["smoking_status"]:
            changes["smoking_status"] = choice

        years = st.slider("Số năm trôi qua (tuổi tăng thêm)", 0, 20, key=_wi_key("years"),
                          help="Giữ nguyên mọi chỉ số khác, chỉ tăng tuổi.")
        if years:
            changes["age"] = min(profile["age"] + years, FEATURES["age"].maximum)
        if changes:
            st.button("Đặt lại như hồ sơ", key=_wi_key("reset"), icon=":material/restart_alt:", type="tertiary",
                      on_click=_wi_apply, args=(base,))

    with output:
        if not changes:
            st.markdown("**Chưa có kịch bản nào.** Bấm một nút *Thử nhanh* ở trên hoặc kéo một thanh trượt; con "
                        "số mới hiện ngay tại đây, đặt cạnh con số hiện tại.")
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

    st.markdown("## Hỏi trợ lý AI về kết quả của bạn")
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
    st.markdown("## Mô hình đứng sau con số")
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
    facts = content.screening_facts(meta)
    columns[2].metric("Độ nhạy (recall)", pct(at["recall"], 0), border=True,
                      help=f"Tại ngưỡng sàng lọc {pct(at['threshold'])}: phát hiện {at['tp']} trên "
                           f"{at['tp'] + at['fn']} ca đột quỵ. Khoảng tin cậy 95% (Wilson): "
                           f"{content.ci_text(facts.recall_ci)}.")
    columns[3].metric("Precision", pct(at["precision"], 0), border=True,
                      help="Trong số người bị gắn cờ, tỉ lệ thực sự bị đột quỵ. Thấp là bình thường với "
                           "bệnh hiếm: công cụ dùng để sàng lọc, không để chẩn đoán. Khoảng tin cậy 95% "
                           f"(Wilson): {content.ci_text(facts.precision_ci)}.")

    st.markdown("### So sánh các mô hình đã thử")
    st.caption("Kiểm định chéo trên tập huấn luyện; hai cột cuối đo trên tập kiểm thử.")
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

    st.markdown("### Ba nhóm nguy cơ và tần suất thật trên tập kiểm thử")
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

    st.markdown("### Giới hạn cần biết")
    st.markdown(
        "- Dữ liệu công khai, không rõ nơi và cách thu thập; chưa được thẩm định lâm sàng và không đại "
        "diện cho người Việt Nam.\n"
        f"- Chỉ có {meta['test_strokes']} ca đột quỵ trong tập kiểm thử nên các thước đo dao động lớn.\n"
        "- Mô hình chủ yếu dựa vào tuổi; mười thông tin đầu vào không đủ để dự đoán chính xác cho từng "
        "cá nhân.\n"
        "- Tình trạng hôn nhân, công việc, nơi cư trú là biến gián tiếp phản ánh tuổi và hoàn cảnh, không "
        "phải nguyên nhân y khoa.\n"
        f"- {report.TIME_FRAME_NOTE}"
    )
    figures = [("07_model_comparison.png", "So sánh mô hình"), ("13_shap_importance.png", "Tầm quan trọng SHAP"),
               ("10_calibration.png", "Hiệu chuẩn xác suất")]
    available = [(config.FIGURES_DIR / name, title) for name, title in figures
                 if (config.FIGURES_DIR / name).exists()]
    if available:
        with st.expander("Biểu đồ đánh giá chi tiết"):
            for path, title in available:
                st.markdown(f"**{title}**")
                st.image(str(path))
    st.markdown("### Nguồn")
    components.sources(content.SOURCES)
    st.caption("Tài liệu đầy đủ: reports/model_card.md (thẻ mô hình theo TRIPOD+AI), reports/imbalance_report.md, "
               "reports/explanation_report.md và docs/04_tai_lieu_tham_khao.md (31 nguồn có chú giải).")
