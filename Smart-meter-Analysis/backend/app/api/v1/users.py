from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies.auth import Permission, require_permission
from app.core.security import hash_password
from app.database.connection import get_db
from app.models.entities import (
    ConsumerBill,
    ConsumerMeterAssignment,
    ConsumerProfile,
    FieldMeterAssignment,
    FieldStaffProfile,
    Meter,
)
from app.models.user import User, UserRole
from app.schemas.consumer import ConsumerBillResponse
from app.schemas.meter import MeterResponse
from app.schemas.users import (
    ConsumerBillCreate,
    MeterAssignmentCreate,
    UserAdminResponse,
    UserCreate,
    UserUpdate,
)
from app.services.audit import record_audit


router = APIRouter(
    prefix="/users",
    tags=["user management"],
    dependencies=[Depends(require_permission(Permission.USERS_MANAGE))],
)


def _response(user: User) -> UserAdminResponse:
    return UserAdminResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        consumer_profile_id=user.consumer_profile.id if user.consumer_profile else None,
        field_profile_id=user.field_profile.id if user.field_profile else None,
    )


def _ensure_role_profile(db: Session, user: User, role: UserRole) -> None:
    if role == UserRole.CONSUMER and user.consumer_profile is None:
        profile = ConsumerProfile(user_id=user.id, consumer_number="pending")
        db.add(profile)
        db.flush()
        profile.consumer_number = f"CON-{profile.id:08d}"
    elif role == UserRole.FIELD_PERSON and user.field_profile is None:
        profile = FieldStaffProfile(user_id=user.id, staff_number="pending")
        db.add(profile)
        db.flush()
        profile.staff_number = f"FLD-{profile.id:08d}"


@router.get("", response_model=list[UserAdminResponse])
def list_users(db: Session = Depends(get_db)) -> list[UserAdminResponse]:
    records = db.query(User).order_by(User.id).all()
    return [_response(user) for user in records]


@router.post("", response_model=UserAdminResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    actor: User = Depends(require_permission(Permission.USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserAdminResponse:
    if db.query(User.id).filter(User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="Email address is already in use")

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=payload.is_active,
    )
    db.add(user)
    db.flush()
    _ensure_role_profile(db, user, user.role)
    record_audit(
        db,
        actor,
        "user.created",
        "user",
        user.id,
        {"role": user.role.value, "is_active": user.is_active},
    )
    db.commit()
    db.refresh(user)
    return _response(user)


@router.get("/{user_id}", response_model=UserAdminResponse)
def get_user(user_id: int, db: Session = Depends(get_db)) -> UserAdminResponse:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return _response(user)


@router.get("/{user_id}/meters", response_model=list[MeterResponse])
def list_user_meters(user_id: int, db: Session = Depends(get_db)) -> list[MeterResponse]:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == UserRole.CONSUMER and user.consumer_profile is not None:
        meters = db.query(Meter).filter(Meter.consumer_id == user.consumer_profile.id).all()
    elif user.role == UserRole.FIELD_PERSON and user.field_profile is not None:
        meters = (
            db.query(Meter)
            .join(FieldMeterAssignment, FieldMeterAssignment.meter_id == Meter.meter_id)
            .filter(FieldMeterAssignment.field_staff_id == user.field_profile.id)
            .all()
        )
    else:
        return []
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


@router.get("/{user_id}/bills", response_model=list[ConsumerBillResponse])
def list_user_bills(
    user_id: int,
    db: Session = Depends(get_db),
) -> list[ConsumerBillResponse]:
    user = db.query(User).filter(User.id == user_id, User.role == UserRole.CONSUMER).first()
    if user is None or user.consumer_profile is None:
        raise HTTPException(status_code=404, detail="Consumer account not found")
    bills = (
        db.query(ConsumerBill)
        .filter(ConsumerBill.consumer_id == user.consumer_profile.id)
        .order_by(ConsumerBill.billing_period_end.desc())
        .all()
    )
    return [ConsumerBillResponse.model_validate(bill) for bill in bills]


@router.patch("/{user_id}", response_model=UserAdminResponse)
def update_user(
    user_id: int,
    payload: UserUpdate,
    actor: User = Depends(require_permission(Permission.USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserAdminResponse:
    user = db.query(User).filter(User.id == user_id).with_for_update().first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    updates = payload.model_dump(exclude_unset=True)
    for field in ("full_name", "email"):
        if field in updates and updates[field] is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be null")
    if "email" in updates and db.query(User.id).filter(
        User.email == updates["email"], User.id != user.id
    ).first():
        raise HTTPException(status_code=409, detail="Email address is already in use")

    old_role = user.role
    new_role = updates.get("role", user.role)
    new_active = updates.get("is_active", user.is_active)
    is_removing_active_admin = (
        user.role == UserRole.ADMIN
        and user.is_active
        and (new_role != UserRole.ADMIN or not new_active)
    )
    if is_removing_active_admin:
        active_admins = db.query(User.id).filter(
            User.role == UserRole.ADMIN, User.is_active.is_(True)
        ).with_for_update().all()
        if len(active_admins) <= 1:
            raise HTTPException(
                status_code=409,
                detail="At least one active administrator must remain",
            )
    if user.id == actor.id and (
        new_role != UserRole.ADMIN or not new_active
    ):
        raise HTTPException(status_code=409, detail="You cannot disable or demote your own account")

    old_values = {
        key: getattr(user, key).value if key == "role" else getattr(user, key)
        for key in updates
    }
    for key, value in updates.items():
        setattr(user, key, value)
    if user.role != old_role:
        _ensure_role_profile(db, user, user.role)
    details = {}
    for key, old_value in old_values.items():
        new_value = getattr(user, key)
        details[key] = {
            "from": old_value.value if isinstance(old_value, UserRole) else old_value,
            "to": new_value.value if isinstance(new_value, UserRole) else new_value,
        }
    record_audit(db, actor, "user.updated", "user", user.id, details)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Account update conflicts with an existing user record",
        ) from error
    db.refresh(user)
    return _response(user)


@router.post("/{user_id}/meters", status_code=status.HTTP_204_NO_CONTENT)
def assign_consumer_meter(
    user_id: int,
    payload: MeterAssignmentCreate,
    actor: User = Depends(require_permission(Permission.CONSUMER_MANAGE)),
    db: Session = Depends(get_db),
) -> Response:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None or user.role != UserRole.CONSUMER or user.consumer_profile is None:
        raise HTTPException(status_code=404, detail="Consumer account not found")
    meter = db.query(Meter).filter(Meter.meter_id == payload.meter_id).with_for_update().first()
    if meter is None:
        raise HTTPException(status_code=404, detail="Meter not found")
    if meter.consumer_id not in {None, user.consumer_profile.id}:
        raise HTTPException(status_code=409, detail="Meter is already linked to another consumer")
    active_assignment = db.query(ConsumerMeterAssignment).filter(
        ConsumerMeterAssignment.consumer_id == user.consumer_profile.id,
        ConsumerMeterAssignment.meter_id == meter.meter_id,
        ConsumerMeterAssignment.unlinked_at.is_(None),
    ).first()
    if active_assignment is not None and meter.consumer_id != user.consumer_profile.id:
        raise HTTPException(status_code=409, detail="Consumer meter assignment is inconsistent")
    if active_assignment is None:
        meter.consumer_id = user.consumer_profile.id
        db.add(ConsumerMeterAssignment(
            consumer_id=user.consumer_profile.id,
            meter_id=meter.meter_id,
            assigned_by_user_id=actor.id,
        ))
        record_audit(
            db, actor, "consumer.meter_assigned", "meter", meter.meter_id,
            {"consumer_user_id": user.id},
        )
        try:
            db.commit()
        except IntegrityError as error:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Consumer meter assignment changed concurrently; refresh and try again",
            ) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{user_id}/meters/{meter_id}", status_code=status.HTTP_204_NO_CONTENT)
def unassign_consumer_meter(
    user_id: int,
    meter_id: str,
    actor: User = Depends(require_permission(Permission.CONSUMER_MANAGE)),
    db: Session = Depends(get_db),
) -> Response:
    user = db.query(User).filter(User.id == user_id, User.role == UserRole.CONSUMER).first()
    meter = db.query(Meter).filter(Meter.meter_id == meter_id).with_for_update().first()
    if user is None or user.consumer_profile is None or meter is None:
        raise HTTPException(status_code=404, detail="Consumer meter link not found")
    if meter.consumer_id != user.consumer_profile.id:
        raise HTTPException(status_code=404, detail="Consumer meter link not found")
    assignment = db.query(ConsumerMeterAssignment).filter(
        ConsumerMeterAssignment.consumer_id == user.consumer_profile.id,
        ConsumerMeterAssignment.meter_id == meter.meter_id,
        ConsumerMeterAssignment.unlinked_at.is_(None),
    ).with_for_update().first()
    if assignment is None:
        raise HTTPException(status_code=409, detail="Active consumer meter assignment is missing")
    assignment.unlinked_at = datetime.utcnow()
    meter.consumer_id = None
    record_audit(
        db, actor, "consumer.meter_unassigned", "meter", meter.meter_id,
        {"consumer_user_id": user.id},
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{user_id}/field-assignments", status_code=status.HTTP_201_CREATED)
def assign_field_meter(
    user_id: int,
    payload: MeterAssignmentCreate,
    actor: User = Depends(require_permission(Permission.FIELD_MANAGE)),
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None or user.role != UserRole.FIELD_PERSON or user.field_profile is None:
        raise HTTPException(status_code=404, detail="Field-person account not found")
    if db.query(Meter.id).filter(Meter.meter_id == payload.meter_id).first() is None:
        raise HTTPException(status_code=404, detail="Meter not found")
    existing = db.query(FieldMeterAssignment).filter(
        FieldMeterAssignment.field_staff_id == user.field_profile.id,
        FieldMeterAssignment.meter_id == payload.meter_id,
    ).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Meter is already assigned to this field person")

    assignment = FieldMeterAssignment(
        field_staff_id=user.field_profile.id,
        meter_id=payload.meter_id,
        assigned_by_user_id=actor.id,
    )
    db.add(assignment)
    record_audit(
        db, actor, "field.meter_assigned", "meter", payload.meter_id,
        {"field_user_id": user.id},
    )
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Field assignment changed concurrently; refresh and try again",
        ) from error
    return {"field_user_id": user.id, "meter_id": payload.meter_id}


@router.delete(
    "/{user_id}/field-assignments/{meter_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def unassign_field_meter(
    user_id: int,
    meter_id: str,
    actor: User = Depends(require_permission(Permission.FIELD_MANAGE)),
    db: Session = Depends(get_db),
) -> Response:
    user = db.query(User).filter(User.id == user_id, User.role == UserRole.FIELD_PERSON).first()
    if user is None or user.field_profile is None:
        raise HTTPException(status_code=404, detail="Field-person account not found")
    assignment = db.query(FieldMeterAssignment).filter(
        FieldMeterAssignment.field_staff_id == user.field_profile.id,
        FieldMeterAssignment.meter_id == meter_id,
    ).first()
    if assignment is None:
        raise HTTPException(status_code=404, detail="Field assignment not found")
    db.delete(assignment)
    record_audit(
        db, actor, "field.meter_unassigned", "meter", meter_id,
        {"field_user_id": user.id},
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{user_id}/bills",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
)
def create_consumer_bill(
    user_id: int,
    payload: ConsumerBillCreate,
    actor: User = Depends(require_permission(Permission.CONSUMER_MANAGE)),
    db: Session = Depends(get_db),
) -> dict:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None or user.role != UserRole.CONSUMER or user.consumer_profile is None:
        raise HTTPException(status_code=404, detail="Consumer account not found")
    existing = db.query(ConsumerBill.id).filter(
        ConsumerBill.consumer_id == user.consumer_profile.id,
        ConsumerBill.bill_number == payload.bill_number,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="Bill number already exists for this consumer")
    bill = ConsumerBill(consumer_id=user.consumer_profile.id, **payload.model_dump())
    db.add(bill)
    db.flush()
    record_audit(
        db, actor, "consumer.bill_created", "consumer_bill", bill.id,
        {"consumer_user_id": user.id, "bill_number": bill.bill_number},
    )
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Bill number already exists for this consumer",
        ) from error
    db.refresh(bill)
    return {
        "id": bill.id,
        "bill_number": bill.bill_number,
        "consumer_user_id": user.id,
        "status": bill.status,
    }
