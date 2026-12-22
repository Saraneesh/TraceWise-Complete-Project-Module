"""Code-aware fix-suggestion and cascade blast-radius analyzer."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import TYPE_CHECKING

import httpx

from ..config import settings
from .code_context import CodeContextResult

if TYPE_CHECKING:
    from ..models import LogEvent, RootCauseCandidate


@dataclass
class FixSuggestion:
    title: str
    root_service: str
    exception_type: str
    file_ref: str | None
    likely_cause: str
    suggested_patch: str
    verification_steps: list[str]
    blast_radius_services: list[str]
    downstream_error_count: int


_DOT_ACCESS_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\.[A-Za-z_][A-Za-z0-9_]*")
_DIV_RE = re.compile(r"/\s*([A-Za-z_][A-Za-z0-9_]*)")
_KEY_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\[(['\"][^'\"]+['\"])\]")


def _try_llm_fix(
    exc_type: str,
    root_svc: str,
    message: str,
    ctx: CodeContextResult | None,
    downstream: list[str],
) -> tuple[str, str, list[str]] | None:
    if not settings.openai_api_key:
        return None
    snippet_txt = (
        "\n".join(f"{'>' if ln.is_target else ' '} {ln.line_number}: {ln.content}" for ln in ctx.snippet)
        if ctx
        else "No local source file resolved."
    )
    prompt = {
        "root_service": root_svc,
        "exception_type": exc_type,
        "error_message": message[:300],
        "file_path": ctx.resolved_path if ctx else None,
        "target_line": ctx.target_line if ctx else None,
        "code_snippet": snippet_txt,
        "downstream_services": downstream,
    }
    try:
        resp = httpx.post(
            f"{settings.openai_base_url.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.openai_model,
                "temperature": 0.15,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are TraceWise, a senior debugging assistant. Inspect the failing line and "
                            "error message. Return JSON with keys: likely_cause (1-2 plain sentences), "
                            "suggested_patch (concrete code fix using the exact variable/file names), "
                            "verification_steps (list of 2 short verification checks)."
                        ),
                    },
                    {"role": "user", "content": json.dumps(prompt)},
                ],
            },
            timeout=12.0,
        )
        resp.raise_for_status()
        parsed = json.loads(resp.json()["choices"][0]["message"]["content"])
        cause = str(parsed.get("likely_cause", "")).strip()
        patch = str(parsed.get("suggested_patch", "")).strip()
        steps = [str(s) for s in parsed.get("verification_steps", []) if str(s).strip()]
        if cause and patch:
            return cause, patch, steps or ["Run tests around the patched file."]
    except Exception:
        return None
    return None


def _build_code_aware_patch(
    exc_type: str,
    root_svc: str,
    message: str,
    ctx: CodeContextResult | None,
) -> tuple[str, str, list[str]]:
    target_line = ""
    if ctx:
        found = next((ln.content.strip() for ln in ctx.snippet if ln.is_target), "")
        target_line = found
    loc = f"{ctx.resolved_path}:{ctx.target_line}" if ctx else root_svc
    exc_low = exc_type.lower()

    if "nullpointer" in exc_low or "attributeerror" in exc_low or "typeerror" in exc_low:
        m = _DOT_ACCESS_RE.search(target_line)
        var = m.group(1) if m else "value"
        if ctx and ctx.resolved_path.endswith(".py"):
            return (
                f"`{var}` was `None` when executing `{target_line or loc}`.",
                f"# Fix in {loc} — guard `{var}` before accessing attributes:\n"
                f"if {var} is None:\n"
                f"    raise ValueError(\"{var} is required in {root_svc}\")\n"
                f"{target_line}",
                [f"Add unit test passing `{var}=None` to `{loc}`.", "Re-run the failing request and confirm clean 400/503 handling."],
            )
        return (
            f"`{var}` was null at `{loc}` when executing `{target_line or 'member access'}`.",
            f"// Fix in {loc} — null-check `{var}` before dereferencing:\n"
            f"if ({var} == null) {{\n"
            f"    throw new IllegalStateException(\"{var} missing in {root_svc}\");\n"
            f"}}\n"
            f"{target_line}",
            [f"Add null-input test for `{var}` in `{loc}`.", "Verify downstream callers receive a clean error instead of an unhandled crash."],
        )

    if "zerodivision" in exc_low:
        m = _DIV_RE.search(target_line)
        denom = m.group(1) if m else "divisor"
        return (
            f"Division by zero at `{loc}` because `{denom}` evaluated to `0`.",
            f"# Fix in {loc} — guard `{denom}` before dividing:\n"
            f"if {denom} == 0:\n"
            f"    return 0.0\n"
            f"{target_line}",
            [f"Test `{loc}` with `{denom}=0`.", "Verify metrics/calculations return fallback safely."],
        )

    if "keyerror" in exc_low:
        m = _KEY_RE.search(target_line)
        dict_name = m.group(1) if m else "payload"
        key_name = m.group(2) if m else "'key'"
        return (
            f"Missing dictionary key {key_name} in `{dict_name}` at `{loc}`.",
            f"# Fix in {loc} — use `.get()` with validation or default:\n"
            f"value = {dict_name}.get({key_name})\n"
            f"if value is None:\n"
            f"    raise ValueError(f\"Missing required key {key_name}\")",
            [f"Validate input schema before accessing `{dict_name}[{key_name}]`.", "Add test with missing optional fields."],
        )

    if "timeout" in exc_low or "connection" in exc_low:
        return (
            f"`{root_svc}` timed out or lost connection ({message[:120]}).",
            f"// Configure bounded timeout + retries in {loc}:\n"
            f"// 1. Set connectTimeout <= 2s, readTimeout <= 3s\n"
            f"// 2. Retry transient failures with backoff & circuit breaker\n"
            f"{target_line or '// Wrap external call with timeout & fallback'}",
            [f"Check target host/port latency from `{root_svc}`.", "Verify timeout triggers clean fallback instead of cascading 502s."],
        )

    if "sql" in exc_low:
        return (
            f"Database query or connection pool failed in `{root_svc}` ({message[:120]}).",
            f"# Tune connection pool & query timeout in {loc}:\n"
            f"pool_size = 20\n"
            f"pool_timeout = 3\n"
            f"# Ensure DB session closes inside `with` / `try..finally`",
            ["Check for unclosed DB sessions or missing indexes.", "Re-run load/integration test."],
        )

    return (
        f"`{root_svc}` failed with `{exc_type}` at `{loc}`: {message[:120]}",
        f"# Fix around {loc}:\n"
        f"# Inspect failing statement: {target_line or message[:100]}\n"
        f"try:\n"
        f"    {target_line or 'run_operation()'}\n"
        f"except {exc_type} as exc:\n"
        f"    logger.error('Handled %s: %s', type(exc).__name__, exc)",
        [f"Inspect `{loc}` and reproduce with the failing input.", "Add a regression test for this exception."],
    )


def build_fix_suggestion(
    top_candidate: RootCauseCandidate | None,
    events: list[LogEvent],
    code_contexts: list[CodeContextResult] | None = None,
) -> FixSuggestion:
    """Generate a code-aware fix patch, blast-radius summary, and verification checklist."""
    error_events = [e for e in events if e.severity in ("ERROR", "CRITICAL")]
    root_svc = top_candidate.service_name if top_candidate else (error_events[0].service_name if error_events else "unknown")

    top_event = next((e for e in events if top_candidate and e.id == top_candidate.event_id), None)
    if top_event is None and error_events:
        top_event = error_events[0]

    exc_type = (top_event.exception_type if top_event else None) or "RuntimeError"
    file_ref = top_event.file_ref if top_event else None
    message = top_event.message if top_event else ""

    downstream_services = sorted({e.service_name for e in error_events if e.service_name != root_svc})
    downstream_errors = sum(1 for e in error_events if e.service_name != root_svc)

    ctx = None
    if code_contexts:
        ctx = next((c for c in code_contexts if file_ref and c.file_ref == file_ref), code_contexts[0])

    llm_fix = _try_llm_fix(exc_type, root_svc, message, ctx, downstream_services)
    if llm_fix is not None:
        likely_cause, patch, steps = llm_fix
    else:
        likely_cause, patch, steps = _build_code_aware_patch(exc_type, root_svc, message, ctx)

    return FixSuggestion(
        title=f"Fix {exc_type} in {root_svc}",
        root_service=root_svc,
        exception_type=exc_type,
        file_ref=file_ref,
        likely_cause=likely_cause,
        suggested_patch=patch,
        verification_steps=steps,
        blast_radius_services=downstream_services,
        downstream_error_count=downstream_errors,
    )
