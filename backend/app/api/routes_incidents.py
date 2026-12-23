"""Incident endpoints: list, details, timeline, root-causes, and feedback."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from ..analysis.ai_chat import answer_incident_question
from ..analysis.code_context import resolve_code_context
from ..analysis.fix_advisor import build_fix_suggestion
from ..analysis.patch_applier import apply_unified_fix, build_unified_diff
from ..analysis.scoring import DEFAULT_WEIGHTS
from ..database import get_db
from ..models import (
    AlertDelivery,
    AnalysisReport,
    Feedback,
    Incident,
    IncidentEvent,
    LogEvent,
    RootCauseCandidate,
    WatchedProject,
    Workspace,
)
from ..schemas import (
    AnalysisReportOut,
    ApplyFixOut,
    CodeContextItemOut,
    CodeLineOut,
    FeedbackIn,
    FeedbackOut,
    FixSuggestionOut,
    IncidentAskIn,
    IncidentAskOut,
    IncidentDetailOut,
    IncidentStatusIn,
    IncidentSummaryOut,
    LogEventOut,
    RootCauseCandidateOut,
    RootCauseResponseOut,
    UnifiedDiffOut,
)

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get("", response_model=list[IncidentSummaryOut])
def list_incidents(
    workspace_id: int = Query(1),
    severity: str | None = Query(None),
    service: str | None = Query(None),
    status: str | None = Query(None),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[IncidentSummaryOut]:
    query = db.query(Incident).filter(Incident.workspace_id == workspace_id)
    if severity:
        query = query.filter(Incident.severity == severity.upper())
    if service:
        query = query.filter(Incident.primary_service == service)
    if status:
        query = query.filter(Incident.status == status.lower())
    if search:
        query = query.filter(Incident.title.ilike(f"%{search.strip()}%"))
    return query.order_by(Incident.id.desc()).all()


@router.patch("/{incident_id}/status", response_model=IncidentSummaryOut)
def update_incident_status(
    incident_id: int,
    payload: IncidentStatusIn,
    db: Session = Depends(get_db),
) -> IncidentSummaryOut:
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    inc.status = payload.status
    db.commit()
    db.refresh(inc)
    return inc


@router.delete("/{incident_id}", status_code=204)
def delete_incident(incident_id: int, db: Session = Depends(get_db)) -> None:
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    db.query(AlertDelivery).filter(AlertDelivery.incident_id == incident_id).delete()
    db.query(Feedback).filter(Feedback.incident_id == incident_id).delete()
    db.query(AnalysisReport).filter(AnalysisReport.incident_id == incident_id).delete()
    db.query(RootCauseCandidate).filter(RootCauseCandidate.incident_id == incident_id).delete()
    db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id).delete()
    db.delete(inc)
    db.commit()


@router.get("/{incident_id}/report.md", response_class=PlainTextResponse)
def export_incident_markdown(incident_id: int, db: Session = Depends(get_db)) -> str:
    """Export an incident postmortem report in Markdown format."""
    detail = get_incident_details(incident_id, db)
    lines = [
        f"# Incident #{detail.id}: {detail.title}",
        "",
        f"- **Status:** {detail.status}",
        f"- **Severity:** {detail.severity}",
        f"- **Primary Service:** `{detail.primary_service}`",
        f"- **Event Count:** {detail.event_count}",
        f"- **First Seen (UTC):** {detail.first_seen.isoformat() if detail.first_seen else 'N/A'}",
        "",
    ]
    if detail.report:
        lines.extend(["## Executive Summary", detail.report.summary, ""])
    if detail.candidates:
        lines.append("## Ranked Root-Cause Candidates")
        for c in detail.candidates:
            lines.append(f"### Rank #{c.rank}: `{c.service}` — {c.candidate_cause} (Score: {c.score:.2f})")
            for ev in c.evidence:
                lines.append(f"- {ev}")
            lines.append("")
    if detail.report and detail.report.recommendations:
        lines.append("## Recommended Next Checks")
        for rec in detail.report.recommendations:
            lines.append(f"- {rec}")
        lines.append("")
    if detail.limitations:
        lines.append("## Limitations & Uncertainty")
        for lim in detail.limitations:
            lines.append(f"- {lim}")
    return "\n".join(lines)


def _compute_signal_breakdown(evidence: list[str], weights: dict[str, float]) -> dict[str, float]:
    joined = " ".join(evidence).lower()
    breakdown: dict[str, float] = {
        "trace_linkage": 0.0,
        "temporal_order": 0.0,
        "dependency_direction": 0.0,
        "anomaly_strength": 0.0,
        "recurrence": 0.0,
    }
    if "shares trace_id" in joined:
        breakdown["trace_linkage"] = weights["trace_linkage"]
    elif "has trace_id" in joined:
        breakdown["trace_linkage"] = round(weights["trace_linkage"] * 0.5, 3)

    if "earliest failure" in joined or "only failure" in joined:
        breakdown["temporal_order"] = weights["temporal_order"]
    elif "earliest incident timestamp" in joined:
        breakdown["temporal_order"] = round(weights["temporal_order"] * 0.75, 3)

    if "upstream dependency" in joined:
        breakdown["dependency_direction"] = weights["dependency_direction"]
    if "anomalous" in joined:
        breakdown["anomaly_strength"] = weights["anomaly_strength"]
    if "recurred" in joined:
        breakdown["recurrence"] = weights["recurrence"]
    return breakdown


@router.get("/{incident_id}", response_model=IncidentDetailOut)
def get_incident_details(incident_id: int, db: Session = Depends(get_db)) -> IncidentDetailOut:
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    ws = db.query(Workspace).filter(Workspace.id == inc.workspace_id).first()
    weights = {**DEFAULT_WEIGHTS, **(ws.scoring_weights or {})} if ws else dict(DEFAULT_WEIGHTS)

    cands = (
        db.query(RootCauseCandidate)
        .filter(RootCauseCandidate.incident_id == incident_id)
        .order_by(RootCauseCandidate.rank.asc())
        .all()
    )
    report = (
        db.query(AnalysisReport)
        .filter(AnalysisReport.incident_id == incident_id)
        .order_by(AnalysisReport.id.desc())
        .first()
    )
    return IncidentDetailOut(
        id=inc.id,
        workspace_id=inc.workspace_id,
        title=inc.title,
        status=inc.status,
        severity=inc.severity,
        primary_service=inc.primary_service,
        first_seen=inc.first_seen,
        last_seen=inc.last_seen,
        event_count=inc.event_count,
        has_anomaly=inc.has_anomaly,
        limitations=inc.limitations or [],
        candidates=[
            RootCauseCandidateOut(
                id=c.id,
                rank=c.rank,
                event_id=c.event_id,
                service=c.service_name,
                candidate_cause=c.candidate_cause,
                score=c.score,
                evidence=c.evidence_json or [],
                signal_breakdown=_compute_signal_breakdown(c.evidence_json or [], weights),
            )
            for c in cands
        ],
        report=AnalysisReportOut(
            summary=report.summary,
            recommendations=report.recommendations_json or [],
            cited_event_ids=report.cited_event_ids or [],
            mode=getattr(report, "mode", "deterministic") or "deterministic",
        )
        if report
        else None,
    )


@router.get("/{incident_id}/timeline", response_model=list[LogEventOut])
def get_incident_timeline(
    incident_id: int,
    severity: str | None = Query(None),
    service: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[LogEventOut]:
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    rows = (
        db.query(LogEvent, IncidentEvent.relationship_type)
        .join(IncidentEvent, IncidentEvent.event_id == LogEvent.id)
        .filter(IncidentEvent.incident_id == incident_id)
        .order_by(LogEvent.timestamp.asc(), LogEvent.line_number.asc())
        .all()
    )
    output: list[LogEventOut] = []
    for ev, rel in rows:
        if severity and ev.severity != severity.upper():
            continue
        if service and ev.service_name != service:
            continue
        out = LogEventOut.model_validate(ev)
        out.relationship_type = rel
        output.append(out)
    return output


@router.get("/{incident_id}/root-causes", response_model=RootCauseResponseOut)
def get_root_causes(incident_id: int, db: Session = Depends(get_db)) -> RootCauseResponseOut:
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    ws = db.query(Workspace).filter(Workspace.id == inc.workspace_id).first()
    weights = {**DEFAULT_WEIGHTS, **(ws.scoring_weights or {})} if ws else dict(DEFAULT_WEIGHTS)

    cands = (
        db.query(RootCauseCandidate)
        .filter(RootCauseCandidate.incident_id == incident_id)
        .order_by(RootCauseCandidate.rank.asc())
        .all()
    )
    return RootCauseResponseOut(
        incident_id=inc.id,
        status=inc.status,
        candidates=[
            RootCauseCandidateOut(
                id=c.id,
                rank=c.rank,
                event_id=c.event_id,
                service=c.service_name,
                candidate_cause=c.candidate_cause,
                score=c.score,
                evidence=c.evidence_json or [],
                signal_breakdown=_compute_signal_breakdown(c.evidence_json or [], weights),
            )
            for c in cands
        ],
        limitations=inc.limitations or [],
    )


@router.post("/{incident_id}/feedback", response_model=FeedbackOut, status_code=201)
def submit_feedback(
    incident_id: int,
    payload: FeedbackIn,
    db: Session = Depends(get_db),
) -> FeedbackOut:
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    cand = (
        db.query(RootCauseCandidate)
        .filter(RootCauseCandidate.id == payload.candidate_id, RootCauseCandidate.incident_id == incident_id)
        .first()
    )
    if not cand:
        raise HTTPException(status_code=404, detail="Root-cause candidate not found for this incident")

    fb = Feedback(
        incident_id=incident_id,
        candidate_id=payload.candidate_id,
        rating=payload.rating,
        confirmed_cause=payload.confirmed_cause,
        comment=payload.comment,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return fb


def _get_workspace_project_root(db: Session, workspace_id: int) -> str | None:
    watch = db.query(WatchedProject).filter(WatchedProject.workspace_id == workspace_id).first()
    return watch.project_path if (watch and watch.project_path) else None


@router.get("/{incident_id}/code-context", response_model=list[CodeContextItemOut])
def get_incident_code_context(
    incident_id: int,
    db: Session = Depends(get_db),
) -> list[CodeContextItemOut]:
    """Resolve source-code snippets and recent git commits for referenced file:line pairs."""
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    project_root = _get_workspace_project_root(db, inc.workspace_id)
    rows = (
        db.query(LogEvent)
        .join(IncidentEvent, IncidentEvent.event_id == LogEvent.id)
        .filter(IncidentEvent.incident_id == incident_id, LogEvent.file_ref.isnot(None))
        .order_by(LogEvent.line_number.asc())
        .all()
    )

    items: list[CodeContextItemOut] = []
    seen_refs: set[str] = set()
    for ev in rows:
        if not ev.file_ref or ev.file_ref in seen_refs:
            continue
        ctx = resolve_code_context(ev.file_ref, project_root=project_root)
        if ctx is None:
            continue
        seen_refs.add(ev.file_ref)
        items.append(
            CodeContextItemOut(
                event_id=ev.id,
                service=ev.service_name,
                file_ref=ctx.file_ref,
                resolved_path=ctx.resolved_path,
                target_line=ctx.target_line,
                snippet=[
                    CodeLineOut(
                        line_number=ln.line_number,
                        content=ln.content,
                        is_target=ln.is_target,
                    )
                    for ln in ctx.snippet
                ],
                recent_commits=ctx.recent_commits,
            )
        )
    return items


@router.get("/{incident_id}/fix-suggestions", response_model=FixSuggestionOut)
def get_incident_fix_suggestions(
    incident_id: int,
    db: Session = Depends(get_db),
) -> FixSuggestionOut:
    """Return targeted code/config patch suggestions and cascade blast radius."""
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    top_cand = (
        db.query(RootCauseCandidate)
        .filter(RootCauseCandidate.incident_id == incident_id)
        .order_by(RootCauseCandidate.rank.asc())
        .first()
    )
    events = (
        db.query(LogEvent)
        .join(IncidentEvent, IncidentEvent.event_id == LogEvent.id)
        .filter(IncidentEvent.incident_id == incident_id)
        .order_by(LogEvent.timestamp.asc(), LogEvent.line_number.asc())
        .all()
    )
    project_root = _get_workspace_project_root(db, inc.workspace_id)
    code_ctxs = []
    for ev in events:
        if ev.file_ref:
            ctx = resolve_code_context(ev.file_ref, project_root=project_root)
            if ctx is not None:
                code_ctxs.append(ctx)

    sug = build_fix_suggestion(top_cand, events, code_contexts=code_ctxs)
    return FixSuggestionOut(
        title=sug.title,
        root_service=sug.root_service,
        exception_type=sug.exception_type,
        file_ref=sug.file_ref,
        likely_cause=sug.likely_cause,
        suggested_patch=sug.suggested_patch,
        verification_steps=sug.verification_steps,
        blast_radius_services=sug.blast_radius_services,
        downstream_error_count=sug.downstream_error_count,
    )


@router.post("/{incident_id}/ask", response_model=IncidentAskOut)
def ask_incident_ai(
    incident_id: int,
    payload: IncidentAskIn,
    db: Session = Depends(get_db),
) -> IncidentAskOut:
    """Interactive grounded AI Q&A about an incident's root cause, code, timeline, or fix."""
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    cands = (
        db.query(RootCauseCandidate)
        .filter(RootCauseCandidate.incident_id == incident_id)
        .order_by(RootCauseCandidate.rank.asc())
        .all()
    )
    events = (
        db.query(LogEvent)
        .join(IncidentEvent, IncidentEvent.event_id == LogEvent.id)
        .filter(IncidentEvent.incident_id == incident_id)
        .order_by(LogEvent.timestamp.asc(), LogEvent.line_number.asc())
        .all()
    )
    project_root = _get_workspace_project_root(db, inc.workspace_id)
    code_ctxs = []
    for ev in events:
        if ev.file_ref:
            ctx = resolve_code_context(ev.file_ref, project_root=project_root)
            if ctx is not None:
                code_ctxs.append(ctx)
                break
    fix = build_fix_suggestion(cands[0] if cands else None, events, code_contexts=code_ctxs)
    reply = answer_incident_question(payload.question, inc, cands, events, code_ctxs, fix)
    return IncidentAskOut(
        answer=reply.answer,
        cited_event_ids=reply.cited_event_ids,
        suggested_followups=reply.suggested_followups,
        mode=reply.mode,
    )


def _resolve_incident_patch_target(db: Session, incident_id: int):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    top_cand = (
        db.query(RootCauseCandidate)
        .filter(RootCauseCandidate.incident_id == incident_id)
        .order_by(RootCauseCandidate.rank.asc())
        .first()
    )
    events = (
        db.query(LogEvent)
        .join(IncidentEvent, IncidentEvent.event_id == LogEvent.id)
        .filter(IncidentEvent.incident_id == incident_id)
        .order_by(LogEvent.timestamp.asc(), LogEvent.line_number.asc())
        .all()
    )
    project_root = _get_workspace_project_root(db, inc.workspace_id)
    refs: list[str] = []
    if top_cand:
        cand_ev = next((ev for ev in events if ev.id == top_cand.event_id), None)
        if cand_ev and cand_ev.file_ref:
            refs.append(cand_ev.file_ref)
    for ev in events:
        if ev.file_ref and ev.file_ref not in refs:
            refs.append(ev.file_ref)

    resolved_ctx = None
    target_ref = ""
    for ref in refs:
        ctx = resolve_code_context(ref, project_root=project_root)
        if ctx is not None:
            resolved_ctx = ctx
            target_ref = ref
            break

    exc_type = ""
    if top_cand:
        for ev in events:
            if ev.id == top_cand.event_id and ev.exception_type:
                exc_type = ev.exception_type
                break
    if not exc_type:
        for ev in events:
            if ev.exception_type:
                exc_type = ev.exception_type
                break
    if not exc_type:
        exc_type = inc.title
    return inc, resolved_ctx, target_ref, exc_type, project_root


@router.get("/{incident_id}/diff", response_model=UnifiedDiffOut)
def get_incident_unified_diff(incident_id: int, db: Session = Depends(get_db)) -> UnifiedDiffOut:
    """Return a Git-style unified diff preview for the failing source line."""
    _, resolved_ctx, _, exc_type, project_root = _resolve_incident_patch_target(db, incident_id)
    diff = build_unified_diff(resolved_ctx, exc_type, project_root=project_root)
    if diff is None:
        return UnifiedDiffOut(
            file_path="",
            target_line=0,
            diff_text="",
            can_apply=False,
            summary="No local source file resolved for unified diff.",
        )
    return UnifiedDiffOut(
        file_path=diff.file_path,
        target_line=diff.target_line,
        diff_text=diff.diff_text,
        can_apply=diff.can_apply,
        summary=diff.summary,
    )


@router.post("/{incident_id}/apply-fix", response_model=ApplyFixOut)
def apply_incident_unified_fix(incident_id: int, db: Session = Depends(get_db)) -> ApplyFixOut:
    """Safely apply the generated unified fix locally after creating a .tracewise.bak backup."""
    _, resolved_ctx, target_ref, exc_type, project_root = _resolve_incident_patch_target(db, incident_id)
    if not target_ref or resolved_ctx is None:
        raise HTTPException(status_code=400, detail="No local source file referenced by this incident")
    res = apply_unified_fix(target_ref, exc_type, project_root=project_root)
    return ApplyFixOut(
        applied=res.applied,
        file_path=res.file_path,
        backup_path=res.backup_path,
        diff_text=res.diff_text,
        message=res.message,
    )
