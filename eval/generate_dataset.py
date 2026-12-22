"""Generate 25 controlled synthetic incident scenarios for TraceWise evaluation."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


@dataclass
class EvalScenario:
    id: str
    category: str
    description: str
    expected_root_service: str
    expected_root_exception: str
    lines: list[str]


def build_scenarios() -> list[EvalScenario]:
    base = datetime(2026, 12, 22, 10, 0, 0, tzinfo=timezone.utc)
    scenarios: list[EvalScenario] = []

    def ts(sec: int) -> str:
        return (base + timedelta(seconds=sec)).strftime("%Y-%m-%d %H:%M:%S")

    # 1-8: Chained microservice failures with trace_id
    for i in range(1, 9):
        tid = f"trace-chain-{i}"
        scenarios.append(
            EvalScenario(
                id=f"chain-{i:02d}",
                category="chained_failure",
                description="Payment timeout causes downstream order-service and api-gateway failure",
                expected_root_service="payment-service",
                expected_root_exception="TimeoutError",
                lines=[
                    f"{ts(0)} INFO api-gateway Request started trace_id={tid}",
                    f"{ts(1)} INFO order-service Submitting payment trace_id={tid}",
                    f"{ts(3)} ERROR payment-service TimeoutError: Gateway timeout after 3000ms trace_id={tid}",
                    f"{ts(4)} ERROR order-service OrderFailedException: Payment failed at OrderService.java:42 trace_id={tid}",
                    f"{ts(5)} ERROR api-gateway GatewayError: Upstream 502 from order-service trace_id={tid}",
                ],
            )
        )

    # 9-14: DB pool exhaustion -> payment-service -> order-service
    for i in range(1, 7):
        tid = f"trace-db-{i}"
        scenarios.append(
            EvalScenario(
                id=f"db-chain-{i:02d}",
                category="db_cascade",
                description="DB pool exhaustion cascades to payment and order services",
                expected_root_service="db-pool",
                expected_root_exception="SQLException",
                lines=[
                    f"{ts(1)} ERROR db-pool SQLException: Connection pool exhausted trace_id={tid}",
                    f"{ts(2)} ERROR payment-service PaymentException: DB unavailable trace_id={tid}",
                    f"{ts(3)} ERROR order-service OrderException: Could not persist order trace_id={tid}",
                ],
            )
        )

    # 15-19: Single service NullPointerException / ValueError
    for i in range(1, 6):
        scenarios.append(
            EvalScenario(
                id=f"single-{i:02d}",
                category="single_failure",
                description="Single NullPointerException in order-service",
                expected_root_service="order-service",
                expected_root_exception="NullPointerException",
                lines=[
                    f"{ts(0)} INFO auth-service User logged in",
                    f"{ts(2)} ERROR order-service NullPointerException in OrderService.java:25",
                ],
            )
        )

    # 20-22: Missing trace_id (rely on temporal order + dependency graph)
    for i in range(1, 4):
        scenarios.append(
            EvalScenario(
                id=f"notrace-{i:02d}",
                category="missing_trace_id",
                description="Payment timeout followed by order failure without trace_id",
                expected_root_service="payment-service",
                expected_root_exception="TimeoutError",
                lines=[
                    f"{ts(10)} ERROR payment-service TimeoutError: Payment gateway timed out",
                    f"{ts(11)} ERROR order-service OrderException: Checkout aborted",
                ],
            )
        )

    # 23-25: Sudden error spike (anomaly detection) + noisy INFO logs
    for i in range(1, 4):
        lines = [f"{ts(k)} INFO auth-service Health check OK" for k in range(0, 6)]
        for k in range(6, 12):
            lines.append(f"{ts(k)} ERROR db-pool TimeoutError: Query exceeded 5000ms")
        scenarios.append(
            EvalScenario(
                id=f"spike-{i:02d}",
                category="error_spike",
                description="Sudden error spike in db-pool amidst noisy INFO logs",
                expected_root_service="db-pool",
                expected_root_exception="TimeoutError",
                lines=lines,
            )
        )

    return scenarios


def main() -> None:
    out_dir = Path(__file__).resolve().parent / "scenarios"
    out_dir.mkdir(parents=True, exist_ok=True)
    scenarios = build_scenarios()
    out_file = out_dir / "dataset.json"
    out_file.write_text(json.dumps([asdict(s) for s in scenarios], indent=2), encoding="utf-8")
    print(f"Generated {len(scenarios)} evaluation scenarios at {out_file}")


if __name__ == "__main__":
    main()
