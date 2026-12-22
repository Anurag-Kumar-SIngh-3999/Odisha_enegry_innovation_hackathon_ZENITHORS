from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import Permission, require_permission
from app.database.connection import get_db
from app.schemas.analytics import PeakDemandResponse
from app.services.reading_analytics import peak_demand_analytics


router = APIRouter(
    prefix="/peak-demand",
    tags=["peak demand"],
    dependencies=[Depends(require_permission(Permission.UTILITY_ANALYTICS_VIEW))],
)


@router.get("", response_model=PeakDemandResponse)
def get_peak_demand(db: Session = Depends(get_db)) -> PeakDemandResponse:
    return PeakDemandResponse(**peak_demand_analytics(db))
