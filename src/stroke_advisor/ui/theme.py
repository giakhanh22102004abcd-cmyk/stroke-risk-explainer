"""Màu, biểu tượng và CSS của ứng dụng.

Nguyên tắc (chi tiết và nguồn tham khảo: docs/03_thiet_ke_giao_dien.md):

* Tiết chế: nền trắng, chữ xanh than, một màu nhấn duy nhất (``ACTION``) cho nút chính, tiêu điểm
  bàn phím và liên kết. Màu không dùng để trang trí.
* Trạng thái không bao giờ chỉ truyền đạt bằng màu - luôn có biểu tượng và nhãn chữ
  (WCAG 2.2, tiêu chí 1.4.1). Màu xanh lá / vàng / đỏ chỉ dành cho ba nhóm nguy cơ.
* Chữ luôn dùng màu mực trung tính; màu chỉ nằm trên biểu tượng, viền, nền nhạt và thanh.
* Khối có viền bao đủ bốn cạnh (không dùng vạch màu một bên); không dùng nhãn chữ in hoa nhỏ phía trên
  tiêu đề - tiêu đề tự đứng được.
"""

from __future__ import annotations

import base64

import streamlit as st

from .. import viz
from ..prediction_engine import BAND_HIGH, BAND_LOW, BAND_MODERATE

INK = "#17212b"            # chữ chính (khớp textColor trong .streamlit/config.toml)
INK_MUTED = "#55606b"      # chữ phụ: 6,3:1 trên nền trắng
ACTION = "#1f4e8c"         # màu nhấn duy nhất: nút chính, tiêu điểm, liên kết (khớp primaryColor)
BORDER = "#dfe4ea"
SURFACE_MUTED = "#f6f8fa"  # nền phụ của các khối thông tin
EMPTY_DOT = "#dde2e8"      # chấm "không bị đột quỵ" trong lưới 100 người

BAND_COLORS = {
    BAND_LOW: viz.STATUS["good"],
    BAND_MODERATE: viz.STATUS["warning"],
    BAND_HIGH: viz.STATUS["critical"],
}

# Biểu tượng SVG 16px: mỗi nhóm một hình khác nhau để phân biệt được cả khi không thấy màu.
_ICON_PATHS = {
    BAND_LOW: '<circle cx="8" cy="8" r="7"/><path d="M4.6 8.3l2.3 2.3 4.5-4.9" fill="none" '
              'stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    BAND_MODERATE: '<path d="M8 1.2l7.2 13H.8z"/><path d="M8 6v4.2" stroke="#17212b" stroke-width="1.8" '
                   'stroke-linecap="round"/><circle cx="8" cy="12.3" r="1" fill="#17212b"/>',
    BAND_HIGH: '<path d="M4.7 1h6.6L15 4.7v6.6L11.3 15H4.7L1 11.3V4.7z"/><path d="M8 4.2v4.6" '
               'stroke="#fff" stroke-width="1.8" stroke-linecap="round"/><circle cx="8" cy="11.4" r="1" '
               'fill="#fff"/>',
    "info": '<circle cx="8" cy="8" r="7"/><path d="M8 7.2v4.4" stroke="#fff" stroke-width="1.8" '
            'stroke-linecap="round"/><circle cx="8" cy="4.6" r="1" fill="#fff"/>',
    "arrow": '<path d="M2 8h11M9 3.5 13.5 8 9 12.5" fill="none" stroke="currentColor" stroke-width="1.6" '
             'stroke-linecap="round" stroke-linejoin="round"/>',
}

# Dấu nhận diện: lưới 3 × 3 chấm, một chấm cam - "nguy cơ tính bằng người" thu nhỏ.
_MARK = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">'
    '<rect width="32" height="32" rx="9" fill="#1f4e8c"/>'
    + "".join(
        f'<circle cx="{9 + 7 * (i % 3)}" cy="{9 + 7 * (i // 3)}" r="2.4" '
        f'fill="{"#f47230" if i == 4 else "#ffffff"}" fill-opacity="{1 if i == 4 else 0.82}"/>'
        for i in range(9)
    )
    + "</svg>"
)


def svg_image(svg: str, alt: str = "", css_class: str = "", attrs: str = "") -> str:
    """Nhúng SVG dưới dạng ảnh data-URI (st.html lọc bỏ thẻ <svg> viết trực tiếp)."""
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f'<img class="{css_class}" src="data:image/svg+xml;base64,{encoded}" alt="{alt}" {attrs}>'


def icon(name: str, color: str, size: int = 16) -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 16 16" '
           f'fill="{color}" color="{color}">{_ICON_PATHS[name]}</svg>')
    return svg_image(svg, css_class="sa-icon", attrs=f'width="{size}" height="{size}"')


def band_icon(band: str, size: int = 16) -> str:
    return icon(band, BAND_COLORS[band], size)


def mark(size: int = 32) -> str:
    return svg_image(_MARK, css_class="sa-mark", attrs=f'width="{size}" height="{size}"')


_FOCUS = f"outline: 2px solid {ACTION}; outline-offset: 2px;"

CSS = f"""
<style>
/* --- Khung trang ------------------------------------------------------------------------- */
[data-testid="stMainBlockContainer"], .block-container {{
  max-width: 1120px; padding-top: 1.25rem; padding-bottom: 4rem; }}
[data-testid="stHeader"] {{ background: transparent; height: 0; }}
[data-testid="stHeaderActionElements"] {{ display: none; }}  /* biểu tượng liên kết cạnh tiêu đề */
[data-testid="stSidebarCollapsedControl"], [data-testid="stSidebar"] {{ display: none; }}
/* text-wrap-style (không dùng text-wrap): chỉ đổi cách ngắt dòng, không ép xuống dòng ở nơi Streamlit cấm. */
h1, h2, h3 {{ letter-spacing: -0.012em; text-wrap-style: balance; color: {INK}; }}
p, li {{ text-wrap-style: pretty; }}
.sa-icon {{ vertical-align: -3px; flex: none; }}
.sa-muted {{ color: {INK_MUTED}; font-size: .9rem; }}

/* Bề mặt trình duyệt cũng thuộc hệ thiết kế: vùng chọn, con trỏ, thanh cuộn, vòng tiêu điểm. */
::selection {{ background: color-mix(in srgb, {ACTION} 18%, white); color: {INK}; }}
input, textarea {{ caret-color: {ACTION}; }}
html {{ scrollbar-color: #c3cbd4 transparent; scrollbar-width: thin; }}
:focus-visible {{ {_FOCUS} }}
/* Vòng tiêu điểm mặc định của nút Streamlit là quầng mờ 50% (tương phản khoảng 2,4:1); thay bằng viền đặc. */
button:focus-visible, [role="tab"]:focus-visible, summary:focus-visible {{
  outline: 2px solid {ACTION} !important; outline-offset: 2px !important; box-shadow: none !important; }}
[data-testid="stMetricValue"], [data-testid="stDataFrame"], .sa-num, .sa-big {{
  font-variant-numeric: tabular-nums; }}

/* --- Thanh trên cùng -------------------------------------------------------------------- */
.st-key-topbar {{ padding: .25rem 0 1rem; border-bottom: 1px solid {BORDER}; margin-bottom: .5rem; }}
.sa-brand {{ display: flex; align-items: center; gap: .7rem; margin: 0; }}
.sa-brand .sa-mark {{ display: block; border-radius: 9px; }}
.sa-brand strong {{ display: block; font-size: 1.02rem; font-weight: 650; color: {INK}; line-height: 1.2; }}
.sa-brand span {{ display: block; font-size: .84rem; color: {INK_MUTED}; line-height: 1.3; }}

/* Dải an toàn: thông tin có ý nghĩa với sức khỏe người đọc, hiện ở mọi màn hình. */
.sa-safety {{ display: flex; gap: .65rem; align-items: flex-start; margin: .35rem 0 .25rem;
  padding: .7rem .95rem; border: 1px solid #f1d58b; background: #fffaeb; border-radius: 10px;
  color: {INK}; font-size: .9rem; line-height: 1.5; }}
.sa-safety .sa-icon {{ margin-top: 2px; }}
.sa-safety p {{ margin: 0; }}
.sa-safety .sa-short {{ display: none; }}

/* --- Nút: một hình dạng, phản hồi khi rê chuột và khi bấm ---------------------------------- */
[data-testid^="stBaseButton"] {{ min-height: 2.75rem; font-weight: 600;
  transition: background-color .16s ease-out, border-color .16s ease-out, box-shadow .16s ease-out,
              transform .16s cubic-bezier(.16, 1, .3, 1); }}
[data-testid^="stBaseButton-primary"]:hover {{ box-shadow: 0 4px 12px -4px rgba(31, 78, 140, .45);
  transform: translateY(-1px); }}
[data-testid^="stBaseButton-secondary"]:hover {{ border-color: {ACTION}; color: {ACTION};
  transform: translateY(-1px); }}
[data-testid^="stBaseButton"]:active {{ transform: translateY(0) scale(.985); box-shadow: none; }}
[data-testid="stBaseButton-tertiary"] {{ min-height: 2.25rem; color: {ACTION}; }}

/* --- Khối nội dung: viền mảnh bao bốn cạnh, bo góc, không đổ bóng màu -------------------- */
.sa-panel, .st-key-profile_card, .st-key-profilebar {{ border: 1px solid {BORDER}; border-radius: 14px;
  background: #fff; box-shadow: 0 1px 2px rgba(23, 33, 43, .04), 0 6px 18px -12px rgba(23, 33, 43, .14); }}
.st-key-profile_card {{ padding: 1.5rem 1.6rem 0; }}

/* Thanh nút của biểu mẫu: dính ở đáy màn hình trong lúc cuộn, nằm gọn ở đáy khung khi cuộn tới cuối.
   Streamlit bọc mỗi container trong một stLayoutWrapper cao đúng bằng nó, nên "sticky" phải đặt trên lớp bọc
   (cha của lớp bọc là cả khung biểu mẫu). */
[data-testid="stLayoutWrapper"]:has(> .st-key-actionbar) {{ position: sticky; bottom: 0; z-index: 10;
  margin: .25rem -1.6rem 0; width: calc(100% + 3.2rem) !important; max-width: none; padding: .8rem 1.6rem;
  background: rgba(255, 255, 255, .96); border-top: 1px solid {BORDER}; border-radius: 0 0 14px 14px;
  backdrop-filter: blur(6px); }}
.st-key-actionbar [data-testid="stCaptionContainer"] p {{ margin: 0; }}

/* Ô đường huyết và công tắc đơn vị cùng một hàng; ô nhập co giãn, công tắc giữ đúng bề rộng. */
.st-key-glucose_row > .stElementContainer:first-child {{ flex: 1 1 7rem; }}

/* Hàng "Thử nhanh" ở Bước 4: các nút nhỏ hơn nút hành động chính. */
.st-key-wi_presets {{ flex-wrap: wrap; row-gap: .5rem; margin: .25rem 0 .75rem; }}
.st-key-wi_presets [data-testid^="stBaseButton"] {{ min-height: 2.25rem; padding: .25rem .85rem;
  border-radius: 999px; font-weight: 550; }}
.sa-presets-label {{ font-weight: 650; color: {INK}; white-space: nowrap; }}
.st-key-profilebar {{ padding: .9rem 1.1rem; margin: .5rem 0 .25rem; }}
/* Phần tóm tắt co lại trước khi xuống dòng, để hai nút luôn nằm bên phải (trừ khi màn hình hẹp). */
.st-key-profilebar > .stElementContainer:first-child {{ flex: 1 1 20rem; }}
.sa-profile h1 {{ font-size: 1.25rem; margin: 0 0 .15rem; padding: 0; }}
.sa-profile p {{ margin: 0; color: {INK_MUTED}; font-size: .92rem; line-height: 1.5; }}
.sa-group-title {{ font-size: 1rem; font-weight: 650; margin: .2rem 0 .1rem; color: {INK}; }}
.sa-group-note {{ font-size: .85rem; color: {INK_MUTED}; margin: 0 0 .4rem; }}

/* --- Công cụ này làm gì: Đầu vào → Đầu ra → Dùng để ------------------------------------------ */
.sa-flow {{ display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: stretch; gap: .5rem; margin: .1rem 0 0; }}
.sa-flow-item {{ border: 1px solid {BORDER}; border-radius: 12px; background: {SURFACE_MUTED}; padding: .8rem .95rem; }}
.sa-flow-item h2 {{ font-size: .95rem; font-weight: 650; margin: 0 0 .3rem; padding: 0; color: {INK}; }}
.sa-flow-item p {{ margin: 0; font-size: .9rem; line-height: 1.5; color: {INK}; }}
.sa-flow-arrow {{ display: flex; align-items: center; opacity: .75; }}
.sa-flow-note {{ margin: .55rem 0 0; font-size: .85rem; line-height: 1.5; color: {INK_MUTED}; }}
.sa-flow-note a, .sa-sources a, .sa-effect a {{ color: {ACTION}; text-underline-offset: 2px; }}

/* Quy trình đánh số cho doanh nghiệp (chế độ Nhiều hồ sơ, khi chưa có tệp) */
.sa-steps-title {{ font-size: 1.125rem; font-weight: 650; margin: 1.2rem 0 .6rem; padding: 0; color: {INK}; }}
.stHtml ol.sa-steps {{ list-style: none; counter-reset: step; margin: 0; padding: 0; display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .6rem; }}
.sa-steps li {{ counter-increment: step; margin: 0; border: 1px solid {BORDER}; border-radius: 12px; padding: .75rem .85rem;
  font-size: .9rem; line-height: 1.5; background: #fff; }}
.sa-steps li::before {{ content: counter(step); display: inline-grid; place-items: center; width: 1.5rem; height: 1.5rem;
  border-radius: 50%; background: color-mix(in srgb, {ACTION} 10%, white); color: {ACTION}; font-weight: 700;
  font-size: .82rem; margin-bottom: .4rem; }}
.sa-steps strong {{ display: block; color: {INK}; font-weight: 650; margin-bottom: .15rem; }}
.sa-steps span {{ color: {INK_MUTED}; }}
.sa-effect {{ margin: .9rem 0 0; font-size: .93rem; line-height: 1.6; color: {INK}; max-width: 75ch; }}
@media (max-width: 1000px) {{ .stHtml ol.sa-steps {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}

/* Nguồn (thẻ Về mô hình) */
.sa-sources h4 {{ font-size: .95rem; font-weight: 650; margin: .9rem 0 .3rem; padding: 0; color: {INK}; }}
.sa-sources h4:first-child {{ margin-top: .2rem; }}
.stHtml .sa-sources ul {{ list-style: none; margin: 0; padding: 0; }}
.sa-sources li {{ margin: 0; padding: .35rem 0; border-top: 1px solid {BORDER}; font-size: .92rem; line-height: 1.5;
  display: grid; grid-template-columns: minmax(14rem, 22rem) 1fr; gap: 1rem; }}
.sa-sources li:first-child {{ border-top: 0; }}
.sa-sources span {{ color: {INK_MUTED}; }}

/* --- Thanh bước (st.tabs, Streamlit 1.68 dùng react-aria) ------------------------------- */
[data-testid="stTabs"] [role="tablist"] {{ gap: .35rem; flex-wrap: wrap; overflow: visible;
  border-bottom: 1px solid {BORDER}; padding: .15rem 0 .6rem; margin-bottom: 1rem; }}
[data-testid="stTabs"] .react-aria-SelectionIndicator {{ display: none; }}
[data-testid="stTab"] {{ height: auto; min-height: 2.5rem; padding: .4rem 1rem; border-radius: 999px;
  border: 1px solid transparent; color: {INK_MUTED}; cursor: pointer;
  transition: background-color .16s ease-out, color .16s ease-out, border-color .16s ease-out; }}
[data-testid="stTab"] p {{ font-size: .95rem; font-weight: 600; }}
[data-testid="stTab"]:hover {{ background: {SURFACE_MUTED}; color: {INK}; }}
[data-testid="stTab"][aria-selected="true"] {{ background: color-mix(in srgb, {ACTION} 9%, white);
  border-color: color-mix(in srgb, {ACTION} 35%, white); color: {ACTION}; }}
[data-testid="stTab"]:focus-visible {{ {_FOCUS} }}

/* --- Kết quả ------------------------------------------------------------------------------- */
.sa-result {{ padding: 1.4rem 1.5rem 1.2rem; display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr);
  gap: 2rem 2.5rem; align-items: start; }}
.sa-result h2 {{ font-size: 1.125rem; font-weight: 600; margin: 0; padding: 0; color: {INK}; }}
.sa-big {{ font-size: 3.6rem; font-weight: 700; line-height: 1; letter-spacing: -0.03em; color: {INK};
  margin: .55rem 0 .7rem; }}
.sa-pill {{ display: inline-flex; align-items: center; gap: .4rem; padding: .3rem .75rem .3rem .55rem;
  border-radius: 999px; font-weight: 600; font-size: .93rem; color: {INK};
  border: 1px solid color-mix(in srgb, var(--band) 60%, white); background: color-mix(in srgb, var(--band) 11%, white); }}
.sa-frequency {{ font-size: 1.05rem; line-height: 1.55; margin: .9rem 0 0; color: {INK}; max-width: 46ch; }}

/* Thang nguy cơ ba nhóm */
.sa-scale {{ margin: 2.4rem 0 0; }}
.sa-track {{ position: relative; display: flex; gap: 3px; height: 10px; }}
.sa-seg {{ flex: 1; background: var(--band); opacity: .8; }}
.sa-seg:first-child {{ border-radius: 5px 0 0 5px; }}
.sa-seg:nth-child(3) {{ border-radius: 0 5px 5px 0; }}
.sa-marker {{ position: absolute; top: -8px; width: 3px; height: 26px; background: {INK};
  transform: translateX(-50%); border-radius: 2px; box-shadow: 0 0 0 2px #fff; }}
.sa-marker span {{ position: absolute; bottom: 30px; left: 50%; transform: translateX(-50%);
  white-space: nowrap; font-size: .82rem; font-weight: 600; color: {INK}; }}
.sa-marker.sa-left span {{ left: -4px; transform: none; }}
.sa-marker.sa-right span {{ left: auto; right: -4px; transform: none; }}
.sa-average {{ position: absolute; top: 0; width: 10px; height: 10px; border-radius: 50%;
  background: #fff; border: 2px solid {INK}; transform: translateX(-50%); }}
.sa-scale-labels {{ display: flex; gap: 3px; margin-top: .5rem; }}
.sa-scale-labels div {{ flex: 1; font-size: .82rem; color: {INK_MUTED}; line-height: 1.35; }}
.sa-scale-labels strong {{ color: {INK}; font-weight: 600; display: flex; gap: .3rem; align-items: center; }}
.sa-scale-note {{ color: {INK_MUTED}; font-size: .84rem; margin: .55rem 0 0; }}
.sa-time-note {{ color: {INK_MUTED}; font-size: .84rem; line-height: 1.5; margin: .35rem 0 0; max-width: 52ch; }}

/* Lưới 100 người: chấm cam lần lượt hiện ra khi có kết quả mới (khoảnh khắc chuyển động duy nhất). */
.sa-people-wrap h2 {{ margin-bottom: .8rem; }}
.sa-people {{ display: grid; grid-template-columns: repeat(10, 1fr); gap: 6px; max-width: 250px; }}
.sa-people i {{ display: block; aspect-ratio: 1; border-radius: 50%; background: {EMPTY_DOT}; }}
.sa-people i.on {{ background: {viz.STROKE}; animation: sa-fill .5s cubic-bezier(.16, 1, .3, 1) both;
  animation-delay: calc(var(--i) * 14ms); }}
@keyframes sa-fill {{ from {{ background: {EMPTY_DOT}; transform: scale(.7); }} to {{ transform: scale(1); }} }}
.sa-legend {{ display: flex; flex-wrap: wrap; gap: .3rem 1.1rem; font-size: .88rem; color: {INK};
  margin-top: .8rem; }}
.sa-legend b {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: .4rem; }}

/* Thẻ "nên làm gì tiếp": nền nhạt theo nhóm, viền đủ bốn cạnh, biểu tượng đứng đầu. */
.sa-care {{ display: flex; gap: .75rem; align-items: flex-start; border-radius: 14px; padding: 1rem 1.15rem;
  border: 1px solid color-mix(in srgb, var(--band) 45%, white); background: color-mix(in srgb, var(--band) 7%, white); }}
.sa-care .sa-icon {{ margin-top: 3px; }}
.sa-care h3 {{ margin: 0 0 .25rem; font-size: 1.02rem; font-weight: 650; padding: 0; }}
.sa-care p {{ margin: 0; line-height: 1.55; font-size: .95rem; }}

/* Các mốc so sánh: câu đầy đủ thay cho ô số */
/* .stHtml ul của Streamlit có padding-left riêng: cần selector mạnh hơn để danh sách thẳng hàng với tiêu đề. */
.stHtml ul.sa-context {{ margin: 0 0 .5rem; padding: 0; list-style: none; display: grid; gap: .1rem; }}
.sa-context li {{ margin: 0; display: grid; grid-template-columns: minmax(9rem, 12rem) 1fr; gap: 1rem; padding: .7rem 0;
  border-top: 1px solid {BORDER}; font-size: .95rem; line-height: 1.5; }}
.sa-context li:first-child {{ border-top: 0; }}
.sa-context strong {{ font-size: 1.15rem; font-weight: 650; font-variant-numeric: tabular-nums; }}
.sa-context span {{ color: {INK_MUTED}; }}

/* So sánh trước / sau ở phần mô phỏng */
.sa-compare {{ display: flex; align-items: flex-end; gap: 1.1rem; flex-wrap: wrap; margin: .2rem 0 .6rem; }}
.sa-compare small {{ display: block; font-size: .85rem; color: {INK_MUTED}; font-weight: 600; margin-bottom: .2rem; }}
.sa-compare .sa-num {{ font-size: 2.3rem; font-weight: 700; line-height: 1.1; color: {INK}; }}
.sa-compare .sa-num.sa-before {{ color: {INK_MUTED}; font-weight: 600; }}
.sa-compare .sa-arrow {{ padding-bottom: .55rem; opacity: .7; }}
.sa-delta {{ font-size: 1rem; font-weight: 600; color: {INK}; padding: .3rem .7rem; margin-bottom: .35rem;
  border-radius: 999px; background: {SURFACE_MUTED}; border: 1px solid {BORDER}; }}

/* --- Màn hình hẹp ------------------------------------------------------------------------- */
@media (max-width: 760px) {{
  [data-testid="stMainBlockContainer"], .block-container {{ padding-left: 1rem; padding-right: 1rem; }}
  .sa-result {{ grid-template-columns: 1fr; padding: 1.1rem; gap: 1.6rem; }}
  .sa-big {{ font-size: 3rem; }}
  .sa-context li {{ grid-template-columns: 1fr; gap: .15rem; }}
  .st-key-profile_card {{ padding: 1.1rem 1rem 0; }}
  /* Nút gửi rộng hết hàng: dễ bấm bằng ngón cái; dòng ghi chú đã có trong đoạn dẫn nên ẩn đi. */
  [data-testid="stLayoutWrapper"]:has(> .st-key-actionbar) {{ margin: .25rem -1rem 0;
    width: calc(100% + 2rem) !important; padding: .7rem 1rem; }}
  .st-key-actionbar > .stElementContainer:has([data-testid="stCaptionContainer"]) {{ display: none; }}
  .st-key-actionbar > .stElementContainer:has(button) {{ flex: 1 1 100%; width: 100%; }}
  .st-key-actionbar button {{ width: 100%; }}
  /* Ô đường huyết rộng hết hàng (nhãn không bị gãy dòng), công tắc đơn vị xuống ngay dưới. */
  .st-key-glucose_row > .stElementContainer:first-child {{ flex-basis: 100%; }}
  /* Công tắc ba lựa chọn của BMI phải vừa một hàng 310 px: thu khoảng đệm và cỡ chữ một chút. */
  .st-key-in_bmi_mode [role="radiogroup"] button {{ padding-left: 10px; padding-right: 10px; }}
  .st-key-in_bmi_mode [role="radiogroup"] button p {{ font-size: .8125rem; }}
}}
/* Dưới 640 px Streamlit xếp các cột chồng lên nhau. Ở Bước 4, cột kết quả lên trước cột điều khiển,
   ngay dưới hàng "Thử nhanh". */
@media (max-width: 640px) {{
  .st-key-wi_body [data-testid="stColumn"]:last-child {{ order: -1; }}
  .sa-brand span {{ display: none; }}
  /* Gọn trên điện thoại: phần đầu trang không được chiếm nửa màn hình trước khi tới nội dung. */
  .st-key-topbar {{ row-gap: .6rem; padding-bottom: .6rem; }}
  .sa-safety {{ font-size: .875rem; line-height: 1.45; padding: .6rem .75rem; }}
  .sa-flow {{ grid-template-columns: 1fr; gap: .35rem; }}
  .sa-flow-arrow {{ justify-content: center; transform: rotate(90deg); height: 1rem; }}
  .sa-flow-item {{ padding: .65rem .8rem; }}
  .stHtml ol.sa-steps {{ grid-template-columns: 1fr; }}
  .sa-sources li {{ grid-template-columns: 1fr; gap: .1rem; }}
  .sa-safety .sa-long {{ display: none; }}
  .sa-safety .sa-short {{ display: block; }}
  .st-key-profilebar {{ row-gap: .6rem; padding: .8rem .9rem; }}
}}

@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; transition: none !important; }}
  [data-testid^="stBaseButton"]:hover, [data-testid^="stBaseButton"]:active {{ transform: none !important; }}
}}
</style>
"""


def inject() -> None:
    """Chèn CSS vào trang (một lần cho mỗi lượt chạy)."""
    st.html(CSS)
