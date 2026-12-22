"""Tests for TraceWise interactive grounded AI Q&A endpoint."""

from fastapi.testclient import TestClient

from backend.app.database import Base, engine
from backend.app.main import app


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_incident_ai_ask_grounded_answers():
    with TestClient(app) as client:
        sim = client.post("/api/v1/demo/simulate?workspace_id=1")
        assert sim.status_code == 201
        inc_id = sim.json()["incident_ids"][0]

        for q in [
            "Why is this the root cause?",
            "Which file and line broke?",
            "What happened step by step?",
            "How do I fix this?",
        ]:
            res = client.post(f"/api/v1/incidents/{inc_id}/ask", json={"question": q})
            assert res.status_code == 200
            data = res.json()
            assert data["answer"]
            assert isinstance(data["cited_event_ids"], list)
            assert len(data["suggested_followups"]) >= 1
