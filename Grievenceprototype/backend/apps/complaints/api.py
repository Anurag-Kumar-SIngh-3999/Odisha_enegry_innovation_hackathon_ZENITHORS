import re
from calendar import monthrange
from datetime import date, datetime, time, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Case, Count, IntegerField, Q, Value, When
from django.http import HttpRequest
from django.utils import timezone
from django.db.models.functions import TruncMonth
from ninja import Router
from ninja.errors import HttpError

from .auth import JWTAuth, create_access_token, role_for
from .models import Complaint, ComplaintAttachment, ComplaintEvent
from .schemas import (
    AnalyticsOut,
    AssignIn,
    ComplaintCreateIn,
    ComplaintListOut,
    ComplaintOut,
    DecisionOverrideIn,
    LoginIn,
    OfficeListOut,
    RegisterIn,
    StatusUpdateIn,
    UserOut,
)
from .services.nlp import get_nlp_provider
from .services.nlp import INTENTS, MINIMUM_CONFIDENCE
from .services.dataset_intelligence import get_dataset_recommendation


router = Router()
auth = JWTAuth()
OFFICER_ROLES = {"officer", "administrator"}
TERMINAL_STATUSES = {Complaint.Status.RESOLVED, Complaint.Status.CLOSED}
ALLOWED_STATUS_TRANSITIONS = {
    Complaint.Status.RECEIVED: {
        Complaint.Status.UNDER_REVIEW,
        Complaint.Status.ASSIGNED,
        Complaint.Status.IN_PROGRESS,
        Complaint.Status.RESOLVED,
    },
    Complaint.Status.UNDER_REVIEW: {
        Complaint.Status.ASSIGNED,
        Complaint.Status.IN_PROGRESS,
        Complaint.Status.RESOLVED,
    },
    Complaint.Status.ASSIGNED: {
        Complaint.Status.IN_PROGRESS,
        Complaint.Status.RESOLVED,
    },
    Complaint.Status.IN_PROGRESS: {Complaint.Status.RESOLVED},
    Complaint.Status.RESOLVED: {
        Complaint.Status.CLOSED,
        Complaint.Status.REOPENED,
    },
    Complaint.Status.CLOSED: {Complaint.Status.REOPENED},
    Complaint.Status.REOPENED: {
        Complaint.Status.UNDER_REVIEW,
        Complaint.Status.ASSIGNED,
        Complaint.Status.IN_PROGRESS,
        Complaint.Status.RESOLVED,
    },
}
INTENT_CATEGORIES = {
    "supply_outage": Complaint.Category.OUTAGE,
    "equipment_failure": Complaint.Category.OUTAGE,
    "power_quality": Complaint.Category.POWER_QUALITY,
    "metering_issue": Complaint.Category.METER,
    "billing_dispute": Complaint.Category.BILLING,
    "new_connection": Complaint.Category.CONNECTION,
    "theft_assessment": Complaint.Category.OTHER,
    "safety_hazard": Complaint.Category.SAFETY,
}
INTENT_SUBCATEGORIES = {
    "supply_outage": "No Power Supply-Individual",
    "equipment_failure": "Equipment failure",
    "power_quality": "Power quality issue",
    "metering_issue": "Metering issue",
    "billing_dispute": "Billing dispute",
    "new_connection": "New connection",
    "theft_assessment": "Theft assessment",
    "safety_hazard": "Power Line Fault",
}


def _user_payload(user):
    return {
        "id": user.pk,
        "username": user.username,
        "email": user.email,
        "full_name": user.get_full_name() or user.username,
        "role": role_for(user),
    }


def _complaint_payload(complaint, include_history=False):
    payload = {
        field: getattr(complaint, field)
        for field in (
            "id",
            "tracking_id",
            "title",
            "description",
            "category",
            "subcategory",
            "status",
            "urgency",
            "consumer_name",
            "contact_phone",
            "district",
            "locality",
            "address",
            "postal_code",
            "assigned_office",
            "suggested_office",
            "predicted_category",
            "predicted_subcategory",
            "predicted_intent",
            "classification_domain",
            "clarifying_question",
            "outage_cluster_key",
            "predicted_resolution_hours",
            "historical_sample_count",
            "response_target_hours",
            "response_target_basis",
            "prediction_confidence",
            "priority_level",
            "model_version",
            "safety_critical",
            "needs_officer_review",
            "response_due_at",
            "resolved_at",
            "created_at",
            "updated_at",
        )
    }
    payload["possible_duplicate_tracking_id"] = (
        complaint.possible_duplicate_of.tracking_id
        if complaint.possible_duplicate_of_id
        else None
    )
    payload["deadline_breached"] = complaint.deadline_breached
    payload["attachments"] = [
        {
            "original_name": attachment.original_name,
            "content_type": attachment.content_type,
            "uploaded_at": attachment.uploaded_at,
        }
        for attachment in complaint.attachments.all()
    ]
    payload["events"] = []
    if include_history:
        payload["events"] = [
            {
                "event_type": event.event_type,
                "from_value": event.from_value,
                "to_value": event.to_value,
                "note": event.note,
                "actor_name": event.actor.get_full_name() or event.actor.username
                if event.actor
                else None,
                "created_at": event.created_at,
            }
            for event in complaint.events.select_related("actor").all()
        ]
    return payload


def _can_view(user, complaint):
    return role_for(user) in OFFICER_ROLES or complaint.consumer_id == user.pk


def _require_officer(user):
    if role_for(user) not in OFFICER_ROLES:
        raise HttpError(403, "Officer or administrator access is required.")


@router.post("/auth/register", auth=None, response={201: UserOut})
def register(request: HttpRequest, payload: RegisterIn):
    User = get_user_model()
    username = payload.username.strip()
    email = payload.email.strip().lower()
    full_name = payload.full_name.strip()
    if not username or not full_name:
        raise HttpError(400, "Username and full name are required.")
    try:
        validate_email(email)
    except ValidationError as error:
        raise HttpError(400, "Enter a valid email address.") from error
    if User.objects.filter(Q(username__iexact=username) | Q(email__iexact=email)).exists():
        raise HttpError(409, "That username or email is already registered.")
    user = User(username=username, email=email)
    user.first_name = full_name[:150]
    try:
        password_validation.validate_password(payload.password, user=user)
    except ValidationError as error:
        raise HttpError(400, " ".join(error.messages)) from error
    user.set_password(payload.password)
    user.save()
    consumer_group, _ = Group.objects.get_or_create(name="consumer")
    user.groups.add(consumer_group)
    return 201, _user_payload(user)


@router.post("/auth/token", auth=None)
def obtain_token(request: HttpRequest, payload: LoginIn):
    User = get_user_model()
    user = User.objects.filter(username__iexact=payload.username.strip()).first()
    if not user or not user.check_password(payload.password) or not user.is_active:
        raise HttpError(401, "Username or password is incorrect.")
    return {"access_token": create_access_token(user), "token_type": "bearer"}


@router.get("/auth/me", auth=auth, response=UserOut)
def current_user(request: HttpRequest):
    return _user_payload(request.auth)


@router.get("/analytics/summary", auth=None, response=AnalyticsOut)
def analytics_summary(request: HttpRequest):
    now = timezone.now()
    open_filter = ~Q(status__in=TERMINAL_STATUSES)
    complaints = Complaint.objects.all()
    resolved = complaints.filter(status__in=TERMINAL_STATUSES)
    durations = [
        (row["resolved_at"] - row["created_at"]).total_seconds() / 3600
        for row in resolved.values("created_at", "resolved_at")
        if row["resolved_at"]
    ]
    average_hours = round(sum(durations) / len(durations), 1) if durations else None

    month_cursor = date(now.year, now.month, 1)
    start_month = month_cursor
    for _ in range(5):
        start_month = date(
            start_month.year - (start_month.month == 1),
            12 if start_month.month == 1 else start_month.month - 1,
            1,
        )
    start_datetime = timezone.make_aware(datetime.combine(start_month, time.min))
    submitted_counts = {
        row["month"].strftime("%Y-%m"): row["total"]
        for row in complaints.filter(created_at__gte=start_datetime)
        .annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(total=Count("id"))
    }
    resolved_counts = {
        row["month"].strftime("%Y-%m"): row["total"]
        for row in complaints.filter(resolved_at__gte=start_datetime)
        .annotate(month=TruncMonth("resolved_at"))
        .values("month")
        .annotate(total=Count("id"))
    }
    monthly = []
    for offset in range(5, -1, -1):
        month = month_cursor
        for _ in range(offset):
            month = date(
                month.year - (month.month == 1),
                12 if month.month == 1 else month.month - 1,
                1,
            )
        key = month.strftime("%Y-%m")
        monthly.append(
            {
                "month": month.strftime("%b"),
                "submitted": submitted_counts.get(key, 0),
                "resolved": resolved_counts.get(key, 0),
            }
        )

    total = complaints.count()
    resolved_total = resolved.count()
    at_risk = complaints.filter(
        open_filter, response_due_at__lte=now + timedelta(hours=24)
    ).count()
    return {
        "total_complaints": total,
        "resolved_complaints": resolved_total,
        "open_complaints": complaints.filter(open_filter).count(),
        "at_risk_complaints": at_risk,
        "outage_clusters": complaints.filter(outage_cluster_key__gt="")
        .values("outage_cluster_key")
        .distinct()
        .count(),
        "average_resolution_hours": average_hours,
        "resolution_rate": round(resolved_total / total * 100, 1) if total else 0,
        "categories": {
            row["category"]: row["total"]
            for row in complaints.values("category").annotate(total=Count("id"))
        },
        "monthly": monthly,
    }


@router.post("/complaints", auth=auth, response={201: ComplaintOut})
@transaction.atomic
def create_complaint(request: HttpRequest, payload: ComplaintCreateIn):
    if payload.category not in Complaint.Category.values:
        raise HttpError(400, "Choose a valid complaint category.")
    phone = re.sub(r"[\s-]", "", payload.contact_phone)
    if not re.fullmatch(r"\+?[0-9]{8,15}", phone):
        raise HttpError(400, "Enter a valid contact phone number.")
    if not re.fullmatch(r"[0-9]{6}", payload.postal_code.strip()):
        raise HttpError(400, "Enter a six-digit postal code.")

    complaint_text = f"{payload.title.strip()} {payload.description.strip()}".strip()
    prediction = get_nlp_provider().classify(complaint_text)
    if prediction.intent is not None and prediction.intent not in INTENTS:
        raise HttpError(502, "The configured NLP provider returned an unsupported intent.")
    if prediction.classification_domain not in {
        "electrical_grievance",
        "out_of_domain",
        "unknown",
    }:
        raise HttpError(502, "The configured NLP provider returned an unsupported domain.")
    if prediction.confidence is not None and not 0 <= prediction.confidence <= 1:
        raise HttpError(502, "The configured NLP provider returned invalid confidence.")

    dataset_metadata = {}
    if prediction.intent == "supply_outage":
        if re.search(
            r"\b(area|village|colony|block|neighbourhood|neighborhood|street)\b",
            complaint_text,
            re.IGNORECASE,
        ):
            dataset_metadata["outage_scope"] = "area"
        elif re.search(
            r"\b(my|house|home|shop|premises|individual)\b",
            complaint_text,
            re.IGNORECASE,
        ):
            dataset_metadata["outage_scope"] = "individual"

    recommendation = None
    if (
        prediction.intent
        and prediction.classification_domain == "electrical_grievance"
        and prediction.confidence is not None
    ):
        recommendation = get_dataset_recommendation(
            prediction.intent,
            payload.locality.strip(),
            dataset_metadata,
        )

    suggested_office = recommendation.suggested_office if recommendation else ""
    predicted_resolution_hours = (
        recommendation.predicted_resolution_hours if recommendation else None
    )
    historical_sample_count = (
        recommendation.historical_sample_count if recommendation else 0
    )
    response_target_hours = (
        recommendation.response_target_hours
        if recommendation
        and prediction.confidence is not None
        and prediction.confidence >= MINIMUM_CONFIDENCE
        else None
    )
    dataset_response_basis = (
        recommendation.response_target_basis if recommendation else ""
    )
    if predicted_resolution_hours is not None and predicted_resolution_hours < 0:
        raise HttpError(502, "The dataset provider returned an invalid time estimate.")
    if historical_sample_count < 0:
        raise HttpError(502, "The dataset provider returned an invalid sample count.")
    if response_target_hours is not None and response_target_hours <= 0:
        raise HttpError(502, "The dataset provider returned an invalid response target.")

    due_hours = max(
        response_target_hours
        if response_target_hours is not None
        else settings.GRIEVANCE_RESPONSE_HOURS,
        1,
    )
    response_target_basis = dataset_response_basis
    if response_target_hours is None:
        response_target_basis = (
            f"Configured fallback response window: {due_hours:g} hours"
        )
        if dataset_response_basis:
            response_target_basis += (
                f"; dataset rule not applied: {dataset_response_basis}"
            )
    response_target_basis = response_target_basis[:250]
    predicted_category = INTENT_CATEGORIES.get(prediction.intent, "")
    predicted_subcategory = INTENT_SUBCATEGORIES.get(prediction.intent, "")
    if prediction.intent == "supply_outage" and dataset_metadata.get("outage_scope") == "area":
        predicted_subcategory = "No Power Supply-Area"
    complaint = Complaint.objects.create(
        consumer=request.auth,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category,
        subcategory=payload.subcategory.strip(),
        urgency=(
            Complaint.Urgency.CRITICAL
            if prediction.intent == "safety_hazard"
            else Complaint.Urgency.UNKNOWN
        ),
        consumer_name=payload.consumer_name.strip(),
        contact_phone=phone,
        district=payload.district.strip(),
        locality=payload.locality.strip(),
        address=payload.address.strip(),
        postal_code=payload.postal_code.strip(),
        suggested_office=suggested_office,
        predicted_category=predicted_category,
        predicted_subcategory=predicted_subcategory,
        predicted_intent=prediction.intent or "",
        classification_domain=prediction.classification_domain,
        clarifying_question=prediction.clarifying_question,
        predicted_resolution_hours=predicted_resolution_hours,
        historical_sample_count=historical_sample_count,
        response_target_hours=due_hours,
        response_target_basis=response_target_basis,
        prediction_confidence=prediction.confidence,
        model_version=prediction.model_version,
        safety_critical=prediction.intent == "safety_hazard",
        needs_officer_review=prediction.needs_officer_review,
        response_due_at=timezone.now() + timedelta(hours=due_hours),
    )
    if payload.category == Complaint.Category.OUTAGE:
        possible_duplicate = (
            Complaint.objects.filter(
                category=Complaint.Category.OUTAGE,
                district__iexact=complaint.district,
                locality__iexact=complaint.locality,
                created_at__gte=complaint.created_at - timedelta(hours=24),
            )
            .exclude(pk=complaint.pk)
            .order_by("created_at")
            .first()
        )
        if possible_duplicate:
            cluster_key = possible_duplicate.outage_cluster_key or (
                f"OC-{possible_duplicate.tracking_id}"
            )
            if not possible_duplicate.outage_cluster_key:
                possible_duplicate.outage_cluster_key = cluster_key
                possible_duplicate.save(update_fields=["outage_cluster_key", "updated_at"])
                ComplaintEvent.objects.create(
                    complaint=possible_duplicate,
                    event_type=ComplaintEvent.EventType.DUPLICATE_FLAGGED,
                    to_value=complaint.tracking_id,
                    note="A new nearby outage report may belong to this cluster.",
                    metadata={"matching_basis": "district_locality_outage_within_24_hours"},
                )
            complaint.possible_duplicate_of = possible_duplicate
            complaint.outage_cluster_key = cluster_key
            complaint.save(
                update_fields=["possible_duplicate_of", "outage_cluster_key", "updated_at"]
            )
            ComplaintEvent.objects.create(
                complaint=complaint,
                actor=request.auth,
                event_type=ComplaintEvent.EventType.DUPLICATE_FLAGGED,
                to_value=possible_duplicate.tracking_id,
                note="Possible nearby outage match; officer review required.",
                metadata={"matching_basis": "district_locality_outage_within_24_hours"},
            )
    ComplaintEvent.objects.create(
        complaint=complaint,
        actor=request.auth,
        event_type=ComplaintEvent.EventType.SUBMITTED,
        to_value=complaint.Status.RECEIVED,
        note="Complaint registered by consumer.",
    )
    ComplaintEvent.objects.create(
        complaint=complaint,
        actor=request.auth,
        event_type=ComplaintEvent.EventType.NLP_DECISION,
        from_value="pending",
        to_value=prediction.intent or "manual_review",
        note="Text intent and historical data suggestions recorded; officer confirmation is required.",
        metadata={
            "confidence": prediction.confidence,
            "model_version": prediction.model_version,
            "predicted_intent": prediction.intent,
            "classification_domain": prediction.classification_domain,
            "clarifying_question": prediction.clarifying_question,
            "predicted_subcategory": predicted_subcategory,
            "safety_critical": complaint.safety_critical,
            "suggested_office": suggested_office,
            "predicted_resolution_hours": predicted_resolution_hours,
            "historical_sample_count": historical_sample_count,
            "response_target_hours": due_hours,
            "response_target_basis": response_target_basis,
            "dataset_response_rule": dataset_response_basis,
            "needs_officer_review": prediction.needs_officer_review,
        },
    )
    return 201, _complaint_payload(complaint, include_history=True)


@router.get("/complaints", auth=auth, response=ComplaintListOut)
def list_complaints(
    request: HttpRequest,
    status: str = "",
    category: str = "",
    office: str = "",
    limit: int = 50,
):
    if not 1 <= limit <= 100:
        raise HttpError(400, "Limit must be between 1 and 100.")
    complaints = Complaint.objects.select_related(
        "consumer", "possible_duplicate_of"
    ).prefetch_related("attachments")
    is_officer = role_for(request.auth) in OFFICER_ROLES
    if not is_officer:
        if office:
            raise HttpError(403, "Office queues are available to service officers only.")
        complaints = complaints.filter(consumer=request.auth)
    elif office:
        complaints = complaints.filter(
            Q(assigned_office__iexact=office)
            | Q(assigned_office="", suggested_office__iexact=office)
        )
    if status:
        if status not in Complaint.Status.values:
            raise HttpError(400, "Choose a valid complaint status.")
        complaints = complaints.filter(status=status)
    if category:
        if category not in Complaint.Category.values:
            raise HttpError(400, "Choose a valid complaint category.")
        complaints = complaints.filter(category=category)
    if is_officer:
        now = timezone.now()
        complaints = complaints.annotate(
            _priority_rank=Case(
                When(status__in=TERMINAL_STATUSES, then=Value(4)),
                When(safety_critical=True, then=Value(0)),
                When(response_due_at__lt=now, then=Value(1)),
                When(urgency=Complaint.Urgency.HIGH, then=Value(2)),
                When(response_due_at__lte=now + timedelta(hours=24), then=Value(3)),
                default=Value(4),
                output_field=IntegerField(),
            )
        ).order_by("_priority_rank", "response_due_at", "created_at")
    total = complaints.count()
    return {
        "items": [_complaint_payload(item) for item in complaints[:limit]],
        "total": total,
    }


@router.get("/complaints/offices", auth=auth, response=OfficeListOut)
def complaint_offices(request: HttpRequest):
    _require_officer(request.auth)
    assigned = Complaint.objects.exclude(assigned_office="").values_list(
        "assigned_office", flat=True
    )
    suggested = Complaint.objects.exclude(suggested_office="").values_list(
        "suggested_office", flat=True
    )
    return {"offices": sorted(set(assigned).union(suggested), key=str.casefold)}


@router.get("/complaints/{complaint_id}", auth=auth, response=ComplaintOut)
def complaint_detail(request: HttpRequest, complaint_id: int):
    complaint = Complaint.objects.prefetch_related("attachments", "events__actor").filter(
        pk=complaint_id
    ).first()
    if not complaint:
        raise HttpError(404, "Complaint not found.")
    if not _can_view(request.auth, complaint):
        raise HttpError(404, "Complaint not found.")
    return _complaint_payload(complaint, include_history=True)


@router.post("/complaints/{complaint_id}/attachments", auth=auth)
def upload_attachment(request: HttpRequest, complaint_id: int):
    complaint = Complaint.objects.filter(pk=complaint_id).first()
    if not complaint or not _can_view(request.auth, complaint):
        raise HttpError(404, "Complaint not found.")
    uploaded_file = request.FILES.get("file")
    if not uploaded_file:
        raise HttpError(400, "Choose a file to upload.")
    if uploaded_file.size > 10 * 1024 * 1024:
        raise HttpError(413, "Files must be 10 MB or smaller.")
    extension = Path(uploaded_file.name).suffix.lower()
    allowed_types = {
        ".jpg": {"image/jpeg"},
        ".jpeg": {"image/jpeg"},
        ".png": {"image/png"},
        ".webp": {"image/webp"},
        ".pdf": {"application/pdf"},
    }
    if extension not in allowed_types or uploaded_file.content_type not in allowed_types[extension]:
        raise HttpError(400, "Upload a JPG, PNG, WebP image, or PDF document.")
    attachment = ComplaintAttachment.objects.create(
        complaint=complaint,
        file=uploaded_file,
        original_name=Path(uploaded_file.name).name[:255],
        content_type=uploaded_file.content_type,
        uploaded_by=request.auth,
    )
    ComplaintEvent.objects.create(
        complaint=complaint,
        actor=request.auth,
        event_type=ComplaintEvent.EventType.ATTACHMENT_ADDED,
        to_value=attachment.original_name,
        note="A supporting file was added.",
    )
    return {
        "original_name": attachment.original_name,
        "content_type": attachment.content_type,
        "uploaded_at": attachment.uploaded_at,
    }


@router.post("/complaints/{complaint_id}/status", auth=auth)
@transaction.atomic
def update_status(request: HttpRequest, complaint_id: int, payload: StatusUpdateIn):
    _require_officer(request.auth)
    if payload.status not in Complaint.Status.values:
        raise HttpError(400, "Choose a valid complaint status.")
    complaint = Complaint.objects.select_for_update().filter(pk=complaint_id).first()
    if not complaint:
        raise HttpError(404, "Complaint not found.")
    if payload.status not in ALLOWED_STATUS_TRANSITIONS[complaint.status]:
        raise HttpError(
            409,
            f"Cannot change status from {complaint.status} to {payload.status}.",
        )
    previous_status = complaint.status
    complaint.status = payload.status
    if payload.status == Complaint.Status.RESOLVED:
        complaint.resolved_at = timezone.now()
    elif payload.status == Complaint.Status.REOPENED:
        complaint.resolved_at = None
    complaint.save(update_fields=["status", "resolved_at", "updated_at"])
    ComplaintEvent.objects.create(
        complaint=complaint,
        actor=request.auth,
        event_type=ComplaintEvent.EventType.STATUS_CHANGED,
        from_value=previous_status,
        to_value=complaint.status,
        note=payload.note.strip()[:500],
    )
    return _complaint_payload(complaint, include_history=True)


@router.post("/complaints/{complaint_id}/assign", auth=auth)
@transaction.atomic
def assign_complaint(request: HttpRequest, complaint_id: int, payload: AssignIn):
    _require_officer(request.auth)
    office = payload.office.strip()
    if not office:
        raise HttpError(400, "Enter the responsible office.")
    complaint = Complaint.objects.select_for_update().filter(pk=complaint_id).first()
    if not complaint:
        raise HttpError(404, "Complaint not found.")
    previous_office = complaint.assigned_office
    previous_status = complaint.status
    complaint.assigned_office = office[:120]
    if complaint.status in {Complaint.Status.RECEIVED, Complaint.Status.UNDER_REVIEW}:
        complaint.status = Complaint.Status.ASSIGNED
    complaint.save(update_fields=["assigned_office", "status", "updated_at"])
    ComplaintEvent.objects.create(
        complaint=complaint,
        actor=request.auth,
        event_type=ComplaintEvent.EventType.ASSIGNED,
        from_value=previous_office,
        to_value=complaint.assigned_office,
        note=payload.note.strip()[:500],
    )
    if complaint.status != previous_status:
        ComplaintEvent.objects.create(
            complaint=complaint,
            actor=request.auth,
            event_type=ComplaintEvent.EventType.STATUS_CHANGED,
            from_value=previous_status,
            to_value=complaint.status,
            note="Status updated during office assignment.",
        )
    return _complaint_payload(complaint, include_history=True)


@router.post("/complaints/{complaint_id}/override", auth=auth)
@transaction.atomic
def override_assessment(
    request: HttpRequest, complaint_id: int, payload: DecisionOverrideIn
):
    _require_officer(request.auth)
    if payload.category is None and payload.urgency is None and payload.safety_critical is None:
        raise HttpError(400, "Provide at least one assessment field to override.")
    if payload.category is not None and payload.category not in Complaint.Category.values:
        raise HttpError(400, "Choose a valid complaint category.")
    if payload.urgency is not None and payload.urgency not in Complaint.Urgency.values:
        raise HttpError(400, "Choose a valid urgency.")
    complaint = Complaint.objects.select_for_update().filter(pk=complaint_id).first()
    if not complaint:
        raise HttpError(404, "Complaint not found.")

    changes = {}
    if payload.category is not None and payload.category != complaint.category:
        changes["category"] = {"from": complaint.category, "to": payload.category}
        complaint.category = payload.category
    if payload.urgency is not None and payload.urgency != complaint.urgency:
        changes["urgency"] = {"from": complaint.urgency, "to": payload.urgency}
        complaint.urgency = payload.urgency
    if (
        payload.safety_critical is not None
        and payload.safety_critical != complaint.safety_critical
    ):
        changes["safety_critical"] = {
            "from": complaint.safety_critical,
            "to": payload.safety_critical,
        }
        complaint.safety_critical = payload.safety_critical
    if not changes:
        raise HttpError(400, "The assessment matches the current complaint values.")
    complaint.needs_officer_review = False
    complaint.save(
        update_fields=[
            "category",
            "urgency",
            "safety_critical",
            "needs_officer_review",
            "updated_at",
        ]
    )
    ComplaintEvent.objects.create(
        complaint=complaint,
        actor=request.auth,
        event_type=ComplaintEvent.EventType.OFFICER_OVERRIDE,
        from_value="model_or_initial_assessment",
        to_value="officer_assessment",
        note=payload.note.strip()[:500],
        metadata={"changes": changes},
    )
    return _complaint_payload(complaint, include_history=True)
