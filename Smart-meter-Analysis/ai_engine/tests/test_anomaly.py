import numpy as np
import pandas as pd

from ai_engine.anomaly_detection.zscore import zscore_anomaly_detection


def test_zscore_detects_reproducible_high_outlier() -> None:
    timestamps = pd.date_range("2027-01-01", periods=8, freq="h")
    frame = pd.DataFrame({
        "meter_id": ["GW-001"] * 8,
        "timestamp": timestamps,
        "energy_kwh": [10, 10, 10, 10, 10, 10, 10, 100],
    })
    # The high outlier is isolated in its own hour; use all readings as historical
    frame["hour"] = frame["timestamp"].dt.hour
    result = zscore_anomaly_detection(frame, threshold=2.0)
    assert len(result) >= 1
    assert result["anomaly_category"].isin(["high_consumption"]).any()
