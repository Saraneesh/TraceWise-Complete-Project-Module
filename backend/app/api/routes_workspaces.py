"""Workspace, service dependencies, API token management, and log retention endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ApiToken, LogEvent, Service, Upload, Workspace
from ..schemas import (
    ApiTokenIn,
    ApiTokenOut,
    RetentionPurgeOut,
    ServiceDependencyIn,
    WorkspaceOut,
)
from ..security import generate_api_token
from .routes_uploads import _ensure_default_workspace

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("/{workspace_id}", response_model=WorkspaceOut)
def get_workspace(workspace_id: int, db: Session = Depends(get_db)) -> WorkspaceOut:
    ws = _ensure_default_workspace(db, workspace_id)
    services = db.query(Service).filter(Service.workspace_id == workspace_id).all()
    return WorkspaceOut(
        id=ws.id,
        name=ws.name,
        description=ws.description,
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
