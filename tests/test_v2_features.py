"""Tests for v2.0 features: code context, hallucination guard, tokens, retention, demo & eval."""

from fastapi.testclient import TestClient

from backend.app.analysis.code_context import resolve_code_context
from backend.app.analysis.explainer import validate_cited_event_ids
from backend.app.database import Base, engine
from backend.app.main import app


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_code_context_resolves_java_demo():
    ctx = resolve_code_context("OrderService.java:25")
    assert ctx is not None
    assert ctx.target_line == 25
    assert ctx.resolved_path.endswith("OrderServiceDemo.java")
    assert any(ln.is_target and ln.line_number == 25 for ln in ctx.snippet)


def test_code_context_blocks_path_traversal():
    assert resolve_code_context("../../etc/passwd:1") is None
    assert resolve_code_context("nonexistent_file.java:10") is None


def test_validate_cited_event_ids_detects_hallucinations():
    valid, hallucinated = validate_cited_event_ids(
        "Root cause was Event #101 leading to Event #999.",
        valid_ids={101, 102},
    )
    assert valid == [101]
    assert hallucinated == [999]


def test_demo_simulate_and_code_context_endpoint():
    with TestClient(app) as client:
        sim = client.post("/api/v1/demo/simulate?workspace_id=1")
        assert sim.status_code == 201
        inc_id = sim.json()["incident_ids"][0]

        ctx_res = client.get(f"/api/v1/incidents/{inc_id}/code-context")
        assert ctx_res.status_code == 200
        ctx_items = ctx_res.json()
        assert len(ctx_items) >= 1
        assert ctx_items[0]["file_ref"] == "OrderService.java:25"
        assert ctx_items[0]["target_line"] == 25


def test_workspace_tokens_and_retention_purge():
    with TestClient(app) as client:
        tok_res = client.post("/api/v1/workspaces/1/tokens", json={"name": "java-sdk"})
        assert tok_res.status_code == 201
        raw_token = tok_res.json()["raw_token"]
        tok_id = tok_res.json()["id"]
        assert raw_token.startswith("tw_")

        # Valid token succeeds
        ok_ev = client.post(
            "/api/v1/events",
            headers={"Authorization": f"Bearer {raw_token}"},
            json={
                "workspace_id": 1,
                "service": "order-service",
                "severity": "ERROR",
                "message": "Test SDK auth event",
            },
        )
        assert ok_ev.status_code == 201

        # Invalid token is rejected
        bad_ev = client.post(
            "/api/v1/events",
            headers={"Authorization": "Bearer tw_invalid_token"},
            json={
                "workspace_id": 1,
                "service": "order-service",
                "severity": "ERROR",
                "message": "Should fail",
            },
        )
        assert bad_ev.status_code == 403

        # Revoke token -> rejected
        del_res = client.delete(f"/api/v1/workspaces/1/tokens/{tok_id}")
        assert del_res.status_code == 204
        rev_ev = client.post(
            "/api/v1/events",
            headers={"Authorization": f"Bearer {raw_token}"},
            json={
                "workspace_id": 1,
                "service": "order-service",
                "severity": "ERROR",
                "message": "Should fail after revoke",
            },
        )
        assert rev_ev.status_code == 403

        # Retention purge works
        purge = client.post("/api/v1/workspaces/1/retention/purge?days=0")
        assert purge.status_code == 200
        assert purge.json()["deleted_events"] >= 1


def test_evaluation_endpoint():
    with TestClient(app) as client:
        res = client.get("/api/v1/evaluation/run")
        assert res.status_code == 200
        data = res.json()
        assert data["scenarios_evaluated"] == 30
        assert data["unseen_scenarios"] == 5
        assert data["parsing_accuracy"] == 1.0
        assert data["root_cause_top1_accuracy"] >= 0.9
