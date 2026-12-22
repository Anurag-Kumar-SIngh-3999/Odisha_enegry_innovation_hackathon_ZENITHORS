from datetime import datetime
from decimal import Decimal

import pytest

from app.core.security import hash_password
from app.models.entities import (
    AuditLog,
    ConsumerBill,
    ConsumerMeterAssignment,
    ConsumerProfile,
    FieldMeterAssignment,
    FieldStaffProfile,
    InspectionTask,
    Meter,
    MeterEvent,
    MeterReading,
    Recommendation,
)
from app.models.user import User, UserRole
from conftest import TestingSessionLocal, csrf_headers


ORIGIN = "http://localhost:3000"
PASSWORD = "correct-password-123"


def create_account(role: UserRole, email: str) -> tuple[int, int | None]:
    with TestingSessionLocal() as db:
        user = User(
            full_name=f"Test {role.value}",
            email=email,
            hashed_password=hash_password(PASSWORD),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.flush()
        profile_id = None
        if role == UserRole.CONSUMER:
            profile = ConsumerProfile(
                user_id=user.id,
                consumer_number=f"CON-{user.id:08d}",
            )
            db.add(profile)
            db.flush()
            profile_id = profile.id
        elif role == UserRole.FIELD_PERSON:
            profile = FieldStaffProfile(
                user_id=user.id,
                staff_number=f"FLD-{user.id:08d}",
            )
            db.add(profile)
            db.flush()
            profile_id = profile.id
        user_id = user.id
        db.commit()
        return user_id, profile_id


def login(client, email: str):
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
        headers={"Origin": ORIGIN},
    )


def test_admin_can_create_all_roles_and_invalid_roles_are_rejected(admin_client):
    for role in UserRole:
        response = admin_client.post(
            "/api/v1/users",
            json={
                "full_name": f"Created {role.value}",
                "email": f"{role.value.lower()}-created@example.com",
                "password": "secure-user-password-123",
                "role": role.value,
            },
            headers=csrf_headers(admin_client),
        )
        assert response.status_code == 201
        body = response.json()
        assert body["role"] == role.value
        assert "hashed_password" not in body
        if role == UserRole.CONSUMER:
            assert body["consumer_profile_id"] is not None
        if role == UserRole.FIELD_PERSON:
            assert body["field_profile_id"] is not None

    invalid = admin_client.post(
        "/api/v1/users",
        json={
            "full_name": "Invalid Role",
            "email": "invalid-role@example.com",
            "password": "secure-user-password-123",
            "role": "SUPERUSER",
        },
        headers=csrf_headers(admin_client),
    )
    assert invalid.status_code == 422

    with TestingSessionLocal() as db:
        created = db.query(User).filter(User.email == "consumer-created@example.com").one()
        assert created.hashed_password.startswith("$argon2id$")
        assert created.role == UserRole.CONSUMER


def test_admin_assignments_bills_and_audit_trail(admin_client):
    headers = csrf_headers(admin_client)
    consumer = admin_client.post(
        "/api/v1/users",
        json={
            "full_name": "Billing Consumer",
            "email": "billing-consumer@example.com",
            "password": "secure-user-password-123",
            "role": "CONSUMER",
        },
        headers=headers,
    ).json()
    field_person = admin_client.post(
        "/api/v1/users",
        json={
            "full_name": "Assigned Field Person",
            "email": "assigned-field@example.com",
            "password": "secure-user-password-123",
            "role": "FIELD_PERSON",
        },
        headers=headers,
    ).json()
    meter = admin_client.post(
        "/api/v1/meters",
        json={"meter_id": "METER-ADMIN-ASSIGN", "status": "active"},
        headers=headers,
    )
    assert meter.status_code == 201
    assert admin_client.post(
        f"/api/v1/users/{consumer['id']}/meters",
        json={"meter_id": "METER-ADMIN-ASSIGN"},
        headers=headers,
    ).status_code == 204
    assert admin_client.post(
        f"/api/v1/users/{field_person['id']}/field-assignments",
        json={"meter_id": "METER-ADMIN-ASSIGN"},
        headers=headers,
    ).status_code == 201
    task = admin_client.post(
        "/api/v1/field/tasks",
        json={
            "field_user_id": field_person["id"],
            "meter_id": "METER-ADMIN-ASSIGN",
            "title": "Scheduled inspection",
        },
        headers=headers,
    )
    assert task.status_code == 201
    bill = admin_client.post(
        f"/api/v1/users/{consumer['id']}/bills",
        json={
            "bill_number": "ADMIN-BILL-1",
            "billing_period_start": "2026-01-01T00:00:00",
            "billing_period_end": "2026-01-31T23:59:59",
            "amount_due": "45.50",
            "amount_paid": "0",
            "due_date": "2026-02-15T00:00:00",
            "status": "unpaid",
        },
        headers=headers,
    )
    assert bill.status_code == 201
    assert admin_client.get(f"/api/v1/users/{consumer['id']}/meters").json()[0]["meter_id"] == "METER-ADMIN-ASSIGN"
    assert admin_client.get(f"/api/v1/users/{consumer['id']}/bills").json()[0]["bill_number"] == "ADMIN-BILL-1"
    audit = admin_client.get("/api/v1/audit-logs")
    assert audit.status_code == 200
    actions = {entry["action"] for entry in audit.json()}
    assert {"user.created", "consumer.meter_assigned", "field.meter_assigned", "field.inspection_assigned", "consumer.bill_created"} <= actions


def test_admin_cannot_remove_the_last_active_administrator(admin_client):
    with TestingSessionLocal() as db:
        admin_id = db.query(User.id).filter(User.role == UserRole.ADMIN).one()[0]
    headers = csrf_headers(admin_client)
    assert admin_client.patch(
        f"/api/v1/users/{admin_id}",
        json={"is_active": False},
        headers=headers,
    ).status_code == 409
    assert admin_client.patch(
        f"/api/v1/users/{admin_id}",
        json={"role": "ANALYST"},
        headers=headers,
    ).status_code == 409


def test_officer_can_read_only_utility_results_and_analyst_can_execute(client):
    create_account(UserRole.ANALYST, "run-analyst@example.com")
    create_account(UserRole.OFFICER, "read-officer@example.com")

    assert login(client, "run-analyst@example.com").status_code == 200
    analyst_run = client.post(
        "/api/v1/anomalies/run",
        json={"threshold": 3},
        headers=csrf_headers(client),
    )
    assert analyst_run.status_code == 409

    assert login(client, "read-officer@example.com").status_code == 200
    assert client.get("/api/v1/anomalies/summary").status_code == 200
    assert client.get("/api/v1/segmentation/summary").status_code == 200
    assert client.get("/api/v1/anomalies").status_code == 403
    assert client.get("/api/v1/segmentation").status_code == 403
    assert client.get("/api/v1/meters").status_code == 403
    assert client.get("/api/v1/consumption").json()["meters"] == []
    assert client.get("/api/v1/consumption?meter_id=PRIVATE-METER").status_code == 403
    assert client.post(
        "/api/v1/forecast/run",
        json={"horizon": 7},
        headers=csrf_headers(client),
    ).status_code == 403


@pytest.mark.parametrize(
    ("role", "dashboard_status", "user_admin_status", "consumer_status", "field_status", "upload_status"),
    [
        (UserRole.ADMIN, 200, 200, 404, 200, 200),
        (UserRole.ANALYST, 200, 403, 403, 403, 200),
        (UserRole.OFFICER, 200, 403, 403, 403, 403),
        (UserRole.CONSUMER, 403, 403, 200, 403, 403),
        (UserRole.FIELD_PERSON, 403, 403, 403, 200, 403),
    ],
)
def test_role_permissions_are_enforced_on_direct_api_access(
    client,
    role,
    dashboard_status,
    user_admin_status,
    consumer_status,
    field_status,
    upload_status,
):
    email = f"role-{role.value.lower()}@example.com"
    create_account(role, email)
    assert login(client, email).status_code == 200

    assert client.get("/api/v1/dashboard/summary").status_code == dashboard_status
    assert client.get("/api/v1/users").status_code == user_admin_status
    assert client.get("/api/v1/consumer/dashboard").status_code == consumer_status
    assert client.get("/api/v1/field/meters").status_code == field_status
    assert client.get("/api/v1/uploads/history").status_code == upload_status
    meter_status = client.get("/api/v1/meters").status_code
    assert meter_status == (200 if role in {UserRole.ADMIN, UserRole.ANALYST} else 403)
    assert client.post(
        "/api/v1/meters",
        json={"meter_id": f"ROLE-{role.value}", "status": "active"},
        headers=csrf_headers(client),
    ).status_code == (201 if role == UserRole.ADMIN else 403)
    assert client.get("/api/v1/anomalies/summary").status_code == (
        200 if role in {UserRole.ADMIN, UserRole.ANALYST, UserRole.OFFICER} else 403
    )


def test_consumer_queries_are_scoped_to_the_authenticated_profile(client):
    _, profile_a_id = create_account(UserRole.CONSUMER, "consumer-a@example.com")
    _, profile_b_id = create_account(UserRole.CONSUMER, "consumer-b@example.com")
    assert profile_a_id is not None and profile_b_id is not None
    with TestingSessionLocal() as db:
        admin = User(
            full_name="Consumer Link Admin",
            email="consumer-link-admin@example.com",
            hashed_password=hash_password(PASSWORD),
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.flush()
        meter_a = Meter(meter_id="METER-CONSUMER-A", consumer_id=profile_a_id, status="active")
        meter_b = Meter(meter_id="METER-CONSUMER-B", consumer_id=profile_b_id, status="active")
        db.add_all([meter_a, meter_b])
        db.flush()
        db.add_all([
            ConsumerMeterAssignment(
                consumer_id=profile_a_id,
                meter_id=meter_a.meter_id,
                assigned_by_user_id=admin.id,
                linked_at=datetime(2026, 1, 1),
            ),
            ConsumerMeterAssignment(
                consumer_id=profile_b_id,
                meter_id=meter_b.meter_id,
                assigned_by_user_id=admin.id,
                linked_at=datetime(2026, 1, 1),
            ),
            MeterReading(
                meter_id=meter_a.meter_id,
                timestamp=datetime(2026, 2, 1, 0, 0),
                energy_kwh=Decimal("2.50"),
            ),
            MeterReading(
                meter_id=meter_b.meter_id,
                timestamp=datetime(2026, 2, 1, 0, 0),
                energy_kwh=Decimal("99.00"),
            ),
            ConsumerBill(
                consumer_id=profile_a_id,
                bill_number="BILL-A",
                billing_period_start=datetime(2026, 1, 1),
                billing_period_end=datetime(2026, 1, 31),
                amount_due=Decimal("20.00"),
                amount_paid=Decimal("5.00"),
                due_date=datetime(2026, 2, 15),
                status="partially_paid",
            ),
            ConsumerBill(
                consumer_id=profile_b_id,
                bill_number="BILL-B",
                billing_period_start=datetime(2026, 1, 1),
                billing_period_end=datetime(2026, 1, 31),
                amount_due=Decimal("999.00"),
                amount_paid=Decimal("0.00"),
                due_date=datetime(2026, 2, 15),
                status="unpaid",
            ),
            Recommendation(
                title="Own recommendation",
                reason="Own account evidence",
                priority="normal",
                suggested_next_action="Review",
                consumer_id=profile_a_id,
            ),
            Recommendation(
                title="Other recommendation",
                reason="Other account evidence",
                priority="normal",
                suggested_next_action="Review",
                consumer_id=profile_b_id,
            ),
        ])
        db.commit()

    assert login(client, "consumer-a@example.com").status_code == 200
    consumption = client.get(
        f"/api/v1/consumer/consumption?consumer_id={profile_b_id}&meter_id=METER-CONSUMER-B"
    )
    assert consumption.status_code == 200
    assert consumption.json()["total_consumption_kwh"] == pytest.approx(2.5)
    assert [item["meter_id"] for item in consumption.json()["meters"]] == ["METER-CONSUMER-A"]
    assert [item["meter_id"] for item in client.get("/api/v1/consumer/meters").json()] == [
        "METER-CONSUMER-A"
    ]
    assert [item["bill_number"] for item in client.get("/api/v1/consumer/bills").json()] == [
        "BILL-A"
    ]
    assert [item["title"] for item in client.get("/api/v1/consumer/recommendations").json()] == [
        "Own recommendation"
    ]
    assert client.get("/api/v1/consumption").status_code == 403
    assert client.get("/api/v1/consumer/bills/2").status_code in {404, 405}


def test_meter_reassignment_does_not_expose_prior_readings(client):
    _, profile_a_id = create_account(UserRole.CONSUMER, "former-consumer@example.com")
    _, profile_b_id = create_account(UserRole.CONSUMER, "current-consumer@example.com")
    assert profile_a_id is not None and profile_b_id is not None
    with TestingSessionLocal() as db:
        admin = User(
            full_name="Reassignment Admin",
            email="reassignment-admin@example.com",
            hashed_password=hash_password(PASSWORD),
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.flush()
        meter = Meter(
            meter_id="METER-REASSIGNED",
            consumer_id=profile_b_id,
            status="active",
        )
        db.add(meter)
        db.flush()
        db.add_all([
            ConsumerMeterAssignment(
                consumer_id=profile_a_id,
                meter_id=meter.meter_id,
                assigned_by_user_id=admin.id,
                linked_at=datetime(2026, 1, 1),
                unlinked_at=datetime(2026, 2, 1),
            ),
            ConsumerMeterAssignment(
                consumer_id=profile_b_id,
                meter_id=meter.meter_id,
                assigned_by_user_id=admin.id,
                linked_at=datetime(2026, 2, 1),
            ),
            MeterReading(
                meter_id=meter.meter_id,
                timestamp=datetime(2026, 1, 15),
                energy_kwh=Decimal("3.00"),
            ),
            MeterReading(
                meter_id=meter.meter_id,
                timestamp=datetime(2026, 2, 15),
                energy_kwh=Decimal("10.00"),
            ),
        ])
        db.commit()

    assert login(client, "former-consumer@example.com").status_code == 200
    former_usage = client.get("/api/v1/consumer/consumption").json()
    assert former_usage["total_consumption_kwh"] == pytest.approx(3)

    assert login(client, "current-consumer@example.com").status_code == 200
    current_usage = client.get("/api/v1/consumer/consumption").json()
    assert current_usage["total_consumption_kwh"] == pytest.approx(10)


def test_field_person_only_sees_assigned_meters_and_tasks(client):
    field_a_user_id, field_a_id = create_account(UserRole.FIELD_PERSON, "field-a@example.com")
    _, field_b_id = create_account(UserRole.FIELD_PERSON, "field-b@example.com")
    assert field_a_id is not None and field_b_id is not None

    with TestingSessionLocal() as db:
        meter_a = Meter(meter_id="METER-FIELD-A", status="active")
        meter_b = Meter(meter_id="METER-FIELD-B", status="active")
        db.add_all([meter_a, meter_b])
        db.flush()
        admin = db.query(User).filter(User.role == UserRole.ADMIN).first()
        if admin is None:
            admin = User(
                full_name="Field Test Admin",
                email="field-test-admin@example.com",
                hashed_password=hash_password(PASSWORD),
                role=UserRole.ADMIN,
                is_active=True,
            )
            db.add(admin)
            db.flush()
        db.add_all([
            FieldMeterAssignment(
                field_staff_id=field_a_id,
                meter_id=meter_a.meter_id,
                assigned_by_user_id=admin.id,
            ),
            FieldMeterAssignment(
                field_staff_id=field_b_id,
                meter_id=meter_b.meter_id,
                assigned_by_user_id=admin.id,
            ),
            MeterEvent(
                meter_id=meter_a.meter_id,
                event_type="inspection",
                description="Assigned event",
                occurred_at=datetime(2026, 3, 1),
            ),
            MeterEvent(
                meter_id=meter_b.meter_id,
                event_type="inspection",
                description="Other assigned event",
                occurred_at=datetime(2026, 3, 1),
            ),
        ])
        task_a = InspectionTask(
            field_staff_id=field_a_id,
            meter_id=meter_a.meter_id,
            title="Check A",
            status="assigned",
            created_by_user_id=admin.id,
        )
        task_b = InspectionTask(
            field_staff_id=field_b_id,
            meter_id=meter_b.meter_id,
            title="Check B",
            status="assigned",
            created_by_user_id=admin.id,
        )
        db.add_all([task_a, task_b])
        db.commit()
        task_a_id = task_a.id
        task_b_id = task_b.id

    assert login(client, "field-a@example.com").status_code == 200
    meters = client.get("/api/v1/field/meters")
    assert [item["meter_id"] for item in meters.json()] == ["METER-FIELD-A"]
    assert client.get("/api/v1/field/meters/METER-FIELD-B").status_code == 404
    assert client.get("/api/v1/field/meters/METER-FIELD-B/events").status_code == 404
    assert [item["description"] for item in client.get(
        "/api/v1/field/meters/METER-FIELD-A/events"
    ).json()] == ["Assigned event"]
    assert client.get("/api/v1/consumer/bills").status_code == 403

    csrf = csrf_headers(client)
    cross_task = client.patch(
        f"/api/v1/field/tasks/{task_b_id}",
        json={"status": "completed"},
        headers=csrf,
    )
    assert cross_task.status_code == 404
    updated = client.patch(
        f"/api/v1/field/tasks/{task_a_id}",
        json={"status": "completed", "observations": "Seal inspected"},
        headers=csrf,
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "completed"
    assert updated.json()["observations"] == "Seal inspected"
    assert client.post(
        "/api/v1/field/power-failures",
        json={"meter_id": "METER-FIELD-B", "description": "Unassigned report"},
        headers=csrf,
    ).status_code == 404
    failure = client.post(
        "/api/v1/field/power-failures",
        json={"meter_id": "METER-FIELD-A", "description": "Supply interruption"},
        headers=csrf,
    )
    assert failure.status_code == 201

    with TestingSessionLocal() as db:
        audit = db.query(AuditLog).filter(AuditLog.actor_user_id == field_a_user_id).count()
        assert audit >= 2
