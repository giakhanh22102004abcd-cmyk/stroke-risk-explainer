"""Thử mô hình trên một khảo sát nó chưa từng thấy: NHANES của CDC Hoa Kỳ, 2011 đến tháng 3/2020.

Mô hình học từ BRFSS, một khảo sát hỏi qua điện thoại. NHANES gặp từng người, cân đo tại phòng khám lưu động, hỏi bằng bộ câu hỏi khác,
và từ năm 2011 cố ý mời nhiều người gốc Á hơn. Mô hình đứng được ở đây thì nó không chỉ thuộc lòng một khảo sát.

Kế hoạch, viết xong lúc 08:07 ngày 27/12/2026, trước khi chạy lần nào:

* không dạy lại, không chỉnh lại gì; năm biến không khí để trống vì NHANES công khai không cho biết nơi ở;
* người từ 20 tuổi trả lời câu MCQ160F (từng được báo là bị đột quỵ) và đủ các câu bệnh nền mà BRFSS cũng bắt buộc;
* phép thử chính là người đang đi làm, dùng đúng luật đã chốt trong :mod:`local_check`: mỗi đợt khảo sát là một danh sách, mời 10% mỗi
  danh sách, từ 100 ca mới kết luận, "hơn xếp theo tuổi" khi cận dưới của khoảng tin cậy 95% lớn hơn 0;
* báo thêm, dù đẹp hay xấu: mọi người từ 20 tuổi, và riêng người gốc Á.

Phép thử thêm, viết lúc 08:19 cùng ngày. Khi đó đã thấy kết quả NHANES (51 ca gốc Á, chưa đủ 100 để kết luận) và BRFSS 2025, nhưng chưa
ai xem người gốc Á trong ba năm BRFSS 2019, 2021, 2023:

* gộp người gốc Á của cả hai khảo sát, mỗi năm hay mỗi đợt là một danh sách, vẫn đúng luật trên; báo cả nhóm mọi người lẫn nhóm đi làm;
* ba năm đó mô hình đã học, nên lấy con số của lượt kiểm định chéo, lúc nó chưa thấy vùng đô thị của người đó;
* đây là người gốc Á ở Hoa Kỳ. Kết quả ra sao cũng không đổi ô "Đúng với người Việt Nam: chưa đo".

Số liệu của CDC là của công chúng. Ở đây đọc bản sao từng bảng do Đại học Harvard giữ trên GitHub, ghim đúng một lần chụp và kiểm bằng
SHA-256; :data:`CODEBOOK` là số người trả lời "có" từng bị đột quỵ in trong sổ mã của CDC, để biết bản sao không lệch bản gốc.

    python scripts/11_nhanes.py            # tải (4 MB), tính (khoảng hai phút), ghi models/nhanes_evidence.json và hình của README
    python scripts/11_nhanes.py --check    # tính lại và so với kết quả đã ghi
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping

import numpy as np
import pandas as pd

from . import config, local_check
from .formatting import pct, so, vi_number
from .goal import AGE_ONLY, MODEL, RANKING_LABELS, RISK_COUNT, employed_mask, fingerprint
from .schema import ENVIRONMENT_FEATURES, FEATURE_NAMES, coerce_frame

if TYPE_CHECKING:
    from .data import Split
    from .prediction_engine import PredictionEngine

SNAPSHOT = "72658eb15dc186d383c6be17fbba3b028ae24123"
MIRROR = f"https://raw.githubusercontent.com/ccb-hms/nhanes-data/{SNAPSHOT}/Data"
CDC = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public"
RAW = config.PROJECT_ROOT / "data" / "raw" / "nhanes"
EVIDENCE = config.MODELS_DIR / "nhanes_evidence.json"

CYCLES = {"2011-2012": "{}_G", "2013-2014": "{}_H", "2015-2016": "{}_I", "2017-3/2020": "P_{}"}
TABLES = ("DEMO", "MCQ", "BPQ", "DIQ", "SMQ", "KIQ_U", "DPQ", "PAQ", "ALQ", "BMX", "OCQ")
DIGEST = "9b0f3d201c4f0b82dd7ae4481b56d5649d8339e7092cf45f40f4cfa34d9568c0"  # SHA-256 của cả 44 bảng, theo thứ tự trên
CODEBOOK = {"2015-2016": 209, "2017-3/2020": 487}        # số người trả lời "có" câu MCQ160F, theo sổ mã MCQ_I và P_MCQ của CDC
ASIAN, WORKING, BRFSS_ASIAN = 6, (1, 2), 4               # RIDRETH3 và _RACE: gốc Á, không gốc Hispanic; OCD150: đang có việc làm

EMPLOYED, EVERYONE, ASIAN_EMPLOYED, ASIAN_ALL = "employed", "all", "asian_employed", "asian_all"
BOTH_ALL, BOTH_EMPLOYED = "asian_all_both", "asian_employed_both"
GROUPS = {EMPLOYED: "NHANES: người đang đi làm", EVERYONE: "NHANES: mọi người từ 20 tuổi", ASIAN_EMPLOYED: "NHANES: người gốc Á đang đi làm",
          ASIAN_ALL: "NHANES: người gốc Á từ 20 tuổi", BOTH_ALL: "Cả hai khảo sát: người gốc Á", BOTH_EMPLOYED: "Cả hai khảo sát: người gốc Á đang đi làm"}

# BRFSS gọi là uống nhiều khi nam trên 14, nữ trên 7 ly mỗi tuần; hai khảo sát cùng tính một ly là 14 g cồn.
_HEAVY = {"Male": 14, "Female": 7}
_PER_WEEK = {0: 0, 1: 7, 2: 6, 3: 3.5, 4: 2, 5: 1, 6: 2.5 * 12 / 52, 7: 12 / 52, 8: 9 / 52, 9: 4.5 / 52, 10: 1.5 / 52}       # mã của ALQ121


# --- Tải và kiểm -------------------------------------------------------------------
def names() -> list[str]:
    return [pattern.format(table) for pattern in CYCLES.values() for table in TABLES]


def fetch(folder: Path = RAW) -> Path:
    """Tải những bảng còn thiếu rồi kiểm mã băm của cả bộ."""
    folder.mkdir(parents=True, exist_ok=True)
    whole = hashlib.sha256()
    for name in names():
        path = folder / f"{name}.csv.xz"
        if not path.exists():
            with urllib.request.urlopen(f"{MIRROR}/{name}.csv.xz", timeout=60) as answer:
                path.write_bytes(answer.read())
        whole.update(path.read_bytes())
    if whole.hexdigest() != DIGEST:
        raise ValueError(f"Bảng NHANES trong {folder} không đúng bản đã dùng. Xoá thư mục đó rồi chạy lại.")
    return folder


# --- NHANES -> hồ sơ của mô hình ------------------------------------------------------
def _yes(series: pd.Series) -> pd.Series:
    """1 = có, 2 = không, còn lại (từ chối, không biết, trống) = thiếu."""
    return series.map({1.0: 1.0, 2.0: 0.0})


def _any(raw: pd.DataFrame, *columns: str) -> pd.Series:
    """Có nếu một câu là "có"; không nếu mọi câu có hỏi đều là "không"."""
    asked = pd.concat([_yes(raw[name]) for name in columns if name in raw], axis=1)
    return asked.max(axis=1).where((asked.max(axis=1) == 1) | asked.notna().all(axis=1))


def _drinks_per_week(raw: pd.DataFrame) -> pd.Series:
    """Số ly mỗi tuần. Người chưa từng uống, hoặc 12 tháng qua không uống, là 0."""
    each = raw["ALQ130"].where(raw["ALQ130"] <= 15)
    if "ALQ121" in raw:                                                  # từ 2017 hỏi bằng mười một mức
        days, never = raw["ALQ121"].map(_PER_WEEK), raw["ALQ111"] == 2
    else:
        unit = raw["ALQ120U"].map({1.0: 1.0, 2.0: 12 / 52, 3.0: 1 / 52})
        days = (raw["ALQ120Q"].where(raw["ALQ120Q"] <= 366) * unit).mask(raw["ALQ120Q"] == 0, 0)
        never = (raw["ALQ110"] == 2) & (raw["ALQ101"] != 1)
    return (days * each).mask((days == 0) | never, 0)


def read_cycle(tables: Mapping[str, pd.DataFrame]) -> pd.DataFrame:
    """Một đợt khảo sát -> mỗi người một dòng: 19 thông tin của mô hình, cộng ``stroke``, ``working``, ``asian``, ``weight``, ``cluster``, ``seqn``."""
    raw = tables["DEMO"]
    for name in TABLES[1:]:
        extra = [column for column in tables[name].columns if column == "SEQN" or column not in raw.columns]
        raw = raw.merge(tables[name][extra], on="SEQN", how="left")
    gender = raw["RIAGENDR"].map({1.0: "Male", 2.0: "Female"})
    feeling = raw[[f"DPQ0{item}0" for item in range(1, 10)]]
    feeling = feeling.where(feeling <= 3)
    weekly = _drinks_per_week(raw)
    smoked, now = raw["SMQ020"], raw["SMQ040"]
    active = pd.concat([_yes(raw["PAQ650"]), _yes(raw["PAQ665"])], axis=1)
    out = pd.DataFrame({
        "age": raw["RIDAGEYR"], "gender": gender, "bmi": raw["BMXBMI"].mask(raw["RIDEXPRG"] == 1),        # đang mang thai thì không tính BMI
        "hypertension": _yes(raw["BPQ020"]),
        "high_cholesterol": raw["BPQ080"].map({1.0: "yes", 2.0: "no"}).fillna("Unknown"),
        "diabetes": raw["DIQ010"].map({1.0: "yes", 2.0: "no", 3.0: "prediabetes"}),
        "heart_attack": _yes(raw["MCQ160E"]), "coronary_disease": _any(raw, "MCQ160C", "MCQ160D"),        # BRFSS hỏi chung hai bệnh này
        "kidney_disease": _yes(raw["KIQ022"]), "copd": _any(raw, "MCQ160G", "MCQ160K", "MCQ160O", "MCQ160P"),
        # BRFSS hỏi "từng được chẩn đoán trầm cảm"; NHANES không hỏi câu đó, chỉ có thang PHQ-9 của hai tuần gần nhất. Từ 10 điểm coi là có.
        "depression": (feeling.sum(axis=1) >= 10).astype(float),
        "smoking_status": np.select([now.isin((1, 2)), (smoked == 1) & (now == 3), smoked == 2], ["smokes", "formerly smoked", "never smoked"], "Unknown"),
        "heavy_drinking": np.where(weekly.isna() | gender.isna(), "Unknown", np.where(weekly > gender.map(_HEAVY), "yes", "no")),
        "physical_activity": np.select([active.max(axis=1) == 1, active.notna().all(axis=1)], ["yes", "no"], "Unknown"),
        "stroke": _yes(raw["MCQ160F"]), "working": raw["OCD150"].isin(WORKING), "asian": raw["RIDRETH3"] == ASIAN,
        "weight": raw["WTINT2YR"] * 2 if "WTINT2YR" in raw else raw["WTINTPRP"] * 3.2,                    # đợt cuối dài 3,2 năm
        "cluster": raw["SDMVSTRA"] * 10 + raw["SDMVPSU"], "seqn": raw["SEQN"],
    })
    needed = ["stroke", "gender", "hypertension", "diabetes", "heart_attack", "coronary_disease", "kidney_disease", "copd"]
    return out[out["age"] >= 20].dropna(subset=needed).reset_index(drop=True)


def load(folder: Path = RAW) -> pd.DataFrame:
    """Bốn đợt khảo sát, ghi thêm ``cycle``."""
    parts = []
    for cycle, pattern in CYCLES.items():
        tables = {name: pd.read_csv(folder / f"{pattern.format(name)}.csv.xz") for name in TABLES}
        strokes = int((tables["MCQ"]["MCQ160F"] == 1).sum())
        if strokes != CODEBOOK.get(cycle, strokes):
            raise ValueError(f"Đợt {cycle} có {strokes} người từng đột quỵ, sổ mã của CDC ghi {CODEBOOK[cycle]}.")
        parts.append(read_cycle(tables).assign(cycle=cycle))
    people = pd.concat(parts, ignore_index=True)
    profiles = people.assign(**{name: np.nan for name in ENVIRONMENT_FEATURES})[list(FEATURE_NAMES)]
    people[list(FEATURE_NAMES)] = coerce_frame(profiles)
    return people


# --- Phép thử ------------------------------------------------------------------------
def brfss_asian(split: "Split", risk: np.ndarray) -> pd.DataFrame:
    """Người gốc Á của BRFSS, cùng dạng bảng với :func:`load`; mỗi năm là một danh sách, cụm là vùng đô thị."""
    chosen = split.extra["x_race"].to_numpy() == BRFSS_ASIAN
    frame = split.X[chosen].reset_index(drop=True)
    return frame.assign(stroke=split.y[chosen].to_numpy(), working=employed_mask(split)[chosen], weight=1.0, cluster=split.groups[chosen],
                        cycle=[f"BRFSS {year}" for year in split.year[chosen]], risk=risk[chosen])


def _measure(people: pd.DataFrame, risk: np.ndarray, weighted: bool = True) -> dict[str, Any]:
    """Một nhóm người: phân biệt, hiệu chuẩn, và mời 5 đến 30% mỗi đợt khảo sát thì gặp bao nhiêu người từng đột quỵ."""
    lists = []
    for cycle in dict.fromkeys(people["cycle"]):
        chosen = (people["cycle"] == cycle).to_numpy()
        lists.append((people["stroke"].to_numpy()[chosen] == 1, local_check.rankings(people.loc[chosen, list(FEATURE_NAMES)].reset_index(drop=True), risk[chosen]), risk[chosen]))
    had = people["stroke"].to_numpy() == 1
    result: dict[str, Any] = {
        "people": len(people), "cases": int(had.sum()), "per_cycle": [[int(len(had_)), int(had_.sum())] for had_, _, _ in lists],
        "observed": float(had.mean()), "expected": float(risk.mean()),
        "auc": {key: list(local_check.auc([(had_, scores[key]) for had_, scores, _ in lists])) for key in RANKING_LABELS}, "invite": {}}
    for share in local_check.SHARES:
        outcome = local_check.pool([local_check.measure(had_, scores, share) for had_, scores, _ in lists])
        result["invite"][f"{share:g}"] = {"found": {key: outcome.found(key) for key in RANKING_LABELS}, "verdict": outcome.verdict,
                                          "gain_age": list(outcome.gain(AGE_ONLY)), "gain_count": list(outcome.gain(RISK_COUNT))}
    # Người cùng một cụm khảo sát không độc lập, và NHANES mời một số nhóm nhiều hơn tỉ lệ dân số: tính lại theo cụm, và theo trọng số.
    result["clustered"] = _by_cluster(people, lists, weighted=False)
    if weighted:                                                         # trọng số của hai khảo sát khác nhau thì không gộp được
        result["weighted"] = _by_cluster(people, lists, weighted=True)
    return result


def _weighted_auc(cases: np.ndarray, score: np.ndarray, weight: np.ndarray) -> float:
    order = np.argsort(score, kind="stable")
    cases, weight = cases[order], weight[order]
    below = np.cumsum(np.where(cases, 0.0, weight))
    ours = np.where(cases, weight, 0.0)
    return float((ours * below).sum() / (ours.sum() * below[-1])) if ours.any() and below[-1] else float("nan")


def _by_cluster(people: pd.DataFrame, lists: Any, weighted: bool, rounds: int = 1_000, seed: int = config.RANDOM_STATE) -> dict[str, list[float]]:
    """AUC và phần hơn ở mức mời 10%, khoảng tin cậy 95% bằng cách rút lại các cụm khảo sát trong từng đợt."""
    rng, share, draws, parts = np.random.default_rng(seed), local_check.SHARE, [], []
    for cycle, (had, scores, _) in zip(dict.fromkeys(people["cycle"]), lists):
        chosen = (people["cycle"] == cycle).to_numpy()
        _, cluster = np.unique(people.loc[chosen, "cluster"], return_inverse=True)
        parts.append((had, scores, cluster, people.loc[chosen, "weight"].to_numpy(dtype=float) if weighted else np.ones(int(chosen.sum()))))
    for turn in range(rounds + 1):                                       # lượt đầu giữ nguyên mọi cụm: đó là ước lượng điểm
        pairs, areas, cases, found = [], {key: [] for key in RANKING_LABELS}, 0.0, dict.fromkeys(RANKING_LABELS, 0.0)
        for had, scores, cluster, weight in parts:
            size = cluster.max() + 1
            now = weight * (np.bincount(rng.integers(0, size, size), minlength=size)[cluster] if turn else 1.0)
            pairs.append((now * had).sum() * (now * ~had).sum())
            cases += (now * had).sum()
            for key, score in scores.items():
                areas[key].append(_weighted_auc(had, score, now) if pairs[-1] else 0.0)
                order = np.argsort(-score, kind="stable")
                found[key] += (now[order] * had[order])[np.cumsum(now[order]) <= share * now.sum()].sum()
        if not sum(pairs):                                               # nhóm quá ít ca: lượt rút này không trúng ca nào
            draws.append([np.nan] * 8)
            continue
        auc = {key: float(np.average(areas[key], weights=pairs)) for key in RANKING_LABELS}
        draws.append([auc[MODEL], auc[MODEL] - auc[AGE_ONLY], auc[MODEL] - auc[RISK_COUNT],
                      (found[MODEL] - found[AGE_ONLY]) / cases, (found[MODEL] - found[RISK_COUNT]) / cases,
                      *(found[key] / cases for key in RANKING_LABELS)])
    table = np.array(draws)
    low, high = np.nanpercentile(table[1:], [2.5, 97.5], axis=0)
    return {key: [float(table[0, at]), float(low[at]), float(high[at])]
            for at, key in enumerate(("auc", "auc_over_age", "auc_over_count", "gain_age", "gain_count", *(f"found_{key}" for key in RANKING_LABELS)))}


def build(engine: "PredictionEngine", people: pd.DataFrame, dev: "Split", test: "Split", oof: np.ndarray) -> dict[str, Any]:
    """``people``: :func:`load`; ``oof``: con số ngoài fold của ``dev`` (:func:`stroke_advisor.goal.rebuild_oof`)."""
    risk = engine.predict_proba_frame(people[list(FEATURE_NAMES)])
    working, asian = people["working"].to_numpy(), people["asian"].to_numpy()
    chosen = {EMPLOYED: working, EVERYONE: np.ones(len(people), dtype=bool), ASIAN_EMPLOYED: working & asian, ASIAN_ALL: asian}
    groups = {key: _measure(people[mask].reset_index(drop=True), risk[mask]) for key, mask in chosen.items()}
    both = pd.concat([brfss_asian(dev, oof), brfss_asian(test, engine.predict_proba_frame(test.X)), people.assign(risk=risk)[asian]], ignore_index=True)
    for key, mask in ((BOTH_ALL, np.ones(len(both), dtype=bool)), (BOTH_EMPLOYED, both["working"].to_numpy())):
        group = both[mask].reset_index(drop=True)
        groups[key] = _measure(group, group["risk"].to_numpy(), weighted=False)
    return {"model": fingerprint(engine), "snapshot": SNAPSHOT, "groups": groups}


def _short(value: Any) -> Any:
    """Số thập phân ghi năm chữ số: đủ cho mọi con số đã công bố, và tệp nhẹ."""
    if isinstance(value, dict):
        return {key: _short(item) for key, item in value.items()}
    return [_short(item) for item in value] if isinstance(value, (list, tuple)) else round(value, 5) if isinstance(value, float) else value


def save(evidence: Mapping[str, Any], path: Path = EVIDENCE) -> Path:
    text = json.dumps({**evidence, "groups": _short(evidence["groups"])}, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text.replace('},"', '},\n"') + "\n", encoding="utf-8")                  # mỗi khối một dòng
    return path


def stored(path: Path = EVIDENCE) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def lines(evidence: Mapping[str, Any]) -> list[str]:
    """Bảng in ra màn hình."""
    out = []
    for key, label in GROUPS.items():
        group = evidence["groups"][key]
        out += [f"\n=== {label}: {so(group['people'])} người, {so(group['cases'])} người từng đột quỵ ===",
                f"Con số trung bình {pct(group['expected'], 2)}, thật {pct(group['observed'], 2)}",
                "AUC " + ", ".join(f"{RANKING_LABELS[ranking].lower()} {_range(group['auc'][ranking], 3)}" for ranking in RANKING_LABELS)]
        for share, item in group["invite"].items():
            out.append(f"Mời {pct(float(share), 0)}: " + ", ".join(f"{RANKING_LABELS[ranking].lower()} {item['found'][ranking]}" for ranking in RANKING_LABELS)
                       + f"; hơn xếp theo tuổi {_range([v * 100 for v in item['gain_age']], 1)} điểm, hơn đếm yếu tố {_range([v * 100 for v in item['gain_count']], 1)} điểm")
        out.append("Từng danh sách (người, ca): " + "; ".join(f"{so(size)}, {cases}" for size, cases in group["per_cycle"]))
        for name, title in (("clustered", "Tính theo cụm khảo sát"), ("weighted", "Có trọng số khảo sát")):
            if name not in group:
                continue
            item = group[name]
            out.append(f"{title}: AUC {_range(item['auc'], 3)}, hơn tuổi {_range(item['auc_over_age'], 3)}; mời 10% hơn tuổi {_range([v * 100 for v in item['gain_age']], 1)} điểm")
    return out


# --- README, tài liệu và hình: đọc thẳng từ bằng chứng -----------------------------------
FIGURE = "26_second_survey.svg"


def readme_section(evidence: Mapping[str, Any]) -> str:
    """Một mục của README: câu chốt là tiêu đề, một hình, một câu kết quả. Nhóm nào chưa hơn rõ thì câu chữ nói đúng như vậy."""
    from . import vietnam

    share, page = pct(local_check.SHARE, 0), "docs/02_huan_luyen_va_kiem_dinh.md"
    ahead = [evidence["groups"][key]["invite"][f"{local_check.SHARE:g}"]["verdict"] == local_check.AHEAD for key in (EMPLOYED, BOTH_EMPLOYED)]
    title = "Đổi khảo sát, xét riêng người gốc Á: " + ("vẫn hơn" if all(ahead) else "chưa rõ còn hơn không")
    alike = vietnam.EVIDENCE.is_file() and vietnam.conclusion(vietnam.stored()) == vietnam.AHEAD and vietnam.stored()["model"] == evidence["model"]
    imagined = f", và khi [giả lập bệnh nền người Việt]({page}#84-giả-lập-bệnh-nền-và-thuốc-lá-như-người-việt)" if alike else ""
    told = (f"Mời {share} vẫn gặp nhiều người từng đột quỵ hơn xếp theo tuổi: ở khảo sát NHANES, ở người gốc Á tại Hoa Kỳ{imagined}." if all(ahead)
            else f"Mời {share}: ở khảo sát NHANES thì {'vẫn hơn' if ahead[0] else 'chưa rõ'}, ở người gốc Á tại Hoa Kỳ thì {'vẫn hơn' if ahead[1] else 'chưa rõ'}.")
    picture = "; ".join(f"{label}: phần mềm {_of_hundred(evidence, key, MODEL)}, đếm yếu tố nguy cơ {_of_hundred(evidence, key, RISK_COUNT)}, xếp theo tuổi {_of_hundred(evidence, key, AGE_ONLY)}"
                        for key, label in ((EMPLOYED, "NHANES"), (BOTH_EMPLOYED, "người gốc Á")))
    return (f"## {title}\n\n![Mời {share} thì cứ 100 người từng đột quỵ gặp được mấy người. {picture}](reports/figures/{FIGURE})\n\n"
            f"{told} Chưa phải dữ liệu Việt Nam. [Cách thử]({page}#83-thử-trên-khảo-sát-khác-và-riêng-người-gốc-á)")


def nearest(model: Mapping[str, Any]) -> dict[str, int]:
    """Bằng chứng gần người Việt nhất hiện có: người gốc Á đang đi làm ở Hoa Kỳ, mỗi cách xếp gặp mấy người trong 100 ca. Trống khi kết quả đã ghi
    không phải của mô hình này, hoặc theo luật thì chưa hơn rõ."""
    evidence = stored() if EVIDENCE.is_file() else None
    if evidence is None or evidence["model"] != dict(model) or evidence["groups"][BOTH_EMPLOYED]["invite"][f"{local_check.SHARE:g}"]["verdict"] != local_check.AHEAD:
        return {}
    return {ranking: _of_hundred(evidence, BOTH_EMPLOYED, ranking) for ranking in RANKING_LABELS}


def _of_hundred(evidence: Mapping[str, Any], group: str, ranking: str) -> int:
    chosen = evidence["groups"][group]
    return round(chosen["invite"][f"{local_check.SHARE:g}"]["found"][ranking] / chosen["cases"] * 100)


VERDICTS = {local_check.AHEAD: "hơn", local_check.UNCLEAR: "chưa rõ", local_check.BEHIND: "kém", local_check.FEW: "quá ít ca", local_check.NONE: "không có ca"}


def table_markdown(evidence: Mapping[str, Any]) -> str:
    """Bảng của mục 8.3 trong tài liệu: mỗi nhóm một dòng, mời 10% mỗi danh sách."""
    rows = ["| Nhóm | Số người | Từng đột quỵ | Con số trung bình / thật | AUC: mô hình, đếm, tuổi | Gặp khi mời 10%: mô hình, đếm, tuổi | Hơn xếp theo tuổi (điểm phần trăm) | Theo luật |",
            "|---|---:|---:|---:|---:|---:|---:|---|"]
    for key, label in GROUPS.items():
        group = evidence["groups"][key]
        tenth = group["invite"][f"{local_check.SHARE:g}"]
        rows.append(f"| {label} | {so(group['people'])} | {so(group['cases'])} | {pct(group['expected'], 2)} / {pct(group['observed'], 2)} | "
                    + ", ".join(vi_number(group["auc"][ranking][0], 3) for ranking in RANKING_LABELS) + " | "
                    + ", ".join(str(tenth["found"][ranking]) for ranking in RANKING_LABELS)
                    + f" | {_range([value * 100 for value in tenth['gain_age']], 1)} | {VERDICTS[tenth['verdict']]} |")
    return "\n".join(rows)


def draw(evidence: Mapping[str, Any], main: Mapping[str, Any], path: Path = config.FIGURES_DIR / FIGURE) -> Path:
    """Ba phép thử đặt cạnh nhau, cùng mời 10% người đang đi làm; cùng màu với hình đầu README. ``main``: bằng chứng của mục tiêu (BRFSS 2025).
    Vẽ thẳng ra SVG: nhẹ, và chữ nào cũng đọc được trong tệp."""
    from .goal import point

    hot, soft, ground, scale, left, wide = "#ff9b76", "#bcd5d7", "#06525c", 3.1, 330, 322
    block, phone, groups = main["populations"][EMPLOYED], point(main, local_check.SHARE), evidence["groups"]
    tests = [(f"BRFSS {main['test_year']}", "hỏi qua điện thoại", block["n"], block["strokes"], {key: (phone[key]["recall"], *phone[key]["ci"]) for key in RANKING_LABELS})]
    tests += [(title, how, groups[key]["people"], groups[key]["cases"], {ranking: groups[key]["clustered"][f"found_{ranking}"] for ranking in RANKING_LABELS})
              for key, title, how in ((EMPLOYED, "NHANES 2011–2020", "gặp mặt, cân đo"), (BOTH_EMPLOYED, "Riêng người gốc Á", "gộp cả hai khảo sát"))]
    told = "; ".join(f"{title}: " + ", ".join(f"{label.lower()} {found[key][0] * 100:.0f}" for key, label in RANKING_LABELS.items()) for title, _, _, _, found in tests)

    def text(x: float, y: float, size: int, words: str, more: str = "") -> str:
        return f'<text x="{x:g}" y="{y:g}" font-size="{size}"{more}>{words}</text>'

    bold = ' font-weight="600"'
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1290 560" font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif" fill="{soft}">',
             f"<title>Mời {pct(local_check.SHARE, 0)} người đang đi làm thì cứ 100 người từng đột quỵ gặp được mấy người. {told}.</title>", f'<rect width="1290" height="560" fill="{ground}"/>',
             text(56, 68, 28, f"Mời {pct(local_check.SHARE, 0)} người đang đi làm, cứ 100 người từng đột quỵ thì gặp được:")]
    for row, (key, label) in enumerate(RANKING_LABELS.items()):
        lines.append(text(56, 281 + row * 88, 25, label, bold + (' fill="#fff"' if key == MODEL else "")))
    for column, (title, how, people, cases, found) in enumerate(tests):
        x = left + column * wide
        lines += [text(x, 136, 25, title, bold + ' fill="#fff"'), text(x, 169, 20, how), text(x, 198, 20, f"{so(people)} người, {so(cases)} ca")]
        for row, key in enumerate(RANKING_LABELS):
            color, y = hot if key == MODEL else soft, 245 + row * 88
            value, low, high = (x + part * 100 * scale for part in found[key])
            lines += [f'<path d="M{x:g} {y}H{value:.1f}V{y + 54}H{x:g}Z" fill="{color}"/>', f'<path d="M{low:.1f} {y + 27}H{value:.1f}" stroke="{ground}" stroke-width="3"/>',
                      f'<path d="M{value:.1f} {y + 27}H{high:.1f}" stroke="{color}" stroke-width="3"/>',
                      text(round(high + 12), y + 38, 33, f"{found[key][0] * 100:.0f}", bold + f' fill="{color}"')]
    lines += [text(56, 526, 20, "Vạch mảnh: khoảng tin cậy 95%. Ca: người từng đột quỵ. Cả ba phép thử đều ở Hoa Kỳ."), "</svg>", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _range(value: Any, digits: int) -> str:
    return f"{vi_number(value[0], digits)} ({vi_number(value[1], digits)} đến {vi_number(value[2], digits)})"


def differences(new: Mapping[str, Any], old: Mapping[str, Any], room: float = 0.002) -> list[str]:
    """Những chỗ tính lại khác kết quả đã ghi. Số người và số ca phải đúng từng người; tỉ lệ được lệch chút ít giữa các máy."""
    out = []
    for key in GROUPS:
        ours, saved = new["groups"][key], old["groups"][key]
        out += [f"{GROUPS[key]}: {name}" for name in ("people", "cases", "per_cycle") if ours[name] != saved[name]]
        out += [f"{GROUPS[key]}: AUC {ranking}" for ranking in RANKING_LABELS if abs(ours["auc"][ranking][0] - saved["auc"][ranking][0]) > room]
        out += [f"{GROUPS[key]}: mời {share}" for share, item in ours["invite"].items()
                if any(abs(item["found"][ranking] - saved["invite"][share]["found"][ranking]) > 1 for ranking in RANKING_LABELS)]
    return out
