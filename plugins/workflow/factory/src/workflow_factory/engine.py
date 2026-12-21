"""Lifecycle of a unit: preconditions, worktree (or the checkout, in place), implementer, tests, review, recording."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from . import agents, coverage, plan, prompts, resolution, state, tester, worktree
from .agents import AgentError, AgentRequest
from .models import Factory, Handoff, Node, NodeStatus, Policy, Review, TestRun, UnitPhase

RunFn = agents.RunFn
_RUNNABLE = (NodeStatus.PENDING, NodeStatus.FAILED, NodeStatus.BLOCKED)
_BY_HANDOFF = {"done": NodeStatus.DONE, "needs_human": NodeStatus.NEEDS_HUMAN,
               "blocked": NodeStatus.BLOCKED}


class UnitError(RuntimeError):
    """Precondition not met; the state was not changed."""


class RateLimited(UnitError):
    """The account usage limit was reached. The work goes back to its previous state without
    using an attempt: retrying before the reset time would only fail again."""

    def __init__(self, message: str, resets_at: int | None = None) -> None:
        super().__init__(message)
        self.resets_at = resets_at


@dataclass
class _Progress:
    """What the run has accumulated so far; recorded even when it fails halfway."""

    cost: float = 0.0
    session: str | None = None  # implementer session (the only one that is resumed)
    handoff: Handoff | None = None
    tests: list[TestRun] = field(default_factory=list)
    reviews: list[Review] = field(default_factory=list)
    denials: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    worktree: Path | None = None
    branch: str | None = None
    trace: Path | None = None
    attempt_ref: str | None = None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def repo_root(folder: Path) -> Path:
    """The project of a feature folder: its git root; outside git, the folder above `.specs/features/`
    (the layout the skills create), else the current directory."""
    top = worktree.toplevel(folder)
    if top:
        return top
    parts = folder.resolve().parts
    if ".specs" in parts and parts.index(".specs") > 0:
        return Path(*parts[:parts.index(".specs")])
    return Path.cwd()


def _lookup(factory: Factory, node_id: str) -> Node:
    try:
        return factory.node(node_id)
    except KeyError as exc:
        raise UnitError(str(exc.args[0])) from exc


def _previous(node: Node) -> str | None:
    """Summary of the previous attempt, for the prompt of a new attempt."""
    text = node.error or (node.handoff.notes if node.handoff else None)
    if node.tests and not node.tests[-1].passed:
        last = node.tests[-1]
        text = (f"{text or 'the test suite failed'}. `{last.command}` was failing; "
                f"last output:\n{last.output_tail[-1500:]}")
    if node.reviews and node.reviews[-1].blocking:
        findings = "; ".join(f"{f.id} [{f.severity}] {f.file} {f.description}".strip()
                             for f in node.reviews[-1].blocking)
        text = f"{text or 'review requested changes'}. Open review findings: {findings}"
    return text


def _claim(folder: Path, node_id: str, *, answering: bool) -> tuple[Factory, Node, str | None, Node]:
    """Checks the preconditions and marks the unit as running, under the lock."""
    with state.transaction(folder) as factory:
        node = _lookup(factory, node_id)
        if answering:
            if node.status is not NodeStatus.NEEDS_HUMAN:
                raise UnitError(f"{node.id} is not waiting for an answer (status: {node.status.value})")
            if not node.session_id:
                raise UnitError(f"{node.id} has no session to resume; use `wfactory reset`")
        else:
            if node.status is NodeStatus.NEEDS_HUMAN:
                raise UnitError(f"{node.id} is waiting for an answer; use `wfactory answer`")
            if node.status is NodeStatus.RUNNING:
                raise UnitError(f"{node.id} is already running; if it is stuck, use `wfactory reset`")
            if node.status not in _RUNNABLE:
                raise UnitError(f"{node.id} is already {node.status.value}")
            pending = [d for d in node.depends_on if factory.node(d).status is not NodeStatus.DONE]
            if pending:
                raise UnitError(f"{node.id} depends on units not done yet: {', '.join(pending)}")
            if node.attempts >= factory.policy.max_attempts:
                raise UnitError(f"{node.id} reached max_attempts ({factory.policy.max_attempts}); "
                                "use `wfactory reset` to try again")
            before_attempt = node.model_copy(deep=True)
            node.attempts += 1
        if answering:
            before_attempt = node.model_copy(deep=True)
        previous = None if answering else _previous(node)
        if not answering:
            node.tests, node.reviews = [], []
        node.status, node.phase, node.started_at, node.finished_at = NodeStatus.RUNNING, "implementing", _now(), None
        snapshot = factory.model_copy(deep=True)
    return snapshot, snapshot.node(node_id), previous, before_attempt


_RESTORED = ("status", "phase", "attempts", "error", "tests", "reviews", "started_at", "finished_at",
             "handoff", "session_id")


def _restore(folder: Path, node_id: str, before: Node, prog: _Progress) -> None:
    """Undoes the attempt interrupted by the usage limit; keeps only the cost and the worktree."""
    with state.transaction(folder) as factory:
        n = factory.node(node_id)
        for name in _RESTORED:
            setattr(n, name, getattr(before, name))
        n.cost_usd += prog.cost
        if prog.branch:
            n.worktree, n.branch = str(prog.worktree), prog.branch


def _set_phase(folder: Path, node_id: str, phase: UnitPhase | None) -> None:
    with state.transaction(folder) as factory:
        factory.node(node_id).phase = phase


def _record(folder: Path, node_id: str, prog: _Progress, status: NodeStatus,
            error: str | None) -> Node:
    with state.transaction(folder) as factory:
        n = factory.node(node_id)
        n.status, n.phase, n.error, n.finished_at = status, None, error, _now()
        n.cost_usd += prog.cost
        n.session_id = prog.session or n.session_id
        n.handoff = prog.handoff or n.handoff
        n.tests += prog.tests
        n.reviews += prog.reviews
        n.permission_denials = prog.denials
        n.warnings = prog.warnings
        if prog.trace:
            n.trace = str(prog.trace)
        if prog.branch:
            n.worktree, n.branch = str(prog.worktree), prog.branch
        if prog.attempt_ref and prog.attempt_ref not in n.attempt_refs:
            n.attempt_refs.append(prog.attempt_ref)
    return n


def attempts_prefix(factory: Factory, node: Node) -> str:
    return f"refs/factory-attempts/{factory.feature}/{node.slug}/"


def in_place_changes(repo: Path, folder: Path) -> list[str]:
    """Files with uncommitted changes in the project checkout, outside the feature folder and
    `.claude/` (in-place mode: what a unit changed, or what was left before it)."""
    try:
        rel = folder.resolve().relative_to(repo.resolve()).as_posix().rstrip("/")
    except ValueError:
        rel = None
    return [p for p in worktree.changed_files(repo)
            if not (p.startswith(".claude/") or (rel and (p == rel or p.startswith(rel + "/"))))]


def undeclared_changes(cwd: Path, repo: Path, folder: Path) -> list[str]:
    """Changes in a unit's worktree, outside the feature folder and `.claude/` (the folder is
    located in the project checkout, `repo`; `cwd` may be a worktree of it). Git-ignored files
    never show up here."""
    try:
        rel = folder.resolve().relative_to(repo.resolve()).as_posix().rstrip("/")
    except ValueError:
        rel = None
    return [p for p in worktree.changed_files(cwd)
            if not (p.startswith(".claude/") or (rel and (p == rel or p.startswith(rel + "/"))))]


def _check_in_place(repo: Path, folder: Path, node_id: str, *, answering: bool) -> None:
    """In-place mode: a unit starts only on a clean checkout, so its review and its commit hold
    its own work and nothing else. A retry or an answer resumes on what the unit itself left.
    Raises before the unit is claimed: no attempt is spent."""
    factory = state.load(folder)
    if not factory.policy.in_place or answering:
        return
    node = _lookup(factory, node_id)
    if node.status in (NodeStatus.FAILED, NodeStatus.BLOCKED):
        return
    current = worktree.current_branch(repo)
    if factory.feature_branch and current != factory.feature_branch:
        raise UnitError(f"the project is on `{current or 'a detached HEAD'}`, not on "
                        f"`{factory.feature_branch}`; run `git switch {factory.feature_branch}`")
    left = in_place_changes(repo, folder)
    if left:
        more = f" (+{len(left) - 8})" if len(left) > 8 else ""
        raise UnitError(f"{node.id} runs in place and the checkout has uncommitted changes: "
                        f"{', '.join(left[:8])}{more}. Commit or stash them (or finish the unit "
                        "that left them) and run again")


def _resolve(policy: Policy, repo: Path, role: str, stack, block: str = "", project=None):
    """Plugins, skills and MCP servers of this run, or None (resolution off: the adapter decides)."""
    if not policy.resolution or policy.context != "lean":
        return None
    return resolution.resolve(repo, role, stack, block=block, project=project, wdir=policy.wfactory_dir)


def unit_stacks(factory: Factory, node: Node) -> list[str]:
    """Stacks of every project of a unit, the main one first (what its agent loads plugins for)."""
    stack_of = {p.path: p.stack for p in factory.projects}
    out = [node.stack] if node.stack else []
    out += [stack_of[p] for p in node.projects if p in stack_of and stack_of[p] not in out]
    return out


def unit_checks(factory: Factory, node: Node) -> list[str]:
    """What the orchestrator runs for a unit: for each of its projects, the tests and then the
    project's validation group (a single `--test-command` runs once)."""
    policy = factory.policy
    stack_of = {p.path: p.stack for p in factory.projects}
    out: list[str] = []
    for path in node.all_projects() or [None]:
        stack = node.stack if path in (None, node.project) else stack_of.get(path)
        out += [c for c in (policy.test_command(stack, path), *policy.validation_commands(path)) if c]
    return list(dict.fromkeys(out))


def _unit_base(repo: Path, factory: Factory) -> str | None:
    """Where a new unit branch starts: the integration branch when it already holds the units
    done so far (incremental integration), else the feature branch (or HEAD)."""
    integ = factory.integration.branch
    if factory.policy.incremental_integration and integ and worktree.branch_exists(repo, integ):
        return integ
    return factory.feature_branch


async def _pipeline(run: RunFn, prog: _Progress, *, factory: Factory, node: Node, folder: Path,
                    cwd: Path, art: Path, block: str, prompt: str,
                    resume: str | None) -> tuple[NodeStatus, str | None]:
    """Implementer; then, for every done handoff: test suite and review, in that order.

    A failing suite or a review with blocking findings sends the unit back to the implementer
    (same session), with limited rounds. Every fix goes through the suite again.
    """
    policy = factory.policy
    # what the unit starts from; the agent's commits are folded back to it (worktree or in place)
    tracked = bool(prog.branch) or (policy.in_place and worktree.toplevel(cwd) is not None)
    base = worktree.head(cwd) if tracked and worktree.has_commits(cwd) else None

    def guard() -> None:
        """The agent must not commit (not every CLI can forbid it): fold its commits back."""
        if base and (undone := worktree.unwind(cwd, base)):
            note = (f"the agent made {undone} commit(s); the orchestrator undid them and kept the "
                    "changes for its own commit")
            if note not in prog.warnings:
                prog.warnings.append(note)

    async def call(role: str, text: str, session: str | None, schema: type[BaseModel],
                   trace: str) -> Any:
        request = AgentRequest(role=role, cwd=cwd, policy=policy, stack=node.stack,
                               add_dirs=(folder,), resume=session, schema=schema,
                               resolved=_resolve(policy, repo_root(folder), role, unit_stacks(factory, node),
                                                 block, node.all_projects() or None))
        try:
            res = await run(text, request, trace_path=art / trace,
                            timeout_s=policy.timeout_s_per_unit, schema=schema)
        except AgentError as exc:
            guard()
            prog.cost += exc.cost_usd
            prog.denials += [d for d in exc.permission_denials if d not in prog.denials]
            if role == "implementer":
                prog.session = exc.session_id or prog.session
            raise AgentError(f"{role}: {exc}", rate_limited=exc.rate_limited,
                             resets_at=exc.resets_at) from exc
        guard()
        prog.cost += res.cost_usd
        prog.denials += [d for d in res.permission_denials if d not in prog.denials]
        if role == "implementer":
            prog.session = res.session_id or prog.session
        return res.output

    handoff: Handoff = await call("implementer", prompt, resume, Handoff, "trace.jsonl")
    rounds = test_rounds = scenario_rounds = 0
    spec_text = (folder / "spec.md").read_text() if (folder / "spec.md").exists() else ""
    while True:
        prog.handoff = handoff
        status = _BY_HANDOFF[handoff.status]
        if status is NodeStatus.DONE and handoff.criteria_unmet:
            return NodeStatus.BLOCKED, "the agent declared done with unmet criteria"
        failed = [g.gate for g in handoff.gates if g.result == "failed"]
        if status is NodeStatus.DONE and failed:
            return NodeStatus.BLOCKED, f"the agent declared done with failing gates: {', '.join(failed)}"
        if status is not NodeStatus.DONE:
            return status, None
        changed = worktree.changed_files(cwd) if worktree.toplevel(cwd) else []
        missing = coverage.untested(spec_text, block, cwd, [*handoff.files, *changed],
                                    handoff.scenario_tests)
        if missing:
            if scenario_rounds >= policy.max_test_fix_rounds:
                return NodeStatus.BLOCKED, ("scenarios without a test that names them: "
                                            + ", ".join(missing))
            scenario_rounds += 1
            _set_phase(folder, node.id, "implementing")
            handoff = await call("implementer", prompts.missing_tests_prompt(missing),
                                 prog.session, Handoff, "trace.jsonl")
            continue
        checks = unit_checks(factory, node)
        if checks:
            _set_phase(folder, node.id, "testing")
            for check in checks:  # the tests, then the project's validation group; stop at the first failure
                result = await asyncio.to_thread(tester.run_tests, check, cwd,
                                                 timeout_s=policy.test_timeout_s,
                                                 log_path=art / "test-output.log")
                prog.tests.append(result)
                if not result.passed:
                    break
            if not result.passed:
                if test_rounds >= policy.max_test_fix_rounds:
                    return NodeStatus.BLOCKED, (f"tests still failing after {test_rounds} fix "
                                                f"round(s): `{check}`")
                test_rounds += 1
                _set_phase(folder, node.id, "implementing")
                handoff = await call("implementer", prompts.test_fix_prompt(result), prog.session,
                                     Handoff, "trace.jsonl")
                continue
        if policy.max_review_rounds == 0:
            return NodeStatus.DONE, None
        _set_phase(folder, node.id, "verifying")
        review: Review = await call("reviewer",
                                    prompts.review_prompt(folder, factory, node, block, handoff),
                                    None, Review, "review-trace.jsonl")
        for f in review.findings:
            f.id = f"{node.id}-{f.id}"  # S1-F2: unique across the feature
        prog.reviews.append(review)
        if not review.blocking:
            return NodeStatus.DONE, None
        if rounds >= policy.max_review_rounds:
            return NodeStatus.BLOCKED, (f"review not approved after {rounds} fix round(s): "
                                        f"{review.summary or 'see findings'}")
        rounds += 1
        _set_phase(folder, node.id, "implementing")
        handoff = await call("implementer", prompts.fix_prompt(review), prog.session,
                             Handoff, "trace.jsonl")


def _execute(folder: Path, node_id: str, *, repo: Path | None, run: RunFn,
             answers: str | None) -> Node:
    folder = folder.resolve()
    repo = (repo or repo_root(folder)).resolve()
    _check_in_place(repo, folder, node_id, answering=answers is not None)
    factory, node, previous, before = _claim(folder, node_id, answering=answers is not None)
    prog = _Progress()
    in_place = factory.policy.in_place and worktree.toplevel(repo) is not None
    try:
        cwd = repo
        if in_place and answers is None and node.attempts > 1:
            # keep what the failed attempt left before the retry builds on top of it
            ref = f"{attempts_prefix(factory, node)}{node.attempts - 1}"
            try:
                if worktree.snapshot(repo, ref, f"{node.id} attempt {node.attempts - 1} "
                                                f"({before.status.value})"):
                    prog.attempt_ref = ref
            except worktree.WorktreeError as exc:  # best effort: never costs the attempt
                prog.warnings.append(f"the previous attempt was not saved: {exc}")
        elif factory.policy.worktree and worktree.toplevel(repo):
            old = Path(node.worktree) if node.worktree else None
            if answers is None and node.attempts > 1 and old and old.exists():
                # keep what the failed attempt left before the retry builds on top of it
                ref = f"{attempts_prefix(factory, node)}{node.attempts - 1}"
                try:
                    if worktree.snapshot(old, ref, f"{node.id} attempt {node.attempts - 1} "
                                                   f"({before.status.value})"):
                        prog.attempt_ref = ref
                except worktree.WorktreeError as exc:  # best effort: never costs the attempt
                    prog.warnings.append(f"the previous attempt was not saved: {exc}")
            deps = [b for d in node.depends_on if (b := factory.node(d).branch)]
            cwd, prog.branch = worktree.ensure(repo, factory.feature, node.slug, deps,
                                               base=_unit_base(repo, factory),
                                               root=factory.policy.worktrees_dir)
            prog.worktree = cwd
        block = plan.unit_blocks((folder / "plan.md").read_text()).get(node.id)
        if block is None:
            raise UnitError(f"{node.id} is no longer in plan.md")
        if answers is not None:
            prompt, resume = prompts.answer_prompt(answers), node.session_id
        else:
            build = (prompts.internal_implement_prompt if factory.policy.implementer == "internal"
                     else prompts.implement_prompt)
            prompt, resume = build(folder, factory, node, block, previous), None
        art = prompts.artifacts_dir(folder, node)
        art.mkdir(parents=True, exist_ok=True)
        prog.trace = art / "trace.jsonl"
        status, error = asyncio.run(_pipeline(
            run, prog, factory=factory, node=node, folder=folder, cwd=cwd, art=art, block=block,
            prompt=prompt, resume=resume))
        left: list[str] = []
        message = f"feat({factory.feature}): {node.id} {node.title}"
        if status is NodeStatus.DONE and prog.branch:
            declared = prog.handoff.files if prog.handoff else None
            if declared and factory.policy.commit_undeclared:
                declared = [*declared, *undeclared_changes(cwd, repo, folder)]
            left = worktree.commit(cwd, message, declared)
        elif status is NodeStatus.DONE and in_place:
            # everything the review saw (the checkout was clean when the unit started), but never
            # the feature folder (run state, documents) or .claude/
            changed = in_place_changes(repo, folder)
            if changed:
                worktree.commit(repo, message, changed)
            left = in_place_changes(repo, folder)
        if left:
            more = f" (+{len(left) - 8})" if len(left) > 8 else ""
            prog.warnings.append("left out of the commit (not declared in the handoff): "
                                 f"{', '.join(left[:8])}{more}")
    except AgentError as exc:
        if exc.rate_limited:
            _restore(folder, node_id, before, prog)
            raise RateLimited(f"{node.id}: {exc}", exc.resets_at) from exc
        return _record(folder, node_id, prog, NodeStatus.FAILED, str(exc))
    except (UnitError, worktree.WorktreeError, OSError) as exc:
        prefix = "" if isinstance(exc, AgentError) else f"{type(exc).__name__}: "
        return _record(folder, node_id, prog, NodeStatus.FAILED, f"{prefix}{exc}")
    except BaseException as exc:  # includes Ctrl+C: never leave the unit stuck in running
        _record(folder, node_id, prog, NodeStatus.FAILED, f"{type(exc).__name__}: {exc}")
        raise
    return _record(folder, node_id, prog, status, error)


def run_unit(folder: Path, node_id: str, *, repo: Path | None = None,
             run: RunFn = agents.run) -> Node:
    return _execute(folder, node_id, repo=repo, run=run, answers=None)


def answer_unit(folder: Path, node_id: str, answers: str, *, repo: Path | None = None,
                run: RunFn = agents.run) -> Node:
    return _execute(folder, node_id, repo=repo, run=run, answers=answers)


def reset_unit(folder: Path, node_id: str) -> Node:
    """Returns the unit to pending (clears attempts, session, tests and reviews; keeps worktree and cost)."""
    with state.transaction(folder.resolve()) as factory:
        node = _lookup(factory, node_id)
        node.status, node.phase, node.attempts, node.tests, node.reviews = NodeStatus.PENDING, None, 0, [], []
        node.error = node.session_id = node.handoff = None
    return node
