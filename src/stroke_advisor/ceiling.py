"""Còn hơn được nữa không? Cùng những câu hỏi đó, một mô hình học THẲNG từ người về sau chết thì tìm được bao nhiêu.

:mod:`mortality` đếm phần mềm gặp được bao nhiêu người về sau chết. Câu hỏi kế tiếp là con số ấy đã cao chưa. Phần mềm chỉ được nghe
người ta trả lời, không đo gì trên người họ, nên có một cái trần. Muốn biết trần ở đâu thì dạy một mô hình khác bằng chính kết cục về sau.

Kế hoạch, viết xong lúc 12:58 ngày 27/12/2026, trước khi dạy mô hình nào ở đây:

* người, số năm theo dõi và cách đếm: đúng như :mod:`mortality`; ca để học và để đếm là chết vì tim hoặc đột quỵ, cho đủ ca;
* mô hình trần: hồi quy Poisson có phạt L2 (tốc độ chết theo số năm theo dõi); tuổi gấp khúc ở 40, 55, 70; mọi câu hỏi khác là hiệu ứng
  chính. Học từ bảy đợt khảo sát, xếp hạng đợt còn lại, lần lượt cho cả tám đợt, nên không ai được xếp bởi mô hình đã thấy họ;
* thêm một mô hình chỉ có hai biến, con số của phần mềm và tuổi, để biết phần thiếu có phải là tuổi không;
* phép so chính: người 20 đến 64 tuổi, mời 10% mỗi đợt, trần trừ phần mềm. Cận dưới của khoảng tin cậy 95% lớn hơn 0 là còn chỗ để hơn;
* báo hết, dù đẹp hay xấu.

Thêm sau khi đã xem kết quả: các mức mời khác, một lần đo huyết áp, cây quyết định, nhóm chỉ gồm người từ 65 tuổi, và phép chấm lại trên BRFSS
2025 (:func:`price`). Mức phạt chọn bằng kiểm chéo ra từ 0,00001 đến
0,0003 tuỳ đợt; ở đây dùng 0,0001 cho mọi đợt để tính lại được trong một phút, kết quả của phép so chính không đổi.

    python scripts/13_mortality.py            # tính cùng lúc với phép thử "nhìn về sau", ghi models/ceiling_evidence.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

import numpy as np
import pandas as pd

from . import config, local_check, mortality, nhanes
from .formatting import pct, so, vi_number
from .goal import AGE_ONLY, EMPLOYED, EVERYONE, MODEL, RISK_COUNT, employed_mask, fingerprint
from .schema import FEATURE_NAMES

EVIDENCE = config.MODELS_DIR / "ceiling_evidence.json"
FIGURE = "28_ceiling.svg"
NUMBER_AGE, CEILING, PRESSURE, TREES = "number_age", "ceiling", "pressure", "trees"
LABELS = {AGE_ONLY: "Xếp theo tuổi", RISK_COUNT: "Đếm yếu tố nguy cơ", MODEL: "Phần mềm này", NUMBER_AGE: "Phần mềm, cộng thêm tuổi",
          CEILING: "Học thẳng từ kết cục", PRESSURE: "Thêm một lần đo huyết áp", TREES: "Học thẳng, bằng cây quyết định"}
AGAINST = {NUMBER_AGE: MODEL, CEILING: MODEL, PRESSURE: CEILING}         # mỗi mô hình so với bậc ngay dưới nó
ELDER = "elder"
GROUPS = {**{key: mortality.GROUPS[key] for key in (mortality.WORKING_AGE, mortality.EMPLOYED, mortality.EVERYONE)}, ELDER: "Chỉ người từ 65 tuổi"}
SHARES, MAIN = (0.05, 0.10, 0.20, 0.30), 1
OUTCOME = "heart_or_stroke"
PENALTY = 1e-4
AGE_KNOTS = (40, 55, 70)
MIDDLE_BMI, MIDDLE_PRESSURE = 27.5, 122.0                                # điền chỗ trống; đã có cột riêng báo là trống


# --- Câu trả lời -> cột số -----------------------------------------------------------
def _age(people: pd.DataFrame) -> dict[str, np.ndarray]:
    age = people["age"].to_numpy(float)
    return {"age": age, **{f"age_{knot}": np.maximum(age - knot, 0) for knot in AGE_KNOTS}}


def answers(people: pd.DataFrame, pressure: bool = False) -> pd.DataFrame:
    """Mọi câu trả lời mà phần mềm cũng được nghe (không khí để trống nên bỏ). ``pressure``: thêm huyết áp tâm thu và có uống thuốc không."""
    out, bmi = _age(people), people["bmi"].to_numpy(float)
    out |= {"male": (people["gender"].astype(str) == "Male").to_numpy(float), "bmi_unknown": np.isnan(bmi).astype(float)}
    bmi = np.where(np.isnan(bmi), MIDDLE_BMI, bmi)
    out |= {"bmi": bmi, "bmi_30": np.maximum(bmi - 30, 0), "bmi_20": np.maximum(20 - bmi, 0)}
    for name in ("hypertension", "heart_attack", "coronary_disease", "kidney_disease", "copd", "depression"):
        out[name] = people[name].astype(float).fillna(0).to_numpy()
    for name, levels in (("high_cholesterol", ("no", "yes", "Unknown")), ("diabetes", ("no", "prediabetes", "yes")), ("smoking_status", ("never smoked", "formerly smoked", "smokes")),
                         ("heavy_drinking", ("no", "yes", "Unknown")), ("physical_activity", ("no", "yes"))):
        out |= {f"{name}={level}": (people[name].astype(str) == level).to_numpy(float) for level in levels}
    if pressure:
        systolic = people["systolic"].to_numpy(float)
        out["systolic_unknown"] = np.isnan(systolic).astype(float)
        systolic = np.where(np.isnan(systolic), MIDDLE_PRESSURE, systolic)
        out |= {"systolic": systolic, "systolic_140": np.maximum(systolic - 140, 0), "systolic_110": np.maximum(110 - systolic, 0),
                "treated": people["treated"].fillna(False).to_numpy(bool).astype(float)}
    return pd.DataFrame(out)


def number_and_age(people: pd.DataFrame, risk: np.ndarray) -> pd.DataFrame:
    return pd.DataFrame({**_age(people), "number": np.log(risk / (1 - risk))})


# --- Học từ bảy đợt, xếp đợt còn lại ----------------------------------------------------
def learned(table: pd.DataFrame, people: pd.DataFrame, trees: bool = False, only: str | None = None) -> np.ndarray:
    """Tốc độ chết đoán cho từng người, từ mô hình chưa thấy ai cùng đợt khảo sát với họ. ``only``: chỉ xếp một đợt."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.linear_model import PoissonRegressor
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    died, years = people[f"died_{OUTCOME}"].to_numpy(float), people["years"].to_numpy(float)
    cycle, values, out = people["cycle"].to_numpy(), table.to_numpy(float), np.zeros(len(people))
    for one in dict.fromkeys(cycle) if only is None else (only,):
        rest, here = cycle != one, cycle == one
        if trees:
            model = HistGradientBoostingRegressor(loss="poisson", learning_rate=0.03, max_iter=250, max_leaf_nodes=8, min_samples_leaf=200, l2_regularization=5.0,
                                                  random_state=config.RANDOM_STATE).fit(values[rest], (died / years)[rest], sample_weight=years[rest])
        else:
            model = make_pipeline(StandardScaler(), PoissonRegressor(alpha=PENALTY, max_iter=3_000)).fit(values[rest], (died / years)[rest], poissonregressor__sample_weight=years[rest])
        out[here] = model.predict(values[here])
    return out


def measure(people: pd.DataFrame, risk: np.ndarray) -> dict[str, Any]:
    """Một nhóm người: ở mỗi mức mời, mỗi cách xếp gặp bao nhiêu người về sau chết; và hơn bậc dưới bao nhiêu điểm phần trăm."""
    table, cycle, died = answers(people), people["cycle"].to_numpy(), people[f"died_{OUTCOME}"].to_numpy(bool)
    scores = {**local_check.rankings(people[list(FEATURE_NAMES)].reset_index(drop=True), risk), NUMBER_AGE: learned(number_and_age(people, risk), people),
              CEILING: learned(table, people), PRESSURE: learned(answers(people, pressure=True), people), TREES: learned(table, people, trees=True)}
    found: dict[str, list[int]] = {key: [] for key in LABELS}
    gain: dict[str, list[list[float]]] = {key: [] for key in AGAINST}
    for share in SHARES:
        met = local_check.pool([local_check.measure(died[cycle == one], {key: score[cycle == one] for key, score in scores.items()}, share) for one in dict.fromkeys(cycle)]).met
        for key in LABELS:
            found[key].append(int(met[key].sum()))
        for key, other in AGAINST.items():
            gain[key].append(list(local_check.matched_gain(met[key], met[other])))
    return {"people": len(people), "cases": int(died.sum()), "found": found, "gain": gain}


def price(engine: Any, people: pd.DataFrame, risk: np.ndarray, test: Any) -> dict[str, list[int]]:
    """Cộng thêm tuổi thì phép thử chính của dự án (BRFSS 2025, tìm người từng đột quỵ) được hay mất: [số ca, phần mềm gặp, cộng thêm tuổi gặp], mời 10%."""
    rest = pd.concat([people.assign(cycle="learn"), test.X.assign(cycle="rank", years=1.0, **{f"died_{OUTCOME}": False})], ignore_index=True)
    ours = engine.predict_proba_frame(test.X)
    with_age = learned(number_and_age(rest, np.concatenate([risk, ours])), rest, only="rank")[len(people):]
    had, out = test.y.to_numpy().astype(bool), {}
    for key, mask in ((EMPLOYED, employed_mask(test)), (EVERYONE, np.ones(len(had), dtype=bool))):
        met = local_check.measure(had[mask], {MODEL: ours[mask], NUMBER_AGE: with_age[mask]}, SHARES[MAIN]).met
        out[key] = [int(had[mask].sum()), int(met[MODEL].sum()), int(met[NUMBER_AGE].sum())]
    return out


def build(engine: Any, people: pd.DataFrame, test: Any) -> dict[str, Any]:
    """``people``: :func:`mortality.load`. ``test``: các hồ sơ BRFSS 2025 để dành (``training.load_splits``)."""
    risk, age = engine.predict_proba_frame(people[list(FEATURE_NAMES)]), people["age"].to_numpy(float)
    chosen = {mortality.WORKING_AGE: age < 65, mortality.EMPLOYED: people["working"].to_numpy(bool), mortality.EVERYONE: np.ones(len(people), dtype=bool), ELDER: age >= 65}
    return {"model": fingerprint(engine), "groups": {key: measure(people[mask].reset_index(drop=True), risk[mask]) for key, mask in chosen.items()},
            "price": price(engine, people, risk, test)}


def save(evidence: Mapping[str, Any], path: Path = EVIDENCE) -> Path:
    text = json.dumps({**evidence, "groups": nhanes._short(evidence["groups"])}, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text.replace('},"', '},\n"') + "\n", encoding="utf-8")
    return path


def stored(path: Path = EVIDENCE) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def differences(new: Mapping[str, Any], old: Mapping[str, Any]) -> list[str]:
    """Những chỗ tính lại khác kết quả đã ghi. Ba cách xếp có sẵn phải đúng gần từng người; mô hình học lại được lệch chút ít giữa các bản thư viện."""
    out = []
    for key, group in old["groups"].items():
        out += [f"trần, {GROUPS[key]}: {name}" for name in ("people", "cases") if new["groups"][key][name] != group[name]]
        for ranking, counts in group["found"].items():
            room = 1 if ranking in (MODEL, RISK_COUNT, AGE_ONLY) else 2 + round(0.02 * group["cases"])
            out += [f"trần, {GROUPS[key]}: {LABELS[ranking]}" for ours, saved in zip(new["groups"][key]["found"][ranking], counts) if abs(ours - saved) > room][:1]
    out += [f"trần, BRFSS 2025, {key}" for key, (cases, *counts) in old["price"].items()
            if new["price"][key][0] != cases or max(abs(ours - saved) for ours, saved in zip(new["price"][key][1:], counts)) > 2 + round(0.01 * cases)]
    return out


# --- Câu chữ, bảng và hình: đọc thẳng từ bằng chứng ---------------------------------------
def _points(value: Any) -> str:
    low, high = (vi_number(part * 100, 1) for part in value[1:])
    return f"{vi_number(value[0] * 100, 1)} ({low} đến {high})"


def lines(evidence: Mapping[str, Any]) -> list[str]:
    """Bảng in ra màn hình."""
    out = []
    for key, group in evidence["groups"].items():
        out.append(f"\n=== Trần của bộ câu hỏi, {GROUPS[key].lower()}: {so(group['cases'])} người {mortality.OUTCOMES[OUTCOME]} ===")
        for at, share in enumerate(SHARES):
            out.append(f"  Mời {pct(share, 0)} gặp: " + ", ".join(f"{label.lower()} {group['found'][ranking][at]}" for ranking, label in LABELS.items())
                       + "; " + ", ".join(f"{LABELS[ranking].lower()} hơn {LABELS[other].lower()} {_points(group['gain'][ranking][at])} điểm" for ranking, other in AGAINST.items()))
    return out


def table_markdown(evidence: Mapping[str, Any]) -> str:
    shown = [ranking for ranking in LABELS if ranking != TREES]
    rows = ["| Nhóm, mức mời | " + " | ".join(LABELS[ranking] for ranking in shown) + " | Học thẳng hơn phần mềm (điểm phần trăm) |", "|---|" + "---:|" * (len(shown) + 1)]
    for key, group in evidence["groups"].items():
        for at in range(len(SHARES)) if key == mortality.WORKING_AGE else (MAIN,):
            rows.append(f"| {GROUPS[key]}, {so(group['cases'])} ca, mời {pct(SHARES[at], 0)} | " + " | ".join(so(group["found"][ranking][at]) for ranking in shown)
                        + f" | {_points(group['gain'][CEILING][at])} |")
    return "\n".join(rows)


def near(evidence: Mapping[str, Any]) -> bool:
    """Phép so chính: ở tuổi lao động, mời 10%, học thẳng từ kết cục chưa hơn rõ phần mềm."""
    return evidence["groups"][mortality.WORKING_AGE]["gain"][CEILING][MAIN][1] <= 0


def _clear(value: Any) -> str:
    return "hơn rõ" if value[1] > 0 else "chưa rõ là hơn"


def _swap(price: Any) -> str:
    cases, ours, with_age = price
    return f"{vi_number(with_age / cases * 100, 0)} thay vì {vi_number(ours / cases * 100, 0)}"


def reading_markdown(evidence: Mapping[str, Any]) -> str:
    young, every, working, share = (evidence["groups"][mortality.WORKING_AGE], evidence["groups"][mortality.EVERYONE], evidence["groups"][mortality.EMPLOYED], pct(SHARES[MAIN], 0))
    found, gain, elder = young["found"], young["gain"], evidence["groups"][ELDER]["found"]
    better = [f"mời {pct(SHARES[at], 0)} thì hơn {_points(value)} điểm" for at, value in enumerate(gain[CEILING]) if at != MAIN and value[1] > 0]
    return "\n".join([
        f"- **Trong tuổi lao động, {'phần mềm gần sát trần' if near(evidence) else 'phần mềm chưa sát trần'}.** Mời {share}: học thẳng từ kết cục gặp {found[CEILING][MAIN]}, phần mềm gặp {found[MODEL][MAIN]} trên {so(young['cases'])} ca, "
        f"hơn {_points(gain[CEILING][MAIN])} điểm, {_clear(gain[CEILING][MAIN])}. Dạy bằng cây quyết định thì gặp {found[TREES][MAIN]}." + (f" Vẫn còn chỗ để tốt lên: {'; '.join(better)}." if better else ""),
        f"- **Đo huyết áp một lần thì thêm được ít.** Gặp {found[PRESSURE][MAIN]}, hơn trần của câu hỏi {_points(gain[PRESSURE][MAIN])} điểm.",
        f"- **Có nhiều người trên 65 tuổi thì chưa sát.** Mọi lứa tuổi: học thẳng gặp {so(every['found'][CEILING][MAIN])}, phần mềm gặp {so(every['found'][MODEL][MAIN])} trên {so(every['cases'])} ca. Người đang đi làm, có cả người trên 65 tuổi: "
        f"{working['found'][CEILING][MAIN]} và {working['found'][MODEL][MAIN]}. Chỗ thiếu là tuổi: giữ nguyên con số của phần mềm, chỉ học thêm phần cộng cho tuổi, thì gặp {so(every['found'][NUMBER_AGE][MAIN])} và {working['found'][NUMBER_AGE][MAIN]}.",
        f"- **Cộng thêm tuổi có cái giá của nó, nên chưa sửa mô hình.** Chấm lại trên BRFSS {config.TEST_YEAR}, mời {share}: cứ 100 người từng đột quỵ thì ở người đang đi làm gặp {_swap(evidence['price'][EMPLOYED])}; ở mọi người từ 18 tuổi gặp {_swap(evidence['price'][EVERYONE])}. "
        "Một bên là người còn sống sau đột quỵ, một bên là người về sau chết; muốn đổi thì phải dạy lại và đo lại mọi phép thử. Tới lúc đó, danh sách có cả người trẻ lẫn người trên 75 tuổi thì nên xem cả tuổi khi chọn.",
        f"- **Danh sách chỉ gồm người từ 65 tuổi thì phần mềm không kém hai cách kia.** Mời {share}: gặp {elder[MODEL][MAIN]}, đếm yếu tố nguy cơ {elder[RISK_COUNT][MAIN]}, xếp theo tuổi {elder[AGE_ONLY][MAIN]}; cộng thêm tuổi thì {elder[NUMBER_AGE][MAIN]}.",
    ])


def readme_line(evidence: Mapping[str, Any]) -> str:
    """Một dòng cho phần kỹ thuật của README."""
    young = evidence["groups"][mortality.WORKING_AGE]
    ours, top, more = (round(young["found"][ranking][MAIN] / young["cases"] * 100) for ranking in (MODEL, CEILING, PRESSURE))
    return (f"- **{'Gần sát trần của bộ câu hỏi' if near(evidence) else 'Chưa sát trần của bộ câu hỏi'}.** Người 20 đến 64 tuổi, mời {pct(SHARES[MAIN], 0)}: cứ 100 người về sau chết vì tim hoặc đột quỵ thì phần mềm gặp {ours}. "
            f"Dạy hẳn một mô hình bằng chính những người chết ấy, cùng đúng những câu hỏi này, cũng chỉ gặp {top}; thêm một lần đo huyết áp thì {more} "
            "([mục 8.6](docs/02_huan_luyen_va_kiem_dinh.md#86-còn-hơn-được-nữa-không)).")


def draw(evidence: Mapping[str, Any], path: Path = config.FIGURES_DIR / FIGURE) -> Path:
    """Năm thanh ngang, người 20 đến 64 tuổi, mời 10%: từ cách xếp đơn giản nhất tới trần, và thêm một lần đo huyết áp."""
    hot, soft, ground, scale, left = "#ff9b76", "#bcd5d7", "#06525c", 11.4, 470
    group = evidence["groups"][mortality.WORKING_AGE]
    shown = {AGE_ONLY: "Xếp theo tuổi", RISK_COUNT: "Đếm yếu tố nguy cơ", MODEL: "Phần mềm này", CEILING: "Trần của bộ câu hỏi", PRESSURE: "Thêm một lần đo huyết áp"}
    bold, share = ' font-weight="600"', pct(SHARES[MAIN], 0)
    words = "; ".join(f"{label.lower()} {group['found'][ranking][MAIN] / group['cases'] * 100:.0f}" for ranking, label in shown.items())
    lines_ = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1290 560" font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif" fill="{soft}">',
              f"<title>Người 20 đến 64 tuổi, mời {share}: cứ 100 người về sau chết vì tim hoặc đột quỵ thì gặp được: {words}.</title>", f'<rect width="1290" height="560" fill="{ground}"/>',
              f'<text x="56" y="68" font-size="26">Người 20 đến 64 tuổi, mời {share}: cứ 100 người về sau chết vì tim hoặc đột quỵ thì gặp được</text>']
    for row, (ranking, label) in enumerate(shown.items()):
        y, color = 112 + row * 76, hot if ranking == MODEL else soft
        value, low, high = (left + part * 100 * scale for part in mortality._wilson(group["found"][ranking][MAIN], group["cases"]))
        look = f'fill="{color}"' if ranking not in (CEILING, PRESSURE) else f'fill="{soft}" fill-opacity=".22" stroke="{soft}" stroke-width="2" stroke-dasharray="7 6"'
        lines_ += [f'<text x="56" y="{y + 36}" font-size="24"{bold}{" fill=" + chr(34) + "#fff" + chr(34) if ranking == MODEL else ""}>{label}</text>', f'<path d="M{left} {y}H{value:.1f}V{y + 54}H{left}Z" {look}/>',
                   f'<path d="M{value:.1f} {y + 27}H{high:.1f}" stroke="{color}" stroke-width="3"/>',
                   f'<path d="M{low:.1f} {y + 27}H{value:.1f}" stroke="{ground if ranking not in (CEILING, PRESSURE) else soft}" stroke-width="3"/>',
                   f'<text x="{high + 14:.0f}" y="{y + 39}" font-size="33"{bold} fill="{color}">{group["found"][ranking][MAIN] / group["cases"] * 100:.0f}</text>']
    lines_ += [f'<text x="56" y="526" font-size="20">Trần: học thẳng từ người về sau chết, cùng những câu hỏi đó. {so(group["cases"])} ca, người Hoa Kỳ. Vạch mảnh: khoảng tin cậy 95%.</text>', "</svg>", ""]
    path.write_text("\n".join(lines_), encoding="utf-8")
    return path
