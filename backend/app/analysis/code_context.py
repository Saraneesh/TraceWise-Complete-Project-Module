"""Source-code and Git commit context resolver for file_ref stack traces."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess

from ..config import settings


@dataclass
class CodeLine:
    line_number: int
    content: str
    is_target: bool


@dataclass
class CodeContextResult:
    file_ref: str
    resolved_path: str
    target_line: int
    snippet: list[CodeLine]
    recent_commits: list[str]


def _find_safe_file(filename: str, root: Path) -> Path | None:
    """Find `filename` safely inside `root` without allowing path traversal."""
    clean_name = Path(filename).name
    if not clean_name or clean_name in (".", ".."):
        return None
    if not root.exists():
        return None
    resolved_root = root.resolve()

    # Exact alias mapping for Java demo (OrderService.java -> OrderServiceDemo.java if needed)
    candidates = [clean_name]
    if clean_name == "OrderService.java":
        candidates.append("OrderServiceDemo.java")

    skip_dirs = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}
    for target_name in candidates:
        for match in resolved_root.rglob(target_name):
            try:
                resolved = match.resolve()
                resolved.relative_to(resolved_root)
            except ValueError:
                continue
            if resolved.is_file() and not (skip_dirs & set(resolved.parts)):
                return resolved
    return None


def _get_recent_commits(file_path: Path, root: Path, limit: int = 3) -> list[str]:
    try:
        proc = subprocess.run(
            ["git", "log", f"-n{limit}", "--oneline", "--", str(file_path)],
            cwd=str(root.resolve()),
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return []
        return [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    except Exception:
        return []


def resolve_code_context(
    file_ref: str,
    context_lines: int = 4,
    project_root: str | Path | None = None,
) -> CodeContextResult | None:
    """Resolve `OrderService.java:25` into a code snippet and recent git commits."""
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

    matched: Path | None = None
    used_root: Path = settings.repo_root
    for r in roots:
        found = _find_safe_file(raw_file, r)
        if found is not None:
            matched = found
            used_root = r
            break
    if not matched:
        return None

    lines = matched.read_text(encoding="utf-8", errors="replace").splitlines()
    if target_line < 1 or target_line > len(lines):
        return None

    start = max(1, target_line - context_lines)
    end = min(len(lines), target_line + context_lines)
    snippet = [
        CodeLine(line_number=i, content=lines[i - 1], is_target=(i == target_line))
        for i in range(start, end + 1)
    ]
    rel_path = str(matched.relative_to(used_root.resolve())).replace("\\", "/")
    commits = _get_recent_commits(matched, used_root)
    return CodeContextResult(
        file_ref=file_ref,
        resolved_path=rel_path,
        target_line=target_line,
        snippet=snippet,
        recent_commits=commits,
    )
