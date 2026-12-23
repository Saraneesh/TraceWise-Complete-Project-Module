"""Tests for TraceWise v8.0: safe project runner, unified diff generator, and .bak fix applier."""

from pathlib import Path
from fastapi.testclient import TestClient

from backend.app.analysis.code_context import CodeContextResult
from backend.app.analysis.patch_applier import build_unified_diff
from backend.app.database import Base, engine
from backend.app.main import app


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_v8_runner_catches_bug_generates_diff_and_applies_fix(tmp_path: Path):
    proj = tmp_path / "demo_shop"
    proj.mkdir()
    app_file = proj / "billing_app.py"
    app_file.write_text(
        "def calc_avg(total, item_count):\n"
        "    return total / item_count\n\n"
        'if __name__ == "__main__":\n'
        "    print(calc_avg(100, 0))\n",
        encoding="utf-8",
    )

    client = TestClient(app)

    watch_res = client.post(
        "/api/v1/workspaces/1/watcher",
        json={"project_path": str(proj), "log_file_path": "", "is_active": True},
    )
    assert watch_res.status_code == 200

    targets_res = client.get("/api/v1/workspaces/1/runner/targets")
    assert targets_res.status_code == 200
    targets = targets_res.json()
    assert any(t["command"] == "python billing_app.py" for t in targets)

    run_res = client.post(
        "/api/v1/workspaces/1/runner/execute",
        json={"command": "python billing_app.py"},
    )
    assert run_res.status_code == 200
    run_data = run_res.json()
    assert run_data["exit_code"] != 0
    assert run_data["incidents_created"] >= 1
    assert len(run_data["incident_ids"]) >= 1

    inc_id = run_data["incident_ids"][0]
    diff_res = client.get(f"/api/v1/incidents/{inc_id}/diff")
    assert diff_res.status_code == 200
    diff_data = diff_res.json()
    assert diff_data["can_apply"] is True
    assert "--- a/billing_app.py" in diff_data["diff_text"]
    assert "+    if item_count == 0:" in diff_data["diff_text"]

    apply_res = client.post(f"/api/v1/incidents/{inc_id}/apply-fix")
    assert apply_res.status_code == 200
    apply_data = apply_res.json()
    assert apply_data["applied"] is True
    assert Path(apply_data["backup_path"]).exists()

    # Re-run the patched script and verify it now succeeds cleanly!
    rerun_res = client.post(
        "/api/v1/workspaces/1/runner/execute",
        json={"command": "python billing_app.py"},
    )
    assert rerun_res.status_code == 200
    rerun_data = rerun_res.json()
    assert rerun_data["exit_code"] == 0
    assert "0.0" in rerun_data["output_preview"]


def test_v8_runner_rejects_disallowed_commands(tmp_path: Path):
    proj = tmp_path / "safe_proj"
    proj.mkdir()
    client = TestClient(app)

    client.post(
        "/api/v1/workspaces/1/watcher",
        json={"project_path": str(proj), "log_file_path": "", "is_active": True},
    )

    bad_res = client.post(
        "/api/v1/workspaces/1/runner/execute",
        json={"command": "powershell -Command whoami"},
    )
    assert bad_res.status_code == 400
    assert "allowlisted" in bad_res.json()["detail"].lower()


def test_v8_unified_diff_patterns_for_keyerror_and_java_npe(tmp_path: Path):
    proj = tmp_path / "polyglot"
    proj.mkdir()
    py_cfg = proj / "config_loader.py"
    py_cfg.write_text('def load_key(cfg):\n    return cfg["api_token"]\n', encoding="utf-8")

    java_svc = proj / "OrderService.java"
    java_svc.write_text(
        "public class OrderService {\n"
        "    public double total(Order order) {\n"
        "        return order.getTotal();\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )

    py_ctx = CodeContextResult(
        file_ref="config_loader.py:2",
        resolved_path="config_loader.py",
        target_line=2,
        snippet=[],
        recent_commits=[],
    )
    py_diff = build_unified_diff(py_ctx, "KeyError", project_root=proj)
    assert py_diff is not None
    assert py_diff.can_apply is True
    assert '.get("api_token")' in py_diff.diff_text

    java_ctx = CodeContextResult(
        file_ref="OrderService.java:3",
        resolved_path="OrderService.java",
        target_line=3,
        snippet=[],
        recent_commits=[],
    )
    java_diff = build_unified_diff(java_ctx, "NullPointerException", project_root=proj)
    assert java_diff is not None
    assert java_diff.can_apply is True
    assert "if (order == null)" in java_diff.diff_text
