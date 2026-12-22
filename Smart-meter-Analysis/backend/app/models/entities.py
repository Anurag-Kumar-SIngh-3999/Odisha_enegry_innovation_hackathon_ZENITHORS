import enum
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class MeterStatus(str, enum.Enum):
    active = "active"
    inactive = "inactive"
    maintenance = "maintenance"


class Feeder(Base):
    __tablename__ = "feeders"

    id: Mapped[int] = mapped_column(primary_key=True)
    feeder_code: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    location: Mapped[str | None] = mapped_column(String(150), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    meters: Mapped[list["Meter"]] = relationship(back_populates="feeder")


class Meter(Base):
    __tablename__ = "meters"

    id: Mapped[int] = mapped_column(primary_key=True)
    meter_id: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    feeder_id: Mapped[int | None] = mapped_column(ForeignKey("feeders.id"), nullable=True)
    consumer_id: Mapped[int | None] = mapped_column(
        ForeignKey("consumer_profiles.id"), nullable=True, index=True
    )
    consumer_category: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    location: Mapped[str | None] = mapped_column(String(150), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=MeterStatus.active.value)
    installed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    feeder: Mapped[Feeder | None] = relationship(back_populates="meters")
    readings: Mapped[list["MeterReading"]] = relationship(back_populates="meter")
    consumer: Mapped["ConsumerProfile | None"] = relationship(back_populates="meters")


class ConsumerProfile(Base):
    __tablename__ = "consumer_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    consumer_number: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="consumer_profile")
    meters: Mapped[list[Meter]] = relationship(back_populates="consumer")


class ConsumerBill(Base):
    __tablename__ = "consumer_bills"
    __table_args__ = (
        UniqueConstraint("consumer_id", "bill_number", name="uq_consumer_bills_consumer_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    consumer_id: Mapped[int] = mapped_column(
        ForeignKey("consumer_profiles.id"), index=True, nullable=False
    )
    bill_number: Mapped[str] = mapped_column(String(50), nullable=False)
    billing_period_start: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    billing_period_end: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    amount_due: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    amount_paid: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    due_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="unpaid", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ConsumerMeterAssignment(Base):
    __tablename__ = "consumer_meter_assignments"
    __table_args__ = (
        UniqueConstraint(
            "consumer_id",
            "meter_id",
            "linked_at",
            name="uq_consumer_meter_assignment_period",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    consumer_id: Mapped[int] = mapped_column(
        ForeignKey("consumer_profiles.id"), index=True, nullable=False
    )
    meter_id: Mapped[str] = mapped_column(
        ForeignKey("meters.meter_id"), index=True, nullable=False
    )
    assigned_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    linked_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    unlinked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


Index(
    "uq_consumer_meter_assignment_active_meter",
    ConsumerMeterAssignment.meter_id,
    unique=True,
    sqlite_where=text("unlinked_at IS NULL"),
    postgresql_where=text("unlinked_at IS NULL"),
)


class FieldStaffProfile(Base):
    __tablename__ = "field_staff_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    staff_number: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="field_profile")


class FieldMeterAssignment(Base):
    __tablename__ = "field_meter_assignments"
    __table_args__ = (
        UniqueConstraint("field_staff_id", "meter_id", name="uq_field_meter_assignment"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    field_staff_id: Mapped[int] = mapped_column(
        ForeignKey("field_staff_profiles.id"), index=True, nullable=False
    )
    meter_id: Mapped[str] = mapped_column(
        ForeignKey("meters.meter_id"), index=True, nullable=False
    )
    assigned_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class InspectionTask(Base):
    __tablename__ = "inspection_tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    field_staff_id: Mapped[int] = mapped_column(
        ForeignKey("field_staff_profiles.id"), index=True, nullable=False
    )
    meter_id: Mapped[str] = mapped_column(
        ForeignKey("meters.meter_id"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="assigned", nullable=False)
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    observations: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class MeterEvent(Base):
    __tablename__ = "meter_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    meter_id: Mapped[str] = mapped_column(
        ForeignKey("meters.meter_id"), index=True, nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PowerFailureReport(Base):
    __tablename__ = "power_failure_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    field_staff_id: Mapped[int | None] = mapped_column(
        ForeignKey("field_staff_profiles.id"), index=True, nullable=True
    )
    meter_id: Mapped[str] = mapped_column(
        ForeignKey("meters.meter_id"), index=True, nullable=False
    )
    reported_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="reported", nullable=False)
    reported_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FieldActivityReport(Base):
    __tablename__ = "field_activity_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    field_staff_id: Mapped[int | None] = mapped_column(
        ForeignKey("field_staff_profiles.id"), index=True, nullable=True
    )
    meter_id: Mapped[str | None] = mapped_column(
        ForeignKey("meters.meter_id"), index=True, nullable=True
    )
    submitted_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(100), nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class MeterReading(Base):
    __tablename__ = "meter_readings"

    id: Mapped[int] = mapped_column(primary_key=True)
    meter_id: Mapped[str] = mapped_column(String(50), ForeignKey("meters.meter_id"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    energy_kwh: Mapped[float] = mapped_column(Numeric(12, 4))
    voltage: Mapped[float | None] = mapped_column(Numeric(10, 3), nullable=True)
    current: Mapped[float | None] = mapped_column(Numeric(10, 3), nullable=True)
    power_factor: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)
    feeder_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    consumer_category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    meter: Mapped[Meter] = relationship(back_populates="readings")


Index("ix_meter_reading_meter_timestamp", MeterReading.meter_id, MeterReading.timestamp)


class AnomalyResult(Base):
    __tablename__ = "anomaly_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    meter_id: Mapped[str] = mapped_column(String(50), ForeignKey("meters.meter_id"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    category: Mapped[str] = mapped_column(String(50))
    severity: Mapped[str] = mapped_column(String(20))
    z_score: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    recorded_consumption: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    expected_consumption: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ConsumerSegment(Base):
    __tablename__ = "consumer_segments"
    id: Mapped[int] = mapped_column(primary_key=True)
    meter_id: Mapped[str] = mapped_column(String(50), ForeignKey("meters.meter_id"), index=True)
    cluster_id: Mapped[int]
    segment_label: Mapped[str] = mapped_column(String(100))
    profile_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    average_daily_consumption: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    peak_consumption: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    night_consumption: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    consumption_variability: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    peak_to_average_ratio: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ForecastResult(Base):
    __tablename__ = "forecast_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    meter_id: Mapped[str | None] = mapped_column(String(50), ForeignKey("meters.meter_id"), nullable=True)
    horizon: Mapped[str] = mapped_column(String(20))
    predicted_value: Mapped[float] = mapped_column(Numeric(12, 4))
    actual_value: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    is_future: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime)
    mae: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    rmse: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    mape: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    baseline_mae: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Recommendation(Base):
    __tablename__ = "recommendations"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150))
    reason: Mapped[str] = mapped_column(Text)
    related_meter_or_feeder: Mapped[str | None] = mapped_column(String(100), nullable=True)
    consumer_id: Mapped[int | None] = mapped_column(
        ForeignKey("consumer_profiles.id"), nullable=True, index=True
    )
    priority: Mapped[str] = mapped_column(String(20))
    supporting_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_next_action: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="automated")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DatasetImport(Base):
    __tablename__ = "dataset_imports"
    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))
    record_count: Mapped[int] = mapped_column(default=0)
    valid_count: Mapped[int] = mapped_column(default=0)
    invalid_count: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(30), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
