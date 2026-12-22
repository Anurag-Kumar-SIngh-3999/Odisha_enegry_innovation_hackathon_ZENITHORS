import numpy as np
import pandas as pd


def zscore_anomaly_detection(
    frame: pd.DataFrame,
    threshold: float = 3.5,
) -> pd.DataFrame:
    data = frame.copy()
    required = {"meter_id", "timestamp", "energy_kwh"}
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    data["timestamp"] = pd.to_datetime(data["timestamp"], errors="coerce", utc=True)
    data["energy_kwh"] = pd.to_numeric(data["energy_kwh"], errors="coerce")
    data["energy_kwh"] = data["energy_kwh"].replace([np.inf, -np.inf], np.nan)
    data = data.dropna(subset=["meter_id", "timestamp", "energy_kwh"])
    data["hour"] = data["timestamp"].dt.hour

    # Median and MAD, so a spike cannot hide itself by inflating mean and std.
    # Median baseline per meter and hour (split by weekday/weekend when possible),
    # so a spike cannot hide itself by inflating a mean and standard deviation.
    data["weekend"] = data["timestamp"].dt.dayofweek >= 5
    expected = data.groupby("meter_id")["energy_kwh"].transform("median")
    for keys, minimum in ((["meter_id", "hour"], 3), (["meter_id", "weekend", "hour"], 4)):
        grouped = data.groupby(keys)["energy_kwh"]
        expected = expected.mask(grouped.transform("count") >= minimum, grouped.transform("median"))
    expected = expected.to_numpy()

    # One relative spread per meter is far steadier than a spread per small hourly group.
    residual = data["energy_kwh"].to_numpy() - expected
    relative = pd.Series(np.abs(residual) / np.maximum(expected, 0.01), index=data.index)
    spread = 1.4826 * relative.groupby(data["meter_id"]).transform("median").to_numpy()
    scale = np.maximum(expected, 0.2) * np.maximum(spread, 0.05)
    z_scores = np.clip(residual / scale, -999999, 999999)
    data["expected_consumption"] = expected
    data["z_score"] = z_scores

    anomalies = data.loc[np.abs(z_scores) > threshold].copy()
    anomalies["anomaly_category"] = np.where(anomalies["z_score"] > 0, "high_consumption", "low_consumption")
    anomalies["severity"] = np.select(
        [np.abs(anomalies["z_score"]) >= 5, np.abs(anomalies["z_score"]) >= 4],
        ["high", "medium"],
        default="low",
    )
    anomalies["detection_explanation"] = (
        "Absolute robust (median/MAD) Z-Score exceeds the configured threshold of "
        + str(threshold)
        + "; this is an analytical observation, not confirmed theft or tampering."
    )
    return anomalies[
        ["meter_id", "timestamp", "energy_kwh", "expected_consumption", "z_score",
         "anomaly_category", "severity", "detection_explanation"]
    ].rename(columns={"energy_kwh": "recorded_consumption"})
