"""Đối chiếu lời giải thích của mô hình với khuyến cáo y khoa (Giai đoạn 2).

Với mỗi đặc trưng, mô-đun này trả lời: "Hướng tác động mà mô hình gán cho giá trị này có phù hợp với hiểu biết
lâm sàng không?". Mục đích là giúp người dùng (và người phát triển) phát hiện chỗ mô hình học từ đặc thù của bộ
dữ liệu thay vì từ quan hệ y khoa thật.

Nguồn:
* AHA/ASA 2024 Guideline for the Primary Prevention of Stroke (Stroke. 2024;55:e344-e424).
* CDC - Risk Factors for Stroke.
* WHO - phân loại BMI ở người trưởng thành; WHO Global Air Quality Guidelines 2021 (PM2.5 năm: 5 µg/m³,
  NO2 năm: 10 µg/m³ ≈ 5,3 ppb).
* US EPA - chuẩn PM2.5 trung bình năm 9 µg/m³ (NAAQS 2024).
* AHA Scientific Statement 2020 - Personal-Level Protective Actions Against Particulate Matter Air Pollution
  Exposure (Circulation. 2020;142:e411-e431).
* Lee M. và cs., BMJ 2010;341:c4249 (bệnh thận mạn); Pan A. và cs., JAMA 2011;306:1241-1249 (trầm cảm);
  Feary J.R. và cs., Thorax 2010;65:956-962 (COPD).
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
    PROXY: "Biến bối cảnh",
    NO_GUIDELINE: "Không có khuyến cáo định hướng",
    NEGLIGIBLE_EFFECT: "Ảnh hưởng không đáng kể",
}

# Mốc tham chiếu của các chỉ số môi trường (đơn vị như trong lược đồ).
PM25_WHO, PM25_EPA = 5.0, 9.0     # µg/m³: WHO AQG 2021 và chuẩn năm của EPA (2024)
NO2_WHO, NO2_HIGH = 5.3, 10.6     # ppb: WHO AQG 2021 (10 µg/m³) và mục tiêu tạm thời 3 của WHO (20 µg/m³)

_AHA = "AHA/ASA 2024 Primary Prevention of Stroke"
_AHA_URL = "https://www.ahajournals.org/doi/10.1161/STR.0000000000000475"
_CDC = "CDC - Risk Factors for Stroke"
_CDC_URL = "https://www.cdc.gov/stroke/risk-factors/index.html"
_AIR = "WHO Air Quality Guidelines 2021; AHA Scientific Statement 2020"
_AIR_URL = "https://www.who.int/publications/i/item/9789240034228"
_AIR_ADVICE = ("Theo dõi chỉ số AQI hằng ngày; hạn chế gắng sức ngoài trời và đeo khẩu trang lọc bụi mịn vào ngày "
               "ô nhiễm; cân nhắc máy lọc không khí ở nơi ở và nơi làm việc.")


@dataclass(frozen=True)
class Guideline:
    feature: str
    summary: str      # hiểu biết lâm sàng, viết cho người không chuyên
    source: str
    url: str
    advice: str = ""  # gợi ý hành động nếu là yếu tố thay đổi được


GUIDELINES: dict[str, Guideline] = {
    g.feature: g
    for g in (
        Guideline("age", "Nguy cơ đột quỵ tăng theo tuổi; sau 55 tuổi nguy cơ tăng khoảng gấp đôi sau mỗi 10 năm.",
                  _CDC, _CDC_URL),
        Guideline("gender",
                  "Giới tính có ảnh hưởng nhưng không theo một chiều cố định: nam có nguy cơ cao hơn ở tuổi trẻ, nữ có "
                  "nguy cơ cả đời cao hơn do sống thọ hơn và các yếu tố riêng (thai kỳ, nội tiết).", _CDC, _CDC_URL),
        Guideline("bmi",
                  "Béo phì (BMI từ 30 trở lên) liên quan đến tăng huyết áp, đái tháo đường và nguy cơ đột quỵ cao hơn. "
                  "BMI 18,5-24,9 được coi là bình thường.", "WHO - phân loại BMI; " + _AHA,
                  "https://www.who.int/news-room/fact-sheets/detail/obesity-and-overweight",
                  "Duy trì cân nặng hợp lý bằng ăn uống lành mạnh và vận động đều đặn."),
        Guideline("hypertension", "Tăng huyết áp là yếu tố nguy cơ hàng đầu của đột quỵ và là yếu tố kiểm soát được.",
                  _AHA, _AHA_URL, "Theo dõi huyết áp định kỳ và điều trị theo chỉ định của bác sĩ."),
        Guideline("high_cholesterol",
                  "Mỡ máu cao (LDL cao) thúc đẩy xơ vữa động mạch, làm tăng nguy cơ đột quỵ thiếu máu não.",
                  _AHA, _AHA_URL, "Xét nghiệm mỡ máu định kỳ; điều chỉnh ăn uống và dùng thuốc nếu bác sĩ chỉ định."),
        Guideline("diabetes",
                  "Đái tháo đường làm tổn thương mạch máu và tăng nguy cơ đột quỵ khoảng 1,5-2 lần; tiền đái tháo đường "
                  "là giai đoạn còn đảo ngược được.", _AHA, _AHA_URL,
                  "Kiểm tra đường huyết và HbA1c; điều chỉnh ăn uống, vận động, tuân thủ điều trị."),
        Guideline("heart_attack",
                  "Người từng nhồi máu cơ tim có nguy cơ đột quỵ cao hơn: cùng nền xơ vữa, và cục máu đông có thể hình "
                  "thành trong tim.", _CDC, _CDC_URL, "Tái khám tim mạch và tuân thủ thuốc dự phòng thứ phát."),
        Guideline("coronary_disease", "Bệnh mạch vành cho thấy xơ vữa động mạch đã lan rộng và làm tăng nguy cơ đột quỵ.",
                  _CDC, _CDC_URL, "Tái khám tim mạch, kiểm soát huyết áp, mỡ máu và đường huyết."),
        Guideline("kidney_disease",
                  "Bệnh thận mạn làm tăng nguy cơ đột quỵ khoảng 40% (mức lọc cầu thận dưới 60), độc lập với các yếu tố "
                  "tim mạch khác.", "Lee M. và cs., BMJ 2010;341:c4249", "https://doi.org/10.1136/bmj.c4249",
                  "Theo dõi chức năng thận và kiểm soát chặt huyết áp."),
        Guideline("copd",
                  "Người mắc bệnh phổi tắc nghẽn mạn tính có tỉ lệ đột quỵ cao hơn, một phần do hút thuốc và viêm mạn.",
                  "Feary J.R. và cs., Thorax 2010;65:956-962", "https://doi.org/10.1136/thx.2009.128082",
                  "Điều trị COPD theo phác đồ, bỏ thuốc lá, tiêm phòng cúm và phế cầu."),
        Guideline("depression",
                  "Trầm cảm liên quan đến nguy cơ đột quỵ cao hơn khoảng 45% trong các nghiên cứu theo dõi dài hạn.",
                  "Pan A. và cs., JAMA 2011;306:1241-1249", "https://doi.org/10.1001/jama.2011.1282",
                  "Trao đổi với bác sĩ về sức khỏe tinh thần; điều trị trầm cảm cũng giúp duy trì lối sống lành mạnh."),
        Guideline("smoking_status", "Hút thuốc lá làm tăng nguy cơ đột quỵ; nguy cơ giảm dần sau khi bỏ thuốc.",
                  _AHA, _AHA_URL, "Bỏ thuốc lá; tránh hút thuốc thụ động."),
        Guideline("heavy_drinking", "Uống nhiều rượu bia làm tăng huyết áp và nguy cơ đột quỵ, nhất là xuất huyết não.",
                  _AHA, _AHA_URL, "Giảm rượu bia: không quá 2 đơn vị/ngày với nam, 1 đơn vị/ngày với nữ."),
        Guideline("physical_activity", "Ít vận động làm tăng nguy cơ đột quỵ; vận động đều đặn giúp giảm nguy cơ.",
                  _AHA, _AHA_URL, "Vận động ít nhất 150 phút mỗi tuần ở mức vừa phải."),
        Guideline("pm25",
                  "Bụi mịn PM2.5 là yếu tố nguy cơ môi trường hàng đầu của đột quỵ: phơi nhiễm lâu dài gây viêm và xơ vữa "
                  f"mạch máu. WHO khuyến nghị dưới {PM25_WHO:.0f} µg/m³ (trung bình năm); chuẩn của Hoa Kỳ là "
                  f"{PM25_EPA:.0f} µg/m³.", _AIR, _AIR_URL, _AIR_ADVICE),
        Guideline("no2",
                  "NO2 chủ yếu đến từ khí thải giao thông; phơi nhiễm lâu dài liên quan đến bệnh tim mạch và đột quỵ. "
                  "WHO khuyến nghị dưới 10 µg/m³ (khoảng 5,3 ppb) trung bình năm.", _AIR, _AIR_URL, _AIR_ADVICE),
        Guideline("unhealthy_days",
                  "Những ngày chỉ số AQI trên 100 là lúc ô nhiễm vượt mức an toàn cho nhóm nhạy cảm; số ca nhập viện vì "
                  "đột quỵ tăng trong và ngay sau các đợt ô nhiễm.", _AIR, _AIR_URL, _AIR_ADVICE),
        Guideline("ozone",
                  "Bằng chứng về ozone và đột quỵ chưa thống nhất; trong dữ liệu, ozone còn phản ánh khí hậu và độ cao "
                  "của vùng. Mô hình dùng biến này như bối cảnh, không coi là nguyên nhân.", _AIR, _AIR_URL),
        Guideline("temperature",
                  "Nhiệt độ trung bình năm là biến bối cảnh khí hậu của vùng, không phải yếu tố nguy cơ trực tiếp.",
                  "Phân tích dữ liệu của dự án", ""),
    )
}

# Rung nhĩ hay đưa cục máu đông từ tim lên não, và có thuốc chặn được. Khảo sát làm ra mô hình không hỏi điều này, nên nó KHÔNG
# phải đầu vào của mô hình và không nằm trong GUIDELINES (bảng ấy đi theo từng đầu vào). Hồ sơ nào ghi rung nhĩ thì người đó được
# mời trước, có lời khuyên riêng và thấy đúng bệnh của mình trên hình 3D. Khoá này là tên cột trong tệp và trong cơ sở dữ liệu.
AFIB, AFIB_LABEL = "atrial_fibrillation", "Rung nhĩ"
AFIB_GUIDE = Guideline(
    AFIB, "Khi rung nhĩ, máu đọng trong tiểu nhĩ trái, có thể đông thành cục rồi trôi lên não. Mô hình không có thông tin này.",
    "Khuyến cáo ACC/AHA 2023 về rung nhĩ", "https://doi.org/10.1161/CIR.0000000000001193",
    "Khám tim mạch: đánh giá nguy cơ cục máu đông và thuốc chống đông. Aspirin không thay được thuốc chống đông.")

# Người đã từng đột quỵ được mời trước mọi người khác. Đây chính là điều mô hình học cách nhận ra, nên không thể là đầu vào của nó. Tên khoá là tên cột trong tệp và cơ sở dữ liệu.
PRIOR, PRIOR_LABEL = "prior_stroke", "Đã từng đột quỵ"
PRIOR_GUIDE = Guideline(
    PRIOR, "Người đã đột quỵ một lần dễ bị lại, nhất là trong năm đầu. Mô hình không dùng thông tin này.",
    "Khuyến cáo AHA/ASA 2021 về phòng đột quỵ lần hai", "https://doi.org/10.1161/STR.0000000000000375",
    "Khám thần kinh: tìm nguyên nhân lần trước, rà lại thuốc đang uống, huyết áp, mỡ máu, đường huyết và nhịp tim.")
OUTSIDE = (PRIOR, AFIB)          # hai điều chỉ người khám ghi được, theo đúng thứ tự được mời trước

# Biến bối cảnh: mô hình được dùng để hiệu chỉnh theo vùng, nhưng không nêu thành "lý do" cho người dùng.
PROXY_FEATURES = {"ozone", "temperature"}

_BINARY_CONDITIONS = ("hypertension", "heart_attack", "coronary_disease", "kidney_disease", "copd", "depression")
_RANKS: dict[str, dict[Any, int]] = {
    "high_cholesterol": {"no": 0, "yes": 1},
    "diabetes": {"no": 0, "prediabetes": 1, "yes": 2},
    "smoking_status": {"never smoked": 0, "formerly smoked": 1, "smokes": 2},
    "heavy_drinking": {"no": 0, "yes": 1},
    "physical_activity": {"yes": 0, "no": 1},     # không vận động là mức bất lợi
}
_MONOTONE_NUMERIC = ("age", "pm25", "no2", "unhealthy_days")


def _missing(value: Any) -> bool:
    if value is None or (isinstance(value, str) and value == "Unknown"):
        return True
    try:   # nhận cả float của Python lẫn số thực NumPy (np.float32 không phải lớp con của float)
        return bool(math.isnan(value))
    except TypeError:
        return False


def expected_direction(feature: str, value: Any) -> str | None:
    """Hướng tác động mà y văn kỳ vọng cho một giá trị cụ thể.

    Trả về ``"increase"``, ``"decrease"`` hoặc ``None`` (vùng trung gian hoặc không có kỳ vọng rõ ràng - khi đó
    không đánh giá phù hợp/trái ngược).
    """
    if _missing(value):
        return None
    if feature == "age":
        return "increase" if value >= 55 else "decrease" if value < 45 else None
    if feature in _BINARY_CONDITIONS:
        return "increase" if int(value) == 1 else "decrease"
    if feature == "bmi":
        return "increase" if value >= 30 else "decrease" if 18.5 <= value < 25 else None
    if feature in ("high_cholesterol", "diabetes"):
        return {"yes": "increase", "no": "decrease"}.get(value)
    if feature == "smoking_status":
        return {"smokes": "increase", "never smoked": "decrease"}.get(value)
    if feature == "heavy_drinking":
        return "increase" if value == "yes" else None
    if feature == "physical_activity":
        return {"no": "increase", "yes": "decrease"}.get(value)
    if feature == "pm25":
        return "increase" if value >= PM25_EPA else "decrease" if value < PM25_WHO else None
    if feature == "no2":
        return "increase" if value >= NO2_HIGH else "decrease" if value < NO2_WHO else None
    return None


def concordance(feature: str, value: Any, contribution: float) -> str:
    """Phân loại mức phù hợp giữa đóng góp của mô hình và khuyến cáo."""
    if abs(contribution) < NEGLIGIBLE:      # đóng góp quá nhỏ: không xét chiều, kể cả với biến bối cảnh
        return NEGLIGIBLE_EFFECT
    if feature in PROXY_FEATURES:
        return PROXY
    expected = expected_direction(feature, value)
    if expected is None:
        return NO_GUIDELINE
    observed = "increase" if contribution > 0 else "decrease"
    return CONSISTENT if observed == expected else INCONSISTENT


def expected_change(feature: str, old: Any, new: Any) -> str | None:
    """Hướng thay đổi nguy cơ mà y văn kỳ vọng khi một yếu tố đi từ ``old`` sang ``new``.

    Khác :func:`expected_direction` (đánh giá một *giá trị*), hàm này đánh giá một *bước chuyển*, nên xét được
    cả những bước như "đang hút -> đã bỏ thuốc" mà giá trị đích không có kỳ vọng riêng. Trả về ``"increase"``,
    ``"decrease"`` hoặc ``None`` (không có kỳ vọng rõ ràng).
    """
    if _missing(old) or _missing(new) or old == new:
        return None
    if feature in _MONOTONE_NUMERIC:
        return "increase" if new > old else "decrease"
    if feature in _BINARY_CONDITIONS:
        return "increase" if int(new) > int(old) else "decrease"
    if feature == "bmi":                    # thiếu cân cũng bất lợi, nên chỉ xét vùng thừa cân trở lên
        if new < old and old >= 25 and new >= 18.5:
            return "decrease"
        return "increase" if new > old and new >= 25 else None
    if feature in _RANKS:
        ranks = _RANKS[feature]
        if old not in ranks or new not in ranks:
            return None
        return "increase" if ranks[new] > ranks[old] else "decrease"
    return None


def change_check(feature: str, old: Any, new: Any, effect: float) -> str | None:
    """Đối chiếu tác động mô hình dự đoán cho một bước chuyển với kỳ vọng của y văn.

    ``effect`` là chênh lệch nguy cơ khi *chỉ* yếu tố này thay đổi. Trả về ``CONSISTENT``, ``INCONSISTENT``,
    ``NEGLIGIBLE_EFFECT`` (mô hình gần như không phản ứng) hoặc ``None``.
    """
    expected = expected_change(feature, old, new)
    if expected is None:
        return None
    if abs(effect) < NEGLIGIBLE:
        return NEGLIGIBLE_EFFECT
    return CONSISTENT if (effect > 0) == (expected == "increase") else INCONSISTENT


# Yếu tố bệnh lý, lối sống và môi trường: chỉ nêu là "lý do" khi hướng tác động khớp mốc khuyến cáo.
CLINICAL_FEATURES = {
    "bmi", "hypertension", "high_cholesterol", "diabetes", "heart_attack", "coronary_disease", "kidney_disease",
    "copd", "depression", "smoking_status", "heavy_drinking", "physical_activity", "pm25", "no2", "unhealthy_days",
}
ENVIRONMENT_FEATURES = {"pm25", "no2", "unhealthy_days", "ozone", "temperature"}


def shown_as_reason(feature: str, value: Any, contribution: float) -> bool:
    """Có nêu yếu tố này trong phần "vì sao" cho người dùng không (người đọc không chuyên kỹ thuật).

    Không nêu: đóng góp không đáng kể; biến bối cảnh (ozone, nhiệt độ); giá trị bỏ trống hoặc không rõ; và đóng
    góp đi ngược khuyến cáo. Yếu tố bệnh lý, lối sống, môi trường chỉ được nêu khi hướng tác động khớp mốc
    khuyến cáo (BMI từ 30 hay PM2.5 từ 9 µg/m³ làm tăng; mức bình thường làm giảm). Vùng giữa không được nêu,
    các vùng đó nằm trong ``action_items``. Bảng kỹ thuật đầy đủ vẫn giữ mọi yếu tố.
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

    Dựa vào *hồ sơ*, không dựa vào mô hình, và áp dụng cho mọi nhóm nguy cơ: người hút thuốc có tăng huyết áp
    vẫn cần xử lý dù mô hình xếp vào nhóm Thấp. Mốc BMI theo WHO (25 và 30), mốc PM2.5 theo WHO và EPA.
    Đã từng đột quỵ (:data:`PRIOR`) và rung nhĩ (:data:`AFIB`), hai điều không phải đầu vào của mô hình, đứng đầu nếu hồ sơ có ghi.
    """
    def advice(name: str) -> str:
        return GUIDELINES[name].advice

    items: list[tuple[str, str, str]] = []
    if profile.get(PRIOR) == 1:
        items.append((PRIOR, PRIOR_LABEL, PRIOR_GUIDE.advice))
    if profile.get(AFIB) == 1:
        items.append((AFIB, AFIB_LABEL, AFIB_GUIDE.advice))
    if profile.get("hypertension") == 1:
        items.append(("hypertension", "Tăng huyết áp", advice("hypertension")))
    if profile.get("heart_attack") == 1:
        items.append(("heart_attack", "Từng nhồi máu cơ tim", advice("heart_attack")))
    if profile.get("coronary_disease") == 1 and profile.get("heart_attack") != 1:
        items.append(("coronary_disease", "Bệnh mạch vành", advice("coronary_disease")))
    diabetes = profile.get("diabetes")
    if diabetes in ("yes", "prediabetes"):
        state = "Đái tháo đường" if diabetes == "yes" else "Tiền đái tháo đường"
        items.append(("diabetes", state, advice("diabetes")))
    if profile.get("high_cholesterol") == "yes":
        items.append(("high_cholesterol", "Mỡ máu cao", advice("high_cholesterol")))
    if profile.get("kidney_disease") == 1:
        items.append(("kidney_disease", "Bệnh thận mạn", advice("kidney_disease")))
    if profile.get("copd") == 1:
        items.append(("copd", "Bệnh phổi tắc nghẽn mạn tính", advice("copd")))
    if profile.get("depression") == 1:
        items.append(("depression", "Rối loạn trầm cảm", advice("depression")))
    if profile.get("smoking_status") == "smokes":
        items.append(("smoking_status", "Đang hút thuốc", advice("smoking_status")))
    if profile.get("heavy_drinking") == "yes":
        items.append(("heavy_drinking", "Uống rượu bia nhiều", advice("heavy_drinking")))
    if profile.get("physical_activity") == "no":
        items.append(("physical_activity", "Ít vận động", advice("physical_activity")))
    bmi = profile.get("bmi")
    if not _missing(bmi) and bmi >= 25:
        state = "béo phì (từ 30)" if bmi >= 30 else "thừa cân (25 đến dưới 30)"
        items.append(("bmi", f"BMI {_number(bmi)}, {state}", advice("bmi")))
    pm25 = profile.get("pm25")
    if not _missing(pm25) and pm25 >= PM25_EPA:
        items.append(("pm25", f"Bụi mịn PM2.5 {_number(pm25)} µg/m³, vượt chuẩn năm {PM25_EPA:.0f} µg/m³",
                      advice("pm25")))
    return items


# Việc cần làm của *địa bàn* chứ không của riêng một người: cả đợt khám thường khai chung một số đo không khí.
# Vẫn hiện trong lời khuyên của từng người, nhưng không tính khi đếm số yếu tố cá nhân để xếp nhóm "Nên tư vấn".
AREA_ACTIONS = frozenset({"pm25"})


def personal_action_items(profile: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """Như :func:`action_items` nhưng chỉ gồm yếu tố của riêng người đó (bệnh nền, lối sống, BMI)."""
    return [item for item in action_items(profile) if item[0] not in AREA_ACTIONS]


@dataclass(frozen=True)
class FirstStep:
    """Một việc cụ thể làm được trong tuần này, viết cho chính người được khám. Không nêu liều thuốc và không bảo đổi thuốc."""

    do: str
    source: str
    url: str
    careful: str = ""  # khi nào phải dừng lại, gọi 115, hoặc hỏi bác sĩ trước


_HEART_PILLS = FirstStep("Đếm lại thuốc tim: còn đủ tới ngày tái khám không? Thiếu thì xin thêm trước khi hết.",
                         "Hiệp hội Tim mạch Hoa Kỳ", "https://www.heart.org/en/around-the-aha/how-to-help-reduce-your-risk-of-another-heart-attack",
                         "Đừng tự ngưng viên nào, kể cả aspirin.")
# Khoá trùng với tên yếu tố của action_items: có việc nên làm thì phải có việc đầu tiên để bắt đầu.
FIRST_STEPS: dict[str, FirstStep] = {
    PRIOR: FirstStep("Mang hết thuốc đang uống tới gặp bác sĩ, hỏi hai điều: lần trước tôi bị do đâu, và viên nào phải uống lâu dài.", "Hội Đột quỵ Hoa Kỳ",
                     "https://www.stroke.org/en/life-after-stroke/preventing-another-stroke/taking-steps-to-prevent-another-stroke",
                     "Đừng tự ngưng viên nào. Lại méo miệng, yếu tay chân, nói khó: gọi 115 ngay."),
    AFIB: FirstStep("Hỏi bác sĩ: tôi có cần thuốc chống đông không? Đang uống rồi thì hẹn chuông, uống đúng giờ mỗi ngày.", "Bệnh viện Vinmec",
                    "https://www.vinmec.com/vi/tin-tuc/thong-tin-suc-khoe/nhung-dieu-can-ghi-nho-voi-benh-nhan-su-dung-thuoc-chong-dong/",
                    "Đừng tự ngưng. Chảy máu quá 10 phút không cầm, hoặc đi ngoài phân đen: đi khám ngay."),
    "hypertension": FirstStep("Đo huyết áp 7 ngày liền: sáng 2 lần trước khi uống thuốc, tối 2 lần trước khi ngủ. Ghi lại, đưa bác sĩ xem.",
                              "Hiệp hội Tim mạch Hoa Kỳ, bảng theo dõi huyết áp tiếng Việt",
                              "https://www.goredforwomen.org/-/media/Files/Health-Topics/High-Blood-Pressure/My-BP-Log-Vietnamese.pdf?sc_lang=en",
                              "Cao hơn 180/120 mà đau ngực, khó thở, nhìn mờ, nói khó hay yếu tay chân: gọi 115."),
    "heart_attack": _HEART_PILLS,
    "coronary_disease": _HEART_PILLS,
    "diabetes": FirstStep("Hỏi bác sĩ hai số: HbA1c của bạn là bao nhiêu, và cần giữ dưới mức nào.", "Cẩm nang đái tháo đường, Trung tâm Kiểm soát bệnh tật TP.HCM",
                          "https://hcdc.vn/public/img/02bf8460bf0d6384849ca010eda38cf8e9dbc4c7/images/mod1/images/cam-nang-huong-dan-kiem-soat-tot-benh-dai-thao-duong-tai-nha/files/Cam%20nang%20dai%20thao%20duong%2014-11.pdf"),
    "high_cholesterol": FirstStep("Hỏi bác sĩ hai số: mỡ xấu (LDL) của bạn là bao nhiêu, và cần hạ xuống mức nào.", "Hiệp hội Tim mạch Hoa Kỳ", "https://www.heart.org/LDL"),
    "kidney_disease": FirstStep("Nấu bớt muối, chấm nhẹ tay, giảm đồ mặn. Cả ngày dưới 5 g muối, khoảng một thìa cà phê.", "Tổ chức Y tế Thế giới, 2025",
                                "https://www.ncbi.nlm.nih.gov/books/NBK612035/", "Đừng dùng muối ít natri có kali khi chưa hỏi bác sĩ thận."),
    "copd": FirstStep("Mang ống hít tới phòng khám hoặc nhà thuốc, nhờ xem bạn hít đúng cách chưa.", "Viện NICE, Anh",
                      "https://www.nice.org.uk/guidance/qs10/chapter/quality-statement-2-inhaler-technique"),
    "depression": FirstStep("Hẹn gặp bác sĩ trong tuần này. Cần người lắng nghe: gọi Ngày Mai 096 306 1414, từ 13 giờ tới 20 giờ 30, thứ Tư tới Chủ nhật.",
                            "Befrienders Worldwide", "https://befrienders.org/find-support-now/hotlinen-gaymai/?country=nz",
                            "Có ý nghĩ làm hại bản thân: gọi 115 hoặc tới bệnh viện ngay."),
    "smoking_status": FirstStep("Gọi 1800 6606, tổng đài cai thuốc miễn phí của Bệnh viện Bạch Mai, rồi chọn một ngày bỏ hẳn.", "Báo Đại biểu Nhân dân, 3/9/2025",
                                "https://daibieunhandan.vn/tu-tong-dai-tu-van-den-hanh-trinh-ho-tro-nguoi-nghien-thuoc-la-10385560.html"),
    "heavy_drinking": FirstStep("Ghi lại từng ly trong tuần này, và chọn trước hai ngày không uống.", "Dịch vụ Y tế Quốc gia Anh (NHS)", "https://www.nhs.uk/conditions/alcohol-misuse/",
                                "Không uống mà run tay, vã mồ hôi: đừng tự ngưng, hãy đi khám trước."),
    "physical_activity": FirstStep("Đi bộ nhanh 10 phút sau mỗi bữa ăn. Đủ ba bữa là 30 phút một ngày.", "Tổ chức Y tế Thế giới, 2020",
                                   "https://www.ncbi.nlm.nih.gov/books/NBK566048/", "Đang có bệnh tim thì hỏi bác sĩ trước. Đi mà đau ngực, khó thở: dừng lại, đi khám ngay."),
    "bmi": FirstStep("Cân mỗi tuần một lần, cùng giờ, ghi lại. Giảm khoảng 0,5 tới 1 kg một tuần là vừa sức.", "CDC Hoa Kỳ", "https://www.cdc.gov/healthy-weight-growth/losing-weight"),
    "pm25": FirstStep("Mỗi sáng xem chỉ số không khí (AQI). Trên 100 thì bớt ra ngoài; phải ra thì đeo khẩu trang lọc bụi mịn.", "Khuyến cáo của Bộ Y tế",
                      "https://daibieunhandan.vn/ha-noi-o-nhiem-khong-khi-nghiem-trong-bo-y-te-dua-ra-khuyen-cao-10398175.html"),
}


def first_steps(profile: Mapping[str, Any]) -> list[tuple[str, str, FirstStep]]:
    """(tên đặc trưng, tình trạng, việc đầu tiên) cho đúng những yếu tố :func:`action_items` nêu, theo cùng thứ tự."""
    return [(name, state, FIRST_STEPS[name]) for name, state, _ in action_items(profile)]


def advice_for(profile: Mapping[str, Any]) -> list[tuple[str, str]]:
    """(tên đặc trưng, lời khuyên) cho các yếu tố kiểm soát được đang ở mức làm tăng nguy cơ.

    Dựa vào *hồ sơ* chứ không dựa vào đóng góp của mô hình: người đang hút thuốc nên được khuyên bỏ thuốc kể cả
    khi mô hình gán cho yếu tố đó tác động nhỏ.
    """
    return [
        (name, guide.advice)
        for name, guide in GUIDELINES.items()
        if guide.advice and expected_direction(name, profile[name]) == "increase"
    ]
