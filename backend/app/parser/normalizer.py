"""Message normalization for grouping repeated log errors."""

from __future__ import annotations

import re

_UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b")
_HEX_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
_NUM_RE = re.compile(r"\b\d+\b")
_TRACE_RE = re.compile(r"\b(?:trace_id|request_id)=[^\s]+", re.IGNORECASE)
_WS_RE = re.compile(r"\s+")


def normalize_message(message: str) -> str:
    """Replace volatile identifiers (UUIDs, IPs, numbers, trace IDs) for grouping."""
    text = _TRACE_RE.sub("", message)
    text = _UUID_RE.sub("<UUID>", text)
    text = _IP_RE.sub("<IP>", text)
    text = _HEX_RE.sub("<HEX>", text)
    text = _NUM_RE.sub("<NUM>", text)
    return _WS_RE.sub(" ", text).strip()
