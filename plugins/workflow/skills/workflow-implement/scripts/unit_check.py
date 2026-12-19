#!/usr/bin/env python3
"""Checks what a unit's agent did in the working tree, before and after it ran. Standard library only.

    unit_check.py before <feature-folder> <unit> [--repo DIR]
    unit_check.py after  <feature-folder> <unit> [--repo DIR]

`--repo` is the directory the agent worked in (the unit's worktree with --worktree; default: the git root of
the feature folder). Run `before` right before spawning the agent: it records HEAD and the files that were
already changed in `artifacts/<stack>/<slug>/base.json`. Run `after` when the agent returns. It prints JSON
(`ok`, `errors`, `warnings`, `changed_files`) and exits 1 when `ok` is false.

Errors (the unit goes back to the agent, or is reported as a blocker):
  - `implementation.md` or `quality.md` missing or empty in the unit's artifacts folder;
  - the agent committed (HEAD moved since `before`): units never commit or open PRs;
  - a check was weakened in the lines the agent added: a skipped or disabled test, a suppression
    (`eslint-disable`, `@ts-ignore`, `# noqa`, `@SuppressWarnings`), a focused test (`.only`), a bypass
    flag (`-DskipTests`, `--no-verify`) (`references/quality.md`, "Testing rules");
  - a scenario the unit must test (`[unit]`/`[integration]` or untagged `SC-n`) is not named in any test file
    the agent changed ("Put the scenario id in the test name or in a comment").
Warnings (the orchestrator looks, nothing fails): files changed outside the unit's project(s) (with units
running in parallel in one directory, they may belong to another unit), a deleted test file, a lint, type or
coverage configuration changed.
Exit 2 when the plan or the unit is unknown, or `after` runs without `before`.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wfcore import coverage, plan, unit as unit_text  # noqa: E402

BASE = "base.json"
WEAKENING = re.compile(
    r"@Disabled\b|@Ignore\b|\bxfail\b|pytest\.mark\.skip|unittest\.skip|\bpytest\.skip\(|\.skip\(|\bxit\(|\bxdescribe\(|"
    r"\b(?:it|test|describe)\.(?:only|skip|todo)\b|\bfit\(|\bfdescribe\(|t\.Skip\(|eslint-disable|@ts-ignore|"
    r"@ts-nocheck|#\s*noqa|#\s*type:\s*ignore|@SuppressWarnings|-DskipTests|-Dmaven\.test\.skip|--no-verify")
CONFIGS = re.compile(
    r"(^|/)(\.eslintrc[^/]*|eslint\.config\.[^/]+|tsconfig[^/]*\.json|pyproject\.toml|setup\.cfg|pytest\.ini|"
    r"tox\.ini|\.coveragerc|\.flake8|mypy\.ini|ruff\.toml|jest\.config\.[^/]+|vitest\.config\.[^/]+|"
    r"checkstyle[^/]*\.xml|sonar[^/]*\.properties|\.pre-commit-config\.yaml)$")
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|specs|e2e|it)(/|$)|(^|/)test_[^/]*$|[^/]*(Test|Tests|IT|_test|\.test|\.spec)\.[A-Za-z]+$")
_NEEDS_TEST = ("unit", "integration")


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise ValueError(f"git {' '.join(args)}: {done.stderr.strip() or 'failed'}")
    return done.stdout


def untracked(repo: Path) -> list[str]:
    return [p for p in git(repo, "ls-files", "-o", "--exclude-standard").splitlines() if p]


def changed_vs(repo: Path, base: str) -> list[str]:
    names = set(git(repo, "diff", "--name-only", base).splitlines()) | set(untracked(repo))
    return sorted(n for n in names if n)


def added_lines(repo: Path, base: str) -> list[tuple[str, str]]:
    """(path, line) for every line the agent added: the diff against `base` plus whole untracked files."""
    out: list[tuple[str, str]] = []
    current = ""
    for line in git(repo, "diff", "-U0", base).splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
        elif line.startswith("+") and not line.startswith("+++"):
            out.append((current, line[1:]))
    for rel in untracked(repo):
        try:
            out.extend((rel, ln) for ln in (repo / rel).read_text(errors="ignore").splitlines())
        except OSError:
            continue
    return out


def inside(path: str, projects: list[str]) -> bool:
    if path.startswith(".specs/"):
        return True
    return any(p in (".", "") or path == p.strip("/") or path.startswith(p.strip("/") + "/") for p in projects)


def needed_scenarios(folder: Path, block: str) -> list[str]:
    spec = folder / "spec.md"
    tags = coverage.scenario_tags(spec.read_text()) if spec.exists() else {}
    return [s for s in coverage.unit_scenario_ids(block) if not tags.get(s) or any(t in _NEEDS_TEST for t in tags[s])]


def find_unit(folder: Path, root: Path, ident: str) -> tuple[plan.Unit, str]:
    units = {u.id: u for u in plan.parse_plan(folder, root)}
    node = units.get(ident.upper())
    if node is None:
        raise ValueError(f"unit {ident} is not in plan.md (units: {', '.join(units)})")
    return node, plan.unit_blocks((folder / "plan.md").read_text())[node.id]


def before(folder: Path, node: plan.Unit, repo: Path) -> dict:
    state = {"head": git(repo, "rev-parse", "HEAD").strip(),
             "dirty": sorted(set(git(repo, "diff", "--name-only", "HEAD").splitlines()) | set(untracked(repo)))}
    art = unit_text.artifacts_dir(folder, node)
    art.mkdir(parents=True, exist_ok=True)
    (art / BASE).write_text(json.dumps(state, indent=2) + "\n")
    return state


def after(folder: Path, node: plan.Unit, block: str, repo: Path) -> dict:
    art = unit_text.artifacts_dir(folder, node)
    marker = art / BASE
    if not marker.exists():
        raise ValueError(f"no {marker}: run `unit_check.py before` before spawning the agent")
    state = json.loads(marker.read_text())
    errors: list[str] = []
    warnings: list[str] = []

    for name in ("implementation.md", "quality.md"):
        f = art / name
        if not f.exists() or not f.read_text().strip():
            errors.append(f"artifact missing or empty: {f.relative_to(folder)}")

    head = git(repo, "rev-parse", "HEAD").strip()
    if head != state["head"]:
        commits = git(repo, "log", "--oneline", f"{state['head']}..HEAD").strip().splitlines()
        errors.append(f"the agent committed ({len(commits) or 'HEAD moved'}): units never commit or open PRs")

    already = set(state["dirty"])
    changed = [c for c in changed_vs(repo, state["head"]) if c not in already]
    projects = node.all_projects()
    outside = [c for c in changed if not inside(c, projects)]
    if outside:
        warnings.append("changed outside the unit's project(s) " + ", ".join(projects) + ": " + ", ".join(outside[:10])
                        + (" ..." if len(outside) > 10 else ""))
    deleted = [d for d in git(repo, "diff", "--name-only", "--diff-filter=D", state["head"]).splitlines()
               if TEST_PATH.search(d)]
    if deleted:
        warnings.append("test file(s) deleted: " + ", ".join(deleted))
    configs = [c for c in changed if CONFIGS.search(c)]
    if configs:
        warnings.append("lint, type or coverage configuration changed (check it was not loosened): " + ", ".join(configs))

    scannable = {c for c in changed if not c.startswith(".specs/") and not c.endswith(".md")}
    weak = sorted({f"{p}: {ln.strip()[:100]}" for p, ln in added_lines(repo, state["head"])
                   if p in scannable and WEAKENING.search(ln)})
    for w in weak[:10]:
        errors.append("weakened check: " + w)

    needed = needed_scenarios(folder, block)
    tests = [c for c in changed if TEST_PATH.search(c)]
    text = "\n".join((repo / c).read_text(errors="ignore") for c in tests if (repo / c).is_file())
    unmapped = [s for s in needed if not re.search(rf"\b{re.escape(s)}\b", text)]
    if unmapped:
        errors.append("scenario not named in any changed test file: " + ", ".join(unmapped))

    return {"unit": node.id, "ok": not errors, "errors": errors, "warnings": warnings,
            "unmapped_scenarios": unmapped, "changed_files": changed}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("phase", choices=("before", "after"))
    ap.add_argument("folder", type=Path)
    ap.add_argument("unit", help="E1, S2, ...")
    ap.add_argument("--repo", type=Path, help="directory the agent works in (default: git root of the folder)")
    a = ap.parse_args(argv)
    folder = a.folder.resolve()
    root = plan.repo_root(folder).resolve()
    repo = (a.repo or root).resolve()
    try:
        node, block = find_unit(folder, root, a.unit)
        result = before(folder, node, repo) if a.phase == "before" else after(folder, node, block, repo)
    except (ValueError, FileNotFoundError) as exc:
        print(f"unit_check: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if a.phase == "before" or result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
