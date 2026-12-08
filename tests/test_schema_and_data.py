"""Lược đồ dữ liệu, bộ dữ liệu đã ghép (BRFSS + EPA) và cách chia tập."""

import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from stroke_advisor import config, data, schema
from stroke_advisor.modeling import MONOTONE_INCREASING, grouped_folds, monotone_vector
from stroke_advisor.preprocessing import build_preprocessor, encoded_feature_groups
from stroke_advisor.schema import ProfileError

SAMPLE_PATH = Path(__file__).parent / "data" / "sample.parquet"
# Tên cột của bộ dữ liệu cũ (Kaggle, bản 1.x): không còn là đặc trưng của mô hình.
LEGACY_FEATURES = ("avg_glucose_level", "heart_disease", "ever_married", "work_type", "Residence_type")


# --- Lược đồ ---------------------------------------------------------------------
def test_schema_partitions_features_into_individual_and_environment():
    kinds = schema.NUMERIC_FEATURES + schema.BINARY_FEATURES + schema.NOMINAL_FEATURES
    assert sorted(kinds) == sorted(schema.FEATURE_NAMES) and len(set(kinds)) == len(kinds)
    assert schema.INDIVIDUAL_FEATURES + schema.ENVIRONMENT_FEATURES == schema.FEATURE_NAMES
    assert schema.ENVIRONMENT_FEATURES == ["pm25", "ozone", "no2", "unhealthy_days", "temperature"]
    assert all(schema.FEATURES[name].nullable for name in schema.ENVIRONMENT_FEATURES)
    assert not set(LEGACY_FEATURES) & set(schema.FEATURE_NAMES)
    assert schema.TARGET not in schema.FEATURE_NAMES and schema.GROUP_COLUMN not in schema.FEATURE_NAMES


def test_defaults_and_sample_profiles_are_valid_profiles():
    defaults = {name: feature.default for name, feature in schema.FEATURES.items()}
    for raw in (defaults, *schema.SAMPLE_PROFILES.values()):
        assert list(schema.validate_profile(raw)) == schema.FEATURE_NAMES
        assert schema.consistency_issues(raw) == []


def test_validate_profile_normalises_types(profile):
    profile["age"] = "58"
    profile["hypertension"] = True
    profile["copd"] = "1"
    cleaned = schema.validate_profile(profile)
    assert cleaned["age"] == 58.0 and cleaned["hypertension"] == 1 and cleaned["copd"] == 1
    assert list(cleaned) == schema.FEATURE_NAMES


@pytest.mark.parametrize(
    "field, value",
    [("age", 150), ("age", 17), ("age", "abc"), ("age", True), ("age", None), ("gender", "Other"),
     ("hypertension", 2), ("heart_attack", "yes"), ("smoking_status", "vape"), ("high_cholesterol", 1),
     ("diabetes", "maybe"), ("physical_activity", None), ("bmi", 5), ("pm25", -1), ("temperature", 60)],
)
def test_validate_profile_rejects_bad_values(profile, field, value):
    profile[field] = value
    with pytest.raises(ProfileError):
        schema.validate_profile(profile)


@pytest.mark.parametrize("field, label", [("bmi", "BMI"), ("pm25", "Bụi mịn"), ("heart_attack", "nhồi máu cơ tim")])
def test_missing_field_is_reported_with_vietnamese_label(profile, field, label):
    del profile[field]
    with pytest.raises(ProfileError, match=label):
        schema.validate_profile(profile)


@pytest.mark.parametrize("field", ["bmi", *schema.ENVIRONMENT_FEATURES])
def test_measurements_may_be_unknown(profile, field):
    # BMI và các số đo môi trường được phép bỏ trống: pipeline tự điền trung vị của dữ liệu huấn luyện.
    for blank in (None, float("nan")):
        profile[field] = blank
        assert math.isnan(schema.validate_profile(profile)[field])


def test_columns_outside_the_schema_never_reach_the_model(profile):
    raw = {**profile, "avg_glucose_level": 180.0, "x_race": "White", "weight": 3.0, "stroke": 1}
    assert list(schema.validate_profile(raw)) == schema.FEATURE_NAMES
    assert list(schema.profiles_to_frame(raw).columns) == schema.FEATURE_NAMES


def test_validate_changes_rejects_unknown_feature():
    for changes in ({"cholesterol": 200}, {}, *({name: 1} for name in LEGACY_FEATURES)):
        with pytest.raises(ProfileError):
            schema.validate_changes(changes)
    with pytest.raises(ProfileError):
        schema.validate_changes({"pm25": 500})
    changes = schema.validate_changes({"pm25": "9.5", "smoking_status": "formerly smoked"})
    assert changes == {"pm25": 9.5, "smoking_status": "formerly smoked"}


@pytest.mark.parametrize(
    "field, typed, expected",
    [("bmi", "28,5", 28.5), ("age", " 58 ", 58.0), ("gender", "nam", "Male"), ("gender", "Nữ", "Female"),
     ("smoking_status", "Đang hút", "smokes"), ("smoking_status", "dang hut", "smokes"),
     ("smoking_status", "đã bỏ", "formerly smoked"), ("smoking_status", "", "Unknown"),
     ("diabetes", "tiền tiểu đường", "prediabetes"), ("hypertension", "Có", 1), ("hypertension", "không", 0),
     ("high_cholesterol", 1, "yes"), ("high_cholesterol", None, "Unknown"), ("physical_activity", "N/A", "Unknown"),
     ("heavy_drinking", 0.0, "no")],
)
def test_parse_value_reads_what_people_type(field, typed, expected):
    assert schema.parse_value(field, typed) == expected


def test_parse_value_accepts_blanks_only_where_the_schema_allows():
    assert math.isnan(schema.parse_value("pm25", "")) and math.isnan(schema.parse_value("bmi", "không rõ"))
    for field, typed in [("age", ""), ("hypertension", ""), ("gender", None), ("gender", 1), ("bmi", "abc"),
                         ("smoking_status", "vape"), ("avg_glucose_level", 110)]:
        with pytest.raises(ProfileError):
            schema.parse_value(field, typed)


def test_parse_profile_matches_the_canonical_profile(profile):
    typed = {**profile, "gender": "Nam", "smoking_status": "Đang hút", "bmi": "29,5", "hypertension": "Có",
             "diabetes": "Tiền đái tháo đường", "heavy_drinking": "có", "physical_activity": "Không"}
    assert schema.parse_profile(typed) == schema.validate_profile(profile)


def test_age_is_capped_where_the_survey_pools_ages(profile):
    # BRFSS gộp mọi tuổi từ 80 trở lên: hồ sơ giữ số người dùng nhập, ma trận mô hình nhận giá trị đã chặn.
    assert schema.CAPPED == {"age": 80}
    assert schema.validate_profile({**profile, "age": 95})["age"] == 95.0
    frame = schema.profiles_to_frame([{**profile, "age": age} for age in (95, 80, 79)])
    assert frame["age"].tolist() == [80.0, 80.0, 79.0]


def test_consistency_issues_flag_heart_attack_without_coronary_disease(profile):
    assert schema.consistency_issues(profile) == []
    issues = schema.consistency_issues({**profile, "heart_attack": 1, "coronary_disease": 0})
    assert len(issues) == 1 and "mạch vành" in issues[0]
    assert schema.consistency_issues({**profile, "heart_attack": 1, "coronary_disease": 1}) == []


def test_format_value_uses_vietnamese_labels_and_units():
    assert schema.format_value("age", 67) == "67 tuổi"
    assert schema.format_value("pm25", 7.5) == "7,5 µg/m³"
    assert schema.format_value("bmi", float("nan")) == "Không rõ"
    assert schema.format_value("hypertension", 1) == "Có"
    assert schema.format_value("smoking_status", "smokes") == "Đang hút"


def test_ordinal_encoding_round_trips(splits):
    frame = splits[0].head(200).reset_index(drop=True)
    assert frame.isna().any().any()                          # giá trị thiếu cũng phải đi qua nguyên vẹn
    restored = schema.from_ordinal(schema.to_ordinal(frame))
    pd.testing.assert_frame_equal(restored, frame)


# --- Bộ dữ liệu đã ghép ------------------------------------------------------------
def test_dataset_holds_schema_features_and_bookkeeping_columns(dataset):
    bookkeeping = {schema.TARGET, schema.YEAR_COLUMN, schema.GROUP_COLUMN, "weight"}
    assert set(schema.FEATURE_NAMES) | bookkeeping <= set(dataset.columns)
    assert not set(LEGACY_FEATURES) & set(dataset.columns)
    assert set(dataset[schema.YEAR_COLUMN].unique()) == {*config.DEV_YEARS, config.TEST_YEAR}
    assert set(dataset[schema.TARGET].unique()) == {0, 1}
    assert dataset[schema.GROUP_COLUMN].notna().all() and (dataset["weight"] > 0).all()
    audit = [column for column in dataset.columns if column.startswith("x_")]
    assert audit and not set(audit) & set(schema.FEATURE_NAMES)   # cột x_* chỉ để kiểm tra, không vào mô hình


def test_dataset_values_stay_inside_the_schema(dataset):
    for name in schema.BINARY_FEATURES + schema.NOMINAL_FEATURES:
        assert dataset[name].notna().all(), name             # "Không rõ" là một mức thật, không phải ô trống
        assert set(dataset[name].unique()) <= set(schema.FEATURES[name].values), name
    assert dataset["age"].between(schema.FEATURES["age"].minimum, schema.CAPPED["age"]).all()
    for name in schema.NUMERIC_FEATURES:
        assert schema.FEATURES[name].nullable or dataset[name].notna().all(), name
    # Bộ dữ liệu giữ nguyên BMI của khảo sát (tới 99,8); lược đồ phải nhận được mọi giá trị mô hình đã học.
    assert dataset["bmi"].dropna().between(schema.FEATURES["bmi"].minimum, schema.FEATURES["bmi"].maximum).all()
    assert schema.FEATURES["bmi"].train_max < schema.FEATURES["bmi"].maximum      # vùng thưa dữ liệu vẫn bị cảnh báo
    for name in schema.ENVIRONMENT_FEATURES:
        feature = schema.FEATURES[name]
        assert dataset[name].dropna().between(feature.minimum, feature.maximum).all(), name


def test_environment_is_measured_per_area_and_year(dataset):
    cells = dataset.groupby([schema.GROUP_COLUMN, schema.YEAR_COLUMN])[schema.ENVIRONMENT_FEATURES]
    assert (cells.nunique(dropna=False) == 1).all().all()    # mọi người trong một vùng, một năm có cùng số đo
    assert dataset.groupby(schema.GROUP_COLUMN)["pm25"].first().nunique() > 50   # và số đo khác nhau giữa các vùng


def test_quality_report_counts_missing_values(dataset):
    columns = schema.FEATURE_NAMES + [schema.TARGET]
    report = data.quality_report(dataset[columns])
    assert report.index.name == "column" and list(report.index) == columns
    assert report.loc["bmi", "missing_count"] == dataset["bmi"].isna().sum() > 0
    assert report.loc["age", "missing_count"] == 0 and report.loc[schema.TARGET, "n_unique"] == 2
    assert report.loc["pm25", "missing_percent"] == pytest.approx(dataset["pm25"].isna().mean() * 100, abs=0.01)


# --- Chia tập ----------------------------------------------------------------------
def test_splits_keep_the_external_test_year_apart(dataset):
    dev, test = data.load_splits(SAMPLE_PATH)
    assert set(dev.year) == set(config.DEV_YEARS) and set(test.year) == {config.TEST_YEAR}
    assert len(dev) + len(test) == len(dataset)
    for part in (dev, test):
        assert list(part.X.columns) == schema.FEATURE_NAMES
        assert len(part.X) == len(part.y) == len(part.groups) == len(part.year) == len(part.extra)
        assert all(column == "weight" or column.startswith("x_") for column in part.extra.columns)
        assert part.X["age"].max() <= schema.CAPPED["age"]
        assert 0 < part.y.mean() < 0.1                       # lớp dương hiếm ở cả hai phần


def test_missing_dataset_tells_the_user_which_scripts_to_run(tmp_path):
    with pytest.raises(FileNotFoundError, match="01_build_dataset"):
        data.load_dataset(tmp_path / "missing.parquet")


def test_grouped_folds_never_split_a_metro_area(dataset):
    dev = dataset[dataset[schema.YEAR_COLUMN].isin(config.DEV_YEARS)]
    y, groups = dev[schema.TARGET].to_numpy(), dev[schema.GROUP_COLUMN].to_numpy()
    folds = grouped_folds(y, groups, n_splits=5)
    validated = np.concatenate([valid for _, valid in folds])
    assert np.array_equal(np.sort(validated), np.arange(len(y)))     # mỗi hồ sơ được chấm đúng một lần
    for train, valid in folds:
        assert not set(groups[train]) & set(groups[valid])           # vùng kiểm định chưa từng được thấy
        assert y[valid].sum() > 0


def test_encoded_columns_map_back_to_original_features(splits):
    X_train = splits[0]
    preprocessor = build_preprocessor().fit(X_train)
    groups = encoded_feature_groups(preprocessor)
    incomplete = X_train[X_train[schema.NUMERIC_FEATURES].isna().any(axis=1)].head(20)
    encoded = preprocessor.transform(incomplete)
    assert len(incomplete) == 20 and len(groups) == encoded.shape[1]
    assert set(groups) == set(schema.FEATURE_NAMES)
    assert not np.isnan(encoded).any()                       # BMI và số đo môi trường thiếu đã được điền
    # Ràng buộc đơn điệu được đặt đúng lên các cột của những yếu tố đã khai báo.
    constrained = [name for name, sign in zip(groups, monotone_vector()) if sign == 1]
    assert constrained == [name for name in groups if name in MONOTONE_INCREASING]
