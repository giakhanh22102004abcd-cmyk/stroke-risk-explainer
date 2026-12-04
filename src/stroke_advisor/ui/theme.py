"""Màu, biểu tượng và CSS của ứng dụng.

Nguyên tắc (chi tiết và nguồn tham khảo: docs/03_thiet_ke_giao_dien.md):

* Trạng thái không bao giờ chỉ truyền đạt bằng màu - luôn có biểu tượng và nhãn chữ
  (WCAG 2.2, tiêu chí 1.4.1).
* Chữ luôn dùng màu mực trung tính; màu chỉ nằm trên biểu tượng, viền và thanh.
* Một con số chính duy nhất trên màn hình kết quả; mọi thứ khác phục vụ việc hiểu nó.
"""

from __future__ import annotations

import base64

import streamlit as st

from .. import viz
from ..prediction_engine import BAND_HIGH, BAND_LOW, BAND_MODERATE

INK, INK_MUTED, BORDER = viz.INK, viz.INK_MUTED, "#e1e4e8"

BAND_COLORS = {
    BAND_LOW: viz.STATUS["good"],
    BAND_MODERATE: viz.STATUS["warning"],
    BAND_HIGH: viz.STATUS["critical"],
}

# Biểu tượng SVG 16px: mỗi nhóm một hình khác nhau để phân biệt được cả khi không thấy màu.
_ICON_PATHS = {
    BAND_LOW: '<circle cx="8" cy="8" r="7"/><path d="M4.6 8.3l2.3 2.3 4.5-4.9" fill="none" '
              'stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    BAND_MODERATE: '<path d="M8 1.2l7.2 13H.8z"/><path d="M8 6v4.2" stroke="#191919" stroke-width="1.8" '
                   'stroke-linecap="round"/><circle cx="8" cy="12.3" r="1" fill="#191919"/>',
    BAND_HIGH: '<path d="M4.7 1h6.6L15 4.7v6.6L11.3 15H4.7L1 11.3V4.7z"/><path d="M8 4.2v4.6" '
               'stroke="#fff" stroke-width="1.8" stroke-linecap="round"/><circle cx="8" cy="11.4" r="1" '
               'fill="#fff"/>',
    "info": '<circle cx="8" cy="8" r="7"/><path d="M8 7.2v4.4" stroke="#fff" stroke-width="1.8" '
            'stroke-linecap="round"/><circle cx="8" cy="4.6" r="1" fill="#fff"/>',
}


def svg_image(svg: str, alt: str = "", css_class: str = "", attrs: str = "") -> str:
    """Nhúng SVG dưới dạng ảnh data-URI (st.html lọc bỏ thẻ <svg> viết trực tiếp)."""
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return (f'<img class="{css_class}" src="data:image/svg+xml;base64,{encoded}" alt="{alt}" {attrs}>')


def icon(name: str, color: str, size: int = 16) -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 16 16" '
           f'fill="{color}">{_ICON_PATHS[name]}</svg>')
    return svg_image(svg, css_class="sa-icon", attrs=f'width="{size}" height="{size}"')


def band_icon(band: str, size: int = 16) -> str:
    return icon(band, BAND_COLORS[band], size)


CSS = f"""
<style>
.block-container {{ padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1180px; }}
[data-testid="stSidebar"] .block-container {{ padding-top: 1.2rem; }}
h1 {{ font-size: 1.9rem !important; letter-spacing: -0.01em; }}
.sa-icon {{ vertical-align: -3px; flex: none; }}
[data-testid="stHeaderActionElements"] {{ display: none; }}  /* ẩn biểu tượng liên kết cạnh tiêu đề */
.sa-eyebrow {{ font-size: .78rem; font-weight: 600; letter-spacing: .06em; text-transform: uppercase;
  color: {INK_MUTED}; margin: 0 0 .25rem; }}
.sa-muted {{ color: {INK_MUTED}; font-size: .9rem; }}

/* Hộp cảnh báo: thông tin có ý nghĩa với sức khỏe người đọc */
.sa-callout {{ border-left: 6px solid {viz.STATUS["warning"]}; background: #fff8e6; border-radius: 4px;
  padding: .85rem 1.1rem; margin: .4rem 0 1rem; color: {INK}; }}
.sa-callout h4 {{ margin: 0 0 .25rem; font-size: 1rem; font-weight: 700; display: flex; gap: .45rem;
  align-items: center; padding: 0; }}
.sa-callout p {{ margin: 0; font-size: .93rem; line-height: 1.5; }}

/* Thẻ hướng dẫn theo nhóm nguy cơ */
.sa-care {{ border: 1px solid {BORDER}; border-top: 4px solid var(--band); border-radius: 6px;
  padding: 1rem 1.15rem; background: #fff; }}
.sa-care h4 {{ margin: 0 0 .35rem; font-size: 1.02rem; padding: 0; display: flex; gap: .45rem;
  align-items: center; }}
.sa-care p {{ margin: 0; line-height: 1.55; font-size: .95rem; }}

/* Con số chính */
.sa-hero-number {{ font-size: 4rem; font-weight: 700; line-height: 1; letter-spacing: -0.02em;
  color: {INK}; margin: .1rem 0 .55rem; font-variant-numeric: tabular-nums; }}
.sa-pill {{ display: inline-flex; align-items: center; gap: .4rem; padding: .28rem .7rem .28rem .55rem;
  border-radius: 999px; font-weight: 600; font-size: .95rem; color: {INK};
  border: 1.5px solid var(--band); background: color-mix(in srgb, var(--band) 12%, white); }}
.sa-frequency {{ font-size: 1.05rem; line-height: 1.5; margin: .8rem 0 0; color: {INK}; }}

/* Thang nguy cơ ba nhóm */
.sa-scale {{ margin: 2.3rem 0 .4rem; }}
.sa-track {{ position: relative; display: flex; gap: 2px; height: 12px; }}
.sa-seg {{ flex: 1; background: var(--band); opacity: .85; }}
.sa-seg:first-child {{ border-radius: 6px 0 0 6px; }}
.sa-seg:nth-child(3) {{ border-radius: 0 6px 6px 0; }}
.sa-marker {{ position: absolute; top: -9px; width: 3px; height: 30px; background: {INK};
  transform: translateX(-50%); border-radius: 2px; box-shadow: 0 0 0 2px #fff; }}
.sa-marker span {{ position: absolute; bottom: 33px; left: 50%; transform: translateX(-50%);
  white-space: nowrap; font-size: .82rem; font-weight: 600; color: {INK}; }}
.sa-marker.sa-left span {{ left: -4px; transform: none; }}
.sa-marker.sa-right span {{ left: auto; right: -4px; transform: none; }}
.sa-average {{ position: absolute; top: 1px; width: 10px; height: 10px; border-radius: 50%;
  background: #fff; border: 2px solid {INK}; transform: translateX(-50%); }}
.sa-scale-labels {{ display: flex; gap: 2px; margin-top: .45rem; }}
.sa-scale-labels div {{ flex: 1; font-size: .82rem; color: {INK_MUTED}; line-height: 1.35; }}
.sa-scale-labels strong {{ color: {INK}; font-weight: 600; display: flex; gap: .3rem; align-items: center; }}

/* Lưới 100 người */
.sa-array img {{ width: 100%; max-width: 230px; height: auto; display: block; }}
.sa-legend {{ display: flex; flex-wrap: wrap; gap: .25rem 1rem; font-size: .85rem; color: {INK};
  margin-top: .5rem; }}
.sa-legend i {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: .35rem; }}

/* So sánh trước / sau ở phần mô phỏng */
.sa-compare {{ display: flex; align-items: flex-end; gap: 1rem; flex-wrap: wrap; margin: .2rem 0 .6rem; }}
.sa-compare .sa-num {{ font-size: 2.3rem; font-weight: 700; font-variant-numeric: tabular-nums;
  line-height: 1.1; color: {INK}; }}
.sa-compare .sa-num.sa-before {{ color: {INK_MUTED}; font-weight: 600; }}
.sa-compare .sa-arrow {{ font-size: 1.5rem; color: {INK_MUTED}; padding-bottom: .25rem; }}
.sa-delta {{ font-size: 1rem; font-weight: 600; color: {INK}; padding-bottom: .45rem; }}
</style>
"""


def inject() -> None:
    """Chèn CSS vào trang (một lần cho mỗi lượt chạy)."""
    st.html(CSS)
