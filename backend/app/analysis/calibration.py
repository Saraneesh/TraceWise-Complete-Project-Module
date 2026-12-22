"""Feedback-driven weight calibration for Stage C candidate scoring."""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Feedback, Incident, RootCauseCandidate, Workspace
from .scoring import DEFAULT_WEIGHTS


def calibrate_workspace_weights(db: Session, workspace_id: int) -> tuple[int, dict[str, float]]:
    """Tune candidate scoring weights using confirmed developer feedback in a workspace."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        return 0, dict(DEFAULT_WEIGHTS)

    rows = (
        db.query(Feedback, RootCauseCandidate)
        .join(RootCauseCandidate, Feedback.candidate_id == RootCauseCandidate.id)
        .join(Incident, Feedback.incident_id == Incident.id)
        .filter(Incident.workspace_id == workspace_id)
        .all()
    )
    if not rows:
        ws.scoring_weights = dict(DEFAULT_WEIGHTS)
        db.commit()
        return 0, dict(DEFAULT_WEIGHTS)

    weights = dict(DEFAULT_WEIGHTS)
    for fb, cand in rows:
        ev_text = " ".join(cand.evidence_json or []).lower()
        delta = 0.03 if fb.confirmed_cause else -0.02
        if "trace_id" in ev_text:
            weights["trace_linkage"] = max(0.05, weights["trace_linkage"] + delta)
        if "earliest" in ev_text or "only failure" in ev_text:
            weights["temporal_order"] = max(0.05, weights["temporal_order"] + delta)
        if "upstream dependency" in ev_text:
            weights["dependency_direction"] = max(0.05, weights["dependency_direction"] + delta)
        if "anomalous" in ev_text:
            weights["anomaly_strength"] = max(0.05, weights["anomaly_strength"] + delta)
        if "recurred" in ev_text:
            weights["recurrence"] = max(0.05, weights["recurrence"] + delta)

    total = sum(weights.values())
    normalized = {k: round(v / total, 4) for k, v in weights.items()}
    ws.scoring_weights = normalized
    db.commit()
    return len(rows), normalized
