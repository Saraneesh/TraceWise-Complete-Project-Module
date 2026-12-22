"""Tests for TraceWise v4.1: raw log paste upload, incident deletion, and timeline analytics."""

from fastapi.testclient import TestClient

from backend.app.database import Base, engine
from backend.app.main import app


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_raw_log_paste_analytics_and_incident_delete():
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/uploads/raw",
            json={
                "workspace_id": 1,
                "filename": "pasted.log",
                "content": (
                    "2026-12-22 10:35:05 ERROR payment-service TimeoutError: Gateway timeout trace_id=t-raw-1\n"
                    "2026-12-22 10:35:06 ERROR order-service NullPointerException in OrderService.java:25 trace_id=t-raw-1"
                ),
            },
        )
        assert res.status_code == 201
        data = res.json()
        assert data["total_lines"] == 2
        assert data["incidents_created"] == 1

        ana = client.get("/api/v1/workspaces/1/analytics").json()
        assert len(ana["error_timeline"]) >= 1
        assert ana["error_timeline"][0]["errors"] == 2

        inc_id = client.get("/api/v1/incidents?workspace_id=1").json()[0]["id"]
        del_res = client.delete(f"/api/v1/incidents/{inc_id}")
        assert del_res.status_code == 204
        assert client.get("/api/v1/incidents?workspace_id=1").json() == []
