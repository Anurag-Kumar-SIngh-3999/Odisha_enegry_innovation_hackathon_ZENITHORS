from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.dependencies.auth import Permission, require_permission
from app.database.connection import get_db
from app.models.entities import ConsumerSegment
from app.schemas.analytics import RunAnalyticsRequest, SegmentResponse
from app.services.ai_service import NoMeterReadingsError, run_segmentation


router = APIRouter(prefix="/segmentation", tags=["segmentation"])


@router.get(
    "",
    response_model=list[SegmentResponse],
    dependencies=[Depends(require_permission(Permission.UTILITY_ANALYTICS_DETAIL))],
)
def get_segments(
    limit: int = Query(default=500, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[SegmentResponse]:
    records = (
        db.query(ConsumerSegment)
        .order_by(ConsumerSegment.cluster_id, ConsumerSegment.meter_id)
        .limit(limit)
        .all()
    )
    if not records:
        raise HTTPException(
            status_code=409,
            detail="No stored segmentation results are available. Run segmentation first.",
        )
    return [
        SegmentResponse(
            meter_id=row.meter_id,
            cluster_id=row.cluster_id,
            segment_label=row.segment_label,
            average_daily_consumption=row.average_daily_consumption,
            peak_consumption=row.peak_consumption,
            night_consumption=row.night_consumption,
            consumption_variability=row.consumption_variability,
            peak_to_average_ratio=row.peak_to_average_ratio,
        )
        for row in records
    ]


@router.get(
    "/summary",
    dependencies=[Depends(require_permission(Permission.UTILITY_ANALYTICS_VIEW))],
)
def get_segment_summary(db: Session = Depends(get_db)) -> list[dict]:
    rows = (
        db.query(
            ConsumerSegment.cluster_id,
            ConsumerSegment.segment_label,
            func.count(ConsumerSegment.id).label("meter_count"),
            func.avg(ConsumerSegment.average_daily_consumption).label("average_daily_consumption"),
            func.avg(ConsumerSegment.peak_consumption).label("peak_consumption"),
            func.avg(ConsumerSegment.night_consumption).label("night_consumption"),
        )
        .group_by(ConsumerSegment.cluster_id, ConsumerSegment.segment_label)
        .order_by(ConsumerSegment.cluster_id)
        .all()
    )
    return [
        {
            "cluster_id": row.cluster_id,
            "segment_label": row.segment_label,
            "meter_count": row.meter_count,
            "average_daily_consumption": (
                float(row.average_daily_consumption)
                if row.average_daily_consumption is not None
                else None
            ),
            "peak_consumption": (
                float(row.peak_consumption) if row.peak_consumption is not None else None
            ),
            "night_consumption": (
                float(row.night_consumption) if row.night_consumption is not None else None
            ),
        }
        for row in rows
    ]


@router.post(
    "/run",
    response_model=list[SegmentResponse],
    dependencies=[Depends(require_permission(Permission.ANALYTICS_EXECUTE))],
)
def run_segment_models(payload: RunAnalyticsRequest, db: Session = Depends(get_db)):
    try:
        assignments, _ = run_segmentation(db, payload.cluster_count)
    except NoMeterReadingsError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return [
        SegmentResponse(
            meter_id=str(row["meter_id"]),
            cluster_id=int(row["cluster_id"]),
            segment_label=str(row["segment_label"]),
            average_daily_consumption=float(row["average_daily_consumption"]),
            peak_consumption=float(row["peak_consumption"]),
            night_consumption=float(row["night_consumption"]),
            consumption_variability=float(row["consumption_variability"]),
            peak_to_average_ratio=float(row["peak_to_average_ratio"]),
        )
        for row in assignments.to_dict("records")
    ]
