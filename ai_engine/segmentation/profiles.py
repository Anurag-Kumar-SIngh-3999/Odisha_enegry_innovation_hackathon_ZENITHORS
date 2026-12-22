import pandas as pd


def profile_segment(segment_rows: pd.DataFrame) -> dict:
    return {
        "meter_count": int(len(segment_rows)),
        "average_daily_consumption": float(segment_rows["average_daily_consumption"].mean()),
        "peak_consumption": float(segment_rows["peak_consumption"].mean()),
    }
