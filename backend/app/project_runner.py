"""Safe project entrypoint discovery and command execution for catching live errors."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shlex
import subprocess
import sys

_SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "uploads_storage"}
_ALLOWED_EXECUTABLES = {"python", "python3", "pytest", "java", "javac", "node", "npm"}


@dataclass
class RunnableTarget:
    label: str
    kind: str  # python | java | node | pytest
    command: str
    rel_path: str


@dataclass
class RunExecutionResult:
    command: str
    exit_code: int
    stdout: str
    stderr: str
    combined_log: str
    timed_out: bool = False


def discover_runnable_targets(project_path: str, limit: int = 10) -> list[RunnableTarget]:
    """Discover safe runnable Python, Java, Node, or pytest targets inside `project_path`."""
    if not project_path:
        return []
    root = Path(project_path)
    if not root.exists() or not root.is_dir():
        return []
    resolved_root = root.resolve()
    targets: list[RunnableTarget] = []

    if (resolved_root / "tests").is_dir():
        targets.append(
            RunnableTarget(label="Run pytest suite", kind="pytest", command="python -m pytest tests/ -q", rel_path="tests/")
        )

    for py_file in sorted(resolved_root.rglob("*.py")):
        if _SKIP_DIRS & set(py_file.parts):
            continue
        try:
            text = py_file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if 'if __name__ == "__main__"' in text or "if __name__ == '__main__'" in text:
            rel = str(py_file.relative_to(resolved_root)).replace("\\", "/")
            if rel.startswith("tests/"):
                continue
            targets.append(
                RunnableTarget(label=f"Python: {rel}", kind="python", command=f"python {rel}", rel_path=rel)
            )
            if len(targets) >= limit:
                return targets

    for java_file in sorted(resolved_root.rglob("*.java")):
        if _SKIP_DIRS & set(java_file.parts):
            continue
        try:
            text = java_file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "static void main(" in text:
            rel = str(java_file.relative_to(resolved_root)).replace("\\", "/")
            cls_name = java_file.stem
            targets.append(
                RunnableTarget(label=f"Java: {rel}", kind="java", command=f"java {rel}", rel_path=rel if rel else cls_name)
            )
            if len(targets) >= limit:
                return targets

    for js_file in sorted(resolved_root.rglob("*.js")):
        if _SKIP_DIRS & set(js_file.parts):
            continue
        rel = str(js_file.relative_to(resolved_root)).replace("\\", "/")
        targets.append(RunnableTarget(label=f"Node: {rel}", kind="node", command=f"node {rel}", rel_path=rel))
        if len(targets) >= limit:
            return targets

    return targets


def run_safe_project_command(project_path: str, command: str, timeout_seconds: int = 15) -> RunExecutionResult:
    """Execute an allowlisted command inside `project_path` with `shell=False` and timeout."""
    root = Path(project_path)
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Project directory does not exist: {project_path}")

    parts = shlex.split(command.strip(), posix=(sys.platform != "win32"))
    if not parts:
        raise ValueError("Empty command")

    exe = Path(parts[0]).name.lower()
    if exe.endswith(".exe"):
        exe = exe[:-4]
    if exe not in _ALLOWED_EXECUTABLES:
        raise ValueError(
            f"Executable '{parts[0]}' is not allowlisted. Allowed: {sorted(_ALLOWED_EXECUTABLES)}"
        )

    # Normalize `python` -> current interpreter so virtualenvs & Windows Store aliases never break
    if exe in ("python", "python3"):
        parts[0] = sys.executable

    # Support running single-file `.java` directly (`java path/to/File.java` works on JDK 11+)
    resolved_root = str(root.resolve())
    try:
        proc = subprocess.run(
            parts,
            cwd=resolved_root,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            shell=False,
            check=False,
        )
        combined = "\n".join(x for x in (proc.stdout.strip(), proc.stderr.strip()) if x)
        return RunExecutionResult(
            command=command,
            exit_code=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            combined_log=combined,
            timed_out=False,
        )
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        err = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        combined = "\n".join(x for x in (out.strip(), err.strip(), f"TimeoutError: Command exceeded {timeout_seconds}s") if x)
        return RunExecutionResult(
            command=command,
            exit_code=124,
            stdout=out,
            stderr=err,
            combined_log=combined,
            timed_out=True,
        )
