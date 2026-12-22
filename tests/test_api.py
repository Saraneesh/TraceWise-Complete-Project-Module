"""Integration tests for FastAPI upload, incident, timeline, root-cause, feedback, and event APIs."""

from pathlib import Path
from fastapi.testclient import TestClient

from backend.app.database import Base, engine
from backend.app.main import app

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_health():
    with TestClient(app) as client:
        res = client.get("/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"


def test_upload_chain_and_inspect_incident():
    with TestClient(app) as client:
        with (SAMPLES_DIR / "sample_chain.log").open("rb") as f:
            up_res = client.post(
                "/api/v1/uploads",
                files={"file": ("sample_chain.log", f, "text/plain")},
                data={"workspace_id": "1"},
            )
        assert up_res.status_code == 201
        data = up_res.json()
        assert data["total_lines"] == 6
        assert data["incidents_created"] == 1

        incidents = client.get("/api/v1/incidents?workspace_id=1").json()
        assert len(incidents) == 1
        inc_id = incidents[0]["id"]

        rc = client.get(f"/api/v1/incidents/{inc_id}/root-causes").json()
        assert rc["candidates"][0]["service"] == "payment-service"
        assert rc["candidates"][0]["rank"] == 1

        timeline = client.get(f"/api/v1/incidents/{inc_id}/timeline").json()
        assert len(timeline) == 6

        fb_res = client.post(
            f"/api/v1/incidents/{inc_id}/feedback",
            json={
                "candidate_id": rc["candidates"][0]["id"],
                "rating": 5,
                "confirmed_cause": True,
                "comment": "Confirmed payment timeout caused order failure",
            },
        )
        assert fb_res.status_code == 201
        assert fb_res.json()["confirmed_cause"] is True


def test_structured_event_ingestion():
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/events",
            json=[
                {
                    "workspace_id": 1,
                    "timestamp": "2026-12-22T10:30:06Z",
                    "service": "payment-service",
                    "severity": "ERROR",
                    "message": "Payment request timed out",
                    "exception_type": "TimeoutError",
                    "trace_id": "trace-sdk-1",
                },
                {
                    "workspace_id": 1,
                    "timestamp": "2026-12-22T10:30:07Z",
                    "service": "order-service",
                    "severity": "ERROR",
                    "message": "Order creation failed at OrderService.java:25",
                    "exception_type": "NullPointerException",
                    "trace_id": "trace-sdk-1",
                },
            ],
        )
        assert res.status_code == 201
        assert res.json()["ingested"] == 2
        assert res.json()["incidents_created"] == 1
