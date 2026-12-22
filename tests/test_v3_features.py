"""Tests for TraceWise v3.0: auth, multi-workspace, OTel, lifecycle, alerts, and calibration."""

from fastapi.testclient import TestClient

from backend.app.database import Base, engine
from backend.app.main import app


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_auth_register_login_and_me():
    with TestClient(app) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={"name": "Saraneesh", "email": "saran@example.com", "password": "Password123!"},
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]

        me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["email"] == "saran@example.com"

        login = client.post(
            "/api/v1/auth/login",
            json={"email": "saran@example.com", "password": "Password123!"},
        )
        assert login.status_code == 200
        assert "access_token" in login.json()


def test_multi_workspace_incident_lifecycle_and_markdown_export():
    with TestClient(app) as client:
        ws_res = client.post(
            "/api/v1/workspaces",
            json={"name": "Checkout Service", "description": "Prod checkout"},
        )
        assert ws_res.status_code == 201
        ws_id = ws_res.json()["id"]

        sim = client.post(f"/api/v1/demo/simulate?workspace_id={ws_id}")
        assert sim.status_code == 201
        inc_id = sim.json()["incident_ids"][0]

        patch = client.patch(f"/api/v1/incidents/{inc_id}/status", json={"status": "resolved"})
        assert patch.status_code == 200
        assert patch.json()["status"] == "resolved"

        md = client.get(f"/api/v1/incidents/{inc_id}/report.md")
        assert md.status_code == 200
        assert f"# Incident #{inc_id}:" in md.text
        assert "## Ranked Root-Cause Candidates" in md.text


def test_otel_ingestion_webhooks_alerts_and_calibration():
    with TestClient(app) as client:
        hook = client.post(
            "/api/v1/workspaces/1/webhooks",
            json={"name": "slack-oncall", "target_url": "http://mock-slack.local/hook", "min_severity": "ERROR"},
        )
        assert hook.status_code == 201

        otel = client.post(
            "/api/v1/otel/traces?workspace_id=1",
            json={
                "resourceSpans": [
                    {
                        "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "payment-service"}}]},
                        "scopeSpans": [
                            {
                                "spans": [
                                    {
                                        "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
                                        "name": "charge",
                                        "startTimeUnixNano": 1766399406000000000,
                                        "status": {"code": 2, "message": "Stripe timeout"},
                                        "attributes": [{"key": "exception.type", "value": {"stringValue": "TimeoutError"}}],
                                    }
                                ]
                            }
                        ],
                    },
                    {
                        "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "order-service"}}]},
                        "scopeSpans": [
                            {
                                "spans": [
                                    {
                                        "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
                                        "name": "createOrder",
                                        "startTimeUnixNano": 1766399407000000000,
                                        "status": {"code": 2, "message": "Order failed"},
                                        "attributes": [{"key": "exception.type", "value": {"stringValue": "OrderException"}}],
                                    }
                                ]
                            }
                        ],
                    },
                ]
            },
        )
        assert otel.status_code == 201
        assert otel.json()["spans_ingested"] == 2
        inc_id = otel.json()["incident_ids"][0]

        # Alert delivery recorded automatically
        alerts = client.get("/api/v1/workspaces/1/alerts").json()
        assert len(alerts) >= 1
        assert alerts[0]["incident_id"] == inc_id

        # Feedback + calibration
        rc = client.get(f"/api/v1/incidents/{inc_id}/root-causes").json()
        top_cand_id = rc["candidates"][0]["id"]
        client.post(
            f"/api/v1/incidents/{inc_id}/feedback",
            json={"candidate_id": top_cand_id, "rating": 5, "confirmed_cause": True},
        )
        cal = client.post("/api/v1/workspaces/1/calibrate")
        assert cal.status_code == 200
        assert cal.json()["feedback_samples"] >= 1
        assert abs(sum(cal.json()["weights"].values()) - 1.0) < 0.01
