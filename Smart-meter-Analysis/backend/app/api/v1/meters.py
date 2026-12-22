from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.dependencies.auth import Permission, require_permission
from app.database.connection import get_db
from app.models.entities import Feeder, Meter
from app.models.user import User
from app.schemas.meter import MeterCreate, MeterResponse, MeterUpdate
from app.services.audit import record_audit


router = APIRouter(prefix="/meters", tags=["meters"])


@router.get(
    "",
    response_model=dict,
    dependencies=[Depends(require_permission(Permission.METER_READ))],
)
def list_meters(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    search: str | None = Query(default=None, max_length=50),
    category: str | None = Query(default=None, max_length=50),
    db: Session = Depends(get_db),
) -> dict:
    query = db.query(Meter)
    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(Meter.meter_id.ilike(pattern), Meter.location.ilike(pattern)))
    if category:
        query = query.filter(Meter.consumer_category == category)

    total = query.count()
    meters = query.order_by(Meter.meter_id).offset((page - 1) * page_size).limit(page_size).all()
    items = [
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
    return {
        "items": [item.model_dump(mode="json") for item in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get(
    "/{meter_id}",
    response_model=MeterResponse,
    dependencies=[Depends(require_permission(Permission.METER_READ))],
)
def get_meter(meter_id: str, db: Session = Depends(get_db)) -> MeterResponse:
    meter = db.query(Meter).filter(Meter.meter_id == meter_id).first()
    if meter is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meter not found")
    return MeterResponse(
        meter_id=meter.meter_id,
        feeder_code=meter.feeder.feeder_code if meter.feeder else None,
        consumer_category=meter.consumer_category,
        location=meter.location,
        status=meter.status,
        installed_at=meter.installed_at,
    )


@router.patch(
    "/{meter_id}",
    response_model=MeterResponse,
    dependencies=[Depends(require_permission(Permission.METER_MANAGE))],
)
def update_meter(
    meter_id: str,
    payload: MeterUpdate,
    actor: User = Depends(require_permission(Permission.METER_MANAGE)),
    db: Session = Depends(get_db),
) -> MeterResponse:
    meter = db.query(Meter).filter(Meter.meter_id == meter_id).first()
    if meter is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meter not found")

    updates = payload.model_dump(exclude_unset=True)
    old_values = {
        "feeder_code": meter.feeder.feeder_code if meter.feeder else None,
        "consumer_category": meter.consumer_category,
        "location": meter.location,
        "status": meter.status,
    }
    if "feeder_code" in updates:
        feeder_code = updates.pop("feeder_code")
        feeder = None
        if feeder_code is not None:
            feeder = db.query(Feeder).filter(Feeder.feeder_code == feeder_code).first()
            if feeder is None:
                feeder = Feeder(feeder_code=feeder_code)
                db.add(feeder)
                db.flush()
        meter.feeder = feeder
    for field, value in updates.items():
        setattr(meter, field, value)
    new_values = {
        "feeder_code": meter.feeder.feeder_code if meter.feeder else None,
        "consumer_category": meter.consumer_category,
        "location": meter.location,
        "status": meter.status,
    }
    record_audit(
        db,
        actor,
        "meter.updated",
        "meter",
        meter.meter_id,
        {
            field: {"from": old_values[field], "to": new_values[field]}
            for field in payload.model_fields_set
        },
    )
    db.commit()
    db.refresh(meter)
    return MeterResponse(
        meter_id=meter.meter_id,
        feeder_code=meter.feeder.feeder_code if meter.feeder else None,
        consumer_category=meter.consumer_category,
        location=meter.location,
        status=meter.status,
        installed_at=meter.installed_at,
    )


@router.post(
    "",
    response_model=MeterResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(Permission.METER_MANAGE))],
)
def create_meter(
    payload: MeterCreate,
    actor: User = Depends(require_permission(Permission.METER_MANAGE)),
    db: Session = Depends(get_db),
) -> MeterResponse:
    existing = db.query(Meter).filter(Meter.meter_id == payload.meter_id).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Meter ID already exists")

    feeder = None
    if payload.feeder_code:
        feeder = db.query(Feeder).filter(Feeder.feeder_code == payload.feeder_code).first()
        if feeder is None:
            feeder = Feeder(feeder_code=payload.feeder_code)
            db.add(feeder)
            db.flush()

    meter = Meter(
        meter_id=payload.meter_id,
        feeder_id=feeder.id if feeder else None,
        consumer_category=payload.consumer_category,
        location=payload.location,
        status=payload.status,
    )
    db.add(meter)
    db.flush()
    record_audit(db, actor, "meter.created", "meter", meter.meter_id, {
        "status": meter.status,
        "feeder_code": feeder.feeder_code if feeder else None,
    })
    db.commit()
    db.refresh(meter)
    return MeterResponse(
        meter_id=meter.meter_id,
        feeder_code=feeder.feeder_code if feeder else None,
        consumer_category=meter.consumer_category,
        location=meter.location,
        status=meter.status,
        installed_at=meter.installed_at,
    )
