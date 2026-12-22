"""Secret and PII redaction for untrusted log lines."""

from __future__ import annotations

import re

_REDACTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # Bearer tokens
    (
        re.compile(r"(Authorization\s*:\s*Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE),
        r"\1[REDACTED_TOKEN]",
    ),
    (
        re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{8,}", re.IGNORECASE),
        "Bearer [REDACTED_TOKEN]",
    ),
    # Key-value secrets (password, pwd, secret, token, api_key, apikey, access_key)
    (
        re.compile(
            r"\b(password|passwd|pwd|secret|token|api_key|apikey|access_key|auth_token)\s*([=:])\s*['\"]?[^\s'\";,]+['\"]?",
            re.IGNORECASE,
        ),
        r"\1\2[REDACTED]",
    ),
    # Common API token prefixes
    (
        re.compile(r"\b(?:sk-live|sk-test|sk|ghp|gho|xoxb|AIza)[-_A-Za-z0-9]{10,}\b"),
        "[REDACTED_KEY]",
    ),
    # Email addresses
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
)


def redact_secrets(text: str) -> tuple[str, bool]:
    """Redact likely passwords, tokens, API keys, and emails from a log string.

    Returns (redacted_text, was_redacted).
    """
    redacted = text
    for pattern, replacement in _REDACTION_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted, redacted != text
