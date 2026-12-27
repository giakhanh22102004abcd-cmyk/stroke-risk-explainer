"""Cột "Tiền sử bệnh" viết tự do.

Danh sách khám ở Việt Nam ít khi tách mỗi bệnh một cột. Thường chỉ có một ô: "THA 5 năm, ĐTĐ type 2". Bỏ qua ô ấy thì người đang có bệnh bị
xếp như người khỏe. Mô-đun này đọc ô đó theo hướng thận trọng: chỉ nhận đúng tên bệnh hay chữ viết tắt quen dùng, bỏ qua câu phủ
định và bệnh của người nhà, và chỗ nào viết không chắc ("theo dõi", "nghi") thì không đoán mà để bác sĩ xem lại.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from functools import lru_cache
from typing import Any

from .schema import fold_text, is_blank

COLUMNS = {"tien su", "tien su benh", "tien su benh tat", "tien su benh ly", "tien su ban than", "tien su benh ban than", "tien su benh tat ban than", "ban than",
           "benh su", "benh ly", "benh ly nen", "benh nen", "benh man tinh", "benh ly man tinh", "benh kem theo", "benh tat", "benh tat neu co", "cac benh tat neu co", "cac benh tat", "tien su benh tat cua ban than", "tien su benh cua ban than", "benh dang mac",
           "benh dang dieu tri", "benh ly dang dieu tri", "benh hien mac", "chan doan", "chan doan benh", "ket luan", "ket luan benh", "ket luan kham", "ket luan suc khoe",
           "benh phat hien", "medical history", "diagnosis"}
YES, DOUBT = "yes", "doubt"
STROKE, AFIB = "prior_stroke", "atrial_fibrillation"
# "ĐTĐ" vừa là đái tháo đường vừa là điện tâm đồ: theo sau là chữ của điện tim thì không phải bệnh.
_ECG = r"(?:nhip|xoang|binh|bt\b|blo|truc|day|bat|trong|st\b|ngoai|thieu|rung|co (?:nhip|blo|ngoai|rung))"
_GLUCOSE_WORDS = rf"(?:dai thao duong|tieu duong|dtd(?:t?[12])?(?! ?[:=]? ?{_ECG})|diabetes)"
_PRE = r"tien (?:mac )?(?:benh )?(?:dai thao duong|tieu duong|dtd)|(?:roi loan|giam) dung nap (?:glucose|duong)|prediabetes"
_FAT = r"(?:cholesterol|triglycerid\w*|lipid|lipit|ldl(?: ?c)?)(?: (?:toan phan|xau|mau))?"
_BRAIN_VESSEL = r"(?:dong )?mach (?:mau )?nao"
# Tên bệnh và chữ viết tắt đã bỏ dấu, chữ thường. Bệnh nào không có trong mô hình thì không đọc.
DISEASES: dict[str, str] = {
    "hypertension": r"(?:tang|cao) (?:huyet ap|ha)|(?:huyet ap|ha) (?:tang )?cao|tha|hypertension",
    "diabetes": _GLUCOSE_WORDS,
    "high_cholesterol": rf"(?:tang |roi loan )?mo (?:trong )?mau(?: cao)?|roi loan (?:chuyen hoa )?(?:lipid|lipit|mo)(?: mau)?|rl ?lipid(?: mau)?|rllpm?|rllm|rlmm|rlch ?(?:lp|lipid)m?|tang {_FAT}|{_FAT} (?:tang |rat )?cao|mau nhiem mo",
    "heart_attack": r"nhoi mau co tim|nmct",
    "coronary_disease": r"(?:benh |hep |tac |xo vua )?(?:dong )?mach vanh|(?:hoi chung|benh|suy|hep) vanh|b?dmv|bmv|benh tim thieu mau(?: cuc bo)?|thieu mau (?:cuc bo )?co tim|btttmcb|(?:con )?dau that nguc",
    "kidney_disease": r"suy than|suy (?:giam )?chuc nang than|benh than man(?: tinh)?|than man|(?:chay|ghep) than|than nhan tao|loc mau(?: chu ky)?|btmgdc|ckd",
    "copd": r"copd|bptnmt?|(?:benh )?phoi tac nghen(?: man tinh)?|(?:tac )?nghen phoi man(?: tinh)?|khi phe thung|(?:viem phe quan|vpq) man(?: tinh)?",
    "depression": r"tram cam",
    STROKE: (r"dot qu[yi]|dqn|stroke|tai bien(?: mach mau nao)?(?! (?:san|dieu tri|truyen|phau|gay|thuoc|y khoa))|tbmm?nn?|nmn|xhn"
             rf"|nhoi mau (?:(?!co tim)\w+ ){{0,2}}nao|(?:xuat huyet|chay mau) (?:\w+ ){{0,2}}nao|(?:xuat huyet|chay mau) duoi nhen|(?:tac|nghen|dut|vo) {_BRAIN_VESSEL}|(?:con )?thieu mau nao thoang qua"),
    AFIB: r"rung (?:tam )?nhi|afib|atrial fibrillation",
}
# Chữ thật hay gặp nhưng chưa nói đủ: "bệnh huyết áp", "đặt stent", "liệt nửa người". Không đoán, chỉ nhờ bác sĩ hỏi lại.
_ALONE = r"^(?:(?:benh|bi|co|mac|tien su|dang|dieu tri|ly|ve) )*"
_SPAN = r"(?: (?:\d+ (?:nam|thang)|nhe|lau nam|nhieu nam))*$"
UNSURE: dict[str, str] = {
    "hypertension": rf"benh (?:ly )?(?:ve )?huyet ap|(?:huyet ap|ha) (?:tang|dao dong|that thuong|khong on dinh|len xuong)|(?:hay|bi) len (?:huyet ap|ha)|{_ALONE}(?:huyet ap|ha){_SPAN}",
    "diabetes": rf"(?:tang |cao )duong(?: (?:huyet|mau))?\b|duong(?: (?:huyet|mau))? (?:tang |hoi |rat )?cao|{_ALONE}duong (?:huyet|mau){_SPAN}",
    "coronary_disease": rf"(?<!duong mat )(?<!nieu quan )(?:stent|nong mach|bac cau)(?! (?:{_BRAIN_VESSEL}|(?:dong )?mach (?:canh|chu|chau|dui|than)|duong mat|nieu quan))|benh (?:ly )?(?:ve )?tim(?: mach)?(?! bam sinh)|(?<!khoa )(?<!kham )(?<!noi )(?<!ngoai )(?<!vien )tim mach$|btm",
    "kidney_disease": r"(?:benh (?:ly )?(?:ve )?|viem )(?:cau )?than(?! kinh)|than hu|than iga|btm|stm",
    "copd": r"(?:tac )?nghen phoi",
    STROKE: rf"liet (?:nua|ban) (?:nguoi|than)|yeu (?:liet )?nua nguoi|di chung nao|benh (?:ly )?{_BRAIN_VESSEL}|tia(?! (?:xa|x|laser|gamma|cuc|hong ngoai|plasma))|dq",
    AFIB: r"(?:roi loan |rl )?(?:loan )?nhip tim khong deu|loan nhip(?! tho)|(?:roi loan|rl) nhip(?! tho)|rlnt|lnht|cuong nhi",
}
_WORD = {name: re.compile(rf"\b(?:{words})\b") for name, words in DISEASES.items()}
_HINT = {name: re.compile(rf"(?:\b|^)(?:{words})(?:\b|$)") for name, words in UNSURE.items()}
_PREDIABETES = re.compile(rf"\b(?:{_PRE})\b")
_PREGNANCY = re.compile(r"\bthai (?:k[yi]|nghen|san)\b|\btien san giat\b|(?<!truoc )\b(?:khi|luc|dang|trong luc) (?:mang|co) thai\b")   # hết thai thì hết, không phải bệnh nền
# Chưa hẳn là bệnh: tăng huyết áp "áo choàng trắng", "tiền tăng huyết áp", cầu cơ mạch vành.
_NOT_YET = re.compile(r"\bao choang trang\b|\btien (?:mac )?(?:benh )?(?:(?:tang|cao) (?:huyet ap|ha)|tha)\b|\bcau co\b")
_NO = re.compile(r"\b(?:khong|chua|loai tru|k co|ko|no)\b")
_NO_AFTER = re.compile(r"\b(?:khong|chua|ko)(?: (?:co|bi|mac|phat hien|ghi nhan))?$")                     # "THA: không"
# "THA không điều trị", "chưa uống thuốc", "không biến chứng": vẫn là đang có bệnh. Gõ không dấu thì "chua tri" là chữa trị hay chưa trị cũng vậy.
_STILL_YES = re.compile(r"\b(?:khong|chua|ko) (?:dieu tri|uong|dung|deu|thuong xuyen|on dinh|kiem soat|ro|nho|bien chung|tai kham|tri|khoi|lanh|can)\b")
_MAYBE = re.compile(r"\b(?:theo doi|td|t/d|nghi|nghi ngo|co the|nguy co|du phong|phong ngua|tam soat)\b|\?")
# So cả dấu: "bó bột" không phải "bố". Ô gõ không dấu thì mới so chữ không dấu.
_FAMILY = re.compile(r"\b(?:gia đình|bố|mẹ|cha|ba|má|ông|bà|anh|chị|em|con trai|con gái|vợ|chồng|họ hàng)\b")
_FAMILY_PLAIN = re.compile(r"\b(?:gia dinh|bo|me|cha|ba|ong|anh|chi|em|con trai|con gai|vo|chong|ho hang)\b")
_NORMAL = re.compile(r"\b(?:binh thuong|bt|trong gioi han|am tinh)\b")
_STOP = re.compile(r"[;.\n|]")
_COMMA = re.compile(r"[,+&/]|\bv[aà]\b|(?<=\s)-(?=\s)")
# Bỏ dấu thì "chữa" lẫn với "chưa": đổi trước. "1/2 người" không phải hai ý.
_SAME = ((re.compile(r"\bt\s?/\s?d\b", re.I), "theo dõi"), (re.compile(r"\bchữa\b", re.I), "điều trị"), (re.compile(r"\b1\s?/\s?2\b"), "nửa"), (re.compile(r"\(\s*[-–−]\s*\)"), " âm tính "))


def is_history(column: Any) -> bool:
    return " ".join(re.sub(r"\(.*?\)|[:,]", " ", fold_text(column)).split()) in COLUMNS


def _said(plain: str, word: re.Pattern[str], denied: bool) -> str:
    """Một cụm chữ nói gì về một bệnh: có, chưa chắc, hay (chuỗi rỗng) không nhắc tới hoặc nói là không."""
    found = word.search(plain)
    if not found:
        return ""
    no = None if _STILL_YES.search(plain) else _NO.search(plain)
    if no and (no.start() < found.start() or _NO_AFTER.search(plain)):
        return ""
    return DOUBT if denied or no or _MAYBE.search(plain) or _NOT_YET.search(plain) else YES


@lru_cache(maxsize=4_096)
def _phrases(written: str) -> tuple[tuple[str, str, str], ...]:
    """(bệnh, có hay chưa chắc, chữ đã đọc) trong một ô."""
    found: dict[str, tuple[str, str]] = {}
    written = unicodedata.normalize("NFC", written)
    for pattern, plainly in _SAME:
        written = pattern.sub(plainly, written)
    for sentence in _STOP.split(written):
        denied = family = False
        for part in _COMMA.split(sentence):
            plain = fold_text(part)
            if not plain:
                continue
            if re.match(r"(?:co|bi|mac|dang|hien)\b", plain):
                denied = False
            family = "ban than" not in plain and (family or (_FAMILY_PLAIN.search(plain) if part.isascii() else _FAMILY.search(part.casefold())) is not None)
            if not (family or _PREGNANCY.search(plain) or _NORMAL.search(plain)):
                early = _PREDIABETES.search(plain) is not None
                for name, word in {**_WORD, "diabetes": _PREDIABETES if early else _WORD["diabetes"]}.items():
                    state = _said(plain, word, denied) or (DOUBT if name in _HINT and not denied and _said(plain, _HINT[name], denied) else "")
                    name = "prediabetes" if early and name == "diabetes" else name
                    if state and found.get(name, (DOUBT, ""))[0] != YES:
                        found[name] = (state, " ".join(part.split()))
            no = _NO.search(plain)                                       # "Không THA, ĐTĐ": chữ không áp cho cả những bệnh kể tiếp
            denied = denied or no is not None and not _STILL_YES.search(plain) and not _NO_AFTER.search(plain)
    if "diabetes" in found:
        found.pop("prediabetes", None)
    if found.get("heart_attack", ("",))[0] == YES and found.get("coronary_disease", ("",))[0] == DOUBT:
        found.pop("coronary_disease")                                    # "NMCT, đặt stent": nhồi máu cơ tim đã là bệnh mạch vành
    return tuple((name, state, words) for name, (state, words) in found.items())


def read(record: Mapping[Any, Any], columns: list[Any]) -> dict[str, tuple[str, str, str]]:
    """Bệnh -> (có hay không chắc, chữ trong ô, tên cột). Nhiều cột cùng nói về một bệnh thì lời chắc chắn được giữ."""
    told: dict[str, tuple[str, str, str]] = {}
    for column in columns:
        if is_blank(record[column]):
            continue
        for name, state, words in _phrases(str(record[column])):
            if told.get(name, (DOUBT,))[0] != YES:
                told[name] = (state, words, " ".join(str(column).split()))
    return told
