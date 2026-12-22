"""Grounded interactive AI Q&A assistant for an incident."""

from __future__ import annotations

from dataclasses import dataclass
import json
import httpx

from ..config import settings
from ..models import Incident, LogEvent, RootCauseCandidate
from .code_context import CodeContextResult
from .explainer import validate_cited_event_ids
from .fix_advisor import FixSuggestion


@dataclass
class AiChatReply:
    answer: str
    cited_event_ids: list[int]
    suggested_followups: list[str]
    mode: str = "grounded_assistant"


def _try_llm_chat(
    question: str,
    incident: Incident,
    candidates: list[RootCauseCandidate],
    events: list[LogEvent],
    fix: FixSuggestion,
) -> AiChatReply | None:
    if not settings.openai_api_key:
        return None
    valid_ids = {e.id for e in events}
    context = {
        "incident": {"id": incident.id, "title": incident.title, "severity": incident.severity},
        "candidates": [
            {
                "rank": c.rank,
                "event_id": c.event_id,
                "service": c.service_name,
                "cause": c.candidate_cause,
                "score": c.score,
                "evidence": c.evidence_json,
            }
            for c in candidates[:3]
        ],
        "events": [
            {
                "id": e.id,
                "line": e.line_number,
                "service": e.service_name,
                "severity": e.severity,
                "message": e.message[:180],
                "file_ref": e.file_ref,
            }
            for e in events[:20]
        ],
        "fix": {"title": fix.title, "cause": fix.likely_cause, "patch": fix.suggested_patch},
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
                "temperature": 0.2,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are TraceWise AI. Answer concisely in plain English using ONLY the provided "
                            "incident context. Always cite supporting events as 'Event #<id>'. Never invent IDs."
                        ),
                    },
                    {"role": "user", "content": f"Context:\n{json.dumps(context)}\n\nQuestion: {question}"},
                ],
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        answer = resp.json()["choices"][0]["message"]["content"].strip()
        cited, hallucinated = validate_cited_event_ids(answer, valid_ids)
        if hallucinated:
            return None
        return AiChatReply(
            answer=answer,
            cited_event_ids=cited or ([candidates[0].event_id] if candidates else []),
            suggested_followups=[
                "How do I fix this issue?",
                "What happened step by step?",
                "Show me the exact buggy code line",
            ],
            mode="llm_grounded",
        )
    except Exception:
        return None


def answer_incident_question(
    question: str,
    incident: Incident,
    candidates: list[RootCauseCandidate],
    events: list[LogEvent],
    code_contexts: list[CodeContextResult],
    fix: FixSuggestion,
) -> AiChatReply:
    """Answer developer questions about an incident using deterministic grounded facts (or optional LLM)."""
    llm = _try_llm_chat(question, incident, candidates, events, fix)
    if llm is not None:
        return llm

    q = question.lower().strip()
    top = candidates[0] if candidates else None
    valid_ids = {e.id for e in events}
    cited: list[int] = [top.event_id] if (top and top.event_id in valid_ids) else []

    followups = [
        "Why is this the root cause?",
        "How do I fix this?",
        "What happened step by step?",
        "Which file and line broke?",
    ]

    if any(k in q for k in ("fix", "solve", "patch", "mitigat", "resolve")):
        steps = "\n".join(f"• {s}" for s in fix.verification_steps)
        answer = (
            f"**Recommended Fix ({fix.title}):**\n{fix.likely_cause}\n\n"
            f"```text\n{fix.suggested_patch}\n```\n\n"
            f"**Verification Checklist:**\n{steps}"
        )
    elif any(k in q for k in ("code", "file", "line", "where", "source", "commit")):
        if code_contexts:
            ctx = code_contexts[0]
            target_line = next((ln for ln in ctx.snippet if ln.is_target), None)
            line_txt = target_line.content.strip() if target_line else ""
            commits = ", ".join(ctx.recent_commits) if ctx.recent_commits else "No recent commits recorded"
            answer = (
                f"The failing code reference points to **`{ctx.resolved_path}` (line {ctx.target_line})**:\n"
                f"`{line_txt}`\n\n"
                f"**Recent Git commits:** {commits}"
            )
        elif top and top.event_id in valid_ids:
            ev = next((e for e in events if e.id == top.event_id), None)
            answer = (
                f"No local source file matched, but Event #{top.event_id} in `{top.service_name}` "
                f"failed at log line {ev.line_number if ev else '?'}: `{ev.message if ev else top.candidate_cause}`."
            )
        else:
            answer = "No file:line stack trace reference was found in this incident's logs."
    elif any(k in q for k in ("step", "timeline", "sequence", "cascade", "what happened", "order")):
        err_or_all = [e for e in events if e.severity in ("ERROR", "CRITICAL")] or events
        steps_list = [
            f"{i}. **[{e.service_name}]** (Event #{e.id}, line {e.line_number}): {e.message}"
            for i, e in enumerate(err_or_all[:6], start=1)
        ]
        cited = [e.id for e in err_or_all[:6] if e.id in valid_ids]
        blast = ", ".join(fix.blast_radius_services) if fix.blast_radius_services else "none"
        answer = (
            f"**Failure Cascade Sequence:**\n" + "\n".join(steps_list) + f"\n\n**Downstream services impacted:** {blast}"
        )
    else:
        # Default / "why is this the root cause?"
        if top:
            ev_lines = "\n".join(f"• {e}" for e in (top.evidence_json or []))
            runner_up = (
                f"\n\nRunner-up: `{candidates[1].service_name}` (Event #{candidates[1].event_id}, score {candidates[1].score:.2f})."
                if len(candidates) > 1
                else ""
            )
            if len(candidates) > 1 and candidates[1].event_id in valid_ids:
                cited.append(candidates[1].event_id)
            answer = (
                f"**`{top.service_name}`** is ranked #1 (confidence `{round(top.score * 100)}%`) because of Event #{top.event_id} "
                f"(`{top.candidate_cause}`):\n{ev_lines}{runner_up}"
            )
        else:
            answer = "No error candidates were found in this incident."

    return AiChatReply(
        answer=answer,
        cited_event_ids=cited,
        suggested_followups=followups,
        mode="grounded_assistant",
    )
