from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.api.dependencies.auth import require_authenticated_user
from app.models import entities, user  # noqa: F401
from app.api.v1.auth import router as auth_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.meters import router as meters_router
from app.api.v1.anomalies import router as anomalies_router
from app.api.v1.segmentation import router as segmentation_router
from app.api.v1.forecasting import router as forecasting_router
from app.api.v1.consumption import router as consumption_router
from app.api.v1.peak_demand import router as peak_demand_router
from app.api.v1.recommendations import router as recommendations_router
from app.api.v1.uploads import router as uploads_router
from app.api.v1.users import router as users_router
from app.api.v1.consumer import router as consumer_router
from app.api.v1.field import router as field_router
from app.api.v1.audit import router as audit_router


settings = get_settings()

app = FastAPI(
    title="GRIDWISE API",
    description="Smart meter analytics and energy intelligence API",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix=settings.api_v1_prefix)
protected = [Depends(require_authenticated_user)]
app.include_router(dashboard_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(meters_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(anomalies_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(segmentation_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(forecasting_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(consumption_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(peak_demand_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(recommendations_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(uploads_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(users_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(consumer_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(field_router, prefix=settings.api_v1_prefix, dependencies=protected)
app.include_router(audit_router, prefix=settings.api_v1_prefix, dependencies=protected)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}


@app.get(f"{settings.api_v1_prefix}/health")
def api_health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name, "api_version": "v1"}
