"""Các khối HTML nhỏ, thuần hiển thị (không chứa logic nghiệp vụ)."""

from __future__ import annotations

import math
from html import escape
from typing import Any

import streamlit as st

from .. import viz
from ..report import TIME_FRAME_NOTE
from ..formatting import in_100, pct, relative_to_average, share_below, vi_number
from ..prediction_engine import (
    BAND_GUIDANCE,
    BAND_HIGH,
    BAND_LABELS,
    BAND_LOW,
    BAND_MODERATE,
    BAND_ORDER,
    RiskAssessment,
)
from ..schema import FEATURES, format_value
from . import theme


def brand() -> None:
    """Tên ứng dụng ở thanh trên cùng (không phải tiêu đề trang: mỗi màn hình có h1 riêng)."""
    st.html(
        f'<div class="sa-brand">{theme.mark(34)}<div><strong>Stroke Risk Explainer</strong>'
        "<span>Ước tính và giải thích nguy cơ đột quỵ</span></div></div>",
        width="content",
    )


def safety_strip() -> None:
    """Lời nhắc cố định: giới hạn của công cụ và dấu hiệu cần gọi cấp cứu (hiện ở mọi màn hình).

    Trên điện thoại hiện bản rút gọn cùng nội dung, để phần đầu trang không đẩy biểu mẫu xuống quá xa.
    """
    st.html(
        f'<div class="sa-safety" role="note">{theme.icon(BAND_MODERATE, viz.STATUS["warning"], 18)}'
        '<p class="sa-long"><strong>Công cụ tham khảo, không phải chẩn đoán y khoa.</strong> Nếu bạn hoặc người '
        "bên cạnh đột ngột <strong>méo miệng, yếu tay chân một bên hoặc nói khó</strong>, hãy gọi cấp cứu "
        "<strong>115</strong> ngay.</p>"
        '<p class="sa-short"><strong>Không phải chẩn đoán y khoa.</strong> Đột ngột méo miệng, yếu tay chân một '
        "bên hoặc nói khó: gọi <strong>115</strong> ngay.</p>"
        "</div>"
    )


def overview(items: list[tuple[str, str]], note: str = "") -> None:
    """Ba ô Đầu vào → Đầu ra → Dùng để, nối bằng mũi tên (trên điện thoại xếp dọc).

    Nội dung ô là HTML do ứng dụng tự viết (``ui/content.py``), không chứa dữ liệu người dùng nhập.
    """
    arrow = f'<div class="sa-flow-arrow" aria-hidden="true">{theme.icon("arrow", theme.INK_MUTED, 18)}</div>'
    cells = arrow.join(f'<div class="sa-flow-item"><h2>{escape(title)}</h2><p>{body}</p></div>'
                       for title, body in items)
    note_html = f'<p class="sa-flow-note">{note}</p>' if note else ""
    st.html(f'<section class="sa-flow" aria-label="Công cụ này làm gì">{cells}</section>{note_html}')


def steps(items: list[tuple[str, str]], title: str) -> None:
    """Quy trình đánh số, mỗi bước một tiêu đề ngắn và một câu (HTML do ứng dụng tự viết)."""
    rows = "".join(f"<li><strong>{escape(name)}</strong><span>{escape(text)}</span></li>" for name, text in items)
    st.html(f'<h2 class="sa-steps-title">{escape(title)}</h2><ol class="sa-steps">{rows}</ol>')


def sources(groups: list[tuple[str, list[tuple[str, str, str]]]]) -> None:
    """Danh sách nguồn theo nhóm, mỗi nguồn có đường dẫn và một dòng nói nó được dùng vào việc gì."""
    html = "".join(
        f"<h4>{escape(group)}</h4><ul>"
        + "".join(f'<li><a href="{escape(url)}" target="_blank" rel="noopener">{escape(name)}</a>'
                  f"<span>{escape(use)}</span></li>" for name, url, use in items)
        + "</ul>"
        for group, items in groups
    )
    st.html(f'<div class="sa-sources">{html}</div>')


def group_title(title: str, note: str = "") -> None:
    """Tiêu đề một nhóm câu hỏi trong biểu mẫu."""
    note_html = f'<p class="sa-group-note">{escape(note)}</p>' if note else ""
    st.html(f'<h3 class="sa-group-title">{escape(title)}</h3>{note_html}')


def _is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))


def profile_line(profile: dict[str, Any]) -> tuple[str, str]:
    """(tiêu đề ngắn, dòng tóm tắt) của hồ sơ, ví dụ ('Nam, 58 tuổi', 'Tăng huyết áp · Đang hút ...')."""
    title = f"{format_value('gender', profile['gender'])}, {format_value('age', profile['age'])}"
    conditions = [FEATURES[name].label for name in ("hypertension", "heart_disease") if profile[name]]
    parts = [" và ".join(conditions) if conditions else "Không tăng huyết áp, không bệnh tim"]
    parts.append(f"đường huyết {vi_number(float(profile['avg_glucose_level']), 0)} mg/dL")
    parts.append("BMI không rõ" if _is_missing(profile["bmi"])
                 else f"BMI {vi_number(float(profile['bmi']), 1)}")
    parts.append(f"hút thuốc: {format_value('smoking_status', profile['smoking_status']).lower()}")
    return title, " · ".join(parts)


def profile_summary(profile: dict[str, Any]) -> None:
    title, line = profile_line(profile)
    st.html(f'<div class="sa-profile"><h1>Kết quả cho hồ sơ: {escape(title)}</h1><p>{escape(line)}</p></div>')


def _scale_position(probability: float, low_cut: float, high_cut: float) -> float:
    """Vị trí (0-100) trên thang ba đoạn bằng nhau; nội suy tuyến tính trong từng đoạn."""
    cap = max(0.5, high_cut * 2)
    if probability < low_cut:
        position = probability / low_cut / 3
    elif probability < high_cut:
        position = (1 + (probability - low_cut) / (high_cut - low_cut)) / 3
    else:
        position = (2 + min((probability - high_cut) / (cap - high_cut), 1.0)) / 3
    return min(max(position * 100, 0.6), 99.4)


def risk_scale(assessment: RiskAssessment, thresholds: dict[str, float]) -> str:
    low_cut, high_cut = thresholds["screening"], thresholds["high"]
    position = _scale_position(assessment.probability, low_cut, high_cut)
    average = _scale_position(assessment.average_risk, low_cut, high_cut)
    edge = "sa-left" if position < 14 else "sa-right" if position > 86 else ""
    ranges = {
        BAND_LOW: f"dưới {pct(low_cut)}",
        BAND_MODERATE: f"{pct(low_cut)} đến dưới {pct(high_cut)}",
        BAND_HIGH: f"từ {pct(high_cut)}",
    }
    segments = "".join(
        f'<div class="sa-seg" style="--band:{theme.BAND_COLORS[band]}"></div>' for band in BAND_ORDER
    )
    labels = "".join(
        f"<div><strong>{theme.band_icon(band, 14)}{BAND_LABELS[band]}</strong>{ranges[band]}</div>"
        for band in BAND_ORDER
    )
    return (
        f'<div class="sa-scale" role="img" aria-label="Thang nguy cơ: hồ sơ này {pct(assessment.probability)}, '
        f'nhóm {assessment.band_label}; trung bình {pct(assessment.average_risk)}">'
        f'<div class="sa-track">{segments}'
        f'<div class="sa-average" style="left:{average:.1f}%" title="Trung bình {pct(assessment.average_risk)}"></div>'
        f'<div class="sa-marker {edge}" style="left:{position:.1f}%"><span>Hồ sơ này: '
        f"{pct(assessment.probability)}</span></div></div>"
        f'<div class="sa-scale-labels">{labels}</div></div>'
        f'<p class="sa-scale-note">Vòng tròn rỗng trên thang: mức trung bình của quần thể tham chiếu '
        f"({pct(assessment.average_risk)}).</p>"
    )


def _people(probability: float) -> str:
    """Lưới 10 × 10: mỗi chấm là một người; chấm cam là người được ước tính bị đột quỵ."""
    affected = min(100, int(round(probability * 100)))
    dots = "".join(f'<i class="on" style="--i:{index}"></i>' if index < affected else "<i></i>"
                   for index in range(100))
    return (
        '<div class="sa-people-wrap"><h2>Hình dung trên 100 người</h2>'
        f'<div class="sa-people" role="img" aria-label="{affected} trong 100 người được ước tính bị đột quỵ">'
        f"{dots}</div>"
        f'<div class="sa-legend"><span><b style="background:{viz.STROKE}"></b>{affected} người bị đột quỵ</span>'
        f'<span><b style="background:{theme.EMPTY_DOT}"></b>{100 - affected} người không</span></div></div>'
    )


def result_panel(assessment: RiskAssessment, thresholds: dict[str, float]) -> None:
    """Khối chính của màn hình kết quả: con số, nhóm nguy cơ, thang ba nhóm và lưới 100 người."""
    color = theme.BAND_COLORS[assessment.band]
    count = in_100(assessment.probability)
    sentence = (f"Cứ 100 người có hồ sơ tương tự, mô hình ước tính <strong>{count.replace(' trong 100 người', '')} "
                "người</strong> bị đột quỵ.") if count.startswith("khoảng") else (
        "Cứ 100 người có hồ sơ tương tự, mô hình ước tính <strong>chưa tới 1 người</strong> bị đột quỵ.")
    st.html(
        '<section class="sa-panel sa-result"><div>'
        '<h2>Nguy cơ đột quỵ ước tính</h2>'
        f'<div class="sa-big">{pct(assessment.probability)}</div>'
        f'<span class="sa-pill" style="--band:{color}">{theme.band_icon(assessment.band)}'
        f"Nhóm nguy cơ: {escape(assessment.band_label)}</span>"
        f'<p class="sa-frequency">{sentence}</p>'
        f'<p class="sa-time-note">{escape(TIME_FRAME_NOTE)}</p>'
        + risk_scale(assessment, thresholds)
        + "</div>"
        + _people(assessment.probability)
        + "</section>"
    )


def care_card(band: str) -> None:
    title, body = BAND_GUIDANCE[band]
    st.html(
        f'<div class="sa-care" style="--band:{theme.BAND_COLORS[band]}">{theme.band_icon(band, 20)}'
        f"<div><h3>{escape(title)}</h3><p>{escape(body)}</p></div></div>"
    )


def context_list(assessment: RiskAssessment) -> None:
    """Ba mốc so sánh, viết thành câu: so với trung bình, vị trí trong quần thể, tần suất thật ở nhóm."""
    rows = [
        (relative_to_average(assessment.ratio_to_average),
         f"so với mức trung bình của quần thể tham chiếu ({pct(assessment.average_risk)})."),
        (f"Cao hơn {share_below(assessment.percentile)}%",
         "số hồ sơ trong dữ liệu huấn luyện (xét theo nguy cơ ước tính)."),
        (pct(assessment.band_observed_rate),
         f"số người trong nhóm \"{assessment.band_label}\" thực sự bị đột quỵ, đo trên tập kiểm thử mà mô hình "
         "chưa từng thấy."),
    ]
    items = "".join(f"<li><strong>{escape(value)}</strong><span>{escape(text)}</span></li>" for value, text in rows)
    st.html(f'<ul class="sa-context">{items}</ul>')


def comparison(before: RiskAssessment, after: RiskAssessment, delta_text: str) -> None:
    """Hai con số trước / sau của một kịch bản mô phỏng."""
    st.html(
        '<div class="sa-compare">'
        f'<div><small>Hiện tại</small><div class="sa-num sa-before">{pct(before.probability)}</div></div>'
        f'<div class="sa-arrow">{theme.icon("arrow", theme.INK_MUTED, 22)}</div>'
        f'<div><small>Kịch bản</small><div class="sa-num">{pct(after.probability)}</div></div>'
        f'<div class="sa-delta">{escape(delta_text)}</div></div>'
    )
