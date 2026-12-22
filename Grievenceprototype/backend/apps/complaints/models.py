import secrets
from datetime import timedelta

from django.conf import settings
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Complaint(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        UNDER_REVIEW = "under_review", "Under review"
        ASSIGNED = "assigned", "Assigned"
        IN_PROGRESS = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"
        REOPENED = "reopened", "Reopened"

    class Category(models.TextChoices):
        SAFETY = "safety", "Electrical safety"
        OUTAGE = "outage", "Power outage"
        POWER_QUALITY = "power_quality", "Voltage / power quality"
        BILLING = "billing", "Billing"
        METER = "meter", "Meter"
        CONNECTION = "connection", "Connection"
        OTHER = "other", "Other"

    class Urgency(models.TextChoices):
        CRITICAL = "critical", "Critical"
        HIGH = "high", "High"
        NORMAL = "normal", "Normal"
        UNKNOWN = "unknown", "Needs assessment"

    tracking_id = models.CharField(max_length=16, unique=True, editable=False)
    consumer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="complaints",
    )
    title = models.CharField(max_length=140)
    description = models.TextField(max_length=5000)
    category = models.CharField(
        max_length=24, choices=Category.choices, default=Category.OTHER
    )
    subcategory = models.CharField(max_length=80, blank=True)
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.RECEIVED
    )
    urgency = models.CharField(
        max_length=16, choices=Urgency.choices, default=Urgency.UNKNOWN
    )
    consumer_name = models.CharField(max_length=120)
    contact_phone = models.CharField(max_length=20)
    district = models.CharField(max_length=80)
    locality = models.CharField(max_length=120)
    address = models.CharField(max_length=240)
    postal_code = models.CharField(max_length=10)
    assigned_office = models.CharField(max_length=120, blank=True)
    suggested_office = models.CharField(max_length=120, blank=True)
    predicted_category = models.CharField(max_length=24, blank=True)
    predicted_subcategory = models.CharField(max_length=80, blank=True)
    predicted_intent = models.CharField(max_length=32, blank=True)
    classification_domain = models.CharField(max_length=24, blank=True)
    clarifying_question = models.CharField(max_length=300, blank=True)
    possible_duplicate_of = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="possible_duplicates",
    )
    outage_cluster_key = models.CharField(max_length=32, blank=True, db_index=True)
    predicted_resolution_hours = models.FloatField(
        null=True, blank=True, validators=[MinValueValidator(0)]
    )
    historical_sample_count = models.PositiveIntegerField(default=0)
    response_target_hours = models.FloatField(
        null=True, blank=True, validators=[MinValueValidator(0)]
    )
    response_target_basis = models.CharField(max_length=250, blank=True)
    prediction_confidence = models.FloatField(
        null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(1)]
    )
    model_version = models.CharField(max_length=80, blank=True)
    safety_critical = models.BooleanField(default=False)
    needs_officer_review = models.BooleanField(default=True)
    response_due_at = models.DateTimeField()
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "response_due_at"]),
            models.Index(fields=["assigned_office", "status", "response_due_at"]),
            models.Index(fields=["district", "created_at"]),
            models.Index(fields=["category", "created_at"]),
        ]

    def save(self, *args, **kwargs):
        if not self.tracking_id:
            self.tracking_id = f"OD-{secrets.token_hex(4).upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.tracking_id} - {self.title}"

    @property
    def deadline_breached(self):
        return (
            self.status not in {self.Status.RESOLVED, self.Status.CLOSED}
            and timezone.now() > self.response_due_at
        )

    @property
    def priority_level(self):
        if self.status in {self.Status.RESOLVED, self.Status.CLOSED}:
            return "closed"
        if self.safety_critical or self.urgency == self.Urgency.CRITICAL:
            return "critical"
        now = timezone.now()
        if now > self.response_due_at:
            return "overdue"
        if self.urgency == self.Urgency.HIGH:
            return "high"
        if now + timedelta(hours=24) >= self.response_due_at:
            return "due_soon"
        return "normal"


class ComplaintAttachment(models.Model):
    complaint = models.ForeignKey(
        Complaint, on_delete=models.CASCADE, related_name="attachments"
    )
    file = models.FileField(
        upload_to="complaint-attachments/%Y/%m/",
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp", "pdf"])],
    )
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="complaint_attachments",
    )
    uploaded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["uploaded_at"]


class ComplaintEvent(models.Model):
    class EventType(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        NLP_DECISION = "nlp_decision", "NLP decision"
        STATUS_CHANGED = "status_changed", "Status changed"
        ASSIGNED = "assigned", "Assigned"
        ATTACHMENT_ADDED = "attachment_added", "Attachment added"
        OFFICER_OVERRIDE = "officer_override", "Officer override"
        DUPLICATE_FLAGGED = "duplicate_flagged", "Possible outage cluster match"

    complaint = models.ForeignKey(
        Complaint, on_delete=models.CASCADE, related_name="events"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="complaint_events",
    )
    event_type = models.CharField(max_length=24, choices=EventType.choices)
    from_value = models.CharField(max_length=120, blank=True)
    to_value = models.CharField(max_length=120, blank=True)
    note = models.CharField(max_length=500, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.complaint.tracking_id}: {self.get_event_type_display()}"
