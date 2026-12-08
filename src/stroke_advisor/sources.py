"""Giai đoạn 0 - Dựng bộ dữ liệu 2.0 từ nguồn gốc: CDC SMART BRFSS (cá nhân) × EPA AQS (môi trường).

    python scripts/00_download_data.py     # tải tệp gốc (CDC, EPA)
    python scripts/01_build_dataset.py     # mô-đun này -> data/processed/dataset.parquet

Vì sao hai nguồn này
--------------------
* **SMART BRFSS** là khảo sát sức khỏe của CDC có mã *vùng đô thị* (MMSA) cho từng người trả lời, nên ghép
  được với số đo môi trường của đúng nơi người đó sống. Chỉ các năm lẻ có đủ câu hỏi huyết áp và
  cholesterol, vì vậy dùng 2019, 2021, 2023 (phát triển) và 2025 (kiểm định ngoài theo thời gian).
* **EPA AQS AirData** là số đo của mạng trạm quan trắc liên bang: PM2.5, ozone, NO2, nhiệt độ theo trạm và
  chỉ số AQI theo vùng đô thị (CBSA).

Quy tắc ghép môi trường
-----------------------
Phơi nhiễm của một người khảo sát năm ``y`` là **trung bình ba năm liền trước** (``y-3 .. y-1``) của vùng đô
thị nơi họ sống: phơi nhiễm dài hạn mới là yếu tố nguy cơ tim mạch, và dùng các năm *trước* khảo sát để
không lấy số đo của tương lai. Phân khu đô thị (metropolitan division) được quy về CBSA mẹ.

Mọi quyết định mã hoá nằm trong :data:`CODEBOOK` và các hàm ``_recode_*`` - không có bước làm sạch nào bằng tay.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

RAW_BRFSS = config.DATA_DIR / "raw" / "brfss"
RAW_EPA = config.DATA_DIR / "raw" / "epa"

DEV_YEARS = (2019, 2021, 2023)
TEST_YEAR = 2025
YEARS = (*DEV_YEARS, TEST_YEAR)
EXPOSURE_WINDOW = 3  # số năm liền trước năm khảo sát dùng để tính phơi nhiễm

# Tên biến đổi theo năm khảo sát (CDC đánh số lại khi sửa câu hỏi); nghĩa và mã trả lời không đổi.
_YEAR_VARIABLES: dict[int, dict[str, str]] = {
    2019: {"bp": "BPHIGH4", "chol": "TOLDHI2", "copd": "CHCCOPD2", "heavy": "_RFDRHV7", "bpmed": "BPMEDS", "cholmed": "CHOLMED2", "arthritis": "HAVARTH4", "cancer": "CHCOCNCR"},
    2021: {"bp": "BPHIGH6", "chol": "TOLDHI3", "copd": "CHCCOPD3", "heavy": "_RFDRHV7", "bpmed": "BPMEDS", "cholmed": "CHOLMED3", "arthritis": "HAVARTH5", "cancer": "CHCOCNCR"},
    2023: {"bp": "BPHIGH6", "chol": "TOLDHI3", "copd": "CHCCOPD3", "heavy": "_RFDRHV8", "bpmed": "BPMEDS1", "cholmed": "CHOLMED3", "arthritis": "HAVARTH4", "cancer": "CHCOCNC1"},
    2025: {"bp": "BPHIGH6", "chol": "TOLDHI3", "copd": "CHCCOPD3", "heavy": "_RFDRHV9", "bpmed": "BPMEDS1", "cholmed": "CHOLMED3", "arthritis": "HAVARTH4", "cancer": "CHCOCNC1"},
}
_COMMON = [
    "CVDSTRK3", "_AGE80", "_SEX", "_BMI5", "DIABETE4", "CVDINFR4", "CVDCRHD4", "CHCKDNY2", "ADDEPEV3",
    "_SMOKER3", "EXERANY2", "ASTHMA3", "_EDUCAG", "_RACE", "MARITAL", "EMPLOY1", "GENHLTH", "DIFFWALK", "RENTHOM1",
    "_MMSA", "MMSANAME", "_MMSAWT",
]

# Phân khu đô thị (delineation OMB 03/2020) -> CBSA mẹ. EPA báo cáo theo CBSA, BRFSS báo cáo theo phân khu.
DIVISION_TO_CBSA: dict[int, int] = {
    14454: 14460, 15764: 14460, 40484: 14460,                                   # Boston-Cambridge-Newton
    16984: 16980, 20994: 16980, 23844: 16980, 29404: 16980,                     # Chicago-Naperville-Elgin
    19124: 19100, 23104: 19100,                                                 # Dallas-Fort Worth-Arlington
    19804: 19820, 47664: 19820,                                                 # Detroit-Warren-Dearborn
    11244: 31080, 31084: 31080,                                                 # Los Angeles-Long Beach-Anaheim
    22744: 33100, 33124: 33100, 48424: 33100,                                   # Miami-Fort Lauderdale-Pompano Beach
    35004: 35620, 35084: 35620, 35154: 35620, 35614: 35620,                     # New York-Newark-Jersey City
    15804: 37980, 33874: 37980, 37964: 37980, 48864: 37980,                     # Philadelphia-Camden-Wilmington
    36084: 41860, 41884: 41860, 42034: 41860,                                   # San Francisco-Oakland-Berkeley
    42644: 42660, 45104: 42660,                                                 # Seattle-Tacoma-Bellevue
    23224: 47900, 47894: 47900,                                                 # Washington-Arlington-Alexandria
}

CODEBOOK = {
    "stroke": "CVDSTRK3 = 1 (từng được bác sĩ cho biết bị đột quỵ); 2 = không; 7/9/trống: loại hồ sơ",
    "age": "_AGE80: tuổi tính theo năm, CDC gộp mọi tuổi từ 80 trở lên thành 80",
    "gender": "_SEX: 1 = Male, 2 = Female",
    "bmi": "_BMI5 / 100 (kg/m²); trống giữ trống trong bộ dữ liệu, pipeline điền trung vị của phần huấn luyện",
    "hypertension": "BPHIGH*: 1 = có; 2 (chỉ khi mang thai), 3 (không), 4 (ranh giới) = không; 7/9: loại",
    "high_cholesterol": "TOLDHI*: 1 = yes, 2 = no; 7/9/trống (chưa từng xét nghiệm) = Unknown",
    "diabetes": "DIABETE4: 1 = yes; 4 = prediabetes; 2 (chỉ khi mang thai), 3 = no; 7/9: loại",
    "heart_attack": "CVDINFR4: 1 = từng nhồi máu cơ tim, 2 = không; 7/9: loại",
    "coronary_disease": "CVDCRHD4: 1 = bệnh mạch vành hoặc đau thắt ngực, 2 = không; 7/9: loại",
    "kidney_disease": "CHCKDNY2: 1 = có, 2 = không; 7/9: loại",
    "copd": "CHCCOPD*: 1 = có, 2 = không; 7/9: loại",
    "depression": "ADDEPEV3: 1 = có, 2 = không; 7/9: loại",
    "smoking_status": "_SMOKER3: 1, 2 = smokes; 3 = formerly smoked; 4 = never smoked; 9 = Unknown",
    "heavy_drinking": "_RFDRHV*: 1 = no, 2 = yes (nam > 14, nữ > 7 ly/tuần); 9 = Unknown",
    "physical_activity": "EXERANY2: 1 = yes (có vận động ngoài công việc trong 30 ngày), 2 = no; khác = Unknown",
    "pm25": f"EPA 88101, chuẩn PM25 Annual 2012, trung bình các trạm của CBSA, trung bình {EXPOSURE_WINDOW} năm liền trước (µg/m³)",
    "ozone": f"EPA 44201, chuẩn Ozone 8-hour 2015, trung bình năm của giá trị 8 giờ lớn nhất mỗi ngày, {EXPOSURE_WINDOW} năm (ppb)",
    "no2": f"EPA 42602, chuẩn NO2 Annual 1971, trung bình năm, {EXPOSURE_WINDOW} năm (ppb)",
    "unhealthy_days": f"EPA AQI theo CBSA: % số ngày có AQI > 100, {EXPOSURE_WINDOW} năm",
    "temperature": f"EPA 62101 Outdoor Temperature, trung bình năm, {EXPOSURE_WINDOW} năm, đổi sang °C",
}


# --- BRFSS -------------------------------------------------------------------
def _xpt_path(year: int) -> Path:
    """Giải nén tệp XPT của một năm (nếu chưa) và trả về đường dẫn."""
    folder = RAW_BRFSS / "x" / str(year)
    found = list(folder.glob("*.[xX][pP][tT]")) if folder.exists() else []
    if not found:
        archive = RAW_BRFSS / f"MMSA{year}_XPT.zip"
        if not archive.exists():
            raise FileNotFoundError(f"Thiếu {archive}. Hãy chạy: python scripts/00_download_data.py")
        with zipfile.ZipFile(archive) as z:
            z.extractall(folder)
        found = list(folder.glob("*.[xX][pP][tT]"))
    return found[0]


def _yes_no(series: pd.Series) -> pd.Series:
    """1 = có, 2 = không, còn lại (7 không biết, 9 từ chối, trống) = thiếu."""
    return series.map({1.0: 1.0, 2.0: 0.0})


def load_brfss_year(year: int) -> pd.DataFrame:
    """Đọc một năm SMART BRFSS và mã hoá về lược đồ của dự án (chưa loại hồ sơ nào)."""
    import pyreadstat

    names = _YEAR_VARIABLES[year]
    raw, _ = pyreadstat.read_xport(str(_xpt_path(year)), usecols=_COMMON + list(names.values()), encoding="latin1")
    out = pd.DataFrame({"year": np.full(len(raw), year, dtype=np.int16)})
    out["mmsa"] = raw["_MMSA"].astype(int).to_numpy()
    out["mmsa_name"] = raw["MMSANAME"].str.replace(r",\s*(Metropolitan|Micropolitan).*$", "", regex=True).to_numpy()
    out["weight"] = raw["_MMSAWT"].astype("float32").to_numpy()

    out["stroke"] = _yes_no(raw["CVDSTRK3"]).to_numpy()
    out["age"] = raw["_AGE80"].to_numpy()
    out["gender"] = raw["_SEX"].map({1.0: "Male", 2.0: "Female"}).to_numpy()
    out["bmi"] = (raw["_BMI5"] / 100).round(1).to_numpy()
    out["hypertension"] = raw[names["bp"]].map({1.0: 1.0, 2.0: 0.0, 3.0: 0.0, 4.0: 0.0}).to_numpy()
    out["high_cholesterol"] = raw[names["chol"]].map({1.0: "yes", 2.0: "no"}).fillna("Unknown").to_numpy()
    out["diabetes"] = raw["DIABETE4"].map({1.0: "yes", 4.0: "prediabetes", 2.0: "no", 3.0: "no"}).to_numpy()
    # Tách hai câu hỏi tim mạch: gộp làm một ("bệnh tim") làm AUC-PR kiểm định chéo giảm ~0,006.
    out["heart_attack"] = _yes_no(raw["CVDINFR4"]).to_numpy()
    out["coronary_disease"] = _yes_no(raw["CVDCRHD4"]).to_numpy()
    out["kidney_disease"] = _yes_no(raw["CHCKDNY2"]).to_numpy()
    out["copd"] = _yes_no(raw[names["copd"]]).to_numpy()
    out["depression"] = _yes_no(raw["ADDEPEV3"]).to_numpy()
    out["smoking_status"] = raw["_SMOKER3"].map(
        {1.0: "smokes", 2.0: "smokes", 3.0: "formerly smoked", 4.0: "never smoked"}).fillna("Unknown").to_numpy()
    out["heavy_drinking"] = raw[names["heavy"]].map({1.0: "no", 2.0: "yes"}).fillna("Unknown").to_numpy()
    out["physical_activity"] = raw["EXERANY2"].map({1.0: "yes", 2.0: "no"}).fillna("Unknown").to_numpy()

    # Biến KHÔNG đưa vào mô hình triển khai - chỉ dùng cho phân tích độ nhạy, rò rỉ và công bằng.
    out["x_asthma"] = _yes_no(raw["ASTHMA3"]).to_numpy()
    out["x_arthritis"] = _yes_no(raw[names["arthritis"]]).to_numpy()
    out["x_cancer"] = _yes_no(raw[names["cancer"]]).to_numpy()
    out["x_education"] = raw["_EDUCAG"].where(raw["_EDUCAG"].between(1, 4)).to_numpy()
    out["x_race"] = raw["_RACE"].where(raw["_RACE"].between(1, 8)).to_numpy()
    out["x_married"] = (raw["MARITAL"] == 1).astype(float).where(raw["MARITAL"].between(1, 6)).to_numpy()
    out["x_owns_home"] = (raw["RENTHOM1"] == 1).astype(float).where(raw["RENTHOM1"].between(1, 3)).to_numpy()
    out["x_employment"] = raw["EMPLOY1"].where(raw["EMPLOY1"].between(1, 8)).to_numpy()
    out["x_general_health"] = raw["GENHLTH"].where(raw["GENHLTH"].between(1, 5)).to_numpy()
    out["x_difficulty_walking"] = _yes_no(raw["DIFFWALK"]).to_numpy()
    out["x_bp_medication"] = _yes_no(raw[names["bpmed"]]).to_numpy()
    out["x_chol_medication"] = _yes_no(raw[names["cholmed"]]).to_numpy()
    return out


# --- EPA ---------------------------------------------------------------------
def _read_zip_csv(path: Path, **kwargs) -> pd.DataFrame:
    with zipfile.ZipFile(path) as z:
        with z.open(z.namelist()[0]) as f:
            return pd.read_csv(f, low_memory=False, **kwargs)


_MONITOR_COLUMNS = ["Parameter Code", "Pollutant Standard", "Event Type", "Arithmetic Mean", "Observation Percent",
                    "State Code", "County Code", "Site Num", "CBSA Name"]


def _site_means(monitors: pd.DataFrame, code: int, standard: str | None) -> pd.Series:
    """Trung bình năm theo CBSA của một thông số: trạm -> CBSA.

    Một trạm có nhiều dòng (nhiều máy đo, nhiều cách xử lý "sự kiện ngoại lệ" như khói cháy rừng). Giữ dòng
    *có tính sự kiện* khi có - khói cháy rừng là phơi nhiễm thật - rồi lấy trung bình các máy của một trạm,
    cuối cùng lấy trung bình các trạm của vùng. Chỉ dùng dòng có ít nhất 50% số quan trắc theo lịch.
    """
    rows = monitors[(monitors["Parameter Code"] == code) & (monitors["Observation Percent"] >= 50)]
    if standard is not None:
        rows = rows[rows["Pollutant Standard"] == standard]
    rows = rows[rows["Event Type"].isin(["No Events", "Events Included"])]
    site = rows.groupby(["CBSA Name", "State Code", "County Code", "Site Num"])["Arithmetic Mean"].mean()
    return site.groupby("CBSA Name").mean()


def environment_year(year: int) -> pd.DataFrame:
    """Bảng môi trường của một năm: mỗi dòng một CBSA."""
    aqi = _read_zip_csv(RAW_EPA / f"annual_aqi_by_cbsa_{year}.zip")
    bad = aqi[["Unhealthy for Sensitive Groups Days", "Unhealthy Days", "Very Unhealthy Days", "Hazardous Days"]].sum(axis=1)
    table = pd.DataFrame({
        "cbsa": aqi["CBSA Code"].astype(int),
        "cbsa_name": aqi["CBSA"],
        "unhealthy_days": bad / aqi["Days with AQI"] * 100,
        "aqi_days": aqi["Days with AQI"],
    })
    table = table[table["aqi_days"] >= 180].drop(columns="aqi_days")          # ít nhất nửa năm có số đo

    monitors = _read_zip_csv(RAW_EPA / f"annual_conc_by_monitor_{year}.zip", usecols=_MONITOR_COLUMNS)
    monitors = monitors[monitors["CBSA Name"].notna()]
    series = {
        "pm25": _site_means(monitors, 88101, "PM25 Annual 2012"),
        "ozone": _site_means(monitors, 44201, "Ozone 8-hour 2015") * 1000,       # ppm -> ppb
        "no2": _site_means(monitors, 42602, "NO2 Annual 1971"),
        "temperature": (_site_means(monitors, 62101, None) - 32) * 5 / 9,        # °F -> °C
    }
    by_name = pd.DataFrame(series)
    table = table.merge(by_name, left_on="cbsa_name", right_index=True, how="outer")
    # CBSA chỉ có trạm đo nồng độ (không có dòng AQI) vẫn cần mã: lấy theo tên từ bảng AQI các năm khác ở bước gộp.
    table["year"] = year
    return table


def environment_table(years: tuple[int, ...] = YEARS) -> pd.DataFrame:
    """Phơi nhiễm theo (năm khảo sát, CBSA): trung bình ``EXPOSURE_WINDOW`` năm liền trước."""
    needed = sorted({y - k for y in years for k in range(1, EXPOSURE_WINDOW + 1)})
    annual = pd.concat([environment_year(y) for y in needed], ignore_index=True)
    names = annual.dropna(subset=["cbsa"]).drop_duplicates("cbsa_name").set_index("cbsa_name")["cbsa"]
    annual["cbsa"] = annual["cbsa"].fillna(annual["cbsa_name"].map(names))
    annual = annual.dropna(subset=["cbsa"]).astype({"cbsa": int})
    measures = ["pm25", "ozone", "no2", "unhealthy_days", "temperature"]
    frames = []
    for survey in years:
        window = annual[annual["year"].between(survey - EXPOSURE_WINDOW, survey - 1)]
        mean = window.groupby("cbsa")[measures].mean()
        mean["survey_year"] = survey
        frames.append(mean.reset_index())
    table = pd.concat(frames, ignore_index=True)
    label = annual.sort_values("year").drop_duplicates("cbsa", keep="last").set_index("cbsa")["cbsa_name"]
    table["cbsa_name"] = table["cbsa"].map(label)
    return table[["survey_year", "cbsa", "cbsa_name", *measures]].round(3)


# --- Ghép và ghi ---------------------------------------------------------------
REQUIRED = ["stroke", "age", "gender", "hypertension", "diabetes", "heart_attack", "coronary_disease", "kidney_disease", "copd", "depression"]
ENVIRONMENT = ["pm25", "ozone", "no2", "unhealthy_days", "temperature"]


def build(cleanup: bool = True) -> pd.DataFrame:
    """Dựng ``data/processed/dataset.parquet`` và bảng môi trường; trả về bộ dữ liệu.

    Ghi kèm ``reports/tables/dataset_flow.json``: số hồ sơ còn lại sau từng bước loại, theo năm - để mọi con
    số trong báo cáo truy được về một dòng mã.
    """
    config.ensure_dirs()
    env = environment_table()
    env.to_csv(config.PROCESSED_DIR / "environment_by_cbsa.csv", index=False)

    flow: dict[str, dict[str, int]] = {}
    parts = []
    for year in YEARS:
        frame = load_brfss_year(year)
        steps = {"raw": len(frame)}
        frame = frame[frame["stroke"].notna()]
        steps["stroke_answered"] = len(frame)
        frame = frame.dropna(subset=REQUIRED)
        steps["core_complete"] = len(frame)
        frame["cbsa"] = frame["mmsa"].map(DIVISION_TO_CBSA).fillna(frame["mmsa"]).astype(int)
        frame = frame.merge(env[env["survey_year"] == year].drop(columns=["survey_year", "cbsa_name"]), on="cbsa", how="left")
        steps["with_pm25"] = int(frame["pm25"].notna().sum())
        steps["strokes"] = int(frame["stroke"].sum())
        steps["mmsa"] = int(frame["mmsa"].nunique())
        flow[str(year)] = steps
        parts.append(frame)
        print(f"  {year}: {steps}")
    data = pd.concat(parts, ignore_index=True)

    for name in ("stroke", "hypertension", "heart_attack", "coronary_disease", "kidney_disease", "copd", "depression"):
        data[name] = data[name].astype("int8")
    data["age"] = data["age"].astype("int8")
    for name in ("bmi", *ENVIRONMENT, *[c for c in data.columns if c.startswith("x_")]):
        data[name] = data[name].astype("float32")
    for name in ("gender", "high_cholesterol", "diabetes", "smoking_status", "heavy_drinking", "physical_activity", "mmsa_name"):
        data[name] = data[name].astype("category")
    data.to_parquet(config.PROCESSED_DIR / "dataset.parquet", index=False, compression="zstd")
    (config.TABLES_DIR / "dataset_flow.json").write_text(json.dumps(flow, indent=2), encoding="utf-8")
    (config.TABLES_DIR / "codebook.json").write_text(json.dumps(CODEBOOK, indent=2, ensure_ascii=False), encoding="utf-8")

    if cleanup:  # tệp XPT giải nén nặng ~1,2 GB; tệp zip gốc vẫn còn để dựng lại
        import shutil

        shutil.rmtree(RAW_BRFSS / "x", ignore_errors=True)
    size = (config.PROCESSED_DIR / "dataset.parquet").stat().st_size / 1e6
    print(f"[Dữ liệu] {len(data):,} hồ sơ, {int(data['stroke'].sum()):,} ca đột quỵ -> data/processed/dataset.parquet ({size:.1f} MB)")
    return data
