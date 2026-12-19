#!/usr/bin/env python3
"""Extracts one unit (enabler or story) of a plan.md and writes its prompt for `workflow-implement`.
Standard library only.

    extract_unit.py <feature-folder> <unit> [--repo DIR] [--worktree-root DIR] [--monitor]

Writes `<feature-folder>/artifacts/<stack>/<slug>/prompt.md`: the unit block, the `SC-n` scenarios it
delivers (copied from spec.md), the project note, the reference files, the rules and the Quality result
block (`references/agent-prompt.md` describes it). Prints the spawn parameters as JSON (`subagent_type`,
`description`, `prompt` - a one-line pointer to the file -, `prompt_file`, and `name` with --monitor).
Exit 2, nothing written, when the plan is bad, the unit is unknown or it cites an `SC-n` spec.md lacks.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from wfcore import coverage, plan, stacks, unit  # noqa: E402

_JAVA_VERIFY = (" Write the tests by the strategy of `java:java-spring-boot-testing`; the `java:java-verification-suite` "
                "skill adds ArchUnit, jqwik and a test-gap audit; you may add the missing test-scoped "
                "dependencies (Testcontainers, ArchUnit, jqwik, JaCoCo) to `pom.xml` or `build.gradle*`, "
                "nothing else, and list each in `quality.md`. Run the `java:java-spring-boot-verification-loop` "
                "skill for the verification step (build, static analysis, tests with coverage, security and "
                "secrets scan); the diff review is covered by the feature review.")

_GENERIC_HOW = ("## How\nLoad the skill `programming-skills:feature-development` and follow it, starting at its "
                "implementation phase (Phase 3). For the technology's own idioms also load the knowledge skills "
                "that exist for it (Angular: `frontend:angular-expert`).\n\n")

_QUALITY_BLOCK = """\
## Quality result            (monorepo: one block per project, headed `## Quality result — <folder>`)
Build/type-check: PASS | FAIL | not configured
Lint: PASS | FAIL | not configured
Tests: <passed>/<total>   Coverage (new code): <%|n/a>
Security audit: <N findings | not run>
Review: left to the feature-level review
Fix rounds used: 0-2   Unresolved items: <list or "None">
Scenario tests:
- SC-3 [integration]: <test file>::<test name> — PASS | FAIL
- SC-5 [manual]: no test (manual check)"""


class MissingScenarios(ValueError):
    """The unit cites scenario ids that spec.md does not have: do not spawn."""


def prompt_path(folder: Path, node: plan.Unit) -> Path:
    return unit.artifacts_dir(folder, node) / "prompt.md"


def _monorepo_rule(node: plan.Unit) -> str:
    paths = node.all_projects()
    return (f" Your unit works in {', '.join(paths)}. Verify each one on its own, from the repository root: "
            f"`bash {HERE / 'verify.sh'} --project <folder>` once per project (add `--out <slug dir>/quality-<project>.md` "
            "if you want the table kept), and report one Quality result block per project. Never merge two "
            "projects' results.")


def _acceptance_bullets() -> str:
    quality = HERE.parent / "references" / "quality.md"
    section = unit.section_of(quality.read_text(), "Acceptance scenarios") if quality.exists() else None
    if section is None:
        raise FileNotFoundError(f"no \"Acceptance scenarios\" section in {quality}")
    accept = unit.acceptance_rule(section, level="").strip().splitlines()
    return "\n".join("  " + ln if ln.strip() else ln for ln in accept[2:])  # drop the heading and its note


def render(folder: Path, node: plan.Unit, block: str, *, feature: str, worktree_root: Path | None = None) -> str:
    """The full prompt of `node`. Raises MissingScenarios when its `SC-n` are not all in spec.md."""
    enabler = node.kind == "enabler"
    spec = folder / "spec.md"
    if spec.exists():
        _, missing = coverage.unit_scenarios(spec.read_text(), block)
        if missing:
            raise MissingScenarios(f"{node.id} cites {', '.join(missing)}, which spec.md does not have: "
                                   "fix the plan or the spec first")
    stack = stacks.STACKS.get(node.stack or "")
    generic = stack is None or stack.plugin == "programming-skills"
    refs = "\n".join(unit.references(folder)) or "- (none found besides the unit block above)"

    worktree = (f"\n## Working directory\nWork only in {worktree_root}: run every command as "
                f"`cd \"{worktree_root}\" && <command>` and read and\nwrite files under it. The paths below "
                "are relative to it.\n" if worktree_root else "")
    heading = "Enabler" if enabler else "Story"
    rule = ("Stay within the enabler's scope; do not implement user stories." if enabler else
            "Implement all tasks of this story, verify each acceptance criterion, do not implement other stories.")
    verify = _JAVA_VERIFY if node.stack == "java" else ""
    monorepo = _monorepo_rule(node) if plan.unit_field(block, "Project") else ""
    bullets = _acceptance_bullets()
    art = f".specs/features/{folder.name}/artifacts/{node.stack or 'generic'}/{node.slug}/"

    return f"""Implement this {'enabler' if enabler else 'user story'} as part of the {feature} feature.
{worktree}
## {heading} to implement
{block}{unit.project_note(node)}{unit.unit_scenarios(folder, block)}
## Reference files (read before implementing; paths only)
{refs}

{_GENERIC_HOW if generic else ''}## Pre-supplied context (workflow mode)
This run was started by /workflow-implement. Requirements, codebase analysis and architecture are
already approved. Do not re-interview the user and do not redo your discovery, codebase-analysis or
architecture phases (nor their checkpoints): treat the files above as the outputs of those phases and
start at the implementation phase.

## External review (factory mode)
Once every unit is done, a separate, independent agent reviews the whole feature (code and spec).
So skip your skill's own code review step (no reviewer subagent, no review file). Still write the
tests, run them yourself and run the verification step: the handoff must carry real results.

## Rules
- Follow the existing code patterns of this project.
- Tests: follow the project's testing strategy and the "Testing rules" of the workflow-implement
  `references/quality.md`: the smallest suite that catches a real regression, behavior through the public
  interface, no mocks of internal collaborators, no tests of trivial code (getters, DTOs, mappers, wiring).
- Acceptance scenarios:
{bullets}
- Quality is mandatory, not optional: run the skill's testing and verification (build, lint, tests, audit)
  steps, and fix failed tests and gates (at most 2 fix rounds). The code review is not yours: it happens
  once, on the whole feature, after every unit. Never state that something builds or passes unless a
  command ran.{verify}{monorepo}
- Never weaken a check to make it pass (`quality.md`, "Testing rules"): fix a failure in the code, not by editing
  the test, skipping or deleting it, adding a suppression, lowering a threshold or bypassing a gate. A check
  that is wrong or cannot apply is a blocker: list it under Unresolved items; do not work around it.
- You run unattended: do not ask the user questions, do not commit, push or open a PR. The orchestrator
  owns approval and delivery.
- {rule}
- When done, summarize: files created/modified, acceptance criteria verified and unmet (by id), scenarios
  left for manual check, blockers, and end with this block, filled from real command output (the
  "Scenario tests" lines list every test written for an acceptance criterion, one line each):

  ```
{chr(10).join('  ' + ln for ln in _QUALITY_BLOCK.splitlines())}
  ```

## Artifact destination override
At the Completion phase (Move artifacts step), move all generated files to:
  {art}
Create the directory if needed. Do NOT move to docs/features/. Move only implementation.md (files
changed) and quality.md (quality result); write no summary.md and delete your temp dir afterwards: the
other phase files are working copies.
"""


def write(folder: Path, node: plan.Unit, block: str, *, feature: str, worktree_root: Path | None = None) -> Path:
    text = render(folder, node, block, feature=feature, worktree_root=worktree_root)
    path = prompt_path(folder, node)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("unit", help="E1, S2, ...")
    ap.add_argument("--repo", type=Path, help="repository root (default: the git root of the folder)")
    ap.add_argument("--worktree-root", type=Path)
    ap.add_argument("--monitor", action="store_true", help="also print `name` (the agent is addressable)")
    a = ap.parse_args(argv)
    folder = a.folder.resolve()
    root = (a.repo or plan.repo_root(folder)).resolve()
    try:
        units = {u.id: u for u in plan.parse_plan(folder, root)}
        node = units.get(a.unit.upper())
        if node is None:
            raise ValueError(f"unit {a.unit} is not in plan.md (units: {', '.join(units)})")
        block = plan.unit_blocks((folder / "plan.md").read_text())[node.id]
        path = write(folder, node, block, feature=folder.name,
                     worktree_root=a.worktree_root.resolve() if a.worktree_root else None)
    except (ValueError, FileNotFoundError) as exc:
        print(f"extract_unit: {exc}", file=sys.stderr)
        return 2
    spawn = {
        "subagent_type": stacks.unit_agent(node.stack),
        "description": f"{'Enabler' if node.kind == 'enabler' else 'Story'}: {node.title}",
        "prompt": f"Your complete task is in {path}. Read it fully before doing anything else, then follow it.",
        "prompt_file": str(path),
    }
    if a.monitor:
        spawn["name"] = node.slug
    print(json.dumps(spawn, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
