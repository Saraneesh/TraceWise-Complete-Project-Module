"""Run controlled evaluation on 25 synthetic scenarios and report TraceWise metrics."""

from __future__ import annotations

import json
import time
from pathlib import Path

from backend.app.analysis.anomaly import detect_anomalies
from backend.app.analysis.correlation import build_dependency_map
from backend.app.analysis.explainer import generate_explanation
from backend.app.analysis.grouping import group_events_into_incidents
from backend.app.analysis.scoring import score_candidates
from backend.app.models import LogEvent
from backend.app.parser.log_parser import parse_log_lines
from eval.generate_dataset import build_scenarios


def run_evaluation() -> dict:
    scenarios = build_scenarios()
    deps_map = build_dependency_map([
        ("api-gateway", ["order-service", "auth-service"]),
        ("order-service", ["payment-service", "db-pool"]),
        ("payment-service", ["db-pool"]),
        ("db-pool", []),
    ])

    total_lines = 0
    parsed_ok = 0
    top1_hits = 0
    top3_hits = 0
    unseen_total = 0
    unseen_top1 = 0
    explain_total = 0
    explain_valid = 0
    spike_tp = 0
    spike_fp = 0
    spike_fn = 0

    t0 = time.perf_counter()

    for idx, sc in enumerate(scenarios, start=1):
        parsed = parse_log_lines(sc.lines)
        total_lines += parsed.total_lines
        parsed_ok += parsed.parsed_count

        events = [
            LogEvent(
                id=i,
                workspace_id=1,
                service_name=e.service,
                timestamp=e.timestamp,
                severity=e.severity,
                message=e.message,
                normalized_message=e.normalized_message,
                exception_type=e.exception_type,
                file_ref=e.file_ref,
                trace_id=e.trace_id,
                raw_line=e.raw_line,
                line_number=e.line_number,
                was_redacted=e.was_redacted,
                is_malformed=e.is_malformed,
                out_of_order=e.out_of_order,
            )
            for i, e in enumerate(parsed.events, start=1)
        ]

        anomaly = detect_anomalies(events)
        if sc.category == "error_spike":
            if sc.expected_root_service in anomaly.anomalous_services:
                spike_tp += 1
            else:
                spike_fn += 1
        elif anomaly.anomalous_services:
            spike_fp += 1

        groups = group_events_into_incidents(events)
        all_candidates = []
        for g in groups:
            scored, limitations = score_candidates(
                g.events, deps_map=deps_map, anomalous_services=anomaly.anomalous_services
            )
            all_candidates.extend(scored)
            exp = generate_explanation(scored, g.events, limitations)
            valid_ids = {ev.id for ev in g.events}
            explain_total += 1
            if exp.cited_event_ids and all(cid in valid_ids for cid in exp.cited_event_ids):
                explain_valid += 1

        all_candidates.sort(key=lambda c: -c.score)
        top_services = [c.event.service_name for c in all_candidates]
        is_top1 = bool(top_services and top_services[0] == sc.expected_root_service)
        if is_top1:
            top1_hits += 1
        if sc.category.startswith("unseen_"):
            unseen_total += 1
            if is_top1:
                unseen_top1 += 1
        if sc.expected_root_service in top_services[:3]:
            top3_hits += 1

    elapsed_ms = (time.perf_counter() - t0) * 1000
    n = len(scenarios)
    precision = spike_tp / (spike_tp + spike_fp) if (spike_tp + spike_fp) else 1.0
    recall = spike_tp / (spike_tp + spike_fn) if (spike_tp + spike_fn) else 1.0

    report = {
        "scenarios_evaluated": n,
        "unseen_scenarios": unseen_total,
        "total_log_lines": total_lines,
        "parsing_accuracy": round(parsed_ok / total_lines, 4),
        "root_cause_top1_accuracy": round(top1_hits / n, 4),
        "unseen_top1_accuracy": round(unseen_top1 / unseen_total, 4) if unseen_total else 0.0,
        "root_cause_top3_accuracy": round(top3_hits / n, 4),
        "anomaly_precision": round(precision, 4),
        "anomaly_recall": round(recall, 4),
        "explainability_coverage": round(explain_valid / explain_total, 4) if explain_total else 0.0,
        "processing_time_ms": round(elapsed_ms, 2),
    }
    return report


if __name__ == "__main__":
    metrics = run_evaluation()
    out_path = Path(__file__).resolve().parent / "eval_report.json"
    out_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
