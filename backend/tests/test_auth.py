"""Account sessions protect each user's saved plans without external services."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.models import AuthSession, Base
from app.db.session import get_db
from app.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db() -> Generator[Session, None, None]:
        with sessions() as db:
            yield db

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        test_client.test_sessions = sessions
        yield test_client
    if previous is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = previous
    engine.dispose()


def test_register_login_logout_and_session_expiry(client: TestClient) -> None:
    credentials = {"email": "Person@Example.com", "password": "correct horse battery"}
    registered = client.post("/api/v1/auth/register", json=credentials)
    assert registered.status_code == 201, registered.text
    token = registered.json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/auth/me", headers=auth).json() == {"email": "person@example.com"}
    assert client.get("/api/v1/meal-plans", headers=auth).json() == []
    assert client.post("/api/v1/auth/register", json=credentials).status_code == 409
    assert (
        client.post(
            "/api/v1/auth/login", json={**credentials, "password": "wrong password here"}
        ).status_code
        == 401
    )
    logged_in = client.post("/api/v1/auth/login", json=credentials)
    assert logged_in.status_code == 200
    second_auth = {"Authorization": f"Bearer {logged_in.json()['access_token']}"}
    assert client.post("/api/v1/auth/logout", headers=auth).status_code == 204
    assert client.get("/api/v1/auth/me", headers=auth).status_code == 401
    assert client.get("/api/v1/auth/me", headers=second_auth).status_code == 200

    with client.test_sessions() as db:
        db.scalar(select(AuthSession)).expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    assert client.get("/api/v1/auth/me", headers=second_auth).status_code == 401


def test_accounts_cannot_read_each_others_plans(client: TestClient) -> None:
    def account(email: str) -> dict[str, str]:
        response = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "correct horse battery"},
        )
        assert response.status_code == 201
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    alice = account("alice@example.com")
    bob = account("bob@example.com")
    request = {
        "profile": {"height_cm": 178, "weight_kg": 74},
        "goal": "поддержание веса",
        "budget": {"amount": 3500, "currency": "RUB"},
        "days": 1,
        "max_cook_time_min": 30,
    }
    generated = client.post("/api/v1/ai/meal-plans", json=request, headers=alice)
    assert generated.status_code == 200, generated.text
    plan_id = generated.json()["request_id"]
    assert len(client.get("/api/v1/meal-plans", headers=alice).json()) == 1
    assert client.get("/api/v1/meal-plans", headers=bob).json() == []
    assert client.get(f"/api/v1/meal-plans/{plan_id}", headers=bob).status_code == 404
