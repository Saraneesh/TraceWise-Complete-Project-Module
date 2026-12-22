"""Tests for TraceWise v5.0: Log Explorer, signal breakdown, real Java demo runner, and JSON export."""

from fastapi.testclient import TestClient

from backend.app.database import Base, engine
from backend.app.main import app


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_signal_breakdown_log_explorer_and_export_json():
    with TestClient(app) as client:
        raw = client.post(
            "/api/v1/uploads/raw",
            json={
                "workspace_id": 1,
                "filename": "mixed.log",
                "content": (
                    "2026-12-22 10:30:01 INFO auth-service User bob@example.com logged in\n"
                    "totally broken unparseable log line\n"
                    "2026-12-22 10:30:05 ERROR payment-service TimeoutError: Gateway timeout trace_id=t-500\n"
                    "2026-12-22 10:30:06 ERROR order-service NullPointerException in OrderService.java:25 trace_id=t-500"
                ),
            },
        )
        assert raw.status_code == 201
        inc_id = client.get("/api/v1/incidents?workspace_id=1").json()[0]["id"]

        det = client.get(f"/api/v1/incidents/{inc_id}").json()
        breakdown = det["candidates"][0]["signal_breakdown"]
        assert breakdown["trace_linkage"] > 0
        assert breakdown["temporal_order"] > 0
        assert breakdown["dependency_direction"] > 0

        # Log Explorer filters
        redacted = client.get("/api/v1/workspaces/1/events?redacted_only=true").json()
        assert len(redacted) == 1
        assert "[REDACTED_EMAIL]" in redacted[0]["raw_line"]

        malformed = client.get("/api/v1/workspaces/1/events?malformed_only=true").json()
        assert len(malformed) == 1
        assert malformed[0]["is_malformed"] is True

        # JSON workspace export
        exp = client.get("/api/v1/workspaces/1/export.json")
        assert exp.status_code == 200
        edata = exp.json()
        assert edata["workspace"]["id"] == 1
        assert len(edata["incidents"]) == 1


def test_real_java_demo_runner_endpoint():
    with TestClient(app) as client:
        res = client.post("/api/v1/demo/run-java?workspace_id=1")
        assert res.status_code == 201
        data = res.json()
        assert data["source"] == "OrderServiceDemo.java"
        assert data["stdout_lines"] == 7
        assert data["upload"]["incidents_created"] == 1
