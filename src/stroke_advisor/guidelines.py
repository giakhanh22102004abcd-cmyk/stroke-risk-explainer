"""Đối chiếu lời giải thích của mô hình với khuyến cáo y khoa (Giai đoạn 2).

Với mỗi đặc trưng, mô-đun này trả lời: "Hướng tác động mà mô hình gán cho giá trị
này có phù hợp với hiểu biết lâm sàng không?". Mục đích là giúp người dùng (và
người phát triển) phát hiện chỗ mô hình học từ đặc thù của bộ dữ liệu thay vì từ
quan hệ y khoa thật.

Nguồn:
* CDC - Risk Factors for Stroke.
* AHA/ASA 2024 Guideline for the Primary Prevention of Stroke (Stroke. 2024;55:e344-e424).
* WHO - phân loại BMI ở người trưởng thành.
* ADA Standards of Care - ngưỡng đường huyết lúc đói (100 và 126 mg/dL).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping

# Đóng góp nhỏ hơn 0,2 điểm phần trăm được coi là không đáng kể.
NEGLIGIBLE = 0.002

CONSISTENT = "consistent"
INCONSISTENT = "inconsistent"
PROXY = "proxy"
NO_GUIDELINE = "no_guideline"
NEGLIGIBLE_EFFECT = "negligible"

STATUS_LABELS = {
    CONSISTENT: "Phù hợp khuyến cáo",
    INCONSISTENT: "Trái với khuyến cáo",
    PROXY: "Biến gián tiếp",
    NO_GUIDELINE: "Không có khuyến cáo định hướng",
    NEGLIGIBLE_EFFECT: "Ảnh hưởng không đáng kể",
}


@dataclass(frozen=True)
class Guideline:
    feature: str
    summary: str      # hiểu biết lâm sàng, viết cho người không chuyên
    source: str
    url: str
    advice: str = ""  # gợi ý hành động nếu là yếu tố thay đổi được


GUIDELINES: dict[str, Guideline] = {
    "age": Guideline(
        "age",
        "Nguy cơ đột quỵ tăng theo tuổi; sau 55 tuổi nguy cơ tăng khoảng gấp đôi sau mỗi 10 năm.",
        "CDC - Risk Factors for Stroke",
        "https://www.cdc.gov/stroke/risk-factors/index.html",
    ),
    "hypertension": Guideline(
        "hypertension",
        "Tăng huyết áp là yếu tố nguy cơ hàng đầu của đột quỵ và là yếu tố kiểm soát được.",
        "AHA/ASA 2024 Primary Prevention of Stroke",
        "https://www.ahajournals.org/doi/10.1161/STR.0000000000000475",
        "Theo dõi huyết áp định kỳ và điều trị theo chỉ định của bác sĩ.",
    ),
    "heart_disease": Guideline(
        "heart_disease",
        "Bệnh tim (bệnh mạch vành, rung nhĩ, bệnh van tim) làm tăng nguy cơ đột quỵ.",
        "CDC - Risk Factors for Stroke",
        "https://www.cdc.gov/stroke/risk-factors/index.html",
        "Tái khám và tuân thủ điều trị bệnh tim.",
    ),
    "avg_glucose_level": Guideline(
        "avg_glucose_level",
        "Đường huyết cao kéo dài (đái tháo đường) làm tổn thương mạch máu và tăng nguy cơ đột quỵ. "
        "Mốc tham khảo lúc đói: dưới 100 mg/dL là bình thường, từ 126 mg/dL trở lên gợi ý đái tháo đường.",
        "CDC - Risk Factors for Stroke; ADA Standards of Care",
        "https://www.cdc.gov/stroke/risk-factors/index.html",
        "Kiểm tra đường huyết và HbA1c; điều chỉnh ăn uống, vận động.",
    ),
    "bmi": Guideline(
        "bmi",
        "Béo phì (BMI từ 30 trở lên) liên quan đến tăng huyết áp, đái tháo đường và nguy cơ đột quỵ cao hơn. "
        "BMI 18,5-24,9 được coi là bình thường.",
        "WHO - phân loại BMI; AHA/ASA 2024",
        "https://www.who.int/news-room/fact-sheets/detail/obesity-and-overweight",
        "Duy trì cân nặng hợp lý bằng ăn uống lành mạnh và vận động đều đặn.",
    ),
    "smoking_status": Guideline(
        "smoking_status",
        "Hút thuốc lá làm tăng nguy cơ đột quỵ; nguy cơ giảm dần sau khi bỏ thuốc.",
        "AHA/ASA 2024 Primary Prevention of Stroke",
        "https://www.ahajournals.org/doi/10.1161/STR.0000000000000475",
        "Bỏ thuốc lá; tránh hút thuốc thụ động.",
    ),
    "gender": Guideline(
        "gender",
        "Giới tính có ảnh hưởng nhưng không theo một chiều cố định: nam có nguy cơ cao hơn ở tuổi trẻ, "
        "nữ có nguy cơ cả đời cao hơn do sống thọ hơn và các yếu tố riêng (thai kỳ, nội tiết).",
        "CDC - Risk Factors for Stroke",
        "https://www.cdc.gov/stroke/risk-factors/index.html",
    ),
    "ever_married": Guideline(
        "ever_married",
        "Không phải yếu tố nguy cơ y khoa. Trong bộ dữ liệu, biến này chủ yếu phản ánh độ tuổi.",
        "Phân tích dữ liệu của dự án (EDA)",
        "",
    ),
    "work_type": Guideline(
        "work_type",
        "Không phải yếu tố nguy cơ y khoa trực tiếp. Trong bộ dữ liệu, biến này chủ yếu phản ánh độ tuổi "
        "(ví dụ nhóm \"Trẻ em\").",
        "Phân tích dữ liệu của dự án (EDA)",
        "",
    ),
    "Residence_type": Guideline(
        "Residence_type",
        "Nơi cư trú không phải yếu tố nguy cơ trực tiếp; nó có thể liên quan gián tiếp qua khả năng "
        "tiếp cận y tế và lối sống.",
        "Phân tích dữ liệu của dự án (EDA)",
        "",
    ),
}

PROXY_FEATURES = {"ever_married", "work_type", "Residence_type"}


def expected_direction(feature: str, value: Any) -> str | None:
    """Hướng tác động mà y văn kỳ vọng cho một giá trị cụ thể.

    Trả về ``"increase"``, ``"decrease"`` hoặc ``None`` (vùng trung gian hoặc
    không có kỳ vọng rõ ràng - khi đó không đánh giá phù hợp/trái ngược).
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if feature == "age":
        return "increase" if value >= 55 else "decrease" if value < 45 else None
    if feature in ("hypertension", "heart_disease"):
        return "increase" if int(value) == 1 else "decrease"
    if feature == "avg_glucose_level":
        return "increase" if value >= 126 else "decrease" if value < 100 else None
    if feature == "bmi":
        return "increase" if value >= 30 else "decrease" if 18.5 <= value < 25 else None
    if feature == "smoking_status":
        return {"smokes": "increase", "never smoked": "decrease"}.get(value)
    return None


def concordance(feature: str, value: Any, contribution: float) -> str:
    """Phân loại mức phù hợp giữa đóng góp của mô hình và khuyến cáo."""
    if abs(contribution) < NEGLIGIBLE:
        return NEGLIGIBLE_EFFECT
    if feature in PROXY_FEATURES:
        return PROXY
    expected = expected_direction(feature, value)
    if expected is None:
        return NO_GUIDELINE
    observed = "increase" if contribution > 0 else "decrease"
    return CONSISTENT if observed == expected else INCONSISTENT


_SMOKING_RANK = {"never smoked": 0, "formerly smoked": 1, "smokes": 2}


def expected_change(feature: str, old: Any, new: Any) -> str | None:
    """Hướng thay đổi nguy cơ mà y văn kỳ vọng khi một yếu tố đi từ ``old`` sang ``new``.

    Khác :func:`expected_direction` (đánh giá một *giá trị*), hàm này đánh giá một *bước chuyển*,
    nên xét được cả những bước như "đang hút -> đã bỏ thuốc" mà giá trị đích không có kỳ vọng
    riêng. Trả về ``"increase"``, ``"decrease"`` hoặc ``None`` (không có kỳ vọng rõ ràng).
    """
    def missing(value: Any) -> bool:
        return value is None or (isinstance(value, float) and math.isnan(value))

    if missing(old) or missing(new) or old == new:
        return None
    if feature == "age":
        return "increase" if new > old else "decrease"
    if feature in ("hypertension", "heart_disease"):
        return "increase" if int(new) > int(old) else "decrease"
    if feature == "avg_glucose_level":      # chỉ có kỳ vọng ở vùng từ ngưỡng tiền đái tháo đường trở lên
        if new < old and old >= 100:
            return "decrease"
        return "increase" if new > old and new >= 100 else None
    if feature == "bmi":                    # thiếu cân cũng bất lợi, nên chỉ xét vùng thừa cân trở lên
        if new < old and old >= 25 and new >= 18.5:
            return "decrease"
        return "increase" if new > old and new >= 25 else None
    if feature == "smoking_status":
        if old not in _SMOKING_RANK or new not in _SMOKING_RANK:
            return None
        return "increase" if _SMOKING_RANK[new] > _SMOKING_RANK[old] else "decrease"
    return None


def change_check(feature: str, old: Any, new: Any, effect: float) -> str | None:
    """Đối chiếu tác động mô hình dự đoán cho một bước chuyển với kỳ vọng của y văn.

    ``effect`` là chênh lệch nguy cơ khi *chỉ* yếu tố này thay đổi. Trả về ``CONSISTENT``,
    ``INCONSISTENT``, ``NEGLIGIBLE_EFFECT`` (mô hình gần như không phản ứng) hoặc ``None``.
    """
    expected = expected_change(feature, old, new)
    if expected is None:
        return None
    if abs(effect) < NEGLIGIBLE:
        return NEGLIGIBLE_EFFECT
    return CONSISTENT if (effect > 0) == (expected == "increase") else INCONSISTENT


CLINICAL_FEATURES = {"hypertension", "heart_disease", "avg_glucose_level", "bmi", "smoking_status"}


def _missing(value: Any) -> bool:
    return value is None or value == "Unknown" or (isinstance(value, float) and math.isnan(value))


def shown_as_reason(feature: str, value: Any, contribution: float) -> bool:
    """Có nêu yếu tố này trong phần "vì sao" cho người dùng không (người đọc không chuyên kỹ thuật).

    Không nêu: đóng góp không đáng kể; biến gián tiếp (hôn nhân, công việc, nơi ở); giá trị bỏ trống
    hoặc không rõ; và đóng góp đi ngược khuyến cáo (ví dụ đường huyết 140 mg/dL "kéo nguy cơ xuống").
    Yếu tố bệnh lý (huyết áp, bệnh tim, đường huyết, BMI, hút thuốc) chỉ được nêu khi hướng tác động khớp
    mốc khuyến cáo: BMI từ 30 hay đường huyết từ 126 làm tăng, mức bình thường làm giảm. Vùng giữa (thừa
    cân, đường huyết hơi cao) không được nêu vì mô hình xử lý không nhất quán (BMI 28 bị tính nặng hơn
    BMI 35); các vùng đó nằm trong ``action_items``. Bảng kỹ thuật đầy đủ vẫn giữ mọi yếu tố.
    """
    if abs(contribution) < NEGLIGIBLE or feature in PROXY_FEATURES or _missing(value):
        return False
    expected = expected_direction(feature, value)
    observed = "increase" if contribution > 0 else "decrease"
    if feature in CLINICAL_FEATURES:
        return expected == observed
    return expected in (None, observed)


def _number(value: float) -> str:
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    return text.replace(".", ",")


def action_items(profile: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """(tên đặc trưng, tình trạng, việc nên làm) cho các yếu tố kiểm soát được cần xử lý theo khuyến cáo.

    Dựa vào *hồ sơ*, không dựa vào mô hình, và áp dụng cho mọi nhóm nguy cơ: người hút thuốc có tăng
    huyết áp vẫn cần xử lý dù mô hình xếp vào nhóm Thấp. Mốc đường huyết theo ADA (100 và 126 mg/dL),
    mốc BMI theo WHO (25 và 30).
    """
    items = []
    if profile.get("hypertension") == 1:
        items.append(("hypertension", "Tăng huyết áp", GUIDELINES["hypertension"].advice))
    if profile.get("heart_disease") == 1:
        items.append(("heart_disease", "Bệnh tim", GUIDELINES["heart_disease"].advice))
    if profile.get("smoking_status") == "smokes":
        items.append(("smoking_status", "Đang hút thuốc", GUIDELINES["smoking_status"].advice))
    glucose = profile.get("avg_glucose_level")
    if not _missing(glucose) and glucose >= 100:
        state = "từ 126 trở lên" if glucose >= 126 else "cao hơn mức bình thường (dưới 100)"
        items.append(("avg_glucose_level", f"Đường huyết {_number(glucose)} mg/dL, {state}",
                      GUIDELINES["avg_glucose_level"].advice))
    bmi = profile.get("bmi")
    if not _missing(bmi) and bmi >= 25:
        state = "béo phì (từ 30)" if bmi >= 30 else "thừa cân (25 đến dưới 30)"
        items.append(("bmi", f"BMI {_number(bmi)}, {state}", GUIDELINES["bmi"].advice))
    return items


def advice_for(profile: Mapping[str, Any]) -> list[tuple[str, str]]:
    """(tên đặc trưng, lời khuyên) cho các yếu tố kiểm soát được đang ở mức làm tăng nguy cơ.

    Dựa vào *hồ sơ* chứ không dựa vào đóng góp của mô hình: người đang hút thuốc nên
    được khuyên bỏ thuốc kể cả khi mô hình gán cho yếu tố đó tác động nhỏ.
    """
    return [
        (name, guide.advice)
        for name, guide in GUIDELINES.items()
        if guide.advice and expected_direction(name, profile[name]) == "increase"
    ]
