"""Atomic daily quota reservation for the current single demo account.

Replace DEMO_USER with an authenticated principal when user login is introduced.
"""

import logging
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session
from prometheus_client import Counter

from app.core.config import settings

logger = logging.getLogger(__name__)
DEMO_USER = "demo"
REJECTIONS = Counter("meal_planner_quota_rejections_total", "Rejected generation requests")
RESERVATIONS = Counter("meal_planner_tokens_reserved_total", "Conservative token reservations")


def reserve_generation(db: Session) -> bool:
    day = datetime.now(UTC).date()
    result = db.execute(
        text(
            """INSERT INTO daily_usage (user_id, day, requests, reserved_tokens)
            SELECT :user_id, :day, 1, :tokens
            WHERE :request_limit > 0 AND :token_limit >= :tokens
            ON CONFLICT (user_id, day) DO UPDATE SET
                requests = daily_usage.requests + 1,
                reserved_tokens = daily_usage.reserved_tokens + :tokens
            WHERE daily_usage.requests < :request_limit
              AND daily_usage.reserved_tokens + :tokens <= :token_limit
            RETURNING requests"""
        ),
        {
            "user_id": DEMO_USER,
            "day": day,
            "tokens": settings.token_reservation,
            "request_limit": settings.daily_request_limit,
            "token_limit": settings.daily_token_budget,
        },
    )
    allowed = result.scalar_one_or_none() is not None
    db.commit()
    if not allowed:
        REJECTIONS.inc()
        logger.warning("quota_rejected user=%s day=%s", DEMO_USER, day)
    else:
        RESERVATIONS.inc(settings.token_reservation)
    return allowed
