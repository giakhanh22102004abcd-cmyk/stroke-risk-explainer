"""Biểu đồ của trang phân tích một hồ sơ: mọi toạ độ được tính ở đây, mẫu trang chỉ việc đặt vào.

Không dùng thư viện vẽ và không dùng JavaScript. Mỗi biểu đồ là HTML/CSS (đường theo tuổi thêm một SVG), nên in
được, không vướng chính sách CSP và luôn có một câu tóm tắt bằng chữ (``summary``) nói đúng điều hình vẽ nói.

Bốn hình trả lời bốn câu hỏi của người khám:

* ``waterfall``   con số này từ đâu ra: đi từ mức nền, mỗi yếu tố cộng vào hoặc trừ đi bao nhiêu điểm phần trăm
* ``peers``       so với người cùng giới, cùng lứa tuổi thì cao hay thấp
* ``age_curve``   cùng hồ sơ này ở các tuổi khác thì mô hình chấm bao nhiêu
* ``scenarios``   nếu hồ sơ khác đi ở một yếu tố lối sống thì con số đổi thế nào

Thêm một bảng không phải hình vẽ: ``gaps`` trả lời "hồ sơ còn thiếu gì, và thiếu như vậy có đổi được kết luận không".

Hình thứ năm, ``capacity``, không nói về một người mà về mục tiêu của phần mềm: cùng số suất khám, mỗi cách xếp hạng gặp
bao nhiêu phần số người từng đột quỵ. Trang giới thiệu và trang Tiêu chí dùng chung hình này.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np

from .. import goal, guidelines
from ..formatting import pct, signed_pp, vi_number
from ..prediction_engine import (
    BAND_LABELS,
    CAUTION_AGAINST_GUIDELINE,
    CAUTION_NO_RESPONSE,
    PredictionEngine,
)
from ..schema import (
    ENVIRONMENT_FEATURES,
    FEATURES,
    GROUPS,
    features_in_group,
    format_value,
    profiles_to_frame,
)
from .service import ruler_position

WATERFALL_ROWS = 8        # số yếu tố vẽ riêng; phần còn lại gộp một dòng để tổng vẫn khớp con số
SMALL = 0.0005            # dưới 0,05 điểm phần trăm: không đáng một dòng riêng
AGE_FROM, AGE_TO = 18, 80  # khoảng tuổi mô hình đã học (BRFSS gộp mọi tuổi từ 80 thành 80)
HEALTHY_BMI = 24.9        # mốc trên của BMI bình thường theo WHO
_CEILINGS = (0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0)


def _direction(delta: float) -> str:
    return "neutral" if abs(delta) < SMALL else "increase" if delta > 0 else "decrease"


def _missing(value: Any) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))


# --- Con số này từ đâu ra ---------------------------------------------------------------------
def waterfall(engine: PredictionEngine, explanation: Any) -> dict[str, Any]:
    """Thác đóng góp: mức nền -> từng yếu tố (theo độ lớn giảm dần) -> con số của người này.

    Đóng góp là SHAP trong không gian xác suất nên cộng dồn ra đúng con số hiển thị. Yếu tố bối cảnh (ozone, nhiệt
    độ) và yếu tố có hướng tác động ngược khuyến cáo vẫn được vẽ, kèm nhãn, vì đây là bảng kỹ thuật cho người khám;
    chúng không bao giờ xuất hiện trong phần "lý do" bằng lời.
    """
    screening, high = engine.thresholds["screening"], engine.thresholds["high"]
    items = list(explanation.contributions)                       # đã sắp theo |đóng góp| giảm dần
    shown = [item for item in items if abs(item.contribution) >= SMALL][:WATERFALL_ROWS]
    kept = {id(item) for item in shown}
    rest = [item for item in items if id(item) not in kept]

    steps: list[dict[str, Any]] = []
    level = float(explanation.base_value)
    for item in shown:
        steps.append({"label": item.label, "value_text": item.value_text, "start": level, "delta": item.contribution,
                      "context": item.feature in guidelines.PROXY_FEATURES,
                      "against": item.concordance == guidelines.INCONSISTENT, "rest": False})
        level += item.contribution
    if rest:
        delta = float(sum(item.contribution for item in rest))
        steps.append({"label": f"{len(rest)} yếu tố còn lại", "value_text": "", "start": level, "delta": delta,
                      "context": False, "against": False, "rest": True})
        level += delta

    edges = [float(explanation.base_value), level, screening]
    edges += [step["start"] for step in steps] + [step["start"] + step["delta"] for step in steps]
    # Thanh là chênh lệch chứ không phải độ lớn tuyệt đối, nên trục không cần bắt đầu từ 0: lấy sát mốc nhỏ nhất
    # (có chừa lề) để các thanh có chỗ, và không bao giờ xuống dưới 0 trừ khi phép cộng dồn thật sự đi qua đó.
    reach = (max(edges) - min(edges)) or 0.01
    low = min(edges) - 0.06 * reach
    low = max(low, 0.0) if min(edges) >= 0 else low
    span = max(edges) + 0.06 * reach - low

    def at(value: float) -> float:
        return round((value - low) / span * 100, 2)

    rows = []
    for step in steps:
        start, end = step["start"], step["start"] + step["delta"]
        rows.append({
            "label": step["label"], "value_text": step["value_text"], "context": step["context"],
            "against": step["against"], "rest": step["rest"], "direction": _direction(step["delta"]),
            "left": at(min(start, end)), "width": max(round(abs(step["delta"]) / span * 100, 2), 0.5),
            "pp_text": signed_pp(step["delta"]),
        })
    ups = [item for item in shown if item.contribution > 0][:3]
    downs = [item for item in shown if item.contribution < 0][:3]
    summary = (f"Từ mức nền {pct(explanation.base_value)} của nhóm tham chiếu, các yếu tố cộng dồn thành "
               f"{pct(explanation.probability)}.")
    if ups:
        summary += " Cộng vào nhiều nhất: " + ", ".join(
            f"{item.label} ({signed_pp(item.contribution)})" for item in ups) + "."
    if downs:
        summary += " Trừ đi nhiều nhất: " + ", ".join(
            f"{item.label} ({signed_pp(item.contribution)})" for item in downs) + "."
    return {
        "rows": rows, "summary": summary,
        "base": {"at": at(explanation.base_value), "text": pct(explanation.base_value)},
        "final": {"at": at(explanation.probability), "text": pct(explanation.probability),
                  "band": engine.risk_band(explanation.probability)},
        "screening_at": at(screening), "screening_text": pct(screening),
        "high_at": at(high) if high <= low + span else None, "high_text": pct(high),
        "has_context": any(row["context"] for row in rows), "has_against": any(row["against"] for row in rows),
    }


def domains(explanation: Any) -> list[dict[str, Any]]:
    """Tổng đóng góp theo nhóm thông tin của lược đồ (cơ bản, chỉ số, bệnh nền, lối sống, môi trường)."""
    by_feature = {item.feature: item.contribution for item in explanation.contributions}
    rows = []
    for title in GROUPS:
        total = float(sum(by_feature.get(feature.name, 0.0) for feature in features_in_group(title)))
        rows.append({"title": title, "pp_text": signed_pp(total), "direction": _direction(total)})
    return rows


# --- So với người cùng giới, cùng lứa tuổi -----------------------------------------------------
def peers(engine: PredictionEngine, profile: Mapping[str, Any], risk: float) -> dict[str, Any] | None:
    """Vị trí của con số trong nhóm cùng giới, cùng lứa tuổi của dữ liệu kiểm định. ``None`` nếu engine chưa có bảng."""
    table = (engine.metadata.get("peers") or {}).get("groups") or []
    age = min(max(float(profile["age"]), AGE_FROM), AGE_TO)
    group = next((row for row in table if row["gender"] == str(profile["gender"])
                  and row["age_from"] <= age <= row["age_to"]), None)
    if group is None:
        return None
    quantiles = group["quantiles"]
    screening, high = engine.thresholds["screening"], engine.thresholds["high"]

    def mark(index: int) -> dict[str, Any]:
        return {"at": round(ruler_position(quantiles[index], screening, high), 2), "text": pct(quantiles[index])}

    p10, p25, p50, p75, p90 = (mark(index) for index in (10, 25, 50, 75, 90))
    # Số mốc phân vị nằm hẳn dưới con số, trừ một: câu "cao hơn X%" luôn đúng, không bao giờ nói quá.
    below = int(min(99, max(0, np.searchsorted(quantiles, risk, side="left") - 1)))
    gender = str(FEATURES["gender"].options.get(profile["gender"], profile["gender"])).lower()
    ages = (f"từ {group['age_from']} tuổi" if group["age_to"] >= AGE_TO
            else f"{group['age_from']} đến {group['age_to']} tuổi")
    label = f"{gender} {ages}"
    year = engine.metadata.get("test_year")
    source = f"khảo sát năm {year}" if year else "dữ liệu kiểm định"
    summary = (f"Trong {vi_number(group['n'], 0)} người {label} của {source}, một nửa có con số từ {p25['text']} đến "
               f"{p75['text']} (trung vị {p50['text']}). Hồ sơ này cao hơn {below}% người cùng nhóm.")
    return {
        "label": label, "below": below, "summary": summary, "p50": p50,
        "whisker_left": p10["at"], "whisker_width": max(round(p90["at"] - p10["at"], 2), 0.5),
        "box_left": p25["at"], "box_width": max(round(p75["at"] - p25["at"], 2), 0.5),
    }


# --- Cùng hồ sơ ở các tuổi khác ----------------------------------------------------------------
def _ceiling(value: float) -> float:
    return next((step for step in _CEILINGS if step >= value), 1.0)


def age_curve(engine: PredictionEngine, profile: Mapping[str, Any]) -> dict[str, Any]:
    """Con số của mô hình cho chính hồ sơ này khi chỉ đổi tuổi, từ 18 đến 80.

    Đây là phép so sánh các hồ sơ giống hệt nhau ở những tuổi khác nhau, không phải dự báo tương lai của một người:
    nhãn của dữ liệu là "đã từng đột quỵ" tại thời điểm khảo sát.
    """
    screening, high = engine.thresholds["screening"], engine.thresholds["high"]
    ages = list(range(AGE_FROM, AGE_TO + 1))
    proba = engine.predict_proba_frame(profiles_to_frame([{**profile, "age": age} for age in ages]))
    top = _ceiling(max(float(proba.max()), high * 1.3))

    def x(age: float) -> float:
        return round((age - AGE_FROM) / (AGE_TO - AGE_FROM) * 100, 2)

    def y(value: float) -> float:
        return round(100 - min(value, top) / top * 100, 2)

    current = int(min(max(float(profile["age"]), AGE_FROM), AGE_TO))
    now = float(proba[current - AGE_FROM])
    first_screen = next((age for age, value in zip(ages, proba) if value >= screening), None)
    first_high = next((age for age, value in zip(ages, proba) if value >= high), None)
    dips = bool(np.any(np.maximum.accumulate(proba) - proba > 0.005))     # có đoạn tụt quá nửa điểm phần trăm

    if first_screen is None:
        crossing = f"không vượt ngưỡng sàng lọc ở tuổi nào từ {AGE_FROM} đến {AGE_TO}"
    elif first_screen == AGE_FROM:
        crossing = f"vượt ngưỡng sàng lọc ngay từ {AGE_FROM} tuổi"
    else:
        crossing = f"vượt ngưỡng sàng lọc lần đầu ở {first_screen} tuổi"
    if first_high is not None and first_screen is not None:
        crossing += (f" và vào nhóm Cao ngay từ {AGE_FROM} tuổi" if first_high == AGE_FROM
                     else f" và vào nhóm Cao từ {first_high} tuổi")
    summary = (f"Giữ nguyên mọi thông tin khác và chỉ đổi tuổi, hồ sơ này {crossing}. "
               f"Ở tuổi {current}, con số là {pct(now)}.")

    y_screening, y_high = y(screening), y(high)
    if y_screening - y_high < 12:          # hai vạch sát nhau: ghi chung một nhãn để chữ không đè lên nhau
        limits = [{"at": y_high, "text": f"hai ngưỡng {pct(screening)} và {pct(high)}"}]
    else:
        limits = [{"at": y_screening, "text": f"ngưỡng sàng lọc {pct(screening)}"},
                  {"at": y_high, "text": f"nhóm Cao từ {pct(high)}"}]

    def tick(value: float) -> str:
        return pct(value, 0 if abs(value * 100 - round(value * 100)) < 1e-9 else 1)

    return {
        "points": " ".join(f"{x(age)},{y(value)}" for age, value in zip(ages, proba)),
        "y_screening": y_screening, "y_high": y_high, "limits": limits,
        "dot": {"x": x(current), "y": y(now), "band": engine.risk_band(now), "text": f"{current} tuổi: {pct(now)}",
                "side": "right" if x(current) > 62 else "left", "below": y(now) < 22},
        "x_ticks": [{"at": x(age), "text": str(age)} for age in range(20, AGE_TO + 1, 10)],
        "y_ticks": [{"at": y(value), "text": tick(value)} for value in (0.0, top / 2, top)],
        "summary": summary, "dips": dips,
    }


# --- Nếu hồ sơ khác đi ở một yếu tố lối sống ---------------------------------------------------
def _lifestyle_changes(profile: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Những thay đổi một người thật sự làm được. Chẩn đoán (tăng huyết áp, đái tháo đường...) không nằm ở đây:
    mô hình chỉ biết "đã từng được chẩn đoán", không biểu diễn được bệnh đã kiểm soát tốt."""
    options: list[tuple[str, dict[str, Any]]] = []
    if profile.get("smoking_status") == "smokes":
        options.append(("Đã bỏ thuốc lá", {"smoking_status": "formerly smoked"}))
    if profile.get("physical_activity") == "no":
        options.append(("Có vận động thể lực", {"physical_activity": "yes"}))
    if profile.get("heavy_drinking") == "yes":
        options.append(("Không uống rượu bia nhiều", {"heavy_drinking": "no"}))
    bmi = profile.get("bmi")
    if not _missing(bmi) and float(bmi) >= 25:
        options.append((f"BMI còn {vi_number(HEALTHY_BMI, 1)} (hiện {format_value('bmi', bmi)})", {"bmi": HEALTHY_BMI}))
    return options


def scenarios(engine: PredictionEngine, profile: Mapping[str, Any]) -> dict[str, Any] | None:
    """Con số của mô hình cho hồ sơ giống hệt nhưng khác một yếu tố lối sống. ``None`` nếu không có gì để đổi.

    Mỗi dòng kèm lưu ý của ``WhatIfResult.cautions`` khi mô hình không phản ứng hoặc đi ngược khuyến cáo: người khám
    phải thấy giới hạn đó ngay cạnh con số, không phải ở một trang khác.
    """
    options = _lifestyle_changes(profile)
    if not options:
        return None
    screening, high = engine.thresholds["screening"], engine.thresholds["high"]
    if len(options) > 1:
        merged: dict[str, Any] = {}
        for _, changes in options:
            merged.update(changes)
        options.append((f"Cả {len(options)} thay đổi trên", merged))
    rows, before = [], None
    for label, changes in options:
        result = engine.what_if(profile, changes)
        before = result.baseline
        single = len(changes) == 1
        rows.append({
            "label": label, "after_text": pct(result.scenario.probability),
            "at": round(ruler_position(result.scenario.probability, screening, high), 2),
            "delta_text": signed_pp(result.delta), "direction": _direction(result.delta),
            "band": result.scenario.band, "band_label": BAND_LABELS[result.scenario.band],
            "band_changed": result.scenario.band != result.baseline.band,
            "cautions": [caution.text for caution in result.cautions
                         if single and caution.kind in (CAUTION_AGAINST_GUIDELINE, CAUTION_NO_RESPONSE)],
        })
    return {
        "rows": rows, "before_text": pct(before.probability), "before_band": before.band,
        "before_band_label": BAND_LABELS[before.band],
        "before_at": round(ruler_position(before.probability, screening, high), 2),
    }


# --- Hồ sơ còn thiếu gì -------------------------------------------------------------------------
UNKNOWN = "Unknown"
GAP_BMI = (22.0, 32.0)    # hai mức thử khi hồ sơ không có BMI: giữa khoảng bình thường và béo phì độ I
# Cách bổ sung từng mục, viết cho người khám.
GAP_HOW = {
    "bmi": "Cân và đo chiều cao.",
    "hypertension": "Hỏi tiền sử; xem các lần đo huyết áp trước.",
    "high_cholesterol": "Hỏi tiền sử; xem bộ mỡ máu gần nhất.",
    "diabetes": "Hỏi tiền sử; xem đường huyết lúc đói hoặc HbA1c.",
    "heart_attack": "Hỏi tiền sử tim mạch.",
    "coronary_disease": "Hỏi tiền sử tim mạch.",
    "kidney_disease": "Hỏi tiền sử; xem creatinin hoặc mức lọc cầu thận.",
    "copd": "Hỏi tiền sử hô hấp.",
    "depression": "Hỏi tiền sử.",
    "smoking_status": "Hỏi người bệnh.",
    "heavy_drinking": "Hỏi người bệnh.",
    "physical_activity": "Hỏi người bệnh.",
}


def _gap_fields(profile: Mapping[str, Any], unstated: set[str]) -> list[tuple[str, str, list[Any]]]:
    """Những mục cá nhân mà phần mềm đang phải tự quy ước: (tên, đang tính là gì, các giá trị thật có thể có)."""
    fields: list[tuple[str, str, list[Any]]] = []
    for name, feature in FEATURES.items():
        if name in ENVIRONMENT_FEATURES:
            continue                                  # số đo của nơi sống: không nằm trong bệnh án của một người
        value = profile.get(name)
        if feature.kind == "numeric":
            if name == "bmi" and _missing(value):
                fields.append((name, "Bỏ trống", list(GAP_BMI)))
        elif value == UNKNOWN:
            fields.append((name, "Không rõ", [option for option in feature.values if option != UNKNOWN]))
        elif name in unstated:
            fields.append((name, f"Không ghi, tạm coi là {format_value(name, value)}",
                           [option for option in feature.values if option not in (value, UNKNOWN)]))
    return fields


def gaps(engine: PredictionEngine, profile: Mapping[str, Any], risk: float,
         unstated: Any = ()) -> dict[str, Any] | None:
    """Hồ sơ còn thiếu gì, và từng mục thiếu có đủ sức đổi nhóm của người này hay không. ``None`` nếu không thiếu.

    ``unstated``: tên các bệnh nền mà hồ sơ không ghi nên đang được coi là "Không" (``service.complete_profile``).
    Mỗi mục thiếu được thử lần lượt với từng giá trị thật có thể có, mọi mục khác giữ nguyên; mục nào làm con số
    sang nhóm khác được xếp lên đầu. Đây là phép thử từng mục một, không phải khoảng tin cậy của con số.
    """
    fields = _gap_fields(profile, set(unstated))
    if not fields:
        return None
    trials = [{**profile, name: option} for name, _, options in fields for option in options]
    proba = engine.predict_proba_frame(profiles_to_frame(trials))
    band_now = engine.risk_band(risk)
    rows, cursor = [], 0
    for name, now_text, options in fields:
        values = [float(value) for value in proba[cursor:cursor + len(options)]]
        cursor += len(options)
        alternatives = [{
            "value_text": format_value(name, option), "risk_text": engine.risk_text(value),
            "delta_text": signed_pp(value - risk), "direction": _direction(value - risk),
            "band": engine.risk_band(value), "band_label": BAND_LABELS[engine.risk_band(value)],
            "band_changed": engine.risk_band(value) != band_now,
        } for option, value in zip(options, values)]
        rows.append({
            "name": name, "label": FEATURES[name].label, "now_text": now_text, "how": GAP_HOW.get(name, ""),
            "alternatives": alternatives, "band_changed": any(item["band_changed"] for item in alternatives),
            "reach": max(abs(value - risk) for value in values),
        })
    rows.sort(key=lambda row: (not row["band_changed"], -row["reach"]))
    decisive = [row["label"] for row in rows if row["band_changed"]]
    if decisive:
        summary = (f"{len(decisive)} trong {len(rows)} mục còn thiếu đủ sức đổi nhóm của người này: "
                   f"{', '.join(decisive)}. Nên bổ sung các mục đó trước.")
    else:
        summary = (f"Còn thiếu {len(rows)} mục. Thử từng mục một thì không mục nào đổi được nhóm "
                   f"{BAND_LABELS[band_now]} của người này.")
    return {"rows": rows, "summary": summary, "decisive": decisive, "labels": [row["label"] for row in rows]}


def profile_charts(engine: PredictionEngine, profile: Mapping[str, Any], explanation: Any) -> dict[str, Any]:
    """Cả bốn hình cho một hồ sơ hợp lệ đã có lời giải thích."""
    return {
        "waterfall": waterfall(engine, explanation), "domains": domains(explanation),
        "peers": peers(engine, profile, float(explanation.probability)),
        "age_curve": age_curve(engine, profile), "scenarios": scenarios(engine, profile),
    }


# --- Đường sức khám: bằng chứng của mục tiêu ---------------------------------------------------
CAPACITY_LIMIT = 40        # vẽ tới 40% danh sách: vùng mà số suất còn là chuyện phải chọn


def capacity(evidence: Mapping[str, Any], population: str = goal.EMPLOYED, limit: int = CAPACITY_LIMIT) -> dict[str, Any]:
    """Ba cách xếp hạng ở cùng số suất: đường cong, dải tin cậy của mô hình và bảng số tại vài mức mời."""
    block, third = evidence["populations"][population], evidence["at_screening"][population]
    top = _ceiling(max(block["curve"][goal.MODEL][limit - 1] / block["strokes"], 0.05) * 1.02)

    def spot(share: float, reached: float) -> str:
        return f"{round(share * 10000 / limit, 2)},{round(100 - reached / top * 100, 2)}"

    band = [item for item in block["points"] if item["share"] * 100 <= limit]
    upper = [spot(item["share"], min(item[goal.MODEL]["ci"][1], top)) for item in band]
    lower = [spot(item["share"], item[goal.MODEL]["ci"][0]) for item in band]
    shown = [goal.point(evidence, share, population) for share in (0.05, 0.10, 0.20)] + [third]
    return {
        "band": " ".join(["0,100", *upper, *reversed(lower)]),
        "lines": [{"key": key, "label": label,
                   "points": " ".join(["0,100", *(spot((step + 1) / 100, found / block["strokes"])
                                                  for step, found in enumerate(block["curve"][key][:limit]))])}
                  for key, label in goal.RANKING_LABELS.items()],
        "guides": [{"at": round(item["share"] * 10000 / limit, 2), "text": pct(item["share"], 0)}
                   for item in (shown[0], third) if item["share"] * 100 <= limit],
        "x_ticks": [{"at": round(step / limit * 100, 2), "text": f"{step}%"} for step in range(0, limit + 1, 10)],
        "y_ticks": [{"at": round(100 - value / top * 100, 2), "text": pct(value, 0)} for value in (0.0, top / 2, top)],
        "heads": [{"text": pct(item["share"], 0), "is_threshold": item is third} for item in shown],
        "rows": [{"key": key, "label": label, "cells": [pct(item[key]["recall"]) for item in shown]}
                 for key, label in goal.RANKING_LABELS.items()],
        "n_text": vi_number(block["n"], 0), "strokes_text": vi_number(block["strokes"], 0), "year": evidence["test_year"],
        "people": "người đang đi làm" if population == goal.EMPLOYED else "người trưởng thành",
        "summary": (f"Mời {pct(shown[0]['share'], 0)} danh sách: "
                    + ", ".join(f"{label.lower()} gặp {pct(shown[0][key]['recall'])}"
                                for key, label in goal.RANKING_LABELS.items())
                    + f" số người từng đột quỵ. Mời {pct(third['share'], 0)}: "
                    + ", ".join(pct(third[key]["recall"]) for key in goal.RANKING_LABELS) + "."),
    }
