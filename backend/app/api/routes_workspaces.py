"""Workspace, service dependencies, API tokens, webhooks, alerts, calibration, and retention endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..analysis.calibration import calibrate_workspace_weights
from ..analysis.scoring import DEFAULT_WEIGHTS
from ..database import get_db
from ..models import (
    AlertDelivery,
    ApiToken,
    LogEvent,
    Service,
    Upload,
    User,
    WebhookConfig,
    Workspace,
)
from ..schemas import (
    AlertDeliveryOut,
    ApiTokenIn,
    ApiTokenOut,
    CalibrationOut,
    RetentionPurgeOut,
    ServiceDependencyIn,
    WebhookConfigIn,
    WebhookConfigOut,
    WorkspaceCreateIn,
    WorkspaceOut,
    WorkspaceSummaryOut,
)
from ..security import generate_api_token, get_current_user_optional
from .routes_uploads import _ensure_default_workspace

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
