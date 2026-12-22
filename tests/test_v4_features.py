"""Tests for TraceWise v4.0: SSE event bus, fix suggestions, analytics, and CLI analyze."""

from pathlib import Path
from fastapi.testclient import TestClient

from backend.app.cli import main as cli_main
from backend.app.database import Base, engine
from backend.app.events_bus import IncidentEventBus
from backend.app.main import app

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_fix_suggestions_and_workspace_analytics():
    with TestClient(app) as client:
        sim = client.post("/api/v1/demo/simulate?workspace_id=1")
        assert sim.status_code == 201
        inc_id = sim.json()["incident_ids"][0]

        fix = client.get(f"/api/v1/incidents/{inc_id}/fix-suggestions")
        assert fix.status_code == 200
        fdata = fix.json()
        assert fdata["root_service"] == "payment-service"
        assert "TimeoutError" in fdata["title"]
        assert "order-service" in fdata["blast_radius_services"]
        assert fdata["downstream_error_count"] >= 2
        assert len(fdata["verification_steps"]) >= 1

        ana = client.get("/api/v1/workspaces/1/analytics")
        assert ana.status_code == 200
        adata = ana.json()
        assert adata["total_incidents"] == 1
        assert adata["total_events"] == 5
        assert adata["avg_top_score"] > 0.0
        assert len(adata["top_failing_services"]) >= 1


def test_cli_analyze_and_eval(capsys):
    rc = cli_main(["analyze", str(SAMPLES_DIR / "sample_chain.log"), "--json"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "payment-service" in out
    assert "blast_radius_services" in out


def test_event_bus_publish_no_subscribers():
    bus = IncidentEventBus()
    bus.publish(1, "incident_created", {"id": 99})
