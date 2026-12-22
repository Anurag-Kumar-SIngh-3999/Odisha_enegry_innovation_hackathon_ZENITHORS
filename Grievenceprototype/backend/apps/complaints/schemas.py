from datetime import datetime
from typing import Optional

from ninja import Schema


class RegisterIn(Schema):
    username: str
    email: str
    password: str
    full_name: str


class LoginIn(Schema):
    username: str
    password: str


class ComplaintCreateIn(Schema):
    title: str
    description: str
    category: str = "other"
    subcategory: str = ""
    consumer_name: str
    contact_phone: str
    district: str
    locality: str
    address: str
    postal_code: str


class StatusUpdateIn(Schema):
    status: str
    note: str = ""


class AssignIn(Schema):
    office: str
    note: str = ""


class DecisionOverrideIn(Schema):
    category: Optional[str] = None
    urgency: Optional[str] = None
    safety_critical: Optional[bool] = None
    note: str


class EventOut(Schema):
    event_type: str
    from_value: str
    to_value: str
    note: str
    actor_name: Optional[str] = None
    created_at: datetime


class AttachmentOut(Schema):
    original_name: str
    content_type: str
    uploaded_at: datetime


class ComplaintOut(Schema):
    id: int
    tracking_id: str
    title: str
    description: str
    category: str
    subcategory: str
    status: str
    urgency: str
    consumer_name: str
    contact_phone: str
    district: str
    locality: str
    address: str
    postal_code: str
    assigned_office: str
    suggested_office: str
    predicted_category: str
    predicted_subcategory: str
    predicted_intent: str
    classification_domain: str
    clarifying_question: str
    possible_duplicate_tracking_id: Optional[str] = None
    outage_cluster_key: str
    predicted_resolution_hours: Optional[float] = None
    historical_sample_count: int
    response_target_hours: Optional[float] = None
    response_target_basis: str
    prediction_confidence: Optional[float] = None
    model_version: str
    safety_critical: bool
    needs_officer_review: bool
    priority_level: str
    deadline_breached: bool
    response_due_at: datetime
    resolved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    attachments: list[AttachmentOut] = []
    events: list[EventOut] = []


class ComplaintListOut(Schema):
    items: list[ComplaintOut]
    total: int


class OfficeListOut(Schema):
    offices: list[str]


class UserOut(Schema):
    id: int
    username: str
    email: str
    full_name: str
    role: str


class MonthlyMetric(Schema):
    month: str
    submitted: int
    resolved: int


class AnalyticsOut(Schema):
    total_complaints: int
    resolved_complaints: int
    open_complaints: int
    at_risk_complaints: int
    outage_clusters: int
    average_resolution_hours: Optional[float] = None
    resolution_rate: float
    categories: dict[str, int]
    monthly: list[MonthlyMetric]
