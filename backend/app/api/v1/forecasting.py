from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.dependencies.auth import Permission, require_permission
from app.database.connection import get_db
from app.models.entities import ForecastResult
from app.schemas.analytics import ForecastPoint, ForecastResponse, RunAnalyticsRequest
from app.services.ai_service import NoMeterReadingsError, run_forecast


router = APIRouter(prefix="/forecast", tags=["forecast"])


@router.get(
    "",
    response_model=ForecastResponse,
    dependencies=[Depends(require_permission(Permission.UTILITY_ANALYTICS_VIEW))],
)
def get_forecast(
    horizon: int = Query(default=7, ge=1, le=30),
    db: Session = Depends(get_db),
) -> ForecastResponse:
    latest_run = (
        db.query(func.max(ForecastResult.created_at))
        .filter(ForecastResult.horizon == str(horizon))
        .scalar()
    )
    if latest_run is None:
        raise HTTPException(
            status_code=409,
            detail="No stored forecast results are available. Run forecasting first.",
        )
    rows = (
        db.query(ForecastResult)
        .filter(
            ForecastResult.horizon == str(horizon),
            ForecastResult.created_at == latest_run,
        )
        .order_by(ForecastResult.timestamp)
        .all()
    )
    if not rows:
        raise HTTPException(status_code=409, detail="Stored forecast results are unavailable.")
    first = rows[0]
    return ForecastResponse(
        horizon=horizon,
        points=[
            ForecastPoint(
                date=row.timestamp,
                actual=float(row.actual_value) if row.actual_value is not None else None,
                predicted=float(row.predicted_value),
            )
            for row in rows
        ],
        mae=float(first.mae) if first.mae is not None else None,
        rmse=float(first.rmse) if first.rmse is not None else None,
        mape=float(first.mape) if first.mape is not None else None,
        baseline_mae=float(first.baseline_mae) if first.baseline_mae is not None else None,
    )


@router.post(
    "/run",
    response_model=ForecastResponse,
    dependencies=[Depends(require_permission(Permission.ANALYTICS_EXECUTE))],
)
def run_forecast_model(payload: RunAnalyticsRequest, db: Session = Depends(get_db)):
    try:
        result, metrics = run_forecast(db, payload.horizon)
    except NoMeterReadingsError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    points = [
        ForecastPoint(
            date=date,
            actual=float(actual),
            predicted=float(predicted),
        )
        for date, actual, predicted in zip(
            result["test_dates"], result["actual"], result["predicted"]
        )
    ]
    points.extend(
        ForecastPoint(date=date, predicted=float(predicted))
        for date, predicted in zip(result["future_dates"], result["future_predictions"])
    )
    return ForecastResponse(horizon=payload.horizon, points=points, **metrics)
