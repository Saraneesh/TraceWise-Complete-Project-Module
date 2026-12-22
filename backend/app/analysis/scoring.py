"""Stage C: Transparent weighted candidate scoring."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .correlation import find_upstream_services

if TYPE_CHECKING:
    from ..models import LogEvent

DEFAULT_WEIGHTS: dict[str, float] = {
    "trace_linkage": 0.30,
    "temporal_order": 0.20,
    "dependency_direction": 0.20,
    "anomaly_strength": 0.15,
    "recurrence": 0.15,
}


@dataclass
class ScoredCandidate:
    event: LogEvent
    score: float
    evidence: list[str]
    rank: int = 1


def score_candidates(
    incident_events: list[LogEvent],
    deps_map: dict[str, list[str]],
    anomalous_services: set[str],
    historical_sig_counts: Counter[tuple[str, str]] | None = None,
    weights: dict[str, float] | None = None,
) -> tuple[list[ScoredCandidate], list[str]]:
    """Score error events in an incident and return ranked candidates + limitations."""
    error_events = [
        e for e in incident_events if not e.is_malformed and e.severity in ("ERROR", "CRITICAL")
    ]
    if not error_events:
        return [], ["No ERROR/CRITICAL events found in this incident."]

    error_events.sort(key=lambda e: (e.timestamp.timestamp() if e.timestamp else 0.0, e.line_number))
    incident_services = {e.service_name for e in error_events}
    earliest_ts = error_events[0].timestamp
    msg_counts = Counter((e.service_name, e.normalized_message) for e in error_events)

    limitations: list[str] = []
    missing_trace = sum(1 for e in error_events if not e.trace_id)
    if missing_trace > 0:
        limitations.append(
            f"Missing trace_id on {missing_trace} error event(s); correlation confidence is reduced."
        )
    if any(e.out_of_order for e in incident_events):
        limitations.append(
            "Out-of-order timestamps detected; timeline order may reflect delayed log flushing."
        )
    if not deps_map:
        limitations.append("No service dependencies configured; upstream/downstream direction could not be verified.")

    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    scored: list[ScoredCandidate] = []
    for idx, ev in enumerate(error_events):
        score = 0.0
        evidence: list[str] = []

        # 1. Trace linkage
        if ev.trace_id:
            linked_others = [o for o in error_events if o.id != ev.id and o.trace_id == ev.trace_id]
            if linked_others:
                score += w["trace_linkage"]
                evidence.append(f"Shares trace_id '{ev.trace_id}' with {len(linked_others)} related error(s)")
            else:
                score += w["trace_linkage"] * 0.5
                evidence.append(f"Has trace_id '{ev.trace_id}'")

        # 2. Temporal order
        if idx == 0 and len(error_events) > 1:
            score += w["temporal_order"]
            downstream_svcs = sorted({o.service_name for o in error_events[1:] if o.service_name != ev.service_name})
            if downstream_svcs:
                evidence.append(f"Earliest failure; occurred before {', '.join(downstream_svcs)} failure")
            else:
                evidence.append("Earliest failure in the incident timeline")
        elif earliest_ts and ev.timestamp and ev.timestamp == earliest_ts:
            score += w["temporal_order"] * 0.75
            evidence.append("Occurred at the earliest incident timestamp")
        elif len(error_events) == 1:
            score += w["temporal_order"]
            evidence.append("Only failure event in this incident")

        # 3. Dependency direction
        downstream_dependents = find_upstream_services(ev.service_name, incident_services, deps_map)
        if downstream_dependents:
            score += w["dependency_direction"]
            evidence.append(
                f"{ev.service_name} is an upstream dependency of {', '.join(downstream_dependents)}"
            )

        # 4. Anomaly strength
        if ev.service_name in anomalous_services:
            score += w["anomaly_strength"]
            evidence.append(f"{ev.service_name} showed an anomalous error-rate spike")

        # 5. Recurrence
        local_freq = msg_counts[(ev.service_name, ev.normalized_message)]
        hist_freq = historical_sig_counts[(ev.service_name, ev.normalized_message)] if historical_sig_counts else 0
        if local_freq >= 2 or hist_freq >= 2:
            score += w["recurrence"]
            evidence.append(f"Pattern recurred {max(local_freq, hist_freq)} time(s)")

        if ev.file_ref:
            evidence.append(f"Source location referenced: {ev.file_ref}")

        scored.append(ScoredCandidate(event=ev, score=round(min(score, 1.0), 3), evidence=evidence))

    scored.sort(key=lambda c: (-c.score, c.event.line_number))
    for rank, item in enumerate(scored, start=1):
        item.rank = rank

    return scored, limitations
