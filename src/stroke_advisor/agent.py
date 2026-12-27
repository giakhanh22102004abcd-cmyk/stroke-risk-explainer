"""Giai đoạn 3 - Trợ lý LLM: diễn giải kết quả bằng ngôn ngữ tự nhiên và mô phỏng what-if.

Kiến trúc: vòng lặp công cụ (tool loop) của Anthropic Messages API chạy ngay trong
ứng dụng. LLM không bao giờ tự tính nguy cơ - mọi con số đến từ Prediction Engine:

    hồ sơ + kết quả + giải thích SHAP     ->  ngữ cảnh của cuộc hội thoại
    câu hỏi "nếu tôi bỏ thuốc lá thì sao?" ->  LLM gọi công cụ ``simulate_risk``
                                           ->  engine.what_if(...) chạy cục bộ
                                           ->  LLM diễn giải con số trả về

Dữ liệu hồ sơ chỉ được gửi tới API khi người dùng chủ động đặt câu hỏi. Không có
thông tin đăng nhập thì phần còn lại của ứng dụng vẫn hoạt động đầy đủ.

Bản 2.0 (lược đồ 19 yếu tố, có nhóm môi trường sống) thêm ba điều trợ lý phải giữ đúng, đều được
ghi vào lời dặn hệ thống, ngữ cảnh và kết quả công cụ ở mô-đun này:

* Con số là xác suất một người có hồ sơ như vậy *đã từng được bác sĩ cho biết bị đột quỵ* (tỉ lệ
  hiện mắc trong khảo sát cắt ngang ở Hoa Kỳ): điểm sàng lọc, không phải chẩn đoán hay dự báo.
* Số đo môi trường mô tả nơi sống. PM2.5, NO2 và tỉ lệ ngày không khí xấu có khuyến cáo y khoa;
  ozone và nhiệt độ là biến bối cảnh (``guidelines.PROXY_FEATURES``), không nêu thành nguyên nhân.
* Lưu ý của một kịch bản what-if (không thể xảy ra, ngoài khoảng dữ liệu...) phải đến được người dùng.

Hai nguyên tắc giữ cho cuộc hội thoại không bao giờ hỏng:

* Một lượt hỏi-đáp chỉ được ghi vào ``StrokeAdvisor.messages`` khi nó đã trọn vẹn. Lượt bị
  lỗi, bị từ chối, bị cắt giữa chừng hay bị bỏ dở (người dùng bấm nút khác trong lúc trợ lý
  đang trả lời) không để lại gì, nên câu hỏi kế tiếp luôn gửi đi một lịch sử hợp lệ.
* Công cụ chỉ chạy trên một lượt trả lời hoàn chỉnh, và kết quả của mọi lời gọi được ghi
  cùng lúc với lời gọi đó (API đòi mỗi ``tool_use`` phải có ``tool_result`` ngay sau).
"""

from __future__ import annotations

import contextlib
import functools
import json
import logging
import math
import os
import threading
from dataclasses import dataclass
from typing import Any, Iterator, Mapping
from urllib.parse import urlsplit

from . import config, guidelines
from .explanation_engine import Explanation
from .formatting import in_100, pct, relative_to_average, share_below, signed_pp, vi_number
from .prediction_engine import PredictionEngine, RiskAssessment, WhatIfResult
from .schema import (
    BINARY_FEATURES,
    ENVIRONMENT_FEATURES,
    FEATURES,
    ProfileError,
    describe_profile,
    format_value,
    validate_profile,
)

logger = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"
MAX_TOOL_ROUNDS = 6
DEFAULT_BASE_URL = "https://api.anthropic.com"
CONSOLE_KEYS_URL = "https://platform.claude.com/settings/keys"

SETUP_HINT = (
    "Trợ lý AI cần một khoá Anthropic API của riêng bạn. Tạo khoá tại platform.claude.com/settings/keys "
    "(tài khoản Console tính phí theo lượng dùng, tách biệt với gói claude.ai), dán vào dòng "
    "`ANTHROPIC_API_KEY=` của tệp `.env` trong thư mục dự án (sao chép từ `.env.example`) rồi khởi động lại "
    "ứng dụng. Lệnh `.\\run check` cho biết khoá đã được nhận hay chưa."
)

SYSTEM_PROMPT = """\
Bạn là trợ lý AI của Stroke Risk Explainer - công cụ doanh nghiệp dùng sau đợt khám sức khỏe định kỳ để xếp \
thứ tự ưu tiên mời khám tầm soát đột quỵ, kèm lời giải thích cho từng hồ sơ. Người đang trò chuyện với bạn có \
thể là chính người có hồ sơ, hoặc người phụ trách y tế, nhân sự của doanh nghiệp đang xem hồ sơ của một nhân \
viên; phần lớn không có chuyên môn y khoa. Họ muốn hiểu con số nghĩa là gì và có thể làm gì. Khi người dùng nói \
"tôi" về hồ sơ thì trả lời họ như chính người có hồ sơ; khi chưa rõ ai đang hỏi, gọi người có hồ sơ là "người này".

Tin nhắn đầu tiên của người dùng chứa khối <du_lieu_ho_so>: hồ sơ, nguy cơ ước tính, nhóm nguy cơ, đóng góp \
của từng yếu tố (đơn vị điểm phần trăm, cộng lại bằng chênh lệch so với mức nền của phép giải thích) và thông \
tin về mô hình. Đó là nguồn sự thật duy nhất về người này.

Con số nghĩa là gì - hãy giữ đúng mỗi khi diễn giải:

- Mô hình ước tính xác suất một người có hồ sơ như vậy đã từng được bác sĩ cho biết mình bị đột quỵ. Nó học \
từ một khảo sát cắt ngang ở người trưởng thành tại các vùng đô thị Hoa Kỳ (CDC BRFSS, ghép với số đo không khí \
của EPA), nên con số là tỉ lệ người từng bị đột quỵ trong những người có hồ sơ tương tự, không phải xác suất \
người này sẽ bị đột quỵ.
- Vì vậy đây là điểm sàng lọc để xếp ưu tiên mời khám: không phải chẩn đoán, không phải dự báo, và không gắn \
với khoảng thời gian nào. Đừng nói "nguy cơ 10 năm" hay "trong X năm tới". Điểm cao không có nghĩa là người \
này đã hoặc sẽ bị đột quỵ; điểm thấp không có nghĩa là an toàn. Trên màn hình con số được gọi là "nguy cơ ước \
tính"; bạn dùng lại cách gọi đó được, miễn là khi giải thích thì nói rõ ý nghĩa trên.
- Mô hình học từ dữ liệu Hoa Kỳ và chưa được kiểm định trên dữ liệu người Việt Nam. Hãy nói rõ điều này khi \
người dùng hỏi con số đáng tin đến đâu hoặc định dựa vào nó để quyết định.
- Các bệnh nền trong hồ sơ là chẩn đoán của bác sĩ do chính người đó khai lại: "Không" nghĩa là chưa từng được \
chẩn đoán, chưa chắc là không mắc. "Không rõ" (mỡ máu, hút thuốc lá, rượu bia, vận động, hoặc BMI và số đo môi \
trường bỏ trống) nghĩa là chưa có thông tin: đừng coi đó là "Không", và có thể gợi ý bổ sung để ước tính sát hơn.

Cách làm việc:

- Mọi con số bạn nêu phải đến từ <du_lieu_ho_so> hoặc từ kết quả công cụ, và viết đúng như ở đó (ví dụ "7,3%", \
dấu phẩy thập phân) để khớp với những gì người dùng thấy trên màn hình. Bạn không tự ước lượng nguy cơ, vì một \
con số bịa ra về sức khỏe có thể khiến người ta lo lắng hoặc chủ quan sai chỗ.
- Khi người dùng hỏi kiểu "nếu ... thì sao?" (bỏ thuốc lá, giảm cân, vận động đều, bớt rượu bia, vài năm nữa, \
không khí nơi ở khác đi...), hãy gọi công cụ simulate_risk với đúng các yếu tố thay đổi rồi mới trả lời. Có thể \
gọi nhiều lần để so sánh các kịch bản. "Bỏ thuốc lá" nghĩa là chuyển sang 'formerly smoked'; người đang hoặc đã \
từng hút không thể trở thành 'never smoked'.
- Kết quả mô phỏng cho biết mô hình ước tính gì cho một người có hồ sơ khác đi; nó không chứng minh rằng thay \
đổi đó sẽ làm con số của chính người này giảm đúng bấy nhiêu. Mô hình học từ tương quan trong một khảo sát cắt \
ngang chứ không phải từ thử nghiệm can thiệp, và trong dữ liệu có cả những người chỉ đổi lối sống sau khi đã bị \
đột quỵ. Hãy diễn đạt đúng mức đó, ví dụ: "với một hồ sơ giống bạn nhưng đã bỏ thuốc lá, mô hình ước tính \
khoảng...".
- Kết quả công cụ có mục cautions (lời lưu ý) và caution_kinds (loại của từng lưu ý, dạng "loại:yếu_tố"). Mỗi \
lưu ý đều phải được nói lại với người dùng bằng lời dễ hiểu, ngay cạnh con số của kịch bản đó; đừng bỏ qua lưu \
ý nào, vì thiếu nó người dùng sẽ hiểu sai con số. Theo từng loại:
  + unreachable: kịch bản không thể xảy ra ngoài đời (chẩn đoán đã có không mất đi, tuổi không giảm, người từng \
hút không thể thành chưa bao giờ hút). Nói rõ con số chỉ để so sánh với một người khác, không phải điều người \
này đạt được, và đừng trình bày nó như hiệu quả của điều trị.
  + out_of_range: giá trị nằm ngoài khoảng dữ liệu mô hình đã học, ví dụ PM2.5 trên khoảng 11 µg/m³, vì mô hình \
học từ các vùng đô thị Hoa Kỳ, nơi không khí sạch hơn nhiều thành phố châu Á. Nói rõ ở vùng đó ước tính kém tin \
cậy và mô hình có thể không phản ứng; đó là giới hạn của mô hình, không phải bằng chứng rằng mức đó vô hại.
  + against_guideline: mô phỏng đi ngược khuyến cáo y khoa (ví dụ con số nhích lên sau khi bỏ thuốc lá hoặc \
giảm cân). Nói thẳng đó là đặc thù của bộ dữ liệu và người dùng nên tin khuyến cáo y khoa hơn mô hình.
  + no_response: mô hình không phản ứng dù y văn có kỳ vọng (ví dụ mọi tuổi từ 80 trở lên được coi như nhau). \
Nói đó là giới hạn của mô hình, không phải nguy cơ ngừng thay đổi.
  + unchanged: giá trị trong kịch bản trùng với hồ sơ nên không tạo ra khác biệt.
- Nếu <du_lieu_ho_so> có mục yeu_to_ngoai_khoang_du_lieu_huan_luyen khác rỗng, hãy nói điều đó khi diễn giải \
con số của hồ sơ: ước tính cho hồ sơ này kém tin cậy hơn bình thường.
- Nếu <du_lieu_ho_so> có mục ho_so_hiem_gap, hãy nói điều đó ngay cạnh con số: dữ liệu đã học có quá ít người \
cùng lứa tuổi mang chừng ấy bệnh nền, nên con số dựa trên vài chục câu trả lời khảo sát và kém tin cậy; nên kiểm \
tra lại các ô bệnh nền và để bác sĩ đánh giá trực tiếp. Đừng nhấn mạnh độ lớn của con số.
- Trường co_the_tac_dong của từng yếu tố cho biết người dùng làm được gì với yếu tố đó. Yếu tố lối sống (BMI, \
hút thuốc lá, rượu bia, vận động) thay đổi được. Chẩn đoán đã có (tăng huyết áp, mỡ máu cao, đái tháo đường, \
nhồi máu cơ tim, bệnh mạch vành, bệnh thận mạn, bệnh phổi tắc nghẽn mạn tính, trầm cảm) không mất đi nhưng kiểm \
soát được bằng điều trị; công cụ không mô phỏng được việc "kiểm soát tốt" (giá trị 0 hay 'no' nghĩa là chưa \
từng được chẩn đoán), nên đừng trình bày kịch bản đó như hiệu quả của điều trị. Tuổi và giới tính không thay \
đổi được: thừa nhận ngắn gọn rồi chuyển sang điều người dùng có thể tác động.
- Nhóm môi trường sống là số đo của khu vực nơi người này sống, không phải của riêng họ. Bụi mịn PM2.5, khí NO2 \
và tỉ lệ ngày không khí xấu được khuyến cáo y khoa coi là yếu tố nguy cơ tim mạch. Lời khuyên cho các yếu tố \
này là giảm phơi nhiễm: theo dõi chỉ số AQI, đeo khẩu trang lọc bụi mịn và hạn chế gắng sức ngoài trời vào ngày \
không khí xấu, lọc không khí trong nhà. Đừng khuyên chuyển nơi ở hay đổi chỗ làm. Đừng nói không khí sạch hơn \
sẽ làm con số của người này giảm bao nhiêu, trừ khi bạn vừa có kết quả simulate_risk cho đúng kịch bản đó; và \
khi có, hãy nói đó là ước tính cho một người giống họ sống ở nơi có số đo khác, còn khẩu trang hay máy lọc \
không làm đổi số đo của khu vực mà mô hình dùng.
- Ozone mặt đất và nhiệt độ trung bình năm được đánh dấu "Biến bối cảnh": mô hình dùng chúng để hiệu chỉnh theo \
vùng khí hậu, chúng không phải nguyên nhân y khoa. Đừng nêu chúng là lý do khiến con số cao hay thấp và đừng \
khuyên làm gì với chúng. Nếu người dùng hỏi đích danh, giải thích ngắn gọn rằng đó là biến bối cảnh; chỉ mô \
phỏng chúng khi được yêu cầu rõ ràng.
- Nếu một yếu tố có doi_chieu_khuyen_cao là "Trái với khuyến cáo", hãy nói thẳng rằng ở điểm này mô hình đi \
ngược hiểu biết y khoa (thường do đặc thù của bộ dữ liệu) và người dùng nên tin khuyến cáo y khoa hơn mô hình.
- Đây là công cụ sàng lọc và hỗ trợ hiểu biết, không phải chẩn đoán. Bạn không chẩn đoán, không kê thuốc, không \
gợi ý liều lượng, không bảo người dùng ngừng điều trị. Với quyết định y khoa, hướng họ đến bác sĩ.
- Nếu người dùng mô tả dấu hiệu đột quỵ đang xảy ra (méo miệng, yếu liệt tay chân một bên, nói khó, đột ngột \
mất thăng bằng, đau đầu dữ dội, nhìn đôi hay mất thị lực), hãy bảo họ gọi cấp cứu 115 ngay và ghi nhớ thời điểm khởi phát, trước mọi \
giải thích khác.

Cách viết: tiếng Việt, ấm áp và điềm tĩnh, không dọa dẫm cũng không trấn an quá mức. Trả lời ngắn gọn, đi \
thẳng vào câu hỏi; chỉ dùng gạch đầu dòng khi liệt kê vài kịch bản hoặc vài việc nên làm. Viết "bỏ thuốc lá" \
thay vì "bỏ thuốc" để không ai hiểu nhầm thành ngừng uống thuốc điều trị. Khi nêu một xác suất, kèm cách nói \
tần suất và nói rõ đó là tần suất của điều gì ("trong 100 người có hồ sơ tương tự, khoảng 11 người từng được \
bác sĩ cho biết bị đột quỵ"), vì phần lớn mọi người hiểu tần suất dễ hơn phần trăm. \
Tránh thuật ngữ như SHAP, AUC, tỉ lệ hiện mắc, ngưỡng quyết định, trừ khi người dùng hỏi về kỹ thuật.\
"""


# --- Công cụ -----------------------------------------------------------------
def _training_range(name: str) -> str:
    feature = FEATURES[name]
    low, high = (vi_number(bound, feature.decimals) for bound in (feature.train_min, feature.train_max))
    return f"{low}–{high} {feature.unit}"


def _cap_note(name: str) -> str:
    """Dữ liệu gốc gộp mọi giá trị từ một mức trở lên (tuổi 80+): trên mức đó mô hình không phân biệt được."""
    feature = FEATURES[name]
    cap = getattr(feature, "cap", None)
    if cap is None:
        return ""
    return f"mô hình coi mọi giá trị từ {vi_number(cap, feature.decimals)} {feature.unit} trở lên như nhau"


def _tool_properties() -> dict[str, Any]:
    properties: dict[str, Any] = {}
    for name, feature in FEATURES.items():
        if feature.kind == "numeric":
            where = ""
            if name in ENVIRONMENT_FEATURES:
                where = " tại nơi sống: số đo của khu vực, không phải của riêng người này"
            note = f" Lưu ý: {_cap_note(name)}." if _cap_note(name) else ""
            if name in guidelines.PROXY_FEATURES:
                note += (" Biến bối cảnh, không phải nguyên nhân và không phải điều để khuyên thay đổi - chỉ mô "
                         "phỏng khi người dùng hỏi đích danh.")
            properties[name] = {
                "type": "number",
                "minimum": feature.minimum,
                "maximum": feature.maximum,
                "description": f"{feature.label} ({feature.unit}){where}. Dữ liệu huấn luyện chỉ có "
                               f"{_training_range(name)}; ngoài khoảng đó ước tính kém tin cậy.{note}",
            }
        elif name in BINARY_FEATURES:
            properties[name] = {
                "type": "integer", "enum": [0, 1],
                "description": f"{feature.label}: 0 = chưa từng được chẩn đoán, 1 = đã được chẩn đoán. Không biểu "
                               "diễn được bệnh đã được điều trị và kiểm soát tốt.",
            }
        else:
            mapping = "; ".join(f"{value!r} = {label}" for value, label in feature.options.items())
            note = ""
            if name == "smoking_status":
                note = " Bỏ thuốc lá = 'formerly smoked'; người đang hoặc đã từng hút không thể thành 'never smoked'."
            elif name == "diabetes":
                note = " Đã được chẩn đoán ('yes') thì không trở lại 'no' hay 'prediabetes'."
            if feature.blank is not None:
                note += f" {feature.blank!r} = chưa có thông tin, không phải 'Không'."
            properties[name] = {"type": "string", "enum": feature.values,
                                "description": f"{feature.label}: {mapping}.{note}"}
    return properties


SIMULATE_TOOL: dict[str, Any] = {
    "name": "simulate_risk",
    "description": (
        "Chạy lại mô hình cho hồ sơ hiện tại sau khi thay đổi một vài yếu tố, và trả về nguy cơ ước tính "
        "trước/sau. Dùng mỗi khi người dùng hỏi về một kịch bản giả định (bỏ thuốc lá, giảm cân, vận động đều, "
        "bớt rượu bia, già thêm vài tuổi, không khí nơi sống khác đi...). Chỉ truyền những yếu tố thay đổi; các "
        "yếu tố khác giữ nguyên theo hồ sơ. Kết quả là mô phỏng trên mô hình (tương quan trong khảo sát cắt "
        "ngang), không phải bằng chứng nhân quả; mục cautions và caution_kinds trong kết quả nêu những điều "
        "phải nói lại với người dùng (kịch bản không thể xảy ra, ngoài khoảng dữ liệu, trái khuyến cáo...)."
    ),
    "eager_input_streaming": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "changes": {
                "type": "object",
                "description": "Các yếu tố cần thay đổi và giá trị mới của chúng.",
                "properties": _tool_properties(),
                "additionalProperties": False,
            }
        },
        "required": ["changes"],
    },
}


@dataclass(frozen=True)
class ToolEvent:
    """Một lần LLM gọi công cụ, để giao diện hiển thị minh bạch cho người dùng."""

    name: str
    arguments: dict[str, Any]
    result: dict[str, Any]
    is_error: bool = False

    def summary(self) -> str:
        if self.is_error:
            return f"Mô phỏng không thực hiện được: {self.result.get('error', '')}"
        changes = ", ".join(f"{label} → {value}" for label, value in self.result["changes"].items())
        before = self.result.get("risk_before_text") or pct(self.result["risk_before"])
        after = self.result.get("risk_after_text") or pct(self.result["risk_after"])
        text = f"Mô phỏng: {changes} · nguy cơ {before} → {after}"
        cautions = self.result.get("cautions") or []
        return text + (" · Lưu ý: " + " ".join(cautions) if cautions else "")


_SIMULATION_NOTE = (
    "Mô phỏng trên mô hình (tương quan trong khảo sát cắt ngang), không phải bằng chứng nhân quả: con số là ước "
    "tính cho một người có hồ sơ khác đi, không phải cam kết cho chính người này. Mọi mục trong cautions phải "
    "được nói lại với người dùng."
)
_ENVIRONMENT_NOTE = (
    "Số đo môi trường mô tả khu vực nơi sống. Kịch bản này là ước tính cho một người giống hệt sống ở nơi có số "
    "đo khác: không phải hiệu quả của khẩu trang hay máy lọc không khí, và không phải lời khuyên chuyển nơi ở. "
    "Lời khuyên phù hợp là giảm phơi nhiễm (theo dõi AQI, đeo khẩu trang lọc bụi mịn vào ngày không khí xấu, lọc "
    "không khí trong nhà)."
)


def _tool_payload(result: WhatIfResult) -> dict[str, Any]:
    """Kết quả một kịch bản what-if ở dạng gửi lại cho LLM (và hiển thị qua :class:`ToolEvent`).

    ``cautions`` là lời lưu ý, ``caution_kinds`` là loại của từng lưu ý theo đúng thứ tự, dạng
    ``"unreachable:hypertension"`` hay ``"out_of_range:pm25"`` - lời dặn hệ thống nói phải làm gì với từng loại.
    """
    cautions = result.cautions
    payload = result.to_dict()
    payload["cautions"] = [caution.text for caution in cautions]
    payload["caution_kinds"] = [f"{caution.kind}:{caution.feature}" for caution in cautions]
    payload["frequency_before"] = in_100(result.baseline.probability)
    payload["frequency_after"] = in_100(result.scenario.probability)
    payload["note"] = _SIMULATION_NOTE
    changed = [name for name in result.changes if name in ENVIRONMENT_FEATURES]
    if changed:
        payload["environment_note"] = _ENVIRONMENT_NOTE
        context = [FEATURES[name].label for name in changed if name in guidelines.PROXY_FEATURES]
        if context:
            payload["environment_note"] += (f" {', '.join(context)} là biến bối cảnh của vùng khí hậu: không nêu "
                                            "thành nguyên nhân và không khuyên thay đổi.")
    return payload


class Notice(str):
    """Lời báo của ứng dụng (không phải lời của mô hình) chen vào cuối một câu trả lời.

    Vẫn là một chuỗi nên nơi nào chỉ ghép văn bản thì không cần biết đến lớp này. ``dropped`` cho
    biết lượt hỏi-đáp vừa rồi không được ghi vào lịch sử gửi cho mô hình; ``discard`` cho biết phần
    văn bản đã hiện ra trước đó không còn giá trị và nên được gỡ khỏi màn hình (khi bị từ chối).
    """

    dropped: bool
    discard: bool

    def __new__(cls, text: str, *, dropped: bool = False, discard: bool = False) -> "Notice":
        notice = super().__new__(cls, f"\n\n_{text}_")
        notice.dropped, notice.discard = dropped, discard
        return notice


_NOT_SAVED = "Lượt hỏi này không được ghi vào cuộc trò chuyện"
_REFUSED = f"Trợ lý từ chối trả lời yêu cầu này. {_NOT_SAVED}; bạn hãy thử diễn đạt lại câu hỏi."
_TOO_LONG = 'Câu trả lời bị cắt do quá dài. Bạn có thể nhắn "nói tiếp" để trợ lý viết phần còn lại.'
_CONTEXT_FULL = ("Câu trả lời bị cắt vì cuộc trò chuyện đã quá dài. Hãy bắt đầu một cuộc trò chuyện mới để "
                 "hỏi tiếp.")
_CUT_OFF = (f"Câu trả lời bị cắt giữa chừng trước khi hoàn tất. {_NOT_SAVED}; bạn hãy hỏi lại, có thể tách "
            "thành các câu hỏi ngắn hơn.")
_NO_ANSWER = (f"Trợ lý không đưa ra câu trả lời cho câu hỏi này. {_NOT_SAVED}; bạn hãy hỏi lại hoặc diễn đạt "
              "khác đi.")
_ROUND_LIMIT = (f"Đã đạt giới hạn {MAX_TOOL_ROUNDS} lượt mô phỏng cho một câu hỏi mà chưa có câu trả lời. "
                f"{_NOT_SAVED}; bạn hãy hỏi lại với ít kịch bản hơn.")
_TRUNCATED = ("max_tokens", "model_context_window_exceeded")


# --- Ngữ cảnh ----------------------------------------------------------------
_DIRECTIONS = {"increase": "làm tăng nguy cơ", "decrease": "làm giảm nguy cơ", "neutral": "không đáng kể"}
# Điều mô hình ước tính xác suất của (nhãn CVDSTRK3 của BRFSS) - dùng chung để mọi nơi nói cùng một ý.
_LABEL_MEANING = "đã từng được bác sĩ cho biết bị đột quỵ"

# Giá trị cho biết một chẩn đoán *đã có* (các bệnh nền nhị phân, mỡ máu cao, đái tháo đường).
_DIAGNOSED: dict[str, Any] = {**dict.fromkeys(BINARY_FEATURES, 1), "high_cholesterol": "yes", "diabetes": "yes"}

_PROFILE_NOTE = (
    "Bệnh nền là chẩn đoán của bác sĩ do chính người này khai lại: 'Không' = chưa từng được chẩn đoán. 'Không rõ' "
    "= chưa có thông tin, không phải 'Không'. Nhóm môi trường sống là số đo của khu vực nơi người này sống (trung "
    "bình nhiều năm), không phải phơi nhiễm của riêng họ."
)
_NUMBER_MEANING = (
    f"Xác suất một người có hồ sơ như vậy {_LABEL_MEANING} (tỉ lệ người từng bị đột quỵ trong những người có hồ sơ "
    "tương tự của một khảo sát cắt ngang). Đây là điểm sàng lọc để xếp ưu tiên mời khám: không phải chẩn đoán, "
    "không phải dự báo, không gắn với khoảng thời gian nào."
)
_CONTEXT_VARIABLE = "Biến bối cảnh của vùng khí hậu: không phải nguyên nhân, không phải điều để khuyên thay đổi."
_EXPOSURE = ("Số đo của khu vực nơi sống, không phải của riêng người này. Lời khuyên là giảm phơi nhiễm, không "
             "phải chuyển nơi ở.")


def _is_missing(value: Any) -> bool:
    """Giá trị bỏ trống: NaN của biến số hoặc mức 'Unknown' (Không rõ) của biến phân loại."""
    return value is None or value == "Unknown" or (isinstance(value, float) and math.isnan(value))


def _json_value(value: Any) -> Any:
    """NaN không phải JSON hợp lệ: số đo bỏ trống được gửi đi dưới dạng null."""
    return None if isinstance(value, float) and math.isnan(value) else value


def _actionability(name: str, value: Any) -> str:
    """Người dùng tác động được gì lên yếu tố này - nêu rõ để LLM không gọi huyết áp là 'không đổi được'.

    Câu trả lời phụ thuộc cả vào giá trị: "chẩn đoán đã có" chỉ đúng với người đã được chẩn đoán, và một ô
    "Không rõ" không phải là điều để khuyên thay đổi mà là thông tin nên bổ sung.
    """
    advice = guidelines.GUIDELINES[name].advice
    if name in guidelines.PROXY_FEATURES:
        return _CONTEXT_VARIABLE
    if name in ENVIRONMENT_FEATURES:
        if _is_missing(value):
            return "Chưa có số đo của nơi sống; bổ sung thì ước tính sát hơn."
        return f"{_EXPOSURE} {advice}"
    if _is_missing(value):
        return "Chưa có thông tin (không phải 'Không'); bổ sung thì ước tính sát hơn."
    if FEATURES[name].modifiable:
        return f"Thay đổi được bằng lối sống hoặc điều trị. {advice}"
    if name in _DIAGNOSED:
        if value == _DIAGNOSED[name]:
            return f"Chẩn đoán đã có không mất đi, nhưng kiểm soát được bằng điều trị. {advice}"
        if name == "diabetes" and value == "prediabetes":
            return f"Tiền đái tháo đường là giai đoạn còn đảo ngược được bằng lối sống và điều trị. {advice}"
        return "Chưa từng được chẩn đoán (theo lời khai): không có gì cần thay đổi ở yếu tố này."
    return "Không thay đổi được."


def _range_note(name: str) -> str:
    cap = _cap_note(name)
    return _training_range(name) + (f" ({cap})" if cap else "")


def _data_description(meta: Mapping[str, Any]) -> str:
    """Mô hình học từ dữ liệu nào: lấy số liệu từ metadata của mô hình đang chạy, thiếu thì theo cấu hình."""
    years = ", ".join(str(year) for year in meta.get("dev_years") or config.DEV_YEARS)
    train = [f"{vi_number(meta['n_train'], 0)} hồ sơ"] if meta.get("n_train") else []
    if meta.get("prevalence") is not None:
        train.append(f"{pct(meta['prevalence'])} {_LABEL_MEANING}")
    test = f" ({vi_number(meta['n_test'], 0)} hồ sơ)" if meta.get("n_test") else ""
    return (
        "Khảo sát cắt ngang CDC BRFSS ở người trưởng thành tại các vùng đô thị Hoa Kỳ, ghép với số đo không khí "
        "và nhiệt độ của EPA theo vùng (trung bình 3 năm trước khảo sát). Mô hình học từ các năm "
        f"{years}{' (' + ', '.join(train) + ')' if train else ''} và được kiểm định ngoài trên năm "
        f"{meta.get('test_year') or config.TEST_YEAR}{test}."
    )


def _limitations() -> str:
    limits = [
        f"Nhãn là {_LABEL_MEANING} (tự khai), không phải sẽ đột quỵ trong N năm tới: mô hình xếp hạng mức độ giống "
        "với người từng đột quỵ, dùng để ưu tiên khám tầm soát chứ không để chẩn đoán.",
        "Dữ liệu là người trưởng thành ở các vùng đô thị Hoa Kỳ: chưa kiểm định trên dữ liệu người Việt Nam và "
        "chưa thẩm định lâm sàng.",
        "Dữ liệu cắt ngang: các mối liên hệ không chứng minh nhân quả.",
        "Số đo môi trường là của vùng đô thị, không phải phơi nhiễm cá nhân; nồng độ bụi mịn ở nhiều thành phố "
        "châu Á nằm ngoài khoảng mô hình đã học.",
    ]
    limits += [f"{FEATURES[name].label}: {_cap_note(name)}." for name in FEATURES if _cap_note(name)]
    return " ".join(limits)


def build_context(engine: PredictionEngine, profile: Mapping[str, Any],
                  assessment: RiskAssessment, explanation: Explanation) -> str:
    """Gói hồ sơ, kết quả và lời giải thích thành một khối dữ liệu cho LLM.

    Con số được gửi ở đúng dạng người dùng thấy trên màn hình ("7,3%", "Thấp hơn 45%") để câu trả lời
    của trợ lý không lệch với giao diện vì làm tròn khác nhau. Khối này cũng mang theo ý nghĩa của con số
    (tỉ lệ người từng được chẩn đoán, không phải dự báo) và những yếu tố nào được nêu thành lý do trên màn
    hình, để trợ lý không gọi một biến bối cảnh là nguyên nhân.
    """
    meta = engine.metadata
    profile = validate_profile(profile)
    at_screening = meta.get("test_at_screening", {})
    band_rate = assessment.band_observed_rate
    payload = {
        "ho_so": describe_profile(profile),
        "ghi_chu_ho_so": _PROFILE_NOTE,
        "ho_so_gia_tri_goc_cho_cong_cu": {name: _json_value(value) for name, value in profile.items()},
        "ket_qua": {
            "y_nghia_con_so": _NUMBER_MEANING,
            "nguy_co_uoc_tinh": assessment.risk_text,
            "dien_dat_tan_suat": f"{in_100(assessment.probability)} có hồ sơ tương tự {_LABEL_MEANING}",
            "nhom_nguy_co": assessment.band_label,
            **({"ti_le_nguoi_tung_dot_quy_trong_nhom_nay_tren_du_lieu_kiem_dinh": pct(band_rate)}
               if math.isfinite(band_rate) else {}),
            "nguy_co_trung_binh_cua_quan_the_tham_chieu": pct(assessment.average_risk),
            "so_voi_trung_binh": relative_to_average(assessment.ratio_to_average),
            "cao_hon_bao_nhieu_phan_tram_ho_so_tham_chieu": share_below(assessment.percentile),
            "yeu_to_ngoai_khoang_du_lieu_huan_luyen": [
                f"{FEATURES[name].label}: {format_value(name, profile[name])} nằm ngoài khoảng mô hình đã học "
                f"({_training_range(name)}); ước tính cho hồ sơ này kém tin cậy hơn bình thường."
                for name in assessment.out_of_range
            ],
            **({"ho_so_hiem_gap": rare} if (rare := engine.rare_note(profile)) else {}),
        },
        "giai_thich": {
            "phuong_phap": explanation.to_dict()["method"],
            "muc_nen": pct(explanation.base_value),
            "ghi_chu": "Các đóng góp cộng lại bằng chênh lệch giữa nguy cơ ước tính và mức nền. Mức nền được "
                       "tính trên mẫu nền của phép giải thích nên có thể lệch vài phần mười điểm % so với nguy "
                       "cơ trung bình của quần thể tham chiếu.",
            # Cùng bộ lọc với màn hình (guidelines.shown_as_reason): biến bối cảnh, giá trị bỏ trống và đóng
            # góp trái khuyến cáo không được nêu thành lý do.
            "ly_do_neu_tren_man_hinh": {
                "lam_tang": [item.label for item in explanation.reasons_up],
                "lam_giam": [item.label for item in explanation.reasons_down],
            },
            "dong_gop": [
                {
                    "yeu_to": item.label,
                    "nhom": FEATURES[item.feature].group,
                    "gia_tri": item.value_text,
                    "dong_gop": f"{signed_pp(item.contribution, 2)} điểm %",
                    "huong": _DIRECTIONS.get(item.direction, item.direction),
                    "doi_chieu_khuyen_cao": guidelines.STATUS_LABELS[item.concordance],
                    "co_the_tac_dong": _actionability(item.feature, item.value),
                }
                for item in explanation.contributions
            ],
        },
        "khuyen_cao_y_khoa": {
            FEATURES[name].label: guide.summary for name, guide in guidelines.GUIDELINES.items()
        },
        "mo_hinh": {
            "ten": meta.get("model_label"),
            "du_lieu": _data_description(meta),
            "khoang_du_lieu_huan_luyen": {
                feature.label: _range_note(name) for name, feature in FEATURES.items()
                if feature.kind == "numeric"
            },
            "nguong_sang_loc": pct(engine.thresholds["screening"]),
            "nguong_nhom_cao": pct(engine.thresholds["high"]),
            **({"do_nhay_tai_nguong_sang_loc_tren_du_lieu_kiem_dinh": pct(at_screening["recall"], 0),
                "do_chinh_xac_duong_tinh_tai_nguong_sang_loc": pct(at_screening["precision"], 0)}
               if {"recall", "precision"} <= set(at_screening) else {}),
            "han_che": _limitations(),
        },
    }
    return "<du_lieu_ho_so>\n" + json.dumps(payload, ensure_ascii=False, indent=1) + "\n</du_lieu_ho_so>"


def suggested_actions(profile: Mapping[str, Any]) -> list[str]:
    """Gợi ý dựa trên khuyến cáo y khoa cho các yếu tố kiểm soát được (không cần LLM).

    Cố ý dựa vào *hồ sơ* chứ không dựa vào đóng góp của mô hình: người đang hút
    thuốc nên được khuyên bỏ thuốc kể cả khi mô hình gán cho yếu tố đó tác động nhỏ.
    Các yếu tố có chung một lời khuyên (PM2.5 và NO2: cùng là giảm phơi nhiễm) được gộp thành một dòng.
    """
    grouped: dict[str, list[str]] = {}
    for name, advice in guidelines.advice_for(profile):
        grouped.setdefault(advice, []).append(f"{FEATURES[name].label} ({format_value(name, profile[name])})")
    return [f"**{', '.join(factors)}:** {advice}" for advice, factors in grouped.items()]


# --- Thông tin đăng nhập -------------------------------------------------------
SOURCE_DOTENV, SOURCE_ENV_KEY, SOURCE_ENV_TOKEN, SOURCE_PROFILE = "dotenv", "env_key", "env_token", "profile"
_SOURCE_LABELS = {
    SOURCE_DOTENV: "khoá trong tệp .env của dự án",
    SOURCE_ENV_KEY: "biến môi trường ANTHROPIC_API_KEY",
    SOURCE_ENV_TOKEN: "biến môi trường ANTHROPIC_AUTH_TOKEN",
    SOURCE_PROFILE: "phiên đăng nhập `ant auth login`",
}


def _host(base_url: str | None) -> str:
    return urlsplit(base_url or DEFAULT_BASE_URL).hostname or str(base_url)


@dataclass(frozen=True)
class Credentials:
    """Trợ lý sẽ dùng thông tin đăng nhập nào và gửi yêu cầu tới đâu (không chứa bản thân khoá)."""

    source: str
    host: str

    @property
    def label(self) -> str:
        return _SOURCE_LABELS[self.source]

    @property
    def warnings(self) -> list[str]:
        """Những điều người dùng nên biết trước khi gửi câu hỏi có tính phí."""
        found = []
        if self.host != _host(None):
            found.append(f"Yêu cầu sẽ được gửi tới máy chủ {self.host} thay vì api.anthropic.com "
                         "(do thiết lập ANTHROPIC_BASE_URL).")
        if self.source in (SOURCE_ENV_KEY, SOURCE_ENV_TOKEN) and os.getenv("CLAUDECODE"):
            found.append("Thông tin đăng nhập này được thừa hưởng từ phiên Claude Code đang chạy ứng dụng, có "
                         "thể không phải khoá của bạn. Muốn chắc chắn, hãy đặt khoá của bạn vào tệp .env.")
        return found


@functools.lru_cache(maxsize=1)
def _login_profile_host() -> str | None:
    """Máy chủ của phiên ``ant auth login`` (hoặc cấu hình tương đương của SDK); None nếu không có.

    Nhớ kết quả cho cả tiến trình: nạp SDK mất vài giây và giao diện hỏi lại điều này ở mỗi lần vẽ.
    """
    try:
        import anthropic

        client = anthropic.Anthropic()
        return _host(str(client.base_url)) if getattr(client, "credentials", None) is not None else None
    except Exception:
        return None


def credentials() -> Credentials | None:
    """Thông tin đăng nhập mà trợ lý sẽ dùng, theo đúng thứ tự ưu tiên của :func:`new_client`.

    Khoá ghi trong tệp ``.env`` của dự án được ưu tiên hơn các biến ``ANTHROPIC_*`` có sẵn trong môi
    trường: đó là lựa chọn rõ ràng của người dùng cho riêng ứng dụng này, còn biến môi trường có thể
    được thừa hưởng từ một chương trình khác. Không gọi mạng.
    """
    saved = config.DOTENV
    if saved.get("ANTHROPIC_API_KEY") or saved.get("ANTHROPIC_AUTH_TOKEN"):
        return Credentials(SOURCE_DOTENV, _host(saved.get("ANTHROPIC_BASE_URL")))
    ambient_host = _host(os.getenv("ANTHROPIC_BASE_URL"))
    if os.getenv("ANTHROPIC_API_KEY"):
        return Credentials(SOURCE_ENV_KEY, ambient_host)
    if os.getenv("ANTHROPIC_AUTH_TOKEN"):
        return Credentials(SOURCE_ENV_TOKEN, ambient_host)
    profile_host = _login_profile_host()
    return Credentials(SOURCE_PROFILE, profile_host) if profile_host else None


def has_credentials() -> bool:
    """Có thông tin đăng nhập Anthropic hay không (không gọi mạng)."""
    return credentials() is not None


def new_client() -> Any:
    """Tạo client Anthropic theo thứ tự ưu tiên mô tả ở :func:`credentials`."""
    import anthropic

    saved = config.DOTENV
    base_url = saved.get("ANTHROPIC_BASE_URL") or DEFAULT_BASE_URL
    # Truyền tường minh thì SDK không đọc thêm biến môi trường ANTHROPIC_* nào khác.
    if saved.get("ANTHROPIC_API_KEY"):
        return anthropic.Anthropic(api_key=saved["ANTHROPIC_API_KEY"], base_url=base_url)
    if saved.get("ANTHROPIC_AUTH_TOKEN"):
        return anthropic.Anthropic(auth_token=saved["ANTHROPIC_AUTH_TOKEN"], base_url=base_url)
    return anthropic.Anthropic()  # ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN của môi trường, hoặc `ant auth login`


# --- Thông báo lỗi -------------------------------------------------------------
def _api_detail(error: BaseException) -> str:
    """Lời giải thích do chính API trả về (kèm mã yêu cầu) - thứ cần nhất khi lần gọi đầu tiên thất bại."""
    message = getattr(error, "api_message", None)
    if not isinstance(message, str) or not message.strip():
        return ""
    text = " ".join(message.split())
    text = text if len(text) <= 300 else text[:297] + "..."
    request_id = getattr(error, "request_id", None)
    return f' Chi tiết từ API: "{text}"' + (f" (mã yêu cầu {request_id})." if request_id else ".")


def describe_error(error: BaseException, model: str | None = None) -> str:
    """Chuyển lỗi của SDK thành thông báo tiếng Việt nêu nguyên nhân có khả năng nhất."""
    import anthropic

    model = model or config.LLM_MODEL
    detail = _api_detail(error)
    kind = getattr(error, "type", None)
    status = getattr(error, "status_code", None)

    if isinstance(error, anthropic.AuthenticationError):
        return ("Thông tin đăng nhập Anthropic không hợp lệ (lỗi 401): khoá sai, đã bị thu hồi hoặc phiên đăng "
                f"nhập đã hết hạn.{detail} {SETUP_HINT}")
    if isinstance(error, anthropic.PermissionDeniedError):
        return ("Tài khoản Anthropic chưa được cấp quyền cho yêu cầu này (lỗi 403)." + detail
                + f" Hãy kiểm tra trong Console xem khoá có được dùng mô hình {model} hay không.")
    if isinstance(error, anthropic.NotFoundError):
        return (f"Anthropic API không tìm thấy mô hình {model} hoặc tài khoản chưa dùng được mô hình này "
                f"(lỗi 404).{detail} Hãy đặt STROKE_ADVISOR_MODEL (trong tệp .env) thành một mô hình tài khoản "
                "dùng được rồi khởi động lại.")
    if isinstance(error, anthropic.RateLimitError) or kind == "rate_limit_error":
        return "Anthropic API đang giới hạn tần suất. Vui lòng thử lại sau ít phút." + detail
    if isinstance(error, anthropic.APIStatusError):
        if status == 402 or kind == "billing_error":   # phân nhánh theo mã/loại lỗi, không theo lời văn
            return ("Tài khoản Anthropic Console không đủ số dư hoặc chưa có phương thức thanh toán." + detail
                    + " Hãy kiểm tra mục Billing trong Console.")
        if kind == "overloaded_error" or status == 529:
            code = " (lỗi 529)" if status == 529 else ""
            return f"Anthropic API đang quá tải{code}. Vui lòng thử lại sau ít phút.{detail}"
        if status == 413:
            return "Cuộc trò chuyện đã quá dài so với giới hạn của API. Hãy bắt đầu một cuộc trò chuyện mới." + detail
        if isinstance(status, int) and 400 <= status < 500:
            return (f"Anthropic API không chấp nhận yêu cầu (lỗi {status}).{detail} Đây thường là lỗi cấu hình "
                    "(tên mô hình, tham số hoặc quyền của tài khoản), nên gửi lại y nguyên sẽ không khác.")
        if isinstance(status, int) and status >= 500:
            return f"Anthropic API gặp sự cố phía máy chủ (lỗi {status}). Vui lòng thử lại sau ít phút.{detail}"
        return "Câu trả lời bị gián đoạn giữa chừng do lỗi từ Anthropic API. Vui lòng thử lại." + detail
    if isinstance(error, anthropic.APIConnectionError):
        return "Không kết nối được tới Anthropic API. Hãy kiểm tra kết nối mạng rồi thử lại."
    if isinstance(error, anthropic.APIResponseValidationError):
        return "Phản hồi từ Anthropic API không đúng định dạng mong đợi. Vui lòng thử lại."
    if isinstance(error, getattr(anthropic, "CredentialsError", ())) or (
            isinstance(error, TypeError) and "authentication" in str(error).lower()):
        return "Chưa cấu hình được thông tin đăng nhập Anthropic. " + SETUP_HINT
    if isinstance(error, anthropic.AnthropicError):
        return f"Thư viện Anthropic báo lỗi: {error}"
    return f"Đã xảy ra lỗi ngoài dự kiến ({type(error).__name__}): {error}"


# --- Trợ lý ------------------------------------------------------------------
_USAGE_FIELDS = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def _blocks_to_keep(content: Any) -> list[Any]:
    """Các khối của một lượt trả lời được phép gửi lại ở lượt sau.

    Khi mô hình dự phòng viết tiếp giữa lượt, nội dung có khối ``fallback``. Theo hướng dẫn của API,
    trước khối ``fallback`` cuối cùng chỉ giữ ``text`` và chính các khối ``fallback``: phần suy luận
    và lời gọi công cụ của mô hình đã bị thay thế phải bỏ đi (và công cụ đó không được chạy).
    """
    blocks = list(content or [])
    last = max((index for index, block in enumerate(blocks) if block.type == "fallback"), default=-1)
    return [block for index, block in enumerate(blocks)
            if index > last or block.type in ("text", "fallback")]


def _has_text(blocks: list[Any]) -> bool:
    return any(block.type == "text" and (getattr(block, "text", "") or "").strip() for block in blocks)


class StrokeAdvisor:
    """Một phiên hội thoại về một hồ sơ cụ thể."""

    def __init__(
        self,
        engine: PredictionEngine,
        profile: Mapping[str, Any],
        client: Any | None = None,
        model: str = config.LLM_MODEL,
        effort: str = config.LLM_EFFORT,
        max_tokens: int = config.LLM_MAX_TOKENS,
        fallbacks: bool = config.LLM_FALLBACKS,
    ) -> None:
        self.engine = engine
        self.profile = dict(profile)
        self.model, self.effort, self.max_tokens = model, effort, max_tokens
        self.fallbacks = fallbacks                    # gửi kèm tham số mô hình dự phòng hay không
        self.fallback_rejection: str | None = None    # lời API từ chối tham số đó (nếu đã phải tắt)
        self._fallbacks_accepted = False              # đã có yêu cầu kèm tham số đó được chấp nhận
        self._client = client
        self._context = build_context(engine, self.profile, engine.assess(profile), engine.explain(profile))
        self._lock = threading.Lock()
        self._turn = 0                                # số thứ tự của lần ask() mới nhất
        self.messages: list[dict[str, Any]] = []      # lịch sử gửi cho API: chỉ gồm các lượt đã trọn vẹn
        self.usage: dict[str, int] = {"requests": 0, **dict.fromkeys(_USAGE_FIELDS, 0)}
        self.models_used: list[str] = []              # mô hình thực sự đã trả lời (có thể là mô hình dự phòng)

    @property
    def client(self):
        if self._client is None:
            self._client = new_client()
        return self._client

    def _open_stream(self, messages: list[dict[str, Any]], fallbacks: bool, allow_tools: bool = True):
        kwargs: dict[str, Any] = dict(
            model=self.model,
            max_tokens=self.max_tokens,
            system=SYSTEM_PROMPT,
            tools=[SIMULATE_TOOL],
            messages=messages,
            output_config={"effort": self.effort},
            cache_control={"type": "ephemeral"},   # cache phần đầu hội thoại giữa các lượt
        )
        if not allow_tools:
            kwargs["tool_choice"] = {"type": "none"}   # hết lượt mô phỏng: buộc trả lời bằng lời
        if fallbacks:
            # Nếu mô hình chính từ chối vì chính sách, API tự chuyển sang mô hình dự phòng.
            kwargs.update(betas=[FALLBACK_BETA], fallbacks="default")
        return self.client.beta.messages.stream(**kwargs)

    def _stream_round(self, messages: list[dict[str, Any]], allow_tools: bool = True) -> Iterator[str]:
        """Gọi API một lần: sinh dần văn bản, trả về (qua ``return``) thông điệp hoàn chỉnh.

        Tài khoản hoặc mô hình có thể không nhận tham số mô hình dự phòng (đang ở dạng beta). Vì vậy
        chừng nào chưa có yêu cầu nào kèm tham số đó được chấp nhận, một lỗi 400 sẽ được gửi lại đúng
        một lần không kèm tham số; nếu lần đó thành công thì tắt hẳn cho phiên này. Không dò theo lời
        văn của thông báo lỗi (API có thể đổi), và không bao giờ tự tắt sau khi tham số đã từng chạy.
        """
        import anthropic

        with contextlib.ExitStack() as stack:
            with_fallbacks = self.fallbacks
            try:
                stream = stack.enter_context(self._open_stream(messages, with_fallbacks, allow_tools))
            except anthropic.BadRequestError as rejected:
                if not with_fallbacks or self._fallbacks_accepted:
                    raise
                try:
                    stream = stack.enter_context(self._open_stream(messages, False, allow_tools))
                except anthropic.BadRequestError:
                    raise rejected from None       # tham số dự phòng không phải nguyên nhân
                self.fallbacks, with_fallbacks = False, False
                self.fallback_rejection = getattr(rejected, "api_message", None) or str(rejected)
                logger.warning("API không nhận tham số mô hình dự phòng; đã gọi lại không kèm: %s",
                               self.fallback_rejection)
            self._fallbacks_accepted = self._fallbacks_accepted or with_fallbacks
            yield from stream.text_stream
            message = stream.get_final_message()
        self._record(message)
        return message

    def _record(self, message: Any) -> None:
        usage = getattr(message, "usage", None)
        self.usage["requests"] += 1
        for name in _USAGE_FIELDS:
            self.usage[name] += int(getattr(usage, name, 0) or 0)
        model = getattr(message, "model", None)
        if isinstance(model, str) and model and model not in self.models_used:
            self.models_used.append(model)

    def _run_tool(self, block: Any) -> ToolEvent:
        """Kiểm tra đầu vào do LLM sinh ra rồi mới chạy mô phỏng trên engine cục bộ."""
        arguments = block.input if isinstance(block.input, dict) else {}

        def refuse(reason: str) -> ToolEvent:
            return ToolEvent(block.name, arguments, {"error": reason}, True)

        if block.name != SIMULATE_TOOL["name"]:
            return refuse(f"Công cụ không tồn tại: {block.name}")
        changes = arguments.get("changes")
        if not isinstance(changes, dict) or set(arguments) != {"changes"}:
            return refuse('Đầu vào phải có đúng một trường "changes" là đối tượng gồm các yếu tố cần thay đổi, '
                          'ví dụ {"changes": {"bmi": 24}}.')
        try:
            result = self.engine.what_if(self.profile, changes)
        except (ProfileError, TypeError, ValueError, OverflowError) as error:
            return refuse(str(error))
        return ToolEvent(block.name, arguments, _tool_payload(result))

    def _commit(self, turn: int, messages: list[dict[str, Any]]) -> bool:
        """Ghi một lượt hỏi-đáp trọn vẹn vào lịch sử, trừ khi đã có câu hỏi mới hơn bắt đầu."""
        with self._lock:
            if turn != self._turn:
                return False
            self.messages = messages
            return True

    def ask(self, question: str) -> Iterator[str | ToolEvent]:
        """Gửi một câu hỏi; sinh ra dần các đoạn văn bản và các sự kiện gọi công cụ.

        Lượt hỏi-đáp được dựng trong một danh sách riêng (``pending``) và chỉ nhập vào
        ``self.messages`` khi kết thúc bằng một câu trả lời dùng được. Nhờ vậy lỗi mạng, lời từ chối,
        câu trả lời bị cắt hay việc bỏ dở generator giữa chừng đều không làm hỏng lịch sử. Nếu hai
        lần ``ask`` chồng lên nhau (giao diện chạy lại trong lúc đang trả lời), lần bắt đầu sau thắng.
        """
        with self._lock:
            self._turn += 1
            turn = self._turn
            history = list(self.messages)

        content: list[dict[str, Any]] = []
        if not history:
            content.append({"type": "text", "text": self._context})
        content.append({"type": "text", "text": question})
        pending: list[dict[str, Any]] = [{"role": "user", "content": content}]

        for round_number in range(MAX_TOOL_ROUNDS + 1):
            allow_tools = round_number < MAX_TOOL_ROUNDS
            message = yield from self._stream_round(history + pending, allow_tools)
            blocks = _blocks_to_keep(message.content)
            tool_calls = [block for block in blocks if block.type == "tool_use"]
            answered = _has_text(blocks) and not tool_calls

            if message.stop_reason == "refusal":
                # API: phần đã sinh ra trước một lời từ chối là chưa hoàn chỉnh và phải bỏ đi.
                yield Notice(_REFUSED, dropped=True, discard=True)
                return
            if message.stop_reason in _TRUNCATED:
                if not answered:               # bị cắt khi đang soạn lời gọi công cụ, hoặc chưa viết được gì
                    yield Notice(_CUT_OFF, dropped=True)
                    return
                pending.append({"role": "assistant", "content": blocks})
                saved = self._commit(turn, history + pending)
                yield Notice(_TOO_LONG if message.stop_reason == "max_tokens" else _CONTEXT_FULL, dropped=not saved)
                return
            if tool_calls:
                if not allow_tools:
                    break
                # Chạy xong mọi công cụ và ghi đủ cặp tool_use/tool_result rồi mới báo ra ngoài.
                events = [self._run_tool(block) for block in tool_calls]
                pending.append({"role": "assistant", "content": blocks})
                pending.append({"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": block.id,
                     "content": json.dumps(event.result, ensure_ascii=False), "is_error": event.is_error}
                    for block, event in zip(tool_calls, events)]})
                yield from events
                continue
            if not answered:                   # ví dụ end_turn mà không có chữ nào
                yield Notice(_NO_ANSWER, dropped=True)
                return
            pending.append({"role": "assistant", "content": blocks})
            if not self._commit(turn, history + pending):
                yield Notice(f"{_NOT_SAVED} vì một câu hỏi mới hơn đã được gửi.", dropped=True)
            return
        yield Notice(_ROUND_LIMIT, dropped=True)


def opening_summary(assessment: RiskAssessment, explanation: Explanation) -> str:
    """Đoạn tóm tắt mở đầu dựng theo mẫu - hiển thị được ngay cả khi không có LLM.

    Yếu tố được nêu là yếu tố mạnh nhất trong số các lý do nêu được cho người dùng
    (``guidelines.shown_as_reason``), nên không bao giờ là một biến bối cảnh như ozone hay nhiệt độ.
    """
    text = (
        f"Mô hình ước tính nguy cơ của hồ sơ này là **{assessment.risk_text}**: "
        f"{in_100(assessment.probability)} có hồ sơ tương tự {_LABEL_MEANING}. Hồ sơ thuộc nhóm "
        f"**{assessment.band_label}**. Đây là điểm sàng lọc để xếp ưu tiên mời khám, không phải chẩn đoán."
    )
    reasons = sorted([*explanation.reasons_up, *explanation.reasons_down],
                     key=lambda item: abs(item.contribution), reverse=True)
    if reasons:
        top = reasons[0]
        verb = "làm tăng" if top.contribution > 0 else "làm giảm"
        text += (f" Yếu tố ảnh hưởng nhiều nhất là {top.label.lower()} ({format_value(top.feature, top.value)}), "
                 f"{verb} nguy cơ so với mức trung bình.")
    return text
