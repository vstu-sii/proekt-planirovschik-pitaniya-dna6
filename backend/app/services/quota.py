"""Atomic daily quota reservation keyed by server-authenticated user."""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from prometheus_client import Counter
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings

logger = logging.getLogger(__name__)
REJECTIONS = Counter("meal_planner_quota_rejections_total", "Rejected generation requests")
RESERVATIONS = Counter("meal_planner_tokens_reserved_total", "Conservative token reservations")


@dataclass(frozen=True)
class Reservation:
    allowed: bool
    use_cheap_model: bool


def reserve_generation(db: Session, user_id: str) -> Reservation:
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
            "user_id": user_id,
            "day": day,
            "tokens": settings.token_reservation,
            "request_limit": settings.daily_request_limit,
            "token_limit": settings.daily_token_budget,
        },
    )
    count = result.scalar_one_or_none()
    allowed = count is not None
    db.commit()
    if not allowed:
        REJECTIONS.inc()
        logger.warning("quota_rejected user=%s day=%s", user_id, day)
    else:
        RESERVATIONS.inc(settings.token_reservation)
    # Switch after 75% of the effective daily allocation has been reserved.
    effective_limit = min(
        settings.daily_request_limit,
        settings.daily_token_budget // settings.token_reservation,
    )
    use_cheap = bool(count and count * 4 >= effective_limit * 3)
    return Reservation(allowed, use_cheap)
