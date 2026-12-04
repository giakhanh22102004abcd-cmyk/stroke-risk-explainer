"""Lược đồ dữ liệu, làm sạch và chia tập."""

import math

import numpy as np
import pytest

from stroke_advisor import data, schema
from stroke_advisor.preprocessing import build_preprocessor, encoded_feature_groups
from stroke_advisor.schema import ProfileError


def test_validate_profile_normalises_types(profile):
    profile["age"] = "58"
    profile["hypertension"] = True
    cleaned = schema.validate_profile(profile)
    assert cleaned["age"] == 58.0 and cleaned["hypertension"] == 1
    assert list(cleaned) == schema.FEATURE_NAMES


@pytest.mark.parametrize(
    "field, value",
    [("age", 150), ("age", "abc"), ("gender", "Other"), ("hypertension", 2), ("smoking_status", "vape"),
     ("avg_glucose_level", None)],
)
def test_validate_profile_rejects_bad_values(profile, field, value):
    profile[field] = value
    with pytest.raises(ProfileError):
        schema.validate_profile(profile)


def test_missing_field_is_reported_with_vietnamese_label(profile):
    del profile["bmi"]
    with pytest.raises(ProfileError, match="BMI"):
        schema.validate_profile(profile)


def test_bmi_may_be_unknown(profile):
    profile["bmi"] = None
    assert math.isnan(schema.validate_profile(profile)["bmi"])


def test_validate_changes_rejects_unknown_feature():
    with pytest.raises(ProfileError):
        schema.validate_changes({"cholesterol": 200})
    with pytest.raises(ProfileError):
        schema.validate_changes({})


def test_ordinal_encoding_round_trips(splits):
    frame = splits[0].head(50).fillna({"bmi": 25.0})
    restored = schema.from_ordinal(schema.to_ordinal(frame))
    assert restored.equals(frame.reset_index(drop=True))


def test_clean_drops_id_and_out_of_schema_rows(dataset):
    raw = data.load_raw()
    assert "id" not in dataset.columns
    assert len(raw) - len(dataset) == 1                      # đúng 1 dòng gender = Other
    assert set(dataset["gender"]) == {"Female", "Male"}
    assert dataset["bmi"].isna().sum() == 201                # giá trị thiếu được giữ cho pipeline xử lý


def test_split_is_stratified_and_disjoint(dataset, splits):
    X_train, X_test, y_train, y_test = splits
    assert len(X_train) + len(X_test) == len(dataset)
    assert abs(y_train.mean() - y_test.mean()) < 0.002
    assert abs(len(X_test) / len(dataset) - 0.20) < 0.001


def test_encoded_columns_map_back_to_original_features(splits):
    preprocessor = build_preprocessor().fit(splits[0])
    groups = encoded_feature_groups(preprocessor)
    encoded = preprocessor.transform(splits[0].head(5))
    assert len(groups) == encoded.shape[1]
    assert set(groups) == set(schema.FEATURE_NAMES)
    assert not np.isnan(encoded).any()                       # BMI thiếu đã được điền
