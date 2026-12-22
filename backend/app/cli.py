"""TraceWise CLI for quick local log parsing and inspection."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .parser.log_parser import parse_log_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tracewise",
        description="TraceWise — AI Software Bug Root-Cause Assistant CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    parse_cmd = subparsers.add_parser("parse", help="Parse a log file and summarize events")
    parse_cmd.add_argument("logfile", type=Path, help="Path to the .log file")
    parse_cmd.add_argument("--json", action="store_true", help="Output structured JSON")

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

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
