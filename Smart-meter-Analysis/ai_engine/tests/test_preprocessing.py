import pandas as pd

from ai_engine.preprocessing.cleaning import data_quality_report
from ai_engine.preprocessing.feature_engineering import build_meter_features


def test_data_quality_report() -> None:
    frame = pd.DataFrame([
        {"meter_id": "GW-001", "timestamp": "2027-01-01T00:00:00Z", "energy_kwh": 10},
        {"meter_id": "GW-001", "timestamp": "2027-01-01T00:00:00Z", "energy_kwh": 10},
        {"meter_id": None, "timestamp": "bad", "energy_kwh": -1},
    ])
    report = data_quality_report(frame)
    assert report["row_count"] == 3
    assert report["duplicate_rows"] == 2
    assert report["invalid_reading_rows"] == 1
    assert report["invalid_timestamp_rows"] == 1


def test_meter_feature_engineering() -> None:
    frame = pd.DataFrame([
        {"meter_id": "GW-001", "timestamp": "2027-01-01T02:00:00Z", "energy_kwh": 2},
        {"meter_id": "GW-001", "timestamp": "2027-01-01T14:00:00Z", "energy_kwh": 8},
        {"meter_id": "GW-002", "timestamp": "2027-01-01T02:00:00Z", "energy_kwh": 1},
        {"meter_id": "GW-002", "timestamp": "2027-01-01T14:00:00Z", "energy_kwh": 3},
    ])
    features = build_meter_features(frame)
    assert set(features["meter_id"]) == {"GW-001", "GW-002"}
    assert "peak_to_average_ratio" in features
