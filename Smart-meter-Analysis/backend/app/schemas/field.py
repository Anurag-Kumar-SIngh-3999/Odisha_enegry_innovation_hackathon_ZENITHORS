from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FieldMeterResponse(BaseModel):
    meter_id: str
    feeder_code: str | None
    location: str | None
    status: str


class InspectionTaskCreate(BaseModel):
    field_user_id: int = Field(gt=0)
    meter_id: str = Field(min_length=1, max_length=50)
    title: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=4000)
    due_date: datetime | None = None


class InspectionTaskUpdate(BaseModel):
    status: str | None = Field(
        default=None,
        pattern="^(assigned|in_progress|completed|blocked)$",
    )
    observations: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set or not any(
            getattr(self, field) is not None for field in self.model_fields_set
        ):
            raise ValueError("Provide a task status or inspection observation")
        return self


class InspectionTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    meter_id: str
    title: str
    description: str | None
    status: str
    due_date: datetime | None
    observations: str | None
    created_at: datetime
    updated_at: datetime


class MeterEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    meter_id: str
    event_type: str
    description: str
    occurred_at: datetime


class MeterEventCreate(BaseModel):
    meter_id: str = Field(min_length=1, max_length=50)
    event_type: str = Field(min_length=1, max_length=50)
    description: str = Field(min_length=1, max_length=4000)
    occurred_at: datetime


class PowerFailureReportCreate(BaseModel):
    meter_id: str = Field(min_length=1, max_length=50)
    description: str = Field(min_length=1, max_length=4000)


class PowerFailureReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    meter_id: str
    description: str
    status: str
    reported_at: datetime


class FieldActivityReportCreate(BaseModel):
    meter_id: str | None = Field(default=None, min_length=1, max_length=50)
    summary: str = Field(min_length=1, max_length=4000)


class FieldActivityReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    meter_id: str | None
    summary: str
    submitted_at: datetime
