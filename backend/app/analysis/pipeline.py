"""End-to-end analysis pipeline connecting Stages A, B, C, and D."""

from __future__ import annotations

from collections import Counter
from sqlalchemy.orm import Session

from ..database import get_db
from ..events_bus import incident_bus
from ..models import (
    AnalysisReport,
    Incident,
    IncidentEvent,
    LogEvent,
    RootCauseCandidate,
    Service,
    Workspace,
)
from .alerts import dispatch_incident_alerts
from .anomaly import detect_anomalies
from .correlation import build_dependency_map
from .explainer import generate_explanation
from .grouping import group_events_into_incidents
from .scoring import score_candidates


def run_analysis_pipeline(
    db: Session,
    workspace_id: int,
    new_events: list[LogEvent],
) -> list[Incident]:
    """Group newly ingested events into incidents, score root causes, and persist results."""
    if not new_events:
        return []

    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    custom_weights = ws.scoring_weights if (ws and ws.scoring_weights) else None
    services = db.query(Service).filter(Service.workspace_id == workspace_id).all()
    deps_map = build_dependency_map([(s.service_name, s.depends_on or []) for s in services])

    # Historical recurrence counts
    hist_rows = (
        db.query(LogEvent.service_name, LogEvent.normalized_message)
        .filter(LogEvent.workspace_id == workspace_id, LogEvent.severity.in_(["ERROR", "CRITICAL"]))
        .all()
    )
    hist_counts = Counter((r[0], r[1]) for r in hist_rows)

    anomaly_result = detect_anomalies(new_events)
    groups = group_events_into_incidents(new_events)

    created_incidents: list[Incident] = []
    for group in groups:
        errs = [e for e in group.events if e.severity in ("ERROR", "CRITICAL")]
        if not errs:
            continue

        scored, limitations = score_candidates(
            group.events,
            deps_map=deps_map,
            anomalous_services=anomaly_result.anomalous_services,
            historical_sig_counts=hist_counts,
            weights=custom_weights,
        )
        top_candidate = scored[0] if scored else None
        timestamps = [e.timestamp for e in group.events if e.timestamp is not None]
        first_seen = min(timestamps) if timestamps else None
        last_seen = max(timestamps) if timestamps else None

        primary_svc = top_candidate.event.service_name if top_candidate else errs[0].service_name
        title_cause = (
            top_candidate.event.exception_type
            or top_candidate.event.message[:80]
            if top_candidate
            else errs[0].message[:80]
        )
        title = f"{primary_svc}: {title_cause}"

        incident = Incident(
            workspace_id=workspace_id,
            title=title,
            status="analysed",
            severity="CRITICAL" if any(e.severity == "CRITICAL" for e in errs) else "ERROR",
            primary_service=primary_svc,
            first_seen=first_seen,
            last_seen=last_seen,
            event_count=len(group.events),
            has_anomaly=any(e.service_name in anomaly_result.anomalous_services for e in errs),
            limitations=limitations,
        )
        db.add(incident)
        db.flush()

        for ev in group.events:
            rel = "root_cause_candidate" if (top_candidate and ev.id == top_candidate.event.id) else "related"
            db.add(IncidentEvent(incident_id=incident.id, event_id=ev.id, relationship_type=rel))

        for cand in scored:
            db.add(
                RootCauseCandidate(
                    incident_id=incident.id,
                    event_id=cand.event.id,
                    service_name=cand.event.service_name,
                    candidate_cause=cand.event.exception_type or cand.event.message[:120],
                    score=cand.score,
                    evidence_json=cand.evidence,
                    rank=cand.rank,
                )
            )

        explanation = generate_explanation(scored, group.events, limitations)
        db.add(
            AnalysisReport(
                incident_id=incident.id,
                summary=explanation.summary,
                recommendations_json=explanation.recommendations,
                cited_event_ids=explanation.cited_event_ids,
                mode=explanation.mode,
            )
        )
        created_incidents.append(incident)
        dispatch_incident_alerts(db, workspace_id, incident)

    db.commit()
    for inc in created_incidents:
        db.refresh(inc)
        incident_bus.publish(
            workspace_id,
            "incident_created",
            {
                "id": inc.id,
                "title": inc.title,
                "severity": inc.severity,
                "primary_service": inc.primary_service,
                "event_count": inc.event_count,
                "has_anomaly": inc.has_anomaly,
            },
        )
    return created_incidents
