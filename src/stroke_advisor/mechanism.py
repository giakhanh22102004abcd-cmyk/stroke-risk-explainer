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
from .guidelines import AFIB, OUTSIDE, PRIOR
from .schema import FEATURE_NAMES

ASSETS = ("three.slim.min.js", "anatomy.js", "body.js", "vessel.js", "mechanism.js", "player.js", "take.js", "take.css", "review.js", "review.css", "lobby.js", "lobby.css", "mechanism.css", "poster.jpg", "GIAY-PHEP.md")

CALL = "Đột ngột méo miệng, yếu tay chân, nói khó: gọi 115 ngay."
EARLY = "Chưa thấy khó chịu gì. Khám lúc này có ích nhất."
WEAK = "Não trái hỏng thì nửa người bên phải yếu đi."


@dataclass(frozen=True)
class Proof:
    """Chặn được bao nhiêu: một con số, đọc từ đúng một nghiên cứu. Chưa có bằng chứng thì câu chữ phải nói là chưa có."""

    say: str                    # cho người được khám. "tránh được" chỉ dùng khi con số đến từ thử nghiệm điều trị
    exact: str                  # con số gốc cho người đọc chuyên môn, hiện khi bật "Tên chuyên môn"
    source: str                 # khoá của SOURCES
    dots: int | None = None     # số ca trong 100, vẽ thành 100 chấm; để trống khi nghiên cứu không đo thẳng số ca đột quỵ


@dataclass(frozen=True)
class Beat:
    """Một đoạn của câu chuyện. ``scenes``: khoá cảnh trong mechanism.js; các cảnh nối nhau thì cách bằng dấu cách."""

    scenes: str
    title: str          # tên đoạn: nơi đang xem
    say: str            # một câu
    note: str = ""      # điều cần nhớ
    then: str = ""      # câu của cảnh cuối, khi nó cho thấy một điều khác
    proof: Proof | None = None
    pair: str = ""      # đoạn "Cách chặn" chia đôi khung hình: bên trái là để yên, bên phải là khi đã làm điều này
    leave: str = ""     # tên nửa trái, khi nó không phải là "Để yên"
    first: bool = False  # điều cần nhớ chỉ nói về câu đầu: tới cảnh cuối thì cất đi, vì hình đã sang chuyện khác


@dataclass(frozen=True)
class Story:
    name: str                       # tên bệnh hoặc thói quen, như người được khám hay gọi
    inputs: tuple[str, ...]         # thông tin tương ứng của mô hình
    organ: str                      # cơ quan sáng lên khi nhìn cả cơ thể (khoá của `anchor` trong mechanism.js)
    beats: tuple[Beat, ...]
    sources: tuple[str, ...]        # khoá của SOURCES


# Bản phim ngắn bỏ các cảnh này: cảnh phóng to, lát cắt não, và cảnh thuốc làm gì ở bên trong. Mỗi đoạn vẫn còn cảnh chính của nó.
CLOSER = ("mach-co", "gan-don", "dao-tuy", "cua-duong", "phe-nang", "mo-phinh", "cau-than", "dan-hoi", "trong-thanh", "dong-mau", "mau-dung", "nho-vo", "nho-tac", "te-bao",
          "vung-chet", "gan-mo", "co-chay", "mach-vanh", "dong-mau-it", "chong-dong", "te-bao-ve")

# Đoạn "Não" khi tắc mạch lớn: nhìn cả bán cầu, nhìn vào từng tế bào phóng to 2.000 lần, bổ đôi não, rồi tới nửa người bị yếu.
_DYING = Beat("thieu-mau te-bao vung-chet yeu-liet", "Não", "Vùng não sau chỗ tắc chết dần: mỗi phút mất khoảng 2 triệu tế bào.", CALL, WEAK)


def _wall(say: str, then: str = "Nhiều năm như vậy, mảng xơ vữa lớn dần, mạch hẹp lại.") -> Beat:
    """Đoạn "Mạch cổ" có thêm cảnh phóng to 500 lần: mảng xơ vữa bắt đầu trong thành mạch thế nào."""
    return Beat("trong-thanh xo-vua", "Mạch cổ", say, EARLY, then)


def _clogged(first: Beat, artery: str | Beat, stop: str, pair: str, proof: Proof, *sources: str, name: str, inputs: tuple[str, ...], organ: str, before: str = "", **words: str) -> Story:
    """Đường thường gặp nhất: cơ quan bệnh -> mảng xơ vữa ở động mạch cảnh -> cục máu đông -> não thiếu máu -> cách chặn. ``before``: cảnh chia đôi
    đi trước cảnh động mạch cổ ở đoạn "Cách chặn"; ``words``: ``then``, ``leave`` của đoạn ấy. ``artery``: câu của đoạn "Mạch cổ", hoặc cả đoạn (_wall)."""
    return Story(name, inputs, organ, (
        first,
        artery if isinstance(artery, Beat) else Beat("xo-vua", "Mạch cổ", artery, EARLY),
        Beat("cuc-mau dong-mau tac-mach", "Cục máu đông", "Mảng xơ vữa nứt, máu đông lại. Một mẩu trôi lên, làm tắc mạch não."),
        _DYING,
        Beat(f"{before} chan-lai".strip(), "Cách chặn", stop, proof=proof, pair=pair, **words),
    ), (*sources, proof.source))


# Thứ tự hiện khi không có hồ sơ nào: từ yếu tố góp nhiều ca đột quỵ nhất.
STORIES: dict[str, Story] = {
    "hypertension": _clogged(
        Beat("hypertension mach-co", "Tim và mạch", "Tim phải đẩy máu đi với áp lực cao, suốt ngày đêm.", then="Vì mạch nhỏ khắp cơ thể hẹp lại, máu khó đi qua."),
        _wall("Mỗi nhịp đập ép vào lớp lót mạch. Chỗ bị hại để mỡ xấu chui vào."),
        "Uống thuốc đều, ăn nhạt, đo huyết áp ở nhà.", "Hạ huyết áp",
        Proof("Huyết áp hạ 10 mmHg: cứ 100 ca đột quỵ tránh được khoảng 27.",
              "RR 0,73 (KTC 95%: 0,68-0,77) cho mỗi 10 mmHg tâm thu; gộp 123 thử nghiệm, 613.815 người", "ettehad", 27),
        "ritt", "park", "cipolla", "nielsen", "boren", name="Tăng huyết áp", inputs=("hypertension",), organ="heart"),
    "high_cholesterol": _clogged(
        Beat("high_cholesterol gan-don", "Gan", "Máu có nhiều mỡ xấu hơn mức gan dọn được.", then="Gan có ít tay bắt mỡ, nên mỡ ở lại trong máu."),
        _wall("Mỡ xấu chui vào thành mạch. Bạch cầu tới ăn, phình ra rồi mắc lại."),
        "Ăn ít mỡ động vật, uống thuốc theo đơn: gan có thêm tay bắt mỡ xấu.", "Hạ mỡ xấu",
        Proof("Mỡ xấu (LDL) hạ 1 mmol/L: cứ 100 ca đột quỵ tránh được khoảng 16.",
              "Giảm 16% (KTC 95%: 11-21) cho mỗi 1 mmol/L LDL, riêng tắc mạch RR 0,79; gộp 26 thử nghiệm statin", "ctt", 16),
        "goldstein", "reihner", "mustad", "ference", "boren", name="Mỡ máu cao", inputs=("high_cholesterol",), organ="liver", before="gan-mo", leave="Không chữa",
        then="Mỡ xấu trong máu giảm thì mảng xơ vữa chậm lớn."),
    "diabetes": _clogged(
        Beat("diabetes dao-tuy cua-duong", "Tụy và cơ", "Insulin thiếu hoặc kém tác dụng, đường ở lại trong máu.", then="Cơ mở ít cửa cho đường, nên đường dồn lại trong máu."),
        _wall("Đường cao lâu ngày làm hỏng lớp lót mạch, mỡ xấu dễ chui vào."),
        "Giữ đường huyết, huyết áp và mỡ máu trong mức bác sĩ đặt ra.", "Giữ cả ba số",
        Proof("Huyết áp hạ 10 mmHg: cứ 100 ca đột quỵ ở người đái tháo đường tránh được khoảng 27.",
              "RR 0,73 (KTC 95%: 0,64-0,83) cho mỗi 10 mmHg tâm thu; 40 thử nghiệm, 100.354 người đái tháo đường típ 2", "emdin", 27),
        "cabrera", "rahier", "garvey", "beckman", "kornerup", "boren", name="Đái tháo đường", inputs=("diabetes",), organ="pancreas"),
    "smoking": _clogged(
        Beat("smoking phe-nang", "Phổi", "Khói vào tận những túi khí nhỏ nhất trong phổi.", then="Vách túi rất mỏng, chất độc lọt sang máu."),
        _wall("Chất độc làm hỏng lớp lót mạch, mỡ xấu dễ chui vào. Máu cũng dễ đông hơn."),
        "Bỏ hẳn thuốc lá, càng sớm càng tốt. Khó bỏ thì nhờ bác sĩ giúp.", "Bỏ thuốc",
        Proof("Người bỏ hẳn ít bị đột quỵ hơn khoảng 23%. Hút bớt thì chưa thấy giảm.",
              "aHR 0,77 (KTC 95%: 0,74-0,81) so với người vẫn hút; hút bớt từ nửa trở lên: 1,02 (0,97-1,08); 897.975 người Hàn Quốc", "jeong", 23),
        "ochs", "knudsen", "messner", "nielsen", "boren", name="Hút thuốc", inputs=("smoking_status",), organ="lung"),
    "physical_activity": _clogged(
        Beat("physical_activity", "Cơ thể", "Ít vận động, cơ thể dùng ít đường và mỡ; huyết áp cũng dễ tăng."),
        "Mỡ máu, đường và huyết áp cao làm mảng xơ vữa lớn dần.",
        "Đi bộ nhanh 30 phút mỗi ngày.", "Vận động",
        Proof("Người vận động vừa phải ít bị đột quỵ hơn khoảng 20%.", "RR 0,80 (KTC 95%: 0,74-0,86) so với người ít vận động; gộp 19 nghiên cứu theo dõi và bệnh chứng", "lee", 20),
        "kennedy", name="Ít vận động", inputs=("physical_activity",), organ="artery", before="co-chay", leave="Ngồi nhiều",
        then="Đường và mỡ trong máu bớt đi, mảng xơ vữa chậm lớn."),
    "bmi": _clogged(
        Beat("bmi mo-phinh", "Bụng", "Mỡ thừa kéo huyết áp, đường và mỡ máu cùng tăng.", then="Tế bào mỡ quá to dễ chết, chất gây viêm vào máu."),
        "Ba thứ đó cùng làm hại thành mạch, mảng xơ vữa lớn dần.",
        "Giảm cân từ từ, và chữa huyết áp, đường, mỡ máu ngay từ bây giờ.", "Giảm cân",
        Proof("Giảm 5 kg: huyết áp hạ khoảng 4 mmHg.", "-4,44 mmHg tâm thu (KTC 95%: -5,93 đến -2,95) khi giảm 5,1 kg; 25 thử nghiệm, 4.874 người", "neter"),
        "spalding", "cinti", "mediators", name="Béo phì", inputs=("bmi",), organ="belly"),
    "kidney_disease": _clogged(
        Beat("kidney_disease cau-than", "Thận", "Thận lọc kém, muối và nước ở lại trong máu, huyết áp tăng.", then="Mỗi thận có khoảng một triệu chỗ lọc, xơ dần từng chỗ."),
        "Vôi đọng, thành mạch cứng lại; mảng xơ vữa có thể dễ nứt hơn.",
        "Ăn nhạt, giữ huyết áp, uống thuốc hạ mỡ máu nếu được kê.", "Giữ huyết áp",
        Proof("Uống thuốc hạ mỡ máu theo đơn: cứ 100 ca tắc mạch não tránh được khoảng 25.",
              "Đột quỵ không do chảy máu: RR 0,75 (KTC 95%: 0,60-0,94); thử nghiệm SHARP, 9.270 người bệnh thận mạn", "sharp", 25),
        "denic", "keller", "toyoda", "gansevoort", "pelisek", name="Bệnh thận mạn", inputs=("kidney_disease",), organ="kidney"),
    "copd": _clogged(
        Beat("copd phe-nang", "Phổi", "Đường thở viêm và hẹp lâu ngày.", then="Nhiều túi phổi vỡ, máu nhận ít oxy hơn."),
        "Chất gây viêm theo máu đi khắp nơi, có thể làm hại mạch máu.",
        "Bỏ thuốc lá, dùng thuốc phổi đều, và đo huyết áp thường xuyên.", "Bỏ thuốc lá",
        Proof("Thuốc hít giúp phổi, chưa thấy làm giảm đột quỵ; bỏ thuốc lá và hạ huyết áp thì có.",
              "Biến cố tim mạch gộp: HR 0,93 (KTC 95%: 0,75-1,14); riêng đột quỵ 31 ca so với 33 ca giả dược; thử nghiệm SUMMIT, 16.485 người", "summit"),
        "ochs", "gan", "austin", name="Phổi tắc nghẽn mạn", inputs=("copd",), organ="lung"),
    "coronary_disease": _clogged(
        Beat("coronary_disease mach-vanh", "Tim", "Mạch nuôi tim đã bị mảng xơ vữa làm hẹp.", then="Nghỉ thì đủ máu, gắng sức thì thiếu, nên đau ngực."),
        "Mạch cổ cũng hay bị: cứ 4 người bệnh này thì 1 người hẹp cả mạch cổ.",
        "Uống thuốc tim đều, và hỏi bác sĩ về siêu âm động mạch cảnh.", "Uống thuốc đều",
        Proof("Uống đều thuốc ức chế men chuyển theo đơn: cứ 100 ca đột quỵ tránh được khoảng 21.",
              "Đột quỵ 2,2% so với 2,8% (p = 0,0004); gộp HOPE, EUROPA và PEACE, 29.805 người bệnh mạch máu ổn định", "dagenais", 21),
        "uren", "jeremias", "tanimoto", name="Bệnh mạch vành", inputs=("coronary_disease",), organ="heart"),
    "heart_attack": Story("Từng nhồi máu cơ tim", ("heart_attack",), "heart", (
        Beat("heart_attack", "Tim", "Một vùng cơ tim đã chết, không còn co bóp."),
        Beat("buong-tim", "Buồng tim", "Máu đọng lại ở đó và có thể đông thành cục.", "Siêu âm tim có thể thấy cục máu đông này."),
        Beat("tu-tim tac-mach", "Cục máu đông", "Cục máu đông theo dòng máu lên não rồi kẹt lại."),
        _DYING,
        Beat("dong-mau-it tim-khoe", "Cách chặn", "Uống aspirin đúng đơn: tiểu cầu ít dính vào nhau, cục máu khó thành.", then="Khám tim định kỳ, đừng tự ngưng thuốc.", pair="Uống thuốc đều", proof=Proof(
            "Aspirin liều thấp theo đơn: cứ 100 ca đột quỵ tránh được khoảng 19.",
            "RR 0,81 (KTC 95%: 0,71-0,92); 16 thử nghiệm, 17.000 người từng nhồi máu cơ tim, đột quỵ hoặc thiếu máu não thoáng qua", "att", 19)),
    ), ("levine", "patrono", "att")),
    # Người đã từng đột quỵ được mời trước mọi người khác, nên trang của họ kể điều này đầu tiên. Cũng không phải đầu vào của mô hình.
    PRIOR: Story("Đã từng đột quỵ", (), "brain", (
        Beat("prior_stroke", "Vết cũ", "Chỗ não đã chết thành sẹo. Tập đều thì vùng quanh đó làm thay được một phần.", "Vết của bạn có thể ở chỗ khác, to hay nhỏ hơn."),
        Beat("cuc-mau dong-mau tac-mach", "Còn đó", "Nguyên nhân lần trước thường vẫn còn: mảng xơ vữa, tim rung nhĩ, hay huyết áp cao.",
             "Cứ 100 người, khoảng 11 người bị lại ngay năm đầu.", "Mảng xơ vữa nứt lần nữa, cục máu mới trôi lên não."),
        Beat("thieu-mau te-bao yeu-liet", "Não", "Vùng cạnh vết cũ chết thêm: mỗi phút mất khoảng 2 triệu tế bào.", CALL, WEAK),
        Beat("lan-nua", "Cách chặn", "Uống đủ thuốc bác sĩ cho mỗi ngày, kể cả khi thấy khoẻ. Đừng tự ngưng.",
             leave="Tự ngưng thuốc", pair="Uống đều", proof=Proof(
                 "Thuốc hạ huyết áp: cứ 100 ca đột quỵ lần nữa tránh được khoảng 28.",
                 "Giảm 28% (KTC 95%: 17-38), sau 4 năm 10% so với 14% đột quỵ lại; thử nghiệm PROGRESS, 6.105 người từng đột quỵ hoặc thiếu máu não thoáng qua ở châu Á, châu Úc và châu Âu", "progress_all", 28)),
    ), ("mena", "hara", "peng", "vnagain", "leestatin", "progress_all")),
    # Rung nhĩ không phải đầu vào của mô hình nên không có con số nào đi kèm; hồ sơ nào ghi rung nhĩ thì người đó thấy nó đầu tiên.
    AFIB: Story("Rung nhĩ", (), "heart", (
        Beat("atrial_fibrillation", "Tim", "Hai tâm nhĩ rung loạn, không bóp đều được nữa.", "Bắt mạch thấy lúc nhanh lúc chậm: đi đo điện tim."),
        Beat("tieu-nhi mau-dung", "Tiểu nhĩ", "Máu đọng trong một túi nhỏ của tâm nhĩ trái và có thể đông thành cục.",
             "Bệnh viện Bạch Mai: 18% người tắc mạch não có rung nhĩ.", "Máu đứng yên, sợi tơ dệt thành lưới giữ hồng cầu lại."),
        Beat("tu-nhi tac-mach", "Cục máu đông", "Cục máu đông rời tim, theo dòng máu lên não rồi kẹt lại."),
        _DYING,
        Beat("nhi-yen chong-dong", "Cách chặn", "Hỏi bác sĩ về thuốc chống đông. Đang uống thì đừng tự ngưng.", then="Có thuốc thì sợi tơ khó dệt thành lưới, máu khó đông.", pair="Thuốc chống đông", proof=Proof(
            "Uống thuốc chống đông theo đơn: cứ 100 ca đột quỵ tránh được khoảng 64.",
            "Giảm 64% (KTC 95%: 49-74), warfarin chỉnh liều so với không dùng; gộp 6 thử nghiệm, 2.900 người rung nhĩ không do bệnh van tim", "hart", 64)),
    ), ("joglar", "phong", "wysokinski", "hart")),
    "depression": _clogged(
        Beat("depression mach-co", "Não và mạch", "Căng thẳng kéo dài, não báo tuyến thượng thận tiết hormone.", then="Mạch nhỏ có thể co lại, huyết áp tăng."),
        "Huyết áp và phản ứng viêm có thể tăng, mạch máu chịu hại dần.",
        "Chữa trầm cảm, ngủ đủ, vận động; nhớ đo cả huyết áp.", "Giữ huyết áp",
        Proof("Chữa trầm cảm giúp bạn khoẻ lên; có giảm đột quỵ hay không thì chưa rõ.",
              "Hết triệu chứng trong 2 năm, nguy cơ vẫn cao: aHR 1,66 (KTC 95%: 1,22-2,26); nghiên cứu theo dõi HRS, 16.178 người", "gilsanz"),
        "penninx", "ulrich", "barton", "pan", name="Trầm cảm", inputs=("depression",), organ="brain"),
    "heavy_drinking": Story("Uống nhiều rượu bia", ("heavy_drinking",), "liver", (
        Beat("heavy_drinking mach-co", "Gan và mạch", "Uống nhiều lâu ngày làm huyết áp tăng.", then="Có lẽ vì mạch nhỏ kém giãn, máu khó đi qua."),
        Beat("mach-nho", "Mạch nhỏ", "Những mạch nhỏ nằm sâu trong não yếu dần vì áp lực cao.", EARLY),
        Beat("nho-vo vo-mach", "Mạch vỡ", "Một mạch vỡ ra, máu tràn vào mô não."),
        Beat("chen-ep yeu-liet", "Não", "Khối máu chèn ép não. Cách chữa ngược với tắc mạch, nên phải chụp phim.", CALL, WEAK),
        Beat("mach-yen", "Cách chặn", "Bớt rượu bia, huyết áp hạ, mạch nhỏ được nghỉ.", pair="Bớt rượu bia", proof=Proof(
            "Người uống nhiều bớt đi một nửa: huyết áp hạ khoảng 5,5 mmHg.",
            "-5,50 mmHg tâm thu (KTC 95%: -6,70 đến -4,30) ở người uống từ 6 ly mỗi ngày, mỗi ly 12 g cồn; gộp 36 thử nghiệm", "roerecke")),
    ), ("smyth", "husain", "pantoni", "takebayashi", "roerecke")),
    "age": _clogged(
        Beat("age dan-hoi", "Động mạch", "Theo năm tháng, động mạch cứng dần và huyết áp tăng theo.", then="Mỗi năm 30 triệu nhịp đập làm lá đàn hồi đứt dần."),
        "Mảng xơ vữa có nhiều thời gian để lớn lên.",
        "Tuổi không đổi được, nhưng huyết áp, mỡ máu và đường huyết thì được.", "Giữ cả ba số",
        Proof("Khoảng 90 trong 100 ca đột quỵ gắn với những điều thay đổi được.",
              "PAR 90,0% ở người trên 55 tuổi, 10 yếu tố (riêng Đông Nam Á, mọi tuổi: 97,4%); nghiên cứu bệnh chứng INTERSTROKE, 26.919 người ở 32 nước", "interstroke", 90),
        "lakatta", "orourke", "fritze", "redheuil", name="Tuổi từ 55", inputs=("age",), organ="artery"),
    "air": _clogged(
        Beat("air phe-nang", "Phổi", "Bụi mịn vào sâu trong phổi, gây viêm.", then="Hạt nhỏ nhất lọt qua vách phổi, vào máu."),
        _wall("Phản ứng viêm lan theo máu, làm hại lớp lót mạch, nơi mỡ xấu chui vào.", "Xơ vữa có thể lớn nhanh hơn, đã thấy ở mạch vành."),
        "Đeo khẩu trang lọc bụi mịn, tránh vận động ngoài trời khi không khí xấu.", "Tránh bụi mịn",
        Proof("Dùng máy lọc không khí trong nhà: huyết áp hạ khoảng 4 mmHg.",
              "-3,94 mmHg tâm thu (KTC 95%: -7,00 đến -0,89) sau trung vị 13,5 ngày; 10 thử nghiệm, 604 người không hút thuốc", "walzer"),
        "brook", "takano", "miller", "knudsen", "kaufman", "boren", name="Không khí ô nhiễm", inputs=("pm25", "no2", "unhealthy_days"), organ="lung"),
}
# Những đường khác của cùng một bệnh: huyết áp cao còn làm vỡ hoặc làm tắc mạch nhỏ nằm sâu trong não; huyết áp cao và đái tháo đường còn làm mảng xơ vữa
# mọc ở mạch ngay trong sọ, kiểu hẹp mạch hay gặp ở người châu Á. Mỗi đường là một nút riêng, chỉ hiện khi người đó có một trong những bệnh ghi ở đây.
MORE = {"bleeding": ("hypertension",), "lacunar": ("hypertension",), "intracranial": ("hypertension", "diabetes")}
STORIES["bleeding"] = Story("Huyết áp cao làm vỡ mạch", (), "brain", (
    Beat("hypertension", "Tim", "Tim phải đẩy máu đi với áp lực cao, suốt ngày đêm."),
    *STORIES["heavy_drinking"].beats[1:4],
    Beat("mach-yen", "Cách chặn", "Uống thuốc huyết áp đều, đừng tự ngưng khi thấy khoẻ.", pair="Hạ huyết áp", proof=Proof(
        "Người từng đột quỵ uống thuốc huyết áp: cứ 100 ca chảy máu não tránh được khoảng 50.",
        "Giảm 50% (KTC 95%: 26-67); thử nghiệm PROGRESS, 6.105 người từng đột quỵ hoặc thiếu máu não thoáng qua, 3,9 năm", "progress", 50)),
), ("pantoni", "takebayashi", "ich", "progress"))
STORIES["lacunar"] = Story("Tắc mạch nhỏ vì huyết áp", (), "brain", (
    STORIES["bleeding"].beats[0],
    Beat("mach-nho nho-tac", "Mạch nhỏ", "Thành những mạch nhỏ nằm sâu trong não dày lên, lòng mạch hẹp dần.", EARLY),
    Beat("o-khuyet yeu-liet", "Não", "Một mạch nhỏ tắc lại. Ổ chết chưa tới 2 cm, nhưng nằm đúng đường vận động.", CALL, WEAK),
    Beat("mach-yen", "Cách chặn", "Uống thuốc huyết áp đều, đừng tự ngưng khi thấy khoẻ.", pair="Hạ huyết áp", proof=Proof(
        "Nhóm giữ huyết áp dưới 130 ít đột quỵ lại hơn khoảng 19%, nhưng chưa chắc chắn.",
        "HR 0,81 (KTC 95%: 0,64-1,03); riêng chảy máu não 0,37 (0,15-0,95); thử nghiệm SPS3, 3.020 người vừa bị tắc mạch nhỏ", "sps3")),
), ("wardlaw", "sps3"))
STORIES["intracranial"] = Story("Hẹp mạch ngay trong sọ", (), "brain", (
    Beat("noi-so", "Mạch trong sọ", "Mảng xơ vữa còn mọc được ở mạch nằm trong sọ. Người châu Á hay gặp.", EARLY),
    Beat("noi-tac", "Cục máu đông", "Máu đông bám vào chỗ hẹp, làm tắc tại đó hoặc trôi lên tắc phía trên."),
    STORIES["diabetes"].beats[3],
    Beat("noi-yen", "Cách chặn", "Uống đều thuốc bác sĩ kê, giữ huyết áp và đường huyết.", pair="Uống thuốc đều", proof=Proof(
        "Thuốc tốt hơn stent: sau 30 ngày, 6 so với 15 trong 100 người đột quỵ hoặc chết.",
        "5,8% so với 14,7% (p = 0,002); thử nghiệm SAMMPRIS, 451 người vừa đột quỵ hoặc thiếu máu não thoáng qua, mạch trong sọ hẹp 70-99%", "sammpris")),
), ("banerjee", "cicas", "kongcun", "sammpris"))

# Người có từ hai điều trở lên có thêm một phim gộp, thay vì xem từng ấy đoạn gần giống nhau: đoạn đầu đi qua từng điều của họ
# (player.js lấy câu từ đoạn đầu của mỗi câu chuyện), rồi mọi thứ gặp nhau ở động mạch cổ. {n} là số điều của người đó.
TOGETHER = Story("cả {n} điều", (), "neck", (
    Beat("", "Cơ thể", ""),
    Beat("hop-luu trong-thanh xo-vua", "Mạch cổ", "Cả {n} điều gặp nhau ở động mạch cổ, đường máu lên não.", EARLY, "Ở đó, mảng xơ vữa lớn dần qua nhiều năm."),
    *STORIES["hypertension"].beats[2:4],
    Beat("chan-lai", "Cách chặn", "Không cần sửa hết một lúc. Bắt đầu từ một điều.", pair="Sửa dần", proof=Proof(
        "Người giữ tốt huyết áp, mỡ máu, đường huyết và lối sống ít bị đột quỵ hơn khoảng 48%.",
        "HR 0,52 (KTC 95%: 0,35-0,76), điểm Life's Simple 7 từ 10 trở lên so với 4 trở xuống; theo dõi 22.914 người Mỹ từ 45 tuổi", "kulshreshtha", 48)),
), ("song", "parish", "boren", "kulshreshtha"))

# Nếu đột quỵ vẫn xảy ra: gọi 115 sớm thì bác sĩ làm được gì. Không thuộc riêng bệnh nào, nên ai cũng mở được, kể cả người chưa có điều gì.
RESCUE = Story("Gọi 115 sớm cứu được gì", (), "brain", (
    Beat("yeu-liet", "Nhận ra", "Méo miệng, yếu tay chân, nói khó: gọi 115, đừng chờ tự khỏi.", "Nói rõ: nghi đột quỵ, bắt đầu lúc mấy giờ."),
    Beat("lay-cuc-mau", "Bệnh viện", "Bác sĩ dùng thuốc làm tan cục máu, hoặc luồn ống nhỏ kéo nó ra.", "Phải chụp phim trước. Thuốc thường chỉ dùng trong 4,5 giờ đầu."),
    Beat("te-bao-ve song-lai", "Não", "Máu về sớm thì vùng tím sống lại. Về muộn thì nó cũng chết.", leave="Đến muộn", pair="Đến sớm", proof=Proof(
        "Dùng thuốc trong 3 giờ: thêm 10 trong 100 người gần như lành hẳn. Tới 4,5 giờ: còn 5.",
        "mRS 0-1 sau 3-6 tháng: trong 3 giờ 32,9% so với 23,1%, từ 3 đến 4,5 giờ 35,3% so với 30,1%; gộp 9 thử nghiệm alteplase, 6.756 người. Chảy máu não gây tử vong: 2,7% so với 0,4%", "emberson")),
), ("emberson", "goyal", "zhang", "byt", "bachmai"))

# Vì sao mỗi người đột quỵ một kiểu: mỗi vùng não lo một việc. Năm cảnh đầu tô màu ngay trên mạch máu và các hồi não của lưới giải phẫu, không vẽ thêm. Cũng dành cho mọi người.
MAP = Story("Tắc ở đâu, mất gì?", (), "brain", (
    Beat("ba-mach mat-trong ban-do", "Bản đồ não", "Ba cặp động mạch chia nhau nuôi vỏ não.", "Riêng động mạch não giữa nuôi hơn nửa đại não.", then="Mỗi vùng một việc. Mạch nào tắc thì mất việc ở đó.", first=True),
    Beat("vung-cu-dong", "Cử động", "Tắc động mạch não giữa: thường mặt và tay yếu hơn chân. Động mạch não trước: chân yếu hơn.", "Não trái lo bên phải, não phải lo bên trái.", proof=Proof(
        "Cứ 100 người đột quỵ, khoảng 82 người yếu liệt, 45 người bị tê.",
        "Yếu liệt 81,6% (KTC 95%: 78,1-85,1), rối loạn cảm giác 44,5% (40,0-49,0); 474 ca đột quỵ lần đầu phải nằm viện, nghiên cứu ARIC ở Mỹ", "rathore")),
    Beat("vung-noi", "Nói và hiểu", "Tắc ở đây thì nói khó, hoặc nghe mà không hiểu.", "Ở phần lớn mọi người, hai vùng này nằm bên trái.", proof=Proof(
        "Cứ 100 người đột quỵ, khoảng 24 người nói khó.",
        "24,0% (KTC 95%: 20,2-27,9) trong 474 ca đột quỵ lần đầu phải nằm viện, nghiên cứu ARIC ở Mỹ", "rathore")),
    Beat("vung-nhin", "Nhìn", "Phía sau não lo việc nhìn. Tắc ở đây thì mất nửa tầm nhìn, dù mắt không hỏng.", proof=Proof(
        "Cứ 100 người đột quỵ, khoảng 15 người mất nửa tầm nhìn.",
        "14,6% (KTC 95%: 11,4-17,7) trong 474 ca đột quỵ lần đầu phải nằm viện, nghiên cứu ARIC ở Mỹ", "rathore")),
    Beat("song-lai", "Đi ngay", RESCUE.beats[0].say, leave="Đến muộn", pair="Đến sớm"),
), ("kim", "liu", "rathore", "precentral", "cortex", "sylvius", "knecht", "kumral", "emberson"))

# Thiếu máu não thoáng qua: dấu hiệu tự hết nên hay bị bỏ qua, mà đột quỵ thật thường tới ngay sau đó. Cũng dành cho mọi người.
PASSING = Story("Méo miệng rồi tự hết?", (), "brain", (
    Beat("thoang-qua", "Vài phút", "Miệng méo, tay yếu, rồi vài phút sau tự hết.", "Thường là cục máu nhỏ kẹt lại rồi tự tan."),
    Beat("cuc-mau tac-mach", "Mạch cổ", "Nhưng chỗ nứt vẫn còn đó. Cục máu sau có thể không tan.", proof=Proof(
        "Cứ 100 người thì khoảng 5 người đột quỵ thật trong 90 ngày, một nửa ngay hai ngày đầu.",
        "4,7% (KTC 95%: 3,3-6,4) trong 90 ngày, 2,4% (1,8-3,2) trong 2 ngày; gộp từ 68 nghiên cứu, 206.455 người", "shahjouei")),
    Beat("dong-mau-it", "Đi ngay", "Đi bệnh viện ngay, dù đã hết.", "Bác sĩ tìm chỗ hẹp, cho thuốc chặn cục máu đông.", leave="Ở nhà chờ", pair="Đi khám ngay", proof=Proof(
        "Nơi chữa ngay trong ngày: đột quỵ sau đó ít đi khoảng 80%.",
        "Đột quỵ trong 90 ngày: 2,1% so với 10,3%, HR 0,20 (KTC 95%: 0,08-0,49); EXPRESS, so trước và sau khi đổi cách làm, 591 người ở Oxford, Anh", "express", 80)),
), ("asa", "shahjouei", "express"))

# Đột quỵ khi thức giấc: không biết tắc từ mấy giờ, nên nhiều người tự cho là đã muộn rồi ở nhà. Ảnh chụp não trả lời thay cho đồng hồ.
# Phải nói đủ hai vế: vẫn đáng đi, và không phải ai cũng còn kịp; nếu không, phim thành lời khuyên rằng cứ từ từ. Cũng dành cho mọi người.
WAKING = Story("Ngủ dậy mới thấy yếu tay?", (), "brain", (
    Beat("ngu-dem", "Ban đêm", "Đang ngủ, mạch não có thể bị tắc mà không ai hay.", "Nên không biết tắc từ mấy giờ.", proof=Proof(
        "Cứ 100 ca đột quỵ, khoảng 14 đến 19 ca ngủ dậy mới thấy.",
        "14,3% trong 1.854 ca nhồi máu não vào cấp cứu ở vùng Cincinnati, Mỹ, năm 2005; 19,0% trong 60.320 ca đột quỵ ở Na Uy, 2012 đến 2019 (Søyland và cộng sự 2022)", "mackey")),
    Beat("yeu-liet", "Sáng dậy", "Ngủ dậy thấy méo miệng, yếu tay: gọi 115 ngay, đừng tự nghĩ là muộn.", "Nói giờ đi ngủ, lúc cuối còn bình thường."),
    Beat("chup-nao", "Chụp não", "Ảnh chụp não cho biết chỗ nào đã chết, chỗ nào còn cứu được.", "Mỗi người lan nhanh chậm khác nhau.", proof=Proof(
        "Ảnh chụp còn tốt, dùng thuốc: 53 trong 100 người gần như lành hẳn. Không dùng: 42.",
        "mRS 0-1 sau 90 ngày: 53,3% so với 41,8%; thử nghiệm WAKE-UP, 503 người không rõ giờ bắt đầu, chọn bằng cộng hưởng từ. Chảy máu não có triệu chứng: 2,0% so với 0,4%", "wakeup")),
    Beat("lay-cuc-mau song-lai", "Còn kịp", "Còn chỗ cứu được thì vẫn kéo cục máu ra, có khi tới 24 giờ.", "Không phải ai cũng còn kịp, nên đi ngay.", leave="Nghĩ là muộn", pair="Vẫn gọi 115", proof=Proof(
        "Còn kịp mà kéo cục máu: 45 trong 100 người tự lo được cho mình. Không kéo: 17.",
        "mRS 0-2 sau 90 ngày: 45% so với 17%; DEFUSE 3, 182 người chữa sau 6 đến 16 giờ, một nửa là ngủ dậy mới thấy. Ở Bệnh viện Nhân dân 115, TP.HCM, kéo sau 6 đến 24 giờ: 45,9% trong 122 người (2022 đến 2024)", "defuse3")),
), ("mackey", "soyland", "wakeup", "dawn", "defuse3", "evtvn"))

# Đột quỵ phía sau não: miệng có thể không méo, tay có thể không yếu, nên hay bị tưởng là rối loạn tiền đình. Cũng dành cho mọi người.
BALANCE = Story("Đột ngột mất thăng bằng?", (), "brain", (
    Beat("mach-gay", "Sau cổ", "Hai động mạch chui qua xương cổ, lên nuôi phần sau của não.", "Phần này giữ thăng bằng và điều khiển hai mắt."),
    Beat("rach-mach", "Thành mạch", "Ở người trẻ và trung niên, lớp lót có khi bị rách, máu chui vào thành mạch.",
         "Có khi sau chấn thương cổ. Đừng để ai bẻ cổ mạnh."),
    Beat("tieu-nao nga-nghieng", "Não", "Đột ngột đi không vững, nhìn đôi, chóng mặt. Miệng có thể không méo.", proof=Proof(
        "Cứ 100 ca nhồi máu não, khoảng 14 ca không méo miệng, không yếu tay, không nói khó.",
        "14,1% trong 736 ca nhồi máu não ở một bệnh viện Mỹ, năm 2014; tính thêm mất thăng bằng, yếu chân và mắt nhìn kém thì chỉ còn sót 4,4%", "aroor")),
    Beat("rach-lanh", "Đi ngay", "Gọi 115 ngay. Nói rõ nếu vừa đau cổ hoặc bị vặn cổ.", "Bác sĩ chụp mạch cổ, cho thuốc chặn cục máu đông.", leave="Ở nhà chờ", pair="Chữa ngay", proof=Proof(
        "Rách mạch cổ được chữa: cứ 100 người, khoảng 2 người đột quỵ lại trong một năm.",
        "6 trong 250 người (2,4%); thử nghiệm CADISS ở Anh và Úc, so hai loại thuốc chặn cục máu đông, không có nhóm để yên", "cadiss")),
), ("biller", "kawchuk", "searls", "aroor", "cadiss"))

# Dạng đột quỵ thứ ba, sau nhồi máu não và chảy máu trong não: túi phình ở đáy não vỡ, máu tràn quanh não. Người bệnh có khi chỉ đau đầu.
# Cứ 100 người thì vài người có túi mà không biết, nên phim phải nói luôn là nhiều túi nằm yên; số ở Thượng Hải cao gấp đôi số gộp trên thế giới, ghi cả hai.
HEADACHE = Story("Đột ngột đau đầu dữ dội?", (), "brain", (
    Beat("tui-phinh", "Đáy não", "Chỗ mạch não chia nhánh có khi phình thành một cái túi.", "Phần lớn rất nhỏ, và nhiều túi nằm yên.", proof=Proof(
        "Cứ 100 người lớn, khoảng 3 đến 7 người có túi này mà không biết.",
        "3,2% (1,9 đến 5,2%), gộp 94.912 người ở 21 nước; ở Thượng Hải 7,0% (6,3 đến 7,7%) trong 4.813 người 35 đến 75 tuổi, 90,2% túi nhỏ hơn 5 mm (Li và cộng sự 2013)", "vlak")),
    Beat("tui-mong", "Thành túi", "Có túi mỏng dần vì thành không có lớp cơ. Hút thuốc, huyết áp cao thì dễ vỡ hơn.", proof=Proof(
        "Hút thuốc: hay bị chảy máu kiểu này gấp khoảng 2 lần. Huyết áp cao: khoảng 2,5 lần.",
        "Theo dõi dọc: đang hút thuốc 2,2 lần (1,3 đến 3,6), tăng huyết áp 2,5 lần (2,0 đến 3,1), uống nhiều rượu 2,1 lần (1,5 đến 2,8); gộp 14 nghiên cứu", "feigin")),
    Beat("vo-tui mau-quanh-nao", "Túi vỡ", "Túi vỡ, máu phun ra quanh não.", "Miệng có thể không méo, tay có thể không yếu.", then="Đau đầu dữ dội ngay lập tức, như chưa từng đau.", proof=Proof(
        "Cứ 100 người đau đầu kiểu này, khoảng 25 người đang chảy máu quanh não.",
        "25% (18 đến 32%) trong 148 người đau đầu dữ dội đột ngột tới khám bác sĩ gia đình ở Hà Lan; tính cả các bệnh nặng khác là 37%", "linn")),
    Beat("dat-cuon", "Đi ngay", "Gọi 115 ngay. Bác sĩ lấp kín túi trước khi nó vỡ lần nữa.", "Luồn cuộn kim loại rất nhỏ, hoặc mổ kẹp cổ túi.", leave="Ở nhà chờ", pair="Chữa ngay", proof=Proof(
        "Chụp não trong 6 giờ đầu: sót khoảng 1 trong 100 ca. Chụp muộn hơn: sót khoảng 14.",
        "Chụp cắt lớp. Trong 6 giờ: độ nhạy 98,7% (97,1 đến 99,4%), gộp 5 nghiên cứu, khoảng 8.907 người. Sau 6 giờ: sót 17 trong 119 ca, độ nhạy 85,7% (78,3 đến 90,9%), 11 bệnh viện Canada (Perry và cộng sự 2011)", "dubosh")),
), ("vlak", "minghua", "frosen", "feigin", "linn", "dubosh", "perry", "luong"))
EXTRAS = {"rescue": RESCUE, "map": MAP, "passing": PASSING, "waking": WAKING, "balance": BALANCE, "headache": HEADACHE}          # phim cho mọi người, không thuộc bệnh nào; chiếu theo thứ tự này sau phim của chính họ


@dataclass(frozen=True)
class Ask:
    """Một câu hỏi lại sau phim. Không phải chấm điểm người bệnh, mà để biết mình nói đã rõ chưa: câu nào họ còn phân vân thì nơi khám nói lại câu đó."""

    ask: str
    picks: tuple[str, ...]      # các lựa chọn; PLACES thì bấm được ngay trên cơ thể 3D
    right: int                  # lựa chọn đúng là cái thứ mấy, tính từ 0
    why: str                    # nói lại, hiện sau khi bấm, dù đúng hay sai
    topic: str                  # nhân viên đọc: điều cần nói lại
    scene: str = ""             # cảnh lúc hỏi; trống là cả cơ thể
    back: str = ""              # cảnh chiếu lại khi trả lời; trống là cảnh cuối của phim
    exact: str = ""             # con số gốc của câu nói lại, cho bác sĩ duyệt
    cite: str = ""              # tên bài báo của con số đó, có trong COMMON_SOURCES


PLACES = ("Đầu", "Cổ", "Tim", "Bụng")               # đi cùng SPOTS trong mechanism.js
_WHERE = "chỗ bệnh làm hại mạch máu"
ASKS: dict[str, Ask] = {
    "co": Ask("Phim vừa rồi, mạch máu hẹp dần ở đâu?", PLACES, 1, "Mảng xơ vữa làm hẹp động mạch cổ, đường máu lên não.", _WHERE, back="xo-vua"),
    "tim": Ask("Phim vừa rồi, cục máu đông hình thành ở đâu?", PLACES, 2, "Máu đọng trong buồng tim, đông lại rồi trôi lên não.", _WHERE, back="buong-tim"),
    "nhi": Ask("Phim vừa rồi, máu đọng lại ở đâu?", PLACES, 2, "Máu đọng trong một túi nhỏ của tim, đông lại rồi trôi lên não.", _WHERE, back="tieu-nhi"),
    "vo": Ask("Phim vừa rồi, mạch máu vỡ ở đâu?", PLACES, 0, "Mạch nhỏ nằm sâu trong não vỡ ra, máu tràn vào não.", _WHERE, back="vo-mach"),
    "nho": Ask("Phim vừa rồi, mạch máu tắc ở đâu?", PLACES, 0, "Mạch nhỏ nằm sâu trong não dày lên rồi tắc.", _WHERE, back="mach-nho"),
    "so": Ask("Phim vừa rồi, mạch máu hẹp dần ở đâu?", PLACES, 0, "Mảng xơ vữa làm hẹp mạch nằm ngay trong sọ.", _WHERE, back="noi-so"),
    # Hai lựa chọn sai là việc người nhà hay làm: cho nằm nghỉ, chích máu đầu ngón tay (Truong và cộng sự 2024, 328 ca ở Thanh Hóa)
    "goi": Ask("Người nhà bỗng méo miệng, yếu một tay. Làm gì trước?", ("Cho nằm nghỉ, chờ đỡ", "Gọi 115 ngay", "Chích máu đầu ngón tay"), 1,
               "Mỗi phút chậm mất khoảng 2 triệu tế bào não. Đừng chờ.", "gọi 115 ngay khi méo miệng, yếu tay chân, nói khó", "yeu-liet", "te-bao-ve"),
    "thuoc": Ask("Thấy người khỏe rồi. Thuốc bác sĩ kê thì sao?", ("Uống tiếp, muốn đổi thì hỏi bác sĩ", "Ngưng, vì đã khỏi", "Uống bớt một nửa"), 0,
                 "Khỏe chưa phải là hết bệnh. Người uống thuốc không đều hay bị đột quỵ hơn.", "đừng tự ngưng hay bớt thuốc",
                 exact="Tử vong vì đột quỵ: OR 3,01 (KTC 95%: 2,37-3,83) sau 10 năm; 73.527 người tăng huyết áp, Phần Lan",
                 cite="Herttua và cộng sự, Eur Heart J 2013;34:2933-2939"),
    "hut": Ask("Hút ít đi một nửa đã đủ chưa?", ("Đủ rồi", "Chưa, phải bỏ hẳn"), 1, "Bỏ hẳn thì đột quỵ ít đi khoảng 23%. Hút bớt thì chưa thấy giảm.", "phải bỏ hẳn thuốc lá, hút bớt chưa đủ"),
}
_WHERE_OF = {PRIOR: "", AFIB: "nhi", "heart_attack": "tim", "bleeding": "vo", "heavy_drinking": "vo", "lacunar": "nho", "intracranial": "so"}
_PILLS = ("hypertension", "high_cholesterol", "diabetes", "kidney_disease", "coronary_disease", "heart_attack", PRIOR, AFIB, "bleeding", "lacunar", "intracranial")


def asks_of(key: str) -> tuple[str, ...]:
    """Hỏi gì sau phim của một bệnh: bệnh làm hại chỗ nào, khi nào gọi 115, và điều hay làm sai nhất của riêng bệnh đó nếu có."""
    return (*filter(None, [_WHERE_OF.get(key, "co")]), "goi", *(["thuoc"] if key in _PILLS else ["hut"] if key == "smoking" else []))          # người đã đột quỵ: nguyên nhân mỗi người một khác, nên không hỏi chỗ nào


def recalled(marks: Mapping[str, int]) -> dict[str, Any] | None:
    """Đọc lại câu trả lời đã lưu, cho nhân viên: nhớ đúng mấy câu, và nên nói lại điều gì."""
    known = {key: ok for key, ok in marks.items() if key in ASKS}
    return {"clear": sum(map(bool, known.values())), "of": len(known), "again": [ASKS[key].topic for key, ok in known.items() if not ok]} if known else None


# Mỗi thông tin của mô hình -> câu chuyện của nó, hoặc None khi mối liên quan là gián tiếp và không có chỗ nào để chỉ.
STORY_OF: dict[str, str | None] = {name: next((key for key, story in STORIES.items() if name in story.inputs), None) for name in FEATURE_NAMES}

START = "Tim đập, máu lên não."
START_ONE = "Màu cam là chỗ bị ảnh hưởng. Bấm để xem nó dẫn tới đột quỵ ra sao."
START_MANY = "Màu cam là chỗ bị ảnh hưởng."
TRACE = "Điện tim: nhịp cách nhau không đều"      # cạnh đường điện tim, khi quả tim trong hình rung nhĩ
LEFT_ALONE = "Để yên"                                # tên nửa trái của khung chia đôi; nửa phải là Beat.pair
CHOOSE = "Chọn một việc để bắt đầu"                 # nút hiện khi hết phim, trên trang có danh sách việc nên làm
CHECK = "Thử nhớ lại: {n} câu"                      # nút hiện khi hết phim, mở phần hỏi lại
CHECK_SEEN = "Nơi khám sẽ thấy câu nào còn chưa rõ, để nói lại với bạn."      # nói trước khi hỏi, trên trang riêng của bệnh nhân
CHECK_CLEAR = "Bạn nắm rõ rồi. Kể lại cho người nhà cùng biết nhé."
CHECK_AGAIN = "Còn {n} điều chưa rõ. Bạn hỏi lại nơi khám, hoặc xem lại phim."
CHECK_FIRST = "Chưa cần đúng. Xem xong sẽ hỏi lại, để biết phim có giúp bạn không."      # hỏi trước khi xem, khi nơi khám đang đo
LAYERS = (("skin", "Da", True), ("skull", "Sọ", False), ("cortex", "Não", True), ("artery", "Mạch máu", True), ("heart", "Tim", True),
          ("lung", "Phổi", True), ("belly", "Gan, tụy, thận", True))

# khoá -> (nội dung lấy từ nguồn, trích dẫn, đường dẫn). Đã đối chiếu tiêu đề và tóm tắt trên PubMed.
SOURCES: dict[str, tuple[str, str, str]] = {
    "cipolla": ("Tăng huyết áp làm tổn thương lớp lót, làm cứng động mạch lớn và hại mạch nhỏ trong não", "Cipolla và cộng sự, J Cereb Blood Flow Metab 2018;38:2129-2149",
                "https://doi.org/10.1177/0271678X18800589"),
    "ritt": ("Mạch nhỏ ở đáy mắt người tăng huyết áp chưa uống thuốc: thành dày so với lòng mạch 0,36, người khoẻ 0,28", "Ritt và cộng sự, J Hypertens 2008;26:1427-1434", "https://doi.org/10.1097/HJH.0b013e3282ffdc66"),
    "park": ("Mạch nhỏ hẹp lại là tổn thương hay gặp nhất ở người tăng huyết áp nhẹ", "Park và Schiffrin, J Hypertens 2001;19:921-930", "https://doi.org/10.1097/00004872-200105000-00013"),
    "ettehad": ("Hạ huyết áp tâm thu 10 mmHg: nguy cơ đột quỵ còn 0,73 lần", "Ettehad và cộng sự, Lancet 2016;387:957-967", "https://doi.org/10.1016/S0140-6736(15)01225-8"),
    "mena": ("Ổ nhồi máu não cũ: mô chết được dọn dần, để lại hốc và sẹo; 137 ca, từ 1 ngày tới 53 năm", "Mena và cộng sự, Acta Neuropathologica 2004;108:524-530", "https://doi.org/10.1007/s00401-004-0918-z"),
    "hara": ("Sau tổn thương, vùng não còn lành sắp xếp lại và làm thay được một phần; tập luyện giúp việc đó", "Hara, Journal of Nippon Medical School 2015;82:4-13", "https://doi.org/10.1272/jnms.82.4"),
    "peng": ("313.162 người đột quỵ lần đầu ở Úc và New Zealand: 11,0% bị lại sau 1 năm, 19,8% sau 5 năm, 26,8% sau 10 năm", "Peng và cộng sự, Stroke 2022;53:2538-2548", "https://doi.org/10.1161/STROKEAHA.121.038155"),
    "vnagain": ("951 người nằm viện vì đột quỵ ở 6 bệnh viện Việt Nam: 17,5% là bị lại; người tăng huyết áp hay bị lại hơn, OR 1,93", "Pham và cộng sự, Nutrients 2023;15:2305", "https://doi.org/10.3390/nu15102305"),
    "leestatin": ("45.151 người tắc mạch não ở Đài Loan: thôi thuốc statin thì hay bị lại hơn, aHR 1,42 (KTC 95%: 1,28-1,57)", "Lee và cộng sự, Journal of the American Heart Association 2017;6:e005658", "https://doi.org/10.1161/JAHA.117.005658"),
    "progress_all": ("Hạ huyết áp ở 6.105 người từng đột quỵ hoặc thiếu máu não thoáng qua: đột quỵ lần nữa giảm 28%", "Thử nghiệm PROGRESS, Lancet 2001;358:1033-1041", "https://doi.org/10.1016/S0140-6736(01)06178-5"),
    "progress": ("Hạ huyết áp ở người từng đột quỵ: chảy máu não giảm 50%, tắc mạch não giảm 24%", "Thử nghiệm PROGRESS, Stroke 2004;35:116-121",
                 "https://doi.org/10.1161/01.STR.0000106480.76217.6F"),
    "wardlaw": ("Tắc mạch nhỏ trong não: ổ chết dưới 20 mm, khoảng 1/4 số ca tắc mạch não", "Wardlaw và cộng sự, Lancet Neurol 2013;12:483-497",
                "https://doi.org/10.1016/S1474-4422(13)70060-7"),
    "sps3": ("Hạ huyết áp sau khi bị tắc mạch nhỏ", "SPS3 Study Group, Lancet 2013;382:507-515", "https://doi.org/10.1016/S0140-6736(13)60852-1"),
    "banerjee": ("Mảng xơ vữa ở mạch lớn trong sọ: máu đông tại chỗ, và những đường khác làm tắc mạch não", "Banerjee và Chimowitz, Circ Res 2017;120:502-513",
                 "https://doi.org/10.1161/CIRCRESAHA.116.308441"),
    "cicas": ("46,6% trong 2.864 người Trung Quốc vừa thiếu máu não có mạch trong sọ hẹp từ một nửa trở lên", "Nghiên cứu CICAS, Stroke 2014;45:663-669",
              "https://doi.org/10.1161/STROKEAHA.113.003508"),
    "kongcun": ("Người Trung Quốc từ 40 tuổi chưa đột quỵ: 7,6% đã hẹp mạch trong sọ; tăng huyết áp và đái tháo đường đều gắn với chỗ hẹp đó", "Sun và cộng sự, Eur J Neurol 2020;27:729-735",
                "https://doi.org/10.1111/ene.14144"),
    "sammpris": ("Hẹp nặng mạch trong sọ: điều trị bằng thuốc tốt hơn thêm đặt stent", "Thử nghiệm SAMMPRIS, N Engl J Med 2011;365:993-1003", "https://doi.org/10.1056/NEJMoa1105335"),
    "ctt": ("Mỡ xấu (LDL) hạ 1 mmol/L: đột quỵ giảm 16%", "Cholesterol Treatment Trialists, Lancet 2010;376:1670-1681", "https://doi.org/10.1016/S0140-6736(10)61350-5"),
    "emdin": ("Người đái tháo đường típ 2, huyết áp tâm thu hạ 10 mmHg: nguy cơ đột quỵ còn 0,73 lần", "Emdin và cộng sự, JAMA 2015;313:603-615", "https://doi.org/10.1001/jama.2014.18574"),
    "jeong": ("Bỏ hẳn thuốc lá: nguy cơ đột quỵ còn 0,77 lần; chỉ hút bớt thì chưa thấy giảm", "Jeong và cộng sự, Eur Heart J 2021;42:4141-4153", "https://doi.org/10.1093/eurheartj/ehab578"),
    "neter": ("Giảm 5,1 kg: huyết áp tâm thu hạ 4,4 mmHg", "Neter và cộng sự, Hypertension 2003;42:878-884", "https://doi.org/10.1161/01.HYP.0000094221.86888.AE"),
    "sharp": ("Người bệnh thận mạn uống thuốc hạ mỡ máu: đột quỵ không do chảy máu còn 0,75 lần", "Thử nghiệm SHARP, Lancet 2011;377:2181-2192", "https://doi.org/10.1016/S0140-6736(11)60739-3"),
    "summit": ("Thuốc hít cho người phổi tắc nghẽn mạn chưa làm giảm biến cố tim mạch, kể cả đột quỵ", "Thử nghiệm SUMMIT, Heart 2017;103:1536-1542", "https://doi.org/10.1136/heartjnl-2016-310897"),
    "dagenais": ("Thuốc ức chế men chuyển ở người bệnh mạch máu ổn định: đột quỵ 2,2% so với 2,8%", "Dagenais và cộng sự, Lancet 2006;368:581-588", "https://doi.org/10.1016/S0140-6736(06)69201-5"),
    "att": ("Aspirin ở người từng nhồi máu cơ tim hoặc đột quỵ: nguy cơ đột quỵ còn 0,81 lần", "Antithrombotic Trialists, Lancet 2009;373:1849-1860", "https://doi.org/10.1016/S0140-6736(09)60503-1"),
    "gilsanz": ("Hết triệu chứng trầm cảm trong 2 năm, nguy cơ đột quỵ vẫn cao hơn", "Gilsanz và cộng sự, J Am Heart Assoc 2015;4:e001923", "https://doi.org/10.1161/JAHA.115.001923"),
    "roerecke": ("Người uống từ 6 ly mỗi ngày bớt một nửa: huyết áp tâm thu hạ 5,5 mmHg", "Roerecke và cộng sự, Lancet Public Health 2017;2:e108-e120", "https://doi.org/10.1016/S2468-2667(17)30003-8"),
    "interstroke": ("Mười yếu tố thay đổi được gắn với 90,0% nguy cơ đột quỵ ở người trên 55 tuổi", "Nghiên cứu INTERSTROKE, Lancet 2016;388:761-775", "https://doi.org/10.1016/S0140-6736(16)30506-2"),
    "walzer": ("Lọc không khí trong nhà: huyết áp tâm thu hạ khoảng 4 mmHg", "Walzer và cộng sự, Hypertension 2020;76:44-50", "https://doi.org/10.1161/HYPERTENSIONAHA.119.14456"),
    "goldstein": ("Mỡ xấu (LDL) rời khỏi máu phần lớn qua thụ thể ở gan; thụ thể tụ ở các hố nhỏ, bắt mỡ rồi chìm vào trong tế bào", "Goldstein và Brown, Cell 2015;161:161-172", "https://doi.org/10.1016/j.cell.2015.01.036"),
    "reihner": ("Uống pravastatin 3 tuần: thụ thể bắt mỡ xấu ở gan tăng 180%, mỡ xấu trong máu giảm 39%", "Reihnér và cộng sự, N Engl J Med 1990;323:224-228", "https://doi.org/10.1056/NEJM199007263230403"),
    "mustad": ("Ăn ít mỡ no (từ 15% xuống 6% năng lượng): thụ thể bắt mỡ xấu tăng 10,5%, mỡ xấu trong máu giảm 11,8%", "Mustad và cộng sự, J Lipid Res 1997;38:459-468", "https://pubmed.ncbi.nlm.nih.gov/9101427/"),
    "ference": ("Mỡ xấu (LDL) gây ra xơ vữa động mạch", "Hội Xơ vữa động mạch châu Âu, Eur Heart J 2017;38:2459-2472", "https://doi.org/10.1093/eurheartj/ehx144"),
    "boren": ("Mảng xơ vữa bắt đầu: mỡ xấu chui qua lớp lót rồi mắc lại, bạch cầu ăn mỡ thành tế bào bọt", "Hội Xơ vữa động mạch châu Âu, Eur Heart J 2020;41:2313-2330",
              "https://doi.org/10.1093/eurheartj/ehz962"),
    "nielsen": ("Mỡ xấu vào thành mạch nhiều hay ít: do nồng độ trong máu và do lớp lót; huyết áp cao và khói thuốc có thể làm lớp lót dễ lọt hơn", "Nielsen, Atherosclerosis 1996;123:1-15",
                "https://doi.org/10.1016/0021-9150(96)05802-9"),
    "kornerup": ("Người đái tháo đường típ 2: mỡ xấu lọt khỏi lòng mạch 5,4% mỗi giờ, người khoẻ 4,1%", "Kornerup và cộng sự, Arterioscler Thromb Vasc Biol 2002;22:1168-1174",
                 "https://doi.org/10.1161/01.ATV.0000022849.26083.FA"),
    "kaufman": ("Theo dõi 10 năm: nơi nhiều bụi mịn hơn, vôi ở động mạch vành tăng nhanh hơn; thành động mạch cảnh thì chưa thấy dày lên nhanh hơn", "Kaufman và cộng sự, Lancet 2016;388:696-704",
                "https://doi.org/10.1016/S0140-6736(16)00378-0"),
    "cabrera": ("Đảo tụy của người: khoảng 55% là tế bào beta, nằm xen lẫn và phần lớn sát mao mạch", "Cabrera và cộng sự, Proc Natl Acad Sci USA 2006;103:2334-2339", "https://doi.org/10.1073/pnas.0510790103"),
    "rahier": ("Đái tháo đường típ 2, tế bào beta mất dần: ít hơn 24% ở người bệnh dưới 5 năm, ít hơn 54% ở người bệnh trên 15 năm", "Rahier và cộng sự, Diabetes Obes Metab 2008;10 (phụ bản 4):32-42", "https://doi.org/10.1111/j.1463-1326.2008.00969.x"),
    "garvey": ("Insulin gọi cửa cho đường (GLUT4) ra màng sợi cơ: gấp 2,8 lần ở người khoẻ, chỉ 1,5 lần ở người đái tháo đường", "Garvey và cộng sự, J Clin Invest 1998;101:2377-2386", "https://doi.org/10.1172/JCI1557"),
    "beckman": ("Đái tháo đường làm hỏng mạch máu và thúc đẩy xơ vữa", "Beckman và cộng sự, JAMA 2002;287:2570-2581", "https://doi.org/10.1001/jama.287.19.2570"),
    "messner": ("Thuốc lá làm hỏng lớp lót mạch, khiến máu dễ đông; bỏ thuốc hiệu quả nhất", "Messner và Bernhard, Arterioscler Thromb Vasc Biol 2014;34:509-515",
                "https://doi.org/10.1161/ATVBAHA.113.300156"),
    "kennedy": ("Vận động làm cơ tự đưa thêm cửa cho đường ra màng, cả ở người đái tháo đường", "Kennedy và cộng sự, Diabetes 1999;48:1192-1197", "https://doi.org/10.2337/diabetes.48.5.1192"),
    "lee": ("Nguy cơ đột quỵ thấp hơn 20% ở người vận động vừa phải, 27% ở người vận động nhiều", "Lee và cộng sự, Stroke 2003;34:2475-2481", "https://doi.org/10.1161/01.STR.0000091843.02517.9D"),
    "mediators": ("76% phần nguy cơ đột quỵ do thừa cân đi qua huyết áp, mỡ máu và đường huyết", "Phân tích gộp 97 nghiên cứu, Lancet 2014;383:970-983",
                  "https://doi.org/10.1016/S0140-6736(13)61836-X"),
    "toyoda": ("Bệnh thận mạn là yếu tố nguy cơ đã xác lập của đột quỵ, nặng hơn ở người châu Á", "Toyoda và Ninomiya, Lancet Neurol 2014;13:823-833", "https://doi.org/10.1016/S1474-4422(14)70026-2"),
    "gansevoort": ("Vì sao bệnh thận mạn làm hại tim mạch", "Gansevoort và cộng sự, Lancet 2013;382:339-352", "https://doi.org/10.1016/S0140-6736(13)60595-4"),
    "pelisek": ("Mảng xơ vữa ở cổ của người bệnh thận mạn nhiều vôi hơn và hay nứt hơn", "Pelisek và cộng sự, Eur J Vasc Endovasc Surg 2010;39:11-16", "https://doi.org/10.1016/j.ejvs.2009.09.024"),
    "spalding": ("Ở người lớn, số tế bào mỡ gần như không đổi dù béo lên hay gầy đi; béo lên là do tế bào to ra", "Spalding và cộng sự, Nature 2008;453:783-787", "https://doi.org/10.1038/nature06902"),
    "cinti": ("Tế bào mỡ càng to càng dễ chết; hơn 90% bạch cầu trong mô mỡ nằm quanh tế bào đã chết", "Cinti và cộng sự, J Lipid Res 2005;46:2347-2355", "https://doi.org/10.1194/jlr.M500294-JLR200"),
    "denic": ("Mỗi thận của người 18-29 tuổi có khoảng 990.000 cầu thận còn tốt, tới 70-75 tuổi còn khoảng 520.000", "Denic và cộng sự, J Am Soc Nephrol 2017;28:313-320", "https://doi.org/10.1681/ASN.2016020154"),
    "keller": ("Người tăng huyết áp có số cầu thận chỉ bằng nửa người khoẻ cùng tuổi", "Keller và cộng sự, N Engl J Med 2003;348:101-108", "https://doi.org/10.1056/NEJMoa020549"),
    "ochs": ("Phổi người có khoảng 480 triệu túi khí, mỗi túi rộng chừng 0,2 mm", "Ochs và cộng sự, Am J Respir Crit Care Med 2004;169:120-124", "https://doi.org/10.1164/rccm.200308-1107OC"),
    "knudsen": ("Lớp ngăn không khí với máu ở phổi người dày khoảng 2 phần nghìn mm", "Knudsen và Ochs, Histochem Cell Biol 2018;150:661-676", "https://doi.org/10.1007/s00418-018-1747-9"),
    "miller": ("Hạt cực nhỏ hít vào thì có mặt trong máu, và nằm cả trong mảng xơ vữa lấy ra từ động mạch cổ", "Miller và cộng sự, ACS Nano 2017;11:4542-4552", "https://doi.org/10.1021/acsnano.6b08551"),
    "gan": ("Người bị phổi tắc nghẽn mạn có nhiều chất gây viêm trong máu hơn", "Gan và cộng sự, Thorax 2004;59:574-580", "https://doi.org/10.1136/thx.2003.019588"),
    "austin": ("Phổi tắc nghẽn mạn và đột quỵ: nghi do viêm toàn thân, cơ chế còn đang nghiên cứu", "Austin và cộng sự, Clin Sci 2016;130:1039-1050", "https://doi.org/10.1042/CS20160043"),
    "uren": ("Người có một chỗ hẹp mạch vành: lúc nghỉ máu tới cơ tim vẫn như người khoẻ; khi cần nhiều máu thì từ mức hẹp 40% đã kém dần", "Uren và cộng sự, N Engl J Med 1994;330:1782-1788", "https://doi.org/10.1056/NEJM199406233302503"),
    "jeremias": ("Siêu âm trong lòng mạch vành: 63% mảng xơ vữa mọc lệch nằm về phía cơ tim", "Jeremias và cộng sự, Atherosclerosis 2000;152:209-215", "https://doi.org/10.1016/s0021-9150(99)00461-x"),
    "tanimoto": ("25,4% người bệnh mạch vành cũng hẹp động mạch cảnh", "Tanimoto và cộng sự, Stroke 2005;36:2094-2098", "https://doi.org/10.1161/01.STR.0000185337.82019.9e"),
    "takebayashi": ("48 mạch nhỏ bị vỡ ở người huyết áp cao: 46 mạch có cơ trơn teo và đứt đoạn, nằm ở chỗ chia nhánh hoặc gần đó", "Takebayashi và Kaneko, Stroke 1983;14:28-36", "https://doi.org/10.1161/01.str.14.1.28"),
    "patrono": ("Aspirin liều thấp khoá men COX-1 của tiểu cầu rất lâu, nên tiểu cầu ít hoạt hoá và ít kết dính", "Patrono, J Am Coll Cardiol 2015;66:74-85", "https://doi.org/10.1016/j.jacc.2015.05.012"),
    "levine": ("Cục máu đông trong tâm thất trái sau nhồi máu cơ tim", "Hội Tim Hoa Kỳ, Circulation 2022;146:e205-e223", "https://doi.org/10.1161/CIR.0000000000001092"),
    "joglar": ("Rung nhĩ: cục máu đông hay hình thành nhất ở tiểu nhĩ trái; thuốc chống đông khi nguy cơ đột quỵ từ 2% một năm", "Khuyến cáo ACC/AHA 2023, Circulation 2024;149:e1-e156",
               "https://doi.org/10.1161/CIR.0000000000001193"),
    "phong": ("Bệnh viện Bạch Mai: 369 trong 2.038 người đột quỵ thiếu máu não hoặc thiếu máu não thoáng qua có rung nhĩ (18,1%)", "Phong và cộng sự, J Clin Med 2023;12:5516", "https://doi.org/10.3390/jcm12175516"),
    "wysokinski": ("Cục máu của 22 người rung nhĩ: phần sợi tơ (fibrin) nhiều hơn phần tiểu cầu", "Wysokinski và cộng sự, J Thromb Haemost 2004;2:1637-1644", "https://doi.org/10.1111/j.1538-7836.2004.00899.x"),
    "hart": ("Người rung nhĩ uống warfarin chỉnh liều: đột quỵ giảm 64%", "Hart và cộng sự, Ann Intern Med 2007;146:857-867", "https://doi.org/10.7326/0003-4819-146-12-200706190-00007"),
    "penninx": ("Trầm cảm và tim mạch: hormone căng thẳng, viêm và lối sống", "Penninx, Neurosci Biobehav Rev 2017;74:277-286", "https://doi.org/10.1016/j.neubiorev.2016.07.003"),
    "ulrich": ("Não báo tuyến thượng thận qua tuỷ sống khi căng thẳng", "Ulrich-Lai và Herman, Nat Rev Neurosci 2009;10:397-409", "https://doi.org/10.1038/nrn2647"),
    "pan": ("Người trầm cảm bị đột quỵ nhiều hơn 45%", "Pan và cộng sự, JAMA 2011;306:1241-1249", "https://doi.org/10.1001/jama.2011.1282"),
    "smyth": ("Uống nhiều rượu bia làm tăng cả tắc mạch lẫn vỡ mạch não", "Nghiên cứu INTERSTROKE, Neurology 2023;100:e142-e153", "https://doi.org/10.1212/WNL.0000000000201388"),
    "pantoni": ("Bệnh mạch nhỏ trong não do tuổi và tăng huyết áp, có thể gây chảy máu", "Pantoni, Lancet Neurol 2010;9:689-701", "https://doi.org/10.1016/S1474-4422(10)70104-6"),
    "ich": ("Chảy máu trong não", "Khuyến cáo AHA/ASA 2022", "https://doi.org/10.1161/STR.0000000000000407"),
    "barton": ("Một phần người trầm cảm có thần kinh giao cảm hoạt động rất mạnh; chữa bằng thuốc thì giảm lại", "Barton và cộng sự, J Hypertens 2007;25:2117-2124", "https://doi.org/10.1097/HJH.0b013e32829baae7"),
    "husain": ("Vì sao rượu bia làm huyết áp tăng: chưa rõ hết, một phần là do mạch kém giãn", "Husain và cộng sự, World J Cardiol 2014;6:245-252", "https://doi.org/10.4330/wjc.v6.i5.245"),
    "orourke": ("Khoảng 30 triệu nhịp mỗi năm làm lá đàn hồi mỏi rồi đứt, động mạch cứng lại", "O'Rourke và Hashimoto, J Am Coll Cardiol 2007;50:1-13", "https://doi.org/10.1016/j.jacc.2006.12.050"),
    "fritze": ("119 mẫu động mạch chủ của người 40-86 tuổi: càng lớn tuổi, lá đàn hồi càng đứt nhiều", "Fritze và cộng sự, J Vasc Res 2012;49:77-86", "https://doi.org/10.1159/000331278"),
    "lakatta": ("Động mạch già đi mở đường cho bệnh mạch máu", "Lakatta và Levy, Circulation 2003;107:139-146", "https://doi.org/10.1161/01.cir.0000048892.83521.58"),
    "redheuil": ("Động mạch chủ người già giãn theo nhịp tim ít hơn hẳn người trẻ", "Redheuil và cộng sự, Hypertension 2010;55:319-326", "https://doi.org/10.1161/HYPERTENSIONAHA.109.141275"),
    "song": ("Hút thuốc, tăng huyết áp và đái tháo đường đều gắn với mảng xơ vữa ở động mạch cảnh", "Song và cộng sự, Lancet Glob Health 2020;8:e721-e729",
             "https://doi.org/10.1016/S2214-109X(20)30117-0"),
    "parish": ("Mỡ xấu, huyết áp và thuốc lá, mỗi thứ đều gắn với mảng xơ vữa ở cổ dày hơn; mảng càng dày, đột quỵ càng nhiều", "Parish và cộng sự, JAMA Netw Open 2019;2:e194873",
               "https://doi.org/10.1001/jamanetworkopen.2019.4873"),
    "kulshreshtha": ("Sức khoẻ tim mạch tốt (Life's Simple 7 từ 10 điểm): nguy cơ đột quỵ bằng 0,52 lần", "Kulshreshtha và cộng sự, Stroke 2013;44:1909-1914",
                     "https://doi.org/10.1161/STROKEAHA.111.000352"),
    "emberson": ("Thuốc tan cục máu đông: dùng càng sớm, càng nhiều người hồi phục", "Emberson và cộng sự, Lancet 2014;384:1929-1935", "https://doi.org/10.1016/S0140-6736(14)60584-5"),
    "asa": ("Thiếu máu não thoáng qua: cục máu đông thường tự tan, dấu hiệu thường hết sau vài phút, vẫn phải đi khám ngay", "Hội Đột quỵ Hoa Kỳ (American Stroke Association)",
            "https://www.stroke.org/en/about-stroke/types-of-stroke/tia-transient-ischemic-attack"),
    "shahjouei": ("Sau cơn thiếu máu não thoáng qua: 4,7% bị đột quỵ trong 90 ngày, 2,4% ngay trong 2 ngày đầu", "Shahjouei và cộng sự, JAMA Neurol 2021;78:77-87",
                  "https://doi.org/10.1001/jamaneurol.2020.3627"),
    "express": ("Khám và chữa ngay trong ngày sau cơn thoáng qua hay đột quỵ nhẹ: đột quỵ trong 90 ngày là 2,1%, trước đó 10,3%", "Rothwell và cộng sự, Lancet 2007;370:1432-1442",
                "https://doi.org/10.1016/S0140-6736(07)61448-2"),
    "mackey": ("Ngủ dậy mới thấy đột quỵ: 14,3% trong 1.854 ca nhồi máu não vào cấp cứu, ở một vùng 1,3 triệu dân của Mỹ", "Mackey và cộng sự, Neurology 2011;76:1662-1667",
               "https://doi.org/10.1212/WNL.0b013e318219fb30"),
    "soyland": ("Sổ bộ đột quỵ quốc gia Na Uy: 11.451 trong 60.320 ca ngủ dậy mới thấy (19%)", "Søyland và cộng sự, European Stroke Journal 2022;7:143-150", "https://doi.org/10.1177/23969873221089800"),
    "wakeup": ("Không rõ giờ bắt đầu, chọn bằng cộng hưởng từ rồi dùng alteplase: gần như lành hẳn 53,3% so với 41,8%", "Thomalla và cộng sự (WAKE-UP), New England Journal of Medicine 2018;379:611-622",
               "https://doi.org/10.1056/NEJMoa1804355"),
    "dawn": ("Kéo cục máu sau 6 đến 24 giờ ở người còn vùng cứu được: tự lo được cho mình 49% so với 13%", "Nogueira và cộng sự (DAWN), New England Journal of Medicine 2018;378:11-21", "https://doi.org/10.1056/NEJMoa1706442"),
    "defuse3": ("Kéo cục máu sau 6 đến 16 giờ ở người còn vùng cứu được: tự lo được cho mình 45% so với 17%", "Albers và cộng sự (DEFUSE 3), New England Journal of Medicine 2018;378:708-718",
                "https://doi.org/10.1056/NEJMoa1713973"),
    "evtvn": ("Bệnh viện Nhân dân 115, TP.HCM: kéo cục máu sau 6 đến 24 giờ ở 122 người, 45,9% tự lo được cho mình sau 90 ngày", "Pham và cộng sự, Cerebrovascular Diseases Extra 2025;15:9-18",
              "https://doi.org/10.1159/000542653"),
    "goyal": ("Kéo cục máu đông ra khỏi mạch lớn trong não: ít tàn tật hơn so với chỉ dùng thuốc", "Nhóm HERMES, Lancet 2016;387:1723-1731", "https://doi.org/10.1016/S0140-6736(16)00163-X"),
    "zhang": ("Chuột bị hết máu nuôi não: sợi nhánh của tế bào não biến dạng trong 10 phút; máu về trong 20-60 phút thì phần lớn lành lại", "Zhang và cộng sự, J Neurosci 2005;25:5333-5338", "https://doi.org/10.1523/JNEUROSCI.1085-05.2005"),
    "biller": ("Rách động mạch cổ là một trong những nguyên nhân đột quỵ hay gặp ở người trẻ và trung niên. Có liên quan tới nắn vặn cổ, chưa rõ nắn vặn có gây ra hay không",
               "Biller và cộng sự, tuyên bố khoa học của Hội Tim mạch Hoa Kỳ, Stroke 2014;45:3155-3174", "https://doi.org/10.1161/STR.0000000000000016"),
    "kawchuk": ("Động mạch đốt sống hay rách nhất ở đoạn V3, chỗ uốn vòng sát đốt sống cổ 1 và 2", "Kawchuk và cộng sự, J Neurol 2008;255:371-377", "https://doi.org/10.1007/s00415-008-0667-3"),
    "searls": ("Thiếu máu phần sau của não, 407 người: chóng mặt 47%, yếu một bên 41%, nói khó 31%, đau đầu 28%, nôn 27%", "Searls và cộng sự, Arch Neurol 2012;69:346-351", "https://doi.org/10.1001/archneurol.2011.2083"),
    "rathore": ("474 ca đột quỵ lần đầu ở Mỹ: yếu liệt 81,6%, rối loạn cảm giác 44,5%, nói khó 24,0%, mất nửa tầm nhìn 14,6%", "Rathore và cộng sự (nghiên cứu ARIC), Stroke 2002;33:2718-2721", "https://doi.org/10.1161/01.STR.0000035286.87503.31"),
    "precentral": ("Vùng cử động nằm ở hồi trước trung tâm, điều khiển nửa người bên đối diện", "StatPearls, NCBI Bookshelf: Neuroanatomy, Precentral Gyrus", "https://www.ncbi.nlm.nih.gov/books/NBK544218/"),
    "cortex": ("Vùng cảm giác nằm ở hồi sau trung tâm của thuỳ đỉnh", "StatPearls, NCBI Bookshelf: Neuroanatomy, Cerebral Cortex", "https://www.ncbi.nlm.nih.gov/books/NBK537247/"),
    "sylvius": ("Vùng Broca ở phần nắp và phần tam giác của hồi trán dưới; vùng Wernicke ở một phần ba sau của hồi thái dương trên và hồi trên viền", "StatPearls, NCBI Bookshelf: Neuroanatomy, Sylvian Fissure", "https://www.ncbi.nlm.nih.gov/books/NBK574552/"),
    "kim": ("1.160 người Hàn Quốc tắc mạch não lớn: vùng của động mạch não giữa chiếm khoảng 54% đại não, não trước 13%, não sau 14%, còn lại là vùng giáp ranh", "Kim và cộng sự, JAMA Neurol 2019;76:72-80", "https://doi.org/10.1001/jamaneurol.2018.2808"),
    "liu": ("1.298 người đột quỵ chụp cộng hưởng từ: mỗi hồi não hay chết theo động mạch nào", "Liu và cộng sự, Sci Data 2023;10:74", "https://doi.org/10.1038/s41597-022-01923-0"),
    "knecht": ("326 người khoẻ: vùng nói nằm ở não phải ở 4% người thuận hẳn tay phải, 27% người thuận hẳn tay trái", "Knecht và cộng sự, Brain 2000;123:2512-2518", "https://doi.org/10.1093/brain/123.12.2512"),
    "kumral": ("137 ca nhồi máu vỏ não ở vùng của động mạch não sau: mất một phần tầm nhìn là triệu chứng chính", "Kumral và cộng sự, European Journal of Neurology 2004;11:237-246", "https://doi.org/10.1046/j.1468-1331.2003.00750.x"),
    "aroor": ("Nhồi máu não: 14,1% ca không méo miệng, không yếu tay, không nói khó; tính thêm mất thăng bằng và mắt nhìn kém thì chỉ còn sót 4,4%", "Aroor và cộng sự, Stroke 2017;48:479-481", "https://doi.org/10.1161/STROKEAHA.116.015169"),
    "cadiss": ("Rách động mạch cảnh hoặc đốt sống, dùng thuốc chặn cục máu đông: 2,4% trong 250 người đột quỵ lại trong một năm", "Markus và cộng sự, thử nghiệm CADISS, JAMA Neurol 2019;76:657-664", "https://doi.org/10.1001/jamaneurol.2019.0072"),
    "vlak": ("Túi phình mạch não chưa vỡ: 3,2% người lớn, gộp 68 nghiên cứu ở 21 nước", "Vlak và cộng sự, Lancet Neurol 2011;10:626-636", "https://doi.org/10.1016/S1474-4422(11)70109-0"),
    "minghua": ("Túi phình mạch não ở người Thượng Hải 35 đến 75 tuổi: 7,0%; phần lớn nhỏ hơn 5 mm", "Li và cộng sự, Ann Intern Med 2013;159:514-521", "https://doi.org/10.7326/0003-4819-159-8-201310150-00004"),
    "frosen": ("Thành túi phình: có túi nằm yên lâu dài, có túi mất dần tế bào, chỉ còn sợi rồi vỡ", "Frösen và cộng sự, Acta Neuropathol 2012;123:773-786", "https://doi.org/10.1007/s00401-011-0939-3"),
    "feigin": ("Chảy máu quanh não: hút thuốc gấp 2,2 lần, tăng huyết áp 2,5 lần, uống nhiều rượu 2,1 lần", "Feigin và cộng sự, Stroke 2005;36:2773-2780", "https://doi.org/10.1161/01.STR.0000190838.02954.e8"),
    "linn": ("148 người đau đầu dữ dội đột ngột đi khám: 25% đang chảy máu quanh não", "Linn và cộng sự, Lancet 1994;344:590-593", "https://doi.org/10.1016/S0140-6736(94)91970-4"),
    "dubosh": ("Chụp cắt lớp trong 6 giờ đầu: sót khoảng 1 trong 100 ca chảy máu quanh não, gộp 5 nghiên cứu", "Dubosh và cộng sự, Stroke 2016;47:750-755", "https://doi.org/10.1161/STROKEAHA.115.011386"),
    "perry": ("Chụp cắt lớp trong 6 giờ đầu: thấy đủ 121 ca chảy máu quanh não; sau 6 giờ sót 17 trong 119 ca", "Perry và cộng sự, BMJ 2011;343:d4277", "https://doi.org/10.1136/bmj.d4277"),
    "luong": ("Hà Nội, 168 người vỡ túi phình: 87,5% đau đầu dữ dội đột ngột; hơn một nửa tới bệnh viện trung ương sau 24 giờ", "Luong và cộng sự, PLoS One 2021;16:e0256150", "https://doi.org/10.1371/journal.pone.0256150"),
    "byt": ("Chẩn đoán và điều trị đột quỵ não ở Việt Nam: chụp phim, thuốc tan cục máu, lấy cục máu qua động mạch đùi", "Bộ Y tế, Quyết định 3312/QĐ-BYT, 5/11/2024",
            "https://trungtamthuoc.com/pdf/huong-dan-chan-doan-va-dieu-tri-dot-quy-nao-bo-y-te-05-11-2024-trungtamthuoc.pdf"),
    "bachmai": ("Trong lúc chờ xe 115: ghi giờ bắt đầu, nằm nghiêng khi hôn mê hoặc nôn, không ăn uống, không thuốc, không chích máu, không đi xe máy",
                "BSCKII Nguyễn Tiến Dũng, Trung tâm Đột quỵ Bệnh viện Bạch Mai, báo Văn Hóa 9/1/2026",
                "https://baovanhoa.vn/doi-song/4-viec-can-lam-va-5-viec-can-tranh-khi-so-cuu-nguoi-dot-quy-tai-nha-196187.html"),
    "brook": ("Bụi mịn PM2.5 và bệnh tim mạch", "Hội Tim Hoa Kỳ, Circulation 2010;121:2331-2378", "https://doi.org/10.1161/CIR.0b013e3181dbece1"),
    "takano": ("Phổi người thành phố có đốm than, nhiều hơn khi mỗi ngày ở ngoài đường lâu hơn", "Takano và cộng sự, Environ Res 2019;173:23-32", "https://doi.org/10.1016/j.envres.2019.03.006"),
}
# Nguồn chung của mọi câu chuyện, và của chính hình vẽ.
COMMON_SOURCES: tuple[tuple[str, str, str], ...] = (
    ("Mảng xơ vữa dày nhất ở thành ngoài xoang cảnh, đối diện chỗ chia đôi", "Zarins và cộng sự, Circ Res 1983;53:502-514", "https://doi.org/10.1161/01.res.53.4.502"),
    ("Đường kính động mạch cảnh", "Krejza và cộng sự, Stroke 2006;37:1103-1105", "https://doi.org/10.1161/01.STR.0000206440.48756.f7"),
    ("Vùng não của từng động mạch, và nó khác nhau ở mỗi người", "van der Zwan và cộng sự, J Neurosurg 1992;77:927-940", "https://doi.org/10.3171/jns.1992.77.6.0927"),
    ("Cục máu trong động mạch người gồm 43% sợi tơ (fibrin), 31% tiểu cầu, 17% hồng cầu, phần lớn bị ép méo", "Chernysh và cộng sự, Sci Rep 2020;10:5112", "https://doi.org/10.1038/s41598-020-59526-x"),
    ("Máu người chảy thật chậm thì hồng cầu dính thành chồng; aspirin, heparin hay warfarin không đổi được điều đó", "Fatkin và cộng sự, Circulation 1997;96:889-896", "https://doi.org/10.1161/01.cir.96.3.889"),
    ("Thuốc chống đông làm sợi tơ (fibrin) bắt đầu dệt chậm hơn, lưới thưa hơn", "Gauer và cộng sự, Res Pract Thromb Haemost 2020;4:1269-1281", "https://doi.org/10.1002/rth2.12443"),
    ("1,9 triệu tế bào thần kinh mỗi phút", "Saver, Stroke 2006;37:263-266", "https://doi.org/10.1161/01.STR.0000196957.55928.ab"),
    ("Mốc 4,5 giờ của thuốc tan cục máu đông", "Khuyến cáo AHA/ASA 2026", "https://doi.org/10.1161/STR.0000000000000513"),
    ("Dự phòng đột quỵ lần đầu", "Khuyến cáo AHA/ASA 2024", guidelines.GUIDELINES["hypertension"].url),
    ("Khoảng 200.000 ca mỗi năm ở Việt Nam", "Thứ trưởng Bộ Y tế, hội nghị đột quỵ quốc tế, 5/11/2022",
     "https://daibieunhandan.vn/moi-nam-viet-nam-khoang-200-000-ca-dot-quy-10296621.html"),
    ("Thanh Hóa: 55,4% trong 328 người đột quỵ tới viện sau 4,5 giờ, 2,4% đi xe cấp cứu, 91,4% chưa từng nghe về ba dấu hiệu", "Truong và cộng sự, Cureus 2024;16:e73361",
     "https://doi.org/10.7759/cureus.73361"),
    ("Người tăng huyết áp uống thuốc không đều: tử vong vì đột quỵ cao gấp 3,8 lần sau 2 năm, 3,0 lần sau 10 năm", "Herttua và cộng sự, Eur Heart J 2013;34:2933-2939", "https://doi.org/10.1093/eurheartj/eht219"),
    ("Nhờ người bệnh nói lại điều vừa nghe: 19 trong 20 nghiên cứu thấy có ích; người hỏi là nhân viên y tế", "Talevski và cộng sự, PLoS One 2020;15:e0231350", "https://doi.org/10.1371/journal.pone.0231350"),
    ("222 ca mới trên 100.000 người Việt trong năm 2019", "Tran và cộng sự, Global Epidemiology 2025;9:100199", "https://doi.org/10.1016/j.gloepi.2025.100199"),
)
MESH_CREDIT = ("Z-Anatomy, dựng từ BodyParts3D (The Database Center for Life Science)", "https://www.z-anatomy.com/", "CC BY-SA 4.0")


@dataclass(frozen=True)
class Review:
    """Một bác sĩ đã đọc hết phiếu duyệt (docs/index.html#duyet) và các chỗ họ sửa đã được đưa vào."""

    name: str
    field: str      # chuyên khoa, nơi làm việc
    day: str        # ngày/tháng/năm
    version: str    # bản phần mềm họ đã đọc


# Để trống khi chưa có ai duyệt: trang của nhân viên nhắc điều đó trước khi họ gửi trang cho bệnh nhân. Có người duyệt thì ghi vào
# đây, và trang của bệnh nhân hiện tên người đó.
REVIEWS: tuple[Review, ...] = ()


def reviewed_text() -> str:
    """Một câu: ai đã duyệt chữ và hình cho bệnh nhân. Rỗng khi chưa có ai."""
    who = " và ".join(f"{it.name} ({it.field}, {it.day})" for it in REVIEWS)
    return f"Chữ và hình của trang này đã được {who} đọc duyệt." if who else ""


def present_factors(profile: Mapping[str, Any]) -> list[str]:
    """Thông tin đang ở mức bất lợi trong một hồ sơ và có câu chuyện để xem (cùng luật với phần lý do)."""
    return [name for name in FEATURE_NAMES if STORY_OF[name] and guidelines.expected_direction(name, profile.get(name)) == "increase"]


def present_stories(profile: Mapping[str, Any], parts: Mapping[str, float] | None = None) -> list[tuple[str, float]]:
    """Bệnh của một hồ sơ: (khoá câu chuyện, phần góp vào con số), mạnh trước yếu sau; không có ``parts`` thì giữ thứ tự chung.
    Đã từng đột quỵ và rung nhĩ, nếu hồ sơ có ghi, đứng đầu và không kèm con số vì mô hình không dùng hai điều này."""
    weight: dict[str, float] = {}
    for name in present_factors(profile):
        key = STORY_OF[name]
        weight[key] = weight.get(key, 0.0) + max(0.0, float((parts or {}).get(name, 0.0)))
    order = list(STORIES)
    found = sorted(weight.items(), key=lambda item: (-item[1], order.index(item[0])))
    found += [(key, 0.0) for key, causes in MORE.items() if any(cause in weight for cause in causes)]
    return [*((key, 0.0) for key in OUTSIDE if profile.get(key) == 1), *found]


def build_of(profile: Mapping[str, Any]) -> dict[str, Any] | None:
    """Vóc người để vẽ lớp da của hình 3D giống người đang xem: giới tính và BMI. Không biết cả hai thì vẽ vóc trung bình."""
    gender, bmi = profile.get("gender"), profile.get("bmi")
    known = bmi is not None and not (isinstance(bmi, float) and math.isnan(bmi))
    return {"female": gender == "Female", "bmi": round(float(bmi), 1) if known else None} if known or gender else None


def stories_data() -> dict[str, Any]:
    """Mọi câu chuyện và chữ của phần 3D, viết đầy đủ."""
    def told(story: Story, **asks: str) -> dict[str, Any]:
        return {"name": story.name, "organ": story.organ, **asks, "beats": [{
            "scenes": beat.scenes.split(), "title": beat.title, "say": beat.say, **{key: text for key, text in (("note", beat.note), ("then", beat.then), ("pair", beat.pair), ("leave", beat.leave), ("first", int(beat.first))) if text},
            **({"proof": {"say": beat.proof.say, "exact": beat.proof.exact, **({"dots": beat.proof.dots} if beat.proof.dots else {})}} if beat.proof else {})} for beat in story.beats],
            "sources": list(story.sources)}

    asks = {key: [it.ask, [*it.picks] if it.picks != PLACES else 0, it.right, it.why, it.scene, it.back, *([it.exact, it.cite] if it.exact else [])] for key, it in ASKS.items()}
    return {"asks": asks, "places": [*PLACES], "check": [CHECK, CHECK_SEEN, CHECK_CLEAR, CHECK_AGAIN, CHECK_FIRST], "start": START, "startOne": START_ONE, "startMany": START_MANY, "trace": TRACE, "leave": LEFT_ALONE, "closer": [*CLOSER], "choose": CHOOSE, "of": {**{key: key for key in OUTSIDE}, **{name: key for name, key in STORY_OF.items() if key}},
            "stories": {key: told(story, asks=" ".join(asks_of(key))) for key, story in STORIES.items()}, "together": told(TOGETHER), "extra": {key: told(story) for key, story in EXTRAS.items()},
            "sources": {key: {"cite": cite, "url": url, "what": what} for key, (what, cite, url) in SOURCES.items()}, "common": [{"cite": cite, "url": url, "what": what} for what, cite, url in COMMON_SOURCES]}


def stories_json() -> str:
    """Dữ liệu cho player.js (hàm ``read`` ở đó mở ra). Đoạn nào có y hệt ở nhiều câu chuyện, như "Cục máu đông" và "Não", thì chỉ ghi một lần trong
    "again", chỗ khác ghi số thứ tự của nó. Nguồn ghi gọn thành [tên bài, mã DOI, nội dung]. Dấu "</" được thoát để không đóng sớm thẻ script."""
    data, again = stories_data(), []
    films = [*data["stories"].values(), data["together"], *data["extra"].values()]
    beats = [beat for film in films for beat in film["beats"]]
    for beat in beats:
        if beats.count(beat) > 1 and beat not in again:
            again.append(beat)
    for film in films:
        film["beats"] = [again.index(beat) if beat in again else beat for beat in film["beats"]]
    short = lambda what, cite, url: [cite, url.removeprefix("https://doi.org/"), what]  # noqa: E731
    sources = {"sources": {key: short(*it) for key, it in SOURCES.items()}, "common": [short(*it) for it in COMMON_SOURCES]}
    return json.dumps({**data, **sources, "again": again}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


_SPEAKER = ('<svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><path d="M3 7.5v5h3.2L10.5 16V4L6.2 7.5z" fill="currentColor"/>'
            '<path d="M13 7.2a4 4 0 0 1 0 5.6M15.2 5a7 7 0 0 1 0 10" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>')
_REPLAY = '<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><path d="M4 10a6 6 0 1 0 2-4.5M4 3v3.5h3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'


def section_html(assets: str, present: Iterable[tuple[str, float]] = (), *, build: Mapping[str, Any] | None = None, head: str = "", foot: str = "", lobby: bool = False) -> str:
    """Khối 3D: khung hình có lời kể bên dưới, và cột bệnh để bấm.

    ``assets``: đường dẫn tới thư mục chứa hình và mã, kết thúc bằng dấu gạch chéo. ``present``: bệnh của hồ sơ đang xem, từ
    :func:`present_stories`; để trống thì hiện mọi bệnh. ``build``: vóc người, từ :func:`build_of`. ``head``, ``foot``: HTML đặt
    trên và dưới cột bệnh (đã thoát sẵn). ``lobby``: có đường mở màn hình phòng chờ (lobby.js) và in áp phích treo tường (take.js), chỉ cho trang không gắn với ai.
    """
    here = [(key, weight) for key, weight in present if key in STORIES]
    every = "".join(f'<li><button type="button" data-disease="{key}" aria-pressed="false">{html.escape(story.name)}</button></li>' for key, story in STORIES.items())
    boxes = "".join(f'<label><input type="checkbox" value="{key}"{" checked" if on else ""}><span>{label}</span></label>' for key, label, on in LAYERS)
    extra = "".join(f'<button type="button" data-disease="{key}" aria-pressed="false">{html.escape(story.name)}</button>' for key, story in EXTRAS.items())
    own = html.escape(json.dumps(here, separators=(",", ":")))
    body = html.escape(json.dumps(dict(build) if build else None, separators=(",", ":")))
    return f'''<div class="m3" data-assets="{html.escape(assets)}" data-own="{own}" data-body="{body}">
<div class="m3__stage">
<img class="m3__poster" src="{html.escape(assets)}poster.jpg" width="1200" height="900" alt="Hình giải phẫu cơ thể nhìn xuyên qua da: não, tim, phổi, gan, tụy, thận và các động mạch lên não" loading="lazy">
<canvas tabindex="0" role="img" aria-label="Hình 3D cơ thể người. Dùng phím mũi tên để xoay, dấu cộng và trừ để phóng to, thu nhỏ."></canvas>
<svg class="m3__lines" aria-hidden="true"></svg><div class="m3__labels" aria-hidden="true"></div><p class="m3__pair" hidden><span></span><span></span></p>
<p class="m3__note" role="status">Đang tải 1,5 MB</p>
<div class="m3__view"><label class="m3__pro"><input type="checkbox"><span>Tên chuyên môn</span></label><button type="button" data-m3-view="in" aria-label="Phóng to">+</button><button type="button" data-m3-view="out" aria-label="Thu nhỏ">−</button><button type="button" data-m3-view="home" aria-label="Về góc nhìn ban đầu">{_REPLAY}</button></div>
<div class="m3__film">
<p class="m3__ecg" hidden><canvas width="680" height="104" aria-hidden="true"></canvas><span></span></p>
<div class="m3__line"><p class="m3__say" aria-live="polite">{html.escape(START)}</p><button type="button" class="m3__voice" aria-pressed="false" hidden>{_SPEAKER}<span>Nghe</span></button><p class="m3__tag" hidden></p><div class="m3__proof" hidden><svg viewBox="0 0 250 40" aria-hidden="true"></svg><p></p><small></small></div><div class="m3__ask" role="group" aria-label="Chọn một câu trả lời" hidden></div><button type="button" class="m3__check" hidden></button><button type="button" class="m3__todo" hidden></button><button type="button" class="m3__next" hidden></button></div>
<label class="m3__time" hidden><span class="m3__clock">Vừa tắc mạch.</span><input type="range" min="0" max="600" step="5" value="0" aria-label="Thời gian từ lúc tắc mạch"></label>
<div class="m3__bar"><button type="button" class="m3__play" aria-label="Xem"><svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><path class="on" d="M6 3.6v12.8L16.4 10z"/><path class="off" d="M5.5 4h3v12h-3zM11.5 4h3v12h-3z"/></svg></button><button type="button" class="m3__go" hidden></button><button type="button" class="m3__quick" hidden></button><ol class="m3__beats"></ol></div>
</div>
</div>
<div class="m3__side">
<div class="m3__head">{head}</div>
<div class="m3__mine" hidden><p class="m3__hint">Bấm để xem</p><ul class="m3__own"></ul></div>
<details class="m3__more"{"" if here else " open"}><summary>{"Xem điều khác" if here else "Bấm để xem"}</summary><ul class="m3__all">{every}</ul></details>
<p class="m3__rescue">{extra}</p>
{'<p class="m3__tv"><a href="#phong-cho">Chiếu ở phòng chờ</a> <a href="#ap-phich">In áp phích</a></p>' if lobby else ''}<p class="m3__source" hidden></p>
<div class="m3__foot">{foot}</div>
<details class="m3__free"><summary>Tự xem từng lớp</summary><fieldset class="m3__layers"><legend>Bấm xem tên</legend>{boxes}</fieldset></details>
</div>
<script type="application/json" class="m3__data">{stories_json()}</script>
</div>'''


# Bốn dấu hiệu gọi 115: (tên, cách nhận ra, nét vẽ, nét màu cam). Dùng ở trang riêng của bệnh nhân. Dấu hiệu thứ tư là của đột quỵ phía sau não: chỉ nhìn mặt, tay và
# lời nói thì sót 14 trong 100 ca nhồi máu não, thêm thăng bằng và mắt thì còn sót 4 (SOURCES["aroor"]).
SIGNS: tuple[tuple[str, str, str, str], ...] = (
    ("Méo miệng", "Cười thấy một bên xệ xuống", "M48 9C28 9 18 23 18 43c0 25 14 44 30 44s30-19 30-44C78 23 68 9 48 9zM32 41h9",
     "M55 45c3 4 8 4 11 0M33 62c6 4 13 4 18 1 6-1 11 6 13 12"),
    ("Yếu tay chân", "Giơ hai tay, một tay rơi xuống", "M45 8a9 9 0 1 0 .01 0zM45 29v32l-10 26M45 61l10 26M45 36 14 34", "M45 36l24 28M83 40v22m-7-7 7 7 7-7"),
    ("Nói khó", "Nói ngọng, hoặc nghe mà không hiểu", "M12 17h72v46H46L29 79V63H12z", "M25 41c4-9 8-9 12 0s8 9 12 0 8-9 12 0 7 7 10 1"),
    ("Mất thăng bằng", "Đột ngột đi không vững, nhìn mờ hay nhìn đôi", "M59 9a9 9 0 1 0 .01 0zM55 30 45 60 28 86M45 60l13 26M53 37 31 31M53 37l24 7", "M76 14c9 8 12 19 9 31m-8-6 8 7 6-9"),
)

# Trong lúc chờ xe: (nên hay đừng, câu). Lời khuyên của Trung tâm Đột quỵ, Bệnh viện Bạch Mai (SOURCES["bachmai"]; "cạo gió": VnExpress 22/12/2026), nằm nghiêng
# khi rối loạn ý thức còn có trong hướng dẫn của Bộ Y tế 2024. Ba câu nhắm đúng việc người nhà hay làm: trong 328 ca ở Thanh Hóa, 8 người đi xe cấp cứu, 34 đi
# xe máy, 62 được cho uống thuốc, có người bị chích máu (Truong và cộng sự 2024, đọc bản đầy đủ).
WAITING: tuple[tuple[bool, str], ...] = (
    (True, "Ghi giờ bắt đầu. Lơ mơ, nôn thì cho nằm nghiêng."),
    (False, "Không cho ăn, uống hay uống thuốc. Không chích máu, cạo gió."),
    (True, "Không có xe cấp cứu: đi ô tô, taxi, đừng đi xe máy."),
)


BALANCE_LINK = f'<button type="button" class="link" data-film="balance" aria-label="Xem 3D: {html.escape(BALANCE.name[0].lower() + BALANCE.name[1:])}">Xem 3D</button>'          # dấu hiệu ít người biết nhất có phim riêng
MAP_LINK = f'<button type="button" class="link" data-film="map" aria-label="Xem 3D: {html.escape(MAP.name[0].lower() + MAP.name[1:])}">Xem 3D</button>'          # nói khó hay liệt tay là tuỳ chỗ bị tắc


# Dạng đột quỵ thứ ba không có dấu hiệu nào ở trên, chỉ đau đầu: một dòng riêng, đặt ngay dưới bốn dấu hiệu.
WORST = "Đau đầu dữ dội, đột ngột, chưa từng có: cũng gọi 115."


def signs_html() -> str:
    """Bốn dấu hiệu đột quỵ, mỗi dấu hiệu một hình vẽ; một dòng cho cơn đau đầu dữ dội; nút gọi 115, nút mở phim "Gọi 115 sớm cứu được gì", lời nhắc khi dấu hiệu tự hết và khi ngủ dậy mới thấy, và ba dòng cho lúc chờ xe."""
    items = "".join(f'<li><svg viewBox="0 0 96 96" aria-hidden="true"><path d="{body}"/><path class="hot" d="{hot}"/></svg><b>{name}</b><span>{how}</span>{ {SIGNS[2][0]: MAP_LINK, SIGNS[3][0]: BALANCE_LINK}.get(name, "")}</li>'
                    for name, how, body, hot in SIGNS)
    waiting = "".join(f'<li class="{kind}">{html.escape(line)}</li>' for kind, line in (("is-do" if do else "is-dont", line) for do, line in WAITING))
    film = html.escape(RESCUE.name[0].lower() + RESCUE.name[1:])
    headache = html.escape(HEADACHE.name[0].lower() + HEADACHE.name[1:])
    return (f'<ul class="signs">{items}</ul><p class="signs__gone signs__more"><b>{WORST}</b> <button type="button" class="link" data-film="headache" aria-label="Xem 3D: {headache}">Xem 3D</button></p><p class="signs__go"><a class="btn btn--hot" href="tel:115">Gọi 115</a>'
            f'<span>Mỗi phút chậm mất khoảng 2 triệu tế bào não.</span><button type="button" class="link" data-film="rescue" aria-label="Xem 3D: {film}">Xem 3D</button></p>'
            '<p class="signs__gone"><b>Tự hết rồi cũng phải đi ngay.</b> <button type="button" class="link" data-film="passing" aria-label="Xem 3D: méo miệng rồi tự hết">Xem 3D</button></p>'
            '<p class="signs__gone"><b>Ngủ dậy mới thấy cũng gọi ngay.</b> <button type="button" class="link" data-film="waking" aria-label="Xem 3D: ngủ dậy mới thấy yếu tay">Xem 3D</button></p>'
            f'<div class="wait"><h3>Trong lúc chờ xe</h3><ul>{waiting}</ul></div>')


def sources_html() -> str:
    """Dưới hình: một dòng ghi công, và danh sách nguồn y khoa gập lại. Các dòng nguồn do player.js dựng khi có người mở, từ stories_json."""
    name, url, licence = MESH_CREDIT
    return (f'<p>Hình minh hoạ từ <a href="{url}">Z-Anatomy</a> ({licence}), không phải ảnh chụp cơ thể bạn. '
            "Hạt vẽ to hơn thật.</p>"
            f"<details><summary>Nguồn y khoa</summary><ul data-sources><li>Lưới giải phẫu: {html.escape(name)}, giấy phép {licence}, "
            "đã giảm lưới, chỉnh cỡ động mạch cảnh, làm mịn tâm nhĩ trái, nắn dáng người và tô màu lại.</li></ul></details>")
