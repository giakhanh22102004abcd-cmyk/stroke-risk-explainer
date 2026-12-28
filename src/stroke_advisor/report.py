"""Báo cáo kết quả của một hồ sơ - bản để lưu, in hoặc mang đi khám.

Kết quả, lời giải thích, đối chiếu khuyến cáo và bối cảnh môi trường của một hồ sơ, đóng gói thành một tệp
đứng độc lập: HTML (mở bằng trình duyệt, in ra PDF được) hoặc Markdown. ``to_html(plain=True)`` là bản cho
người dùng của web doanh nghiệp: cùng con số, bỏ phần đánh giá kỹ thuật.

    report = build_report(engine, profile)
    Path("bao_cao.html").write_text(report.to_html(), encoding="utf-8")

Báo cáo được dựng hoàn toàn từ mô hình và bảng khuyến cáo trong mã nguồn, không gọi LLM.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any, Mapping

from . import __version__, config, guidelines, viz
from .explanation_engine import METHOD_LABELS, Explanation, plain_language
from .formatting import in_100, pct, relative_to_average, share_below, signed_pp, vi_number
from .prediction_engine import (
    BAND_GUIDANCE,
    BAND_HIGH,
    BAND_LABELS,
    BAND_LOW,
    BAND_MODERATE,
    BAND_ORDER,
    POPULATION_ALL,
    PredictionEngine,
    RiskAssessment,
)
from .schema import (
    ENVIRONMENT_FEATURES,
    FEATURE_NAMES,
    FEATURES,
    INDIVIDUAL_FEATURES,
    describe_profile,
    format_value,
    validate_profile,
)

TITLE = "Báo cáo ước tính nguy cơ đột quỵ"
DISCLAIMER = (
    "Đây là kết quả của một công cụ hỗ trợ sàng lọc, chỉ để tham khảo, **không phải chẩn đoán y khoa** và không thay "
    "thế bác sĩ. Nếu đột ngột **méo miệng, yếu tay chân một bên hoặc nói khó**, hãy gọi cấp cứu **115** ngay."
)
TIME_FRAME_NOTE = (
    "Con số không phải nguy cơ trong một khoảng thời gian cụ thể (chẳng hạn 10 năm tới): dữ liệu xây dựng mô hình "
    "chỉ ghi một người tự khai đã từng được bác sĩ cho biết bị đột quỵ hay chưa (tỉ lệ hiện mắc), không theo dõi "
    "ai để biết ca đột quỵ mới."
)
_DEV_YEARS = f"{min(config.DEV_YEARS)}–{max(config.DEV_YEARS)}"
LIMITATIONS = (
    f"Mô hình học từ khảo sát BRFSS {_DEV_YEARS} của CDC trên người trưởng thành ở Hoa Kỳ, ghép với số đo chất "
    "lượng không khí của EPA tại các vùng đô thị Hoa Kỳ. Mô hình chưa được kiểm định trên dữ liệu Việt Nam và "
    "chưa được thẩm định lâm sàng.",
    f"Dùng {len(FEATURE_NAMES)} thông tin: {len(INDIVIDUAL_FEATURES)} thông tin cá nhân theo lời tự khai (không có "
    f"trị số huyết áp, mỡ máu, rung nhĩ hay tiền sử gia đình) và {len(ENVIRONMENT_FEATURES)} số đo môi trường là "
    "trung bình của cả vùng, không phải mức phơi nhiễm của riêng từng người.",
    "Số đo môi trường ở Việt Nam thường vượt khoảng mô hình đã học từ các vùng đô thị Hoa Kỳ (ví dụ bụi mịn PM2.5 "
    f"{vi_number(FEATURES['pm25'].train_min, 1)}–{vi_number(FEATURES['pm25'].train_max, 1)} µg/m³); khi đó mô hình "
    "coi giá trị như ở mép khoảng và kết quả kém tin cậy hơn.",
    "Tác động của từng yếu tố mô tả cách mô hình tính ra con số, không chứng minh quan hệ nhân quả.",
    TIME_FRAME_NOTE,
)
# --- Bản cho người dùng (web doanh nghiệp): không có phần đánh giá kỹ thuật --------------------------
PLAIN_DISCLAIMER = (
    "Kết quả dùng để xếp thứ tự mời khám sau khám sức khỏe định kỳ, **không phải chẩn đoán y khoa** và không "
    "thay thế bác sĩ. Nếu đột ngột **méo miệng, yếu tay chân một bên hoặc nói khó**, hãy gọi cấp cứu **115** ngay."
)
SCREENING_ADVICE = {       # cùng lời với trang kết quả của web
    BAND_HIGH: "Mời khám chuyên sâu trước nhất trong đợt này.",
    BAND_MODERATE: "Mời khám chuyên sâu trong đợt này.",
    BAND_LOW: "Chưa ưu tiên mời khám chuyên sâu trong đợt này.",
}
PLAIN_NOTES = (     # mục đầu là câu về khung thời gian: web trích riêng mục này
    "Con số dùng để xếp thứ tự mời khám, không phải nguy cơ trong một khoảng thời gian cụ thể (chẳng hạn 10 năm tới).",
    f"Phần mềm dùng {len(FEATURE_NAMES)} thông tin về sức khỏe, lối sống và môi trường sống; không có trị số huyết "
    "áp, mỡ máu, rung nhĩ hay tiền sử gia đình.",
    "Phần mềm được xây dựng từ dữ liệu khảo sát người trưởng thành và chất lượng không khí ở Hoa Kỳ, chưa được kiểm "
    "chứng trên dữ liệu Việt Nam; số đo môi trường vượt khoảng phần mềm đã học thì kết quả kém tin cậy hơn.",
    "Việc khám và điều trị do bác sĩ quyết định.",
)
# --- Môi trường sống: lời dùng chung cho cả hai bản, nên không dùng từ kỹ thuật ----------------------
ENVIRONMENT_INTRO = (
    "Năm số đo mô tả không khí và khí hậu nơi sống, là trung bình của cả vùng chứ không phải mức phơi nhiễm của "
    "riêng người này. Ozone và nhiệt độ là biến bối cảnh: chỉ dùng để hiệu chỉnh theo vùng, không nêu thành lý do."
)
ENVIRONMENT_MISSING = "Không có số đo: phần mềm dùng mức ở giữa của dữ liệu đã học."


def _environment_remark(name: str, value: float) -> str:
    """Một số đo môi trường so với mốc khuyến cáo (WHO, EPA); biến bối cảnh thì nói rõ là bối cảnh."""
    if name in guidelines.PROXY_FEATURES:
        return f"{guidelines.STATUS_LABELS[guidelines.PROXY]}: dùng để hiệu chỉnh theo vùng, không coi là nguyên nhân."
    if name == "pm25":
        who, epa = f"{guidelines.PM25_WHO:g} µg/m³", f"{guidelines.PM25_EPA:g} µg/m³"
        if value >= guidelines.PM25_EPA:
            return f"Vượt chuẩn trung bình năm của Hoa Kỳ ({epa}) và mức khuyến nghị của WHO ({who})."
        if value >= guidelines.PM25_WHO:
            return f"Trên mức khuyến nghị của WHO ({who}), dưới chuẩn trung bình năm của Hoa Kỳ ({epa})."
        return f"Dưới mức khuyến nghị của WHO ({who})."
    if name == "no2":
        who = f"{vi_number(guidelines.NO2_WHO, 1)} ppb"
        if value >= guidelines.NO2_HIGH:
            return f"Từ gấp đôi mức khuyến nghị của WHO ({who}) trở lên."
        if value >= guidelines.NO2_WHO:
            return f"Trên mức khuyến nghị của WHO ({who})."
        return f"Dưới mức khuyến nghị của WHO ({who})."
    return "Tỉ lệ số ngày trong năm có chỉ số AQI trên 100 (không khí xấu cho nhóm nhạy cảm)."
_DIRECTIONS = {"increase": "Tăng nguy cơ", "decrease": "Giảm nguy cơ", "neutral": "Không đáng kể"}
_BAND_COLORS = {
    BAND_LOW: viz.STATUS["good"],
    BAND_MODERATE: viz.STATUS["warning"],
    BAND_HIGH: viz.STATUS["critical"],
}


def _vi_date(iso_date: str) -> str:
    """'2026-12-04' -> '04/12/2026' (giữ nguyên nếu không đúng dạng)."""
    parts = iso_date.split("-")
    return "/".join(reversed(parts)) if len(parts) == 3 else iso_date


def _inline(markdown: str) -> str:
    """Markdown một dòng (chỉ có **đậm**) -> HTML an toàn."""
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escape(markdown))


@dataclass(frozen=True)
class Report:
    profile: dict[str, Any]
    assessment: RiskAssessment
    explanation: Explanation
    thresholds: dict[str, float]
    band_rates: dict[str, float]
    model_label: str
    trained_on: str
    generated_at: datetime
    label: str = ""          # mã hồ sơ hoặc ghi chú tuỳ ý của người lập
    population: str = ""     # bộ ngưỡng theo quần thể, khi khác bộ gốc (ví dụ "Người đang đi làm")
    outside: Mapping[str, int] = field(default_factory=dict)       # đã từng đột quỵ, rung nhĩ (guidelines.OUTSIDE): mô hình không dùng, nhưng lời khuyên thì có

    # --- Nội dung dùng chung cho cả hai định dạng ------------------------------
    @property
    def filename_stem(self) -> str:
        return f"bao_cao_nguy_co_dot_quy_{self.generated_at:%Y%m%d_%H%M}"

    @property
    def byline(self) -> str:
        model = self.model_label + (f", huấn luyện {_vi_date(self.trained_on)}" if self.trained_on else "")
        parts = [f"Lập lúc {self.generated_at:%d/%m/%Y %H:%M}", f"Mô hình {model}",
                 f"Stroke Risk Explainer {__version__}"]
        if self.population:
            parts.insert(0, f"Ngưỡng cho {self.population.lower()}")
        if self.label:
            parts.insert(0, f"Hồ sơ: {self.label}")
        return " · ".join(parts)

    @property
    def facts(self) -> list[tuple[str, str]]:
        a = self.assessment
        rows = [
            ("Nguy cơ ước tính", f"{pct(a.probability)} - {in_100(a.probability)} có hồ sơ tương tự"),
            ("Nhóm nguy cơ", a.band_label),
            ("So với mức trung bình", f"{relative_to_average(a.ratio_to_average)} "
                                      f"(trung bình của quần thể tham chiếu: {pct(a.average_risk)})"),
            ("Vị trí trong quần thể tham chiếu", f"Cao hơn {share_below(a.percentile)}% số hồ sơ"),
        ]
        if a.band_observed_rate == a.band_observed_rate:      # không phải NaN
            rows.append((f"Thực tế ở nhóm \"{a.band_label}\"",
                         f"{pct(a.band_observed_rate)} số người trong nhóm này đã từng bị đột quỵ "
                         + (f"(đo trên {self.population.lower()} của dữ liệu kiểm định ngoài)" if self.population
                            else "(đo trên dữ liệu kiểm định ngoài)")))
        return rows

    @property
    def environment_rows(self) -> list[tuple[str, str, str]]:
        """(chỉ số, giá trị, nhận xét) của năm số đo môi trường: so với mốc khuyến cáo và khoảng mô hình đã học."""
        rows = []
        for name in ENVIRONMENT_FEATURES:
            feature, value = FEATURES[name], self.profile[name]
            if isinstance(value, float) and math.isnan(value):
                rows.append((feature.label, "Không có số đo", ENVIRONMENT_MISSING))
                continue
            remark = _environment_remark(name, value)
            if not feature.train_min <= value <= feature.train_max:
                learned = (f"{vi_number(feature.train_min, feature.decimals)}–"
                           f"{vi_number(feature.train_max, feature.decimals)} {feature.unit}")
                remark += (f" Nằm ngoài khoảng phần mềm đã học ({learned}): giá trị được coi như ở mép khoảng, kết "
                           "quả kém tin cậy hơn.")
            rows.append((feature.label, format_value(name, value), remark))
        return rows

    @property
    def band_rows(self) -> list[tuple[str, str, str, bool]]:
        """(nhóm, khoảng nguy cơ, tần suất thật, có phải nhóm của hồ sơ này không)."""
        low, high = self.thresholds["screening"], self.thresholds["high"]
        ranges = {
            BAND_LOW: f"dưới {pct(low)}",
            BAND_MODERATE: f"{pct(low)} đến dưới {pct(high)}",
            BAND_HIGH: f"từ {pct(high)}",
        }
        return [
            (BAND_LABELS[band], ranges[band],
             pct(float(self.band_rates[band])) if band in self.band_rates else "chưa có số liệu",
             band == self.assessment.band)
            for band in BAND_ORDER
        ]

    @property
    def advice(self) -> list[str]:
        """Yếu tố cần xử lý theo khuyến cáo, ở mọi nhóm nguy cơ (dựa vào hồ sơ, không dựa vào mô hình)."""
        return [f"**{state}:** {text}" for _, state, text in guidelines.action_items({**self.profile, **self.outside})]

    @property
    def caveats(self) -> list[str]:
        """Những chỗ mô hình đi ngược khuyến cáo y khoa ở hồ sơ này - người đọc cần biết."""
        return [
            f"**{c.label} ({c.value_text}):** ở yếu tố này mô hình đi ngược hiểu biết y khoa - hãy tin "
            f"khuyến cáo hơn mô hình. {guidelines.GUIDELINES[c.feature].summary}"
            for c in self.explanation.contributions
            if c.concordance == guidelines.INCONSISTENT
        ]

    @property
    def sources(self) -> list[tuple[str, str]]:
        seen: dict[str, str] = {}
        for guide in guidelines.GUIDELINES.values():
            if guide.url:
                seen.setdefault(guide.url, guide.source.split(";")[0].strip())   # một liên kết, một tên nguồn
        return [(source, url) for url, source in seen.items()]

    # --- Markdown --------------------------------------------------------------
    def to_markdown(self) -> str:
        title, body = BAND_GUIDANCE[self.assessment.band]
        lines = [f"# {TITLE}", "", f"*{self.byline}*", "", f"> **Lưu ý quan trọng.** {DISCLAIMER}", "",
                 "## Kết quả", ""]
        lines += [f"- **{name}:** {value}" for name, value in self.facts]
        lines += ["", f"**{title}.** {body}", "", "| Nhóm | Nguy cơ ước tính | Tỉ lệ đã từng đột quỵ | |",
                  "|---|---|---|---|"]
        lines += [f"| {name} | {span} | {rate} | {'← hồ sơ này' if current else ''} |"
                  for name, span, rate, current in self.band_rows]
        lines += ["", "## Hồ sơ đã nhập", "", "| Thông tin | Giá trị |", "|---|---|"]
        lines += [f"| {name} | {value} |" for name, value in describe_profile(self.profile).items()]
        lines += ["", "## Môi trường sống", "", ENVIRONMENT_INTRO, "", "| Chỉ số | Giá trị | Nhận xét |", "|---|---|---|"]
        lines += [f"| {name} | {value} | {remark} |" for name, value, remark in self.environment_rows]
        lines += ["", "## Vì sao mô hình đưa ra con số này", ""]
        lines += [text for line in plain_language(self.explanation) for text in (line, "")][:-1]
        lines += ["", "| Yếu tố | Giá trị | Tác động (điểm %) | Hướng | Đối chiếu khuyến cáo |",
                  "|---|---|---|---|---|"]
        lines += [
            f"| {c.label} | {c.value_text} | {signed_pp(c.contribution)} | {_DIRECTIONS[c.direction]} | "
            f"{guidelines.STATUS_LABELS[c.concordance]} |"
            for c in self.explanation.contributions
        ]
        lines += ["", f"Phương pháp: {METHOD_LABELS[self.explanation.method]}."]
        if self.caveats:
            lines += ["", "**Điểm cần thận trọng**", ""] + [f"- {item}" for item in self.caveats]
        if self.advice:
            lines += ["", "## Nên xử lý theo khuyến cáo", ""] + [f"- {item}" for item in self.advice]
        lines += ["", "## Giới hạn cần biết", ""] + [f"- {item}" for item in LIMITATIONS]
        lines += ["", "Nguồn khuyến cáo: " + "; ".join(f"[{name}]({url})" for name, url in self.sources) + "."]
        return "\n".join(lines) + "\n"

    # --- HTML ------------------------------------------------------------------
    def to_html(self, plain: bool = False) -> str:
        """``plain=True``: bản cho người dùng của web doanh nghiệp, bỏ bảng tác động, phương pháp và số kiểm thử."""
        a = self.assessment
        title, body = BAND_GUIDANCE[a.band]
        facts = "".join(f"<tr><th scope='row'>{escape(name)}</th><td>{escape(value)}</td></tr>"
                        for name, value in self.facts[2:])
        bands = "".join(
            f"<tr class='{'current' if current else ''}'><th scope='row'>{escape(name)}</th>"
            f"<td>{escape(span)}</td><td>{escape(rate)}</td><td>{'◀ hồ sơ này' if current else ''}</td></tr>"
            for name, span, rate, current in self.band_rows
        )
        profile = "".join(f"<tr><th scope='row'>{escape(name)}</th><td>{escape(value)}</td></tr>"
                          for name, value in describe_profile(self.profile).items())
        environment = "".join(
            f"<tr><th scope='row'>{escape(name)}</th><td>{escape(value)}</td><td>{escape(remark)}</td></tr>"
            for name, value, remark in self.environment_rows)
        largest = max((abs(c.contribution) for c in self.explanation.contributions), default=0.0) or 1.0
        factors = ""
        for c in self.explanation.contributions:
            width = abs(c.contribution) / largest * 50
            side = "inc" if c.contribution > 0 else "dec"
            bar = (f"<div class='fill {side}' style='width:{width:.1f}%'></div>"
                   if c.direction != "neutral" else "")
            factors += (
                f"<tr><th scope='row'>{escape(c.label)}</th><td>{escape(c.value_text)}</td>"
                f"<td class='num'>{escape(signed_pp(c.contribution))}</td>"
                f"<td class='bar'><div class='track'>{bar}</div></td>"
                f"<td>{_DIRECTIONS[c.direction]}</td>"
                f"<td>{escape(guidelines.STATUS_LABELS[c.concordance])}</td></tr>"
            )

        def bullet_list(items: list[str] | tuple[str, ...]) -> str:
            return "<ul>" + "".join(f"<li>{_inline(item)}</li>" for item in items) + "</ul>"

        caveats = f"<h3>Điểm cần thận trọng</h3>{bullet_list(self.caveats)}" if self.caveats else ""
        advice = (f"<section><h2>Nên xử lý theo khuyến cáo</h2>{bullet_list(self.advice)}</section>"
                  if self.advice else "")
        sources = "; ".join(f"<a href='{escape(url)}'>{escape(name)}</a>" for name, url in self.sources)
        summary = "".join(f"<p>{_inline(line)}</p>" for line in plain_language(self.explanation))
        head = f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{TITLE}</title>
<style>
:root {{ --ink: {viz.INK}; --muted: {viz.INK_MUTED}; --line: #e1e4e8; --band: {_BAND_COLORS[a.band]};
        --inc: {viz.DIVERGING_POS}; --dec: {viz.DIVERGING_NEG}; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: {viz.PAGE}; color: var(--ink); line-height: 1.55;
       font: 15px/1.55 system-ui, "Segoe UI", Roboto, Arial, sans-serif; }}
main {{ max-width: 860px; margin: 0 auto; padding: 36px 32px 48px; background: {viz.SURFACE}; }}
h1 {{ font-size: 26px; margin: 0 0 4px; }}
h2 {{ font-size: 18px; margin: 32px 0 10px; padding-bottom: 6px; border-bottom: 1px solid var(--line); }}
h3 {{ font-size: 15px; margin: 18px 0 6px; }}
p {{ margin: 6px 0; }}
.byline, .muted {{ color: var(--muted); font-size: 13px; }}
.callout {{ margin: 18px 0 0; padding: 12px 16px; border: 1px solid var(--line);
           border-left: 4px solid {viz.STATUS["warning"]}; border-radius: 4px; }}
.hero {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 18px; margin: 4px 0 2px; }}
.hero .number {{ font-size: 52px; font-weight: 700; line-height: 1.1; }}
.band {{ display: inline-flex; align-items: center; gap: 8px; margin: 6px 0 2px; padding: 4px 12px 4px 10px;
        border: 1px solid var(--line); border-left: 6px solid var(--band); border-radius: 4px; }}
.care {{ margin: 14px 0; padding: 12px 16px; border: 1px solid var(--line);
        border-left: 4px solid var(--band); border-radius: 4px; }}
.care h3 {{ margin: 0 0 4px; }}
table {{ width: 100%; border-collapse: collapse; margin: 8px 0; font-size: 14px; }}
th, td {{ text-align: left; padding: 7px 10px; border-bottom: 1px solid var(--line); vertical-align: middle; }}
thead th {{ color: var(--muted); font-weight: 600; font-size: 13px; }}
tbody th {{ font-weight: 600; }}
td.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
tr.current {{ background: #f4f6f8; }}
.track {{ position: relative; width: 150px; height: 12px; }}
.track::before {{ content: ""; position: absolute; left: 50%; top: -2px; bottom: -2px; width: 1px;
                 background: {viz.AXIS}; }}
.fill {{ position: absolute; top: 1px; height: 10px; }}
.fill.inc {{ left: 50%; background: var(--inc); border-radius: 0 4px 4px 0; }}
.fill.dec {{ right: 50%; background: var(--dec); border-radius: 4px 0 0 4px; }}
ul {{ margin: 6px 0; padding-left: 22px; }}
li {{ margin: 4px 0; }}
a {{ color: {viz.SEQUENTIAL_BLUE[5]}; }}
button {{ font: inherit; padding: 6px 14px; border: 1px solid var(--line); border-radius: 4px;
         background: {viz.SURFACE}; cursor: pointer; }}
footer {{ margin-top: 32px; padding-top: 12px; border-top: 1px solid var(--line); }}
.scroll {{ overflow-x: auto; }}
@media (max-width: 640px) {{
  main {{ padding: 20px 16px 32px; }}
  .hero .number {{ font-size: 40px; }}
  th, td {{ padding: 6px 6px; }}
  .bar {{ display: none; }}   /* màn hình hẹp: cột chữ "Hướng" và con số đã đủ thông tin */
}}
@media print {{
  body {{ background: #fff; }}
  main {{ max-width: none; padding: 0; }}
  .no-print {{ display: none; }}
  h2 {{ break-after: avoid; }}
  tr, .care, .callout {{ break-inside: avoid; }}
  * {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
}}
</style>
</head>
<body>
<main>
"""
        if plain:
            return head + self._plain_body() + "</main>" + chr(10) + "</body>" + chr(10) + "</html>" + chr(10)
        return head + f"""<header>
<h1>{TITLE}</h1>
<p class="byline">{escape(self.byline)}</p>
<p class="no-print"><button type="button" onclick="window.print()">In hoặc lưu thành PDF</button></p>
<div class="callout" role="note"><strong>Lưu ý quan trọng.</strong> {_inline(DISCLAIMER)}</div>
</header>

<section>
<h2>Kết quả</h2>
<div class="hero"><span class="number">{pct(a.probability)}</span>
<span>Trong 100 người có hồ sơ tương tự, mô hình ước tính
<strong>{escape(in_100(a.probability).replace(" trong 100 người", ""))} người</strong> đã từng bị đột quỵ.</span></div>
<p class="muted">{escape(TIME_FRAME_NOTE)}</p>
<p class="band">Nhóm nguy cơ: <strong>{escape(a.band_label)}</strong></p>
<div class="care"><h3>{escape(title)}</h3><p>{escape(body)}</p></div>
<table><tbody>{facts}</tbody></table>
<h3>Ba nhóm nguy cơ</h3>
<table><thead><tr><th>Nhóm</th><th>Nguy cơ ước tính</th><th>Tỉ lệ đã từng đột quỵ (dữ liệu kiểm định ngoài)</th><th></th></tr></thead>
<tbody>{bands}</tbody></table>
</section>

<section>
<h2>Hồ sơ đã nhập</h2>
<table><tbody>{profile}</tbody></table>
</section>

<section>
<h2>Môi trường sống</h2>
<p class="muted">{escape(ENVIRONMENT_INTRO)}</p>
<div class="scroll"><table><thead><tr><th>Chỉ số</th><th>Giá trị</th><th>Nhận xét</th></tr></thead>
<tbody>{environment}</tbody></table></div>
</section>

<section>
<h2>Vì sao mô hình đưa ra con số này</h2>
{summary}
<div class="scroll"><table><thead><tr><th>Yếu tố</th><th>Giá trị</th><th>Tác động (điểm %)</th>
<th class="bar">So với mức trung bình</th><th>Hướng</th><th>Đối chiếu khuyến cáo</th></tr></thead>
<tbody>{factors}</tbody></table></div>
<p class="muted">Thanh hướng sang phải (đỏ): yếu tố đẩy nguy cơ lên. Thanh hướng sang trái (xanh): yếu tố kéo
nguy cơ xuống. Phương pháp: {escape(METHOD_LABELS[self.explanation.method])}.</p>
{caveats}
</section>

{advice}

<section>
<h2>Giới hạn cần biết</h2>
{bullet_list(LIMITATIONS)}
</section>

<footer class="muted">Nguồn khuyến cáo: {sources}.</footer>
</main>
</body>
</html>
"""


def _plain_body(self: Report) -> str:
    a = self.assessment
    low, high = self.thresholds["screening"], self.thresholds["high"]
    spans = {BAND_LOW: f"dưới {pct(low)}", BAND_MODERATE: f"{pct(low)} đến dưới {pct(high)}",
             BAND_HIGH: f"từ {pct(high)}"}
    bands = "".join(
        f"<tr class='{'current' if band == a.band else ''}'><th scope='row'>{escape(BAND_LABELS[band])}</th>"
        f"<td>{escape(spans[band])}</td><td>{escape(SCREENING_ADVICE[band])}</td>"
        f"<td>{'◀ hồ sơ này' if band == a.band else ''}</td></tr>"
        for band in reversed(BAND_ORDER)
    )
    profile = "".join(f"<tr><th scope='row'>{escape(name)}</th><td>{escape(value)}</td></tr>"
                      for name, value in describe_profile(self.profile).items())
    environment = "".join(
        f"<tr><th scope='row'>{escape(name)}</th><td>{escape(value)}</td><td>{escape(remark)}</td></tr>"
        for name, value, remark in self.environment_rows)

    def names(items: list[Any]) -> str:
        return "<ul>" + "".join(f"<li>{escape(c.label)} ({escape(c.value_text)})</li>" for c in items[:5]) + "</ul>"

    up, down = self.explanation.reasons_up, self.explanation.reasons_down
    reasons = ((f"<h3>Đẩy nguy cơ lên</h3>{names(up)}" if up else "")
               + (f"<h3>Kéo nguy cơ xuống</h3>{names(down)}" if down else "")
               or "<p>Không có yếu tố nổi bật để nêu.</p>")
    advice = ("<ul>" + "".join(f"<li>{_inline(item)}</li>" for item in self.advice) + "</ul>" if self.advice else
              "<p>Trong các thông tin đã dùng, không có yếu tố kiểm soát được nào cần xử lý thêm (huyết áp, mỡ "
              "máu, đường huyết, bệnh tim, bệnh thận, hút thuốc, rượu bia, vận động, cân nặng, bụi mịn).</p>")
    byline = " · ".join(([f"Hồ sơ: {self.label}"] if self.label else [])
                        + ([f"Ngưỡng cho {self.population.lower()}"] if self.population else [])
                        + [f"Lập lúc {self.generated_at:%d/%m/%Y %H:%M}"])
    sources = "; ".join(f"<a href='{escape(url)}'>{escape(name)}</a>" for name, url in self.sources)
    notes = "".join(f"<li>{escape(item)}</li>" for item in PLAIN_NOTES)
    return f"""<header>
<h1>{TITLE}</h1>
<p class="byline">{escape(byline)}</p>
<p class="no-print"><button type="button" onclick="window.print()">In hoặc lưu thành PDF</button></p>
<div class="callout" role="note"><strong>Lưu ý quan trọng.</strong> {_inline(PLAIN_DISCLAIMER)}</div>
</header>

<section>
<h2>Kết quả</h2>
<div class="hero"><span class="number">{pct(a.probability)}</span>
<span>Nguy cơ đột quỵ ước tính. Cao hơn <strong>{share_below(a.percentile)}%</strong> hồ sơ mẫu của phần mềm.</span></div>
<p class="band">Nhóm nguy cơ: <strong>{escape(a.band_label)}</strong></p>
<div class="care"><h3>Gợi ý</h3><p>{escape(SCREENING_ADVICE[a.band])}</p></div>
<h3>Ba nhóm nguy cơ</h3>
<table><thead><tr><th>Nhóm</th><th>Nguy cơ ước tính</th><th>Gợi ý</th><th></th></tr></thead>
<tbody>{bands}</tbody></table>
</section>

<section>
<h2>Nên xử lý theo khuyến cáo</h2>
{advice}
</section>

<section>
<h2>Vì sao ra con số này</h2>
<p class="muted">Xếp từ yếu tố ảnh hưởng nhiều nhất. Chỉ nêu yếu tố đúng với hiểu biết y khoa.</p>
{reasons}
</section>

<section>
<h2>Thông tin đã dùng</h2>
<table><tbody>{profile}</tbody></table>
</section>

<section>
<h2>Môi trường sống</h2>
<p class="muted">{escape(ENVIRONMENT_INTRO)}</p>
<div class="scroll"><table><thead><tr><th>Chỉ số</th><th>Giá trị</th><th>Nhận xét</th></tr></thead>
<tbody>{environment}</tbody></table></div>
</section>

<section>
<h2>Lưu ý khi đọc</h2>
<ul>{notes}</ul>
</section>

<footer class="muted">Nguồn khuyến cáo: {sources}.</footer>
"""


Report._plain_body = _plain_body  # type: ignore[attr-defined]


def build_report(
    engine: PredictionEngine,
    profile: Mapping[str, Any],
    *,
    assessment: RiskAssessment | None = None,
    explanation: Explanation | None = None,
    label: str = "",
    now: datetime | None = None,
    outside: Mapping[str, int] | None = None,
) -> Report:
    """Gom mọi thứ cần cho báo cáo; tính lại kết quả nếu chưa được truyền vào."""
    profile = validate_profile(profile)
    return Report(
        profile=profile,
        assessment=assessment or engine.assess(profile),
        explanation=explanation or engine.explain(profile),
        thresholds=dict(engine.thresholds),
        band_rates=dict(engine.band_rates),
        model_label=str(engine.metadata.get("model_label", "không rõ")),
        trained_on=str(engine.metadata.get("trained_on", "")),
        generated_at=now or datetime.now(),
        label=label.strip(),
        population="" if engine.population == POPULATION_ALL else engine.population_label,
        outside=dict(outside or {}),
    )


def write_report(report: Report, path: str | Path) -> Path:
    """Ghi báo cáo ra ``path``; định dạng theo phần mở rộng (.html hoặc .md)."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in (".html", ".htm"):
        text = report.to_html()
    elif suffix == ".md":
        text = report.to_markdown()
    else:
        raise ValueError(f"Tệp báo cáo phải có đuôi .html hoặc .md, nhận được: '{path.name}'.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
