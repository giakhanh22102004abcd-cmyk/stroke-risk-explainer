"""Các khối HTML nhỏ, thuần hiển thị (không chứa logic nghiệp vụ)."""

from __future__ import annotations

from html import escape

import streamlit as st

from .. import viz
from ..formatting import in_100, pct
from ..prediction_engine import (
    BAND_GUIDANCE,
    BAND_HIGH,
    BAND_LABELS,
    BAND_LOW,
    BAND_MODERATE,
    BAND_ORDER,
    RiskAssessment,
)
from . import theme

def disclaimer() -> None:
    """Cảnh báo cố định đầu trang: giới hạn của công cụ và dấu hiệu cần cấp cứu."""
    st.html(
        f'<div class="sa-callout" role="note">'
        f'<h4>{theme.icon(BAND_MODERATE, viz.STATUS["warning"], 18)}Lưu ý quan trọng</h4>'
        "<p>Đây là công cụ học thuật để tham khảo, <strong>không phải chẩn đoán y khoa</strong> và không "
        "thay thế bác sĩ. Nếu bạn hoặc người bên cạnh đột ngột <strong>méo miệng, yếu tay chân một bên "
        "hoặc nói khó</strong>, hãy gọi cấp cứu <strong>115</strong> ngay.</p></div>"
    )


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
        f'<p class="sa-muted" style="margin:.5rem 0 0">Vòng tròn rỗng: mức trung bình của quần thể tham '
        f"chiếu ({pct(assessment.average_risk)}).</p>"
    )


def hero(assessment: RiskAssessment, thresholds: dict[str, float]) -> None:
    """Con số chính, nhóm nguy cơ và thang ba nhóm."""
    color = theme.BAND_COLORS[assessment.band]
    st.html(
        '<p class="sa-eyebrow">Nguy cơ đột quỵ ước tính</p>'
        f'<div class="sa-hero-number">{pct(assessment.probability)}</div>'
        f'<span class="sa-pill" style="--band:{color}">{theme.band_icon(assessment.band)}'
        f"Nhóm nguy cơ: {escape(assessment.band_label)}</span>"
        f'<p class="sa-frequency">Trong 100 người có hồ sơ tương tự, mô hình ước tính '
        f"<strong>{in_100(assessment.probability).replace(' trong 100 người', '')} người</strong> "
        "bị đột quỵ.</p>"
        + risk_scale(assessment, thresholds)
    )


def icon_array(probability: float) -> None:
    """Lưới 10 × 10: mỗi chấm là một người; chấm cam là người được ước tính bị đột quỵ."""
    affected = min(100, int(round(probability * 100)))
    dots = []
    for index in range(100):
        row, column = divmod(index, 10)
        fill = viz.STROKE if index < affected else "#d9dde3"
        dots.append(f'<circle cx="{column * 20 + 10}" cy="{row * 20 + 10}" r="7" fill="{fill}"/>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200" viewBox="0 0 200 200">'
           f'{"".join(dots)}</svg>')
    image = theme.svg_image(svg, alt=f"{affected} trong 100 người được ước tính bị đột quỵ")
    st.html(
        '<p class="sa-eyebrow">Hình dung trên 100 người</p>'
        f'<div class="sa-array">{image}</div>'
        f'<div class="sa-legend"><span><i style="background:{viz.STROKE}"></i>{affected} người bị đột quỵ'
        f'</span><span><i style="background:#d9dde3"></i>{100 - affected} người không</span></div>'
    )


def care_card(band: str) -> None:
    title, body = BAND_GUIDANCE[band]
    st.html(
        f'<div class="sa-care" style="--band:{theme.BAND_COLORS[band]}">'
        f"<h4>{theme.band_icon(band, 18)}{escape(title)}</h4><p>{escape(body)}</p></div>"
    )


def comparison(before: RiskAssessment, after: RiskAssessment, delta_text: str) -> None:
    """Hai con số trước / sau của một kịch bản mô phỏng."""
    st.html(
        '<div class="sa-compare">'
        f'<div><p class="sa-eyebrow">Hiện tại</p><div class="sa-num sa-before">{pct(before.probability)}</div></div>'
        '<div class="sa-arrow" aria-hidden="true">→</div>'
        f'<div><p class="sa-eyebrow">Kịch bản</p><div class="sa-num">{pct(after.probability)}</div></div>'
        f'<div class="sa-delta">{escape(delta_text)}</div></div>'
    )
