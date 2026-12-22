"""V2 Automatic Terminal Log Collection Agent.

Tails a growing log file (e.g. `java OrderServiceDemo > app.log 2>&1`)
and streams new log lines to TraceWise's `/api/v1/events` endpoint.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path
import httpx

from backend.app.parser.log_parser import parse_log_lines


def tail_and_ship(
    log_path: Path,
    api_url: str = "http://127.0.0.1:8000/api/v1/events",
    workspace_id: int = 1,
    poll_interval: float = 1.0,
    from_start: bool = False,
) -> None:
    """Continuously tail `log_path` and push newly appended error/warn lines."""
    print(f"[TraceWise Agent] Watching {log_path} -> {api_url}")
    while not log_path.exists():
        time.sleep(poll_interval)

    with log_path.open("r", encoding="utf-8", errors="replace") as handle:
        if not from_start:
            handle.seek(0, 2)  # jump to EOF

        while True:
            new_lines: list[str] = []
            while True:
                line = handle.readline()
                if not line:
                    break
                if line.strip():
                    new_lines.append(line)

            if new_lines:
                parsed = parse_log_lines(new_lines)
                payload = [
                    {
                        "workspace_id": workspace_id,
                        "timestamp": ev.timestamp.isoformat() if ev.timestamp else None,
                        "service": ev.service,
                        "severity": ev.severity,
                        "message": ev.message,
                        "exception_type": ev.exception_type,
                        "file_ref": ev.file_ref,
                        "trace_id": ev.trace_id,
                    }
                    for ev in parsed.events
                    if not ev.is_malformed
                ]
                if payload:
                    try:
                        resp = httpx.post(api_url, json=payload, timeout=5.0)
                        resp.raise_for_status()
                        print(f"[TraceWise Agent] Shipped {len(payload)} event(s) -> {resp.json()}")
                    except Exception as exc:
                        print(f"[TraceWise Agent] Failed to ship events: {exc}")

            time.sleep(poll_interval)


def main() -> None:
    parser = argparse.ArgumentParser(description="TraceWise V2 Log Watcher Agent")
    parser.add_argument("logfile", type=Path, help="Path to log file to watch")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000/api/v1/events")
    parser.add_argument("--workspace-id", type=int, default=1)
    parser.add_argument("--from-start", action="store_true")
    args = parser.parse_args()
    tail_and_ship(args.logfile, args.api_url, args.workspace_id, from_start=args.from_start)


if __name__ == "__main__":
    main()
