from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MeterCreate(BaseModel):
    meter_id: str = Field(min_length=1, max_length=50)
    feeder_code: str | None = Field(default=None, max_length=50)
    consumer_category: str | None = Field(default=None, max_length=50)
    location: str | None = Field(default=None, max_length=150)
    status: str = Field(default="active", pattern="^(active|inactive|maintenance)$")


class MeterUpdate(BaseModel):
    feeder_code: str | None = Field(default=None, max_length=50)
    consumer_category: str | None = Field(default=None, max_length=50)
    location: str | None = Field(default=None, max_length=150)
    status: str | None = Field(default=None, pattern="^(active|inactive|maintenance)$")

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one meter field to update")
        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("Meter status cannot be null")
        return self


class MeterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    meter_id: str
    feeder_code: str | None = None
    consumer_category: str | None = None
    location: str | None = None
    status: str
    installed_at: datetime | None = None
