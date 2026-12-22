import pandas as pd


def duplicate_records(frame: pd.DataFrame) -> pd.Series:
    subset = [column for column in ("meter_id", "timestamp") if column in frame.columns]
    return frame.duplicated(subset=subset or None, keep=False)


def missing_values(frame: pd.DataFrame) -> dict[str, int]:
    return {column: int(count) for column, count in frame.isna().sum().items()}


def negative_consumption(frame: pd.DataFrame) -> pd.Series:
    if "energy_kwh" not in frame:
        return pd.Series(False, index=frame.index)
    return pd.to_numeric(frame["energy_kwh"], errors="coerce") < 0


def data_quality_report(frame: pd.DataFrame) -> dict:
    missing = {column: int(count) for column, count in frame.isna().sum().items()}
    duplicate_mask = frame.duplicated(
        subset=[column for column in ("meter_id", "timestamp") if column in frame.columns] or None,
        keep=False,
    )
    invalid_mask = pd.Series(False, index=frame.index)
    if "energy_kwh" in frame:
        values = pd.to_numeric(frame["energy_kwh"], errors="coerce")
        invalid_mask = values.isna() | (values < 0)
    if "timestamp" in frame:
        timestamp_mask = pd.to_datetime(frame["timestamp"], errors="coerce", utc=True).isna()
    else:
        timestamp_mask = pd.Series(False, index=frame.index)
    if "meter_id" in frame:
        meter_mask = frame["meter_id"].isna() | frame["meter_id"].astype("string").str.strip().eq("")
    else:
        meter_mask = pd.Series(True, index=frame.index)
    return {
        "row_count": int(len(frame)),
        "missing_values": missing,
        "duplicate_rows": int(duplicate_mask.sum()),
        "invalid_reading_rows": int(invalid_mask.sum()),
        "invalid_timestamp_rows": int(timestamp_mask.sum()),
        "invalid_meter_id_rows": int(meter_mask.sum()),
    }
