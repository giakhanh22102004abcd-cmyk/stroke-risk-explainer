"""Chữ của phần 3D "Bệnh này dẫn tới đột quỵ thế nào": mỗi bệnh một câu chuyện năm đoạn, mỗi đoạn một câu ngắn, có nguồn.

Phần này trả lời nửa sau của câu hỏi dự án ("... và vì sao") cho chính người được khám: họ bấm vào bệnh của mình, hình bay tới
đúng cơ quan đó, theo dòng máu tới động mạch cổ rồi lên não, và dừng ở chỗ có thể chặn lại. Trang riêng của người được khám,
trang ``/co-che`` của ứng dụng và trang xem thử ``docs/index.html`` cùng dùng :func:`section_html`. Hình do
``web/static/mechanism/`` dựng, lưới giải phẫu do ``scripts/09_anatomy.py`` tạo.

Cơ chế là kiến thức y khoa chung, không phải điều mô hình học được, cũng không phải ảnh chụp cơ thể của ai: mô hình chỉ xếp
hạng, không biết gì về mạch máu. Chỗ y văn còn chưa chắc thì câu chữ phải nói "có thể".
"""

from __future__ import annotations

import html
import json
import math
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from . import guidelines
from .schema import FEATURE_NAMES

ASSETS = ("three.slim.min.js", "anatomy.js", "body.js", "vessel.js", "mechanism.js", "player.js", "mechanism.css", "poster.jpg", "GIAY-PHEP.md")

CALL = "Đột ngột méo miệng, yếu tay chân, nói khó: gọi 115 ngay."
EARLY = "Chưa thấy khó chịu gì. Khám lúc này có ích nhất."


@dataclass(frozen=True)
class Beat:
    """Một đoạn của câu chuyện. ``scenes``: khoá cảnh trong mechanism.js; hai cảnh nối nhau thì cách bằng dấu cách."""

    scenes: str
    title: str          # tên đoạn: nơi đang xem
    say: str            # một câu
    note: str = ""      # điều cần nhớ


@dataclass(frozen=True)
class Story:
    name: str                       # tên bệnh hoặc thói quen, như người được khám hay gọi
    inputs: tuple[str, ...]         # thông tin tương ứng của mô hình
    organ: str                      # cơ quan sáng lên khi nhìn cả cơ thể (khoá của `anchor` trong mechanism.js)
    beats: tuple[Beat, ...]
    sources: tuple[str, ...]        # khoá của SOURCES


def _clogged(first: Beat, artery: str, stop: str, *sources: str, name: str, inputs: tuple[str, ...], organ: str) -> Story:
    """Đường thường gặp nhất: cơ quan bệnh -> mảng xơ vữa ở động mạch cảnh -> cục máu đông -> não thiếu máu -> cách chặn."""
    return Story(name, inputs, organ, (
        first,
        Beat("xo-vua", "Mạch cổ", artery, EARLY),
        Beat("cuc-mau tac-mach", "Cục máu đông", "Mảng xơ vữa nứt, máu đông lại. Một mẩu trôi lên, làm tắc mạch não."),
        Beat("thieu-mau", "Não", "Vùng não sau chỗ tắc chết dần từng phút.", CALL),
        Beat("chan-lai", "Cách chặn", stop),
    ), sources)


# Thứ tự hiện khi không có hồ sơ nào: từ yếu tố góp nhiều ca đột quỵ nhất.
STORIES: dict[str, Story] = {
    "hypertension": _clogged(
        Beat("hypertension", "Tim", "Tim phải đẩy máu đi với áp lực cao, suốt ngày đêm."),
        "Thành mạch bị ép mỗi nhịp đập, tổn thương dần rồi đóng mảng xơ vữa.",
        "Uống thuốc đều, ăn nhạt. Huyết áp hạ 10 mmHg, cứ 100 ca đột quỵ tránh được khoảng 27.",
        "cipolla", "ettehad", name="Tăng huyết áp", inputs=("hypertension",), organ="heart"),
    "high_cholesterol": _clogged(
        Beat("high_cholesterol", "Gan", "Máu có nhiều mỡ xấu hơn mức gan dọn được."),
        "Mỡ xấu chui vào thành mạch, tích lại thành mảng xơ vữa.",
        "Ăn ít mỡ, uống thuốc theo đơn: mỡ xấu giảm thì mảng xơ vữa chậm lớn.",
        "ference", name="Mỡ máu cao", inputs=("high_cholesterol",), organ="liver"),
    "diabetes": _clogged(
        Beat("diabetes", "Tụy", "Insulin thiếu hoặc kém tác dụng, đường ở lại trong máu."),
        "Đường cao lâu ngày làm hỏng lớp lót mạch, mảng xơ vữa lớn nhanh hơn.",
        "Giữ đường huyết, huyết áp và mỡ máu trong mức bác sĩ đặt ra.",
        "beckman", name="Đái tháo đường", inputs=("diabetes",), organ="pancreas"),
    "smoking": _clogged(
        Beat("smoking", "Phổi", "Khói vào tận phổi, chất độc ngấm sang máu."),
        "Chất độc làm hỏng lớp lót mạch và khiến máu dễ đông.",
        "Bỏ thuốc là cách hiệu quả nhất để mạch máu hồi phục.",
        "messner", name="Hút thuốc", inputs=("smoking_status",), organ="lung"),
    "physical_activity": _clogged(
        Beat("physical_activity", "Cơ thể", "Ít vận động, cơ thể dùng ít đường và mỡ; huyết áp cũng dễ tăng."),
        "Mỡ và đường thừa trong máu nuôi mảng xơ vữa lớn dần.",
        "Đi bộ nhanh 30 phút mỗi ngày. Người vận động vừa phải ít bị đột quỵ hơn khoảng 20%.",
        "lee", name="Ít vận động", inputs=("physical_activity",), organ="artery"),
    "bmi": _clogged(
        Beat("bmi", "Bụng", "Mỡ thừa kéo huyết áp, đường và mỡ máu cùng tăng."),
        "Ba thứ đó cùng làm hại thành mạch, mảng xơ vữa lớn dần.",
        "Giảm cân từ từ, và chữa huyết áp, đường, mỡ máu ngay từ bây giờ.",
        "mediators", name="Béo phì", inputs=("bmi",), organ="belly"),
    "kidney_disease": _clogged(
        Beat("kidney_disease", "Thận", "Thận lọc kém, muối và nước ở lại trong máu, huyết áp tăng."),
        "Thành mạch cứng lại, mảng xơ vữa dễ hình thành hơn.",
        "Ăn nhạt, giữ huyết áp, khám thận định kỳ.",
        "toyoda", "gansevoort", name="Bệnh thận mạn", inputs=("kidney_disease",), organ="kidney"),
    "copd": _clogged(
        Beat("copd", "Phổi", "Đường thở viêm và hẹp lâu ngày, máu nhận ít oxy hơn."),
        "Chất gây viêm theo máu đi khắp nơi, có thể làm hại mạch máu.",
        "Bỏ thuốc lá, dùng thuốc phổi đều, và đo huyết áp thường xuyên.",
        "austin", name="Phổi tắc nghẽn mạn", inputs=("copd",), organ="lung"),
    "coronary_disease": _clogged(
        Beat("coronary_disease", "Tim", "Mạch nuôi tim đã bị mảng xơ vữa làm hẹp."),
        "Mạch cổ cũng hay bị: cứ 4 người bệnh này thì 1 người hẹp cả mạch cổ.",
        "Uống thuốc tim đều, và hỏi bác sĩ về siêu âm động mạch cảnh.",
        "tanimoto", name="Bệnh mạch vành", inputs=("coronary_disease",), organ="heart"),
    "heart_attack": Story("Từng nhồi máu cơ tim", ("heart_attack",), "heart", (
        Beat("heart_attack", "Tim", "Một vùng cơ tim đã chết, không còn co bóp."),
        Beat("buong-tim", "Buồng tim", "Máu đọng lại ở đó và có thể đông thành cục.", "Siêu âm tim có thể thấy cục máu đông này."),
        Beat("tu-tim tac-mach", "Cục máu đông", "Cục máu đông theo dòng máu lên não rồi kẹt lại."),
        Beat("thieu-mau", "Não", "Vùng não sau chỗ tắc chết dần từng phút.", CALL),
        Beat("tim-khoe", "Cách chặn", "Uống thuốc đúng đơn, khám tim định kỳ."),
    ), ("levine",)),
    "depression": _clogged(
        Beat("depression", "Não", "Căng thẳng kéo dài, não báo tuyến thượng thận tiết hormone."),
        "Huyết áp và phản ứng viêm có thể tăng, mạch máu chịu hại dần.",
        "Chữa trầm cảm, ngủ đủ, vận động; nhớ đo cả huyết áp.",
        "penninx", "pan", name="Trầm cảm", inputs=("depression",), organ="adrenal"),
    "heavy_drinking": Story("Uống nhiều rượu bia", ("heavy_drinking",), "liver", (
        Beat("heavy_drinking", "Gan", "Uống nhiều lâu ngày làm huyết áp tăng."),
        Beat("mach-nho", "Mạch nhỏ", "Những mạch nhỏ nằm sâu trong não yếu dần vì áp lực cao.", EARLY),
        Beat("vo-mach", "Mạch vỡ", "Một mạch vỡ ra, máu tràn vào mô não."),
        Beat("chen-ep", "Não", "Khối máu chèn ép não. Cách chữa ngược với tắc mạch, nên phải chụp phim.", CALL),
        Beat("mach-yen", "Cách chặn", "Bớt rượu bia, huyết áp hạ, mạch nhỏ được nghỉ."),
    ), ("smyth", "pantoni")),
    "age": _clogged(
        Beat("age", "Động mạch", "Theo năm tháng, động mạch cứng dần và huyết áp tăng theo."),
        "Mảng xơ vữa có nhiều thời gian để lớn lên.",
        "Tuổi không đổi được, nhưng huyết áp, mỡ máu và đường huyết thì được.",
        "lakatta", name="Tuổi từ 55", inputs=("age",), organ="artery"),
    "air": _clogged(
        Beat("air", "Phổi", "Bụi mịn vào sâu trong phổi, gây viêm."),
        "Phản ứng viêm lan theo máu, làm hại lớp lót mạch.",
        "Đeo khẩu trang lọc bụi mịn, tránh vận động ngoài trời khi không khí xấu.",
        "brook", name="Không khí ô nhiễm", inputs=("pm25", "no2", "unhealthy_days"), organ="lung"),
}
# Huyết áp cao còn gây đột quỵ theo đường thứ hai; hiện như một nút riêng, chỉ khi người đó có tăng huyết áp hoặc khi xem hết các bệnh.
STORIES["bleeding"] = Story("Huyết áp cao làm vỡ mạch", (), "brain", (
    Beat("hypertension", "Tim", "Tim phải đẩy máu đi với áp lực cao, suốt ngày đêm."),
    *STORIES["heavy_drinking"].beats[1:4],
    Beat("mach-yen", "Cách chặn", "Uống thuốc huyết áp đều, đừng tự ngưng khi thấy khoẻ."),
), ("pantoni", "ich"))

# Mỗi thông tin của mô hình -> câu chuyện của nó, hoặc None khi mối liên quan là gián tiếp và không có chỗ nào để chỉ.
STORY_OF: dict[str, str | None] = {name: next((key for key, story in STORIES.items() if name in story.inputs), None) for name in FEATURE_NAMES}

START = "Cơ thể đang sống: tim đập, phổi thở, máu chảy lên não không ngừng."
START_ONE = "Màu cam là chỗ bị ảnh hưởng. Bấm từng điều để xem nó dẫn tới đột quỵ ra sao."
LAYERS = (("skin", "Da", True), ("skull", "Sọ", False), ("cortex", "Não", True), ("artery", "Mạch máu", True), ("heart", "Tim", True),
          ("lung", "Phổi", True), ("belly", "Gan, tụy, thận", True))

# khoá -> (nội dung lấy từ nguồn, trích dẫn, đường dẫn). Đã đối chiếu tiêu đề và tóm tắt trên PubMed.
SOURCES: dict[str, tuple[str, str, str]] = {
    "cipolla": ("Tăng huyết áp làm tổn thương lớp lót, làm cứng động mạch lớn và hại mạch nhỏ trong não", "Cipolla và cộng sự, J Cereb Blood Flow Metab 2018;38:2129-2149",
                "https://doi.org/10.1177/0271678X18800589"),
    "ettehad": ("Hạ huyết áp tâm thu 10 mmHg: nguy cơ đột quỵ còn 0,73 lần", "Ettehad và cộng sự, Lancet 2016;387:957-967", "https://doi.org/10.1016/S0140-6736(15)01225-8"),
    "ference": ("Mỡ xấu (LDL) gây ra xơ vữa động mạch", "Hội Xơ vữa động mạch châu Âu, Eur Heart J 2017;38:2459-2472", "https://doi.org/10.1093/eurheartj/ehx144"),
    "beckman": ("Đái tháo đường làm hỏng mạch máu và thúc đẩy xơ vữa", "Beckman và cộng sự, JAMA 2002;287:2570-2581", "https://doi.org/10.1001/jama.287.19.2570"),
    "messner": ("Thuốc lá làm hỏng lớp lót mạch, khiến máu dễ đông; bỏ thuốc hiệu quả nhất", "Messner và Bernhard, Arterioscler Thromb Vasc Biol 2014;34:509-515",
                "https://doi.org/10.1161/ATVBAHA.113.300156"),
    "lee": ("Nguy cơ đột quỵ thấp hơn 20% ở người vận động vừa phải, 27% ở người vận động nhiều", "Lee và cộng sự, Stroke 2003;34:2475-2481", "https://doi.org/10.1161/01.STR.0000091843.02517.9D"),
    "mediators": ("76% phần nguy cơ đột quỵ do thừa cân đi qua huyết áp, mỡ máu và đường huyết", "Phân tích gộp 97 nghiên cứu, Lancet 2014;383:970-983",
                  "https://doi.org/10.1016/S0140-6736(13)61836-X"),
    "toyoda": ("Bệnh thận mạn là yếu tố nguy cơ đã xác lập của đột quỵ, nặng hơn ở người châu Á", "Toyoda và Ninomiya, Lancet Neurol 2014;13:823-833", "https://doi.org/10.1016/S1474-4422(14)70026-2"),
    "gansevoort": ("Vì sao bệnh thận mạn làm hại tim mạch", "Gansevoort và cộng sự, Lancet 2013;382:339-352", "https://doi.org/10.1016/S0140-6736(13)60595-4"),
    "austin": ("Phổi tắc nghẽn mạn và đột quỵ: nghi do viêm toàn thân, cơ chế còn đang nghiên cứu", "Austin và cộng sự, Clin Sci 2016;130:1039-1050", "https://doi.org/10.1042/CS20160043"),
    "tanimoto": ("25,4% người bệnh mạch vành cũng hẹp động mạch cảnh", "Tanimoto và cộng sự, Stroke 2005;36:2094-2098", "https://doi.org/10.1161/01.STR.0000185337.82019.9e"),
    "levine": ("Cục máu đông trong tâm thất trái sau nhồi máu cơ tim", "Hội Tim Hoa Kỳ, Circulation 2022;146:e205-e223", "https://doi.org/10.1161/CIR.0000000000001092"),
    "penninx": ("Trầm cảm và tim mạch: hormone căng thẳng, viêm và lối sống", "Penninx, Neurosci Biobehav Rev 2017;74:277-286", "https://doi.org/10.1016/j.neubiorev.2016.07.003"),
    "pan": ("Người trầm cảm bị đột quỵ nhiều hơn 45%", "Pan và cộng sự, JAMA 2011;306:1241-1249", "https://doi.org/10.1001/jama.2011.1282"),
    "smyth": ("Uống nhiều rượu bia làm tăng cả tắc mạch lẫn vỡ mạch não", "Nghiên cứu INTERSTROKE, Neurology 2023;100:e142-e153", "https://doi.org/10.1212/WNL.0000000000201388"),
    "pantoni": ("Bệnh mạch nhỏ trong não do tuổi và tăng huyết áp, có thể gây chảy máu", "Pantoni, Lancet Neurol 2010;9:689-701", "https://doi.org/10.1016/S1474-4422(10)70104-6"),
    "ich": ("Chảy máu trong não", "Khuyến cáo AHA/ASA 2022", "https://doi.org/10.1161/STR.0000000000000407"),
    "lakatta": ("Động mạch già đi mở đường cho bệnh mạch máu", "Lakatta và Levy, Circulation 2003;107:139-146", "https://doi.org/10.1161/01.cir.0000048892.83521.58"),
    "brook": ("Bụi mịn PM2.5 và bệnh tim mạch", "Hội Tim Hoa Kỳ, Circulation 2010;121:2331-2378", "https://doi.org/10.1161/CIR.0b013e3181dbece1"),
}
# Nguồn chung của mọi câu chuyện, và của chính hình vẽ.
COMMON_SOURCES: tuple[tuple[str, str, str], ...] = (
    ("Mảng xơ vữa dày nhất ở thành ngoài xoang cảnh, đối diện chỗ chia đôi", "Zarins và cộng sự, Circ Res 1983;53:502-514", "https://doi.org/10.1161/01.res.53.4.502"),
    ("Đường kính động mạch cảnh", "Krejza và cộng sự, Stroke 2006;37:1103-1105", "https://doi.org/10.1161/01.STR.0000206440.48756.f7"),
    ("Vùng não của từng động mạch, và nó khác nhau ở mỗi người", "van der Zwan và cộng sự, J Neurosurg 1992;77:927-940", "https://doi.org/10.3171/jns.1992.77.6.0927"),
    ("1,9 triệu tế bào thần kinh mỗi phút", "Saver, Stroke 2006;37:263-266", "https://doi.org/10.1161/01.STR.0000196957.55928.ab"),
    ("Mốc 4,5 giờ của thuốc tan cục máu đông", "Khuyến cáo AHA/ASA 2026", "https://doi.org/10.1161/STR.0000000000000513"),
    ("Dự phòng đột quỵ lần đầu", "Khuyến cáo AHA/ASA 2024", guidelines.GUIDELINES["hypertension"].url),
    ("Khoảng 200.000 ca mỗi năm ở Việt Nam", "Thứ trưởng Bộ Y tế, hội nghị đột quỵ quốc tế, 5/11/2022",
     "https://daibieunhandan.vn/moi-nam-viet-nam-khoang-200-000-ca-dot-quy-10296621.html"),
    ("222 ca mới trên 100.000 người Việt trong năm 2019", "Tran và cộng sự, Global Epidemiology 2025;9:100199", "https://doi.org/10.1016/j.gloepi.2025.100199"),
)
MESH_CREDIT = ("Z-Anatomy, dựng từ BodyParts3D (The Database Center for Life Science)", "https://www.z-anatomy.com/", "CC BY-SA 4.0")


def present_factors(profile: Mapping[str, Any]) -> list[str]:
    """Thông tin đang ở mức bất lợi trong một hồ sơ và có câu chuyện để xem (cùng luật với phần lý do)."""
    return [name for name in FEATURE_NAMES if STORY_OF[name] and guidelines.expected_direction(name, profile.get(name)) == "increase"]


def present_stories(profile: Mapping[str, Any], parts: Mapping[str, float] | None = None) -> list[tuple[str, float]]:
    """Bệnh của một hồ sơ: (khoá câu chuyện, phần góp vào con số), mạnh trước yếu sau; không có ``parts`` thì giữ thứ tự chung."""
    weight: dict[str, float] = {}
    for name in present_factors(profile):
        key = STORY_OF[name]
        weight[key] = weight.get(key, 0.0) + max(0.0, float((parts or {}).get(name, 0.0)))
    order = list(STORIES)
    found = sorted(weight.items(), key=lambda item: (-item[1], order.index(item[0])))
    if "hypertension" in weight:
        found.append(("bleeding", 0.0))
    return found


def build_of(profile: Mapping[str, Any]) -> dict[str, Any] | None:
    """Vóc người để vẽ lớp da của hình 3D giống người đang xem: giới tính và BMI. Không biết cả hai thì vẽ vóc trung bình."""
    gender, bmi = profile.get("gender"), profile.get("bmi")
    known = bmi is not None and not (isinstance(bmi, float) and math.isnan(bmi))
    return {"female": gender == "Female", "bmi": round(float(bmi), 1) if known else None} if known or gender else None


def stories_json() -> str:
    """Dữ liệu cho player.js. Dấu "</" được thoát để không đóng sớm thẻ script."""
    data = {"start": START, "startOne": START_ONE, "of": {name: key for name, key in STORY_OF.items() if key}, "stories": {key: {
        "name": story.name, "organ": story.organ,
        "beats": [{"scenes": beat.scenes.split(), "title": beat.title, "say": beat.say, **({"note": beat.note} if beat.note else {})} for beat in story.beats],
        "sources": [{"what": SOURCES[s][0], "cite": SOURCES[s][1], "url": SOURCES[s][2]} for s in story.sources]} for key, story in STORIES.items()}}
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


_SPEAKER = ('<svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><path d="M3 7.5v5h3.2L10.5 16V4L6.2 7.5z" fill="currentColor"/>'
            '<path d="M13 7.2a4 4 0 0 1 0 5.6M15.2 5a7 7 0 0 1 0 10" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>')
_REPLAY = '<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><path d="M4 10a6 6 0 1 0 2-4.5M4 3v3.5h3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'


def section_html(assets: str, present: Iterable[tuple[str, float]] = (), *, build: Mapping[str, Any] | None = None, head: str = "", foot: str = "") -> str:
    """Khối 3D: khung hình có lời kể bên dưới, và cột bệnh để bấm.

    ``assets``: đường dẫn tới thư mục chứa hình và mã, kết thúc bằng dấu gạch chéo. ``present``: bệnh của hồ sơ đang xem, từ
    :func:`present_stories`; để trống thì hiện mọi bệnh. ``build``: vóc người, từ :func:`build_of`. ``head``, ``foot``: HTML đặt
    trên và dưới cột bệnh (đã thoát sẵn).
    """
    here = [(key, weight) for key, weight in present if key in STORIES]
    every = "".join(f'<li><button type="button" data-disease="{key}" aria-pressed="false">{html.escape(story.name)}</button></li>' for key, story in STORIES.items())
    boxes = "".join(f'<label><input type="checkbox" value="{key}"{" checked" if on else ""}><span>{label}</span></label>' for key, label, on in LAYERS)
    own = html.escape(json.dumps(here, separators=(",", ":")))
    body = html.escape(json.dumps(dict(build) if build else None, separators=(",", ":")))
    return f'''<div class="m3" data-assets="{html.escape(assets)}" data-own="{own}" data-body="{body}">
<div class="m3__stage">
<img class="m3__poster" src="{html.escape(assets)}poster.jpg" width="1200" height="900" alt="Hình giải phẫu cơ thể nhìn xuyên qua da: não, tim, phổi, gan, tụy, thận và các động mạch lên não" loading="lazy">
<canvas tabindex="0" role="img" aria-label="Hình 3D cơ thể người. Dùng phím mũi tên để xoay, dấu cộng và trừ để phóng to, thu nhỏ."></canvas>
<svg class="m3__lines" aria-hidden="true"></svg><div class="m3__labels" aria-hidden="true"></div>
<p class="m3__note" role="status">Đang tải hình 3D, khoảng 2,5 MB</p>
<div class="m3__view"><label class="m3__pro"><input type="checkbox"><span>Tên chuyên môn</span></label><button type="button" data-m3-view="in" aria-label="Phóng to">+</button><button type="button" data-m3-view="out" aria-label="Thu nhỏ">−</button><button type="button" data-m3-view="home" aria-label="Về góc nhìn ban đầu">{_REPLAY}</button></div>
<div class="m3__film">
<div class="m3__line"><p class="m3__say" aria-live="polite">{html.escape(START)}</p><button type="button" class="m3__voice" aria-pressed="false" hidden>{_SPEAKER}<span>Nghe</span></button><p class="m3__tag" hidden></p><button type="button" class="m3__next" hidden></button></div>
<label class="m3__time" hidden><span class="m3__clock">Vừa tắc mạch.</span><input type="range" min="0" max="600" step="5" value="0" aria-label="Thời gian từ lúc tắc mạch"></label>
<div class="m3__bar"><button type="button" class="m3__play" aria-label="Xem"><svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><path class="on" d="M6 3.6v12.8L16.4 10z"/><path class="off" d="M5.5 4h3v12h-3zM11.5 4h3v12h-3z"/></svg></button><ol class="m3__beats"></ol></div>
</div>
</div>
<div class="m3__side">
<div class="m3__head">{head}</div>
<div class="m3__mine" hidden><h3>Bấm từng điều để xem</h3><ul class="m3__own"></ul></div>
<details class="m3__more"{"" if here else " open"}><summary>{"Xem điều khác" if here else "Bấm một điều để xem"}</summary><ul class="m3__all">{every}</ul></details>
<p class="m3__source" hidden></p>
<div class="m3__foot">{foot}</div>
<details class="m3__free"><summary>Tự xem từng lớp</summary><fieldset class="m3__layers"><legend>Bật tắt lớp, bấm vào một chỗ để xem tên</legend>{boxes}</fieldset></details>
</div>
<script type="application/json" class="m3__data">{stories_json()}</script>
</div>'''


# Ba dấu hiệu gọi 115: (tên, cách nhận ra, nét vẽ, nét màu cam). Dùng ở trang riêng của bệnh nhân.
SIGNS: tuple[tuple[str, str, str, str], ...] = (
    ("Méo miệng", "Cười thấy một bên xệ xuống", "M48 9C28 9 18 23 18 43c0 25 14 44 30 44s30-19 30-44C78 23 68 9 48 9zM32 41h9",
     "M55 45c3 4 8 4 11 0M33 62c6 4 13 4 18 1 6-1 11 6 13 12"),
    ("Yếu tay chân", "Giơ hai tay, một tay rơi xuống", "M45 8a9 9 0 1 0 .01 0zM45 29v32l-10 26M45 61l10 26M45 36 14 34", "M45 36l24 28M83 40v22m-7-7 7 7 7-7"),
    ("Nói khó", "Nói ngọng, hoặc nghe mà không hiểu", "M12 17h72v46H46L29 79V63H12z", "M25 41c4-9 8-9 12 0s8 9 12 0 8-9 12 0 7 7 10 1"),
)


def signs_html() -> str:
    """Ba dấu hiệu đột quỵ, mỗi dấu hiệu một hình vẽ, và nút gọi 115."""
    items = "".join(f'<li><svg viewBox="0 0 96 96" aria-hidden="true"><path d="{body}"/><path class="hot" d="{hot}"/></svg><b>{name}</b><span>{how}</span></li>'
                    for name, how, body, hot in SIGNS)
    return (f'<ul class="signs">{items}</ul><p class="signs__go"><a class="btn btn--hot" href="tel:115">Gọi 115</a>'
            "<span>Mỗi phút chậm mất khoảng 1,9 triệu tế bào não.</span></p>")


def sources_html() -> str:
    """Dưới hình: một dòng ghi công, và danh sách nguồn y khoa gập lại."""
    items = "".join(f'<li>{html.escape(what)}: <a href="{url}">{html.escape(cite)}</a></li>' for what, cite, url in (*SOURCES.values(), *COMMON_SOURCES))
    name, url, licence = MESH_CREDIT
    return (f'<p>Hình minh hoạ từ <a href="{url}">Z-Anatomy</a> ({licence}), không phải ảnh chụp cơ thể bạn. '
            "Dáng người theo giới tính và BMI; hạt trong máu vẽ to hơn thật.</p>"
            f"<details><summary>Nguồn y khoa</summary><ul>{items}<li>Lưới giải phẫu: {html.escape(name)}, giấy phép {licence}, "
            "đã giảm lưới, chỉnh cỡ động mạch cảnh, nắn dáng người và tô màu lại.</li></ul></details>")
