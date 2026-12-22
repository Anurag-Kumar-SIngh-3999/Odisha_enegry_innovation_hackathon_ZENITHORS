from datetime import datetime, timedelta

from fastapi import APIRouter, Depends

from app.api.dependencies.auth import Permission, require_permission
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.entities import AnomalyResult, ConsumerSegment, Meter, MeterReading
from app.schemas.dashboard import DashboardSummary
from app.services.reading_analytics import consumption_analytics


router = APIRouter(
    prefix="/dashboard",
    tags=["dashboard"],
    dependencies=[Depends(require_permission(Permission.UTILITY_ANALYTICS_VIEW))],
)


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummary:
    total_meters = db.query(func.count(Meter.id)).scalar() or 0
    active_anomalies = db.query(func.count(AnomalyResult.id)).filter(
        AnomalyResult.status != "resolved"
    ).scalar() or 0
    segment_count = db.query(func.count(func.distinct(ConsumerSegment.cluster_id))).scalar() or 0

    category_rows = (
        db.query(Meter.consumer_category, func.count(Meter.id))
        .filter(Meter.consumer_category.isnot(None))
        .group_by(Meter.consumer_category)
        .all()
    )
    palette = ["#0f766e", "#2563eb", "#7c3aed", "#d97706", "#64748b"]
    category_distribution = [
        {"name": name or "Unclassified", "value": int(count), "fill": palette[index % len(palette)]}
        for index, (name, count) in enumerate(category_rows)
    ]

    all_readings = consumption_analytics(db, page_size=1)
    # Show the latest week that has data, so historical imports are not blank.
    latest = db.query(func.max(MeterReading.timestamp)).scalar()
    current_date = (latest or datetime.utcnow()).date()
    recent = consumption_analytics(
        db,
        date_from=current_date - timedelta(days=6),
        date_to=current_date,
        page_size=1,
    )
    return DashboardSummary(
        total_smart_meters=total_meters,
        total_energy_kwh=all_readings["total_consumption_kwh"],
        average_daily_consumption_kwh=all_readings["average_daily_consumption_kwh"],
        peak_interval_consumption_kwh=all_readings["peak_interval_consumption_kwh"],
        active_anomalies=active_anomalies,
        consumer_segments=segment_count,
        daily_consumption=recent["daily_trend"],
        hourly_demand=recent["hourly_distribution"],
        category_distribution=category_distribution,
        data_source="database",
    )
