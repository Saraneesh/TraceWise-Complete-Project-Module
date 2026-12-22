"""Stage D: Evidence-grounded explanation generator with strict event ID validation."""

from __future__ import annotations

from dataclasses import dataclass

from ..models import LogEvent
from .scoring import ScoredCandidate


@dataclass
class ExplanationResult:
    summary: str
    recommendations: list[str]
    cited_event_ids: list[int]


def generate_explanation(
    candidates: list[ScoredCandidate],
    incident_events: list[LogEvent],
    limitations: list[str],
) -> ExplanationResult:
    """Generate a grounded summary and next-step checks citing validated event IDs."""
    valid_ids = {e.id for e in incident_events}
    if not candidates:
        return ExplanationResult(
            summary="No root-cause candidates could be ranked because no valid error events were present.",
            recommendations=["Verify log format and ensure ERROR-level events are captured."],
            cited_event_ids=[],
        )

    top = candidates[0]
    ev = top.event
    cited: list[int] = [ev.id] if ev.id in valid_ids else []

    cause_desc = ev.exception_type or ev.message[:80]
    loc_note = f" at {ev.file_ref}" if ev.file_ref else ""
    summary = (
        f"Most likely initiating event: {ev.service_name} reported {cause_desc}{loc_note} "
        f"(Event #{ev.id}, line {ev.line_number}, ranking indicator {top.score:.2f}). "
        f"Evidence: {'; '.join(top.evidence)}."
    )
    if limitations:
        summary += f" Limitations: {' '.join(limitations)}"

    recommendations: list[str] = []
    if ev.file_ref:
        recommendations.append(f"Inspect {ev.file_ref} in {ev.service_name} for null/timeout handling.")
    if ev.exception_type and "Timeout" in ev.exception_type:
        recommendations.append(
            f"Check network latency, upstream timeouts, and retry configuration for {ev.service_name}."
        )
    elif ev.exception_type and "NullPointer" in ev.exception_type:
        recommendations.append(
            f"Add null checks / defensive validation around {ev.file_ref or ev.service_name}."
        )
    else:
        recommendations.append(f"Inspect {ev.service_name} logs around line {ev.line_number} (Event #{ev.id}).")

    if len(candidates) > 1:
        second = candidates[1]
        if second.event.id in valid_ids:
            cited.append(second.event.id)
        recommendations.append(
            f"Verify downstream impact on {second.event.service_name} (Event #{second.event.id})."
        )

    # Validate every cited ID exists in the incident
    validated_cited = [eid for eid in cited if eid in valid_ids]
    return ExplanationResult(
        summary=summary,
        recommendations=recommendations,
        cited_event_ids=validated_cited,
    )
