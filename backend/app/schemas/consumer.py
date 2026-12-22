from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class ConsumerBillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bill_number: str
    billing_period_start: datetime
    billing_period_end: datetime
    amount_due: Decimal
    amount_paid: Decimal
    due_date: datetime
    status: str
    created_at: datetime


class ConsumerDashboardResponse(BaseModel):
    consumer_number: str
    linked_meters: int
    total_consumption_kwh: float
    average_daily_consumption_kwh: float
    peak_interval_consumption_kwh: float
    daily_trend: list[dict]
