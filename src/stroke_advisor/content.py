"""Nội dung giải thích công cụ cho người dùng và doanh nghiệp: hiệu quả, cách ứng dụng, nguồn.

Mọi con số đều lấy từ metadata của mô hình đang chạy (đo trên dữ liệu kiểm định ngoài năm 2025), không viết
cứng, để huấn luyện lại thì lời giới thiệu tự khớp với mô hình mới.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .formatting import pct, vi_number
from .prediction_engine import BAND_HIGH, POPULATION_ALL, POPULATION_EMPLOYED, POPULATION_LABELS


@dataclass(frozen=True)
class ScreeningFacts:
    """Hiệu quả của ngưỡng sàng lọc trên dữ liệu kiểm định ngoài, viết được thành câu cho người không chuyên."""

    n_test: int
    strokes: int
    caught: int
    flagged_share: float        # tỉ lệ số người bị gắn cờ (vượt ngưỡng sàng lọc)
    flagged_per_stroke: float   # số người được mời khám cho mỗi ca đột quỵ thật
    random_caught: float        # số ca bắt được nếu chọn ngẫu nhiên cùng số người
    high_share: float | None    # tỉ lệ người thuộc nhóm Cao
    high_strokes: int | None    # số ca đột quỵ nằm trong nhóm Cao
    recall_ci: tuple[float, float]      # khoảng tin cậy 95% của tỉ lệ ca được tìm ra
    precision_ci: tuple[float, float]   # khoảng tin cậy 95% của tỉ lệ người bị gắn cờ thật sự bị đột quỵ

    @property
    def per_stroke_range(self) -> tuple[float, float]:
        """Số người được mời cho mỗi ca thật, ứng với hai đầu khoảng tin cậy của precision."""
        low, high = self.precision_ci
        return (1 / high if high else float("nan"), 1 / low if low else float("nan"))


@dataclass(frozen=True)
class AgeFacts:
    """Hiệu quả tại ngưỡng sàng lọc ở người trẻ và người cao tuổi (đo trên dữ liệu kiểm định ngoài)."""

    cut: int
    under_caught: int
    under_strokes: int
    over_caught: int
    over_strokes: int

    @property
    def under_share(self) -> float:
        return self.under_caught / self.under_strokes if self.under_strokes else float("nan")

    @property
    def over_share(self) -> float:
        return self.over_caught / self.over_strokes if self.over_strokes else float("nan")


def age_facts(meta: dict[str, Any], split: dict[str, Any] | None = None) -> AgeFacts | None:
    split = split or meta.get("test_by_age")
    if not split:
        return None
    under, over = split["groups"]
    return AgeFacts(cut=int(split["cut"]), under_caught=under["caught"], under_strokes=under["strokes"],
                    over_caught=over["caught"], over_strokes=over["strokes"])


def young_low_note(meta: dict[str, Any], age: float | None = None, split: dict[str, Any] | None = None,
                   among: str = "") -> str:
    """Câu cảnh báo cho kết quả Thấp ở người trẻ; rỗng nếu không áp dụng hoặc mô hình chưa ghi số liệu theo tuổi.

    ``age`` bỏ trống: câu chung (trang giới thiệu). Chỉ cảnh báo khi phần mềm thật sự tìm ca ở người trẻ kém hơn
    rõ rệt so với người lớn tuổi. ``split`` (kèm ``among``): số đo trên đúng quần thể của bộ ngưỡng đang dùng, thay cho
    số chung mà mô hình ghi sẵn.
    """
    facts = age_facts(meta, split)
    if facts is None or (age is not None and age >= facts.cut) or not facts.under_strokes:
        return ""
    if not facts.under_share < facts.over_share - 0.1:
        return ""
    return (f"Với người dưới {facts.cut} tuổi, phần mềm chỉ tìm ra {vi_number(facts.under_caught, 0)}/"
            f"{vi_number(facts.under_strokes, 0)} ca đột quỵ ({pct(facts.under_share, 0)}) khi thử lại"
            f"{' trên ' + among if among else ''}, so với "
            f"{pct(facts.over_share, 0)} ở người từ {facts.cut} tuổi - nên nhóm Thấp ở tuổi này không có nghĩa là an toàn.")


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Khoảng tin cậy Wilson cho một tỉ lệ; đúng cả khi mẫu nhỏ."""
    if total <= 0:
        return float("nan"), float("nan")
    share = successes / total
    centre = (share + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return max(0.0, centre - half), min(1.0, centre + half)


def ci_text(interval: tuple[float, float]) -> str:
    """(0,67; 0,888) -> '67-89%'; khoảng hẹp hơn 2 điểm % thì giữ một chữ số thập phân."""
    low, high = interval
    digits = 0 if (high - low) >= 0.02 else 1
    return f"{vi_number(low * 100, digits)}-{vi_number(high * 100, digits)}%"


def screening_facts(meta: dict[str, Any]) -> ScreeningFacts | None:
    at = meta.get("test_at_screening")
    if not at:
        return None
    strokes = at["tp"] + at["fn"]
    flagged = at["tp"] + at["fp"]
    high = next((band for band in meta.get("bands", []) if band["band"] == BAND_HIGH), None)
    return ScreeningFacts(
        n_test=int(meta["n_test"]), strokes=strokes, caught=at["tp"], flagged_share=at["flagged_share"],
        flagged_per_stroke=flagged / at["tp"] if at["tp"] else float("nan"),
        random_caught=strokes * at["flagged_share"],
        high_share=high["share_of_people"] if high else None, high_strokes=high["strokes"] if high else None,
        recall_ci=wilson_interval(at["tp"], strokes), precision_ci=wilson_interval(at["tp"], flagged),
    )


def simple_fraction(share: float) -> str:
    """0,275 -> 'khoảng 1/4': phân số 1/n gần nhất để người không chuyên hình dung."""
    denominator = min(range(2, 11), key=lambda n: abs(share - 1 / n))
    return f"khoảng 1/{denominator}"


def priority_facts(meta: dict[str, Any]) -> list[dict[str, Any]]:
    """Bảng ưu tiên rút gọn: mời 10% / 20% / 30% người nguy cơ cao nhất thì tìm ra bao nhiêu phần số ca."""
    rows = []
    for group in meta.get("gains", []):
        share = round(group["share_of_people"], 2)
        if share in (0.1, 0.2, 0.3):
            rows.append({"share": share, "share_text": pct(share, 0),
                         "captured": group["cumulative_share_of_strokes"],
                         "captured_text": pct(group["cumulative_share_of_strokes"], 0),
                         "lift": group["cumulative_lift"], "lift_text": vi_number(group["cumulative_lift"], 1)})
    return rows


def plain_effect(meta: dict[str, Any]) -> str:
    """Hiệu quả sàng lọc bằng lời thường; rỗng nếu mô hình chưa ghi số liệu."""
    facts = screening_facts(meta)
    if facts is None or not facts.strokes:
        return ""
    per = round(facts.flagged_per_stroke)
    return (f"Trên {vi_number(facts.n_test, 0)} hồ sơ thử lại có {vi_number(facts.strokes, 0)} người từng đột quỵ. "
            f"Mời {simple_fraction(facts.flagged_share)} danh sách ({pct(facts.flagged_share, 0)} số người) thì tìm "
            f"ra {vi_number(facts.caught, 0)} người; chọn ngẫu nhiên cùng số người chỉ tìm được khoảng "
            f"{vi_number(round(facts.random_caught), 0)}. Cứ khoảng {per} người được mời thì 1 người thật sự từng "
            f"đột quỵ; {per - 1} người còn lại là cái giá để không bỏ sót.")


def business_effect(meta: dict[str, Any]) -> str:
    """Hiệu quả kỳ vọng và cái giá phải trả, viết bằng lời (HTML)."""
    facts = screening_facts(meta)
    if facts is None:
        return ""
    high = ""
    if facts.high_share is not None:
        high = (f" Riêng nhóm Cao chỉ chiếm {pct(facts.high_share, 0)} danh sách nhưng chứa "
                f"{vi_number(facts.high_strokes, 0)}/{vi_number(facts.strokes, 0)} ca.")
    return (
        f"<strong>Hiệu quả trên {vi_number(facts.n_test, 0)} hồ sơ năm {meta.get('test_year', '')} mô hình chưa từng "
        f"thấy:</strong> mời khám những người vượt ngưỡng sàng lọc ({pct(facts.flagged_share, 0)} danh sách) thì tìm "
        f"ra {vi_number(facts.caught, 0)}/{vi_number(facts.strokes, 0)} người từng đột quỵ; chọn ngẫu nhiên cùng số "
        f"người chỉ tìm ra khoảng {vi_number(facts.random_caught, 0)}.{high} "
        f"Cái giá: cứ khoảng {vi_number(facts.flagged_per_stroke, 0)} người được mời mới có 1 người thật sự từng đột "
        "quỵ - chấp nhận mời dư để không bỏ sót. "
        f"Với độ tin cậy 95%, tỉ lệ ca được tìm ra nằm trong khoảng {ci_text(facts.recall_ci)}. "
        "Dữ liệu huấn luyện là khảo sát người trưởng thành ở các vùng đô thị Hoa Kỳ, chưa kiểm định trên người Việt "
        "Nam: cần bác sĩ thẩm định trước khi dùng chính thức."
    )


# --- Bộ ngưỡng theo quần thể ----------------------------------------------------------------------
def _per_case(precision: float) -> str:
    return vi_number(round(1 / precision), 0) if precision > 0 else "?"


def population_choices(meta: dict[str, Any]) -> list[dict[str, str]]:
    """Các bộ ngưỡng chọn được khi tạo đợt khám, bộ khuyên dùng đứng đầu; rỗng nếu engine chưa có bộ theo quần thể.

    Hiệu quả của cả hai bộ được đo trên cùng một nhóm người - người đang đi làm năm kiểm định ngoài - để người
    chọn so được trực tiếp.
    """
    sets = meta.get("threshold_sets") or {}
    employed, general = sets.get(POPULATION_EMPLOYED), sets.get(POPULATION_ALL)
    if not employed or not general:
        return []
    year = meta.get("test_year", "")
    mine, old = employed["test"], employed["test_with_general"]
    return [
        {"key": POPULATION_EMPLOYED, "label": POPULATION_LABELS[POPULATION_EMPLOYED], "recommended": "1",
         "cuts": f"Mời khám từ {pct(employed['screening'])}, nhóm Cao từ {pct(employed['high'])}.",
         "effect": (f"Thử trên {vi_number(mine['n'], 0)} người đang đi làm năm {year}: tìm ra "
                    f"{pct(mine['recall'], 0)} số người từng đột quỵ, phải mời {pct(mine['invite_share'], 0)} danh "
                    f"sách; cứ khoảng {_per_case(mine['precision'])} người được mời có 1 người từng đột quỵ.")},
        {"key": POPULATION_ALL, "label": POPULATION_LABELS[POPULATION_ALL], "recommended": "",
         "cuts": f"Mời khám từ {pct(general['screening'])}, nhóm Cao từ {pct(general['high'])}.",
         "effect": (f"Cùng những người đó: chỉ tìm ra {pct(old['recall'], 0)} số người từng đột quỵ, mời "
                    f"{pct(old['invite_share'], 0)} danh sách. Hợp khi danh sách gồm cả người đã nghỉ hưu hoặc "
                    "không đi làm.")},
    ]


def population_note(meta: dict[str, Any], population: str) -> str:
    """Một câu cho trang đợt khám và tệp xuất: đợt dùng bộ ngưỡng nào và bộ đó làm được gì."""
    sets = meta.get("threshold_sets") or {}
    chosen = sets.get(population)
    if population == POPULATION_EMPLOYED and chosen:
        mine = chosen["test"]
        return (f"Ngưỡng cho người đang đi làm: mời khám từ {pct(chosen['screening'])}, nhóm Cao từ "
                f"{pct(chosen['high'])}. Thử trên người đang đi làm năm {meta.get('test_year', '')}, bộ ngưỡng này tìm "
                f"ra {pct(mine['recall'], 0)} số người từng đột quỵ khi mời {pct(mine['invite_share'], 0)} danh sách.")
    employed = sets.get(POPULATION_EMPLOYED)
    text = "Ngưỡng chung cho mọi người trưởng thành"
    if chosen:
        text += f": mời khám từ {pct(chosen['screening'])}, nhóm Cao từ {pct(chosen['high'])}"
    if employed:
        text += (f". Với người đang đi làm, bộ ngưỡng này chỉ tìm ra khoảng "
                 f"{pct(employed['test_with_general']['recall'], 0)} số người từng đột quỵ")
    return text + "."


@dataclass(frozen=True)
class StrokeFactor:
    """Một trong mười yếu tố thay đổi được của nghiên cứu INTERSTROKE."""

    label: str
    share: float                    # phần nguy cơ của cả dân số gắn với yếu tố này (%); các phần chồng lên nhau
    features: tuple[str, ...]       # thông tin tương ứng mà phần mềm xét; rỗng là chưa xét
    icon: str                       # nét vẽ trong ô 24 x 24


# Con số chép đúng phần tóm tắt của bài báo (đã đối chiếu lại ngày 26/12/2026).
STROKE_FACTORS: tuple[StrokeFactor, ...] = (
    StrokeFactor("Huyết áp cao", 47.9, ("hypertension",), "M2.5 12.5h4l2.2-6 4.2 12 2.6-8 1.4 2h4.6"),
    StrokeFactor("Ít vận động", 35.8, ("physical_activity",), "M3 9.5v5M6.5 7v10M17.5 7v10M21 9.5v5M6.5 12h11"),
    StrokeFactor("Mỡ máu cao", 26.8, ("high_cholesterol",), "M12 3.2c3.8 4.6 5.8 7.7 5.8 10.8a5.8 5.8 0 0 1-11.6 0c0-3.1 2-6.2 5.8-10.8z"),
    StrokeFactor("Ăn uống", 23.2, (), "M7 3v18M4.5 3v4.5a2.5 2.5 0 0 0 5 0V3M17 21V3c-2.3 1.2-3.5 4-3.5 8.5H17"),
    StrokeFactor("Béo bụng", 18.6, ("bmi",), "M4.5 4h15v16h-15zM8 10.5a5.6 5.6 0 0 1 8 0M12 11l1.8-2.6"),
    StrokeFactor("Căng thẳng, trầm cảm", 17.4, ("depression",), "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18zM8.5 16.2c1.6-2 5.4-2 7 0M9 9.8v.1M15 9.8v.1"),
    StrokeFactor("Hút thuốc", 12.4, ("smoking_status",), "M3 15h13v4H3zM19 15v4M22 15v4M19 11.5c0-2.4-2.6-2-2.6-4.3 0-1.5 1-2.2 1-3.7M22 11.5c0-1.7-.6-2.6-1.5-3.2"),
    StrokeFactor("Bệnh tim", 9.1, ("heart_attack", "coronary_disease"), "M12 20.3S4 15.6 4 9.7a4.2 4.2 0 0 1 8-1.9 4.2 4.2 0 0 1 8 1.9c0 5.9-8 10.6-8 10.6z"),
    StrokeFactor("Rượu bia", 5.8, ("heavy_drinking",), "M6.5 3.5h11l-1 7.5a4.5 4.5 0 0 1-9 0zM12 15.5V20.5M8 20.5h8"),
    StrokeFactor("Đái tháo đường", 3.9, ("diabetes",), "M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9zM12 8.5v7M8.5 12h7"),
)
# (điều được nêu, nguồn, đường dẫn)
STROKE_FACTS: tuple[tuple[str, str, str], ...] = (
    ("Mười yếu tố gắn với 90,7% nguy cơ đột quỵ của cả dân số, riêng Đông Nam Á là 97,4%. Nghiên cứu so 26.919 người ở 32 nước; phần "
     "của các yếu tố chồng lên nhau, nên cộng lại quá 100%.", "INTERSTROKE, Lancet 2016;388:761-775",
     "https://doi.org/10.1016/S0140-6736(16)30506-2"),
    ("Hạ huyết áp tâm thu 10 mmHg thì nguy cơ đột quỵ còn 0,73 lần (khoảng tin cậy 95%: 0,68 đến 0,77), gộp từ các thử nghiệm điều "
     "trị. Mức hạ và cách điều trị ở từng người do bác sĩ quyết định.", "Ettehad và cộng sự, Lancet 2016;387:957-967",
     "https://doi.org/10.1016/S0140-6736(15)01225-8"),
)


# (nhóm, [(tên nguồn, đường dẫn, dùng vào việc gì)])
SOURCES: list[tuple[str, list[tuple[str, str, str]]]] = [
    ("Dữ liệu", [
        ("CDC - SMART: BRFSS City and County Data (2019, 2021, 2023, 2025)",
         "https://www.cdc.gov/brfss/smart/Smart_data.htm",
         "Hồ sơ sức khỏe của hơn 810.000 người trưởng thành tại các vùng đô thị Hoa Kỳ; phần mềm học từ ba năm đầu "
         "và được thử lại trên toàn bộ năm 2025."),
        ("US EPA - AirData (Air Quality System), 2016-2024",
         "https://aqs.epa.gov/aqsweb/airdata/download_files.html",
         "Bụi mịn PM2.5, ozone, NO2, nhiệt độ và số ngày AQI xấu của từng vùng đô thị, trung bình 3 năm trước khảo sát."),
    ]),
    ("Khuyến cáo y khoa dùng để đối chiếu", [
        ("AHA/ASA 2024 - Guideline for the Primary Prevention of Stroke",
         "https://www.ahajournals.org/doi/10.1161/STR.0000000000000475",
         "Tăng huyết áp, mỡ máu, đái tháo đường, hút thuốc, rượu bia, vận động, BMI."),
        ("CDC - Risk Factors for Stroke", "https://www.cdc.gov/stroke/risk-factors/index.html",
         "Tuổi, giới tính, bệnh tim mạch."),
        ("WHO - Global Air Quality Guidelines 2021", "https://www.who.int/publications/i/item/9789240034228",
         "Mốc an toàn của PM2.5 và NO2."),
        ("AHA 2020 - Personal-Level Protective Actions Against Particulate Matter Air Pollution Exposure",
         "https://www.ahajournals.org/doi/10.1161/CIR.0000000000000931",
         "Việc cá nhân và nơi làm việc có thể làm để giảm phơi nhiễm bụi mịn."),
        ("Yuan và cs. (2019) - Long-term exposure to PM2.5 and stroke: a systematic review and meta-analysis "
         "of cohort studies, Environmental Research",
         "https://pubmed.ncbi.nlm.nih.gov/31326714/",
         "Tổng hợp các nghiên cứu thuần tập: nguy cơ đột quỵ tăng khoảng 11% cho mỗi 5 µg/m³ bụi mịn PM2.5 dài hạn."),
        ("Alexeeff và cs. (2021) - Long-Term PM2.5 Exposure and Risks of Ischemic Heart Disease and Stroke "
         "Events: Review and Meta-Analysis, JAHA",
         "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7955467/",
         "Phân tích gộp độc lập, cùng kết luận về chiều và cỡ tác động của bụi mịn lên đột quỵ."),
        ("WHO - Obesity and overweight", "https://www.who.int/news-room/fact-sheets/detail/obesity-and-overweight",
         "Phân loại BMI."),
    ]),
    ("Phương pháp", [
        ("Ke và cs. (2017) - LightGBM, NeurIPS",
         "https://papers.nips.cc/paper/6907-lightgbm-a-highly-efficient-gradient-boosting-decision-tree",
         "Mô hình ước tính nguy cơ."),
        ("Gorishniy và cs. (2021) - Revisiting Deep Learning Models for Tabular Data, NeurIPS",
         "https://arxiv.org/abs/2106.11959", "FT-Transformer: mô hình học sâu đối chứng."),
        ("Lundberg, Lee (2017) - SHAP, NeurIPS",
         "https://papers.nips.cc/paper/7062-a-unified-approach-to-interpreting-model-predictions",
         "Giải thích từng yếu tố đóng góp bao nhiêu vào con số."),
        ("Vickers, Elkin (2006) - Decision Curve Analysis, Medical Decision Making",
         "https://doi.org/10.1177/0272989X06295361", "Đánh giá lợi ích ròng của việc dùng mô hình để ra quyết định."),
        ("Ribeiro và cs. (2016) - LIME, KDD", "https://doi.org/10.1145/2939672.2939778",
         "Phương pháp độc lập thứ nhất để kiểm tra chéo lời giải thích."),
        ("Ribeiro và cs. (2018) - Anchors, AAAI", "https://doi.org/10.1609/aaai.v32i1.11491",
         "Phương pháp độc lập thứ hai: luật NẾU-THÌ giữ nguyên quyết định sàng lọc."),
        ("Collins và cs. (2024) - TRIPOD+AI, BMJ", "https://www.bmj.com/content/385/bmj-2023-078378",
         "Chuẩn báo cáo mô hình dự đoán lâm sàng; thẻ mô hình viết theo chuẩn này."),
        ("Collins và cs. (2016) - cỡ mẫu khi kiểm chứng mô hình, Statistics in Medicine", "https://doi.org/10.1002/sim.6787",
         "Cần ít nhất 100 ca, tốt nhất từ 200, mới kết luận khi thử ở nơi khác."),
        ("Vergouwe và cs. (2005) - cỡ mẫu khi kiểm chứng mô hình, Journal of Clinical Epidemiology", "https://doi.org/10.1016/j.jclinepi.2004.06.017",
         "Cùng mốc 100 ca."),
        ("Agresti, Min (2005) - khoảng tin cậy cho hai tỉ lệ so cặp, Statistics in Medicine", "https://doi.org/10.1002/sim.1781",
         "So hai cách xếp trên chính những người từng đột quỵ."),
        ("DeLong và cs. (1988) - so sánh AUC, Biometrics", "https://doi.org/10.2307/2531595", "Khoảng tin cậy của AUC khi tự chấm trên danh sách."),
    ]),
]


# Bệnh nền và lối sống bất lợi: thông tin -> (tên gọn, giá trị khi có, giá trị khi không). Là các nút bấm của hai biểu mẫu nhập hồ
# sơ (trang giới thiệu và ứng dụng), và là tên của lý do trên thẻ một người.
CHIPS: dict[str, tuple[str, Any, Any]] = {
    "hypertension": ("tăng huyết áp", 1, 0), "high_cholesterol": ("mỡ máu cao", "yes", "no"),
    "diabetes": ("đái tháo đường", "yes", "no"), "smoking_status": ("đang hút thuốc", "smokes", "never smoked"),
    "heart_attack": ("từng nhồi máu cơ tim", 1, 0), "coronary_disease": ("bệnh mạch vành", 1, 0),
    "kidney_disease": ("bệnh thận mạn", 1, 0), "copd": ("phổi tắc nghẽn mạn", 1, 0), "depression": ("trầm cảm", 1, 0),
    "physical_activity": ("ít vận động", "no", "yes"), "heavy_drinking": ("uống nhiều rượu bia", "yes", "no"),
}
