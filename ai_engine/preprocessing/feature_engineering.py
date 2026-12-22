import pandas as pd


def build_meter_features(frame: pd.DataFrame) -> pd.DataFrame:
    data = frame.copy()
    data["timestamp"] = pd.to_datetime(data["timestamp"], errors="coerce", utc=True)
    data["energy_kwh"] = pd.to_numeric(data["energy_kwh"], errors="coerce")
    data = data.dropna(subset=["meter_id", "timestamp", "energy_kwh"])
    data["hour"] = data["timestamp"].dt.hour
    data["date"] = data["timestamp"].dt.date

    daily = data.groupby(["meter_id", "date"], as_index=False)["energy_kwh"].sum()
    night = data[data["hour"].between(0, 5)].groupby("meter_id", as_index=False)["energy_kwh"].sum()
    night = night.rename(columns={"energy_kwh": "night_consumption"})
    # Average per recorded day, so history length does not change the value.
    night["night_consumption"] /= night["meter_id"].map(data.groupby("meter_id")["date"].nunique())
    features = daily.groupby("meter_id").agg(
        average_daily_consumption=("energy_kwh", "mean"),
        consumption_variability=("energy_kwh", "std"),
    ).reset_index()
    peaks = data.groupby("meter_id")["energy_kwh"].max().reset_index(name="peak_consumption")
    features = features.merge(peaks, on="meter_id", how="left").merge(night, on="meter_id", how="left")
    features["consumption_variability"] = features["consumption_variability"].fillna(0)
    features["night_consumption"] = features["night_consumption"].fillna(0)
    features["peak_to_average_ratio"] = features["peak_consumption"] / features["average_daily_consumption"].clip(lower=0.0001)
    return features


def missing_intervals(frame: pd.DataFrame, interval_minutes: int = 60) -> pd.DataFrame:
    data = frame.copy()
    data["timestamp"] = pd.to_datetime(data["timestamp"], errors="coerce", utc=True)
    records = []
    for meter_id, meter_frame in data.dropna(subset=["meter_id", "timestamp"]).groupby("meter_id"):
        timestamps = meter_frame["timestamp"].sort_values().drop_duplicates()
        differences = timestamps.diff().dt.total_seconds().div(60)
        expected = differences > interval_minutes
        records.extend({
            "meter_id": meter_id,
            "from_timestamp": timestamps.iloc[index - 1].isoformat(),
            "to_timestamp": timestamps.iloc[index].isoformat(),
            "gap_minutes": float(differences.iloc[index]),
        } for index in range(1, len(timestamps)) if expected.iloc[index])
    return pd.DataFrame(records)
