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
            for _ in range(allowed):
                assert reserve_generation(db)
            assert not reserve_generation(db)
    finally:
        engine.dispose()
