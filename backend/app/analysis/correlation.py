"""Service dependency graph correlation helpers."""

from __future__ import annotations

from collections import deque


def build_dependency_map(services: list[tuple[str, list[str]]]) -> dict[str, list[str]]:
    """Return mapping: service_name -> list of upstream services it depends on."""
    return {name: list(deps) for name, deps in services}


def is_upstream(
    candidate_service: str,
    downstream_service: str,
    deps_map: dict[str, list[str]],
) -> bool:
    """Return True if `downstream_service` directly or transitively depends on `candidate_service`."""
    if candidate_service == downstream_service:
        return False

    visited: set[str] = set()
    queue: deque[str] = deque(deps_map.get(downstream_service, []))
    while queue:
        dep = queue.popleft()
        if dep == candidate_service:
            return True
        if dep not in visited:
            visited.add(dep)
            for next_dep in deps_map.get(dep, []):
                queue.append(next_dep)
    return False


def find_upstream_services(
    service_name: str,
    incident_services: set[str],
    deps_map: dict[str, list[str]],
) -> list[str]:
    """Return which services in the incident depend on `service_name`."""
    return [
        other
        for other in sorted(incident_services)
        if other != service_name and is_upstream(service_name, other, deps_map)
    ]
