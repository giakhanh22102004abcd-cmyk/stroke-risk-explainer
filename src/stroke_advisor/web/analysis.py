"""Phân tích một đợt khám cho doanh nghiệp: vấn đề phổ biến, phân theo nhóm, tiến độ, bằng chứng.

Mọi con số ở đây đếm trực tiếp từ danh sách đã chấm của chính đợt khám, hoặc lấy từ kết quả kiểm định đã ghi kèm
mô hình (``engine.metadata``). Không ước lượng, không ngoại suy sang số ca của doanh nghiệp, không viết cứng số nào.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from typing import Any, Callable

from .. import batch, config, content, guidelines, local_check
from ..formatting import pct, so, vi_number
from ..prediction_engine import (
    BAND_HIGH,
    BAND_LABELS,
    BAND_LOW,
    BAND_MODERATE,
    POPULATION_ALL,
    POPULATION_EMPLOYED,
    POPULATION_LABELS,
    PredictionEngine,
)
from ..report import PLAIN_NOTES
from ..schema import ENVIRONMENT_FEATURES, FEATURES, fold_text, format_value
from . import access, service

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


def _is(name: str, expected: Any) -> Callable[[dict[str, Any]], bool]:
    return lambda profile: profile.get(name) == expected


def _at_least(name: str, low: float, below: float = float("inf")) -> Callable[[dict[str, Any]], bool]:
    return lambda profile: _has(profile.get(name)) and low <= profile[name] < below


# (khoá, tên vấn đề, đặc trưng lấy khuyến cáo, điều kiện trên hồ sơ). Cùng mốc với ``guidelines.action_items``.
ISSUES: tuple[tuple[str, str, str, Callable[[dict[str, Any]], bool]], ...] = (
    (guidelines.PRIOR, guidelines.PRIOR_LABEL, guidelines.PRIOR, _is(guidelines.PRIOR, 1)),
    (guidelines.AFIB, guidelines.AFIB_LABEL, guidelines.AFIB, _is(guidelines.AFIB, 1)),
    ("hypertension", "Tăng huyết áp", "hypertension", _is("hypertension", 1)),
    ("heart_attack", "Từng nhồi máu cơ tim", "heart_attack", _is("heart_attack", 1)),
    ("coronary_disease", "Bệnh mạch vành", "coronary_disease", _is("coronary_disease", 1)),
    ("diabetes", "Đái tháo đường", "diabetes", _is("diabetes", "yes")),
    ("prediabetes", "Tiền đái tháo đường", "diabetes", _is("diabetes", "prediabetes")),
    ("high_cholesterol", "Mỡ máu cao", "high_cholesterol", _is("high_cholesterol", "yes")),
    ("kidney_disease", "Bệnh thận mạn", "kidney_disease", _is("kidney_disease", 1)),
    ("copd", "Bệnh phổi tắc nghẽn mạn tính", "copd", _is("copd", 1)),
    ("depression", "Rối loạn trầm cảm", "depression", _is("depression", 1)),
    ("smoking", "Đang hút thuốc", "smoking_status", _is("smoking_status", "smokes")),
    ("heavy_drinking", "Uống rượu bia nhiều", "heavy_drinking", _is("heavy_drinking", "yes")),
    ("inactive", "Ít vận động", "physical_activity", _is("physical_activity", "no")),
    ("bmi_obese", "Béo phì (BMI từ 30)", "bmi", _at_least("bmi", 30)),
    ("bmi_over", "Thừa cân (BMI 25 đến dưới 30)", "bmi", _at_least("bmi", 25, 30)),
    ("pm25", f"Bụi mịn PM2.5 từ {guidelines.PM25_EPA:g} µg/m³ (vượt chuẩn năm)", "pm25",
     _at_least("pm25", guidelines.PM25_EPA)),
)


def _share(part: int, whole: int) -> float:
    return part / whole if whole else 0.0


def _load(conn: sqlite3.Connection, campaign_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT profile, extra, band, flagged, in_plan, status, outcome, sbp, dbp, prior_stroke, atrial_fibrillation, first_step, done_steps FROM people"
        " WHERE campaign_id = ? AND ok = 1", (campaign_id,)
    ).fetchall()
    people = []
    for row in rows:
        profile = {**json.loads(row["profile"]), **service.beyond(row)}
        people.append({
            "profile": profile, "extra": json.loads(row["extra"]), "band": row["band"],
            "flagged": bool(row["flagged"]), "in_plan": bool(row["in_plan"]), "status": row["status"],
            "outcome": row["outcome"], "done": row["done_steps"] != "{}", "chose": bool(row["first_step"]) or row["done_steps"] != "{}",
            "bp_known": row["sbp"] is not None or row["dbp"] is not None,
            "bp_high": batch.bp_is_high(row["sbp"], row["dbp"]),
            "actions": len(guidelines.personal_action_items(service.health(profile, row))),
        })
    return people


def _issues(people: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items = []
    for key, label, feature, test in ISSUES:
        hit = [person for person in people if test(person["profile"])]
        if not hit:
            continue
        guide = {guidelines.PRIOR: guidelines.PRIOR_GUIDE, guidelines.AFIB: guidelines.AFIB_GUIDE}.get(feature) or guidelines.GUIDELINES[feature]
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


def _environment(people: list[dict[str, Any]], campaign: Any, notices: list[str]) -> dict[str, Any]:
    """Môi trường sống trong đợt khám: số đã khai cho cả đợt, và với từng số đo có bao nhiêu người có giá trị,
    bỏ trống (mô hình tự điền mức ở giữa của dữ liệu đã học) hay nằm ngoài khoảng mô hình đã học."""
    rows = []
    for name in ENVIRONMENT_FEATURES:
        feature = FEATURES[name]
        values = [person["profile"].get(name) for person in people]
        known = [value for value in values if _has(value)]
        rows.append({
            "name": name, "label": feature.label, "unit": feature.unit, "known": len(known),
            "blank": len(values) - len(known),
            "outside": sum(not feature.train_min <= value <= feature.train_max for value in known),
            "range_text": f"{vi_number(feature.train_min, feature.decimals)}–{vi_number(feature.train_max, feature.decimals)} "
                          f"{feature.unit}",
            "context": name in guidelines.PROXY_FEATURES,
        })
    return {
        "declared": service.environment_items(service.stored_environment(campaign)) if campaign is not None else [],
        "rows": rows,
        "any_known": any(row["known"] for row in rows),
        "any_outside": any(row["outside"] for row in rows),
        "notices": notices,
        "pm25_who_text": f"{guidelines.PM25_WHO:g} µg/m³", "pm25_epa_text": f"{guidelines.PM25_EPA:g} µg/m³",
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


# --- Bằng chứng: mọi con số lấy từ metadata của mô hình đang chạy ---------------------------------
_FAMILY_LABELS = {"tree": "Cây tăng cường", "linear": "Tuyến tính", "ensemble": "Mô hình ghép", "deep": "Học sâu"}
_METRICS = (
    ("auc_pr", "AUC-PR", "Khả năng dồn người từng đột quỵ lên đầu danh sách; càng cao càng tốt. Chọn ngẫu nhiên thì "
                         "bằng tỉ lệ người từng đột quỵ trong dữ liệu."),
    ("roc_auc", "AUC-ROC", "Xác suất một người từng đột quỵ được xếp trên một người chưa từng; 0,5 là ngẫu nhiên, 1 là hoàn hảo."),
    ("brier", "Brier", "Sai số bình phương trung bình của xác suất ước tính; càng thấp càng tốt."),
)


def _count(value: Any) -> str:
    return vi_number(int(value), 0) if value is not None else ""


def _interval(low: float, high: float, digits: int = 3) -> str:
    return f"{vi_number(low, digits)}–{vi_number(high, digits)}"


def _threshold_row(label: str, at: dict[str, Any] | None) -> dict[str, Any] | None:
    """Một ngưỡng quyết định trên một tập dữ liệu: mời bao nhiêu người, tìm ra bao nhiêu ca, cái giá phải trả."""
    if not at:
        return None
    strokes, flagged = at["tp"] + at["fn"], at["tp"] + at["fp"]
    return {
        "label": label, "threshold_text": pct(at["threshold"]),
        "n_text": _count(strokes + at["fp"] + at["tn"]), "flagged_text": _count(flagged),
        "flagged_share_text": pct(at["flagged_share"], 0),
        "strokes_text": _count(strokes), "caught_text": _count(at["tp"]), "missed_text": _count(at["fn"]),
        "recall_text": pct(at["recall"], 0),
        "recall_ci_text": content.ci_text(content.wilson_interval(at["tp"], strokes)),
        "precision_text": pct(at["precision"], 1),
        "per_stroke_text": vi_number(flagged / at["tp"], 0) if at["tp"] else "",
        "specificity_text": pct(at["specificity"], 0) if "specificity" in at else "",
    }


def _calibration_row(label: str, block: dict[str, Any] | None) -> dict[str, Any] | None:
    if not block:
        return None
    return {
        "label": label, "predicted_text": pct(block["mean_predicted"], 2), "observed_text": pct(block["observed_rate"], 2),
        "ratio_text": vi_number(block["observed_expected"], 2), "slope_text": vi_number(block["slope"], 2),
        "intercept_text": vi_number(block["intercept"], 2), "ece_text": pct(block["ece"], 2),
    }


def _data_facts(meta: dict[str, Any]) -> list[tuple[str, str]]:
    """(mục, nội dung) về dữ liệu mô hình đã học và dữ liệu dùng để kiểm định; mục nào metadata không ghi thì bỏ."""
    facts: list[tuple[str, str]] = []
    if meta.get("data_source"):
        facts.append(("Nguồn dữ liệu", str(meta["data_source"])))
    if meta.get("dev_years") and meta.get("n_train"):
        years = ", ".join(str(year) for year in meta["dev_years"])
        text = f"{_count(meta['n_train'])} hồ sơ các năm {years}"
        if meta.get("train_strokes") is not None:
            text += f", trong đó {_count(meta['train_strokes'])} người từng được chẩn đoán đột quỵ"
        if meta.get("n_areas_train"):
            text += f"; thuộc {_count(meta['n_areas_train'])} vùng đô thị"
        facts.append(("Dữ liệu để học", text))
    elif meta.get("n_train"):
        facts.append(("Dữ liệu để học", f"{_count(meta['n_train'])} hồ sơ"))
    if meta.get("n_test"):
        text = f"{_count(meta['n_test'])} hồ sơ"
        if meta.get("test_year"):
            text += f" năm {meta['test_year']} (mô hình chưa từng thấy khi học)"
        if meta.get("test_strokes") is not None:
            text += f", trong đó {_count(meta['test_strokes'])} người từng được chẩn đoán đột quỵ"
        if meta.get("n_areas_test"):
            text += f"; thuộc {_count(meta['n_areas_test'])} vùng đô thị"
        facts.append(("Dữ liệu để kiểm định ngoài", text))
    if meta.get("model_label"):
        facts.append(("Mô hình đang dùng", f"{meta['model_label']}, lập ngày {meta.get('trained_on', 'không ghi')}"))
    return facts


def _external(meta: dict[str, Any]) -> list[dict[str, Any]]:
    """Kiểm định ngoài theo thời gian: chỉ số trên năm kiểm định, kèm khoảng tin cậy 95%."""
    test = meta.get("test") or {}
    rows = []
    for key, label, meaning in _METRICS:
        block = test.get(key)
        if block:
            rows.append({"key": key, "label": label, "meaning": meaning, "estimate_text": vi_number(block["estimate"], 3),
                         "ci_text": _interval(block["ci_lower"], block["ci_upper"])})
    return rows


def _cross_validation(meta: dict[str, Any]) -> dict[str, Any] | None:
    """Kiểm định chéo theo nhóm vùng đô thị trên dữ liệu phát triển: mỗi lượt thử trên các vùng chưa từng thấy."""
    cv = meta.get("cv")
    if not cv:
        return None
    folds = meta.get("cv_folds") or []
    return {
        "n_folds": len(folds), "n_areas_text": _count(meta.get("n_areas_train")) if meta.get("n_areas_train") else "",
        "rows": [{"key": key, "label": label, "mean_text": vi_number(cv[f"{key}_mean"], 3),
                  "std_text": vi_number(cv[f"{key}_std"], 3)} for key, label, _ in _METRICS if f"{key}_mean" in cv],
        "folds": [{"fold": int(fold["fold"]) + 1, "n_text": _count(fold["n"]), "strokes_text": _count(fold["strokes"]),
                   "auc_pr_text": vi_number(fold["auc_pr"], 3), "roc_auc_text": vi_number(fold["roc_auc"], 3),
                   "brier_text": vi_number(fold["brier"], 3)} for fold in folds],
        "at_screening": _threshold_row("Ngưỡng sàng lọc (kiểm định chéo)", meta.get("cv_at_screening")),
    }


def _comparison(meta: dict[str, Any]) -> list[dict[str, Any]]:
    chosen = meta.get("model_key") or (meta.get("selection") or {}).get("chosen")
    rows = []
    for item in meta.get("comparison") or []:
        rows.append({
            "key": item["key"], "model": item["model"], "family_label": _FAMILY_LABELS.get(item.get("family"), ""),
            "chosen": item["key"] == chosen,
            "cv_auc_pr_text": f"{vi_number(item['cv_auc_pr_mean'], 3)} ± {vi_number(item['cv_auc_pr_std'], 3)}",
            "cv_roc_auc_text": f"{vi_number(item['cv_roc_auc_mean'], 3)} ± {vi_number(item['cv_roc_auc_std'], 3)}",
            "cv_brier_text": f"{vi_number(item['cv_brier_mean'], 3)} ± {vi_number(item['cv_brier_std'], 3)}",
            "test_auc_pr_text": vi_number(item["test_auc_pr"], 3), "test_roc_auc_text": vi_number(item["test_roc_auc"], 3),
            "test_brier_text": vi_number(item["test_brier"], 3),
        })
    return rows


# Luật chọn mô hình được ấn định trước khi xem kết quả (xem ``training.select``).
SELECTION_RULE = (
    "Mô hình đưa vào dùng phải thuộc họ cây, để lời giải thích cho từng hồ sơ tính được chính xác và chạy nhẹ trên "
    "máy chủ thường; trong họ cây, chọn mô hình có AUC-PR kiểm định chéo cao nhất.",
    "Nếu bản có ràng buộc đơn điệu (không thể học ngược y văn) gần như ngang mô hình ở bước trên thì chọn bản ràng buộc.",
    f"Học sâu và mô hình ghép chỉ là đối chứng: nếu hơn mô hình được chọn từ {vi_number(config.SWITCH_MARGIN, 3)} AUC-PR "
    "trở lên với khoảng tin cậy 95% không chứa 0 thì ghi nhận là còn dư địa cho bản sau, không âm thầm đổi mô hình.",
)


def _age_audit(meta: dict[str, Any]) -> dict[str, Any] | None:
    """Phép soi hướng tuổi (thêm 10 tuổi thì con số có giảm, có tụt nhóm không), đã viết thành chữ."""
    audit = meta.get("age_audit") or {}
    if not audit.get("n"):
        return None
    labels = {"low": BAND_LABELS[BAND_LOW], "moderate": BAND_LABELS[BAND_MODERATE], "high": BAND_LABELS[BAND_HIGH]}
    groups = [{"label": labels.get(group["band"], group["band"]), "n_text": _count(group["n"]),
               "fell_text": _count(group["fell"]),
               "fell_share_text": pct(group["fell"] / group["n"], 1) if group["n"] else "",
               "band_down_text": _count(group["band_down"])} for group in audit.get("groups", [])]
    return {
        "step": int(audit["step"]), "cap": int(audit["cap"]), "n_text": _count(audit["n"]),
        "fell": int(audit["fell"]), "fell_text": _count(audit["fell"]), "fell_share_text": pct(audit["fell_share"], 1),
        "band_down_text": _count(audit["band_down"]), "band_down_share_text": pct(audit["band_down_share"], 3),
        "median_drop_text": vi_number(audit["median_drop"] * 100, 2),
        "largest_drop_text": vi_number(audit["largest_drop"] * 100, 1),
        "constrained": "age" in (meta.get("monotone") or []),
        "groups": groups,
    }


def _selection(meta: dict[str, Any]) -> dict[str, Any] | None:
    selection = meta.get("selection")
    if not selection:
        return None
    labels = {item["key"]: item["model"] for item in meta.get("comparison") or []}
    view: dict[str, Any] = {
        "rule": SELECTION_RULE, "chosen_label": labels.get(selection["chosen"], meta.get("model_label", "")),
        "reason": selection.get("reason", ""), "headroom": bool(selection.get("headroom")),
        "challenger_label": selection.get("challenger_label", ""), "challenger_delta_text": "", "challenger_ci_text": "",
    }
    delta = (selection.get("challenger_delta") or {}).get("auc_pr")
    if delta:
        sign = "+" if delta["delta"] > 0 else "−" if delta["delta"] < 0 else ""
        view.update(challenger_delta_text=f"{sign}{vi_number(abs(delta['delta']), 4)}",
                    challenger_ci_text=_interval(delta["ci_lower"], delta["ci_upper"], 4))
    # Bậc thang ràng buộc đơn điệu: mức chặt nhất còn nằm trong dung sai thì được chọn.
    tolerance = selection.get("tolerance")
    view["tolerance_text"] = vi_number(tolerance, 3) if tolerance is not None else ""
    view["ladder"] = [{"label": step["label"], "features": int(step["features"]),
                       "gap_text": vi_number(max(float(step["gap"]), 0.0), 4), "within": bool(step["within"]),
                       "chosen": step["key"] == selection["chosen"]} for step in selection.get("ladder") or []]
    view["amendment"] = selection.get("amendment", "")
    refinement = selection.get("refinement")
    view["refinement"] = {
        "model": refinement["model"], "trials": int(refinement["trials"]),
        "before_text": vi_number(refinement["before"], 4), "after_text": vi_number(refinement["after"], 4),
        "accepted": bool(refinement["accepted"]),
    } if refinement else None
    return view


def _signed(value: float, digits: int = 3) -> str:
    """Số có dấu, viết kiểu Việt Nam: +0,012 / −0,003."""
    sign = "+" if value > 0 else "−" if value < 0 else ""
    return f"{sign}{vi_number(abs(value), digits)}"


def _baselines(meta: dict[str, Any]) -> list[dict[str, Any]]:
    """So với cách xếp đơn giản hơn khi mời cùng một số người, trên dữ liệu kiểm định ngoài."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in meta.get("baselines") or []:
        groups.setdefault(str(row["population"]), []).append(row)
    blocks = []
    for population, rows in groups.items():
        model = next((row for row in rows if row["key"] == "model"), None)
        lines = []
        for row in rows:
            behind = int(model["found"] - row["found"]) if model and row["key"] != "model" else None
            lines.append({"key": row["key"], "label": row["ranking"], "found": int(row["found"]),
                          "found_text": _count(row["found"]), "share": float(row["recall"]),
                          "recall_text": pct(row["recall"], 0), "roc_auc_text": vi_number(row["roc_auc"], 3),
                          "auc_pr_text": vi_number(row["auc_pr"], 3),
                          "behind_text": _count(behind) if behind is not None else ""})
        blocks.append({"population": population, "n_text": _count(rows[0]["n"]),
                       "strokes_text": _count(rows[0]["strokes"]), "invited_text": _count(rows[0]["invited"]),
                       "rows": lines})
    return blocks


_ENVIRONMENT_VERDICTS = {
    "improves": "Thêm số đo môi trường làm thứ tự mời khám chính xác hơn một cách đo được.",
    "worsens": "Thêm số đo môi trường làm thứ tự mời khám kém chính xác hơn một cách đo được.",
    "no_detectable_change": "Thêm số đo môi trường không làm thứ tự mời khám chính xác hơn một cách đo được: "
                            "phần lớn thông tin đã nằm trong tuổi và bệnh nền.",
}


def environment_verdict(meta: dict[str, Any]) -> str:
    """Số đo môi trường có làm thứ tự mời khám chính xác hơn không: một câu, rỗng nếu mô hình chưa ghi."""
    gain = (meta.get("environment_evidence") or {}).get("predictive_gain") or {}
    return _ENVIRONMENT_VERDICTS.get(gain.get("verdict"), "")


def _environment_evidence(meta: dict[str, Any]) -> dict[str, Any] | None:
    """Ba câu hỏi về môi trường, trả lời bằng số đã ghi: có giúp xếp thứ tự không, có liên hệ với đột quỵ không,
    và phần mềm phản ứng thế nào khi không khí xấu đi."""
    block = meta.get("environment_evidence")
    if not block:
        return None
    gain = block.get("predictive_gain") or {}
    response = block.get("model_response") or {}
    rows = []
    for name, item in (block.get("odds_ratios") or {}).items():
        seen = response.get(name) or {}
        rows.append({
            "name": name, "label": item["label"], "unit": item["unit"], "context": name in guidelines.PROXY_FEATURES,
            "constrained": name in (meta.get("monotone") or ()),
            "iqr_text": vi_number(item["iqr"], 1),
            "odds_text": vi_number(item["odds_ratio"], 2),
            "odds_ci_text": f"{vi_number(item['ci_lower'], 2)} đến {vi_number(item['ci_upper'], 2)}",
            "clear": bool(item["ci_lower"] > 1 or item["ci_upper"] < 1),
            "replication_text": (f"{vi_number(item['replication_odds_ratio'], 2)} "
                                 f"({vi_number(item['replication_ci_lower'], 2)} đến "
                                 f"{vi_number(item['replication_ci_upper'], 2)})"
                                 if item.get("replication_odds_ratio") is not None else ""),
            "replicated": bool(item.get("replicated")),
            "range_text": (f"{vi_number(seen['low'], 1)} lên {vi_number(seen['high'], 1)} {item['unit']}"
                           if seen else ""),
            "ratio_text": vi_number(seen["ratio"], 2) if seen else "",
        })
    return {
        "verdict": environment_verdict(meta),
        "delta_text": _signed(gain["test_delta_auc_pr"], 4) if "test_delta_auc_pr" in gain else "",
        "delta_ci_text": (f"{_signed(gain['test_delta_auc_pr_lower'], 4)} đến "
                          f"{_signed(gain['test_delta_auc_pr_upper'], 4)}"
                          if "test_delta_auc_pr_lower" in gain else ""),
        "rows": rows,
    }


def _population_sets(meta: dict[str, Any]) -> dict[str, Any] | None:
    """Hai bộ ngưỡng so trên cùng một nhóm người: người đang đi làm của năm kiểm định ngoài. None nếu engine chỉ có
    một bộ."""
    sets = meta.get("threshold_sets") or {}
    employed, general = sets.get(POPULATION_EMPLOYED), sets.get(POPULATION_ALL)
    if not employed or not general or "test_with_general" not in employed:
        return None

    def row(key: str, cuts: dict[str, Any], view: dict[str, Any]) -> dict[str, Any]:
        rates = view.get("band_rates") or {}
        return {"key": key, "label": POPULATION_LABELS[key], "screening_text": pct(cuts["screening"]),
                "high_text": pct(cuts["high"]), "recall_text": pct(view["recall"], 0),
                "invite_text": pct(view["invite_share"], 0),
                "per_case_text": vi_number(round(1 / view["precision"]), 0) if view["precision"] else "",
                "rates": [(BAND_LABELS[band], pct(rates[band], 1) if band in rates else "")
                          for band in (BAND_LOW, BAND_MODERATE, BAND_HIGH)]}

    mine = employed["test"]
    return {"n_text": _count(mine["n"]), "strokes_text": _count(mine["strokes"]),
            "prevalence_text": pct(mine["prevalence"], 2),
            "rows": [row(POPULATION_EMPLOYED, employed, mine),
                     row(POPULATION_ALL, general, employed["test_with_general"])]}


def evidence(engine: PredictionEngine) -> dict[str, Any]:
    """Bằng chứng đi kèm phần mềm, cho trang Tiêu chí và bằng chứng (không phụ thuộc đợt khám nào)."""
    return _evidence(engine)


def _evidence(engine: PredictionEngine) -> dict[str, Any]:
    """Bằng chứng đi kèm mô hình đang chạy. Phần nào metadata không ghi thì rỗng/None để trang tự ẩn.

    Khoá: ``effect`` (một đoạn lời thường), ``data`` [(mục, nội dung)], ``screening``/``high`` (hiệu quả tại hai
    ngưỡng trên dữ liệu kiểm định ngoài), ``bands``, ``ages``, ``priority`` và ``gains`` (mời bao nhiêu phần danh
    sách thì tìm ra bao nhiêu phần số ca), ``external`` (chỉ số kèm khoảng tin cậy), ``cv`` (kiểm định chéo theo
    vùng đô thị), ``calibration``, ``comparison`` và ``selection`` (so sánh mô hình, luật chọn), ``published``.
    """
    meta = engine.metadata
    year = meta.get("test_year")
    bands = []
    # Đợt chấm bằng bộ ngưỡng theo quần thể: số liệu từng nhóm lấy trên đúng quần thể đó (năm kiểm định ngoài).
    population = engine.threshold_sets.get(engine.population) if engine.population != POPULATION_ALL else None
    population_bands = ((population or {}).get("test") or {}).get("bands")
    by_band = {band["band"]: band for band in (population_bands or meta.get("bands", []))}
    for key in (BAND_HIGH, BAND_MODERATE, BAND_LOW):
        band = by_band.get(key)
        if band and band["n"]:
            bands.append({"key": key, "label": BAND_LABELS[key], "n": int(band["n"]), "strokes": int(band["strokes"]),
                          "per_100": round(band["strokes"] / band["n"] * 100), "rate": band["strokes"] / band["n"],
                          "share_of_people_text": pct(band["share_of_people"], 0) if "share_of_people" in band else "",
                          "share_of_strokes_text": pct(band["share_of_strokes"], 0) if "share_of_strokes" in band else ""})
    ages = []
    by_age = {} if population else (meta.get("test_by_age") or {})   # chỉ đo cho bộ ngưỡng gốc
    names = {"under": f"Dưới {by_age.get('cut')} tuổi", "over": f"Từ {by_age.get('cut')} tuổi"}
    for group in by_age.get("groups", []):
        ages.append({"label": names.get(group["group"], group["group"]), "n": int(group["n"]),
                     "strokes": int(group["strokes"]), "caught": int(group["caught"]),
                     "caught_share_text": pct(group["caught"] / group["strokes"], 0) if group["strokes"] else "",
                     "flagged_share": group["flagged_share"]})
    gains = [{"share_text": pct(group["share_of_people"], 0), "n_text": _count(group["n"]),
              "strokes_text": _count(group["strokes"]), "rate_text": pct(group["observed_rate"], 1),
              "min_risk_text": pct(group["min_risk"], 1),
              "captured_text": pct(group["cumulative_share_of_strokes"], 0),
              "lift_text": vi_number(group["cumulative_lift"], 1)} for group in meta.get("gains", [])]
    suffix = f" (năm {year})" if year else ""
    calibration = [row for row in (
        _calibration_row("Kiểm định chéo theo vùng đô thị", meta.get("cv_calibration")),
        _calibration_row(f"Kiểm định ngoài{suffix}", meta.get("test_calibration"))) if row]
    return {
        "effect": content.plain_effect(meta),
        "n_test": vi_number(int(meta["n_test"]), 0) if meta.get("n_test") else "",
        "test_year": year or "",
        "target_recall_text": pct(meta["target_recall"], 0) if meta.get("target_recall") else "",
        "data": _data_facts(meta),
        "screening": _threshold_row("Ngưỡng sàng lọc", meta.get("test_at_screening")),
        "high": _threshold_row("Ngưỡng nhóm Cao", meta.get("test_at_high")),
        "bands": bands, "ages": ages,
        "population_label": engine.population_label.lower() if population else "",
        "populations": _population_sets(meta),
        "priority": content.priority_facts(meta), "gains": gains,
        "external": _external(meta),
        "cv": _cross_validation(meta),
        "calibration": calibration,
        "comparison": _comparison(meta),
        "selection": _selection(meta),
        "age_audit": _age_audit(meta),
        "baselines": _baselines(meta),
        "environment": _environment_evidence(meta),
        "published": PUBLISHED_EVIDENCE,
        "meaning": service.SCORE_MEANING, "origin": service.DATA_ORIGIN,
        "time_frame": PLAIN_NOTES[0],
    }


def _previous(conn: sqlite3.Connection, campaign_id: int, current: dict[str, Any], viewer: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """So với đợt khám liền trước (nếu có): tỷ lệ từng nhóm và từng vấn đề."""
    codes = {r[0] for r in conn.execute("SELECT code FROM people WHERE campaign_id = ? AND code != ''", (campaign_id,))}
    row = None
    for candidate in conn.execute(
            f"SELECT id, name, exam_date FROM campaigns WHERE id < ? AND n_scored > 0 AND {access.seen(viewer, 'id')} ORDER BY id DESC", (campaign_id,)):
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
    steps: list[str] = []
    waiting = data["planned"] - data["contacted"]
    if data["planned"]:
        contacted = f"Còn {so(waiting)} người chưa được liên hệ." if waiting else "Tất cả đã được liên hệ."
        if data["slots"]:
            steps.append(f"Mời khám chuyên sâu {so(data['planned'])} người đứng đầu danh sách, đủ {so(data['slots'])} suất. "
                         f"{contacted}")
        else:
            high = f"nhóm Cao ({so(data['bands'][BAND_HIGH])} người)"
            order = f": ai {data['ahead']} trước, rồi {high}" if data["ahead"] else f" vượt ngưỡng sàng lọc, {high} trước"
            steps.append(f"Mời khám chuyên sâu {so(data['planned'])} người{order}. {contacted}")
    if data["left_out"]:
        steps.append(f"Còn {so(data['left_out'])} người vượt ngưỡng chưa có suất: xin thêm suất, hoặc xếp vào đợt sau. Chưa "
                     "có suất không có nghĩa là an toàn.")
    if data["advise"]:
        steps.append(
            f"Tư vấn {so(data['advise'])} người không vượt ngưỡng nhưng có từ 2 yếu tố cần xử lý theo khuyến cáo "
            f"(huyết áp, đường huyết, mỡ máu, cân nặng, thuốc lá, rượu bia, vận động).")
    if data["bp"] and data["bp"]["unrecorded"]:
        steps.append(f"Đo lại huyết áp cho {so(data['bp']['unrecorded'])} người có số đo từ 140/90 mmHg nhưng tệp ghi không "
                     f"tăng huyết áp; nếu vẫn cao, mời đi khám để được chẩn đoán.")
    if data["issues"]:
        top = data["issues"][0]
        steps.append(f"Vấn đề gặp nhiều nhất là {top['label'][0].lower()}{top['label'][1:]}: {so(top['n'])} người "
                     f"({pct(top['share'], 0)}). {top['advice']}")
    if data["environment"]["any_outside"]:
        steps.append("Một số số đo môi trường nằm ngoài khoảng phần mềm đã học (các vùng đô thị Hoa Kỳ): với những "
                     "người này con số kém tin cậy hơn, nên dựa nhiều hơn vào bệnh nền và lối sống khi xếp ưu tiên.")
    if data["errors"]:
        steps.append(f"Bổ sung thông tin cho {so(data['errors'])} dòng chưa chấm được rồi chấm lại để không sót người.")
    return steps


def campaign_analysis(conn: sqlite3.Connection, campaign_id: int, engine: PredictionEngine, viewer: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """``viewer``: người đang xem, để phần so với đợt trước không lấy một đợt mà họ không được mở."""
    counts = service.stats(conn, campaign_id)
    row = service.campaign(conn, campaign_id)
    people = _load(conn, campaign_id)
    scored = len(people)
    flagged = [person for person in people if person["flagged"]]
    planned = [person for person in people if person["in_plan"]]
    # Có số suất thì người không tham gia đã nhường suất, nhưng bảng tiến độ vẫn phải kể họ.
    followed = [person for person in people
                if person["in_plan"] or (row is not None and row["slots"] and person["status"] == service.STATUS_DECLINED)]
    data: dict[str, Any] = {
        "scored": scored, "total": counts["total"], "errors": counts["total"] - counts["scored"],
        "flagged": len(flagged), "planned": len(planned), "slots": row["slots"] if row is not None else None,
        "left_out": counts["left_out"], "contacted": counts["contacted"], "examined": counts["examined"],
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
            {"key": key, "label": label, "n": sum(person["status"] == key for person in followed),
             "share": _share(sum(person["status"] == key for person in followed), len(followed))}
            for key, label in service.STATUS_LABELS.items()],
        "chose": sum(person["chose"] for person in people), "finished": sum(person["done"] for person in people),
        "environment": _environment(people, row, service.stored_notices(row) if row is not None else []),
        "evidence": _evidence(engine),
        "outcomes": _outcomes(people),
        "bp": _blood_pressure(people),
        "own": service.own_outcome(conn, campaign_id), "ahead": service.ahead_words(counts),
    }
    data["previous"] = _previous(conn, campaign_id, data, viewer) if scored else None
    data["steps"] = _next_steps(data) if scored else []
    return data


def sheet_rows(data: dict[str, Any]) -> list[tuple[str, str, Any, str, str]]:
    """Trang tính "Phân tích" của tệp Excel: (Phần, Mục, Số người, Tỷ lệ, Ghi chú)."""
    rows: list[tuple[str, str, Any, str, str]] = []
    scored = data["scored"]
    rows.append(("Tổng quan", "Người đã chấm", scored, "", ""))
    rows.append(("Tổng quan", "Vượt ngưỡng sàng lọc", data["flagged"], pct(_share(data["flagged"], scored), 0), ""))
    rows.append(("Tổng quan", "Được mời khám chuyên sâu", data["planned"], pct(_share(data["planned"], scored), 0),
                 f"Theo {data['slots']} suất khám" if data["slots"] else "Theo ngưỡng sàng lọc"))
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
                     f"{item['advice']} Nguồn: {item['source']}" + (f" ({item['url']})" if item["url"] else "")))
    for title, block in (("Theo nhóm tuổi", data["by_age"]), ("Theo giới tính", data["by_gender"]),
                         (f"Theo {data['by_unit']['column']}" if data["by_unit"] else "", (data["by_unit"] or {}).get("rows", []))):
        for row in block:
            rows.append((title, row["label"], row["n"], pct(row["share"], 0),
                         f"{so(row['flagged'])} người vượt ngưỡng, trong đó {so(row['high'])} người nhóm Cao"
                         + ("; nhóm dưới 10 người, tỷ lệ dễ dao động" if row["small"] else "")))
    for item in data["follow"]:
        rows.append(("Tiến độ mời khám", item["label"], item["n"], pct(item["share"], 0), ""))
    if data["chose"]:
        rows.append(("Việc bệnh nhân tự chọn", "Đã chọn một việc để bắt đầu", data["chose"], pct(_share(data["chose"], scored), 0), ""))
        rows.append(("Việc bệnh nhân tự chọn", "Đã làm xong ít nhất một việc", data["finished"], pct(_share(data["finished"], data["chose"]), 0), "Trên số người đã chọn"))
    if data["bp"]:
        rows.append(("Huyết áp đo được", "Có số đo trong tệp", data["bp"]["known"], "", ""))
        rows.append(("Huyết áp đo được", "Số đo từ 140/90 mmHg", data["bp"]["high"], pct(data["bp"]["share"], 0), ""))
        rows.append(("Huyết áp đo được", "Số đo từ 140/90 nhưng tệp ghi không tăng huyết áp", data["bp"]["unrecorded"], "",
                     "Đo lại vào một ngày khác; nếu vẫn cao, đi khám để được chẩn đoán"))
    environment = data["environment"]
    for item in environment["declared"]:
        rows.append(("Môi trường sống", f"{item['label']} khai cho cả đợt: {item['value_text']}", "", "",
                     f"Khoảng phần mềm đã học: {item['range_text']}"
                     + ("; giá trị nằm ngoài khoảng này, kết quả kém tin cậy hơn" if item["outside"] else "")
                     + ("; biến bối cảnh, không phải việc cần xử lý" if item["context"] else "")))
    for row in environment["rows"]:
        rows.append(("Môi trường sống", f"{row['label']}: có số đo", row["known"], pct(_share(row["known"], scored), 0),
                     f"{so(row['blank'])} người bỏ trống (phần mềm dùng mức ở giữa của dữ liệu đã học); {so(row['outside'])} người "
                     f"có số đo ngoài khoảng phần mềm đã học ({row['range_text']})"))
    for notice in environment["notices"]:
        rows.append(("Ghi chú khi đọc tệp", notice, "", "", ""))
    for row in data["outcomes"]["rows"]:
        if row["known"]:
            rows.append(("Kết quả khám chuyên sâu của công ty", f"Nhóm {row['label']}", row["known"], pct(row["share"], 0),
                         f"{so(row['found'])} người có vấn đề cần điều trị hoặc theo dõi, trong đó {so(row['disease'])} người "
                         f"phát hiện bệnh tim mạch hoặc mạch máu não" + ("; dưới 10 người có kết quả" if row["small"] else "")))
    if data["own"].cases:
        rows.append(("Thử trên chính danh sách này", f"Mời {pct(local_check.SHARE, 0)}: phần mềm gặp mấy người trong {so(data['own'].cases)} người từng đột quỵ",
                     data["own"].found(), pct(_share(data["own"].found(), data["own"].cases), 0), local_check.note(data["own"])))
    evidence = data["evidence"]
    among = f" (đo trên {evidence['population_label']})" if evidence.get("population_label") else ""
    for band in evidence["bands"]:
        rows.append(("Bằng chứng khi thử lại", f"Nhóm {band['label']}{among}", band["n"], pct(band["rate"], 0),
                     f"{band['strokes']} người từng được chẩn đoán đột quỵ, khoảng {band['per_100']} trên 100 người"))
    for group in evidence["ages"]:
        rows.append(("Bằng chứng khi thử lại", group["label"], group["n"], "",
                     f"Có {group['strokes']} người từng đột quỵ, phần mềm tìm ra {group['caught']} người"))
    for item in evidence["priority"]:
        rows.append(("Bằng chứng khi thử lại", f"Mời {item['share_text']} người có nguy cơ cao nhất", "",
                     item["captured_text"], f"Tìm ra {item['captured_text']} số người từng đột quỵ, gấp "
                                            f"{item['lift_text']} lần chọn ngẫu nhiên"))
    for item in evidence["external"]:
        rows.append(("Kiểm định ngoài" + (f" năm {evidence['test_year']}" if evidence["test_year"] else ""), item["label"],
                     "", "", f"{item['estimate_text']} (khoảng tin cậy 95%: {item['ci_text']}). {item['meaning']}"))
    for item in evidence["published"]:
        rows.append(("Bằng chứng từ nghiên cứu đã công bố", item["claim"], "", "",
                     f"{item['caveat']} Nguồn: {item['source']} ({item['url']})"))
    rows.append(("Cách hiểu con số", evidence["meaning"], "", "", evidence["origin"]))
    if data["previous"]:
        for line in data["previous"]["lines"]:
            rows.append((f"So với đợt trước ({data['previous']['name']})", line["label"], "", pct(line["now"], 0),
                         f"Đợt trước {pct(line['before'], 0)}"))
    return rows
