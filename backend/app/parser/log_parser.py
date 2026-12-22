"""Multi-format log parser supporting plain-text, JSON, and Java stack traces."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from .normalizer import normalize_message
from .redactor import redact_secrets

# Standard line: 2026-12-22 10:30:01 ERROR payment-service Payment service timeout
_PLAIN_LOG_RE = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+"
    r"(?P<severity>DEBUG|INFO|WARN|WARNING|ERROR|CRITICAL|FATAL)\s+"
    r"(?P<service>[A-Za-z0-9_.-]+)\s+"
    r"(?P<message>.+)$",
    re.IGNORECASE,
)

# Spring Boot / Logback: 2026-12-22 10:30:01.123 ERROR 12345 --- [main] c.e.OrderService : message
_SPRING_LOG_RE = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+"
    r"(?P<severity>DEBUG|INFO|WARN|ERROR|TRACE)\s+\d+\s+---\s+\[[^\]]+\]\s+"
    r"(?P<logger>[A-Za-z0-9_.$-]+)\s*:\s*(?P<message>.+)$",
    re.IGNORECASE,
)

# Python traceback patterns
_PY_TRACEBACK_HDR_RE = re.compile(r"^Traceback \(most recent call last\):$")
_PY_FILE_LINE_RE = re.compile(r'^\s*File "(?P<filepath>[^"]+)", line (?P<lineno>\d+)(?:, in (?P<func>.+))?$')
_PY_OR_NODE_EXC_RE = re.compile(
    r"^(?P<exception>[A-Z][A-Za-z0-9_.]*(?:Error|Exception|Warning|Failure|Interrupt)):\s*(?P<msg>.*)$"
)
_NODE_STACK_LINE_RE = re.compile(r"^\s*at\s+(?:.+?\s+\()?(?P<filepath>[^():\n]+?\.(?:js|ts|mjs|cjs)):(?P<lineno>\d+)(?::\d+)?\)?$")

# Java stack trace line: Exception in thread "main" java.lang.NullPointerException ...
_JAVA_EXC_HEADER_RE = re.compile(
    r"^Exception in thread\s+\"[^\"]+\"\s+(?P<exception>[A-Za-z0-9_.$]+)(?::\s*(?P<msg>.*))?$"
)
_JAVA_STACK_LINE_RE = re.compile(r"^\s*(?:at\s+[A-Za-z0-9_.$<>]+\([^)]*\)|Caused by:\s+.+)$")

_TRACE_ID_RE = re.compile(r"\b(?:trace_id|request_id|traceId)=([A-Za-z0-9_.-]+)")
_EXCEPTION_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9_]*(?:Exception|Error|Timeout|Failure))\b"
)
_FILE_REF_RE = re.compile(r"\b([A-Za-z0-9_.-]+\.(?:java|py|js|ts|go):\d+)\b")

_SEVERITY_MAP = {
    "WARNING": "WARN",
    "FATAL": "CRITICAL",
}


@dataclass
class ParsedLogEvent:
    """Structured representation of a single parsed log line."""

    line_number: int
    raw_line: str
    timestamp: datetime | None
    severity: str
    service: str
    message: str
    normalized_message: str
    exception_type: str | None = None
    file_ref: str | None = None
    trace_id: str | None = None
    was_redacted: bool = False
    is_malformed: bool = False
    parse_error: str | None = None
    out_of_order: bool = False


@dataclass
class ParseResult:
    """Aggregate result of parsing a log file or stream."""

    events: list[ParsedLogEvent] = field(default_factory=list)
    total_lines: int = 0
    parsed_count: int = 0
    malformed_count: int = 0
    redacted_count: int = 0
    out_of_order_count: int = 0
    severity_counts: dict[str, int] = field(
        default_factory=lambda: {"INFO": 0, "WARN": 0, "ERROR": 0, "DEBUG": 0, "CRITICAL": 0}
    )


def _parse_timestamp(raw_ts: str) -> datetime | None:
    """Parse ISO/standard timestamps and normalize to UTC."""
    cleaned = raw_ts.strip().replace(",", ".")
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _extract_metadata(message: str) -> tuple[str | None, str | None, str | None]:
    """Extract trace_id, exception_type, and file_ref from a log message."""
    trace_match = _TRACE_ID_RE.search(message)
    exc_match = _EXCEPTION_RE.search(message)
    file_match = _FILE_REF_RE.search(message)
    return (
        trace_match.group(1) if trace_match else None,
        exc_match.group(1) if exc_match else None,
        file_match.group(1) if file_match else None,
    )


def _normalize_severity(sev: str) -> str:
    upper = sev.upper()
    return _SEVERITY_MAP.get(upper, upper)


def _parse_json_line(line: str, line_number: int, redacted_line: str, was_redacted: bool) -> ParsedLogEvent | None:
    stripped = redacted_line.strip()
    if not (stripped.startswith("{") and stripped.endswith("}")):
        return None
    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None

    raw_ts = str(payload.get("timestamp", ""))
    ts = _parse_timestamp(raw_ts) if raw_ts else None
    severity = _normalize_severity(str(payload.get("severity", payload.get("level", "INFO"))))
    service = str(payload.get("service", "unknown-service"))
    message = str(payload.get("message", ""))
    trace_id = payload.get("trace_id") or payload.get("request_id")
    exception_type = payload.get("exception_type")
    _, inferred_exc, file_ref = _extract_metadata(message)

    return ParsedLogEvent(
        line_number=line_number,
        raw_line=redacted_line,
        timestamp=ts,
        severity=severity,
        service=service,
        message=message,
        normalized_message=normalize_message(message),
        exception_type=exception_type or inferred_exc,
        file_ref=file_ref,
        trace_id=str(trace_id) if trace_id else None,
        was_redacted=was_redacted,
        is_malformed=ts is None or not message,
        parse_error="Missing or invalid timestamp/message in JSON log" if (ts is None or not message) else None,
    )


def parse_log_lines(lines: Iterable[str]) -> ParseResult:
    """Parse an iterable of raw log lines safely without crashing on malformed lines."""
    result = ParseResult()
    last_ts: datetime | None = None
    last_event: ParsedLogEvent | None = None
    in_py_traceback = False
    pending_py_file_ref: str | None = None
    py_tb_trace_id: str | None = None

    for idx, raw in enumerate(lines, start=1):
        line = raw.rstrip("\r\n")
        if not line.strip():
            continue

        result.total_lines += 1
        redacted_line, was_redacted = redact_secrets(line)
        if was_redacted:
            result.redacted_count += 1

        # 1. Try JSON structured log
        json_event = _parse_json_line(line, idx, redacted_line, was_redacted)
        if json_event is not None:
            event = json_event
            in_py_traceback = False
        elif _SPRING_LOG_RE.match(redacted_line):
            smatch = _SPRING_LOG_RE.match(redacted_line)
            assert smatch is not None
            ts = _parse_timestamp(smatch.group("timestamp"))
            sev = _normalize_severity(smatch.group("severity"))
            svc = smatch.group("logger").split(".")[-1]
            msg = smatch.group("message").strip()
            trace_id, exc_type, file_ref = _extract_metadata(msg)
            event = ParsedLogEvent(
                line_number=idx,
                raw_line=redacted_line,
                timestamp=ts,
                severity="DEBUG" if sev == "TRACE" else sev,
                service=svc,
                message=msg,
                normalized_message=normalize_message(msg),
                exception_type=exc_type,
                file_ref=file_ref,
                trace_id=trace_id,
                was_redacted=was_redacted,
                is_malformed=ts is None,
            )
            in_py_traceback = False
        else:
            # 2. Try standard plain-text log
            match = _PLAIN_LOG_RE.match(redacted_line)
            if match:
                ts = _parse_timestamp(match.group("timestamp"))
                severity = _normalize_severity(match.group("severity"))
                service = match.group("service")
                message = match.group("message").strip()
                trace_id, exc_type, file_ref = _extract_metadata(message)
                event = ParsedLogEvent(
                    line_number=idx,
                    raw_line=redacted_line,
                    timestamp=ts,
                    severity=severity,
                    service=service,
                    message=message,
                    normalized_message=normalize_message(message),
                    exception_type=exc_type,
                    file_ref=file_ref,
                    trace_id=trace_id,
                    was_redacted=was_redacted,
                    is_malformed=ts is None,
                    parse_error="Invalid timestamp format" if ts is None else None,
                )
                in_py_traceback = False
            elif _PY_TRACEBACK_HDR_RE.match(redacted_line.strip()):
                in_py_traceback = True
                pending_py_file_ref = None
                py_tb_trace_id = (last_event.trace_id if (last_event and last_event.trace_id) else f"py-tb-{idx}")
                event = ParsedLogEvent(
                    line_number=idx,
                    raw_line=redacted_line,
                    timestamp=last_ts or datetime.now(timezone.utc),
                    severity="INFO",
                    service=last_event.service if last_event else "python-app",
                    message=redacted_line.strip(),
                    normalized_message="Traceback (most recent call last):",
                    trace_id=py_tb_trace_id,
                    was_redacted=was_redacted,
                )
            elif in_py_traceback and _PY_FILE_LINE_RE.match(redacted_line):
                fmatch = _PY_FILE_LINE_RE.match(redacted_line)
                assert fmatch is not None
                fname = Path(fmatch.group("filepath")).name
                pending_py_file_ref = f"{fname}:{fmatch.group('lineno')}"
                event = ParsedLogEvent(
                    line_number=idx,
                    raw_line=redacted_line,
                    timestamp=last_ts or datetime.now(timezone.utc),
                    severity="INFO",
                    service=last_event.service if last_event else "python-app",
                    message=redacted_line.strip(),
                    normalized_message=normalize_message(redacted_line.strip()),
                    file_ref=pending_py_file_ref,
                    trace_id=py_tb_trace_id,
                    was_redacted=was_redacted,
                )
            elif _PY_OR_NODE_EXC_RE.match(redacted_line.strip()):
                ematch = _PY_OR_NODE_EXC_RE.match(redacted_line.strip())
                assert ematch is not None
                exc_name = ematch.group("exception").split(".")[-1]
                default_svc = "python-app" if in_py_traceback else "node-app"
                event = ParsedLogEvent(
                    line_number=idx,
                    raw_line=redacted_line,
                    timestamp=last_ts or datetime.now(timezone.utc),
                    severity="ERROR",
                    service=last_event.service if last_event else default_svc,
                    message=redacted_line.strip(),
                    normalized_message=normalize_message(redacted_line.strip()),
                    exception_type=exc_name,
                    file_ref=pending_py_file_ref,
                    trace_id=py_tb_trace_id or (last_event.trace_id if last_event else None),
                    was_redacted=was_redacted,
                )
                in_py_traceback = False
                pending_py_file_ref = None
                py_tb_trace_id = None
            elif _NODE_STACK_LINE_RE.match(redacted_line) and last_event is not None:
                nmatch = _NODE_STACK_LINE_RE.match(redacted_line)
                assert nmatch is not None
                file_ref = f"{Path(nmatch.group('filepath')).name}:{nmatch.group('lineno')}"
                if not last_event.file_ref:
                    last_event.file_ref = file_ref
                event = ParsedLogEvent(
                    line_number=idx,
                    raw_line=redacted_line,
                    timestamp=last_event.timestamp,
                    severity=last_event.severity,
                    service=last_event.service,
                    message=redacted_line.strip(),
                    normalized_message=normalize_message(redacted_line.strip()),
                    exception_type=last_event.exception_type,
                    file_ref=file_ref,
                    trace_id=last_event.trace_id,
                    was_redacted=was_redacted,
                )
            elif _JAVA_EXC_HEADER_RE.match(redacted_line):
                jmatch = _JAVA_EXC_HEADER_RE.match(redacted_line)
                assert jmatch is not None
                exc_full = jmatch.group("exception")
                exc_short = exc_full.split(".")[-1]
                msg = (jmatch.group("msg") or exc_full).strip()
                _, _, file_ref = _extract_metadata(redacted_line)
                event = ParsedLogEvent(
                    line_number=idx,
                    raw_line=redacted_line,
                    timestamp=last_ts,
                    severity="ERROR",
                    service=last_event.service if last_event else "java-app",
                    message=redacted_line.strip(),
                    normalized_message=normalize_message(msg),
                    exception_type=exc_short,
                    file_ref=file_ref,
                    trace_id=last_event.trace_id if last_event else None,
                    was_redacted=was_redacted,
                )
            elif _JAVA_STACK_LINE_RE.match(redacted_line) and last_event is not None:
                # Attach stack trace continuation to previous event context
                _, _, file_ref = _extract_metadata(redacted_line)
                if file_ref and not last_event.file_ref:
                    last_event.file_ref = file_ref
                event = ParsedLogEvent(
                    line_number=idx,
                    raw_line=redacted_line,
                    timestamp=last_event.timestamp,
                    severity=last_event.severity,
                    service=last_event.service,
                    message=redacted_line.strip(),
                    normalized_message=normalize_message(redacted_line.strip()),
                    exception_type=last_event.exception_type,
                    file_ref=file_ref,
                    trace_id=last_event.trace_id,
                    was_redacted=was_redacted,
                )
            elif in_py_traceback and redacted_line.startswith((" ", "\t")):
                # Indented source line inside a Python traceback (e.g. "    return total / count")
                event = ParsedLogEvent(
                    line_number=idx,
                    raw_line=redacted_line,
                    timestamp=last_ts or datetime.now(timezone.utc),
                    severity="INFO",
                    service=last_event.service if last_event else "python-app",
                    message=redacted_line.strip(),
                    normalized_message=normalize_message(redacted_line.strip()),
                    file_ref=pending_py_file_ref,
                    trace_id=py_tb_trace_id,
                    was_redacted=was_redacted,
                )
            else:
                in_py_traceback = False
                pending_py_file_ref = None
                py_tb_trace_id = None
                # 3. Malformed line — preserve raw line safely
                event = ParsedLogEvent(
                    line_number=idx,
                    raw_line=redacted_line,
                    timestamp=None,
                    severity="UNKNOWN",
                    service="unknown",
                    message=redacted_line,
                    normalized_message=normalize_message(redacted_line),
                    was_redacted=was_redacted,
                    is_malformed=True,
                    parse_error="Line does not match supported log formats",
                )

        if event.is_malformed:
            result.malformed_count += 1
        else:
            result.parsed_count += 1
            result.severity_counts[event.severity] = result.severity_counts.get(event.severity, 0) + 1
            if event.timestamp is not None:
                if last_ts is not None and event.timestamp < last_ts:
                    event.out_of_order = True
                    result.out_of_order_count += 1
                else:
                    last_ts = event.timestamp
            last_event = event

        result.events.append(event)

    return result


def parse_log_file(path: str | Path) -> ParseResult:
    """Open and parse a UTF-8 log file line by line."""
    file_path = Path(path)
    with file_path.open("r", encoding="utf-8", errors="replace") as handle:
        return parse_log_lines(handle)
