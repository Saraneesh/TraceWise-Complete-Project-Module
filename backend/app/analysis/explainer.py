"""Stage D: Evidence-grounded explanation generator with optional LLM + strict event ID validation."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import TYPE_CHECKING

import httpx

from ..config import settings
from .scoring import ScoredCandidate

if TYPE_CHECKING:
    from ..models import LogEvent

_EVENT_ID_REF_RE = re.compile(r"Event\s*#(\d+)", re.IGNORECASE)


@dataclass
class ExplanationResult:
    summary: str
    recommendations: list[str]
    cited_event_ids: list[int]
    mode: str = "deterministic"


def validate_cited_event_ids(text: str, valid_ids: set[int]) -> tuple[list[int], list[int]]:
    """Return (valid_cited_ids, hallucinated_ids) extracted from `Event #123` references."""
    found = [int(m) for m in _EVENT_ID_REF_RE.findall(text)]
    valid: list[int] = []
    hallucinated: list[int] = []
    for eid in found:
        if eid in valid_ids:
            if eid not in valid:
                valid.append(eid)
        else:
            hallucinated.append(eid)
    return valid, hallucinated


def _try_llm_explanation(
    candidates: list[ScoredCandidate],
    incident_events: list[LogEvent],
    limitations: list[str],
    valid_ids: set[int],
) -> ExplanationResult | None:
    """Optionally call an OpenAI-compatible endpoint with structured evidence only."""
    if not settings.openai_api_key:
        return None

    structured_candidates = [
        {
            "rank": c.rank,
            "event_id": c.event.id,
            "service": c.event.service_name,
            "score": c.score,
            "exception_type": c.event.exception_type,
            "file_ref": c.event.file_ref,
            "evidence": c.evidence,
            "message": c.event.message[:200],
        }
        for c in candidates[:3]
    ]
    prompt_payload = {
        "candidates": structured_candidates,
        "limitations": limitations,
        "valid_event_ids": sorted(valid_ids),
    }

    try:
        resp = httpx.post(
            f"{settings.openai_base_url.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.openai_model,
                "temperature": 0.1,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are TraceWise, a software root-cause assistant. "
                            "Use ONLY the structured evidence provided. Cite supporting events strictly "
                            "as 'Event #<id>' using only IDs from valid_event_ids. Return JSON with keys: "
                            "summary (string), recommendations (list of 2-3 short strings)."
                        ),
                    },
                    {"role": "user", "content": json.dumps(prompt_payload)},
                ],
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        summary = str(parsed.get("summary", "")).strip()
        recs = [str(r) for r in parsed.get("recommendations", []) if str(r).strip()]
        if not summary:
            return None

        cited, hallucinated = validate_cited_event_ids(summary + " " + " ".join(recs), valid_ids)
        if hallucinated:
            # Strip/fallback if model hallucinated non-existent event IDs
            return None
        if not cited and candidates:
            cited = [candidates[0].event.id]
        return ExplanationResult(
            summary=summary,
            recommendations=recs or ["Inspect the top-ranked candidate log line."],
            cited_event_ids=cited,
            mode="llm_grounded",
        )
    except Exception:
        return None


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

    llm_result = _try_llm_explanation(candidates, incident_events, limitations, valid_ids)
    if llm_result is not None:
        return llm_result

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

    validated_cited = [eid for eid in cited if eid in valid_ids]
    return ExplanationResult(
        summary=summary,
        recommendations=recommendations,
        cited_event_ids=validated_cited,
        mode="deterministic",
    )
