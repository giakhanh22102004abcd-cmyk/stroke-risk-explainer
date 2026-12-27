"""Nếu người đi làm có tuổi, thuốc lá, huyết áp, cân nặng như người Việt thì cách xếp của mô hình còn hơn không?

Chưa có bộ dữ liệu mở nào ghi người Việt từng đột quỵ hay chưa kèm bệnh nền của từng người. Nhưng tỉ lệ các yếu tố nguy cơ ở Việt Nam thì
đã công bố, từ khảo sát STEPS 2021 của Bộ Y tế và Tổ chức Y tế Thế giới. Nên ở đây làm một phép **giả lập**: giữ người Mỹ, đổi trọng số của
từng người sao cho cả nhóm giống người Việt về các tỉ lệ đó, rồi chấm lại ba cách xếp.

Kế hoạch, viết xong lúc 09:23 ngày 27/12/2026, trước khi chạy lần nào:

* người đang đi làm, 25 đến 64 tuổi, trong BRFSS 2025: năm mô hình chưa từng học (67.615 người, 814 ca);
* đổi trọng số (raking) tới khi khớp mọi tỉ lệ trong :data:`TARGETS`: giới, nhóm tuổi, huyết áp cao và đái tháo đường (cả phần mắc cả
  hai), BMI, mỡ máu cao, thuốc lá; theo giới và theo tuổi chỗ nào bài báo có in. Không cắt trọng số; báo cỡ mẫu hiệu dụng;
* những ô mà một nơi ở Việt Nam thường không có thì để trống hoặc ghi "không": năm biến không khí, và trầm cảm;
* đúng luật đã chốt trong :mod:`local_check`: mời 10%, "hơn xếp theo tuổi" khi cận dưới của khoảng tin cậy 95% lớn hơn 0 (rút lại các vùng
  đô thị 1.000 lần), và chỉ kết luận khi có từ 100 ca hiệu dụng;
* báo cả hai con số, trước và sau khi đổi trọng số, dù đẹp hay xấu.

Phép này trả lời đúng một câu: thói quen và bệnh nền khác đi thì cách xếp có còn hơn không, **với giả định** mỗi yếu tố dẫn tới đột quỵ ở
người Việt cũng mạnh như ở người Mỹ. Nó không cho biết phần trăm nguy cơ có đúng với người Việt hay không, và không đổi ô "Đúng với người
Việt Nam: chưa đo".

    python scripts/12_vietnam.py            # tính (khoảng một phút), ghi models/vietnam_evidence.json
    python scripts/12_vietnam.py --check    # tính lại và so với kết quả đã ghi
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping

import numpy as np
import pandas as pd

from . import config, local_check
from .formatting import pct, so, vi_number
from .goal import AGE_ONLY, MODEL, RANKING_LABELS, RISK_COUNT, employed_mask, fingerprint
from .nhanes import _by_cluster, _range, _short
from .schema import ENVIRONMENT_FEATURES, FEATURE_NAMES

if TYPE_CHECKING:
    from .data import Split
    from .prediction_engine import PredictionEngine

EVIDENCE = config.MODELS_DIR / "vietnam_evidence.json"
AGES = {"25-34": (25, 35), "35-44": (35, 45), "45-54": (45, 55), "55-64": (55, 65)}
MEN, WOMEN = "Male", "Female"

SOURCES = {
    "trend": ("Vu và cộng sự, Front Public Health 2022;10:1045202", "https://doi.org/10.3389/fpubh.2022.1045202"),
    "both": ("Vu và cộng sự, BMC Public Health 2023;23:2419", "https://doi.org/10.1186/s12889-023-17383-z"),
    "smoke": ("Van Hoang và cộng sự, BMC Res Notes 2026;19 (số tháng 6)", "https://doi.org/10.1186/s13104-026-07909-0"),
    "former": ("Điều tra PGATS 2020, Asian Pac J Cancer Prev 2023;24:1701", "https://doi.org/10.31557/APJCP.2023.24.5.1701"),
    "bmi23": ("Khảo sát STEPS 2015 và 2021, Int J Public Health 2026", "https://doi.org/10.3389/ijph.2026.1609281"),
    "obese": ("Khảo sát STEPS 2009 và 2015, Lancet Reg Health West Pac 2023", "https://doi.org/10.1016/j.lanwpc.2023.100859"),
}

# Tỉ lệ phần trăm ở người Việt 25-64 tuổi, năm 2021 (bảng 1 đến 4 của bài "trend"; người mắc cả hai bệnh: bảng 1 của bài "both").
PRESSURE = {MEN: 36.75, WOMEN: 20.06, "25-34": 10.69, "35-44": 23.89, "45-54": 33.08, "55-64": 55.26}
SUGAR = {MEN: 7.85, WOMEN: 6.11, "25-34": 2.29, "35-44": 6.36, "45-54": 6.77, "55-64": 15.07}
BOTH = {MEN: 4.7, WOMEN: 3.2, "25-34": 1.0, "35-44": 2.1, "45-54": 3.9, "55-64": 11.0}
HEAVY = {MEN: 20.19, WOMEN: 20.94, "25-34": 20.06, "35-44": 18.89, "45-54": 21.56, "55-64": 22.51}
FAT = {MEN: 13.32, WOMEN: 17.88, "25-34": 9.04, "35-44": 11.42, "45-54": 19.58, "55-64": 26.64}
OVERALL = {"pressure": 28.33, "sugar": 6.96, "heavy": 20.57, "fat": 15.63}
SMOKES, SMOKED = {MEN: 48.0, WOMEN: 1.0}, {MEN: 10.7, WOMEN: 1.2}          # đang hút: STEPS 2021, 18-69 tuổi; đã bỏ: PGATS 2020, từ 15 tuổi
OVER_23, OBESE = 38.68, 1.7                                                # BMI từ 23: STEPS 2021, từ 18 tuổi; từ 30: STEPS 2015


def implied_shares() -> dict[str, float]:
    """Phần của mỗi giới, mỗi nhóm tuổi. Bài báo không in, nhưng tỉ lệ chung là trung bình có trọng số của các nhóm, nên suy ngược được."""
    from scipy.optimize import nnls

    rows = [(PRESSURE, "pressure"), (SUGAR, "sugar"), (HEAVY, "heavy"), (FAT, "fat")]
    shares: dict[str, float] = {}
    for names in ((MEN, WOMEN), tuple(AGES)):
        left = np.array([[table[name] for name in names] for table, _ in rows] + [[100.0] * len(names)])
        found, _ = nnls(left, np.array([OVERALL[key] for _, key in rows] + [100.0]))
        shares.update(zip(names, found / found.sum()))
    return shares


def _cells(people: pd.DataFrame) -> dict[str, np.ndarray]:
    """Mỗi người thuộc ô nào, ở từng yếu tố."""
    age, bmi = people["age"].to_numpy(), people["bmi"].to_numpy(dtype=float)
    sick = people["hypertension"].to_numpy() == 1
    return {"gender": people["gender"].to_numpy(dtype=str), "age": np.select([(age >= low) & (age < high) for low, high in AGES.values()], list(AGES), ""),
            "disease": sick * 2 + (people["diabetes"].to_numpy(dtype=str) == "yes"), "heavy": (bmi >= 25).astype(int), "weight": np.digitize(bmi, (23, 25, 30)),
            "fat": (people["high_cholesterol"].to_numpy(dtype=str) == "yes").astype(int),
            "smoke": np.select([people["smoking_status"].to_numpy(dtype=str) == "smokes", people["smoking_status"].to_numpy(dtype=str) == "formerly smoked"], [2, 1], 0)}


def targets() -> list[tuple[tuple[str, ...], dict[tuple[Any, ...], float]]]:
    """Các bảng tỉ lệ phải khớp: (yếu tố nào, {ô: phần của cả nhóm}). Mỗi bảng cộng lại bằng 1."""
    share, tables = implied_shares(), []
    for axis, names in (("gender", (MEN, WOMEN)), ("age", tuple(AGES))):
        for key, split in (("disease", lambda n: {3: BOTH[n], 2: PRESSURE[n] - BOTH[n], 1: SUGAR[n] - BOTH[n]}), ("heavy", lambda n: {1: HEAVY[n]}), ("fat", lambda n: {1: FAT[n]}),
                           ("smoke", (lambda n: {2: SMOKES[n], 1: SMOKED[n]}) if axis == "gender" else None)):
            if split is not None:
                tables.append(((axis, key), {(name, cell): share[name] * value / 100 for name in names for cell, value in {**split(name), 0: 100 - sum(split(name).values())}.items()}))
    whole = OVERALL["heavy"]
    tables.append((("weight",), {(3,): OBESE / 100, (2,): (whole - OBESE) / 100, (1,): (OVER_23 - whole) / 100, (0,): 1 - OVER_23 / 100}))
    return tables


def rake(people: pd.DataFrame, rounds: int = 2_000, close: float = 5e-4) -> np.ndarray:
    """Trọng số (trung bình bằng 1) để cả nhóm khớp mọi bảng của :func:`targets`: lần lượt kéo từng bảng cho khớp tới khi không ô nào còn lệch
    quá 0,05 điểm phần trăm. Không khớp hơn được nữa, vì các con số in trong bài đã làm tròn."""
    cells, plan = _cells(people), []
    kinds = np.column_stack([np.unique(values, return_inverse=True)[1] for values in cells.values()])
    _, first, who, count = np.unique(kinds, axis=0, return_index=True, return_inverse=True, return_counts=True)   # giống nhau ở mọi yếu tố thì cùng trọng số
    cells, weight = {name: values[first] for name, values in cells.items()}, count.astype(float)
    for names, wanted in targets():
        keys = list(wanted)
        plan.append((np.select([np.logical_and.reduce([cells[name] == part for name, part in zip(names, key)]) for key in keys], range(len(keys)), -1), np.array([wanted[key] for key in keys])))
    assert all((where >= 0).all() for where, _ in plan), "có người không thuộc ô nào"
    for _ in range(rounds):
        worst = 0.0
        for where, wanted in plan:
            now = np.bincount(where, weight, len(wanted)) / weight.sum()
            worst = max(worst, float(np.abs(now - wanted).max()))
            weight = weight * (wanted / now)[where]
        if worst < close:
            return (weight / count)[who.ravel()] * (len(people) / weight.sum())
    raise RuntimeError(f"chưa khớp sau {rounds} vòng, còn lệch {worst:.5f}")


def effective(weight: np.ndarray) -> float:
    """Cỡ mẫu hiệu dụng (Kish): bấy nhiêu người trọng số bằng nhau thì cho cùng độ chắc chắn."""
    return float(weight.sum() ** 2 / (weight**2).sum())


def like_vietnam(split: "Split") -> pd.DataFrame:
    """Người đang đi làm 25-64 tuổi, với những ô mà một nơi ở Việt Nam có trong tay."""
    chosen = employed_mask(split) & split.X["age"].between(25, 64).to_numpy()
    frame = split.X[chosen].reset_index(drop=True).assign(**dict.fromkeys(ENVIRONMENT_FEATURES, np.nan), depression=0)
    return frame.assign(stroke=split.y[chosen].to_numpy(), cluster=split.groups[chosen], cycle="BRFSS 2025")


def _profile(people: pd.DataFrame, weight: np.ndarray) -> dict[str, float]:
    cells, total = _cells(people), weight.sum()
    share = lambda mask: float((weight * mask).sum() / total)  # noqa: E731
    men = cells["gender"] == MEN
    return {"men": share(men), "age_55": share(cells["age"] == "55-64"), "pressure": share(cells["disease"] >= 2), "sugar": share(cells["disease"] % 2 == 1), "fat": share(cells["fat"] == 1),
            "bmi_25": share(cells["heavy"] == 1), "bmi_30": share(cells["weight"] == 3), "smokes_men": float((weight * men * (cells["smoke"] == 2)).sum() / (weight * men).sum()),
            "smokes_women": float((weight * ~men * (cells["smoke"] == 2)).sum() / (weight * ~men).sum())}


def build(engine: "PredictionEngine", test: "Split") -> dict[str, Any]:
    people = like_vietnam(test)
    risk = engine.predict_proba_frame(people[list(FEATURE_NAMES)])
    had, lists = people["stroke"].to_numpy() == 1, []
    lists.append((had, local_check.rankings(people[list(FEATURE_NAMES)], risk), risk))
    groups = {}
    for name, weight in (("us", np.ones(len(people))), ("vn", rake(people))):
        groups[name] = {"effective": effective(weight), "effective_cases": effective(weight[had]), "had": float((weight * had).sum() / weight.sum()), "profile": _profile(people, weight),
                        "result": _by_cluster(people.assign(weight=weight), lists, weighted=True)}
    return {"model": fingerprint(engine), "people": len(people), "cases": int(had.sum()), "groups": groups}


AHEAD = "hơn xếp theo tuổi"


def conclusion(evidence: Mapping[str, Any]) -> str:
    group = evidence["groups"]["vn"]
    if group["effective_cases"] < local_check.ENOUGH:
        return "chưa đủ ca để kết luận"
    return AHEAD if group["result"]["gain_age"][1] > 0 else "chưa rõ là hơn xếp theo tuổi"


def table_markdown(evidence: Mapping[str, Any]) -> str:
    """Bảng của mục 8.4 trong tài liệu: cùng những người đó, trước và sau khi đổi trọng số."""
    before, after = evidence["groups"]["us"], evidence["groups"]["vn"]
    row = lambda name, read: f"| {name} | {read(before)} | {read(after)} |"  # noqa: E731
    of = lambda *keys: lambda group: "; ".join(pct(group["profile"][key], 1) for key in keys)  # noqa: E731
    found = lambda key, digits=1: lambda group: _range([value * 100 for value in group["result"][key]], digits)  # noqa: E731
    return "\n".join([
        "| | Người Mỹ đang đi làm, 25 đến 64 tuổi | Cũng những người đó, tỉ lệ đổi cho giống người Việt |", "|---|---:|---:|",
        row("Nam", of("men")), row("Từ 55 tuổi", of("age_55")), row("Huyết áp cao", of("pressure")), row("Đái tháo đường", of("sugar")), row("Mỡ máu cao", of("fat")),
        row("BMI từ 25; từ 30", of("bmi_25", "bmi_30")), row("Đang hút thuốc: nam; nữ", of("smokes_men", "smokes_women")),
        row("Cỡ mẫu hiệu dụng: người; ca", lambda group: f"{so(round(group['effective']))}; {so(round(group['effective_cases']))}"),
        *(row(f"Gặp khi mời 10%, trên 100 ca: {label.lower()}", found(f"found_{key}")) for key, label in RANKING_LABELS.items()),
        row("Hơn xếp theo tuổi (điểm phần trăm)", found("gain_age")), row("Hơn đếm yếu tố nguy cơ (điểm phần trăm)", found("gain_count")),
        row("AUC của mô hình", lambda group: _range(group["result"]["auc"], 3))])


def lines(evidence: Mapping[str, Any]) -> list[str]:
    out = [f"{evidence['people']} người, {evidence['cases']} ca"]
    for name, group in evidence["groups"].items():
        found = {key: group["result"][f"found_{key}"] for key in RANKING_LABELS}
        out.append(f"{name}: hiệu dụng {group['effective']:.0f} người, {group['effective_cases']:.0f} ca | " + ", ".join(f"{key} {value[0]:.3f} ({value[1]:.3f}-{value[2]:.3f})" for key, value in found.items())
                   + f" | hơn tuổi {group['result']['gain_age']} | hơn đếm {group['result']['gain_count']} | AUC {group['result']['auc']}")
        out.append("   " + ", ".join(f"{key} {value:.3f}" for key, value in group["profile"].items()))
    return [*out, f"Kết luận: {conclusion(evidence)}"]


def save(evidence: Mapping[str, Any], path: Path = EVIDENCE) -> Path:
    path.write_text(json.dumps({**evidence, "groups": _short(evidence["groups"])}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return path


def stored(path: Path = EVIDENCE) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def differences(new: Mapping[str, Any], old: Mapping[str, Any], room: float = 0.002) -> list[str]:
    """Chỗ nào của lần tính lại lệch khỏi kết quả đã ghi quá ``room``."""
    wrong = [key for key in ("people", "cases") if new[key] != old[key]]
    for name, group in old["groups"].items():
        for key in (MODEL, RISK_COUNT, AGE_ONLY):
            if abs(new["groups"][name]["result"][f"found_{key}"][0] - group["result"][f"found_{key}"][0]) > room:
                wrong.append(f"{name}, {key}")
    return wrong
