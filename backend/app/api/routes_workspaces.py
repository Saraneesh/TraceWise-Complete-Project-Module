"""Workspace & service dependency configuration endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Service, Workspace
from ..schemas import ServiceDependencyIn, WorkspaceOut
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
