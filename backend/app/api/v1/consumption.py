from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import Permission, require_permission
from app.database.connection import get_db
from app.models.user import User, UserRole
from app.schemas.analytics import ConsumptionResponse
from app.services.reading_analytics import consumption_analytics


router = APIRouter(prefix="/consumption", tags=["consumption"])


@router.get("", response_model=ConsumptionResponse)
def get_consumption(
    meter_id: str | None = Query(default=None, max_length=50),
    category: str | None = Query(default=None, max_length=50),
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(require_permission(Permission.UTILITY_ANALYTICS_VIEW)),
) -> ConsumptionResponse:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must be on or before date_to")
    if user.role == UserRole.OFFICER and meter_id is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Meter-level consumption access is restricted",
        )
    return ConsumptionResponse(**consumption_analytics(
        db,
        meter_id,
        category,
        date_from,
        date_to,
        page,
        page_size,
        include_meter_details=user.role != UserRole.OFFICER,
    ))
