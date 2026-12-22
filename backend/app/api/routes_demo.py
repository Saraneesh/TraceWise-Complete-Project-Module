"""Demo cascade simulator & on-demand evaluation benchmark endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..analysis.pipeline import run_analysis_pipeline
from ..database import get_db
from ..models import LogEvent, Service
from ..parser.normalizer import normalize_message
from .routes_uploads import _ensure_default_workspace

router = APIRouter(tags=["demo-and-evaluation"])


@router.post("/demo/simulate", status_code=201)
def simulate_live_cascade(workspace_id: int = 1, db: Session = Depends(get_db)) -> dict:
    """Generate a realistic 3-service failure cascade (payment -> order -> api-gateway)."""
    _ensure_default_workspace(db, workspace_id)
    service_cache = {
        s.service_name: s.id
        for s in db.query(Service).filter(Service.workspace_id == workspace_id).all()
    }
    trace_id = f"trace-sim-{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc)

    raw_items = [
        (0, "api-gateway", "INFO", f"Incoming POST /api/orders trace_id={trace_id}", None, None),
        (1, "order-service", "INFO", f"Initiating checkout for order 9012 trace_id={trace_id}", None, None),
        (
            2,
            "payment-service",
            "ERROR",
            f"TimeoutError: Payment gateway request timed out after 3000ms trace_id={trace_id}",
            "TimeoutError",
            None,
        ),
        (
            3,
            "order-service",
            "ERROR",
            f"NullPointerException in OrderService.java:25 trace_id={trace_id}",
            "NullPointerException",
            "OrderService.java:25",
        ),
        (
            4,
            "api-gateway",
            "ERROR",
            f"Upstream 502 Bad Gateway from order-service trace_id={trace_id}",
            "GatewayError",
            None,
        ),
    ]

    created: list[LogEvent] = []
    for idx, (offset, svc, sev, msg, exc, fref) in enumerate(raw_items, start=1):
        ts = now + timedelta(seconds=offset)
        row = LogEvent(
            workspace_id=workspace_id,
            service_id=service_cache.get(svc),
            service_name=svc,
            timestamp=ts,
            severity=sev,
            message=msg,
            normalized_message=normalize_message(msg),
            exception_type=exc,
            file_ref=fref,
            trace_id=trace_id,
            raw_line=f"{ts.strftime('%Y-%m-%d %H:%M:%S')} {sev} {svc} {msg}",
            line_number=idx,
        )
        db.add(row)
        created.append(row)

    db.flush()
    incidents = run_analysis_pipeline(db, workspace_id, created)
    return {
        "trace_id": trace_id,
        "events_created": len(created),
        "incident_ids": [i.id for i in incidents],
    }


@router.get("/evaluation/run")
def run_evaluation_benchmark() -> dict:
    """Execute the 25-scenario controlled evaluation suite and return metrics."""
    from eval.run_eval import run_evaluation

    return run_evaluation()
