from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import Permission, require_permission
from app.database.connection import get_db
from app.models.entities import Recommendation
from app.schemas.analytics import RecommendationResponse


router = APIRouter(
    prefix="/recommendations",
    tags=["recommendations"],
    dependencies=[Depends(require_permission(Permission.UTILITY_ANALYTICS_VIEW))],
)


@router.get("", response_model=list[RecommendationResponse])
def get_recommendations(
    limit: int = 100,
    db: Session = Depends(get_db),
) -> list[RecommendationResponse]:
    records = (
        db.query(Recommendation)
        .filter(Recommendation.consumer_id.is_(None))
        .order_by(Recommendation.created_at.desc())
        .limit(max(1, min(limit, 200)))
        .all()
    )
    return [RecommendationResponse.model_validate(record) for record in records]
