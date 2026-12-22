import re
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.user import UserRole


class UserCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=12, max_length=1024)
    role: UserRole
    is_active: bool = True

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("Enter a valid email address")
        return normalized

    @field_validator("full_name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return value.strip()


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    email: str | None = Field(default=None, min_length=3, max_length=255)
    role: UserRole | None = None
    is_active: bool | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("Enter a valid email address")
        return normalized

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("At least one account field must be provided")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Account fields cannot be null")
        return self


class UserAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime
    consumer_profile_id: int | None = None
    field_profile_id: int | None = None


class MeterAssignmentCreate(BaseModel):
    meter_id: str = Field(min_length=1, max_length=50)


class ConsumerBillCreate(BaseModel):
    bill_number: str = Field(min_length=1, max_length=50)
    billing_period_start: datetime
    billing_period_end: datetime
    amount_due: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    amount_paid: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    due_date: datetime
    status: str = Field(default="unpaid", pattern="^(unpaid|partially_paid|paid|overdue)$")

    @model_validator(mode="after")
    def validate_period(self):
        if self.billing_period_end < self.billing_period_start:
            raise ValueError("Billing period end must be on or after its start")
        if self.amount_paid > self.amount_due:
            raise ValueError("Amount paid cannot exceed amount due")
        return self
