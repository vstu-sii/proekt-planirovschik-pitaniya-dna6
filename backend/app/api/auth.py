"""Email/password entry for the course prototype."""

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import AuthAccount, AuthSession
from app.db.session import get_db

router = APIRouter(prefix="/api/v1/auth", tags=["Account"])
SESSION_LIFETIME = timedelta(days=7)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=320, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=12, max_length=128)


class SessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    email: str


class AccountResponse(BaseModel):
    email: str


def _password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)
    return f"scrypt$16384${salt.hex()}${digest.hex()}"


def _password_matches(password: str, stored: str) -> bool:
    try:
        algorithm, n, salt, digest = stored.split("$")
        if algorithm != "scrypt" or n != "16384":
            return False
        candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
        return hmac.compare_digest(candidate, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


def _new_session(db: Session, account: AuthAccount) -> SessionResponse:
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            account_id=account.id,
            expires_at=datetime.now(UTC) + SESSION_LIFETIME,
        )
    )
    db.commit()
    return SessionResponse(access_token=token, email=account.email)


def account_from_bearer(db: Session, authorization: str | None) -> AuthAccount:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Invalid session")
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    session = db.get(AuthSession, token_hash)
    if session is None:
        raise HTTPException(status_code=401, detail="Invalid session")
    expires_at = session.expires_at
    if (expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=UTC)) <= datetime.now(UTC):
        raise HTTPException(status_code=401, detail="Session expired")
    account = db.get(AuthAccount, session.account_id)
    if account is None:
        raise HTTPException(status_code=401, detail="Invalid session")
    return account


@router.post("/register", response_model=SessionResponse, status_code=201)
def register(payload: Credentials, db: Annotated[Session, Depends(get_db)]) -> SessionResponse:
    email = payload.email.strip().lower()
    account = AuthAccount(
        id=uuid.uuid4(), email=email, password_hash=_password_hash(payload.password)
    )
    db.add(account)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered") from exc
    return _new_session(db, account)


@router.post("/login", response_model=SessionResponse)
def login(payload: Credentials, db: Annotated[Session, Depends(get_db)]) -> SessionResponse:
    account = db.scalar(
        select(AuthAccount).where(AuthAccount.email == payload.email.strip().lower())
    )
    if account is None or not _password_matches(payload.password, account.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return _new_session(db, account)


@router.get("/me", response_model=AccountResponse)
def me(
    db: Annotated[Session, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
) -> AccountResponse:
    return AccountResponse(email=account_from_bearer(db, authorization).email)


@router.post("/logout", status_code=204)
def logout(
    db: Annotated[Session, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    account_from_bearer(db, authorization)
    token = authorization.removeprefix("Bearer ").strip()
    db.delete(db.get(AuthSession, hashlib.sha256(token.encode()).hexdigest()))
    db.commit()
