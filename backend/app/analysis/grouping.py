"""Stage A: Error normalization and incident grouping."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta

from ..models import LogEvent


@dataclass
class EventGroup:
    """A cluster of related log events forming a candidate incident."""

    key: str
    events: list[LogEvent]


def group_events_into_incidents(
    events: list[LogEvent],
    window_seconds: int = 300,
) -> list[EventGroup]:
    """Group ERROR/CRITICAL (and linked INFO/WARN) events into incident clusters.

    Priority:
    1. Events sharing a non-empty `trace_id` (when at least one event is ERROR/CRITICAL).
    2. Remaining ERROR/CRITICAL events grouped by `(service_name, normalized_message)`
       within `window_seconds`.
    """
    if not events:
        return []

    groups: list[EventGroup] = []
    used_ids: set[int] = set()

    # 1. Group by trace_id
    by_trace: dict[str, list[LogEvent]] = defaultdict(list)
    for ev in events:
        if ev.trace_id and not ev.is_malformed:
            by_trace[ev.trace_id].append(ev)

    for trace_id, trace_events in by_trace.items():
        if any(e.severity in ("ERROR", "CRITICAL") for e in trace_events):
            trace_events.sort(key=lambda e: (e.timestamp or e.id, e.line_number))
            groups.append(EventGroup(key=f"trace:{trace_id}", events=trace_events))
            used_ids.update(e.id for e in trace_events)

    # 2. Group remaining ERROR/CRITICAL events by (service, normalized_message) + time window
    remaining_errors = [
        e
        for e in events
        if e.id not in used_ids and not e.is_malformed and e.severity in ("ERROR", "CRITICAL")
    ]
    remaining_errors.sort(key=lambda e: (e.timestamp.timestamp() if e.timestamp else 0.0, e.line_number))

    by_sig: dict[tuple[str, str], list[LogEvent]] = defaultdict(list)
    for ev in remaining_errors:
        by_sig[(ev.service_name, ev.normalized_message)].append(ev)

    # Merge temporal clusters that occur close together across dependent services (< 10s)
    # when they have no trace_id, so chained failures without trace_ids still correlate.
    for (svc, norm_msg), sig_events in by_sig.items():
        current_chunk: list[LogEvent] = []
        for ev in sig_events:
            if not current_chunk:
                current_chunk.append(ev)
                continue
            prev_ts = current_chunk[-1].timestamp
            if ev.timestamp and prev_ts and (ev.timestamp - prev_ts) > timedelta(seconds=window_seconds):
                groups.append(EventGroup(key=f"sig:{svc}:{len(groups)}", events=current_chunk))
                current_chunk = [ev]
            else:
                current_chunk.append(ev)
        if current_chunk:
            groups.append(EventGroup(key=f"sig:{svc}:{len(groups)}", events=current_chunk))

    return groups
