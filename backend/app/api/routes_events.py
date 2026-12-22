"""Structured event ingestion endpoint: POST /api/v1/events (for V2 agent & V3 SDKs)."""

from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session

from ..analysis.pipeline import run_analysis_pipeline
from ..database import get_db
from ..models import LogEvent, Service
from ..parser.normalizer import normalize_message
from ..parser.redactor import redact_secrets
from ..schemas import StructuredEventIn
from ..security import rate_limit_ingestion, verify_workspace_token
from .routes_uploads import _ensure_default_workspace

router = APIRouter(prefix="/events", tags=["events"])


@router.post("", status_code=201)
def ingest_structured_events(
    request: Request,
    payload: StructuredEventIn | list[StructuredEventIn],
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """Ingest one or more structured events directly from an application SDK or log agent."""
    rate_limit_ingestion(request)
    items = payload if isinstance(payload, list) else [payload]
    if not items:
        return {"ingested": 0, "incidents_created": 0, "incident_ids": []}

    ws_id = items[0].workspace_id
    _ensure_default_workspace(db, ws_id)
    verify_workspace_token(ws_id, authorization, db)

    service_cache = {
        s.service_name: s.id
        for s in db.query(Service).filter(Service.workspace_id == ws_id).all()
    }

    created: list[LogEvent] = []
    for idx, item in enumerate(items, start=1):
        redacted_msg, was_redacted = redact_secrets(item.message)
        ts = item.timestamp or datetime.now(timezone.utc)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        row = LogEvent(
            workspace_id=item.workspace_id,
            service_id=service_cache.get(item.service),
            service_name=item.service,
            timestamp=ts.astimezone(timezone.utc),
            severity=item.severity.upper(),
            message=redacted_msg,
            normalized_message=normalize_message(redacted_msg),
            exception_type=item.exception_type,
            file_ref=item.file_ref,
            trace_id=item.trace_id,
            raw_line=f"{ts.isoformat()} {item.severity.upper()} {item.service} {redacted_msg}",
            line_number=idx,
            was_redacted=was_redacted,
            is_malformed=False,
        )
        db.add(row)
        created.append(row)

    db.flush()
    incidents = run_analysis_pipeline(db, ws_id, created)
    return {
        "ingested": len(created),
        "incidents_created": len(incidents),
        "incident_ids": [inc.id for inc in incidents],
    }
