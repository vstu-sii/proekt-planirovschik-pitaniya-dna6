"""Critical API regressions adapted from the Quality & Safety lab 4 branch."""

from collections.abc import Generator
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.schemas import DayPlan
from app.db.models import Base, MealPlanResult
from app.db.session import get_db
from app.main import app
from app.services import meal_plans
from app.services.providers import ProviderResult


@pytest.fixture
def api() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)

    def override_db() -> Generator[Session, None, None]:
        with sessions() as session:
            yield session

    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            yield client, sessions
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        engine.dispose()


def request_data() -> dict:
    return {
        "profile": {"height_cm": 178, "weight_kg": 74},
        "goal": "поддержание веса",
        "budget": {"amount": 3500, "currency": "RUB"},
        "days": 1,
        "restrictions": [],
        "excluded_products": [],
        "pantry": [],
        "max_cook_time_min": 30,
    }


def assert_not_persisted(sessions: sessionmaker[Session]) -> None:
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(MealPlanResult)) == 0


def fake_provider(monkeypatch: pytest.MonkeyPatch, *, name: str, day: int = 1) -> None:
    draft = DayPlan.model_validate(
        {
            "day": day,
            "meals": [
                {
                    "name": "Тестовое блюдо",
                    "meal_type": "lunch",
                    "cook_time_min": 10,
                    "ingredients": [{"name": name, "amount_g": 100}],
                }
            ],
        }
    )
    monkeypatch.setattr(
        meal_plans,
        "provider_from_settings",
        lambda _cheap: SimpleNamespace(
            generate=lambda _request, _request_id: ProviderResult([draft], 0, "test")
        ),
    )


def test_unknown_pantry_rejected_before_provider(api, monkeypatch: pytest.MonkeyPatch) -> None:
    client, sessions = api
    calls = []
    monkeypatch.setattr(
        meal_plans,
        "provider_from_settings",
        lambda _cheap: calls.append("called"),
    )
    data = request_data()
    data["pantry"] = [{"name": "Несуществующий продукт", "amount_g": 100}]
    response = client.post("/api/v1/ai/meal-plans", json=data)
    assert response.status_code == 422
    assert not calls
    assert_not_persisted(sessions)


@pytest.mark.parametrize(
    ("name", "day", "excluded"),
    [
        ("Яйцо", 1, ["яйца"]),
        ("Рис", 2, []),
        ("Несуществующий продукт", 1, []),
    ],
)
def test_unsafe_model_output_rejected(
    api, monkeypatch: pytest.MonkeyPatch, name: str, day: int, excluded: list[str]
) -> None:
    client, sessions = api
    fake_provider(monkeypatch, name=name, day=day)
    data = request_data()
    data["excluded_products"] = excluded
    response = client.post("/api/v1/ai/meal-plans", json=data)
    assert response.status_code == 422, response.text
    assert_not_persisted(sessions)


def test_provider_secret_and_invalid_input_not_echoed(api, monkeypatch: pytest.MonkeyPatch) -> None:
    client, sessions = api
    marker = "SYNTHETIC_SECRET_123"

    def fail(_cheap):
        raise RuntimeError(marker)

    monkeypatch.setattr(meal_plans, "provider_from_settings", fail)
    response = client.post("/api/v1/ai/meal-plans", json=request_data())
    assert response.status_code == 503
    assert marker not in response.text

    data = request_data()
    data["goal"] = marker * 20
    response = client.post("/api/v1/ai/meal-plans", json=data)
    assert response.status_code == 422
    assert marker not in response.text
    assert_not_persisted(sessions)
