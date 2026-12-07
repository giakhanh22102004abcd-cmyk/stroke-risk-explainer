"""Nội dung giải thích công cụ cho người dùng và doanh nghiệp: đầu vào, đầu ra, cách ứng dụng, nguồn.

Mọi con số đều lấy từ metadata của mô hình đang chạy (đo trên tập kiểm thử), không viết cứng, để
huấn luyện lại thì lời giới thiệu tự khớp với mô hình mới. Danh sách nguồn lấy từ
docs/04_tai_lieu_tham_khao.md.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .. import batch
from ..formatting import pct, vi_number
from ..prediction_engine import BAND_HIGH


@dataclass(frozen=True)
class ScreeningFacts:
    """Hiệu quả của ngưỡng sàng lọc trên tập kiểm thử, viết được thành câu cho người không chuyên."""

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
    """Hiệu quả tại ngưỡng sàng lọc ở người trẻ và người cao tuổi (đo trên tập kiểm thử)."""

    cut: int
    under_caught: int
    under_strokes: int
    over_caught: int
    over_strokes: int


def age_facts(meta: dict[str, Any]) -> AgeFacts | None:
    split = meta.get("test_by_age")
    if not split:
        return None
    under, over = split["groups"]
    return AgeFacts(cut=int(split["cut"]), under_caught=under["caught"], under_strokes=under["strokes"],
                    over_caught=over["caught"], over_strokes=over["strokes"])


def young_low_note(meta: dict[str, Any], age: float | None = None) -> str:
    """Câu cảnh báo cho kết quả Thấp ở người trẻ; rỗng nếu không áp dụng hoặc mô hình chưa ghi số liệu theo tuổi.

    ``age`` bỏ trống: câu chung (trang giới thiệu).
    """
    facts = age_facts(meta)
    if facts is None or (age is not None and age >= facts.cut):
        return ""
    return (f"Với người dưới {facts.cut} tuổi, phần mềm bỏ sót phần lớn ca đột quỵ (khi thử lại, phần mềm chỉ "
            f"tìm ra {facts.under_caught}/{facts.under_strokes} ca), nên nhóm Thấp ở tuổi này không có nghĩa là "
            "an toàn.")


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Khoảng tin cậy Wilson cho một tỉ lệ; vẫn đúng khi mẫu nhỏ (tập kiểm thử chỉ có 50 ca đột quỵ)."""
    if total <= 0:
        return float("nan"), float("nan")
    share = successes / total
    centre = (share + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return max(0.0, centre - half), min(1.0, centre + half)


def ci_text(interval: tuple[float, float]) -> str:
    """(0,67; 0,888) -> '67-89%'."""
    low, high = interval
    return f"{vi_number(low * 100, 0)}-{vi_number(high * 100, 0)}%"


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


def plain_effect(meta: dict[str, Any]) -> dict[str, str]:
    """Hiệu quả sàng lọc bằng lời thường (trang giới thiệu web); rỗng nếu mô hình chưa ghi số liệu."""
    facts = screening_facts(meta)
    if facts is None or not facts.strokes:
        return {}
    in_ten, per = round(facts.caught / facts.strokes * 10), round(facts.flagged_per_stroke)
    short = (f"Khi thử lại trên hồ sơ phần mềm chưa từng thấy, mời {simple_fraction(facts.flagged_share)} danh sách thì tìm ra "
             f"{in_ten} trên 10 ca đột quỵ.")
    ages = age_facts(meta)
    if ages is not None:
        short += (f" Hầu hết các ca tìm ra là người từ {ages.cut} tuổi; với người dưới {ages.cut} tuổi phần mềm chỉ "
                  f"tìm ra {ages.under_caught}/{ages.under_strokes} ca.")
    detail = (f"Trên {vi_number(facts.n_test, 0)} hồ sơ thử lại (phần mềm chưa từng thấy) có {facts.strokes} ca "
              f"đột quỵ. Mời {simple_fraction(facts.flagged_share)} danh sách ({pct(facts.flagged_share, 0)} số "
              f"người) thì tìm ra {facts.caught}/{facts.strokes} ca; chọn ngẫu nhiên cùng số người chỉ tìm được "
              f"khoảng {round(facts.random_caught)} ca. Cứ khoảng {per} người được mời thì 1 người thật sự bị đột quỵ; "
              f"{per - 1} người còn lại là cái giá để không bỏ sót ca.")
    return {"short": short, "detail": detail}


def _effect(facts: ScreeningFacts | None) -> str:
    if facts is None:
        return ""
    return (f" Trên {vi_number(facts.n_test, 0)} hồ sơ kiểm thử: gắn cờ {pct(facts.flagged_share, 0)} số người, "
            f"tìm ra <strong>{facts.caught}/{facts.strokes} ca đột quỵ</strong> (khoảng tin cậy 95%: "
            f"{ci_text(facts.recall_ci)} số ca).")


def single_overview(meta: dict[str, Any]) -> list[tuple[str, str]]:
    """Ba ô Đầu vào → Đầu ra → Dùng để của màn hình đầu tiên (ngắn: mười ô nhập đã hiện ngay bên dưới)."""
    return [
        ("Đầu vào",
         "<strong>10 thông tin sức khỏe cơ bản</strong> của một người, nhập trong khoảng hai phút ở biểu mẫu "
         "bên dưới. Cả danh sách: tệp CSV/Excel ở chế độ <em>Nhiều hồ sơ</em>."),
        ("Đầu ra",
         "<strong>% nguy cơ đột quỵ ước tính</strong>, nhóm Thấp / Cần lưu ý / Cao, các yếu tố làm nguy cơ tăng "
         "hay giảm, mô phỏng khi thay đổi lối sống và báo cáo in được."),
        ("Dùng để",
         "<strong>Xếp thứ tự ưu tiên khám tầm soát</strong> và tư vấn yếu tố thay đổi được."
         + _effect(screening_facts(meta)) + " Không dùng để chẩn đoán."),
    ]


def batch_overview(meta: dict[str, Any]) -> list[tuple[str, str]]:
    """Ba ô Đầu vào → Đầu ra → Dùng để của chế độ Nhiều hồ sơ."""
    return [
        ("Đầu vào",
         "<strong>Tệp CSV hoặc Excel</strong>, mỗi dòng một người, 10 cột như biểu mẫu (nhận cả tên cột tiếng "
         f"Việt), tối đa {vi_number(batch.MAX_ROWS, 0)} dòng. Các cột khác (mã nhân viên, họ tên...) được giữ "
         "nguyên."),
        ("Đầu ra",
         "<strong>Bảng xếp người có nguy cơ cao nhất lên đầu</strong>: % nguy cơ, nhóm, có vượt ngưỡng sàng lọc "
         "không, ba yếu tố ảnh hưởng chính. Tải về Excel (kèm trang Ghi chú về ngưỡng và các nhóm) hoặc CSV."),
        ("Dùng để",
         "<strong>Chọn ai được mời khám chuyên sâu trước</strong> sau đợt khám sức khỏe định kỳ của doanh "
         "nghiệp, hoặc trong danh sách khách hàng của phòng khám." + _effect(screening_facts(meta))),
    ]


BUSINESS_STEPS = [
    ("Chuẩn bị danh sách",
     "Lấy kết quả đợt khám sức khỏe định kỳ (hoặc hồ sơ khách hàng), điền theo tệp mẫu: mỗi người một dòng."),
    ("Tải tệp lên",
     "Bảng kết quả hiện ngay, người có nguy cơ cao nhất ở đầu bảng; bấm thử với 50 hồ sơ có sẵn nếu chưa có tệp."),
    ("Mời khám theo thứ tự",
     "Mời trước những người vượt ngưỡng sàng lọc, nhóm Cao ưu tiên nhất; nhóm Thấp theo lịch khám thường lệ."),
    ("Tư vấn và lưu hồ sơ",
     "Lưu tệp Excel vào hồ sơ đợt khám. Với từng người, nhập ở chế độ Một hồ sơ để xem lý do và in báo cáo tư vấn."),
]


def business_effect(meta: dict[str, Any]) -> str:
    """Hiệu quả kỳ vọng và cái giá phải trả, viết bằng lời (HTML)."""
    facts = screening_facts(meta)
    if facts is None:
        return ""
    high = ""
    if facts.high_share is not None:
        high = (f" Riêng nhóm Cao chỉ chiếm {pct(facts.high_share, 0)} danh sách nhưng chứa "
                f"{facts.high_strokes}/{facts.strokes} ca.")
    return (
        f"<strong>Hiệu quả trên {vi_number(facts.n_test, 0)} hồ sơ kiểm thử mô hình chưa từng thấy:</strong> mời "
        f"khám những người vượt ngưỡng sàng lọc ({pct(facts.flagged_share, 0)} danh sách) thì tìm ra "
        f"{facts.caught}/{facts.strokes} ca đột quỵ; chọn ngẫu nhiên cùng số người chỉ tìm ra khoảng "
        f"{vi_number(facts.random_caught, 0)} ca.{high} "
        f"Cái giá: cứ khoảng {vi_number(facts.flagged_per_stroke, 0)} người được mời mới có 1 người thật sự bị đột "
        "quỵ - chấp nhận mời dư để không bỏ sót. "
        f"Tập kiểm thử chỉ có {facts.strokes} ca đột quỵ nên các con số còn dao động: với độ tin cậy 95%, tỉ lệ ca "
        f"được tìm ra nằm trong khoảng {ci_text(facts.recall_ci)}, và cứ {vi_number(facts.per_stroke_range[0], 0)} "
        f"đến {vi_number(facts.per_stroke_range[1], 0)} người được mời có 1 ca thật. "
        "Dữ liệu huấn luyện là bộ dữ liệu công khai, chưa kiểm định trên người Việt Nam: cần bác sĩ thẩm định "
        "trước khi dùng chính thức."
    )


# (nhóm, [(tên nguồn, đường dẫn, dùng vào việc gì)])
SOURCES: list[tuple[str, list[tuple[str, str, str]]]] = [
    ("Dữ liệu", [
        ("fedesoriano - Stroke Prediction Dataset (Kaggle)",
         "https://www.kaggle.com/datasets/fedesoriano/stroke-prediction-dataset",
         "5.110 hồ sơ, 10 thông tin đầu vào và nhãn đột quỵ; phần mềm học từ bộ này và được thử lại trên một phần để riêng."),
    ]),
    ("Khuyến cáo y khoa dùng để đối chiếu", [
        ("CDC - Risk Factors for Stroke", "https://www.cdc.gov/stroke/risk-factors/index.html",
         "Tuổi, bệnh tim, giới tính, đường huyết."),
        ("AHA/ASA 2024 - Guideline for the Primary Prevention of Stroke",
         "https://www.ahajournals.org/doi/10.1161/STR.0000000000000475", "Tăng huyết áp, hút thuốc, BMI."),
        ("ADA - Standards of Care in Diabetes", "https://professional.diabetes.org/standards-of-care",
         "Ngưỡng đường huyết bình thường và cao."),
        ("WHO - Obesity and overweight", "https://www.who.int/news-room/fact-sheets/detail/obesity-and-overweight",
         "Phân loại BMI."),
    ]),
    ("Phương pháp", [
        ("Ke và cs. (2017) - LightGBM, NeurIPS",
         "https://papers.nips.cc/paper/6907-lightgbm-a-highly-efficient-gradient-boosting-decision-tree",
         "Mô hình ước tính nguy cơ."),
        ("Lundberg, Lee (2017) - SHAP, NeurIPS",
         "https://papers.nips.cc/paper/7062-a-unified-approach-to-interpreting-model-predictions",
         "Giải thích từng yếu tố đóng góp bao nhiêu vào con số."),
        ("Ribeiro và cs. (2016) - LIME, KDD", "https://doi.org/10.1145/2939672.2939778",
         "Phương pháp độc lập thứ nhất để kiểm tra chéo lời giải thích."),
        ("Ribeiro và cs. (2018) - Anchors, AAAI", "https://doi.org/10.1609/aaai.v32i1.11491",
         "Phương pháp độc lập thứ hai: luật NẾU-THÌ giữ nguyên quyết định sàng lọc."),
        ("Collins và cs. (2024) - TRIPOD+AI, BMJ", "https://www.bmj.com/content/385/bmj-2023-078378",
         "Chuẩn báo cáo mô hình dự đoán lâm sàng; thẻ mô hình viết theo chuẩn này."),
    ]),
]


def source_note() -> str:
    """Một dòng nguồn ngắn cho màn hình đầu (HTML)."""
    data = SOURCES[0][1][0]
    guides = ", ".join(f'<a href="{url}" target="_blank" rel="noopener">{name.split(" - ")[0]}</a>'
                       for name, url, _ in SOURCES[1][1])
    return (f'Dữ liệu: <a href="{data[1]}" target="_blank" rel="noopener">Stroke Prediction Dataset</a> '
            f"(Kaggle, 5.110 hồ sơ). Đối chiếu khuyến cáo: {guides}. Thông tin bạn nhập được tính ngay trên máy "
            "đang chạy ứng dụng; hồ sơ chỉ được gửi tới dịch vụ AI bên ngoài khi bạn dùng thẻ <em>Hỏi trợ lý "
            "AI</em>, và thẻ đó ghi rõ điều này trước khi gửi.")
