"""Reading/writing factory.json (atomic, with a lock) and queries over the DAG."""

from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from . import artifacts
from .models import DEFAULT_MODELS, Factory, Node, NodeStatus, Stage

STATE_FILE = "factory.json"
LOCK_FILE = ".factory.lock"
IMPLEMENTATION_STATUS_FILE = "implementation-status.md"

_ICON = {
    NodeStatus.PENDING: "⏳",
    NodeStatus.RUNNING: "🔄",
    NodeStatus.NEEDS_HUMAN: "🙋",
    NodeStatus.BLOCKED: "⛔",
    NodeStatus.FAILED: "❌",
    NodeStatus.DONE: "✅",
}


def load(folder: Path) -> Factory:
    path = folder / STATE_FILE
    if not path.exists():
        raise FileNotFoundError(f"{path} does not exist; run `wfactory init {folder}`")
    factory = Factory.model_validate_json(path.read_text())
    validate_dag(factory)
    return factory


def is_discovery(folder: Path) -> bool:
    """True when the folder's factory.json only marks a feature in discovery."""
    try:
        return bool(json.loads((folder / STATE_FILE).read_text()).get("discovery"))
    except (OSError, ValueError, AttributeError):
        return False


def init_discovery(folder: Path) -> bool:
    """Writes a `factory.json` in discovery when the folder has none; True when it did."""
    if (folder / STATE_FILE).exists():
        return False
    save(folder, Factory(feature=folder.name, discovery=True))
    return True


def save(folder: Path, factory: Factory) -> None:
    tmp = folder / f"{STATE_FILE}.tmp"
    tmp.write_text(factory.model_dump_json(indent=2) + "\n")
    os.replace(tmp, folder / STATE_FILE)
    if factory.nodes:
        write_implementation_status(folder, factory)


@contextmanager
def transaction(folder: Path) -> Iterator[Factory]:
    """Reads, hands over for changes and writes under an exclusive lock (safe across processes).

    Only writes when the block ends without an exception. Keep the block short: never run
    an agent inside it.
    """
    with open(folder / LOCK_FILE, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        factory = load(folder)
        yield factory
        save(folder, factory)


def ready(factory: Factory) -> list[Node]:
    """Pending units whose dependencies are all done."""
    done = {n.id for n in factory.nodes if n.status is NodeStatus.DONE}
    return [
        n
        for n in factory.nodes
        if n.status is NodeStatus.PENDING and set(n.depends_on) <= done
    ]


def runnable(factory: Factory) -> list[Node]:
    """Ready units, plus failed/blocked ones with attempts left (dependencies done)."""
    done = {n.id for n in factory.nodes if n.status is NodeStatus.DONE}
    retry = (NodeStatus.FAILED, NodeStatus.BLOCKED)
    return [
        n for n in factory.nodes
        if set(n.depends_on) <= done and (
            n.status is NodeStatus.PENDING
            or (n.status in retry and n.attempts < factory.policy.max_attempts))
    ]


# Document to review at each stage gate.
GATE_DOCS = {"readiness": "prd.md", "spec": "spec.md (and architecture.md, if any)", "plan": "plan.md",
             "verify": "artifacts/_verify/verify.md"}


def pending_gate(factory: Factory, folder: Path | None = None) -> str | None:
    """Stage gate (readiness, spec, plan) waiting for approval, if any.

    readiness is a gate only when the stage wrote prd.md itself: a PRD written or reviewed by a
    person needs no approval before the spec. With `folder`, the status in the documents decides
    (artifacts.py); `factory.approvals` only when they have none.
    """
    gates = factory.policy.active_gates()
    for s in factory.stages:
        if s.status is not NodeStatus.DONE:
            return None
        if s.name == "readiness" and not s.drafted:
            continue
        if s.name in gates and not s.provided and not artifacts.is_approved(factory.approvals, folder, s.name):
            return s.name
    return None


def validate_dag(factory: Factory) -> None:
    """Raises ValueError for duplicate ids, unknown dependencies or cycles."""
    ids = [n.id for n in factory.nodes]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate ids in the factory")
    known = set(ids)
    for n in factory.nodes:
        missing = set(n.depends_on) - known
        if missing:
            raise ValueError(f"{n.id} depends on an unknown unit: {sorted(missing)}")
    remaining = {n.id: set(n.depends_on) for n in factory.nodes}
    while remaining:
        free = [i for i, deps in remaining.items() if not deps]
        if not free:
            raise ValueError(f"dependency cycle between: {sorted(remaining)}")
        for i in free:
            del remaining[i]
        for deps in remaining.values():
            deps.difference_update(free)


def _tests(n: Node) -> str:
    """Result of the last suite run and how many runs the attempt had."""
    if not n.tests:
        return "—"
    return f"{'✓' if n.tests[-1].passed else '✗'} ({len(n.tests)})"


def _review(n: Node) -> str:
    """Verdict of the last review and how many reviews the run had."""
    if not n.reviews:
        return "—"
    mark = "✗" if n.reviews[-1].blocking else "✓"
    return f"{mark} ({len(n.reviews)})"


def _stage_lines(factory: Factory, folder: Path | None = None) -> list[str]:
    if not factory.stages:
        return []
    gate = pending_gate(factory, folder)

    def cell(s: Stage) -> str:
        extra = " (provided)" if s.provided else " (waiting for approval)" if s.name == gate else ""
        return f"{s.name} {_ICON[s.status]} {s.status.value}{extra}"

    lines = ["Stages: " + " · ".join(cell(s) for s in factory.stages)]
    for s in factory.stages:
        if s.error:
            lines.append(f"  {s.name}: error: {s.error}")
        if s.status is NodeStatus.NEEDS_HUMAN:
            lines += [f"  {s.name}: ? {q}" for q in s.questions]
        lines += [f"  {s.name}: warning: {w}" for w in s.warnings]
    return lines + [""]


def _integration_lines(factory: Factory) -> list[str]:
    i = factory.integration
    if i.status is NodeStatus.PENDING:
        return []
    line = f"Integration: {_ICON[i.status]} {i.status.value}"
    if i.branch:
        line += f" — branch `{i.branch}` ({', '.join(i.merged)})"
    lines = [line]
    if i.error:
        lines.append(f"  error: {i.error}")
    lines += [f"  warning: {w}" for w in i.warnings]
    if i.tests and not i.tests[-1].passed:
        lines.append(f"  tests: `{i.tests[-1].command}` failed; log: {i.tests[-1].log}")
    if i.pr_url:
        lines.append(f"  PR: {i.pr_url}")
    elif i.pr_error:
        lines.append(f"  PR: error: {i.pr_error}")
    elif i.pushed:
        lines.append("  branch pushed; PR not opened")
    return lines


def _verification_lines(factory: Factory) -> list[str]:
    v = factory.verification
    if v.status is NodeStatus.PENDING:
        return []
    line = f"Verification: {_ICON[v.status]} {v.status.value}"
    if v.result:
        line += f" — {v.result.assessment.replace('_', ' ')}; report: {v.report}"
    lines = [line]
    if v.error:
        lines.append(f"  error: {v.error}")
    if v.result:
        lines += [f"  {f.id} [{f.severity}] {f.file}{':' + str(f.line) if f.line else ''} {f.description}"
                  for f in v.result.findings if f.severity in ("critical", "high")]
        lines += [f"  pending for a person: {p}" for p in v.result.pending_for_person]
    lines += [f"  warning: {w}" for w in v.warnings]
    return lines


def _stack(n: Node) -> str:
    """Stack of a unit and, in a monorepo, its project folder."""
    if not n.stack:
        return "—"
    return f"{n.stack} (`{n.project}`)" if n.project and n.project != "." else n.stack


def render_status(factory: Factory, folder: Path | None = None) -> str:
    """Status table; with the feature folder, unmet scenarios also show their title."""
    from . import coverage, discovery  # coverage -> plan -> stacks: import late, state is imported everywhere

    if factory.discovery and folder is not None:
        steps = "\n".join(f"- {s.title} ({s.doc}): {s.state}" for s in discovery.steps(folder))
        return (f"Feature: {factory.feature}\n\n{discovery.label(folder)}\n\n{steps}\n\n"
                f"The factory has not started. When the documents are approved: `wfactory init {folder}`.")
    lines = [
        f"Feature: {factory.feature}",
        "",
        *_stage_lines(factory, folder),
        "| # | Type | Title | Stack | Depends on | Status | Tests | Review | Att. | Cost |",
        "|---|------|-------|-------|------------|--------|-------|--------|------|------|",
    ]
    for n in factory.nodes:
        deps = ", ".join(n.depends_on) or "—"
        lines.append(
            f"| {n.id} | {n.kind} | {n.title} | {_stack(n)} | {deps} | "
            f"{_ICON[n.status]} {n.status.value} | {_tests(n)} | {_review(n)} | {n.attempts} | ${n.cost_usd:.2f} |"
        )
    total = (sum(n.cost_usd for n in factory.nodes) + sum(s.cost_usd for s in factory.stages)
             + factory.verification.cost_usd)
    lines += ["", f"Total cost (nominal): ${total:.2f}"]
    cmds = factory.policy.test_commands
    lines.append("Tests: " + (", ".join(f"{k}: `{v}`" for k, v in cmds.items())
                               if cmds else "off (no command configured)"))
    lines.append("Models: " + ", ".join(
        f"{role} {factory.policy.model(role) or 'Claude Code default'}" for role in DEFAULT_MODELS))
    lines.append(f"Implementer: {factory.policy.implementer}")
    overrides = ", ".join(f"{r} {a}" for r, a in sorted(factory.policy.agents.items()))
    lines.append(f"Agent: {factory.policy.agent}" + (f" ({overrides})" if overrides else ""))
    if factory.feature_branch:
        lines.append(f"Branches: documents on `{factory.feature_branch}`; pull request into "
                     f"`{factory.base_branch}`")
    pol = factory.policy
    lines.append("Isolation: " + ("one worktree per unit" if pol.worktree else
                                  "no worktree (units committed one by one on the feature branch)"
                                  if pol.in_place else "none (project directory, nothing committed)"))
    gates = sorted(factory.policy.active_gates())
    lines.append("Gates: " + (", ".join(gates) if gates else "none (full autonomy)"))
    lines += _integration_lines(factory)
    lines += _verification_lines(factory)
    for n in factory.nodes:
        detail: list[str] = []
        if n.error:
            detail.append(f"  error: {n.error}")
        if n.handoff and n.status in (NodeStatus.NEEDS_HUMAN, NodeStatus.BLOCKED):
            detail += [f"  ? {q}" for q in n.handoff.questions]
            if n.handoff.notes:
                detail.append(f"  notes: {n.handoff.notes}")
        if n.handoff:
            detail += [f"  gate {g.gate}: failed ({g.command}) {g.details}".rstrip()
                       for g in n.handoff.gates if g.result == "failed"]
        if n.handoff and n.handoff.criteria_unmet:
            unmet = (coverage.describe(folder, n.handoff.criteria_unmet) if folder
                     else n.handoff.criteria_unmet)
            detail += [f"  unmet criterion: {c}" for c in unmet]
        if n.tests and not n.tests[-1].passed:
            t = n.tests[-1]
            how = "timed out" if t.timed_out else f"exited with {t.exit_code}"
            detail.append(f"  testes: `{t.command}` {how}; log: {t.log}")
        if n.reviews and n.status is not NodeStatus.DONE:
            for f in n.reviews[-1].blocking:
                where = f"{f.file}:{f.line}" if f.file and f.line else f.file
                detail.append(f"  review [{f.severity}] {where} {f.description}".rstrip())
        detail += [f"  warning: {w}" for w in n.warnings]
        detail += [f"  earlier attempt saved: `git show --stat {r}`" for r in n.attempt_refs]
        if n.permission_denials:
            detail.append(f"  permissions denied: {', '.join(n.permission_denials)}")
        if detail:
            lines += ["", f"{n.id} — {n.title}", *detail]
    return "\n".join(lines)


def _status_badge(status: NodeStatus) -> str:
    return f"{_ICON[status]} {status.value.capitalize()}"


def _tests_badge(n: Node) -> str:
    if not n.tests:
        return "—"
    last = n.tests[-1]
    if last.passed:
        return f"✅ pass ({len(n.tests)})" if len(n.tests) > 1 else "✅ pass"
    if last.timed_out:
        return "❌ timeout"
    return f"❌ fail ({last.exit_code})"


def _review_badge(n: Node) -> str:
    if not n.reviews:
        return "—"
    last = n.reviews[-1]
    if not last.blocking:
        return f"✅ Approved ({len(n.reviews)})" if len(n.reviews) > 1 else "✅ Approved"
    return f"❌ Changes ({len(last.blocking)})"


def render_implementation_status(factory: Factory) -> str:
    enablers = [n for n in factory.nodes if n.kind == "enabler"]
    stories = [n for n in factory.nodes if n.kind == "story"]
    stacks = sorted({n.stack for n in factory.nodes if n.stack})
    stack_label = ", ".join(stacks) if stacks else "generic"

    lines = [
        f"# Implementation Status: {factory.feature}",
        "",
        f"**Plan:** `.specs/features/{factory.feature}/plan.md`  ",
        f"**Stack:** {stack_label}  ",
    ]
    if factory.integration.branch:
        lines.append(f"**Integration Branch:** `{factory.integration.branch}`  ")
    if factory.integration.pr_url:
        lines.append(f"**Pull Request:** {factory.integration.pr_url}  ")

    if enablers:
        lines += [
            "",
            "## Technical Enablers",
            "| # | Title | Status | Tests | Review | Artifacts |",
            "|---|-------|--------|-------|--------|-----------|",
        ]
        for n in enablers:
            status = _status_badge(n.status)
            tests = _tests_badge(n)
            review = _review_badge(n)
            art = f"`artifacts/{n.stack or 'generic'}/{n.slug}/`" if n.status is NodeStatus.DONE else "—"
            lines.append(f"| {n.id} | {n.title} | {status} | {tests} | {review} | {art} |")

    if stories:
        lines += [
            "",
            "## User Stories",
            "| # | Title | Depends On | Status | Tests | Review | Artifacts |",
            "|---|-------|------------|--------|-------|--------|-----------|",
        ]
        for n in stories:
            deps = ", ".join(n.depends_on) or "—"
            status = _status_badge(n.status)
            tests = _tests_badge(n)
            review = _review_badge(n)
            art = f"`artifacts/{n.stack or 'generic'}/{n.slug}/`" if n.status is NodeStatus.DONE else "—"
            lines.append(f"| {n.id} | {n.title} | {deps} | {status} | {tests} | {review} | {art} |")

    # Feature Verification
    lines += ["", "## Feature Verification"]
    integ = factory.integration
    if integ.status is NodeStatus.DONE:
        suite = ("; ".join(f"`{t.command}` passed" for t in integ.tests)
                 if integ.tests else "no test command configured")
        lines.append(f"- **Status:** ✅ Integrated into `{integ.branch}`")
        lines.append(f"- **Suite:** {suite}")
        if integ.pr_url:
            lines.append(f"- **Pull Request:** {integ.pr_url}")
    elif integ.status is NodeStatus.RUNNING:
        lines.append("🔄 Integration in progress...")
    elif integ.status is NodeStatus.FAILED:
        lines.append("- **Status:** ❌ Integration failed")
        if integ.error:
            lines.append(f"- **Error:** {integ.error}")
    else:
        lines.append("Not run yet.")

    # Summary
    total = len(factory.nodes)
    done_count = sum(1 for n in factory.nodes if n.status is NodeStatus.DONE)
    overall_status = "Complete" if (total > 0 and done_count == total and integ.status is NodeStatus.DONE) else (
        "In Progress" if done_count > 0 or any(n.status is NodeStatus.RUNNING for n in factory.nodes) else "Pending"
    )

    lines += [
        "",
        "### Summary",
        f"- **Total units:** {total} ({len(enablers)} enablers, {len(stories)} stories)",
        f"- **Completed:** {done_count}/{total}",
        f"- **Status:** {overall_status}",
    ]

    notes = [f"- **{n.id}:** {n.handoff.notes}" for n in factory.nodes if n.handoff and n.handoff.notes]
    if notes:
        lines += ["", "### Implementation Notes", *notes]

    return "\n".join(lines) + "\n"


def write_implementation_status(folder: Path, factory: Factory) -> Path | None:
    """Writes implementation-status.md to the feature folder when there are units."""
    if not factory.nodes:
        return None
    content = render_implementation_status(factory)
    target = folder / IMPLEMENTATION_STATUS_FILE
    if target.exists() and target.read_text() == content:
        return target  # unchanged: no rewrite, no noise for git
    tmp = folder / f"{IMPLEMENTATION_STATUS_FILE}.tmp"
    tmp.write_text(content)
    os.replace(tmp, target)
    return target
