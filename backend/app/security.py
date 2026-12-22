"""API token authentication and ingestion rate-limiting helpers."""

from __future__ import annotations

from collections import defaultdict, deque
import hashlib
import hmac
import secrets
import time
from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import ApiToken

_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_api_token() -> tuple[str, str, str]:
    """Generate (raw_token, token_prefix, token_hash)."""
    raw = f"tw_{secrets.token_urlsafe(24)}"
    return raw, raw[:10], hash_token(raw)


def verify_workspace_token(
    workspace_id: int,
    authorization: str | None,
    db: Session,
) -> None:
    """Validate Bearer token when provided or when `enforce_api_tokens` is enabled."""
    if not authorization and not settings.enforce_api_tokens:
        return
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Bearer API token")

    raw_token = authorization.split(" ", 1)[1].strip()
    incoming_hash = hash_token(raw_token)
    active_tokens = (
        db.query(ApiToken)
        .filter(ApiToken.workspace_id == workspace_id, ApiToken.is_active.is_(True))
        .all()
    )
    if not any(hmac.compare_digest(t.token_hash, incoming_hash) for t in active_tokens):
        raise HTTPException(status_code=403, detail="Invalid or revoked API token")


def rate_limit_ingestion(request: Request) -> None:
    """Simple sliding-window rate limiter per client IP for ingestion endpoints."""
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    window_start = now - 60.0
    bucket = _RATE_BUCKETS[client_ip]
    while bucket and bucket[0] < window_start:
        bucket.popleft()
    if len(bucket) >= settings.rate_limit_per_minute:
        raise HTTPException(status_code=429, detail="Rate limit exceeded; retry in 60s")
    bucket.append(now)


def require_optional_bearer(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> tuple[str | None, Session]:
    return authorization, db
