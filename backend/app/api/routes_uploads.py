"""Upload endpoints: POST /api/v1/uploads and GET /api/v1/uploads/{id}."""

from __future__ import annotations

import threading
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..analysis.pipeline import run_analysis_pipeline
from ..config import settings
from ..database import get_db
from ..models import LogEvent, Service, Upload, Workspace
from ..parser.log_parser import parse_log_lines
from ..schemas import RawLogUploadIn, UploadResponse
from ..security import rate_limit_ingestion, verify_workspace_token

router = APIRouter(prefix="/uploads", tags=["uploads"])

ALLOWED_EXTENSIONS = {".log", ".txt", ".json", ".out"}


_SEED_LOCK = threading.Lock()


def _ensure_default_workspace(db: Session, workspace_id: int) -> Workspace:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if ws:
        return ws
    if workspace_id == 1:
        from ..models import User

        with _SEED_LOCK:
            ws = db.query(Workspace).filter(Workspace.id == 1).first()
            if ws:
                return ws
            try:
                user = db.query(User).filter(User.email == "dev@tracewise.local").first()
                if not user:
                    user = db.query(User).first()
                if not user:
                    user = User(name="Default Developer", email="dev@tracewise.local", password_hash="local-dev")
                    db.add(user)
                    db.flush()
                ws = Workspace(
                    id=1,
                    owner_id=user.id,
                    name="Default Workspace",
                    description="Default local workspace",
                )
                db.add(ws)
                db.flush()
                # Seed default microservice dependencies for quick demo
                db.add(Service(workspace_id=1, service_name="api-gateway", depends_on=["order-service", "auth-service"]))
                db.add(Service(workspace_id=1, service_name="order-service", depends_on=["payment-service", "db-pool"]))
                db.add(Service(workspace_id=1, service_name="payment-service", depends_on=["db-pool"]))
                db.commit()
                db.refresh(ws)
                return ws
            except IntegrityError:
                db.rollback()
                ws = db.query(Workspace).filter(Workspace.id == 1).first()
                if ws:
                    return ws
                raise
    raise HTTPException(status_code=404, detail=f"Workspace {workspace_id} not found")


def _ingest_log_text(
    db: Session,
    workspace_id: int,
    filename: str,
    storage_path: str,
    text: str,
) -> UploadResponse:
    """Persist, parse, redact, and analyse raw log text."""
    upload = Upload(
        workspace_id=workspace_id,
        filename=filename,
        storage_path=storage_path,
        status="processing",
    )
    db.add(upload)
    db.flush()

    parsed = parse_log_lines(text.splitlines())
    service_cache = {
        s.service_name: s.id
        for s in db.query(Service).filter(Service.workspace_id == workspace_id).all()
    }

    created_events: list[LogEvent] = []
    for ev in parsed.events:
        row = LogEvent(
            upload_id=upload.id,
            workspace_id=workspace_id,
            service_id=service_cache.get(ev.service),
            service_name=ev.service,
            timestamp=ev.timestamp,
            severity=ev.severity,
            message=ev.message,
            normalized_message=ev.normalized_message,
            exception_type=ev.exception_type,
            file_ref=ev.file_ref,
            trace_id=ev.trace_id,
            raw_line=ev.raw_line,
            line_number=ev.line_number,
            was_redacted=ev.was_redacted,
            is_malformed=ev.is_malformed,
            out_of_order=ev.out_of_order,
        )
        db.add(row)
        created_events.append(row)

    upload.total_lines = parsed.total_lines
    upload.parsed_count = parsed.parsed_count
    upload.malformed_count = parsed.malformed_count
    upload.redacted_count = parsed.redacted_count
    upload.status = "completed"
    db.flush()

    incidents = run_analysis_pipeline(db, workspace_id, created_events)
    return UploadResponse(
        id=upload.id,
        workspace_id=upload.workspace_id,
        filename=upload.filename,
        status=upload.status,
        total_lines=upload.total_lines,
        parsed_count=upload.parsed_count,
        malformed_count=upload.malformed_count,
        redacted_count=upload.redacted_count,
        incidents_created=len(incidents),
        uploaded_at=upload.uploaded_at,
    )


@router.post("", response_model=UploadResponse, status_code=201)
async def upload_log_file(
    request: Request,
    file: UploadFile = File(...),
    workspace_id: int = Form(1),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> UploadResponse:
    """Upload a .log/.txt/.json file, safely parse & redact it, and run root-cause analysis."""
    rate_limit_ingestion(request)
    _ensure_default_workspace(db, workspace_id)
    verify_workspace_token(workspace_id, authorization, db)

    orig_name = Path(file.filename or "upload.log").name
    ext = Path(orig_name).suffix.lower()
    if ext and ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file extension '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}")

    raw_bytes = await file.read()
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_bytes} byte limit")
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    # Server-generated filename to prevent path traversal
    safe_name = f"{uuid.uuid4().hex}{ext or '.log'}"
    dest_path = settings.upload_dir / safe_name
    dest_path.write_bytes(raw_bytes)

    text = raw_bytes.decode("utf-8", errors="replace")
    return _ingest_log_text(db, workspace_id, orig_name, str(dest_path), text)


@router.post("/raw", response_model=UploadResponse, status_code=201)
def upload_raw_logs(
    request: Request,
    payload: RawLogUploadIn,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> UploadResponse:
    """Ingest pasted raw log text or stack traces directly from the dashboard."""
    rate_limit_ingestion(request)
    _ensure_default_workspace(db, payload.workspace_id)
    verify_workspace_token(payload.workspace_id, authorization, db)

    raw_bytes = payload.content.encode("utf-8", errors="replace")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"Payload exceeds {settings.max_upload_bytes} byte limit")

    safe_name = f"{uuid.uuid4().hex}.log"
    dest_path = settings.upload_dir / safe_name
    dest_path.write_bytes(raw_bytes)

    clean_name = Path(payload.filename or "pasted.log").name
    return _ingest_log_text(db, payload.workspace_id, clean_name, str(dest_path), payload.content)


@router.get("/{upload_id}", response_model=UploadResponse)
def get_upload_status(upload_id: int, db: Session = Depends(get_db)) -> UploadResponse:
    upload = db.query(Upload).filter(Upload.id == upload_id).first()
    if not upload:
        raise HTTPException(status_code=404, detail="Upload not found")
    return UploadResponse(
        id=upload.id,
        workspace_id=upload.workspace_id,
        filename=upload.filename,
        status=upload.status,
        total_lines=upload.total_lines,
        parsed_count=upload.parsed_count,
        malformed_count=upload.malformed_count,
        redacted_count=upload.redacted_count,
        incidents_created=0,
        uploaded_at=upload.uploaded_at,
    )
