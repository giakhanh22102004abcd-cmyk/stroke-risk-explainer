"""Nhìn về sau: người CHƯA đột quỵ mà phần mềm xếp cao thì về sau có chết vì đột quỵ nhiều hơn không?

Mô hình học từ người đã từng đột quỵ và còn sống. Câu bác sĩ hỏi đầu tiên là: còn người chưa đột quỵ thì sao? NHANES trả lời được một
phần, vì CDC nối từng người dự khảo sát từ 1999 đến 2014 với giấy chứng tử, theo dõi tới hết năm 2019.

Kế hoạch, viết xong lúc 12:05 ngày 27/12/2026. Lúc đó đã đếm số ca để biết có đủ hay không (từ 20 tuổi, chưa từng đột quỵ: 409 người về
sau chết vì đột quỵ; riêng 20 đến 64 tuổi: 98; riêng người đang đi làm: 68), nhưng chưa chấm điểm ai và chưa xem cách xếp nào:

* không dạy lại, không chỉnh lại gì; năm biến không khí để trống; ba đợt đầu không hỏi trầm cảm nên ghi "không";
* người từ 20 tuổi, trả lời "chưa từng" ở câu MCQ160F, đủ các câu bệnh nền bắt buộc, và CDC nối được với giấy chứng tử;
* ca: nguyên nhân chính trên giấy chứng tử là bệnh mạch máu não (UCOD_LEADING 005) tới hết năm 2019;
* phép thử chính: so người cùng đợt khảo sát, cùng giới, cùng tuổi (đúng từng năm tuổi). Mỗi nhóm như vậy chia đôi theo con số của phần
  mềm; đo nửa trên chết vì đột quỵ gấp mấy lần nửa dưới (tỉ số Mantel-Haenszel theo số năm theo dõi). "Nhìn trước được" khi cận dưới của
  khoảng tin cậy 95% lớn hơn 1; khoảng tin cậy lấy bằng cách rút lại cụm khảo sát 1.000 lần;
* phép thử thứ hai, đúng luật đã chốt trong :mod:`local_check`: mỗi đợt là một danh sách, mời 10%, đếm người về sau chết vì đột quỵ nằm
  trong phần được mời, so với xếp theo tuổi và đếm yếu tố nguy cơ; từ 100 ca mới kết luận;
* so với thang Framingham 2008 (bản dùng BMI, không cần xét nghiệm) trong đúng nhóm mà thang ấy được lập: 30 đến 74 tuổi, chưa có bệnh
  tim mạch, có đo huyết áp và BMI. Thang này cần số đo huyết áp, phần mềm thì không;
* nhóm: mọi người từ 20 tuổi (chính), 20 đến 64 tuổi, người đang đi làm. Hai nhóm sau ít ca nên báo thêm "chết vì tim hoặc đột quỵ";
* thử lại hai cách: có trọng số khảo sát, và bỏ hai năm theo dõi đầu;
* báo hết, dù đẹp hay xấu.

Số liệu của CDC là của công chúng, chỉ được dùng để thống kê, không được tìm cách nhận ra ai. Tệp chứng tử công khai đã được CDC thay số ở một
ít hồ sơ để không nhận ra được người. Ở đây đọc bản sao trên GitHub của khoá học EpiMethods (Đại học British Columbia), ghim đúng một lần
chụp; cỡ từng tệp khớp với danh mục của CDC (:data:`LISTED`).

    python scripts/13_mortality.py            # tải (15 MB), tính (khoảng hai phút), ghi models/mortality_evidence.json và các bảng
    python scripts/13_mortality.py --check    # tính lại và so với kết quả đã ghi
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping

import numpy as np
import pandas as pd

from . import config, local_check, nhanes
from .formatting import pct, so, vi_number
from .goal import AGE_ONLY, MODEL, RANKING_LABELS, RISK_COUNT, fingerprint
from .schema import ENVIRONMENT_FEATURES, FEATURE_NAMES, coerce_frame

if TYPE_CHECKING:
    from .prediction_engine import PredictionEngine

COURSE = "258667f7b3c752d22ae1933c2b6e9f6358654608"
DEATHS = f"https://raw.githubusercontent.com/ehsanx/EpiMethods/{COURSE}/LabExercises/accessingE2/Data/nhanes-external-data"
CDC = "https://ftp.cdc.gov/pub/health_statistics/NCHs/datalinkage/linked_mortality/"
EVIDENCE = config.MODELS_DIR / "mortality_evidence.json"

CYCLES = {"1999-2000": "", "2001-2002": "_B", "2003-2004": "_C", "2005-2006": "_D", "2007-2008": "_E", "2009-2010": "_F", "2011-2012": "_G", "2013-2014": "_H"}
LISTED = {"1999-2000": 487666, "2001-2002": 540362, "2003-2004": 495722, "2005-2006": 506774, "2007-2008": 498376, "2009-2010": 517751,
          "2011-2012": 475574, "2013-2014": 494268}                      # cỡ tệp chứng tử trong danh mục của CDC, tính bằng byte
TABLES = (*nhanes.TABLES, "BPX")
DIGEST = "716ff12b3327e701348bebf51621a4257f19c43315f03f1a57ebc932967806fb"  # SHA-256 của mọi tệp, theo thứ tự của names()
HEART, STROKE = 1, 5                                                     # UCOD_LEADING: bệnh tim, bệnh mạch máu não
FIRST_YEARS = 2

EVERYONE, WORKING_AGE, EMPLOYED, CLINIC = "all", "working_age", "employed", "framingham"
GROUPS = {EVERYONE: "Mọi người từ 20 tuổi", WORKING_AGE: "Từ 20 đến 64 tuổi", EMPLOYED: "Người đang đi làm",
          CLINIC: "30 đến 74 tuổi, chưa có bệnh tim mạch"}
OUTCOMES = {"stroke": "chết vì đột quỵ", "heart_or_stroke": "chết vì tim hoặc đột quỵ"}
FRAMINGHAM = "framingham"
LABELS = {**RANKING_LABELS, FRAMINGHAM: "Thang Framingham"}

# Hệ số của thang Framingham 2008, bản dùng BMI (D'Agostino 2008, lấy ở trang của Framingham Heart Study): ln tuổi, ln BMI, ln huyết áp tâm
# thu khi không uống thuốc, khi có uống thuốc, đang hút thuốc, đái tháo đường, số trừ, phần còn khoẻ sau 10 năm.
COEFFICIENTS = {"Male": (3.11296, 0.79277, 1.85508, 1.92672, 0.70953, 0.53160, 23.9388, 0.88431),
                "Female": (2.72107, 0.51125, 2.81291, 2.88267, 0.61868, 0.77763, 26.0145, 0.94833)}


# --- Tải và kiểm -------------------------------------------------------------------
def tables_of(cycle: str) -> dict[str, str]:
    """Tên tệp của từng bảng. Đợt đầu gọi bảng thận là KIQ; ba đợt đầu chưa hỏi thang trầm cảm PHQ-9."""
    suffix, early = CYCLES[cycle], cycle < "2005"
    return {table: ("KIQ" if table == "KIQ_U" and not suffix else table) + suffix for table in TABLES if not (table == "DPQ" and early)}


def deaths_name(cycle: str) -> str:
    return f"NHANES_{cycle.replace('-', '_')}_MORT_2019_PUBLIC.dat"


def names() -> list[str]:
    return [name for cycle in CYCLES for name in (*(f"{table}.csv.xz" for table in tables_of(cycle).values()), deaths_name(cycle))]


def fetch(folder: Path = nhanes.RAW) -> Path:
    """Tải những tệp còn thiếu rồi kiểm mã băm của cả bộ."""
    folder.mkdir(parents=True, exist_ok=True)
    whole = hashlib.sha256()
    for name in names():
        path = folder / name
        if not path.exists():
            with urllib.request.urlopen(f"{DEATHS if name.endswith('.dat') else nhanes.MIRROR}/{name}", timeout=60) as answer:
                path.write_bytes(answer.read())
        whole.update(path.read_bytes())
    if whole.hexdigest() != DIGEST:
        raise ValueError(f"Bảng NHANES trong {folder} không đúng bản đã dùng. Xoá thư mục đó rồi chạy lại.")
    return folder


def read_deaths(path: Path, listed: int) -> pd.DataFrame:
    """Tệp chứng tử công khai của CDC, cột cố định. Bản sao dùng xuống dòng kiểu Linux, bản của CDC kiểu Windows: mỗi dòng ngắn hơn một byte."""
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if len(raw) + raw.count(b"\n") != listed:
        raise ValueError(f"{path.name} không cùng cỡ với tệp trong danh mục của CDC.")
    columns = {"seqn": (0, 6), "eligible": (14, 15), "dead": (15, 16), "cause": (16, 19), "months": (42, 45)}
    return pd.read_fwf(path, colspecs=list(columns.values()), names=list(columns), header=None, na_values=["."])


# --- Đợt cũ -> cùng tên cột với các đợt mà :mod:`nhanes` đã đọc ----------------------------
def modern(tables: Mapping[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Từ 1999 đến 2010 vài câu có tên khác. Vận động hỏi "trong 30 ngày qua", người không vận động nổi tính là không."""
    out = {name: table.copy() for name, table in tables.items()}
    for name, old, new in (("KIQ_U", "KIQ020", "KIQ022"), ("ALQ", "ALQ100", "ALQ101"), ("ALQ", "ALD100", "ALQ101"), ("OCQ", "OCQ150", "OCD150"),
                           ("PAQ", "PAD200", "PAQ650"), ("PAQ", "PAD320", "PAQ665")):
        if new not in out[name] and old in out[name]:
            out[name][new] = out[name][old].replace(3, 2) if name == "PAQ" else out[name][old]
    if "RIDRETH3" not in out["DEMO"]:
        out["DEMO"]["RIDRETH3"] = np.nan                                 # trước 2011 không tách người gốc Á
    if "DPQ" not in out:
        out["DPQ"] = out["DEMO"][["SEQN"]].assign(**{f"DPQ0{item}0": np.nan for item in range(1, 10)})
    return out


def pressure(tables: Mapping[str, pd.DataFrame]) -> pd.DataFrame:
    """Huyết áp tâm thu (trung bình mọi lần đo), có đang uống thuốc huyết áp không, và suy tim: chỉ dùng cho thang Framingham."""
    exam, asked, told = tables["BPX"], tables["BPQ"], tables["MCQ"]
    systolic = exam[[column for column in exam if column.startswith("BPXSY")]].mean(axis=1)
    out = pd.DataFrame({"seqn": exam["SEQN"], "systolic": systolic})
    out = out.merge(pd.DataFrame({"seqn": asked["SEQN"], "treated": asked["BPQ050A"] == 1}), on="seqn", how="outer")
    return out.merge(pd.DataFrame({"seqn": told["SEQN"], "heart_failure": told["MCQ160B"] == 1}), on="seqn", how="outer")


def load(folder: Path = nhanes.RAW) -> pd.DataFrame:
    """Mỗi người một dòng: 19 thông tin của mô hình, số năm theo dõi, chết vì gì. Chỉ người chưa từng đột quỵ và nối được giấy chứng tử."""
    parts = []
    for cycle in CYCLES:
        tables = {table: pd.read_csv(folder / f"{name}.csv.xz") for table, name in tables_of(cycle).items()}
        people = nhanes.read_cycle(modern(tables)).merge(pressure(tables), on="seqn", how="left")
        people = people.merge(read_deaths(folder / deaths_name(cycle), LISTED[cycle]), on="seqn", how="left")
        parts.append(people[(people["stroke"] == 0) & (people["eligible"] == 1)].assign(cycle=cycle))
    people = pd.concat(parts, ignore_index=True)
    profiles = people.assign(**{name: np.nan for name in ENVIRONMENT_FEATURES})[list(FEATURE_NAMES)]
    people[list(FEATURE_NAMES)] = coerce_frame(profiles)
    return people.assign(years=people["months"].clip(lower=0.5) / 12, died_stroke=people["cause"] == STROKE,
                         died_heart_or_stroke=people["cause"].isin((HEART, STROKE)))


# --- Phép thử ------------------------------------------------------------------------
def framingham(people: pd.DataFrame) -> np.ndarray:
    """Nguy cơ bệnh tim mạch trong 10 năm theo thang Framingham 2008, bản dùng BMI. Thiếu huyết áp hay BMI thì trống."""
    out = np.full(len(people), np.nan)
    for gender, (age, bmi, plain, treated, smoking, diabetes, centre, healthy) in COEFFICIENTS.items():
        ours = (people["gender"].astype(str) == gender).to_numpy()
        some = people[ours]
        with np.errstate(divide="ignore", invalid="ignore"):
            score = (age * np.log(some["age"].astype(float)) + bmi * np.log(some["bmi"].astype(float))
                     + np.where(some["treated"].astype(bool), treated, plain) * np.log(some["systolic"].astype(float))
                     + smoking * (some["smoking_status"].astype(str) == "smokes") + diabetes * (some["diabetes"].astype(str) == "yes"))
        out[ours] = 1 - healthy ** np.exp(score - centre)
    return out


def upper_half(people: pd.DataFrame, risk: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Trong những người cùng đợt, cùng giới, cùng tuổi: ai có con số cao hơn người đứng giữa. Trả về (nửa trên, số thứ tự của nhóm)."""
    group = people.groupby(["cycle", people["gender"].astype(str), "age"], observed=True).ngroup().to_numpy()
    middle = pd.Series(risk).groupby(group).transform("median").to_numpy()
    return risk > middle, group


def rate_ratio(group: np.ndarray, high: np.ndarray, died: np.ndarray, years: np.ndarray, weight: np.ndarray) -> tuple[float, float, float]:
    """Tỉ số Mantel-Haenszel, và hai tốc độ đã cân cho cùng đợt, giới, tuổi (số người chết trên 10.000 người mỗi năm): nửa trên, nửa dưới."""
    size = group.max() + 1

    def total(value: np.ndarray) -> np.ndarray:
        return np.bincount(group, weight * value, minlength=size)

    above, below, time_above, time_below = total(died & high), total(died & ~high), total(years * high), total(years * ~high)
    everyone = np.maximum(time_above + time_below, 1e-12)
    top, bottom, shared = (above * time_below / everyone).sum(), (below * time_above / everyone).sum(), (time_above * time_below / everyone).sum()
    return top / bottom if bottom else np.nan, top / shared * 1e4, bottom / shared * 1e4


def cox(group: np.ndarray, value: np.ndarray, died: np.ndarray, years: np.ndarray) -> list[float]:
    """Cách tính thứ hai, không dùng chung công thức với :func:`rate_ratio`: hồi quy Cox một biến, chỉ so người trong cùng nhóm đợt, giới, tuổi.
    Trả về nguy cơ gấp mấy lần khi ``value`` tăng một đơn vị, kèm khoảng tin cậy 95%."""
    parts = []
    for one in np.unique(group[died]):
        inside = np.flatnonzero(group == one)
        parts += [(value[case], value[inside[years[inside] >= years[case]]]) for case in inside[died[inside]]]
    slope = 0.0
    for _ in range(50):
        score = information = 0.0
        for ours, still in parts:                                        # mỗi ca so với những người cùng nhóm còn sống tới lúc đó
            weight = np.exp(slope * still)
            middle = (weight * still).sum() / weight.sum()
            score, information = score + ours - middle, information + (weight * still ** 2).sum() / weight.sum() - middle ** 2
        slope += score / information
        if abs(score / information) < 1e-9:
            break
    spread = local_check.Z95 / np.sqrt(information)
    return [float(np.exp(slope)), float(np.exp(slope - spread)), float(np.exp(slope + spread))]


def _halves(people: pd.DataFrame, risk: np.ndarray, rounds: int = 1_000, seed: int = config.RANDOM_STATE) -> dict[str, dict[str, Any]]:
    """Phép thử chính cho mỗi loại ca, kèm hai cách thử lại. Khoảng tin cậy: rút lại cụm khảo sát trong từng đợt."""
    rng, high, group = np.random.default_rng(seed), *upper_half(people, risk)[:1], upper_half(people, risk)[1]
    years, weight = people["years"].to_numpy(float), people["weight"].to_numpy(float) / people["weight"].mean()
    late, after = years > FIRST_YEARS, np.maximum(years - FIRST_YEARS, 0)
    clusters, start = np.zeros(len(people), dtype=int), []
    for cycle in dict.fromkeys(people["cycle"]):
        chosen = (people["cycle"] == cycle).to_numpy()
        _, inside = np.unique(people.loc[chosen, "cluster"], return_inverse=True)
        clusters[chosen] = inside + sum(start)
        start.append(int(inside.max()) + 1)
    draws: dict[str, dict[str, list]] = {outcome: {"plain": [], "weighted": [], "later": []} for outcome in OUTCOMES}
    for turn in range(rounds + 1):                                       # lượt đầu giữ nguyên mọi cụm: đó là ước lượng điểm
        times = np.concatenate([np.bincount(rng.integers(0, size, size), minlength=size) for size in start]) if turn else np.ones(sum(start))
        now = times[clusters].astype(float)
        for outcome in OUTCOMES:
            died = people[f"died_{outcome}"].to_numpy(bool)
            draws[outcome]["plain"].append(rate_ratio(group, high, died, years, now))
            draws[outcome]["weighted"].append(rate_ratio(group, high, died, years, now * weight))
            draws[outcome]["later"].append(rate_ratio(group, high, died & late, after, now))
    out: dict[str, dict[str, Any]] = {}
    for outcome, kinds in draws.items():
        out[outcome] = {}
        for kind, values in kinds.items():
            table = np.array(values)
            low, high_ = np.nanpercentile(table[1:, 0], [2.5, 97.5])
            out[outcome][kind] = {"ratio": [float(table[0, 0]), float(low), float(high_)], "rates": [float(table[0, 1]), float(table[0, 2])]}
    return out


def _measure(people: pd.DataFrame, risk: np.ndarray) -> dict[str, Any]:
    scores = local_check.rankings(people[list(FEATURE_NAMES)].reset_index(drop=True), risk)
    if "framingham" in people:
        scores[FRAMINGHAM] = people["framingham"].to_numpy()
    halves, result = _halves(people, risk), {}
    for outcome in OUTCOMES:
        died, lists = people[f"died_{outcome}"].to_numpy(bool), []
        for cycle in dict.fromkeys(people["cycle"]):
            chosen = (people["cycle"] == cycle).to_numpy()
            lists.append((died[chosen], {key: score[chosen] for key, score in scores.items()}))
        met = local_check.pool([local_check.measure(had, score) for had, score in lists])
        result[outcome] = {"cases": int(died.sum()), "halves": halves[outcome], "auc": {key: list(local_check.auc([(had, score[key]) for had, score in lists])) for key in scores},
                           "found": {key: met.found(key) for key in scores}, "verdict": met.verdict, "gain": {key: list(met.gain(key)) for key in scores if key != MODEL}}
    return {"people": len(people), "years": float(people["years"].sum()), "median_years": float(people["years"].median()),
            "per_cycle": [[int((people["cycle"] == cycle).sum()), int(people.loc[people["cycle"] == cycle, "died_stroke"].sum())] for cycle in CYCLES], "outcomes": result}


def build(engine: "PredictionEngine", people: pd.DataFrame) -> dict[str, Any]:
    """``people``: :func:`load`."""
    risk, age = engine.predict_proba_frame(people[list(FEATURE_NAMES)]), people["age"].to_numpy(float)
    known = framingham(people)
    clear = (people[["heart_attack", "coronary_disease"]].astype(float).max(axis=1) == 0).to_numpy() & ~people["heart_failure"].fillna(False).to_numpy(bool)
    chosen = {EVERYONE: np.ones(len(people), dtype=bool), WORKING_AGE: age < 65, EMPLOYED: people["working"].to_numpy(bool),
              CLINIC: (age >= 30) & (age < 75) & clear & np.isfinite(known)}
    groups = {}
    for key, mask in chosen.items():
        some = people[mask].reset_index(drop=True)
        groups[key] = _measure(some.assign(framingham=known[mask]) if key == CLINIC else some, risk[mask])
    # Tính thêm sau khi đã xem kết quả, để kiểm chính phép thử và để nói cho đúng ca là ai.
    (high, group), died, years = upper_half(people, risk), people["died_stroke"].to_numpy(bool), people["years"].to_numpy(float)
    after = {"half": cox(group, high.astype(float), died, years), "doubling": cox(group, np.log2(risk / (1 - risk)), died, years),
             "ages": {str(least): int((age[died] >= least).sum()) for least in (65, 75)}}
    return {"model": fingerprint(engine), "snapshot": [nhanes.SNAPSHOT, COURSE], "groups": groups, "after": after}


def save(evidence: Mapping[str, Any], path: Path = EVIDENCE) -> Path:
    text = json.dumps({**evidence, "groups": nhanes._short(evidence["groups"]), "after": nhanes._short(evidence["after"])}, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text.replace('},"', '},\n"') + "\n", encoding="utf-8")
    return path


def stored(path: Path = EVIDENCE) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def lines(evidence: Mapping[str, Any]) -> list[str]:
    """Bảng in ra màn hình."""
    out = []
    for key, label in GROUPS.items():
        group = evidence["groups"][key]
        out.append(f"\n=== {label}: {so(group['people'])} người, theo dõi trung vị {vi_number(group['median_years'], 1)} năm ===")
        for outcome, told in OUTCOMES.items():
            item = group["outcomes"][outcome]
            out.append(f"{so(item['cases'])} người {told}")
            for kind, title in (("plain", "Cùng đợt, giới, tuổi: nửa trên so với nửa dưới"), ("weighted", "  có trọng số khảo sát"), ("later", f"  bỏ {FIRST_YEARS} năm đầu")):
                half = item["halves"][kind]
                out.append(f"  {title}: gấp {_range(half['ratio'], 2)} lần; {vi_number(half['rates'][0], 1)} và {vi_number(half['rates'][1], 1)} người trên 10.000 người mỗi năm")
            out.append("  AUC " + ", ".join(f"{LABELS[ranking].lower()} {_range(value, 3)}" for ranking, value in item["auc"].items()))
            out.append(f"  Mời {pct(local_check.SHARE, 0)} gặp: " + ", ".join(f"{LABELS[ranking].lower()} {found}" for ranking, found in item["found"].items())
                       + "; " + ", ".join(f"so với {LABELS[ranking].lower()} {_range([value * 100 for value in gain], 1)} điểm" for ranking, gain in item["gain"].items())
                       + f"; theo luật: {nhanes.VERDICTS[item['verdict']]}")
    after = evidence["after"]
    out += ["\n=== Tính thêm sau khi xem kết quả ===", f"Hồi quy Cox: nửa trên so với nửa dưới gấp {_range(after['half'], 2)} lần; mỗi khi mức chênh gấp đôi, nguy cơ gấp {_range(after['doubling'], 2)} lần",
            f"Ca từ 65 tuổi lúc khảo sát: {after['ages']['65']}; từ 75 tuổi: {after['ages']['75']}"]
    return out


def _range(value: Any, digits: int) -> str:
    return f"{vi_number(value[0], digits)} ({vi_number(value[1], digits)} đến {vi_number(value[2], digits)})"


def differences(new: Mapping[str, Any], old: Mapping[str, Any], room: float = 0.02) -> list[str]:
    """Những chỗ tính lại khác kết quả đã ghi. Số người và số ca phải đúng từng người; tỉ số được lệch chút ít giữa các máy."""
    out = [f"tính thêm: {name}" for name in ("half", "doubling") if abs(new["after"][name][0] - old["after"][name][0]) > room]
    for key in GROUPS:
        ours, saved = new["groups"][key], old["groups"][key]
        out += [f"{GROUPS[key]}: {name}" for name in ("people", "per_cycle") if ours[name] != saved[name]]
        for outcome in OUTCOMES:
            mine, theirs = ours["outcomes"][outcome], saved["outcomes"][outcome]
            out += [f"{GROUPS[key]}, {outcome}: số ca"] if mine["cases"] != theirs["cases"] else []
            out += [f"{GROUPS[key]}, {outcome}: tỉ số"] if abs(mine["halves"]["plain"]["ratio"][0] - theirs["halves"]["plain"]["ratio"][0]) > room else []
            out += [f"{GROUPS[key]}, {outcome}: mời theo {ranking}" for ranking, found in mine["found"].items() if abs(found - theirs["found"][ranking]) > 1]
    return out


# --- README, tài liệu và hình: đọc thẳng từ bằng chứng -----------------------------------
FIGURE = "27_later_deaths.svg"
MOST_YEARS = 20                                                          # từ đợt 1999-2000 tới hết 2019


def foresees(evidence: Mapping[str, Any]) -> bool:
    """Phép thử chính đã đạt hay chưa: cận dưới của tỉ số ở nhóm chính lớn hơn 1."""
    return evidence["groups"][EVERYONE]["outcomes"]["stroke"]["halves"]["plain"]["ratio"][1] > 1


def told(model: Mapping[str, Any]) -> str:
    """Một câu cho bảng tiêu chí. Trống khi kết quả đã ghi không phải của mô hình này."""
    evidence = stored() if EVIDENCE.is_file() else None
    if evidence is None or evidence["model"] != dict(model):
        return ""
    ratio = evidence["groups"][EVERYONE]["outcomes"]["stroke"]["halves"]["plain"]["ratio"]
    return (f"Theo dõi tới {MOST_YEARS} năm ở Hoa Kỳ: cùng tuổi, nửa xếp cao chết vì đột quỵ gấp {vi_number(ratio[0], 1)} lần nửa xếp thấp." if foresees(evidence)
            else f"Theo dõi tới {MOST_YEARS} năm ở Hoa Kỳ: chưa thấy người xếp cao chết vì đột quỵ nhiều hơn người cùng tuổi.")


def of_hundred(evidence: Mapping[str, Any], group: str, outcome: str, ranking: str) -> int:
    item = evidence["groups"][group]["outcomes"][outcome]
    return round(item["found"][ranking] / item["cases"] * 100)


def _against(item: Mapping[str, Any]) -> str:
    """Khi mời 10%, phần mềm hơn, ngang hay kém hai cách xếp đơn giản: đọc từ khoảng tin cậy, không đọc từ con số trần."""
    def one(other: str) -> str:
        _, low, high = item["gain"][other]
        return "hơn" if low > 0 else "kém" if high < 0 else "ngang"

    age, count = one(AGE_ONLY), one(RISK_COUNT)
    return f"{age} cả hai" if age == count else f"{age} xếp theo tuổi, {count} đếm yếu tố nguy cơ"


def readme_section(evidence: Mapping[str, Any]) -> str:
    """Một mục của README: câu chốt là tiêu đề, một hình, rồi nói thẳng chỗ nào hơn, chỗ nào kém."""
    page, every, young = "docs/02_huan_luyen_va_kiem_dinh.md", evidence["groups"][EVERYONE], evidence["groups"][WORKING_AGE]
    stroke, both = every["outcomes"]["stroke"], young["outcomes"]["heart_or_stroke"]
    ratio = vi_number(stroke["halves"]["plain"]["ratio"][0], 1)
    title = "Cùng tuổi, xếp cao thì chết vì đột quỵ nhiều hơn" if foresees(evidence) else "Chưa thấy xếp cao thì chết vì đột quỵ nhiều hơn"
    share = pct(local_check.SHARE, 0)

    def three(group: str, outcome: str) -> str:
        return ", ".join(f"{label.lower()} {of_hundred(evidence, group, outcome, ranking)}" for ranking, label in RANKING_LABELS.items())

    picture = (f"Người chưa từng đột quỵ, theo dõi tới {MOST_YEARS} năm. Cùng tuổi, cùng giới: nửa xếp cao chết vì đột quỵ gấp {ratio} lần nửa xếp thấp. "
               f"Mời {share}, cứ 100 người về sau chết thì gặp: từ 20 đến 64 tuổi, vì tim hoặc đột quỵ, {three(WORKING_AGE, 'heart_or_stroke')}; mọi lứa tuổi, vì đột quỵ, {three(EVERYONE, 'stroke')}")
    return (f"## {title}\n\n![{picture}](reports/figures/{FIGURE})\n\n"
            f"CDC theo dõi {so(every['people'])} người Hoa Kỳ chưa từng đột quỵ, tới {MOST_YEARS} năm. "
            f"Mời {share}: dưới 65 tuổi thì {_against(both)}; mọi lứa tuổi thì {_against(stroke)}. "
            f"[Cách thử]({page}#85-nhìn-về-sau-người-chưa-đột-quỵ-theo-dõi-tới-20-năm)")


def english(model: Mapping[str, Any]) -> str:
    """Một dòng cho README.en.md. Trống khi kết quả đã ghi không phải của mô hình này, hoặc phép thử chính không đạt."""
    evidence = stored() if EVIDENCE.is_file() else None
    if evidence is None or evidence["model"] != dict(model) or not foresees(evidence):
        return ""
    every = evidence["groups"][EVERYONE]
    ratio = every["outcomes"]["stroke"]["halves"]["plain"]["ratio"][0]
    more = "; across all ages, inviting the oldest first still finds more of them" if every["outcomes"]["stroke"]["verdict"] == local_check.BEHIND else ""
    return (f"{every['people']:,} people with no stroke, followed for up to {MOST_YEARS} years: at the same age, those ranked in the upper half died of stroke "
            f"{ratio:.1f} times as often{more}")


def table_markdown(evidence: Mapping[str, Any]) -> str:
    """Bảng của mục 8.5: mỗi nhóm hai dòng, một dòng cho mỗi loại ca."""
    rows = ["| Nhóm | Ca | Cùng đợt, giới, tuổi: nửa trên gấp mấy lần nửa dưới | Có trọng số khảo sát | Bỏ hai năm đầu | Gặp khi mời 10%: mô hình, đếm, tuổi | So với xếp theo tuổi (điểm phần trăm) | Theo luật |",
            "|---|---:|---:|---:|---:|---:|---:|---|"]
    for key, label in GROUPS.items():
        group = evidence["groups"][key]
        for outcome, what in OUTCOMES.items():
            item = group["outcomes"][outcome]
            rows.append(f"| {label}: {so(group['people'])} người | {so(item['cases'])} {what} | " + " | ".join(_range(item["halves"][kind]["ratio"], 2) for kind in ("plain", "weighted", "later"))
                        + " | " + ", ".join(so(item["found"][ranking]) for ranking in RANKING_LABELS)
                        + f" | {_range([value * 100 for value in item['gain'][AGE_ONLY]], 1)} | {nhanes.VERDICTS[item['verdict']]} |")
    return "\n".join(rows)


def reading_markdown(evidence: Mapping[str, Any]) -> str:
    """Đọc bảng thế nào: mỗi câu lấy số từ bằng chứng, nên câu và bảng không thể nói khác nhau."""
    every, young, working, after = (evidence["groups"][EVERYONE], evidence["groups"][WORKING_AGE], evidence["groups"][EMPLOYED], evidence["after"])
    stroke, share = every["outcomes"]["stroke"], pct(local_check.SHARE, 0)
    few = [f"{label}: {so(group['outcomes']['stroke']['cases'])} ca" for label, group in (("20 đến 64 tuổi", young), ("đang đi làm", working)) if group["outcomes"]["stroke"]["cases"] < local_check.ENOUGH]
    return "\n".join([
        f"- **{'Có nhìn trước được' if foresees(evidence) else 'Chưa thấy nhìn trước được'}.** Cùng tuổi, cùng giới, nửa xếp cao về sau chết vì đột quỵ gấp {_range(stroke['halves']['plain']['ratio'], 2)} lần nửa xếp thấp. "
        "Tính theo trọng số khảo sát, hay bỏ hai năm đầu để loại người đã bệnh nặng sẵn, đều cho kết quả cùng chiều.",
        f"- **Chọn trong mọi lứa tuổi thì phần mềm {_against(stroke)} cách xếp kia.** Mời {share}: phần mềm gặp {stroke['found'][MODEL]}, đếm yếu tố nguy cơ {stroke['found'][RISK_COUNT]}, xếp theo tuổi {stroke['found'][AGE_ONLY]} trên {stroke['cases']} ca. "
        f"{after['ages']['65']} ca là người từ 65 tuổi lúc khảo sát, {after['ages']['75']} ca từ 75 tuổi. Mô hình học từ người còn sống sau đột quỵ nên coi nhẹ tuổi hơn. Danh sách có cả người trẻ lẫn nhiều người từ 75 tuổi thì nên tính thêm tuổi: mục 8.6.",
        f"- **Trong tuổi lao động.** Ca chết vì đột quỵ chưa đủ {local_check.ENOUGH} để kết luận ({'; '.join(few)}). Gộp cả chết vì tim thì ở người 20 đến 64 tuổi phần mềm {_against(young['outcomes']['heart_or_stroke'])}.",
        f"- **Riêng người đang đi làm.** Tỉ số của đột quỵ chưa rõ: {_range(working['outcomes']['stroke']['halves']['plain']['ratio'], 2)}. Gộp cả tim thì cùng tuổi vẫn gấp {_range(working['outcomes']['heart_or_stroke']['halves']['plain']['ratio'], 2)} lần, "
        f"nhưng mời {share} thì {_against(working['outcomes']['heart_or_stroke'])} cách xếp kia; nhóm này có cả người trên 65 tuổi còn đi làm.",
        f"- **Tính lại bằng cách khác** (thêm sau khi đã xem kết quả): hồi quy Cox chỉ so người cùng đợt, giới, tuổi cho {_range(after['half'], 2)} lần. Mỗi khi mức chênh của con số gấp đôi, nguy cơ chết vì đột quỵ gấp {_range(after['doubling'], 2)} lần."])


def clinic_markdown(evidence: Mapping[str, Any]) -> str:
    """So với thang Framingham, trong đúng nhóm mà thang ấy được lập."""
    rows = ["| Ca | " + " | ".join(f"{label}: AUC; gặp khi mời 10%" for label in LABELS.values()) + " | Phần mềm hơn thang Framingham (điểm phần trăm) |", "|---|" + "---:|" * (len(LABELS) + 1)]
    for outcome, what in OUTCOMES.items():
        item = evidence["groups"][CLINIC]["outcomes"][outcome]
        rows.append(f"| {so(item['cases'])} {what} | " + " | ".join(f"{vi_number(item['auc'][ranking][0], 3)}; {item['found'][ranking]}" for ranking in LABELS)
                    + f" | {_range([value * 100 for value in item['gain'][FRAMINGHAM]], 1)} |")
    return "\n".join(rows)


def _wilson(found: int, cases: int) -> tuple[float, float, float]:
    share, z = found / cases, local_check.Z95
    middle, spread = share + z * z / (2 * cases), z * np.sqrt(share * (1 - share) / cases + z * z / (4 * cases * cases))
    return share, (middle - spread) / (1 + z * z / cases), (middle + spread) / (1 + z * z / cases)


def draw(evidence: Mapping[str, Any], path: Path = config.FIGURES_DIR / FIGURE) -> Path:
    """Ba ô cạnh nhau, cùng màu với hình của phép thử thứ hai: cùng tuổi thì ai chết nhiều hơn; và mời 10% thì gặp được mấy người về sau chết."""
    hot, soft, ground, scale = "#ff9b76", "#bcd5d7", "#06525c", 3.1
    every, young = evidence["groups"][EVERYONE], evidence["groups"][WORKING_AGE]
    half = every["outcomes"]["stroke"]["halves"]["plain"]

    def text(x: float, y: float, size: int, words: str, more: str = "") -> str:
        return f'<text x="{x:g}" y="{y:g}" font-size="{size}"{more}>{words}</text>'

    bold, white = ' font-weight="600"', ' fill="#fff"'
    ratio, low, high = (vi_number(value, 1) for value in half["ratio"])
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1290 560" font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif" fill="{soft}">',
             f"<title>Người chưa từng đột quỵ, theo dõi tới {MOST_YEARS} năm. Cùng tuổi, cùng giới: nửa xếp cao chết vì đột quỵ gấp {ratio} lần nửa xếp thấp, khoảng tin cậy 95% {low} đến {high}.</title>",
             f'<rect width="1290" height="560" fill="{ground}"/>', text(56, 68, 28, f"{so(every['people'])} người chưa từng đột quỵ, theo dõi tới {MOST_YEARS} năm"),
             text(56, 136, 25, "Cùng tuổi, cùng giới", bold + white), text(56, 169, 20, "chết vì đột quỵ, trên 10.000"), text(56, 198, 20, "người mỗi năm")]
    for row, (label, value) in enumerate(zip(("Nửa xếp cao", "Nửa xếp thấp"), half["rates"])):
        color, y, end = soft if row else hot, 281 + row * 100, 56 + value * 20
        lines += [text(56, y - 14, 22, label), f'<path d="M56 {y}H{end:.1f}V{y + 46}H56Z" fill="{color}"/>', text(round(end + 12), y + 35, 33, vi_number(value, 1), bold + f' fill="{color}"')]
    lines.append(text(56, 474, 22, f"gấp {ratio} lần ({low} đến {high})", bold + white))
    lines.append(f'<path d="M388 104V484" stroke="{soft}" stroke-opacity=".35"/>')
    for row, (key, label) in enumerate(RANKING_LABELS.items()):
        lines.append(text(424, 281 + row * 88, 22, label, bold + (white if key == MODEL else "")))
    for column, (group, outcome, title, what) in enumerate(((young, "heart_or_stroke", "Từ 20 đến 64 tuổi", "chết vì tim hoặc đột quỵ"), (every, "stroke", "Mọi lứa tuổi", "chết vì đột quỵ"))):
        x, item = 668 + column * 312, group["outcomes"][outcome]
        lines += [text(x, 136, 25, title, bold + white), text(x, 169, 20, what), text(x, 198, 20, f"{so(item['cases'])} ca")]
        for row, key in enumerate(RANKING_LABELS):
            color, y = hot if key == MODEL else soft, 245 + row * 88
            value, low_, high_ = (x + part * 100 * scale for part in _wilson(item["found"][key], item["cases"]))
            lines += [f'<path d="M{x:g} {y}H{value:.1f}V{y + 54}H{x:g}Z" fill="{color}"/>', f'<path d="M{low_:.1f} {y + 27}H{value:.1f}" stroke="{ground}" stroke-width="3"/>',
                      f'<path d="M{value:.1f} {y + 27}H{high_:.1f}" stroke="{color}" stroke-width="3"/>',
                      text(round(high_ + 12), y + 38, 33, f"{item['found'][key] / item['cases'] * 100:.0f}", bold + f' fill="{color}"')]
    lines += [text(424, 136, 20, f"Mời {pct(local_check.SHARE, 0)}, cứ 100"), text(424, 164, 20, "người về sau chết"), text(424, 192, 20, "thì gặp được:"),
              text(56, 526, 20, "Vạch mảnh và số trong ngoặc: khoảng tin cậy 95%. Người Hoa Kỳ, khảo sát 1999 đến 2014, theo tới hết 2019."), "</svg>", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
