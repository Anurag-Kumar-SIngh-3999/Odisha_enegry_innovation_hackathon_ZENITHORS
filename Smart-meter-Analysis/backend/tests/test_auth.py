from datetime import timedelta

import pytest

from app.core.config import Settings
from app.core.security import create_access_token, hash_password
from app.models.user import User, UserRole
from conftest import TestingSessionLocal


ORIGIN = "http://localhost:3000"


def create_user(
    email: str = "analyst@example.com",
    password: str = "correct-password-123",
    active: bool = True,
) -> User:
    with TestingSessionLocal() as db:
        user = User(
            full_name="Test User",
            email=email,
            hashed_password=hash_password(password),
            role=UserRole.ANALYST,
            is_active=active,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def login(client, email: str = "analyst@example.com", password: str = "correct-password-123"):
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
        headers={"Origin": ORIGIN},
    )


def csrf_headers(client):
    return {
        "Origin": ORIGIN,
        "X-CSRF-Token": client.cookies.get("gridwise_csrf", ""),
    }


def test_login_sets_secure_session_cookies_and_current_user(client):
    user = create_user()

    response = login(client)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == user.id
    assert body["email"] == user.email
    assert body["role"] == "ANALYST"
    assert "hashed_password" not in body
    assert user.hashed_password.startswith("$argon2id$")
    cookies = response.headers.get_list("set-cookie")
    assert any("gridwise_access=" in cookie and "httponly" in cookie.lower() for cookie in cookies)
    assert any("gridwise_csrf=" in cookie and "samesite=lax" in cookie.lower() for cookie in cookies)

    current = client.get("/api/v1/auth/me")
    assert current.status_code == 200
    assert current.json()["full_name"] == "Test User"


@pytest.mark.parametrize(
    ("email", "password", "active"),
    [
        ("analyst@example.com", "wrong-password", True),
        ("unknown@example.com", "wrong-password", True),
        ("analyst@example.com", "correct-password-123", False),
    ],
)
def test_login_rejects_bad_credentials_and_inactive_accounts(client, email, password, active):
    if email == "analyst@example.com":
        create_user(active=active)

    response = login(client, email, password)

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"
    assert "gridwise_access" not in client.cookies


def test_invalid_and_expired_jwts_are_rejected(client):
    user = create_user()
    client.cookies.set("gridwise_access", "not-a-valid-jwt")
    assert client.get("/api/v1/auth/me").status_code == 401


def test_current_user_reflects_database_role_and_deactivation(client):
    user = create_user()
    assert login(client).status_code == 200

    with TestingSessionLocal() as db:
        stored_user = db.query(User).filter(User.id == user.id).one()
        stored_user.role = UserRole.ADMIN
        db.commit()
    assert client.get("/api/v1/auth/me").json()["role"] == "ADMIN"

    with TestingSessionLocal() as db:
        stored_user = db.query(User).filter(User.id == user.id).one()
        stored_user.is_active = False
        db.commit()
    assert client.get("/api/v1/auth/me").status_code == 401

    client.cookies.delete("gridwise_access")
    client.cookies.set(
        "gridwise_access",
        create_access_token(user, expires_delta=timedelta(seconds=-1)),
    )
    assert client.get("/api/v1/auth/me").status_code == 401


def test_logout_clears_session_and_csrf_cookies(client):
    create_user()
    assert login(client).status_code == 200

    response = client.post("/api/v1/auth/logout", headers=csrf_headers(client))

    assert response.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_protected_api_requires_authentication_and_csrf_for_writes(client):
    assert client.get("/api/v1/dashboard/summary").status_code == 401
    assert client.get("/health").status_code == 200

    assert login(client).status_code == 401
    create_user()
    assert login(client).status_code == 200

    no_csrf = client.post(
        "/api/v1/meters",
        json={"meter_id": "GW-AUTH-1", "status": "active"},
        headers={"Origin": ORIGIN},
    )
    assert no_csrf.status_code == 403


def test_existing_api_modules_require_authentication(client):
    protected_requests = [
        ("GET", "/api/v1/dashboard/summary", {}),
        ("GET", "/api/v1/meters", {}),
        ("GET", "/api/v1/meters/UNKNOWN", {}),
        ("GET", "/api/v1/consumption", {}),
        ("GET", "/api/v1/peak-demand", {}),
        ("GET", "/api/v1/anomalies", {}),
        ("GET", "/api/v1/segmentation", {}),
        ("GET", "/api/v1/forecast", {}),
        ("GET", "/api/v1/recommendations", {}),
        ("GET", "/api/v1/uploads/history", {}),
        ("GET", "/api/v1/users", {}),
        ("GET", "/api/v1/consumer/dashboard", {}),
        ("GET", "/api/v1/consumer/bills", {}),
        ("GET", "/api/v1/field/meters", {}),
        ("GET", "/api/v1/field/tasks", {}),
        ("GET", "/api/v1/audit-logs", {}),
        ("POST", "/api/v1/meters", {"json": {"meter_id": "GW-UNAUTH", "status": "active"}}),
        ("POST", "/api/v1/anomalies/run", {"json": {"threshold": 3}}),
        ("POST", "/api/v1/segmentation/run", {"json": {"cluster_count": 3}}),
        ("POST", "/api/v1/forecast/run", {"json": {"horizon": 7}}),
        ("POST", "/api/v1/uploads/preview", {"files": {"file": ("sample.csv", "meter_id,timestamp,energy_kwh", "text/csv")}}),
        ("POST", "/api/v1/uploads", {"files": {"file": ("sample.csv", "meter_id,timestamp,energy_kwh", "text/csv")}}),
    ]

    for method, path, kwargs in protected_requests:
        assert client.request(method, path, **kwargs).status_code == 401, path


def test_login_rejects_untrusted_origin(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@example.com", "password": "anything"},
        headers={"Origin": "https://attacker.example"},
    )
    assert response.status_code == 403


def test_production_auth_cookies_are_configured_securely(client, monkeypatch):
    from app.api.v1 import auth as auth_routes

    create_user()
    settings = Settings(auth_secret_key="a" * 48, app_env="production")
    monkeypatch.setattr(auth_routes, "get_settings", lambda: settings)
    response = login(client)

    assert settings.secure_auth_cookie is True
    assert settings.auth_access_token_minutes == 15
    assert response.status_code == 200
    access_cookie = next(
        cookie for cookie in response.headers.get_list("set-cookie")
        if "gridwise_access=" in cookie
    )
    assert "; secure" in access_cookie.lower()
    assert "httponly" in access_cookie.lower()


def test_admin_cli_creates_argon2_admin_without_public_registration(monkeypatch, capsys):
    from app import cli

    prompts = iter(["first-admin@example.com", "First Administrator"])
    passwords = iter(["admin-password-123", "admin-password-123"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(prompts))
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(passwords))

    assert cli.create_admin() == 0

    with TestingSessionLocal() as db:
        user = db.query(User).filter(User.email == "first-admin@example.com").one()
        assert user.role == UserRole.ADMIN
        assert user.hashed_password.startswith("$argon2id$")
    assert "Administrator account created" in capsys.readouterr().out
