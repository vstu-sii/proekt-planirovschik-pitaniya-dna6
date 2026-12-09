from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Base
from app.services.quota import reserve_generation


def test_daily_generation_limit() -> None:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as db:
            allowed = min(
                settings.daily_request_limit,
                settings.daily_token_budget // settings.token_reservation,
            )
            reservations = [reserve_generation(db, "alice") for _ in range(allowed)]
            assert all(item.allowed for item in reservations)
            assert not reservations[0].use_cheap_model
            assert reservations[-1].use_cheap_model
            assert not reserve_generation(db, "alice").allowed
            assert reserve_generation(db, "bob").allowed
    finally:
        engine.dispose()
