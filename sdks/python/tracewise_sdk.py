"""V3 Direct Python Application SDK for TraceWise."""

from __future__ import annotations

from datetime import datetime, timezone
import traceback
import httpx


class TraceWiseClient:
    """Lightweight SDK to report caught exceptions directly to TraceWise."""

    def __init__(
        self,
        service: str,
        api_url: str = "http://127.0.0.1:8000/api/v1/events",
        workspace_id: int = 1,
        environment: str = "development",
    ) -> None:
        self.service = service
        self.api_url = api_url
        self.workspace_id = workspace_id
        self.environment = environment

    def capture_exception(
        self,
        exc: BaseException,
        trace_id: str | None = None,
        extra_message: str | None = None,
    ) -> dict:
        tb = traceback.extract_tb(exc.__traceback__)
        file_ref = f"{tb[-1].filename}:{tb[-1].lineno}" if tb else None
        msg = f"{type(exc).__name__}: {exc}"
        if extra_message:
            msg = f"{extra_message} — {msg}"
        payload = {
            "workspace_id": self.workspace_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service": self.service,
            "severity": "ERROR",
            "message": msg,
            "exception_type": type(exc).__name__,
            "file_ref": file_ref,
            "trace_id": trace_id,
            "environment": self.environment,
        }
        resp = httpx.post(self.api_url, json=payload, timeout=5.0)
        resp.raise_for_status()
        return resp.json()
