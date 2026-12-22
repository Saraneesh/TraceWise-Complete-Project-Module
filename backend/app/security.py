"""Authentication, API token verification, and ingestion rate-limiting helpers."""

from __future__ import annotations

import base64
from collections import defaultdict, deque
import hashlib
import hmac
import json
import os
import secrets
import time
from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import ApiToken, User

_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def hash_password(password: str) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt_hex, digest_hex = stored_hash.split("$", 1)
    try:
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return hmac.compare_digest(actual, expected)


def create_session_token(user_id: int, email: str, ttl_seconds: int = 86400) -> str:
    """Create a compact HMAC-SHA256 signed session token."""
    payload = {
        "sub": user_id,
        "email": email,
        "exp": int(time.time()) + ttl_seconds,
    }
    raw_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii").rstrip("=")
    sig = hmac.new(settings.auth_secret.encode("utf-8"), raw_b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw_b64}.{sig}"


def decode_session_token(token: str) -> dict | None:
    if "." not in token:
        return None
    raw_b64, sig = token.rsplit(".", 1)
    expected_sig = hmac.new(
        settings.auth_secret.encode("utf-8"), raw_b64.encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    padded = raw_b64 + "=" * (-len(raw_b64) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except Exception:
        return None
    if payload.get("exp", 0) < int(time.time()):
        return None
    return payload


def get_current_user_optional(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    if token.startswith("tw_"):
        return None
    payload = decode_session_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired session token")
    user = db.query(User).filter(User.id == payload["sub"]).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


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
