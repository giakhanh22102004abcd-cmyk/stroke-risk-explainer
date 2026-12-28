"""Một trang A4 gửi công ty: cả đợt khám gộp lại, không có tên ai.

Công ty trả tiền cho đợt khám và muốn biết nên làm gì ở nơi làm việc; họ không cần, và không nên, biết ai có bệnh gì. Vì vậy trang này
có ba luật, kiểm ở ``tests/test_company.py``:

1. Danh sách dưới :data:`LEAST_LIST` người thì không lập trang.
2. Nhóm dưới :data:`LEAST_GROUP` người thì không nêu; gần như ai cũng có thì chỉ nói "hơn", không để lộ vài người còn lại.
3. Hai điều trong :data:`PRIVATE` không nêu, và cũng không tính vào con số chung.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Mapping
from typing import Any, NamedTuple

from .. import guidelines, mechanism
from . import service

LEAST_LIST, LEAST_GROUP, MOST = 30, 5, 3
PRIVATE = ("depression", "heavy_drinking")          # dễ làm người ta bị để ý, bị hỏi ở nơi làm việc
LABELS = {"bmi": "Thừa cân, béo phì", "diabetes": "Đường máu cao"}          # ở đây gộp cả thừa cân, cả tiền đái tháo đường


class Source(NamedTuple):
    name: str
    url: str


SOURCES = {
    "cdc": Source("CDC Hoa Kỳ, bảng tự chấm sức khoẻ nơi làm việc, 2019", "https://stacks.cdc.gov/view/cdc/80300"),
    "wang": Source("Wang và cộng sự, JAMA Cardiology 2020;5:567-575", "https://doi.org/10.1001/jamacardio.2019.6161"),
    "luat": Source("Luật Phòng, chống tác hại của thuốc lá, Điều 11", "https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/02/11-vbhn-vpqh.pdf"),
}


class Deed(NamedTuple):
    """Một việc công ty làm được, và nơi nói việc đó đáng làm."""

    text: str
    source: str


_MEALS = Deed("Căng tin có món ít dầu mỡ, ít ngọt, nhiều rau.", "cdc")
_VISIT = Deed("Người bệnh tim, từng đột quỵ được nghỉ để tái khám.", "cdc")
DEEDS = {
    "hypertension": Deed("Đặt máy đo huyết áp ở phòng y tế, dán cách tự đo.", "cdc"),
    "high_cholesterol": _MEALS, "diabetes": _MEALS, "bmi": _MEALS,
    "kidney_disease": Deed("Căng tin nấu bớt mặn.", "wang"),
    "smoking": Deed("Trong nhà không ai hút thuốc, đúng như luật.", "luat"),
    "physical_activity": Deed("Giữa ca, nghỉ vài phút để vận động.", "wang"),
    "heart_attack": _VISIT, "coronary_disease": _VISIT, guidelines.PRIOR: _VISIT, guidelines.AFIB: _VISIT,
}
# Danh sách nào cũng nên làm, dù bệnh nào hay gặp nhất.
ALWAYS = (Deed("Người được mời đi khám trong giờ làm.", "cdc"),
          Deed("Dán áp phích “Gọi 115 ngay” ở căng tin.", "cdc"))

# Có nơi làm rồi: 60 nơi làm việc ở Trung Quốc, bốc thăm. Số người tăng huyết áp giữ được dưới 140/90, trên 100 người.
PROOF = {"start": 20, "with": 66, "without": 44, "years": 2, "places": 60, "source": "wang",
         "exact": "66,2% so với 44,0% sau 24 tháng (lúc đầu 19,5% và 20,1%); OR 1,77 (KTC 95%: 1,58-2,00); 60 nơi làm việc, 4.166 người. "
                  "Chương trình gồm khám hằng tháng, căng tin bớt mặn, nghỉ giữa giờ vận động, cấm hút thuốc; nghiên cứu không tách được phần nào có tác dụng nhất"}


def _keys(profile: Mapping[str, Any]) -> set[str]:
    """Các điều cần chữa hoặc cần đổi của một người, theo tên câu chuyện 3D, bỏ hai điều riêng tư."""
    found = {mechanism.STORY_OF.get(name) or name for name, _, _ in guidelines.personal_action_items(profile)}
    return found - set(PRIVATE)


def told(n: int, total: int) -> dict[str, Any] | None:
    """Số người trên 100, đã che nhóm quá nhỏ. ``over``: gần như ai cũng có, nên chỉ nói "hơn"."""
    if n < LEAST_GROUP:
        return None
    if total - n < LEAST_GROUP:
        return {"share": int(100 * (total - LEAST_GROUP) / total), "over": True}
    share = round(100 * n / total)
    return {"share": share, "over": False} if share else None


def page(profiles: Iterable[Mapping[str, Any]], counts: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
    """Mọi con số và câu chữ của trang; ``None`` nếu danh sách quá ngắn. ``profiles``: hồ sơ kèm hai ô mô hình không dùng."""
    people = [_keys(profile) for profile in profiles]
    total = len(people)
    if total < LEAST_LIST:
        return None
    order = list(mechanism.STORIES)
    size = {key: sum(key in own for own in people) for key in order}
    found = []
    for key in sorted(size, key=lambda key: (-size[key], order.index(key))):
        share = told(size[key], total)
        if share and len(found) < MOST:
            story = mechanism.STORIES[key]
            found.append({"key": key, "name": LABELS.get(key, story.name), "say": story.beats[0].say, **share})
    deeds = list(dict.fromkeys([DEEDS[item["key"]] for item in found if item["key"] in DEEDS] + list(ALWAYS)))
    proof = PROOF if told(size["hypertension"], total) else None          # kết quả ấy đo trên người tăng huyết áp: danh sách không có ai thì không kể
    used = dict.fromkeys([*(deed.source for deed in deeds), *([PROOF["source"]] if proof else [])])
    return {
        "total": total, "any": told(sum(bool(own) for own in people), total), "found": found, "deeds": deeds, "proof": proof,
        "sources": [SOURCES[key] for key in used],
        "steps": [(label, counts[key]) for label, key in (("người được mời khám", "planned"), ("đã liên hệ", "contacted"), ("đã khám", "examined")) if counts and counts[key]],
    }


def campaign_page(conn: sqlite3.Connection, campaign_id: int) -> dict[str, Any] | None:
    from . import analysis

    counts = service.stats(conn, campaign_id)
    people = analysis._load(conn, campaign_id)
    return page((person["profile"] for person in people), {**counts, "planned": sum(person["in_plan"] for person in people)})
