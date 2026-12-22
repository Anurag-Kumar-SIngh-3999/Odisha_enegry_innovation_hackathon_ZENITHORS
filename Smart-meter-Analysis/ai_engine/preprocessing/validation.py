import pandas as pd


def validate_timestamps(frame: pd.DataFrame) -> pd.Series:
    if "timestamp" not in frame:
        return pd.Series(False, index=frame.index)
    parsed = pd.to_datetime(frame["timestamp"], errors="coerce", utc=True)
    return parsed.isna()


def validate_meter_ids(frame: pd.DataFrame) -> pd.Series:
    if "meter_id" not in frame:
        return pd.Series(True, index=frame.index)
    return frame["meter_id"].isna() | frame["meter_id"].astype("string").str.strip().eq("")


def invalid_readings(frame: pd.DataFrame) -> pd.Series:
    if "energy_kwh" not in frame:
        return pd.Series(True, index=frame.index)
    values = pd.to_numeric(frame["energy_kwh"], errors="coerce")
    return values.isna() | (values < 0)
