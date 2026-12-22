import numpy as np
import pandas as pd

from ai_engine.anomaly_detection.zscore import zscore_anomaly_detection
from ai_engine.forecasting.forecast import chronological_forecast
from ai_engine.preprocessing.csv_import import validate_readings_csv
from ai_engine.preprocessing.feature_engineering import build_meter_features


def _frame(times, values, meter="A"):
    return pd.DataFrame({"meter_id": meter, "timestamp": times, "energy_kwh": values})


def test_forecast_uses_newest_data() -> None:
    times = pd.date_range("2026-01-05", periods=37, freq="D")
    result = chronological_forecast(_frame(times, [100] * 30 + [200] * 7))
    assert min(result["future_predictions"]) > 150


def test_forecast_follows_weekly_pattern() -> None:
    times = pd.date_range("2026-01-05", periods=70, freq="D")
    values = np.where(times.dayofweek >= 5, 150.0, 100.0)
    result = chronological_forecast(_frame(times, values))
    np.testing.assert_allclose(result["future_predictions"], values[:7], atol=3)


def test_forecast_ignores_partial_last_day() -> None:
    times = pd.date_range("2026-01-05", periods=24 * 30 - 21, freq="h")
    result = chronological_forecast(_frame(times, 1.0))
    np.testing.assert_allclose(result["actual"], 24.0)


def test_spike_found_with_one_week_of_history() -> None:
    times = pd.date_range("2026-01-05", periods=24 * 7, freq="h")
    values = 1 + np.random.default_rng(0).normal(0, 0.05, len(times))
    values[12] = 100
    result = zscore_anomaly_detection(_frame(times, values))
    assert 100 in result["recorded_consumption"].to_numpy()


def test_night_consumption_is_independent_of_history_length() -> None:
    frames = [
        _frame(pd.date_range("2026-01-05", periods=24 * days, freq="h"), 1.0, meter)
        for meter, days in (("A", 7), ("B", 70))
    ]
    features = build_meter_features(pd.concat(frames))
    assert features["night_consumption"].tolist() == [6.0, 6.0]


def test_import_keeps_local_hour_and_rejects_infinity() -> None:
    rows = pd.DataFrame({
        "meter_id": ["A"] * 4,
        "timestamp": [
            "2026-12-01T02:00:00+05:30", "2026-11-30T21:30:00Z",
            "2026-12-01 04:00:00", "2026-12-01 05:00:00",
        ],
        "energy_kwh": [1, 1, 1, "inf"],
    })
    valid, report = validate_readings_csv(rows)
    assert valid["timestamp"].dt.hour.tolist() == [2, 3, 4]
    assert report["invalid_count"] == 1
