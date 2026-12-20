"""Dependency failures must produce safe, actionable HTTP responses."""

import json
import sys
from types import ModuleType, SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api import plans
from app.api.schemas import MealPlanRequest
from app.main import app
from app.services.providers import GigaChatProvider, demo_days
from app.services.quota import Reservation

client = TestClient(app)
REQUEST = {
    "profile": {"height_cm": 178, "weight_kg": 78},
    "goal": "поддержание веса",
    "budget": {"amount": 3500, "currency": "RUB"},
    "days": 1,
    "restrictions": [],
    "excluded_products": [],
    "pantry": [],
    "max_cook_time_min": 30,
}


def fail_database(*args, **kwargs):
    raise OperationalError("SELECT 1", {}, Exception("private database details"))


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/api/v1/ai/meal-plans"),
        ("get", "/api/v1/meal-plans/00000000-0000-0000-0000-000000000001"),
    ],
)
def test_database_failure_returns_503(
    monkeypatch: pytest.MonkeyPatch, method: str, path: str
) -> None:
    target = "reserve_generation" if method == "post" else "get_stored_plan"
    monkeypatch.setattr(plans, target, fail_database)
    response = getattr(client, method)(path, json=REQUEST) if method == "post" else client.get(path)
    assert response.status_code == 503
    assert response.json()["error"] == "service_unavailable"
    assert "private database details" not in response.text


@pytest.mark.parametrize(
    ("error", "status"),
    [(RuntimeError("provider down"), 503), (httpx.ReadTimeout("slow provider"), 504)],
)
def test_provider_failure_returns_controlled_error(
    monkeypatch: pytest.MonkeyPatch, error: Exception, status: int
) -> None:
    monkeypatch.setattr(plans, "reserve_generation", lambda *args: Reservation(True, False))

    def fail_provider(*args, **kwargs):
        raise error

    monkeypatch.setattr(plans, "generate_and_store", fail_provider)
    response = client.post("/api/v1/ai/meal-plans", json=REQUEST)
    assert response.status_code == status
    assert str(error) not in response.text


def test_gigachat_failure_falls_back_to_cheaper_model(monkeypatch: pytest.MonkeyPatch) -> None:
    models_seen: list[str] = []

    class FakeGigaChat:
        def __init__(
            self,
            *,
            credentials: str,
            model: str,
            timeout: float,
            max_retries: int,
            verify_ssl_certs: bool,
            base_url: str,
            ca_bundle_file: str,
        ) -> None:
            self.model = model
            assert base_url.startswith("https://")
            assert ca_bundle_file
            assert timeout > 0
            assert max_retries == 0
            models_seen.append(model)

        def chat(self, message: object) -> SimpleNamespace:
            if self.model == "GigaChat-2-Pro":
                raise TimeoutError("primary model unavailable")
            answer = json.dumps({"days": demo_days(1)}, ensure_ascii=False)
            message = SimpleNamespace(content=answer)
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    fake_package = ModuleType("gigachat")
    fake_package.GigaChat = FakeGigaChat
    fake_models = ModuleType("gigachat.models")
    fake_models.Chat = lambda **kwargs: kwargs
    fake_models.Messages = lambda **kwargs: kwargs
    fake_models.MessagesRole = SimpleNamespace(SYSTEM="system", USER="user")
    monkeypatch.setitem(sys.modules, "gigachat", fake_package)
    monkeypatch.setitem(sys.modules, "gigachat.models", fake_models)
    monkeypatch.setenv("GIGACHAT_CREDENTIALS", "test-only")
    monkeypatch.setenv("GIGACHAT_MODEL", "GigaChat-2-Pro")
    monkeypatch.setenv("GIGACHAT_FALLBACK_MODEL", "GigaChat-2")

    result = GigaChatProvider().generate(MealPlanRequest.model_validate(REQUEST), "request-1")
    assert models_seen == ["GigaChat-2-Pro", "GigaChat-2"]
    assert result.provider == "gigachat:GigaChat-2"
    assert result.retry_count == 1


def test_gigachat_corrects_unknown_product_on_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    corrections: list[str] = []

    class FakeGigaChat:
        def __init__(self, *, model: str, **kwargs: object) -> None:
            self.model = model

        def chat(self, message: dict) -> SimpleNamespace:
            if self.model == "GigaChat-2-Pro":
                days = demo_days(1)
                days[0]["meals"][0]["ingredients"][0]["name"] = "творог"
            else:
                corrections.append(message["messages"][1]["content"])
                days = demo_days(1)
            content = json.dumps({"days": days}, ensure_ascii=False)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
            )

    fake_package = ModuleType("gigachat")
    fake_package.GigaChat = FakeGigaChat
    fake_models = ModuleType("gigachat.models")
    fake_models.Chat = lambda **kwargs: kwargs
    fake_models.Messages = lambda **kwargs: kwargs
    fake_models.MessagesRole = SimpleNamespace(SYSTEM="system", USER="user")
    monkeypatch.setitem(sys.modules, "gigachat", fake_package)
    monkeypatch.setitem(sys.modules, "gigachat.models", fake_models)
    monkeypatch.setenv("GIGACHAT_CREDENTIALS", "test-only")
    monkeypatch.setenv("GIGACHAT_MODEL", "GigaChat-2-Pro")
    monkeypatch.setenv("GIGACHAT_FALLBACK_MODEL", "GigaChat-2")

    result = GigaChatProvider().generate(MealPlanRequest.model_validate(REQUEST), "request-2")
    assert result.retry_count == 1
    assert result.provider == "gigachat:GigaChat-2"
    assert corrections and '"творог" отсутствует' in corrections[0]
