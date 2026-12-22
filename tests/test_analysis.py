"""Unit tests for Stage A-D analysis engine (grouping, correlation, anomaly, scoring)."""

from datetime import datetime, timedelta, timezone

from backend.app.analysis.anomaly import detect_anomalies
from backend.app.analysis.correlation import build_dependency_map, is_upstream
from backend.app.analysis.scoring import score_candidates
from backend.app.models import LogEvent


def _make_event(
    eid: int,
    service: str,
    msg: str,
    offset_sec: int,
    severity: str = "ERROR",
    trace_id: str | None = None,
    exc: str | None = None,
    file_ref: str | None = None,
) -> LogEvent:
    base = datetime(2026, 12, 22, 10, 30, 0, tzinfo=timezone.utc)
    return LogEvent(
        id=eid,
        workspace_id=1,
        service_name=service,
        timestamp=base + timedelta(seconds=offset_sec),
        severity=severity,
        message=msg,
        normalized_message=msg,
        exception_type=exc,
        file_ref=file_ref,
        trace_id=trace_id,
        raw_line=msg,
        line_number=eid,
    )


def test_dependency_graph_transitive():
    deps = build_dependency_map([
        ("api-gateway", ["order-service"]),
        ("order-service", ["payment-service"]),
        ("payment-service", []),
    ])
    assert is_upstream("payment-service", "order-service", deps) is True
    assert is_upstream("payment-service", "api-gateway", deps) is True
    assert is_upstream("api-gateway", "payment-service", deps) is False


def test_scoring_ranks_upstream_earliest_event_first():
    deps = build_dependency_map([
        ("api-gateway", ["order-service"]),
        ("order-service", ["payment-service"]),
        ("payment-service", []),
    ])
    events = [
        _make_event(1, "payment-service", "Payment timeout", 5, trace_id="t-1", exc="TimeoutError"),
        _make_event(2, "order-service", "Order failed", 6, trace_id="t-1", exc="OrderException", file_ref="OrderService.java:42"),
        _make_event(3, "api-gateway", "502 Bad Gateway", 7, trace_id="t-1"),
    ]
    candidates, limitations = score_candidates(events, deps_map=deps, anomalous_services={"payment-service"})
    assert len(candidates) == 3
    assert candidates[0].event.service_name == "payment-service"
    assert candidates[0].rank == 1
    assert candidates[0].score > candidates[1].score
    assert limitations == []


def test_anomaly_detection_flags_spike():
    events = [
        _make_event(i, "db-pool", "Connection timeout", offset_sec=i)
        for i in range(1, 7)
    ]
    res = detect_anomalies(events)
    assert "db-pool" in res.anomalous_services
