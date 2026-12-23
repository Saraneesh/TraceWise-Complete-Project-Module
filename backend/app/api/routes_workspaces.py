"""Workspace, service dependencies, API tokens, webhooks, alerts, calibration, and retention endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..analysis.calibration import calibrate_workspace_weights
from ..analysis.scoring import DEFAULT_WEIGHTS
from ..config import settings
from ..database import get_db
from ..events_bus import incident_bus
from ..models import (
    AlertDelivery,
    ApiToken,
    Incident,
    LogEvent,
    RootCauseCandidate,
    Service,
    Upload,
    User,
    WatchedProject,
    WebhookConfig,
    Workspace,
)
from ..schemas import (
    AiConfigIn,
    AiConfigOut,
    AlertDeliveryOut,
    ApiTokenIn,
    ApiTokenOut,
    CalibrationOut,
    IncidentSummaryOut,
    LogEventOut,
    RetentionPurgeOut,
    RunTargetIn,
    RunTargetOut,
    RunnableTargetOut,
    ServiceDependencyIn,
    ServiceStatOut,
    TimelineBucketOut,
    WatchedProjectIn,
    WatchedProjectOut,
    WebhookConfigIn,
    WebhookConfigOut,
    WorkspaceAnalyticsOut,
    WorkspaceCreateIn,
    WorkspaceOut,
    WorkspaceSummaryOut,
)
from ..project_runner import discover_runnable_targets, run_safe_project_command
from ..security import generate_api_token, get_current_user_optional
from ..watcher_manager import discover_log_files, scan_watched_project
from .routes_uploads import _ensure_default_workspace, _ingest_log_text

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=list[WorkspaceSummaryOut])
def list_workspaces(db: Session = Depends(get_db)) -> list[WorkspaceSummaryOut]:
    _ensure_default_workspace(db, 1)
    return db.query(Workspace).order_by(Workspace.id.asc()).all()


@router.post("", response_model=WorkspaceSummaryOut, status_code=201)
def create_workspace(
    payload: WorkspaceCreateIn,
    user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> WorkspaceSummaryOut:
    _ensure_default_workspace(db, 1)
    owner = user or db.query(User).first()
    ws = Workspace(
        owner_id=owner.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        scoring_weights=dict(DEFAULT_WEIGHTS),
    )
    db.add(ws)
    db.commit()
    db.refresh(ws)
    return ws


@router.get("/{workspace_id}", response_model=WorkspaceOut)
def get_workspace(workspace_id: int, db: Session = Depends(get_db)) -> WorkspaceOut:
    ws = _ensure_default_workspace(db, workspace_id)
    services = db.query(Service).filter(Service.workspace_id == workspace_id).all()
    return WorkspaceOut(
        id=ws.id,
        name=ws.name,
        description=ws.description,
        scoring_weights=ws.scoring_weights or dict(DEFAULT_WEIGHTS),
        services=[
            ServiceDependencyIn(service_name=s.service_name, depends_on=s.depends_on or [])
            for s in services
        ],
    )


@router.put("/{workspace_id}/services", response_model=WorkspaceOut)
def update_service_dependencies(
    workspace_id: int,
    services_in: list[ServiceDependencyIn],
    db: Session = Depends(get_db),
) -> WorkspaceOut:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    db.query(Service).filter(Service.workspace_id == workspace_id).delete()
    for svc in services_in:
        db.add(Service(workspace_id=workspace_id, service_name=svc.service_name, depends_on=svc.depends_on))
    db.commit()

    return get_workspace(workspace_id, db)


@router.get("/{workspace_id}/tokens", response_model=list[ApiTokenOut])
def list_api_tokens(workspace_id: int, db: Session = Depends(get_db)) -> list[ApiTokenOut]:
    _ensure_default_workspace(db, workspace_id)
    return (
        db.query(ApiToken)
        .filter(ApiToken.workspace_id == workspace_id)
        .order_by(ApiToken.id.desc())
        .all()
    )


@router.post("/{workspace_id}/tokens", response_model=ApiTokenOut, status_code=201)
def create_api_token(
    workspace_id: int,
    payload: ApiTokenIn,
    db: Session = Depends(get_db),
) -> ApiTokenOut:
    _ensure_default_workspace(db, workspace_id)
    raw_token, prefix, token_hash = generate_api_token()
    row = ApiToken(
        workspace_id=workspace_id,
        name=payload.name,
        token_prefix=prefix,
        token_hash=token_hash,
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    out = ApiTokenOut.model_validate(row)
    out.raw_token = raw_token
    return out


@router.delete("/{workspace_id}/tokens/{token_id}", status_code=204)
def revoke_api_token(workspace_id: int, token_id: int, db: Session = Depends(get_db)) -> None:
    row = (
        db.query(ApiToken)
        .filter(ApiToken.id == token_id, ApiToken.workspace_id == workspace_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="API token not found")
    row.is_active = False
    db.commit()


@router.get("/{workspace_id}/webhooks", response_model=list[WebhookConfigOut])
def list_webhooks(workspace_id: int, db: Session = Depends(get_db)) -> list[WebhookConfigOut]:
    _ensure_default_workspace(db, workspace_id)
    return (
        db.query(WebhookConfig)
        .filter(WebhookConfig.workspace_id == workspace_id)
        .order_by(WebhookConfig.id.desc())
        .all()
    )


@router.post("/{workspace_id}/webhooks", response_model=WebhookConfigOut, status_code=201)
def create_webhook(
    workspace_id: int,
    payload: WebhookConfigIn,
    db: Session = Depends(get_db),
) -> WebhookConfigOut:
    _ensure_default_workspace(db, workspace_id)
    row = WebhookConfig(
        workspace_id=workspace_id,
        name=payload.name.strip(),
        target_url=payload.target_url.strip(),
        min_severity=payload.min_severity,
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{workspace_id}/webhooks/{webhook_id}", status_code=204)
def delete_webhook(workspace_id: int, webhook_id: int, db: Session = Depends(get_db)) -> None:
    row = (
        db.query(WebhookConfig)
        .filter(WebhookConfig.id == webhook_id, WebhookConfig.workspace_id == workspace_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Webhook not found")
    row.is_active = False
    db.commit()


@router.get("/{workspace_id}/alerts", response_model=list[AlertDeliveryOut])
def list_alerts(workspace_id: int, db: Session = Depends(get_db)) -> list[AlertDeliveryOut]:
    _ensure_default_workspace(db, workspace_id)
    return (
        db.query(AlertDelivery)
        .filter(AlertDelivery.workspace_id == workspace_id)
        .order_by(AlertDelivery.id.desc())
        .limit(50)
        .all()
    )


@router.post("/{workspace_id}/calibrate", response_model=CalibrationOut)
def calibrate_weights(workspace_id: int, db: Session = Depends(get_db)) -> CalibrationOut:
    _ensure_default_workspace(db, workspace_id)
    count, weights = calibrate_workspace_weights(db, workspace_id)
    return CalibrationOut(feedback_samples=count, weights=weights)


@router.get("/{workspace_id}/stream")
async def stream_workspace_events(workspace_id: int) -> StreamingResponse:
    """Real-time Server-Sent Events stream for new incidents in a workspace."""
    return StreamingResponse(
        incident_bus.subscribe(workspace_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{workspace_id}/analytics", response_model=WorkspaceAnalyticsOut)
def get_workspace_analytics(workspace_id: int, db: Session = Depends(get_db)) -> WorkspaceAnalyticsOut:
    """Return observability summary KPIs and top failing services for a workspace."""
    _ensure_default_workspace(db, workspace_id)
    incidents = db.query(Incident).filter(Incident.workspace_id == workspace_id).all()
    events = db.query(LogEvent).filter(LogEvent.workspace_id == workspace_id).all()
    top_scores = [
        r[0]
        for r in db.query(RootCauseCandidate.score)
        .join(Incident, RootCauseCandidate.incident_id == Incident.id)
        .filter(Incident.workspace_id == workspace_id, RootCauseCandidate.rank == 1)
        .all()
    ]

    by_sev: dict[str, int] = {}
    by_status: dict[str, int] = {}
    svc_incidents: dict[str, int] = {}
    for inc in incidents:
        by_sev[inc.severity] = by_sev.get(inc.severity, 0) + 1
        by_status[inc.status] = by_status.get(inc.status, 0) + 1
        svc_incidents[inc.primary_service] = svc_incidents.get(inc.primary_service, 0) + 1

    svc_errors: dict[str, int] = {}
    minute_buckets: dict[str, list[int]] = {}
    for ev in events:
        if ev.severity in ("ERROR", "CRITICAL"):
            svc_errors[ev.service_name] = svc_errors.get(ev.service_name, 0) + 1
        if ev.timestamp:
            bkey = ev.timestamp.strftime("%H:%M")
            counts = minute_buckets.setdefault(bkey, [0, 0])
            counts[0] += 1
            if ev.severity in ("ERROR", "CRITICAL"):
                counts[1] += 1

    all_svcs = sorted(set(svc_incidents) | set(svc_errors))
    top_svcs = [
        ServiceStatOut(
            service=s,
            incidents=svc_incidents.get(s, 0),
            error_events=svc_errors.get(s, 0),
        )
        for s in all_svcs
    ]
    top_svcs.sort(key=lambda item: (-item.incidents, -item.error_events))

    timeline_buckets = [
        TimelineBucketOut(bucket=k, total=v[0], errors=v[1])
        for k, v in sorted(minute_buckets.items())
    ][-12:]

    return WorkspaceAnalyticsOut(
        total_incidents=len(incidents),
        total_events=len(events),
        resolved_incidents=sum(1 for i in incidents if i.status == "resolved"),
        anomaly_incidents=sum(1 for i in incidents if i.has_anomaly),
        avg_top_score=round(sum(top_scores) / len(top_scores), 3) if top_scores else 0.0,
        by_severity=by_sev,
        by_status=by_status,
        top_failing_services=top_svcs[:8],
        error_timeline=timeline_buckets,
    )


@router.post("/{workspace_id}/retention/purge", response_model=RetentionPurgeOut)
def purge_old_logs(
    workspace_id: int,
    days: int = Query(default=30, ge=0, le=3650),
    db: Session = Depends(get_db),
) -> RetentionPurgeOut:
    """Delete raw log events and uploads older than `days` for privacy compliance."""
    _ensure_default_workspace(db, workspace_id)
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    deleted_events = (
        db.query(LogEvent)
        .filter(
            LogEvent.workspace_id == workspace_id,
            LogEvent.timestamp.isnot(None),
            LogEvent.timestamp < cutoff,
        )
        .delete(synchronize_session=False)
    )
    deleted_uploads = (
        db.query(Upload)
        .filter(Upload.workspace_id == workspace_id, Upload.uploaded_at < cutoff)
        .delete(synchronize_session=False)
    )
    db.commit()
    return RetentionPurgeOut(
        deleted_events=deleted_events,
        deleted_uploads=deleted_uploads,
        retention_days=days,
    )


@router.get("/{workspace_id}/events", response_model=list[LogEventOut])
def list_workspace_events(
    workspace_id: int,
    severity: str | None = Query(None),
    service: str | None = Query(None),
    search: str | None = Query(None),
    malformed_only: bool = Query(False),
    redacted_only: bool = Query(False),
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[LogEventOut]:
    """Search and inspect all parsed/malformed/redacted log events in a workspace."""
    _ensure_default_workspace(db, workspace_id)
    query = db.query(LogEvent).filter(LogEvent.workspace_id == workspace_id)
    if severity:
        query = query.filter(LogEvent.severity == severity.upper())
    if service:
        query = query.filter(LogEvent.service_name == service)
    if search:
        query = query.filter(LogEvent.raw_line.ilike(f"%{search.strip()}%"))
    if malformed_only:
        query = query.filter(LogEvent.is_malformed.is_(True))
    if redacted_only:
        query = query.filter(LogEvent.was_redacted.is_(True))
    rows = query.order_by(LogEvent.id.desc()).limit(limit).all()
    return [LogEventOut.model_validate(r) for r in rows]


@router.get("/{workspace_id}/export.json")
def export_workspace_json(workspace_id: int, db: Session = Depends(get_db)) -> dict:
    """Export workspace topology, analytics KPIs, and incidents as structured JSON."""
    ws = get_workspace(workspace_id, db)
    analytics = get_workspace_analytics(workspace_id, db)
    incidents = (
        db.query(Incident)
        .filter(Incident.workspace_id == workspace_id)
        .order_by(Incident.id.desc())
        .all()
    )
    return {
        "workspace": ws.model_dump(),
        "analytics": analytics.model_dump(),
        "incidents": [IncidentSummaryOut.model_validate(i).model_dump() for i in incidents],
    }


def _to_watch_out(workspace_id: int, watch: WatchedProject | None) -> WatchedProjectOut:
    if not watch:
        return WatchedProjectOut(
            workspace_id=workspace_id,
            project_path="",
            log_file_path="",
            is_active=False,
            discovered_logs=[],
        )
    return WatchedProjectOut(
        workspace_id=workspace_id,
        project_path=watch.project_path,
        log_file_path=watch.log_file_path,
        is_active=watch.is_active,
        discovered_logs=discover_log_files(watch.project_path),
        events_ingested=watch.events_ingested or 0,
        last_scan_at=watch.last_scan_at,
        last_error=watch.last_error or "",
    )


@router.get("/{workspace_id}/watcher", response_model=WatchedProjectOut)
def get_project_watcher(workspace_id: int, db: Session = Depends(get_db)) -> WatchedProjectOut:
    _ensure_default_workspace(db, workspace_id)
    watch = db.query(WatchedProject).filter(WatchedProject.workspace_id == workspace_id).first()
    return _to_watch_out(workspace_id, watch)


@router.post("/{workspace_id}/watcher", response_model=WatchedProjectOut)
def configure_project_watcher(
    workspace_id: int,
    payload: WatchedProjectIn,
    db: Session = Depends(get_db),
) -> WatchedProjectOut:
    """Connect a local project folder and/or log file for live automatic bug detection."""
    _ensure_default_workspace(db, workspace_id)
    watch = db.query(WatchedProject).filter(WatchedProject.workspace_id == workspace_id).first()
    if not watch:
        watch = WatchedProject(workspace_id=workspace_id)
        db.add(watch)

    watch.project_path = payload.project_path.strip()
    watch.log_file_path = payload.log_file_path.strip()
    watch.is_active = payload.is_active
    watch.last_error = ""
    db.commit()
    db.refresh(watch)

    if watch.is_active and (watch.project_path or watch.log_file_path):
        scan_watched_project(db, watch)
        db.refresh(watch)
    return _to_watch_out(workspace_id, watch)


@router.post("/{workspace_id}/watcher/scan")
def scan_project_watcher_now(workspace_id: int, db: Session = Depends(get_db)) -> dict:
    """Immediately scan configured project logs for new errors."""
    _ensure_default_workspace(db, workspace_id)
    watch = db.query(WatchedProject).filter(WatchedProject.workspace_id == workspace_id).first()
    if not watch:
        raise HTTPException(status_code=404, detail="No project watcher configured")
    new_events, incidents_created = scan_watched_project(db, watch)
    return {
        "new_events": new_events,
        "incidents_created": incidents_created,
        "last_error": watch.last_error,
    }


@router.delete("/{workspace_id}/watcher")
def stop_project_watcher(workspace_id: int, db: Session = Depends(get_db)) -> dict:
    watch = db.query(WatchedProject).filter(WatchedProject.workspace_id == workspace_id).first()
    if watch:
        watch.is_active = False
        db.commit()
    return {"status": "paused"}


@router.get("/{workspace_id}/ai-config", response_model=AiConfigOut)
def get_ai_config(workspace_id: int) -> AiConfigOut:
    return AiConfigOut(
        configured=bool(settings.openai_api_key),
        base_url=settings.openai_base_url,
        model=settings.openai_model,
    )


@router.post("/{workspace_id}/ai-config", response_model=AiConfigOut)
def update_ai_config(workspace_id: int, payload: AiConfigIn) -> AiConfigOut:
    """Configure runtime AI LLM endpoint (Gemini, OpenAI, or local Ollama) for this session."""
    if payload.api_key.strip():
        settings.openai_api_key = payload.api_key.strip()
    elif payload.api_key == "":
        settings.openai_api_key = None
    settings.openai_base_url = payload.base_url.strip() or settings.openai_base_url
    settings.openai_model = payload.model.strip() or settings.openai_model
    return get_ai_config(workspace_id)


@router.get("/{workspace_id}/runner/targets", response_model=list[RunnableTargetOut])
def list_runnable_targets(workspace_id: int, db: Session = Depends(get_db)) -> list[RunnableTargetOut]:
    """Discover safe runnable entrypoints (Python, Java, Node, pytest) in the connected project."""
    watch = db.query(WatchedProject).filter(WatchedProject.workspace_id == workspace_id).first()
    if not watch or not watch.project_path:
        return []
    return [
        RunnableTargetOut(
            label=t.label,
            kind=t.kind,
            command=t.command,
            rel_path=t.rel_path,
        )
        for t in discover_runnable_targets(watch.project_path)
    ]


@router.post("/{workspace_id}/runner/execute", response_model=RunTargetOut)
def execute_runnable_target(
    workspace_id: int,
    payload: RunTargetIn,
    db: Session = Depends(get_db),
) -> RunTargetOut:
    """Run an allowlisted project command in a bounded subprocess and auto-ingest any errors."""
    _ensure_default_workspace(db, workspace_id)
    watch = db.query(WatchedProject).filter(WatchedProject.workspace_id == workspace_id).first()
    if not watch or not watch.project_path:
        raise HTTPException(status_code=400, detail="Connect a local project folder first")

    try:
        result = run_safe_project_command(watch.project_path, payload.command)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    before_max_id = (
        db.query(Incident.id)
        .filter(Incident.workspace_id == workspace_id)
        .order_by(Incident.id.desc())
        .first()
    )
    prev_max = before_max_id[0] if before_max_id else 0

    incidents_created = 0
    new_incident_ids: list[int] = []
    if result.combined_log.strip():
        ingest_res = _ingest_log_text(
            db=db,
            workspace_id=workspace_id,
            filename=f"runner_{result.command.split()[0]}.log",
            storage_path=watch.project_path,
            text=result.combined_log,
        )
        incidents_created = ingest_res.incidents_created
        if incidents_created > 0:
            rows = (
                db.query(Incident.id)
                .filter(Incident.workspace_id == workspace_id, Incident.id > prev_max)
                .order_by(Incident.id.asc())
                .all()
            )
            new_incident_ids = [r[0] for r in rows]

    preview = result.combined_log.strip()
    if len(preview) > 1200:
        preview = preview[-1200:]

    return RunTargetOut(
        command=result.command,
        exit_code=result.exit_code,
        timed_out=result.timed_out,
        output_preview=preview,
        incidents_created=incidents_created,
        incident_ids=new_incident_ids,
    )
