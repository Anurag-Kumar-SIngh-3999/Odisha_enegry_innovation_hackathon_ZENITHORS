from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.dependencies.auth import Permission, require_permission
from app.database.connection import get_db
from app.models.entities import AnomalyResult
from app.schemas.analytics import AnomalyResponse, RunAnalyticsRequest
from app.services.ai_service import NoMeterReadingsError, run_anomalies


router = APIRouter(prefix="/anomalies", tags=["anomalies"])


def _stored_anomalies(db: Session, threshold: float, limit: int) -> list[AnomalyResponse]:
    rows = (
        db.query(AnomalyResult)
        .filter(func.abs(AnomalyResult.z_score) >= threshold)
        .order_by(AnomalyResult.timestamp.desc())
        .limit(limit)
        .all()
    )
    return [
        AnomalyResponse(
            meter_id=row.meter_id,
            timestamp=row.timestamp,
            recorded_consumption=row.recorded_consumption,
            expected_consumption=row.expected_consumption,
            z_score=row.z_score,
            anomaly_category=row.category,
            severity=row.severity,
            detection_explanation=row.explanation or "",
        )
        for row in rows
    ]


@router.get(
    "/summary",
    dependencies=[Depends(require_permission(Permission.UTILITY_ANALYTICS_VIEW))],
)
def get_anomaly_summary(db: Session = Depends(get_db)) -> dict:
    severity_rows = (
        db.query(AnomalyResult.severity, func.count(AnomalyResult.id))
        .group_by(AnomalyResult.severity)
        .all()
    )
    category_rows = (
        db.query(AnomalyResult.category, func.count(AnomalyResult.id))
        .group_by(AnomalyResult.category)
        .all()
    )
    return {
        "total": sum(count for _, count in severity_rows),
        "by_severity": [
            {"severity": severity, "count": count}
            for severity, count in severity_rows
        ],
        "by_category": [
            {"category": category, "count": count}
            for category, count in category_rows
        ],
    }


@router.get(
    "",
    response_model=list[AnomalyResponse],
    dependencies=[Depends(require_permission(Permission.UTILITY_ANALYTICS_DETAIL))],
)
def get_anomalies(
    threshold: float = Query(default=3.5, ge=0.5, le=10.0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return _stored_anomalies(db, threshold, limit)


@router.post(
    "/run",
    response_model=list[AnomalyResponse],
    dependencies=[Depends(require_permission(Permission.ANALYTICS_EXECUTE))],
)
def run_anomaly_detection(payload: RunAnalyticsRequest, db: Session = Depends(get_db)):
    try:
        result = run_anomalies(db, payload.threshold)
    except NoMeterReadingsError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return [
        AnomalyResponse(
            meter_id=str(row["meter_id"]),
            timestamp=row["timestamp"].to_pydatetime(),
            recorded_consumption=float(row["recorded_consumption"]),
            expected_consumption=float(row["expected_consumption"]),
            z_score=float(row["z_score"]),
            anomaly_category=str(row["anomaly_category"]),
            severity=str(row["severity"]),
            detection_explanation=str(row["detection_explanation"]),
        )
        for row in result.head(500).to_dict("records")
    ]
