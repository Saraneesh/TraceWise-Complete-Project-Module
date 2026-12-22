"""Unit tests for Phase 1 log parser, redactor, and normalizer."""

from pathlib import Path

from backend.app.parser.log_parser import parse_log_file, parse_log_lines
from backend.app.parser.normalizer import normalize_message
from backend.app.parser.redactor import redact_secrets

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


def test_parse_sample_log():
    result = parse_log_file(SAMPLES_DIR / "sample.log")
    assert result.total_lines == 6
    assert result.parsed_count == 6
    assert result.malformed_count == 0
    assert result.severity_counts["INFO"] == 3
    assert result.severity_counts["WARN"] == 0
    assert result.severity_counts["ERROR"] == 3

    last = result.events[-1]
    assert last.line_number == 6
    assert last.service == "order-service"
    assert last.exception_type == "NullPointerException"
    assert last.file_ref == "OrderService.java:25"


def test_parse_chain_extracts_trace_id():
    result = parse_log_file(SAMPLES_DIR / "sample_chain.log")
    assert result.total_lines == 6
    assert all(e.trace_id == "trace-abc-123" for e in result.events)


def test_parse_malformed_does_not_crash():
    result = parse_log_file(SAMPLES_DIR / "sample_malformed.log")
    assert result.total_lines == 6
    assert result.malformed_count == 2
    malformed = [e for e in result.events if e.is_malformed]
    assert malformed[0].line_number == 2
    assert "malformed log line" in malformed[0].raw_line


def test_secret_redaction():
    result = parse_log_file(SAMPLES_DIR / "sample_secrets.log")
    assert result.redacted_count == 4
    joined = "\n".join(e.raw_line for e in result.events)
    assert "SuperSecret123!" not in joined
    assert "alice@example.com" not in joined
    assert "ghp_1234567890" not in joined
    assert "[REDACTED]" in joined
    assert "[REDACTED_EMAIL]" in joined


def test_json_logs():
    result = parse_log_file(SAMPLES_DIR / "sample_json.log")
    assert result.total_lines == 3
    assert result.parsed_count == 3
    assert result.events[1].exception_type == "TimeoutError"
    assert result.events[1].trace_id == "trace-json-1"


def test_out_of_order_detection():
    result = parse_log_file(SAMPLES_DIR / "sample_out_of_order.log")
    assert result.out_of_order_count == 1
    assert result.events[1].out_of_order is True


def test_normalize_message():
    msg = "Payment failed for order 4812 from 192.168.1.5 trace_id=trace-abc-123"
    assert normalize_message(msg) == "Payment failed for order <NUM> from <IP>"


def test_redact_secrets_direct():
    text, changed = redact_secrets("Connecting with password=mysecret")
    assert changed is True
    assert "mysecret" not in text
