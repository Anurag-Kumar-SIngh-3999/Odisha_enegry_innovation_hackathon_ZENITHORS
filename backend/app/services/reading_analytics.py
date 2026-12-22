from datetime import date, datetime, time, timedelta

from sqlalchemy import extract, func, or_
from sqlalchemy.orm import Session

from app.models.entities import ConsumerMeterAssignment, Feeder, Meter, MeterReading


def build_reading_query(
    db: Session,
    meter_id: str | None = None,
    category: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    consumer_id: int | None = None,
):
    query = (
        db.query(MeterReading, Meter.consumer_category, Feeder.feeder_code)
        .join(Meter, MeterReading.meter_id == Meter.meter_id)
        .outerjoin(Feeder, Meter.feeder_id == Feeder.id)
    )
    if meter_id:
        query = query.filter(MeterReading.meter_id == meter_id)
    if category:
        query = query.filter(Meter.consumer_category == category)
    if date_from:
        query = query.filter(MeterReading.timestamp >= datetime.combine(date_from, time.min))
    if date_to:
        query = query.filter(MeterReading.timestamp < datetime.combine(date_to + timedelta(days=1), time.min))
    if consumer_id is not None:
        query = (
            query.join(
                ConsumerMeterAssignment,
                ConsumerMeterAssignment.meter_id == Meter.meter_id,
            )
            .filter(
                ConsumerMeterAssignment.consumer_id == consumer_id,
                MeterReading.timestamp >= ConsumerMeterAssignment.linked_at,
                or_(
                    ConsumerMeterAssignment.unlinked_at.is_(None),
                    MeterReading.timestamp < ConsumerMeterAssignment.unlinked_at,
                ),
            )
        )
    return query


def consumption_analytics(
    db: Session,
    meter_id: str | None = None,
    category: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = 1,
    page_size: int = 20,
    consumer_id: int | None = None,
    include_meter_details: bool = True,
) -> dict:
    query = build_reading_query(
        db, meter_id, category, date_from, date_to, consumer_id=consumer_id
    )
    total_kwh = float(query.with_entities(func.coalesce(func.sum(MeterReading.energy_kwh), 0)).scalar() or 0)
    active_days = query.with_entities(
        func.count(func.distinct(func.date(MeterReading.timestamp)))
    ).scalar() or 0
    interval_totals = (
        query.with_entities(
            MeterReading.timestamp.label("timestamp"),
            func.sum(MeterReading.energy_kwh).label("interval_kwh"),
        )
        .group_by(MeterReading.timestamp)
        .subquery()
    )
    peak_interval_kwh = float(
        db.query(func.coalesce(func.max(interval_totals.c.interval_kwh), 0)).scalar() or 0
    )

    daily = (
        query.with_entities(
            func.date(MeterReading.timestamp).label("day"),
            func.sum(MeterReading.energy_kwh).label("kwh"),
        )
        .group_by(func.date(MeterReading.timestamp))
        .order_by(func.date(MeterReading.timestamp))
        .all()
    )
    hourly = (
        query.with_entities(
            extract("hour", MeterReading.timestamp).label("hour"),
            func.sum(MeterReading.energy_kwh).label("kwh"),
        )
        .group_by(extract("hour", MeterReading.timestamp))
        .order_by(extract("hour", MeterReading.timestamp))
        .all()
    )
    total_meters = query.with_entities(func.count(func.distinct(Meter.meter_id))).scalar() or 0
    meter_rows = []
    if include_meter_details:
        per_meter = (
            query.with_entities(
                MeterReading.meter_id,
                Meter.consumer_category,
                Feeder.feeder_code,
                func.sum(MeterReading.energy_kwh).label("consumption_kwh"),
            )
            .group_by(MeterReading.meter_id, Meter.consumer_category, Feeder.feeder_code)
            .order_by(func.sum(MeterReading.energy_kwh).desc())
        )
        meter_rows = per_meter.offset((page - 1) * page_size).limit(page_size).all()

    return {
        "total_consumption_kwh": total_kwh,
        "average_daily_consumption_kwh": total_kwh / active_days if active_days else 0,
        "peak_interval_consumption_kwh": peak_interval_kwh,
        "daily_trend": [{"date": str(day), "kwh": float(kwh or 0)} for day, kwh in daily],
        "hourly_distribution": [
            {"hour": f"{int(hour):02d}", "kwh": float(kwh or 0)}
            for hour, kwh in hourly
        ],
        "meters": [
            {
                "meter_id": meter,
                "category": category_name,
                "feeder": feeder,
                "consumption_kwh": float(consumption or 0),
            }
            for meter, category_name, feeder, consumption in meter_rows
        ],
        "total_meters": total_meters,
        "page": page,
        "page_size": page_size,
    }


def peak_demand_analytics(db: Session) -> dict:
    hourly_rows = (
        db.query(
            extract("hour", MeterReading.timestamp).label("hour"),
            func.sum(MeterReading.energy_kwh).label("kwh"),
        )
        .group_by(extract("hour", MeterReading.timestamp))
        .order_by(extract("hour", MeterReading.timestamp))
        .all()
    )
    interval_rows = (
        db.query(
            MeterReading.timestamp,
            func.sum(MeterReading.energy_kwh).label("kwh"),
        )
        .group_by(MeterReading.timestamp)
        .order_by(func.sum(MeterReading.energy_kwh).desc())
        .limit(1)
        .all()
    )
    feeder_rows = (
        db.query(
            Feeder.feeder_code,
            func.sum(MeterReading.energy_kwh).label("kwh"),
        )
        .join(Meter, Meter.feeder_id == Feeder.id)
        .join(MeterReading, MeterReading.meter_id == Meter.meter_id)
        .group_by(Feeder.feeder_code)
        .order_by(func.sum(MeterReading.energy_kwh).desc())
        .all()
    )
    peak_timestamp, peak_value = interval_rows[0] if interval_rows else (None, 0)
    return {
        "peak_interval_consumption_kwh": float(peak_value or 0),
        "peak_timestamp": peak_timestamp,
        "hourly_consumption": [
            {"hour": f"{int(hour):02d}", "kwh": float(kwh or 0)}
            for hour, kwh in hourly_rows
        ],
        "feeder_consumption": [
            {"feeder": feeder, "consumption_kwh": float(kwh or 0)}
            for feeder, kwh in feeder_rows
        ],
        "data_note": "Energy readings are reported in kWh. kW demand cannot be inferred reliably without interval duration metadata.",
    }
