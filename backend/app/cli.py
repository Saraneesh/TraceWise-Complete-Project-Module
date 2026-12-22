"""TraceWise CLI for local log parsing, root-cause analysis, and evaluation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analysis.anomaly import detect_anomalies
from .analysis.correlation import build_dependency_map
from .analysis.explainer import generate_explanation
from .analysis.fix_advisor import build_fix_suggestion
from .analysis.grouping import group_events_into_incidents
from .analysis.scoring import score_candidates
from .models import LogEvent, RootCauseCandidate
from .parser.log_parser import parse_log_file


def _run_local_analysis(logfile: Path, as_json: bool = False) -> int:
    parsed = parse_log_file(logfile)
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

    deps_map = build_dependency_map([
        ("api-gateway", ["order-service", "auth-service"]),
        ("order-service", ["payment-service", "db-pool"]),
        ("payment-service", ["db-pool"]),
        ("db-pool", []),
    ])
    anomaly = detect_anomalies(events)
    groups = group_events_into_incidents(events)

    incidents_out = []
    for idx, g in enumerate(groups, start=1):
        scored, limitations = score_candidates(
            g.events, deps_map=deps_map, anomalous_services=anomaly.anomalous_services
        )
        exp = generate_explanation(scored, g.events, limitations)
        top = scored[0] if scored else None
        mock_cand = (
            RootCauseCandidate(
                incident_id=idx,
                event_id=top.event.id,
                service_name=top.event.service_name,
                candidate_cause=top.event.exception_type or top.event.message[:80],
                score=top.score,
                evidence_json=top.evidence,
                rank=1,
            )
            if top
            else None
        )
        fix = build_fix_suggestion(mock_cand, g.events)
        incidents_out.append({
            "incident_number": idx,
            "summary": exp.summary,
            "candidates": [
                {
                    "rank": c.rank,
                    "service": c.event.service_name,
                    "score": c.score,
                    "file_ref": c.event.file_ref,
                    "evidence": c.evidence,
                }
                for c in scored
            ],
            "fix": {
                "title": fix.title,
                "likely_cause": fix.likely_cause,
                "blast_radius_services": fix.blast_radius_services,
                "suggested_patch": fix.suggested_patch,
            },
        })

    if as_json:
        print(json.dumps({"file": str(logfile), "incidents": incidents_out}, indent=2))
        return 0

    print(f"TraceWise Analysis: {logfile} ({parsed.total_lines} lines, {len(incidents_out)} incident(s))")
    for inc in incidents_out:
        print(f"\n=== Incident #{inc['incident_number']} ===")
        print(inc["summary"])
        if inc["candidates"]:
            top = inc["candidates"][0]
            print(f"Top Root Cause: {top['service']} (score={top['score']:.2f}, ref={top['file_ref'] or 'n/a'})")
        print(f"Likely Fix: {inc['fix']['title']}")
        if inc["fix"]["blast_radius_services"]:
            print(f"Blast Radius: {', '.join(inc['fix']['blast_radius_services'])}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tracewise",
        description="TraceWise — AI Software Bug Root-Cause Assistant CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    parse_cmd = subparsers.add_parser("parse", help="Parse a log file and summarize events")
    parse_cmd.add_argument("logfile", type=Path, help="Path to the .log file")
    parse_cmd.add_argument("--json", action="store_true", help="Output structured JSON")

    analyze_cmd = subparsers.add_parser("analyze", help="Run full root-cause analysis on a log file")
    analyze_cmd.add_argument("logfile", type=Path, help="Path to the .log file")
    analyze_cmd.add_argument("--json", action="store_true", help="Output structured JSON")

    subparsers.add_parser("eval", help="Run the 30-scenario evaluation benchmark")

    args = parser.parse_args(argv)

    if args.command == "parse":
        if not args.logfile.exists():
            print(f"Error: File not found: {args.logfile}", file=sys.stderr)
            return 1
        result = parse_log_file(args.logfile)
        if args.json:
            payload = {
                "total_lines": result.total_lines,
                "parsed_count": result.parsed_count,
                "malformed_count": result.malformed_count,
                "redacted_count": result.redacted_count,
                "out_of_order_count": result.out_of_order_count,
                "severity_counts": result.severity_counts,
                "error_events": [
                    {
                        "line_number": e.line_number,
                        "timestamp": e.timestamp.isoformat() if e.timestamp else None,
                        "service": e.service,
                        "message": e.message,
                        "exception_type": e.exception_type,
                        "file_ref": e.file_ref,
                        "trace_id": e.trace_id,
                    }
                    for e in result.events
                    if e.severity in ("ERROR", "CRITICAL")
                ],
            }
            print(json.dumps(payload, indent=2))
            return 0

        print(f"Total log entries: {result.total_lines}")
        print(f"INFO: {result.severity_counts.get('INFO', 0)}")
        print(f"WARN: {result.severity_counts.get('WARN', 0)}")
        print(f"ERROR: {result.severity_counts.get('ERROR', 0)}")
        if result.malformed_count:
            print(f"MALFORMED: {result.malformed_count}")
        if result.redacted_count:
            print(f"REDACTED LINES: {result.redacted_count}")
        if result.out_of_order_count:
            print(f"OUT-OF-ORDER: {result.out_of_order_count}")

        error_events = [e for e in result.events if e.severity in ("ERROR", "CRITICAL")]
        if error_events:
            print("\nERROR EVENTS:")
            for e in error_events:
                ts_str = e.timestamp.strftime("%H:%M:%S") if e.timestamp else "??:??:??"
                print(f"{ts_str} | {e.service:<15} | {e.message}")
        return 0

    if args.command == "analyze":
        if not args.logfile.exists():
            print(f"Error: File not found: {args.logfile}", file=sys.stderr)
            return 1
        return _run_local_analysis(args.logfile, as_json=args.json)

    if args.command == "eval":
        from eval.run_eval import run_evaluation

        print(json.dumps(run_evaluation(), indent=2))
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
