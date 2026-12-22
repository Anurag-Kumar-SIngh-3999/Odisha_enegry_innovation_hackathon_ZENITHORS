from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import Permission, require_permission
from app.database.connection import get_db
from app.models.entities import (
    FieldActivityReport,
    FieldMeterAssignment,
    FieldStaffProfile,
    InspectionTask,
    Meter,
    MeterEvent,
    PowerFailureReport,
)
from app.models.user import User, UserRole
from app.schemas.field import (
    FieldActivityReportCreate,
    FieldActivityReportResponse,
    FieldMeterResponse,
    InspectionTaskCreate,
    InspectionTaskResponse,
    InspectionTaskUpdate,
    MeterEventCreate,
    MeterEventResponse,
    PowerFailureReportCreate,
    PowerFailureReportResponse,
)
from app.services.audit import record_audit


router = APIRouter(
    prefix="/field",
    tags=["field operations"],
    dependencies=[Depends(require_permission(Permission.FIELD_SELF))],
)


def _field_profile(user: User) -> FieldStaffProfile:
    if user.field_profile is None:
        raise HTTPException(status_code=404, detail="Field profile not found")
    return user.field_profile


def _assigned_meter_query(db: Session, user: User):
    query = db.query(Meter)
    if user.role != UserRole.ADMIN:
        profile = _field_profile(user)
        query = query.join(
            FieldMeterAssignment,
            FieldMeterAssignment.meter_id == Meter.meter_id,
        ).filter(FieldMeterAssignment.field_staff_id == profile.id)
    return query


def _require_meter_access(db: Session, user: User, meter_id: str) -> Meter:
    meter = _assigned_meter_query(db, user).filter(Meter.meter_id == meter_id).first()
    if meter is None:
        raise HTTPException(status_code=404, detail="Assigned meter not found")
    return meter


@router.get("/meters", response_model=list[FieldMeterResponse])
def list_assigned_meters(
    user: User = Depends(require_permission(Permission.FIELD_SELF)),
    db: Session = Depends(get_db),
) -> list[FieldMeterResponse]:
    meters = _assigned_meter_query(db, user).order_by(Meter.meter_id).all()
    return [
        FieldMeterResponse(
            meter_id=meter.meter_id,
            feeder_code=meter.feeder.feeder_code if meter.feeder else None,
            location=meter.location,
            status=meter.status,
        )
        for meter in meters
    ]


@router.get("/meters/{meter_id}", response_model=FieldMeterResponse)
def get_assigned_meter(
    meter_id: str,
    user: User = Depends(require_permission(Permission.FIELD_SELF)),
    db: Session = Depends(get_db),
) -> FieldMeterResponse:
    meter = _require_meter_access(db, user, meter_id)
    return FieldMeterResponse(
        meter_id=meter.meter_id,
        feeder_code=meter.feeder.feeder_code if meter.feeder else None,
        location=meter.location,
        status=meter.status,
    )


@router.get("/meters/{meter_id}/events", response_model=list[MeterEventResponse])
def get_meter_events(
    meter_id: str,
    user: User = Depends(require_permission(Permission.FIELD_SELF)),
    db: Session = Depends(get_db),
) -> list[MeterEventResponse]:
    query = db.query(MeterEvent).filter(MeterEvent.meter_id == meter_id)
    if user.role != UserRole.ADMIN:
        profile = _field_profile(user)
        query = query.join(
            FieldMeterAssignment,
            FieldMeterAssignment.meter_id == MeterEvent.meter_id,
        ).filter(FieldMeterAssignment.field_staff_id == profile.id)
    events = query.order_by(MeterEvent.occurred_at.desc()).limit(200).all()
    if not events:
        _require_meter_access(db, user, meter_id)
    return [MeterEventResponse.model_validate(event) for event in events]


@router.get("/tasks", response_model=list[InspectionTaskResponse])
def get_inspection_tasks(
    user: User = Depends(require_permission(Permission.FIELD_SELF)),
    db: Session = Depends(get_db),
) -> list[InspectionTaskResponse]:
    query = db.query(InspectionTask)
    if user.role != UserRole.ADMIN:
        query = query.filter(InspectionTask.field_staff_id == _field_profile(user).id)
    tasks = query.order_by(InspectionTask.created_at.desc()).limit(500).all()
    return [InspectionTaskResponse.model_validate(task) for task in tasks]


@router.patch("/tasks/{task_id}", response_model=InspectionTaskResponse)
def update_inspection_task(
    task_id: int,
    payload: InspectionTaskUpdate,
    user: User = Depends(require_permission(Permission.FIELD_SELF)),
    db: Session = Depends(get_db),
) -> InspectionTaskResponse:
    query = db.query(InspectionTask).filter(InspectionTask.id == task_id)
    if user.role != UserRole.ADMIN:
        query = query.filter(InspectionTask.field_staff_id == _field_profile(user).id)
    task = query.with_for_update().first()
    if task is None:
        raise HTTPException(status_code=404, detail="Inspection task not found")

    updates = payload.model_dump(exclude_unset=True)
    if "status" in updates:
        task.status = updates["status"]
    if "observations" in updates:
        task.observations = updates["observations"]
    record_audit(
        db,
        user,
        "field.inspection_updated",
        "inspection_task",
        task.id,
        updates,
    )
    db.commit()
    db.refresh(task)
    return InspectionTaskResponse.model_validate(task)


@router.post(
    "/tasks",
    response_model=InspectionTaskResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(Permission.FIELD_MANAGE))],
)
def create_inspection_task(
    payload: InspectionTaskCreate,
    actor: User = Depends(require_permission(Permission.FIELD_MANAGE)),
    db: Session = Depends(get_db),
) -> InspectionTaskResponse:
    field_user = db.query(User).filter(
        User.id == payload.field_user_id,
        User.role == UserRole.FIELD_PERSON,
        User.is_active.is_(True),
    ).first()
    if field_user is None or field_user.field_profile is None:
        raise HTTPException(status_code=404, detail="Active field-person account not found")
    assignment = db.query(FieldMeterAssignment.id).filter(
        FieldMeterAssignment.field_staff_id == field_user.field_profile.id,
        FieldMeterAssignment.meter_id == payload.meter_id,
    ).first()
    if assignment is None:
        raise HTTPException(status_code=409, detail="Assign the meter before creating its task")
    task = InspectionTask(
        field_staff_id=field_user.field_profile.id,
        meter_id=payload.meter_id,
        title=payload.title,
        description=payload.description,
        due_date=payload.due_date,
        created_by_user_id=actor.id,
    )
    db.add(task)
    db.flush()
    record_audit(
        db,
        actor,
        "field.inspection_assigned",
        "inspection_task",
        task.id,
        {"field_user_id": field_user.id, "meter_id": task.meter_id},
    )
    db.commit()
    db.refresh(task)
    return InspectionTaskResponse.model_validate(task)


@router.get("/power-failures", response_model=list[PowerFailureReportResponse])
def get_power_failure_reports(
    user: User = Depends(require_permission(Permission.FIELD_SELF)),
    db: Session = Depends(get_db),
) -> list[PowerFailureReportResponse]:
    query = db.query(PowerFailureReport)
    if user.role != UserRole.ADMIN:
        query = query.filter(PowerFailureReport.field_staff_id == _field_profile(user).id)
    records = query.order_by(PowerFailureReport.reported_at.desc()).limit(500).all()
    return [PowerFailureReportResponse.model_validate(record) for record in records]


@router.post(
    "/power-failures",
    response_model=PowerFailureReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def report_power_failure(
    payload: PowerFailureReportCreate,
    user: User = Depends(require_permission(Permission.FIELD_SELF)),
    db: Session = Depends(get_db),
) -> PowerFailureReportResponse:
    _require_meter_access(db, user, payload.meter_id)
    staff_id = user.field_profile.id if user.role == UserRole.FIELD_PERSON else None
    report = PowerFailureReport(
        field_staff_id=staff_id,
        meter_id=payload.meter_id,
        reported_by_user_id=user.id,
        description=payload.description,
    )
    db.add(report)
    db.flush()
    record_audit(
        db,
        user,
        "field.power_failure_reported",
        "power_failure_report",
        report.id,
        {"meter_id": report.meter_id},
    )
    db.commit()
    db.refresh(report)
    return PowerFailureReportResponse.model_validate(report)


@router.post(
    "/activity-reports",
    response_model=FieldActivityReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_activity_report(
    payload: FieldActivityReportCreate,
    user: User = Depends(require_permission(Permission.FIELD_SELF)),
    db: Session = Depends(get_db),
) -> FieldActivityReportResponse:
    if payload.meter_id:
        _require_meter_access(db, user, payload.meter_id)
    report = FieldActivityReport(
        field_staff_id=user.field_profile.id if user.role == UserRole.FIELD_PERSON else None,
        meter_id=payload.meter_id,
        submitted_by_user_id=user.id,
        summary=payload.summary,
    )
    db.add(report)
    db.flush()
    record_audit(
        db,
        user,
        "field.activity_report_submitted",
        "field_activity_report",
        report.id,
        {"meter_id": report.meter_id},
    )
    db.commit()
    db.refresh(report)
    return FieldActivityReportResponse.model_validate(report)


@router.get("/activity-reports", response_model=list[FieldActivityReportResponse])
def get_activity_reports(
    user: User = Depends(require_permission(Permission.FIELD_SELF)),
    db: Session = Depends(get_db),
) -> list[FieldActivityReportResponse]:
    query = db.query(FieldActivityReport)
    if user.role != UserRole.ADMIN:
        query = query.filter(FieldActivityReport.field_staff_id == _field_profile(user).id)
    records = query.order_by(FieldActivityReport.submitted_at.desc()).limit(500).all()
    return [FieldActivityReportResponse.model_validate(record) for record in records]


@router.post(
    "/events",
    response_model=MeterEventResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(Permission.FIELD_MANAGE))],
)
def create_meter_event(
    payload: MeterEventCreate,
    actor: User = Depends(require_permission(Permission.FIELD_MANAGE)),
    db: Session = Depends(get_db),
) -> MeterEventResponse:
    if db.query(Meter.id).filter(Meter.meter_id == payload.meter_id).first() is None:
        raise HTTPException(status_code=404, detail="Meter not found")
    event = MeterEvent(**payload.model_dump())
    db.add(event)
    db.flush()
    record_audit(
        db,
        actor,
        "field.meter_event_created",
        "meter_event",
        event.id,
        {"meter_id": event.meter_id, "event_type": event.event_type},
    )
    db.commit()
    db.refresh(event)
    return MeterEventResponse.model_validate(event)
