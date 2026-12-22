"""OpenTelemetry (OTLP JSON & W3C traceparent) ingestion endpoint."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy.orm import Session

from ..analysis.pipeline import run_analysis_pipeline
from ..database import get_db
from ..models import LogEvent, Service
from ..parser.normalizer import normalize_message
from ..parser.redactor import redact_secrets
from ..security import rate_limit_ingestion, verify_workspace_token
from .routes_uploads import _ensure_default_workspace

router = APIRouter(prefix="/otel", tags=["opentelemetry"])


def _extract_attr(attrs: list[dict[str, Any]], key: str, default: str = "") -> str:
    for attr in attrs:
        if attr.get("key") == key:
            val = attr.get("value", {})
            if isinstance(val, dict):
                return str(val.get("stringValue") or val.get("intValue") or default)
            return str(val)
    return default


def _parse_nano_ts(raw_nano: Any) -> datetime:
    try:
        ns = int(raw_nano)
        return datetime.fromtimestamp(ns / 1_000_000_000, tz=timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def _extract_traceparent(header_val: str | None) -> str | None:
    if not header_val:
        return None
    parts = header_val.strip().split("-")
    if len(parts) == 4 and len(parts[1]) >= 16:
        return parts[1]
    return None


@router.post("/traces", status_code=201)
def ingest_otel_traces(
    request: Request,
    payload: dict[str, Any],
    workspace_id: int = Query(1),
    traceparent: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """Ingest OpenTelemetry OTLP JSON resourceSpans and correlate error spans."""
    rate_limit_ingestion(request)
    _ensure_default_workspace(db, workspace_id)
    verify_workspace_token(workspace_id, authorization, db)

    service_cache = {
        s.service_name: s.id
        for s in db.query(Service).filter(Service.workspace_id == workspace_id).all()
    }
    fallback_trace = _extract_traceparent(traceparent)

    created: list[LogEvent] = []
    line_idx = 0
    for res_span in payload.get("resourceSpans", []):
        res_attrs = res_span.get("resource", {}).get("attributes", [])
        svc_name = _extract_attr(res_attrs, "service.name", "otel-service")

        for scope_span in res_span.get("scopeSpans", []):
            for span in scope_span.get("spans", []):
                line_idx += 1
                status = span.get("status", {})
                status_code = status.get("code", 0)
                is_err = status_code == 2 or str(status_code).upper() == "STATUS_CODE_ERROR"
                severity = "ERROR" if is_err else "INFO"

                span_name = str(span.get("name", "span"))
                status_msg = str(status.get("message", "")).strip()
                span_attrs = span.get("attributes", [])
                exc_type = _extract_attr(span_attrs, "exception.type") or None
                exc_msg = _extract_attr(span_attrs, "exception.message")
                raw_msg = status_msg or exc_msg or f"Span '{span_name}' completed"
                if exc_type and exc_type not in raw_msg:
                    raw_msg = f"{exc_type}: {raw_msg}"

                redacted_msg, was_redacted = redact_secrets(raw_msg)
                ts = _parse_nano_ts(span.get("startTimeUnixNano"))
                trace_id = str(span.get("traceId") or fallback_trace or "") or None

                row = LogEvent(
                    workspace_id=workspace_id,
                    service_id=service_cache.get(svc_name),
                    service_name=svc_name,
                    timestamp=ts,
                    severity=severity,
                    message=redacted_msg,
                    normalized_message=normalize_message(redacted_msg),
                    exception_type=exc_type,
                    trace_id=trace_id,
                    raw_line=f"{ts.isoformat()} {severity} {svc_name} {redacted_msg} trace_id={trace_id or 'none'}",
                    line_number=line_idx,
                    was_redacted=was_redacted,
                )
                db.add(row)
                created.append(row)

    db.flush()
    incidents = run_analysis_pipeline(db, workspace_id, created)
    return {
        "spans_ingested": len(created),
        "incidents_created": len(incidents),
        "incident_ids": [i.id for i in incidents],
    }
