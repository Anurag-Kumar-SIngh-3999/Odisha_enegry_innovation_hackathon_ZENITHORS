from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies.auth import Permission, get_current_user, require_permission
from app.database.connection import get_db
from app.models.entities import ConsumerBill, Meter, Recommendation
from app.models.user import User
from app.schemas.analytics import ConsumptionResponse, RecommendationResponse
from app.schemas.consumer import ConsumerBillResponse, ConsumerDashboardResponse
from app.schemas.meter import MeterResponse
from app.services.reading_analytics import consumption_analytics


router = APIRouter(
    prefix="/consumer",
    tags=["consumer"],
    dependencies=[Depends(require_permission(Permission.CONSUMER_SELF))],
)


def _consumer_profile(user: User):
    profile = user.consumer_profile
    if profile is None:
        raise HTTPException(status_code=404, detail="Consumer profile not found")
    return profile


@router.get("/dashboard", response_model=ConsumerDashboardResponse)
def consumer_dashboard(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConsumerDashboardResponse:
    profile = _consumer_profile(user)
    stats = consumption_analytics(db, consumer_id=profile.id)
    return ConsumerDashboardResponse(
        consumer_number=profile.consumer_number,
        linked_meters=db.query(Meter.id).filter(Meter.consumer_id == profile.id).count(),
        total_consumption_kwh=stats["total_consumption_kwh"],
        average_daily_consumption_kwh=stats["average_daily_consumption_kwh"],
        peak_interval_consumption_kwh=stats["peak_interval_consumption_kwh"],
        daily_trend=stats["daily_trend"],
    )


@router.get("/consumption", response_model=ConsumptionResponse)
def consumer_consumption(
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConsumptionResponse:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must be on or before date_to")
    profile = _consumer_profile(user)
    return ConsumptionResponse(**consumption_analytics(
        db,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
        consumer_id=profile.id,
    ))


@router.get("/meters", response_model=list[MeterResponse])
def consumer_meters(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MeterResponse]:
    profile = _consumer_profile(user)
    meters = (
        db.query(Meter)
        .filter(Meter.consumer_id == profile.id)
        .order_by(Meter.meter_id)
        .all()
    )
    return [
        MeterResponse(
            meter_id=meter.meter_id,
            feeder_code=meter.feeder.feeder_code if meter.feeder else None,
            consumer_category=meter.consumer_category,
            location=meter.location,
            status=meter.status,
            installed_at=meter.installed_at,
        )
        for meter in meters
    ]


@router.get("/bills", response_model=list[ConsumerBillResponse])
def consumer_bills(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConsumerBillResponse]:
    profile = _consumer_profile(user)
    bills = (
        db.query(ConsumerBill)
        .filter(ConsumerBill.consumer_id == profile.id)
        .order_by(ConsumerBill.billing_period_end.desc())
        .all()
    )
    return [ConsumerBillResponse.model_validate(bill) for bill in bills]


@router.get("/recommendations", response_model=list[RecommendationResponse])
def consumer_recommendations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RecommendationResponse]:
    profile = _consumer_profile(user)
    records = (
        db.query(Recommendation)
        .filter(Recommendation.consumer_id == profile.id)
        .order_by(Recommendation.created_at.desc())
        .limit(100)
        .all()
    )
    return [RecommendationResponse.model_validate(record) for record in records]
