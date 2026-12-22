from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from ai_engine.anomaly_detection.zscore import zscore_anomaly_detection
from ai_engine.evaluation.metrics import mae, mape, rmse
from ai_engine.forecasting.forecast import chronological_forecast
from ai_engine.preprocessing.feature_engineering import build_meter_features
from ai_engine.segmentation.kmeans import segment_consumers
from app.models.entities import (
    AnomalyResult,
    ConsumerSegment,
    ForecastResult,
    MeterReading,
)


class NoMeterReadingsError(ValueError):
    pass


def _readings_frame(db: Session) -> pd.DataFrame:
    readings = db.query(MeterReading).order_by(MeterReading.timestamp).all()
    if not readings:
        raise NoMeterReadingsError(
            "No meter readings are imported. Import a CSV before running analytics."
        )
    return pd.DataFrame([{
        "meter_id": row.meter_id,
        "timestamp": row.timestamp,
        "energy_kwh": float(row.energy_kwh),
        "consumer_category": row.consumer_category,
    } for row in readings])


def run_anomalies(db: Session, threshold: float = 3.5) -> pd.DataFrame:
    result = zscore_anomaly_detection(_readings_frame(db), threshold=threshold)
    db.query(AnomalyResult).delete()
    for row in result.to_dict("records"):
        db.add(AnomalyResult(
            meter_id=str(row["meter_id"]),
            timestamp=row["timestamp"].to_pydatetime(),
            category=str(row["anomaly_category"]),
            severity=str(row["severity"]),
            z_score=float(row["z_score"]),
            recorded_consumption=float(row["recorded_consumption"]),
            expected_consumption=float(row["expected_consumption"]),
            explanation=str(row["detection_explanation"]),
            status="open",
        ))
    db.commit()
    return result


def run_segmentation(db: Session, cluster_count: int = 3):
    features = build_meter_features(_readings_frame(db))
    assignments, summary = segment_consumers(features, cluster_count=cluster_count)
    db.query(ConsumerSegment).delete()
    for row in assignments.to_dict("records"):
        db.add(ConsumerSegment(
            meter_id=str(row["meter_id"]),
            cluster_id=int(row["cluster_id"]),
            segment_label=str(row["segment_label"]),
            profile_summary=(
                f"Average daily consumption {float(row['average_daily_consumption']):.3f} kWh; "
                f"peak interval {float(row['peak_consumption']):.3f} kWh."
            ),
            average_daily_consumption=float(row["average_daily_consumption"]),
            peak_consumption=float(row["peak_consumption"]),
            night_consumption=float(row["night_consumption"]),
            consumption_variability=float(row["consumption_variability"]),
            peak_to_average_ratio=float(row["peak_to_average_ratio"]),
        ))
    db.commit()
    return assignments, summary


def run_forecast(db: Session, horizon: int = 7):
    frame = _readings_frame(db)
    result = chronological_forecast(frame, horizon=horizon)

    test_actual = result["actual"]
    test_predicted = result["predicted"]
    metrics = {
        "mae": mae(test_actual, test_predicted),
        "rmse": rmse(test_actual, test_predicted),
        "mape": mape(test_actual, test_predicted),
        "baseline_mae": mae(test_actual, result["baseline"]),
    }

    db.query(ForecastResult).delete()
    created_at = datetime.now(timezone.utc).replace(tzinfo=None)
    for date, actual, predicted in zip(
        result["test_dates"], result["actual"], result["predicted"]
    ):
        db.add(ForecastResult(
            meter_id=None,
            horizon=str(horizon),
            actual_value=float(actual),
            predicted_value=float(predicted),
            is_future=False,
            timestamp=pd.Timestamp(date).to_pydatetime().replace(tzinfo=None),
            mae=metrics["mae"],
            rmse=metrics["rmse"],
            mape=metrics["mape"],
            baseline_mae=metrics["baseline_mae"],
            created_at=created_at,
        ))
    for date, predicted in zip(result["future_dates"], result["future_predictions"]):
        db.add(ForecastResult(
            meter_id=None,
            horizon=str(horizon),
            actual_value=None,
            predicted_value=float(predicted),
            is_future=True,
            timestamp=pd.Timestamp(date).to_pydatetime().replace(tzinfo=None),
            mae=metrics["mae"],
            rmse=metrics["rmse"],
            mape=metrics["mape"],
            baseline_mae=metrics["baseline_mae"],
            created_at=created_at,
        ))
    db.commit()
    return result, metrics
