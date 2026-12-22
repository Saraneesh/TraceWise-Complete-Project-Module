"""Incident endpoints: list, details, timeline, root-causes, and feedback."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..analysis.code_context import resolve_code_context
from ..database import get_db
from ..models import (
    AnalysisReport,
    Feedback,
    Incident,
    IncidentEvent,
    LogEvent,
    RootCauseCandidate,
)
from ..schemas import (
    AnalysisReportOut,
    CodeContextItemOut,
    CodeLineOut,
    FeedbackIn,
    FeedbackOut,
    IncidentDetailOut,
    IncidentSummaryOut,
    LogEventOut,
    RootCauseCandidateOut,
    RootCauseResponseOut,
)

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get("", response_model=list[IncidentSummaryOut])
def list_incidents(
    workspace_id: int = Query(1),
    severity: str | None = Query(None),
    service: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[IncidentSummaryOut]:
    query = db.query(Incident).filter(Incident.workspace_id == workspace_id)
    if severity:
        query = query.filter(Incident.severity == severity.upper())
    if service:
        query = query.filter(Incident.primary_service == service)
    return query.order_by(Incident.id.desc()).all()


@router.get("/{incident_id}", response_model=IncidentDetailOut)
def get_incident_details(incident_id: int, db: Session = Depends(get_db)) -> IncidentDetailOut:
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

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


@router.get("/{incident_id}/code-context", response_model=list[CodeContextItemOut])
def get_incident_code_context(
    incident_id: int,
    db: Session = Depends(get_db),
) -> list[CodeContextItemOut]:
    """Resolve source-code snippets and recent git commits for referenced file:line pairs."""
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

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
        ctx = resolve_code_context(ev.file_ref)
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
