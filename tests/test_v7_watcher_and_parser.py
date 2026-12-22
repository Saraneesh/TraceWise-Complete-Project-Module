"""Tests for TraceWise v7.0: real Python/Spring/Node parser, live folder watcher, and code-aware fixes."""

from pathlib import Path
from fastapi.testclient import TestClient

from backend.app.database import Base, engine
from backend.app.main import app
from backend.app.parser.log_parser import parse_log_lines


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_parse_real_python_traceback_and_spring_boot():
    lines = [
        "2026-12-22 10:30:01.123 ERROR 4321 --- [main] c.e.OrderService : Order failed trace_id=t-sb-1",
        "Traceback (most recent call last):",
        '  File "/app/billing.py", line 3, in calc_avg',
        "    return total / item_count",
        "ZeroDivisionError: division by zero",
    ]
    res = parse_log_lines(lines)
    assert res.malformed_count == 0
    spring_ev = res.events[0]
    assert spring_ev.service == "OrderService"
    assert spring_ev.trace_id == "t-sb-1"

    py_err = res.events[-1]
    assert py_err.exception_type == "ZeroDivisionError"
    assert py_err.file_ref == "billing.py:3"


def test_live_project_watcher_and_code_aware_fix(tmp_path: Path):
    # Create a real temporary user project with a buggy Python file and a log file
    proj = tmp_path / "my_shop_app"
    proj.mkdir()
    src_file = proj / "billing.py"
    src_file.write_text(
        "def calc_avg(total, item_count):\n"
        "    # compute average\n"
        "    return total / item_count\n",
        encoding="utf-8",
    )
    log_file = proj / "app.log"
    log_file.write_text(
        "Traceback (most recent call last):\n"
        f'  File "{src_file}", line 3, in calc_avg\n'
        "    return total / item_count\n"
        "ZeroDivisionError: division by zero\n",
        encoding="utf-8",
    )

    with TestClient(app) as client:
        wres = client.post(
            "/api/v1/workspaces/1/watcher",
            json={"project_path": str(proj), "log_file_path": "", "is_active": True},
        )
        assert wres.status_code == 200
        wdata = wres.json()
        assert str(log_file) in wdata["discovered_logs"]
        assert wdata["events_ingested"] >= 4

        incs = client.get("/api/v1/incidents?workspace_id=1").json()
        assert len(incs) == 1
        inc_id = incs[0]["id"]

        # Rescanning unchanged file must not create duplicate incidents
        rescan = client.post("/api/v1/workspaces/1/watcher/scan").json()
        assert rescan["new_events"] == 0
        assert rescan["incidents_created"] == 0
        assert len(client.get("/api/v1/incidents?workspace_id=1").json()) == 1

        ctx = client.get(f"/api/v1/incidents/{inc_id}/code-context").json()
        assert len(ctx) == 1
        assert ctx[0]["resolved_path"] == "billing.py"
        assert ctx[0]["target_line"] == 3

        fix = client.get(f"/api/v1/incidents/{inc_id}/fix-suggestions").json()
        # Verify the fix references the REAL variable name `item_count` from billing.py!
        assert "item_count" in fix["likely_cause"]
        assert "if item_count == 0:" in fix["suggested_patch"]


def test_ai_config_endpoint():
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/workspaces/1/ai-config",
            json={
                "api_key": "",
                "base_url": "http://localhost:11434/v1",
                "model": "qwen2.5-coder:7b",
            },
        )
        assert res.status_code == 200
        assert res.json()["configured"] is False
        assert res.json()["model"] == "qwen2.5-coder:7b"
