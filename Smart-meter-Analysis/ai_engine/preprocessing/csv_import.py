from __future__ import annotations

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {"meter_id", "timestamp", "energy_kwh"}
OPTIONAL_COLUMNS = {
    "voltage",
    "current",
    "power_factor",
    "feeder_id",
    "consumer_category",
}


DEFAULT_SITE_TIMEZONE = "Asia/Kolkata"


def _to_site_time(value, site_timezone: str):
    """Return local wall-clock time. Values without an offset are already local."""
    if pd.isna(value):
        return pd.NaT
    parsed = pd.to_datetime(str(value), errors="coerce")
    if pd.isna(parsed) or parsed.tzinfo is None:
        return parsed
    return parsed.tz_convert(site_timezone).tz_localize(None)


def validate_readings_csv(
    frame: pd.DataFrame,
    site_timezone: str = DEFAULT_SITE_TIMEZONE,
) -> tuple[pd.DataFrame, dict]:
    data = frame.copy()
    normalized_columns = [str(column).strip().lower() for column in data.columns]
    if len(set(normalized_columns)) != len(normalized_columns):
        raise ValueError("CSV has duplicate columns after trimming and case normalization")
    data.columns = normalized_columns

    missing_columns = REQUIRED_COLUMNS.difference(data.columns)
    if missing_columns:
        raise ValueError(f"CSV is missing required columns: {', '.join(sorted(missing_columns))}")

    for column in OPTIONAL_COLUMNS.difference(data.columns):
        data[column] = None

    data["meter_id"] = data["meter_id"].astype("string").str.strip()
    data.loc[data["meter_id"].eq(""), "meter_id"] = pd.NA
    data["timestamp_parsed"] = pd.to_datetime(
        data["timestamp"].map(lambda value: _to_site_time(value, site_timezone)), errors="coerce"
    )
    data["energy_parsed"] = pd.to_numeric(data["energy_kwh"], errors="coerce")

    row_reasons: dict[int, list[str]] = {}
    valid = pd.Series(True, index=data.index)
    for index in data.index:
        reasons = []
        if pd.isna(data.at[index, "meter_id"]):
            reasons.append("missing_meter_id")
        if pd.isna(data.at[index, "timestamp_parsed"]):
            reasons.append("invalid_timestamp")
        energy = data.at[index, "energy_parsed"]
        if pd.isna(energy) or not np.isfinite(energy):
            reasons.append("invalid_energy_kwh")
        elif energy < 0:
            reasons.append("negative_energy_kwh")
        if reasons:
            valid.at[index] = False
            row_reasons[int(index) + 2] = reasons

    candidate_keys = data.loc[valid, ["meter_id", "timestamp_parsed"]]
    duplicate_mask = candidate_keys.duplicated(keep="first")
    duplicate_indexes = candidate_keys.index[duplicate_mask]
    for index in duplicate_indexes:
        row_reasons.setdefault(int(index) + 2, []).append("duplicate_in_file")
        valid.at[index] = False

    valid_rows = data.loc[valid].copy()
    valid_rows["timestamp"] = valid_rows["timestamp_parsed"]
    valid_rows["energy_kwh"] = valid_rows["energy_parsed"].astype(float)
    for column in ("voltage", "current", "power_factor"):
        valid_rows[column] = pd.to_numeric(valid_rows[column], errors="coerce").replace(
            [np.inf, -np.inf], np.nan
        )
    for column in ("feeder_id", "consumer_category"):
        valid_rows[column] = valid_rows[column].astype("string").str.strip()
        valid_rows.loc[valid_rows[column].eq(""), column] = pd.NA

    missing_values = {
        str(column): int(count)
        for column, count in frame.isna().sum().items()
    }
    invalid_count = len(data) - len(valid_rows)
    issue_rows = [
        {"row": row_number, "reasons": reasons}
        for row_number, reasons in sorted(row_reasons.items())
    ]
    report = {
        "row_count": int(len(data)),
        "valid_count": int(len(valid_rows)),
        "invalid_count": int(invalid_count),
        "duplicate_count": int(len(duplicate_indexes)),
        "missing_values": missing_values,
        "issues": issue_rows[:100],
        "issues_truncated": len(issue_rows) > 100,
    }
    return valid_rows, report
