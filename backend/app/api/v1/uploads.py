from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ai_engine.preprocessing.csv_import import validate_readings_csv
from app.api.dependencies.auth import Permission, require_permission
from app.core.config import get_settings
from app.database.connection import get_db
from app.models.entities import DatasetImport, Feeder, Meter, MeterReading
from app.models.user import User
from app.schemas.analytics import (
    DatasetImportResponse,
    UploadImportResponse,
    UploadPreviewResponse,
)
from app.services.audit import record_audit


router = APIRouter(
    prefix="/uploads",
    tags=["uploads"],
    dependencies=[Depends(require_permission(Permission.DATASET_MANAGE))],
)
REQUIRED_CONTENT_COLUMNS = {"meter_id", "timestamp", "energy_kwh"}


async def _read_csv(file: UploadFile) -> tuple[bytes, str]:
    filename = Path(file.filename or "").name
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=415, detail="Only .csv files are supported")

    max_bytes = get_settings().max_upload_size_mb * 1024 * 1024
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"CSV exceeds the {get_settings().max_upload_size_mb} MB upload limit",
        )
    if not content:
        raise HTTPException(status_code=422, detail="CSV file is empty")
    return content, filename


def _validated_frame(content: bytes) -> tuple[pd.DataFrame, dict]:
    try:
        raw = pd.read_csv(BytesIO(content))
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        raise HTTPException(status_code=422, detail=f"Could not parse CSV: {error}") from error
    try:
        return validate_readings_csv(raw, get_settings().site_timezone)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


def _preview_rows(frame: pd.DataFrame, limit: int = 10) -> list[dict]:
    rows = []
    for row in frame.head(limit).to_dict("records"):
        item = {}
        for key, value in row.items():
            if key in {"timestamp_parsed", "energy_parsed"}:
                continue
            if pd.isna(value):
                item[key] = None
            elif hasattr(value, "isoformat"):
                item[key] = value.isoformat()
            elif hasattr(value, "item"):
                item[key] = value.item()
            else:
                item[key] = value
        rows.append(item)
    return rows


def _preview_response(filename: str, report: dict, frame: pd.DataFrame) -> UploadPreviewResponse:
    return UploadPreviewResponse(
        filename=filename,
        row_count=report["row_count"],
        valid_count=report["valid_count"],
        invalid_count=report["invalid_count"],
        duplicate_count=report["duplicate_count"],
        missing_values=report["missing_values"],
        issues=report["issues"],
        issues_truncated=report["issues_truncated"],
        preview=_preview_rows(frame),
    )


@router.post("/preview", response_model=UploadPreviewResponse)
async def preview_upload(file: UploadFile = File(...)) -> UploadPreviewResponse:
    content, filename = await _read_csv(file)
    frame, report = _validated_frame(content)
    return _preview_response(filename, report, frame)


@router.post("", response_model=UploadImportResponse, status_code=status.HTTP_201_CREATED)
async def import_upload(
    file: UploadFile = File(...),
    is_synthetic_demo: bool = Form(default=False),
    actor: User = Depends(require_permission(Permission.DATASET_MANAGE)),
    db: Session = Depends(get_db),
) -> UploadImportResponse:
    content, filename = await _read_csv(file)
    frame, report = _validated_frame(content)
    if frame.empty:
        raise HTTPException(status_code=422, detail={
            "message": "No valid readings to import. Review the preview validation issues.",
            "report": report,
        })

    meter_ids = frame["meter_id"].dropna().astype(str).unique().tolist()
    existing_readings: set[tuple[str, object]] = set()
    for offset in range(0, len(meter_ids), 400):
        chunk = meter_ids[offset:offset + 400]
        existing_readings.update(
            (row.meter_id, row.timestamp)
            for row in db.query(MeterReading.meter_id, MeterReading.timestamp)
            .filter(MeterReading.meter_id.in_(chunk))
            .all()
        )

    accepted = []
    issues = list(report["issues"])
    database_duplicates = 0
    for row_number, row in enumerate(frame.to_dict("records"), start=2):
        timestamp = row["timestamp"]
        if (str(row["meter_id"]), timestamp) in existing_readings:
            database_duplicates += 1
            if len(issues) < 100:
                issues.append({"row": row_number, "reasons": ["duplicate_already_imported"]})
            continue
        existing_readings.add((str(row["meter_id"]), timestamp))
        accepted.append(row)

    if not accepted:
        raise HTTPException(status_code=409, detail={
            "message": "Every valid reading in this file already exists in the database.",
            "duplicate_count": database_duplicates,
        })

    meter_map = {}
    feeder_map = {}
    for offset in range(0, len(meter_ids), 400):
        for meter in db.query(Meter).filter(Meter.meter_id.in_(meter_ids[offset:offset + 400])).all():
            meter_map[meter.meter_id] = meter

    feeder_codes = {
        str(row["feeder_id"])
        for row in accepted
        if not pd.isna(row["feeder_id"])
    }
    if feeder_codes:
        for feeder in db.query(Feeder).filter(Feeder.feeder_code.in_(feeder_codes)).all():
            feeder_map[feeder.feeder_code] = feeder
    for feeder_code in feeder_codes:
        if feeder_code not in feeder_map:
            feeder = Feeder(feeder_code=feeder_code)
            db.add(feeder)
            feeder_map[feeder_code] = feeder
    db.flush()

    readings = []
    for row in accepted:
        meter_id = str(row["meter_id"])
        feeder_code = None if pd.isna(row["feeder_id"]) else str(row["feeder_id"])
        feeder = feeder_map.get(feeder_code)
        meter = meter_map.get(meter_id)
        category = None if pd.isna(row["consumer_category"]) else str(row["consumer_category"])
        if meter is None:
            meter = Meter(
                meter_id=meter_id,
                feeder_id=feeder.id if feeder else None,
                consumer_category=category,
                status="active",
            )
            db.add(meter)
            meter_map[meter_id] = meter
        else:
            if feeder:
                meter.feeder_id = feeder.id
            if category:
                meter.consumer_category = category

        readings.append(MeterReading(
            meter_id=meter_id,
            timestamp=row["timestamp"],
            energy_kwh=float(row["energy_kwh"]),
            voltage=None if pd.isna(row["voltage"]) else float(row["voltage"]),
            current=None if pd.isna(row["current"]) else float(row["current"]),
            power_factor=None if pd.isna(row["power_factor"]) else float(row["power_factor"]),
            feeder_id=feeder_code,
            consumer_category=category,
            is_synthetic_demo=is_synthetic_demo,
        ))

    imported_count = len(readings)
    invalid_count = report["invalid_count"] + database_duplicates
    import_record = DatasetImport(
        filename=filename,
        record_count=report["row_count"],
        valid_count=imported_count,
        invalid_count=invalid_count,
        status="completed" if invalid_count == 0 else "completed_with_issues",
    )
    try:
        db.add_all(readings)
        db.add(import_record)
        db.flush()
        record_audit(
            db,
            actor,
            "dataset.imported",
            "dataset_import",
            import_record.id,
            {
                "filename": filename,
                "imported_count": imported_count,
                "invalid_count": invalid_count,
            },
        )
        db.commit()
        db.refresh(import_record)
    except SQLAlchemyError:
        db.rollback()
        raise

    report["valid_count"] = imported_count
    report["invalid_count"] = invalid_count
    report["duplicate_count"] += database_duplicates
    report["issues"] = issues[:100]
    report["issues_truncated"] = report["issues_truncated"] or len(issues) > 100
    return UploadImportResponse(
        **_preview_response(filename, report, frame).model_dump(),
        import_id=import_record.id,
        imported_count=imported_count,
        status=import_record.status,
        is_synthetic_demo=is_synthetic_demo,
    )


@router.get("/history", response_model=list[DatasetImportResponse])
def upload_history(
    limit: int = 100,
    db: Session = Depends(get_db),
) -> list[DatasetImportResponse]:
    imports = db.query(DatasetImport).order_by(DatasetImport.created_at.desc()).limit(limit).all()
    return [DatasetImportResponse.model_validate(item) for item in imports]
