"""Server-side API key identity for the course prototype."""

import hmac
import json
import re
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import account_from_bearer
from app.core.config import settings
from app.db.session import get_db


def current_user(
    db: Annotated[Session, Depends(get_db)],
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> str:
    if authorization is not None:
        account = account_from_bearer(db, authorization)
        return f"account_{account.id.hex}"
    if not settings.user_api_keys and settings.app_env == "development":
        return "demo"
    try:
        keys = json.loads(settings.user_api_keys)
    except json.JSONDecodeError as exc:
        raise RuntimeError("USER_API_KEYS must be a JSON object") from exc
    if not isinstance(keys, dict) or not keys:
        raise RuntimeError("USER_API_KEYS must contain at least one user")
    if x_api_key is None:
        raise HTTPException(status_code=401, detail="X-API-Key required")
    for user_id, secret in keys.items():
        if (
            isinstance(user_id, str)
            and re.fullmatch(r"[a-z0-9_-]{1,60}", user_id)
            and isinstance(secret, str)
            and len(secret) >= 24
            and hmac.compare_digest(x_api_key, secret)
        ):
            return user_id
    raise HTTPException(status_code=401, detail="Invalid API key")
