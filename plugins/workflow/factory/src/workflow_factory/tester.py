"""Deterministic test step: the orchestrator runs the suite, without relying on the agent."""

from __future__ import annotations

import json
import os
import shlex
import signal
import subprocess
import time
from pathlib import Path

from .models import TestRun

TAIL_CHARS = 4000
MAX_LOG_BYTES = 5_000_000  # past this, the log is rotated to <name>.1 before the next run


def detect_command(repo: Path, stack: str, project: str = ".") -> str | None:
    """Test command of the project for the stack, or None when there is no way to tell.

    `project` is the folder of the project in a monorepo: the command is looked up there and, when
    it is not the root, runs from there (`cd apps/api && ./mvnw test`), so it works from the
    repository root, from a worktree and from the integration branch alike.
    """
    command = _detect_in(repo / project, stack)
    if command and project != ".":
        return f"cd {shlex.quote(project)} && {command}"
    return command


def detect_validations(repo: Path, stack: str, project: str = ".") -> list[str]:
    """Checks a project configures besides its tests: lint, types, build. Only what the project
    already declares; nothing is invented. They are suggestions for `projects.<folder>.validate`."""
    folder = repo / project
    prefix = f"cd {shlex.quote(project)} && " if project != "." else ""
    out: list[str] = []
    if stack in ("node", "nextjs", "react", "angular"):
        try:
            scripts = json.loads((folder / "package.json").read_text()).get("scripts", {})
        except (OSError, ValueError):
            scripts = {}
        run = "pnpm" if (folder / "pnpm-lock.yaml").exists() else "yarn" if (folder / "yarn.lock").exists() else "npm run"
        for name in ("lint", "typecheck", "type-check", "build"):
            if name in scripts:
                out.append(f"{run} {name}")
                if name == "typecheck":
                    break
    elif stack == "python":
        text = (folder / "pyproject.toml").read_text() if (folder / "pyproject.toml").exists() else ""
        if "[tool.ruff" in text or (folder / "ruff.toml").exists():
            out.append("ruff check .")
        if "[tool.mypy" in text or (folder / "mypy.ini").exists():
            out.append("mypy .")
    elif stack == "go":
        out.append("go vet ./...")
    elif stack == "rust":
        out.append("cargo check")
    elif stack == "dotnet":
        out.append("dotnet build")
    elif stack == "ruby" and (folder / ".rubocop.yml").exists():
        out.append("bundle exec rubocop")
    elif stack == "php" and any(list(folder.glob(n)) for n in ("phpstan.neon", "phpstan.neon.dist")):
        out.append("vendor/bin/phpstan analyse")
    elif stack == "java" and (folder / "pom.xml").exists():
        out.append("./mvnw -B -DskipTests verify" if (folder / "mvnw").exists() else "mvn -B -DskipTests verify")
    return [prefix + c for c in out]


def _detect_in(repo: Path, stack: str) -> str | None:
    if stack == "java":
        if (repo / "pom.xml").exists():
            return "./mvnw test" if (repo / "mvnw").exists() else "mvn test"
        if list(repo.glob("build.gradle*")):
            return "./gradlew test" if (repo / "gradlew").exists() else "gradle test"
        return None
    if stack == "ruby":
        if (repo / ".rspec").exists() or (repo / "spec").is_dir():
            return "bundle exec rspec"
        if (repo / "bin" / "rails").exists() and (repo / "test").is_dir():
            return "bin/rails test"
        return "bundle exec rake test" if (repo / "test").is_dir() else None
    if stack == "php":
        try:
            scripts = json.loads((repo / "composer.json").read_text()).get("scripts", {})
        except (OSError, ValueError):
            scripts = {}
        if "test" in scripts:
            return "composer test"
        has_config = (repo / "phpunit.xml").exists() or (repo / "phpunit.xml.dist").exists()
        return "vendor/bin/phpunit" if has_config or (repo / "vendor" / "bin" / "phpunit").exists() else None
    if stack == "go":
        return "go test ./..." if (repo / "go.mod").exists() else None
    if stack == "rust":
        return "cargo test" if (repo / "Cargo.toml").exists() else None
    if stack == "dotnet":
        return "dotnet test"
    if stack in ("node", "nextjs", "react", "angular"):
        try:
            scripts = json.loads((repo / "package.json").read_text()).get("scripts", {})
        except (OSError, ValueError):
            return None
        if "test" not in scripts:
            return None
        if (repo / "pnpm-lock.yaml").exists():
            return "pnpm test"
        if (repo / "yarn.lock").exists():
            return "yarn test"
        return "npm test"
    if stack == "python":
        pyproject = repo / "pyproject.toml"
        text = pyproject.read_text() if pyproject.exists() else ""
        uses_uv = (repo / "uv.lock").exists() or "[tool.uv" in text or "[dependency-groups]" in text
        return "uv run pytest" if uses_uv else "python -m pytest"
    return None


def run_tests(command: str, cwd: Path, *, timeout_s: float, log_path: Path) -> TestRun:
    """Runs `command` in `cwd`, writes the full output to `log_path` and returns the result.

    Any non-zero exit code is a failure. On timeout, kills the process group.
    """
    env = {**os.environ, "CI": "true"}  # avoids watch mode and interactive prompts
    if log_path.exists() and log_path.stat().st_size > MAX_LOG_BYTES:
        os.replace(log_path, log_path.with_name(log_path.name + ".1"))
    start = time.monotonic()
    timed_out = False
    with log_path.open("a") as log:
        log.write(f"\n===== $ {command}  (cwd: {cwd}) =====\n")
        log.flush()
        offset = log.tell()
        proc = subprocess.Popen(command, shell=True, cwd=cwd, env=env, stdout=log,
                                stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code: int | None = proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out, code = True, None
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            log.write(f"\n[timeout after {timeout_s}s]\n")
        else:
            # the suite is over: stop what it left running (dev servers, watchers) so it does not
            # hold ports and memory across runs
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
    with log_path.open() as log:
        log.seek(offset)
        output = log.read()
    return TestRun(command=command, passed=code == 0, exit_code=code, timed_out=timed_out,
                   duration_s=round(time.monotonic() - start, 1),
                   output_tail=output[-TAIL_CHARS:], log=str(log_path))
