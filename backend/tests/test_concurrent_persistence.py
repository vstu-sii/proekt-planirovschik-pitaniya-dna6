"""Concurrent first writes must not race on shared user and catalog rows."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.schemas import MealPlanRequest
from app.db.models import Base, User
from app.services import meal_plans
from app.services.providers import DemoProvider


def test_parallel_first_generations_share_one_user(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = create_engine(
        f"sqlite:///{tmp_path / 'parallel.sqlite'}", connect_args={"timeout": 10}
    )
    Base.metadata.create_all(database)
    make_session = sessionmaker(bind=database)
    monkeypatch.setattr(meal_plans, "provider_from_settings", lambda _: DemoProvider())
    request = MealPlanRequest.model_validate(
        {
            "profile": {"height_cm": 178, "weight_kg": 78},
            "goal": "поддержание веса",
            "budget": {"amount": 3500, "currency": "RUB"},
            "days": 1,
            "max_cook_time_min": 30,
        }
    )
    start = Barrier(4)

    def generate(_: int) -> str:
        with make_session() as session:
            start.wait(timeout=10)
            result = meal_plans.generate_and_store(session, request, user_id="parallel")
            return str(result.request_id)

    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(generate, range(4)))

    assert len(set(ids)) == 4
    with Session(database) as session:
        users = session.scalars(select(User).where(User.email == "parallel@meal-planner.local"))
        assert len(users.all()) == 1
