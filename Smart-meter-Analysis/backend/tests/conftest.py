import os
import sys
from pathlib import Path
import tempfile
import atexit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

backend_dir = Path(__file__).resolve().parents[1]
project_dir = backend_dir.parent
sys.path.insert(0, str(backend_dir))
sys.path.insert(0, str(project_dir))

test_directory = tempfile.TemporaryDirectory(prefix="gridwise-tests-")
test_database = Path(test_directory.name) / "gridwise_test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{test_database.as_posix()}"
os.environ["AUTH_SECRET_KEY"] = "test-only-secret-key-that-is-at-least-32-bytes"
os.environ["FRONTEND_ORIGINS"] = "http://localhost:3000"

from app.database.base import Base
from app.database.connection import engine as app_engine, get_db
from app.main import app
from app.models.user import User, UserRole
from app.core.security import hash_password


engine = create_engine(os.environ["DATABASE_URL"], poolclass=NullPool)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base.metadata.create_all(bind=engine)


def cleanup_test_database():
    engine.dispose()
    app_engine.dispose()
    test_directory.cleanup()


atexit.register(cleanup_test_database)


@pytest.fixture(autouse=True)
def reset_test_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_client(client):
    with TestingSessionLocal() as db:
        db.add(
            User(
                full_name="Test Administrator",
                email="admin@example.com",
                hashed_password=hash_password("test-password-123"),
                role=UserRole.ADMIN,
                is_active=True,
            )
        )
        db.commit()
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "test-password-123"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert response.status_code == 200
    return client


def csrf_headers(client):
    return {
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": client.cookies.get("gridwise_csrf", ""),
    }
