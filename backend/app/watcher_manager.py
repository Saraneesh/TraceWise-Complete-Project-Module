"""In-process live project folder and log-file watcher for automatic bug detection."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import os
from pathlib import Path
import threading
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from .analysis.pipeline import run_analysis_pipeline
from .database import SessionLocal
from .models import LogEvent, Service, WatchedProject
from .parser.log_parser import parse_log_lines

_SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "uploads_storage"}
_SCAN_LOCK = threading.Lock()


def discover_log_files(project_path: str, limit: int = 12) -> list[str]:
    """Safely find .log/.out files inside `project_path`."""
    if not project_path:
        return []
    root = Path(project_path)
    if not root.exists() or not root.is_dir():
        return []
    found: list[str] = []
    for ext in ("*.log", "*.out"):
        for match in root.rglob(ext):
            if _SKIP_DIRS & set(match.parts):
                continue
            if match.is_file():
                found.append(str(match))
                if len(found) >= limit:
                    return sorted(found)
    return sorted(found)


def _target_files(watch: WatchedProject) -> list[Path]:
    targets: list[Path] = []
    if watch.log_file_path:
        p = Path(watch.log_file_path)
        if p.exists() and p.is_file():
            targets.append(p)
    elif watch.project_path:
        for p_str in discover_log_files(watch.project_path, limit=5):
            targets.append(Path(p_str))
    return targets


def scan_watched_project(db: Session, watch: WatchedProject) -> tuple[int, int]:
    """Read only newly appended bytes from watched log files and run analysis.

    Returns (new_events_count, incidents_created).
    """
    with _SCAN_LOCK:
        db.refresh(watch)
        if not watch.is_active:
            return 0, 0
        targets = _target_files(watch)
        watch.last_scan_at = datetime.now(timezone.utc)
        if not targets:
            if watch.log_file_path and not Path(watch.log_file_path).exists():
                watch.last_error = f"Log file not found: {watch.log_file_path}"
            elif watch.project_path and not Path(watch.project_path).exists():
                watch.last_error = f"Project path not found: {watch.project_path}"
            else:
                watch.last_error = ""
            db.commit()
            return 0, 0

        watch.last_error = ""
        offsets = dict(watch.file_offsets or {})
        service_cache = {
            s.service_name: s.id
            for s in db.query(Service).filter(Service.workspace_id == watch.workspace_id).all()
        }

        total_new = 0
        total_incidents = 0
        for fpath in targets:
            key = os.path.normcase(str(fpath.resolve()))
            size = fpath.stat().st_size
            prev_offset = int(offsets.get(key, 0))
            if prev_offset > size:
                # File truncated/rotated
                prev_offset = 0
            if size == prev_offset:
                continue

            with fpath.open("rb") as fh:
                fh.seek(prev_offset)
                chunk = fh.read()
            offsets[key] = prev_offset + len(chunk)
            watch.file_offsets = dict(offsets)
            flag_modified(watch, "file_offsets")
            db.commit()

            text = chunk.decode("utf-8", errors="replace")
            parsed = parse_log_lines(text.splitlines())
            if not parsed.events:
                continue

            created_events: list[LogEvent] = []
            for ev in parsed.events:
                row = LogEvent(
                    workspace_id=watch.workspace_id,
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

            db.flush()
            incidents = run_analysis_pipeline(db, watch.workspace_id, created_events)
            total_new += len(created_events)
            total_incidents += len(incidents)

        watch.events_ingested = (watch.events_ingested or 0) + total_new
        db.commit()
        return total_new, total_incidents


async def background_watch_loop(stop_event: asyncio.Event) -> None:
    """Poll active WatchedProject records every 1.5s for live terminal/project log updates."""
    while not stop_event.is_set():
        try:
            db = SessionLocal()
            try:
                active = db.query(WatchedProject).filter(WatchedProject.is_active.is_(True)).all()
                for watch in active:
                    if watch.project_path or watch.log_file_path:
                        scan_watched_project(db, watch)
            finally:
                db.close()
        except Exception:
            pass
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=1.5)
        except asyncio.TimeoutError:
            continue
