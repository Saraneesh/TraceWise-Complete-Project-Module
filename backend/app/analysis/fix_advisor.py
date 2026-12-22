"""Automated fix-suggestion and cascade blast-radius analyzer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..models import LogEvent, RootCauseCandidate


@dataclass
class FixSuggestion:
    title: str
    root_service: str
    exception_type: str
    file_ref: str | None
    likely_cause: str
    suggested_patch: str
    verification_steps: list[str]
    blast_radius_services: list[str]
    downstream_error_count: int


_FIX_TEMPLATES: dict[str, tuple[str, str, list[str]]] = {
    "NullPointerException": (
        "Dereferenced a null object or uninitialized return value from an upstream dependency.",
        "// Guard against null upstream responses before dereferencing:\n"
        "if (paymentResult == null || !paymentResult.isSuccess()) {\n"
        "    throw new OrderProcessingException(\"Upstream payment unavailable\");\n"
        "}",
        [
            "Add null-safety unit test covering failed/null upstream response.",
            "Verify exception propagates a structured HTTP 503 instead of unhandled NPE.",
        ],
    ),
    "TimeoutError": (
        "Upstream network or gateway call exceeded its configured timeout budget.",
        "// Configure bounded timeouts + exponential backoff with circuit breaker:\n"
        "HttpClient.newBuilder()\n"
        "    .connectTimeout(Duration.ofSeconds(2))\n"
        "    .build();\n"
        "// Add retry (max 2) + fallback when gateway latency spikes.",
        [
            "Check upstream gateway latency and connection pool saturation.",
            "Confirm retry policy uses idempotency keys to prevent duplicate charges.",
        ],
    ),
    "SQLException": (
        "Database connection pool exhausted or query deadlock timed out under load.",
        "# Tune pool size & statement timeout (HikariCP / SQLAlchemy):\n"
        "maximumPoolSize: 20\n"
        "connectionTimeout: 3000ms\n"
        "statement_timeout: 5000ms",
        [
            "Inspect slow query logs and missing indexes on hot tables.",
            "Ensure connections/transactions are closed in finally/with blocks.",
        ],
    ),
    "AuthenticationError": (
        "Token verification or upstream identity provider check failed.",
        "// Validate token expiry & signature cleanly before downstream calls:\n"
        "if (token == null || token.isExpired()) {\n"
        "    return ResponseEntity.status(401).body(\"Refresh required\");\n"
        "}",
        [
            "Verify signing secret / JWKS endpoint availability and clock skew.",
            "Confirm failed auth returns 401 without triggering 502 downstream cascades.",
        ],
    ),
}


def build_fix_suggestion(
    top_candidate: RootCauseCandidate | None,
    events: list[LogEvent],
) -> FixSuggestion:
    """Generate a targeted fix patch, blast-radius summary, and verification checklist."""
    error_events = [e for e in events if e.severity in ("ERROR", "CRITICAL")]
    root_svc = top_candidate.service_name if top_candidate else (error_events[0].service_name if error_events else "unknown")

    top_event = next((e for e in events if top_candidate and e.id == top_candidate.event_id), None)
    if top_event is None and error_events:
        top_event = error_events[0]

    exc_type = (top_event.exception_type if top_event else None) or "RuntimeError"
    file_ref = top_event.file_ref if top_event else None

    downstream_services = sorted({e.service_name for e in error_events if e.service_name != root_svc})
    downstream_errors = sum(1 for e in error_events if e.service_name != root_svc)

    matched_key = next((k for k in _FIX_TEMPLATES if k.lower() in exc_type.lower()), None)
    if matched_key:
        likely_cause, patch, steps = _FIX_TEMPLATES[matched_key]
    else:
        likely_cause = f"{root_svc} emitted {exc_type}: {top_event.message[:120] if top_event else 'unexpected failure'}."
        patch = (
            f"# Wrap {root_svc} critical call with structured error handling & trace propagation:\n"
            "try:\n"
            "    result = call_dependency(trace_id=trace_id)\n"
            "except Exception as exc:\n"
            "    logger.error('Failed %s trace_id=%s: %s', service, trace_id, exc)"
        )
        steps = [
            f"Inspect {file_ref or root_svc} logs around the initiating timestamp.",
            "Add a regression test reproducing this failure scenario.",
        ]

    return FixSuggestion(
        title=f"Mitigate {exc_type} in {root_svc}",
        root_service=root_svc,
        exception_type=exc_type,
        file_ref=file_ref,
        likely_cause=likely_cause,
        suggested_patch=patch,
        verification_steps=steps,
        blast_radius_services=downstream_services,
        downstream_error_count=downstream_errors,
    )
