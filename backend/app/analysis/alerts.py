"""Incident alert dispatcher for Slack/webhook integrations."""

from __future__ import annotations

import httpx
from sqlalchemy.orm import Session

from ..models import AlertDelivery, Incident, WebhookConfig

_SEVERITY_RANK = {"INFO": 1, "WARN": 2, "ERROR": 3, "CRITICAL": 4}


def dispatch_incident_alerts(db: Session, workspace_id: int, incident: Incident) -> list[AlertDelivery]:
    """Record and optionally send webhook notifications for qualifying incidents."""
    hooks = (
        db.query(WebhookConfig)
        .filter(WebhookConfig.workspace_id == workspace_id, WebhookConfig.is_active.is_(True))
        .all()
    )
    deliveries: list[AlertDelivery] = []
    inc_rank = _SEVERITY_RANK.get(incident.severity.upper(), 3)

    for hook in hooks:
        min_rank = _SEVERITY_RANK.get(hook.min_severity.upper(), 3)
        if inc_rank < min_rank and not incident.has_anomaly:
            continue

        payload = {
            "text": f"[TraceWise] {incident.severity} Incident #{incident.id}: {incident.title}",
            "incident_id": incident.id,
            "workspace_id": workspace_id,
            "primary_service": incident.primary_service,
            "severity": incident.severity,
            "event_count": incident.event_count,
            "has_anomaly": incident.has_anomaly,
        }

        status = "recorded"
        if hook.target_url.startswith(("http://", "https://")) and not hook.target_url.startswith("http://mock"):
            try:
                resp = httpx.post(hook.target_url, json=payload, timeout=1.5)
                status = f"delivered_{resp.status_code}"
            except Exception:
                status = "delivery_failed"

        row = AlertDelivery(
            workspace_id=workspace_id,
            incident_id=incident.id,
            webhook_name=hook.name,
            status=status,
            payload_json=payload,
        )
        db.add(row)
        deliveries.append(row)

    return deliveries
