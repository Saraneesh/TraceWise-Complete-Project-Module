"""Stage B: Windowed anomaly detection (statistical baseline + Isolation Forest)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
import math

import numpy as np
from sklearn.ensemble import IsolationForest

from ..models import LogEvent


@dataclass
class AnomalyResult:
    """Anomaly assessment per service."""

    anomalous_services: set[str]
    service_max_zscore: dict[str, float]
    method_used: str


def detect_anomalies(events: list[LogEvent], window_minutes: int = 1) -> AnomalyResult:
    """Aggregate ERROR/WARN counts by service in fixed time windows and flag spikes."""
    bucket_counts: dict[str, dict[datetime, int]] = defaultdict(lambda: defaultdict(int))

    for ev in events:
        if ev.timestamp is None or ev.is_malformed:
            continue
        if ev.severity not in ("ERROR", "CRITICAL", "WARN"):
            continue
        minute_bucket = ev.timestamp.replace(
            minute=(ev.timestamp.minute // window_minutes) * window_minutes,
            second=0,
            microsecond=0,
        )
        bucket_counts[ev.service_name][minute_bucket] += 1

    anomalous: set[str] = set()
    zscores: dict[str, float] = {}
    all_counts: list[tuple[str, int]] = []

    for service, buckets in bucket_counts.items():
        counts = list(buckets.values())
        for c in counts:
            all_counts.append((service, c))
        if not counts:
            continue
        max_c = max(counts)
        if len(counts) == 1:
            # Single window spike heuristic: >= 4 errors in 1 minute
            z = float(max_c) if max_c >= 4 else 0.0
            zscores[service] = round(z, 2)
            if max_c >= 4:
                anomalous.add(service)
            continue

        mean = sum(counts) / len(counts)
        variance = sum((c - mean) ** 2 for c in counts) / len(counts)
        std = math.sqrt(variance)
        z = (max_c - mean) / std if std > 0 else (float(max_c - mean) if max_c > mean else 0.0)
        zscores[service] = round(z, 2)
        if z >= 1.8 and max_c >= 3:
            anomalous.add(service)

    method_used = "statistical_threshold"
    if len(all_counts) >= 10:
        X = np.array([[c] for _, c in all_counts], dtype=float)
        clf = IsolationForest(contamination=0.15, random_state=42)
        preds = clf.fit_predict(X)
        for (service, count), pred in zip(all_counts, preds):
            if pred == -1 and count >= 3:
                anomalous.add(service)
        method_used = "statistical_and_isolation_forest"

    return AnomalyResult(
        anomalous_services=anomalous,
        service_max_zscore=zscores,
        method_used=method_used,
    )
