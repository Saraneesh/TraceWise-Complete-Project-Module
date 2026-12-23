"""Unified diff generator and safe local patch applier with automatic .bak backups."""

from __future__ import annotations

from dataclasses import dataclass
import difflib
from pathlib import Path
import re

from .code_context import CodeContextResult, _find_safe_file
from ..config import settings

_DOT_ACCESS_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\.[A-Za-z_][A-Za-z0-9_]*")
_DIV_RE = re.compile(r"/\s*([A-Za-z_][A-Za-z0-9_]*)")
_KEY_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\[(['\"][^'\"]+['\"])\]")


@dataclass
class UnifiedDiffResult:
    file_path: str
    target_line: int
    diff_text: str
    can_apply: bool
    summary: str


@dataclass
class ApplyPatchResult:
    applied: bool
    file_path: str
    backup_path: str
    diff_text: str
    message: str


def _compute_patched_lines(
    lines: list[str],
    target_line: int,
    exc_type: str,
    file_path: str,
) -> tuple[list[str], str] | None:
    """Compute a minimal, syntactically valid replacement around `target_line`."""
    if target_line < 1 or target_line > len(lines):
        return None
    orig = lines[target_line - 1]
    indent = orig[: len(orig) - len(orig.lstrip(" \t"))]
    stripped = orig.strip()
    exc_low = exc_type.lower()
    is_py = file_path.endswith(".py")
    is_java = file_path.endswith(".java")

    new_chunk: list[str] | None = None
    summary = ""

    if "zerodivision" in exc_low and is_py:
        m = _DIV_RE.search(stripped)
        denom = m.group(1) if m else "divisor"
        new_chunk = [
            f"{indent}if {denom} == 0:",
            f"{indent}    return 0.0",
            orig,
        ]
        summary = f"Guard `{denom} == 0` before division on line {target_line}"
    elif "keyerror" in exc_low and is_py:
        m = _KEY_RE.search(stripped)
        if m:
            dname, kname = m.group(1), m.group(2)
            replaced = stripped.replace(f"{dname}[{kname}]", f"{dname}.get({kname})")
            new_chunk = [f"{indent}{replaced}"]
            summary = f"Replace direct lookup `{dname}[{kname}]` with safe `.get({kname})`"
    elif ("attributeerror" in exc_low or "typeerror" in exc_low) and is_py:
        m = _DOT_ACCESS_RE.search(stripped)
        var = m.group(1) if m else None
        if var:
            new_chunk = [
                f"{indent}if {var} is None:",
                f'{indent}    raise ValueError("{var} must not be None")',
                orig,
            ]
            summary = f"Add None-guard for `{var}` before attribute access on line {target_line}"
    elif "nullpointer" in exc_low and is_java:
        m = _DOT_ACCESS_RE.search(stripped)
        var = m.group(1) if m else None
        if var:
            new_chunk = [
                f"{indent}if ({var} == null) {{",
                f'{indent}    throw new IllegalStateException("{var} must not be null");',
                f"{indent}}}",
                orig,
            ]
            summary = f"Add null-guard for `{var}` before dereferencing on line {target_line}"

    if new_chunk is None:
        return None

    updated = lines[: target_line - 1] + new_chunk + lines[target_line:]
    return updated, summary


def _resolve_target_file(file_ref: str, project_root: str | Path | None) -> tuple[Path, int, str] | None:
    if ":" not in file_ref:
        return None
    raw_file, raw_line = file_ref.rsplit(":", 1)
    try:
        target_line = int(raw_line)
    except ValueError:
        return None

    roots: list[Path] = []
    if project_root:
        roots.append(Path(project_root))
    roots.append(settings.repo_root)

    for r in roots:
        found = _find_safe_file(raw_file, r)
        if found is not None:
            rel = str(found.relative_to(r.resolve())).replace("\\", "/")
            return found, target_line, rel
    return None


def build_unified_diff(
    ctx: CodeContextResult | None,
    exc_type: str,
    project_root: str | Path | None = None,
) -> UnifiedDiffResult | None:
    """Build a Git-style unified diff for the resolved failing source file."""
    if not ctx:
        return None
    resolved = _resolve_target_file(ctx.file_ref, project_root)
    if not resolved:
        return None
    fpath, target_line, rel = resolved
    orig_lines = fpath.read_text(encoding="utf-8", errors="replace").splitlines()
    patched = _compute_patched_lines(orig_lines, target_line, exc_type, rel)
    if not patched:
        return UnifiedDiffResult(
            file_path=rel,
            target_line=target_line,
            diff_text="",
            can_apply=False,
            summary=f"Manual inspection recommended at {rel}:{target_line}",
        )

    new_lines, summary = patched
    diff_lines = list(
        difflib.unified_diff(
            orig_lines,
            new_lines,
            fromfile=f"a/{rel}",
            tofile=f"b/{rel}",
            lineterm="",
            n=2,
        )
    )
    return UnifiedDiffResult(
        file_path=rel,
        target_line=target_line,
        diff_text="\n".join(diff_lines),
        can_apply=bool(diff_lines),
        summary=summary,
    )


def apply_unified_fix(
    file_ref: str,
    exc_type: str,
    project_root: str | Path | None = None,
) -> ApplyPatchResult:
    """Safely apply the generated fix to the local source file after creating a `.tracewise.bak` backup."""
    resolved = _resolve_target_file(file_ref, project_root)
    if not resolved:
        raise FileNotFoundError(f"Could not safely resolve source file for {file_ref}")

    fpath, target_line, rel = resolved
    orig_text = fpath.read_text(encoding="utf-8", errors="replace")
    orig_lines = orig_text.splitlines()
    patched = _compute_patched_lines(orig_lines, target_line, exc_type, rel)
    if not patched:
        raise ValueError(f"No automatic patch available for {exc_type} at {rel}:{target_line}")

    new_lines, summary = patched
    backup_path = fpath.with_suffix(fpath.suffix + ".tracewise.bak")
    backup_path.write_text(orig_text, encoding="utf-8")

    ending = "\n" if orig_text.endswith("\n") else ""
    fpath.write_text("\n".join(new_lines) + ending, encoding="utf-8")

    diff_lines = list(
        difflib.unified_diff(
            orig_lines,
            new_lines,
            fromfile=f"a/{rel}",
            tofile=f"b/{rel}",
            lineterm="",
            n=2,
        )
    )
    return ApplyPatchResult(
        applied=True,
        file_path=rel,
        backup_path=str(backup_path),
        diff_text="\n".join(diff_lines),
        message=f"Applied fix ({summary}). Backup saved to {backup_path.name}.",
    )
