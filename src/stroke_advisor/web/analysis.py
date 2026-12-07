"""Phân tích một đợt khám cho doanh nghiệp: vấn đề phổ biến, phân theo nhóm, tiến độ, bằng chứng.

Mọi con số ở đây đếm trực tiếp từ danh sách đã chấm của chính đợt khám, hoặc lấy từ kết quả thử lại đã
ghi kèm phần mềm. Không ước lượng, không ngoại suy sang số ca của doanh nghiệp.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Callable

from .. import batch, guidelines
from ..formatting import pct, vi_number
from ..prediction_engine import BAND_HIGH, BAND_LABELS, BAND_LOW, BAND_MODERATE, PredictionEngine
from ..report import PLAIN_NOTES
from ..schema import fold_text, format_value
from ..ui import content
from . import service

AGE_GROUPS = (("Dưới 40 tuổi", 0, 40), ("40 đến 49 tuổi", 40, 50), ("50 đến 59 tuổi", 50, 60), ("Từ 60 tuổi", 60, 200))
# Cột đơn vị trong tệp của doanh nghiệp (nếu có) để phân theo phòng ban.
_UNIT_COLUMNS = ("phong ban", "bo phan", "don vi", "phong", "xuong", "chi nhanh", "khoi", "to", "department")
MAX_UNITS = 12

# Bằng chứng từ nghiên cứu đã công bố. Con số chép đúng phần tóm tắt của bài báo gốc (đã đối chiếu 07/12/2026).
PUBLISHED_EVIDENCE = (
    {
        "claim": "Mười yếu tố thay đổi được, trong đó có tăng huyết áp, hút thuốc, đái tháo đường, bệnh tim và béo bụng, "
                 "gắn với khoảng 90% nguy cơ đột quỵ trong dân số (90,7%). Riêng tăng huyết áp gắn với khoảng 48%.",
        "meaning": "Phần lớn nguy cơ nằm ở những yếu tố can thiệp được, nên bảng vấn đề ở trên là nơi doanh nghiệp bắt đầu.",
        "caveat": "Nghiên cứu so sánh người bị và không bị đột quỵ ở 32 nước (26.919 người); con số nói về cả dân số, "
                  "không phải về từng người.",
        "source": "O'Donnell và cộng sự, nghiên cứu INTERSTROKE. Lancet 2016;388:761-775",
        "url": "https://doi.org/10.1016/S0140-6736(16)30506-2",
    },
    {
        "claim": "Theo một phân tích gộp, hạ huyết áp tâm thu mỗi 10 mmHg giảm khoảng 27% nguy cơ đột quỵ "
                 "(nguy cơ còn 0,73 lần; khoảng tin cậy 95% từ 0,68 đến 0,77).",
        "meaning": "Vì vậy việc đầu tiên với người tăng huyết áp trong danh sách là theo dõi và điều trị đều theo chỉ định của bác sĩ.",
        "caveat": "Kết quả gộp từ các thử nghiệm điều trị; có bài phản biện cho rằng cách tính này làm mức giảm trông lớn hơn "
                  "thực tế. Mức hạ huyết áp và cách điều trị ở từng người do bác sĩ quyết định.",
        "source": "Ettehad và cộng sự, phân tích gộp. Lancet 2016;387:957-967",
        "url": "https://doi.org/10.1016/S0140-6736(15)01225-8",
    },
)
SMALL_GROUP = 10
MIN_SHARED_CODES = 0.5   # cùng cơ sở khi số mã chung đạt ít nhất nửa đợt LỚN hơn (một phòng ban khám riêng không tính)
SMALL_COMPARISON = 30   # dưới mức này, chênh lệch giữa hai đợt chủ yếu là ngẫu nhiên


def _has(value: Any) -> bool:
    return value is not None and value == value


# (khoá, tên vấn đề, đặc trưng lấy khuyến cáo, điều kiện trên hồ sơ)
ISSUES: tuple[tuple[str, str, str, Callable[[dict[str, Any]], bool]], ...] = (
    ("hypertension", "Tăng huyết áp", "hypertension", lambda p: p.get("hypertension") == 1),
    ("heart_disease", "Bệnh tim", "heart_disease", lambda p: p.get("heart_disease") == 1),
    ("smoking", "Đang hút thuốc", "smoking_status", lambda p: p.get("smoking_status") == "smokes"),
    ("glucose_high", "Đường huyết từ 126 mg/dL trở lên", "avg_glucose_level",
     lambda p: _has(p.get("avg_glucose_level")) and p["avg_glucose_level"] >= 126),
    ("glucose_mid", "Đường huyết 100 đến dưới 126 mg/dL", "avg_glucose_level",
     lambda p: _has(p.get("avg_glucose_level")) and 100 <= p["avg_glucose_level"] < 126),
    ("bmi_obese", "Béo phì (BMI từ 30)", "bmi", lambda p: _has(p.get("bmi")) and p["bmi"] >= 30),
    ("bmi_over", "Thừa cân (BMI 25 đến dưới 30)", "bmi", lambda p: _has(p.get("bmi")) and 25 <= p["bmi"] < 30),
)


def _share(part: int, whole: int) -> float:
    return part / whole if whole else 0.0


def _load(conn: sqlite3.Connection, campaign_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT profile, extra, band, flagged, status, outcome, sbp, dbp FROM people WHERE campaign_id = ? AND ok = 1", (campaign_id,)
    ).fetchall()
    people = []
    for row in rows:
        profile = json.loads(row["profile"])
        people.append({
            "profile": profile, "extra": json.loads(row["extra"]), "band": row["band"],
            "flagged": bool(row["flagged"]), "status": row["status"], "outcome": row["outcome"],
            "bp_known": row["sbp"] is not None or row["dbp"] is not None,
            "bp_high": batch.bp_is_high(row["sbp"], row["dbp"]),
            "actions": len(guidelines.action_items(service.profile_for_model(profile))),
        })
    return people


def _issues(people: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items = []
    for key, label, feature, test in ISSUES:
        hit = [person for person in people if test(person["profile"])]
        if not hit:
            continue
        guide = guidelines.GUIDELINES[feature]
        flagged = sum(person["flagged"] for person in hit)
        items.append({
            "key": key, "label": label, "n": len(hit), "share": _share(len(hit), len(people)),
            "flagged": flagged, "not_flagged": len(hit) - flagged, "advice": guide.advice,
            "source": guide.source.split(";")[0].strip(), "url": guide.url,
        })
    return sorted(items, key=lambda item: -item["n"])


def _group_rows(people: list[dict[str, Any]], labelled: list[tuple[str, list[dict[str, Any]]]]) -> list[dict[str, Any]]:
    rows = []
    for label, members in labelled:
        if not members:
            continue
        flagged = sum(person["flagged"] for person in members)
        rows.append({
            "label": label, "n": len(members), "flagged": flagged,
            "high": sum(person["band"] == BAND_HIGH for person in members),
            "share": _share(flagged, len(members)),
            "with_actions": sum(person["actions"] > 0 for person in members),
            "small": len(members) < SMALL_GROUP,
        })
    return rows


def _unit_column(people: list[dict[str, Any]]) -> str | None:
    columns = list(people[0]["extra"]) if people else []
    for wanted in _UNIT_COLUMNS:
        for column in columns:
            if fold_text(column) == wanted:
                return column
    return None


def _by_unit(people: list[dict[str, Any]]) -> dict[str, Any] | None:
    column = _unit_column(people)
    if column is None:
        return None
    groups: dict[str, list[dict[str, Any]]] = {}
    for person in people:
        groups.setdefault(person["extra"].get(column) or "Không ghi", []).append(person)
    if len(groups) < 2:
        return None
    ordered = sorted(groups.items(), key=lambda item: (-len(item[1]), item[0]))
    shown, rest = ordered[:MAX_UNITS], ordered[MAX_UNITS:]
    if rest:
        shown.append((f"{len(rest)} đơn vị còn lại", [person for _, members in rest for person in members]))
    return {"column": column, "rows": _group_rows(people, shown)}


def _blood_pressure(people: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Số đo huyết áp trong tệp (nếu có): bao nhiêu người từ 140/90, bao nhiêu người chưa được ghi tăng huyết áp."""
    known = [person for person in people if person["bp_known"]]
    if not known:
        return None
    high = [person for person in known if person["bp_high"]]
    return {
        "known": len(known), "high": len(high), "share": _share(len(high), len(known)),
        "unrecorded": sum(person["profile"].get("hypertension") == 0 for person in high),
        "recorded_ok": sum(person["profile"].get("hypertension") == 1 and not person["bp_high"] for person in known),
        "source": "nghiên cứu INTERSTROKE (Lancet 2016)", "url": PUBLISHED_EVIDENCE[0]["url"],
    }


def _outcomes(people: list[dict[str, Any]]) -> dict[str, Any]:
    """Kết quả khám chuyên sâu đã ghi, theo nhóm phần mềm xếp: công ty tự đối chiếu trên người của mình."""
    rows = []
    for key in (BAND_HIGH, BAND_MODERATE, BAND_LOW):
        members = [person for person in people if person["band"] == key]
        known = [person for person in members if person["outcome"] in service.OUTCOME_LABELS]
        found = sum(person["outcome"] != service.OUTCOME_NORMAL for person in known)
        rows.append({
            "key": key, "label": BAND_LABELS[key], "n": len(members),
            "examined": sum(person["status"] == service.STATUS_EXAMINED for person in members),
            "known": len(known), "found": found, "share": _share(found, len(known)),
            "disease": sum(person["outcome"] == service.OUTCOME_DISEASE for person in known),
            "small": 0 < len(known) < SMALL_GROUP,
        })
    return {"rows": rows, "known": sum(row["known"] for row in rows), "examined": sum(row["examined"] for row in rows)}


def _evidence(engine: PredictionEngine) -> dict[str, Any]:
    """Kết quả thử lại đã ghi kèm phần mềm, viết bằng lời thường. Rỗng nếu phần mềm chưa ghi số liệu."""
    meta = engine.metadata
    bands = []
    by_band = {band["band"]: band for band in meta.get("bands", [])}
    for key in (BAND_HIGH, BAND_MODERATE, BAND_LOW):
        band = by_band.get(key)
        if band and band["n"]:
            bands.append({"key": key, "label": BAND_LABELS[key], "n": int(band["n"]), "strokes": int(band["strokes"]),
                          "per_100": round(band["strokes"] / band["n"] * 100), "rate": band["strokes"] / band["n"]})
    ages = []
    by_age = meta.get("test_by_age") or {}
    names = {"under": f"Dưới {by_age.get('cut')} tuổi", "over": f"Từ {by_age.get('cut')} tuổi"}
    for group in by_age.get("groups", []):
        ages.append({"label": names.get(group["group"], group["group"]), "n": int(group["n"]),
                     "strokes": int(group["strokes"]), "caught": int(group["caught"]),
                     "flagged_share": group["flagged_share"]})
    effect = content.plain_effect(meta)
    return {"bands": bands, "ages": ages, "effect": effect.get("detail", ""), "published": PUBLISHED_EVIDENCE,
            "n_test": vi_number(int(meta["n_test"]), 0) if meta.get("n_test") else "",
            "time_frame": PLAIN_NOTES[0]}


def _previous(conn: sqlite3.Connection, campaign_id: int, current: dict[str, Any]) -> dict[str, Any] | None:
    """So với đợt khám liền trước (nếu có): tỷ lệ từng nhóm và từng vấn đề."""
    codes = {r[0] for r in conn.execute("SELECT code FROM people WHERE campaign_id = ? AND code != ''", (campaign_id,))}
    row = None
    for candidate in conn.execute(
            "SELECT id, name, exam_date FROM campaigns WHERE id < ? AND n_scored > 0 ORDER BY id DESC", (campaign_id,)):
        if not codes:
            row = candidate        # tệp không có cột mã: chỉ còn cách lấy đợt liền trước
            break
        other = {r[0] for r in conn.execute("SELECT code FROM people WHERE campaign_id = ? AND code != ''", (candidate["id"],))}
        if len(codes & other) >= MIN_SHARED_CODES * max(len(codes), len(other)):
            row = candidate        # đợt gần nhất có phần lớn mã nhân viên trùng: cùng một cơ sở
            break
    if row is None:
        return None
    people = _load(conn, row["id"])
    if not people:
        return None
    before_issues = {item["key"]: item for item in _issues(people)}
    lines = []
    for key in (BAND_HIGH, BAND_MODERATE):
        before = _share(sum(person["band"] == key for person in people), len(people))
        lines.append({"label": f"Nhóm {BAND_LABELS[key]}", "before": before, "now": current["band_share"][key]})
    before_flagged = _share(sum(person["flagged"] for person in people), len(people))
    lines.insert(0, {"label": "Vượt ngưỡng sàng lọc", "before": before_flagged,
                     "now": _share(current["flagged"], current["scored"])})
    labels = {key: label for key, label, _, _ in ISSUES}
    now_issues = {item["key"]: item for item in current["issues"]}
    for key in labels:
        if key in before_issues or key in now_issues:
            lines.append({"label": labels[key], "before": before_issues.get(key, {}).get("share", 0.0),
                          "now": now_issues.get(key, {}).get("share", 0.0)})
    for line in lines:
        line["change"] = round((line["now"] - line["before"]) * 100, 1)
    return {"id": row["id"], "name": row["name"], "exam_date": row["exam_date"], "scored": len(people), "lines": lines,
            "small": min(len(people), current["scored"]) < SMALL_COMPARISON}


def _next_steps(data: dict[str, Any]) -> list[str]:
    steps = []
    waiting = data["flagged"] - data["contacted"]
    if data["flagged"]:
        steps.append(
            f"Mời khám chuyên sâu {data['flagged']} người vượt ngưỡng sàng lọc, nhóm Cao ({data['bands'][BAND_HIGH]} người) "
            f"trước. " + (f"Còn {waiting} người chưa được liên hệ." if waiting else "Tất cả đã được liên hệ."))
    if data["advise"]:
        steps.append(
            f"Tư vấn {data['advise']} người không vượt ngưỡng nhưng có từ 2 yếu tố cần xử lý theo khuyến cáo "
            f"(huyết áp, đường huyết, cân nặng, thuốc lá).")
    if data["bp"] and data["bp"]["unrecorded"]:
        steps.append(f"Đo lại huyết áp cho {data['bp']['unrecorded']} người có số đo từ 140/90 mmHg nhưng tệp ghi không "
                     f"tăng huyết áp; nếu vẫn cao, mời đi khám để được chẩn đoán.")
    if data["issues"]:
        top = data["issues"][0]
        steps.append(f"Vấn đề gặp nhiều nhất là {top['label'][0].lower()}{top['label'][1:]}: {top['n']} người "
                     f"({pct(top['share'], 0)}). {top['advice']}")
    if data["errors"]:
        steps.append(f"Bổ sung thông tin cho {data['errors']} dòng chưa chấm được rồi chấm lại để không sót người.")
    return steps


def campaign_analysis(conn: sqlite3.Connection, campaign_id: int, engine: PredictionEngine) -> dict[str, Any]:
    counts = service.stats(conn, campaign_id)
    people = _load(conn, campaign_id)
    scored = len(people)
    flagged = [person for person in people if person["flagged"]]
    data: dict[str, Any] = {
        "scored": scored, "total": counts["total"], "errors": counts["total"] - counts["scored"],
        "flagged": len(flagged), "contacted": counts["contacted"], "examined": counts["examined"],
        "bands": {key: counts[key] for key in BAND_LABELS},
        "band_share": {key: _share(counts[key], scored) for key in BAND_LABELS},
        "issues": _issues(people),
        "with_actions": sum(person["actions"] > 0 for person in people),
        "two_plus": sum(person["actions"] >= 2 for person in people),
        "advise": sum(person["actions"] >= 2 and not person["flagged"] for person in people),
        "by_age": _group_rows(people, [
            (label, [person for person in people if low <= person["profile"]["age"] < high])
            for label, low, high in AGE_GROUPS]),
        "by_gender": _group_rows(people, [
            (format_value("gender", value), [person for person in people if person["profile"]["gender"] == value])
            for value in sorted({person["profile"]["gender"] for person in people})]),
        "by_unit": _by_unit(people),
        "follow": [
            {"key": key, "label": label, "n": sum(person["status"] == key for person in flagged),
             "share": _share(sum(person["status"] == key for person in flagged), len(flagged))}
            for key, label in service.STATUS_LABELS.items()],
        "evidence": _evidence(engine),
        "outcomes": _outcomes(people),
        "bp": _blood_pressure(people),
    }
    data["previous"] = _previous(conn, campaign_id, data) if scored else None
    data["steps"] = _next_steps(data) if scored else []
    return data


def sheet_rows(data: dict[str, Any]) -> list[tuple[str, str, Any, str, str]]:
    """Trang tính "Phân tích" của tệp Excel: (Phần, Mục, Số người, Tỷ lệ, Ghi chú)."""
    rows: list[tuple[str, str, Any, str, str]] = []
    scored = data["scored"]
    rows.append(("Tổng quan", "Người đã chấm", scored, "", ""))
    rows.append(("Tổng quan", "Vượt ngưỡng sàng lọc", data["flagged"], pct(_share(data["flagged"], scored), 0), ""))
    for key in (BAND_HIGH, BAND_MODERATE, BAND_LOW):
        rows.append(("Tổng quan", f"Nhóm {BAND_LABELS[key]}", data["bands"][key], pct(data["band_share"][key], 0), ""))
    rows.append(("Tổng quan", "Có ít nhất một yếu tố cần xử lý", data["with_actions"],
                 pct(_share(data["with_actions"], scored), 0), ""))
    rows.append(("Tổng quan", "Không vượt ngưỡng nhưng có từ 2 yếu tố cần xử lý", data["advise"],
                 pct(_share(data["advise"], scored), 0), "Nên tư vấn dù không nằm trong danh sách mời khám"))
    for step in data["steps"]:
        rows.append(("Việc nên làm tiếp", step, "", "", ""))
    for item in data["issues"]:
        rows.append(("Vấn đề cần xử lý", item["label"], item["n"], pct(item["share"], 0),
                     f"{item['advice']} Nguồn: {item['source']} ({item['url']})"))
    for title, block in (("Theo nhóm tuổi", data["by_age"]), ("Theo giới tính", data["by_gender"]),
                         (f"Theo {data['by_unit']['column']}" if data["by_unit"] else "", (data["by_unit"] or {}).get("rows", []))):
        for row in block:
            rows.append((title, row["label"], row["n"], pct(row["share"], 0),
                         f"{row['flagged']} người vượt ngưỡng, trong đó {row['high']} người nhóm Cao"
                         + ("; nhóm dưới 10 người, tỷ lệ dễ dao động" if row["small"] else "")))
    for item in data["follow"]:
        rows.append(("Tiến độ mời khám (người vượt ngưỡng)", item["label"], item["n"], pct(item["share"], 0), ""))
    if data["bp"]:
        rows.append(("Huyết áp đo được", "Có số đo trong tệp", data["bp"]["known"], "", ""))
        rows.append(("Huyết áp đo được", "Số đo từ 140/90 mmHg", data["bp"]["high"], pct(data["bp"]["share"], 0), ""))
        rows.append(("Huyết áp đo được", "Số đo từ 140/90 nhưng tệp ghi không tăng huyết áp", data["bp"]["unrecorded"], "",
                     "Đo lại vào một ngày khác; nếu vẫn cao, đi khám để được chẩn đoán"))
    for row in data["outcomes"]["rows"]:
        if row["known"]:
            rows.append(("Kết quả khám chuyên sâu của công ty", f"Nhóm {row['label']}", row["known"], pct(row["share"], 0),
                         f"{row['found']} người có vấn đề cần điều trị hoặc theo dõi, trong đó {row['disease']} người "
                         f"phát hiện bệnh tim mạch hoặc mạch máu não" + ("; dưới 10 người có kết quả" if row["small"] else "")))
    for band in data["evidence"]["bands"]:
        rows.append(("Bằng chứng khi thử lại", f"Nhóm {band['label']}", band["n"], pct(band["rate"], 0),
                     f"{band['strokes']} người thật sự bị đột quỵ, khoảng {band['per_100']} trên 100 người"))
    for group in data["evidence"]["ages"]:
        rows.append(("Bằng chứng khi thử lại", group["label"], group["n"], "",
                     f"Có {group['strokes']} ca đột quỵ, phần mềm tìm ra {group['caught']} ca"))
    for item in data["evidence"]["published"]:
        rows.append(("Bằng chứng từ nghiên cứu đã công bố", item["claim"], "", "",
                     f"{item['caveat']} Nguồn: {item['source']} ({item['url']})"))
    if data["previous"]:
        for line in data["previous"]["lines"]:
            rows.append((f"So với đợt trước ({data['previous']['name']})", line["label"], "", pct(line["now"], 0),
                         f"Đợt trước {pct(line['before'], 0)}"))
    return rows
