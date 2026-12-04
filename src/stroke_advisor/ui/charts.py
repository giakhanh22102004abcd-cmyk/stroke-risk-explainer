"""Biểu đồ Plotly của ứng dụng.

Mỗi biểu đồ có một nhiệm vụ: màu phân cực đỏ/xanh cho hướng tác động (tăng/giảm
nguy cơ), có chú thích khi rê chuột, và luôn có bảng số liệu đi kèm ở giao diện.
"""

from __future__ import annotations

import plotly.graph_objects as go

from .. import viz
from ..explanation_engine import Explanation
from ..formatting import pct, signed_pp

FONT = dict(family='system-ui, -apple-system, "Segoe UI", Roboto, sans-serif', size=13, color=viz.INK)
CONFIG = {"displayModeBar": False, "responsive": True}


def _base_layout(height: int) -> dict:
    return dict(
        height=height,
        margin=dict(l=8, r=24, t=8, b=36),
        font=FONT,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        hoverlabel=dict(bgcolor="#ffffff", bordercolor=viz.AXIS, font=FONT),
        barcornerradius=4,
        dragmode=False,
    )


def contribution_chart(explanation: Explanation) -> go.Figure:
    """Đóng góp của từng yếu tố vào nguy cơ (điểm phần trăm), yếu tố mạnh nhất ở trên cùng."""
    items = list(explanation.contributions)[::-1]
    values = [item.contribution * 100 for item in items]
    span = max(max(abs(v) for v in values), 0.5) * 1.3
    figure = go.Figure(
        go.Bar(
            x=values,
            y=[f"{item.label}: {item.value_text}" for item in items],
            orientation="h",
            width=0.5,
            marker_color=[viz.DIVERGING_POS if v > 0 else viz.DIVERGING_NEG for v in values],
            text=[signed_pp(item.contribution, 1) for item in items],
            textposition="outside",
            textfont=dict(color=viz.INK, size=12.5),
            cliponaxis=False,
            customdata=[
                [item.label, item.value_text,
                 "làm tăng" if item.contribution > 0 else "làm giảm", signed_pp(item.contribution, 2)]
                for item in items
            ],
            hovertemplate="<b>%{customdata[0]}</b>: %{customdata[1]}<br>"
                          "%{customdata[2]} nguy cơ %{customdata[3]} điểm %<extra></extra>",
        )
    )
    figure.update_layout(**_base_layout(height=34 * len(items) + 70))
    figure.update_xaxes(
        range=[-span, span], zeroline=True, zerolinecolor=viz.AXIS, zerolinewidth=1.5,
        gridcolor=viz.GRID, ticksuffix=" ", tickfont=dict(color=viz.INK_MUTED, size=12),
        title=dict(text="← giảm nguy cơ · điểm phần trăm · tăng nguy cơ →",
                   font=dict(color=viz.INK_MUTED, size=12)),
        fixedrange=True,
    )
    figure.update_yaxes(showgrid=False, tickfont=dict(color=viz.INK, size=13), fixedrange=True, ticksuffix="  ")
    return figure


def what_if_chart(before: float, after: float, low_cut: float, high_cut: float) -> go.Figure:
    """Hai thanh nguy cơ (hiện tại / kịch bản) trên cùng một trục, kèm hai ngưỡng nhóm."""
    upper = max(before, after, high_cut) * 1.25
    figure = go.Figure(
        go.Bar(
            x=[after * 100, before * 100],
            y=["Kịch bản", "Hiện tại"],
            orientation="h",
            width=0.42,
            marker_color=[viz.ACCENT, viz.DEEMPHASIS],
            text=[pct(after), pct(before)],
            textposition="outside",
            textfont=dict(color=viz.INK, size=13),
            cliponaxis=False,
            hovertemplate="%{y}: %{text}<extra></extra>",
        )
    )
    # Hai ngưỡng thường nằm sát nhau: nhãn thứ nhất canh phải, nhãn thứ hai canh trái để không đè nhau.
    for cut, label, anchor in ((low_cut, "Ngưỡng sàng lọc", "right"), (high_cut, "Ngưỡng nhóm cao", "left")):
        figure.add_vline(x=cut * 100, line_color=viz.INK_MUTED, line_width=1)
        figure.add_annotation(x=cut * 100, y=1.0, yref="paper", yanchor="bottom", xanchor=anchor,
                              showarrow=False, text=f" {label} {pct(cut)} ",
                              font=dict(color=viz.INK_MUTED, size=11.5))
    layout = _base_layout(height=170)
    layout["margin"] = dict(l=8, r=40, t=26, b=30)
    figure.update_layout(**layout)
    figure.update_xaxes(range=[0, upper * 100], gridcolor=viz.GRID, ticksuffix="%", fixedrange=True,
                        tickfont=dict(color=viz.INK_MUTED, size=12), zeroline=False)
    figure.update_yaxes(showgrid=False, tickfont=dict(color=viz.INK, size=13), fixedrange=True, ticksuffix="  ")
    return figure
