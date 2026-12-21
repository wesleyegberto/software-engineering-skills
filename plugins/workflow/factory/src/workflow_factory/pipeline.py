"""Factory pipeline: stages before the plan, unit scheduler, integration and PR.

`advance` takes the feature as far as possible and stops in one of three cases: it finished,
it reached a gate waiting for approval, or something needs a person's attention.
"""

from __future__ import annotations

import asyncio
import dataclasses
import re
import subprocess
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import artifacts, coverage, engine, plan, prompts, stacks, state, tester, worktree
from .engine import RunFn, UnitError
from .models import (Factory, Handoff, Node, NodeStatus, Policy, Readiness, Revision, Stage,
                     Suggestion, VerifyResult)
from . import agents
from .agents import AgentError, AgentRequest

APPROVABLE = ("readiness", "spec", "plan", "verify", "pr")
# (worktree, base, branch, title, body) -> PR URL
GhFn = Callable[[Path, str | None, str, str, str], str]

COMPLETE, ATTENTION, GATE, RATE_LIMIT = 0, 1, 4, 5


@dataclass
class Outcome:
    code: int  # COMPLETE | ATTENTION | GATE | RATE_LIMIT
    reason: str
    resets_at: int | None = None  # RATE_LIMIT: epoch when the usage limit resets, if known


# --- stages ---------------------------------------------------------------

def has_spec(folder: Path) -> bool:
    """Whether `spec.md` can be planned from: only the technical spec written by workflow-specify
    (it has scenario ids).

    Any other spec.md (the product document of workflow 1.x, alone or next to a `prd.md`, a
    hand-written one, a draft) is the input of the readiness stage, like a PRD: the spec stage
    then migrates it with workflow-specify's legacy rule and writes the technical spec. Only that
    skill migrates old folders (conventions.md, "Legacy folders").
    """
    spec = folder / "spec.md"
    return spec.exists() and coverage.is_technical_spec(spec.read_text())


def initial_stages(folder: Path) -> list[Stage]:
    """Stages to run given what the folder already has. Empty: the plan was provided."""
    if (folder / "plan.md").exists():
        return []
    if not any((folder / n).exists() for n in ("prd.md", "spec.md", "source.md")):
        raise ValueError(f"{folder} has no plan.md, spec.md, prd.md or source.md")
    given = NodeStatus.DONE if has_spec(folder) else NodeStatus.PENDING
    return [Stage(name="readiness", status=given, provided=given is NodeStatus.DONE),
            Stage(name="spec", status=given, provided=given is NodeStatus.DONE),
            Stage(name="plan")]


def _stage(factory: Factory, name: str) -> Stage:
    try:
        return factory.stage(name)
    except KeyError as exc:
        raise UnitError(str(exc.args[0])) from exc


def _outside(repo: Path, folder: Path, wdir: str = ".wfactory") -> set[str]:
    """Paths changed in the project outside the feature folder (and .claude/, .wfactory/)."""
    if not worktree.toplevel(repo):
        return set()
    try:
        rel = folder.relative_to(repo).as_posix()
    except ValueError:
        rel = None
    out = set()
    for path in worktree.dirty(repo):
        path = path.strip('"').rstrip("/")
        if path.startswith((".claude", ".wfactory", wdir.strip("/"))):  # agent settings and factory files
            continue
        if rel and (rel.startswith(path) or path.startswith(rel)):
            continue
        out.add(path)
    return out


def _evaluate(name: str, folder: Path, repo: Path, output: Any,
              ) -> tuple[NodeStatus, str | None, list[str], str, list[Node] | None]:
    """Stage result: (status, error, questions, notes, imported units)."""
    if name == "readiness":
        r: Readiness = output
        if r.ready and not r.missing:
            if not (folder / "prd.md").exists():
                return NodeStatus.FAILED, "prd.md does not exist after the stage", [], r.summary, None
            return NodeStatus.DONE, None, [], r.summary, None
        if r.questions:
            return NodeStatus.NEEDS_HUMAN, None, r.questions, r.summary, None
        return (NodeStatus.BLOCKED, f"immature PRD, with no questions: {', '.join(r.missing)}",
                [], r.summary, None)
    h: Handoff = output
    if h.status == "needs_human":
        return NodeStatus.NEEDS_HUMAN, None, h.questions, h.notes, None
    if h.status == "blocked":
        return NodeStatus.BLOCKED, h.notes or "stage blocked", [], h.notes, None
    doc = f"{name}.md"
    if not (folder / doc).exists():
        return NodeStatus.FAILED, f"{doc} was not created in the feature folder", [], h.notes, None
    if name == "plan":
        try:
            imported = plan.import_plan(folder, repo)
            state.validate_dag(imported)
        except ValueError as exc:
            return NodeStatus.FAILED, f"plan.md is not in the expected format: {exc}", [], h.notes, None
        gaps = coverage.check_plan(folder)
        if gaps:
            return NodeStatus.FAILED, "plan.md does not cover the spec: " + "; ".join(gaps), [], h.notes, None
        return NodeStatus.DONE, None, [], h.notes, imported.nodes
    gaps = coverage.check_spec(folder)
    if gaps:
        return NodeStatus.FAILED, "spec.md is incomplete: " + "; ".join(gaps), [], h.notes, None
    return NodeStatus.DONE, None, [], h.notes, None


def run_stage(folder: Path, name: str, *, repo: Path | None = None, run: RunFn = agents.run,
              answers: str | None = None, revise: str | None = None,
              resume: bool = False) -> Stage:
    """Runs (or resumes, with `answers`) a stage before the plan.

    With `revise` (the person's feedback) the stage that waits at its gate runs again over its
    document: it goes back to `draft`, the agent edits it in place, and it returns to the gate.
    `resume` continues the stage's own session instead of a fresh pass (a fresh one takes over when
    there is none or the resumed run fails).
    """
    name = {"prd": "spec"}.get(name.lower(), name.lower())  # stage name before workflow 2.0
    folder = folder.resolve()
    repo = (repo or engine.repo_root(folder)).resolve()
    with state.transaction(folder) as factory:
        st = _stage(factory, name)
        if revise is not None:
            if not revise.strip():
                raise UnitError("say what to change: the feedback is empty")
            if st.status is not NodeStatus.DONE or st.provided:
                raise UnitError(f"{name} is not a document the factory wrote and holds at a gate")
            if state.pending_gate(factory, folder) != name:
                raise UnitError(f"{name} is not waiting at its gate (revise only applies to the "
                                "document waiting for approval)")
            if any(n.status is not NodeStatus.PENDING for n in factory.nodes):
                raise UnitError("units already started; reset them before revising the plan")
            st.revisions.append(Revision(at=_now(), feedback=revise.strip()))
            st.drafted = st.drafted or name == "readiness"
            st.suggestions = []
            artifacts.write_draft(folder, name)
            factory.approvals = [a for a in factory.approvals if a != name]
        elif answers is not None:
            if st.status is not NodeStatus.NEEDS_HUMAN:
                raise UnitError(f"{name} is not waiting for an answer (status: {st.status.value})")
            if not st.session_id:
                raise UnitError(f"{name} has no session to resume; use `wfactory reset`")
        else:
            if st.status is NodeStatus.DONE:
                raise UnitError(f"{name} is already done")
            if st.status is NodeStatus.NEEDS_HUMAN:
                raise UnitError(f"{name} is waiting for an answer; use `wfactory answer`")
            if st.status is NodeStatus.RUNNING:
                raise UnitError(f"{name} is already running; if it is stuck, use `wfactory reset`")
            earlier = factory.stages[: factory.stages.index(st)]
            if any(s.status is not NodeStatus.DONE for s in earlier):
                raise UnitError(f"{name} depends on earlier stages that are not done")
            if st.attempts >= factory.policy.max_attempts:
                raise UnitError(f"{name} reached max_attempts ({factory.policy.max_attempts}); "
                                "use `wfactory reset` to try again")
            st.attempts += 1
            if name == "readiness" and not (folder / "prd.md").exists():
                st.drafted = True  # the agent writes the PRD: it goes through the gate
        prior = st.model_copy(deep=True)
        if answers is None and revise is None:
            prior.attempts -= 1  # the attempt counted above does not count if the usage limit interrupts it
        previous = None if answers is not None or revise is not None else st.error
        session = st.session_id
        rounds = [r.feedback for r in st.revisions[:-1]] if revise is not None else []
        chain_from = (_chain_session(factory, name)
                      if revise is None and answers is None else None)
        st.status = NodeStatus.RUNNING
        policy = factory.policy.model_copy(deep=True)

    readiness = name == "readiness"
    schema = Readiness if readiness else Handoff
    art = folder / "artifacts" / "_stages"
    art.mkdir(parents=True, exist_ok=True)
    trace = art / f"{name}-trace.jsonl"
    before = _outside(repo, folder, policy.wfactory_dir)
    result: dict[str, Any] = {"status": NodeStatus.FAILED, "error": None, "questions": [],
                              "notes": "", "nodes": None, "cost": 0.0, "session": session,
                              "suggestions": []}

    def save() -> Stage:
        with state.transaction(folder) as factory:
            st = factory.stage(name)
            st.status, st.error = result["status"], result["error"]
            st.questions, st.notes = result["questions"], result["notes"]
            taken = {t.casefold() for t in st.taken}  # an agent may offer again what was applied
            st.suggestions = ([x for x in result["suggestions"] if x.label.strip().casefold() not in taken]
                              if result["status"] is NodeStatus.DONE else [])
            st.cost_usd += result["cost"]
            st.session_id, st.trace = result["session"], str(trace)
            st.finished_at = _now()
            st.warnings = [f"changed outside the feature folder: {p}"
                           for p in sorted(_outside(repo, folder, policy.wfactory_dir) - before)]
            if result["nodes"] is not None:
                factory.nodes = result["nodes"]
        return st

    start = worktree.head(repo) if worktree.has_commits(repo) else None
    try:
        use_resume = bool(revise is not None and resume and session)
        prompt = (prompts.stage_revise_prompt(name, folder, revise, rounds, resumed=use_resume)
                  if revise is not None
                  else prompts.stage_answer_prompt(name, answers) if answers is not None
                  else prompts.stage_prompt(name, folder, previous, chained=bool(chain_from)))
        request = AgentRequest(role="analyst" if readiness else "planner", cwd=repo,
                               policy=policy, stack=stacks.detect(repo), add_dirs=(folder,),
                               resume=(session if (answers is not None and revise is None) or use_resume
                                       else chain_from),
                               schema=schema,
                               resolved=engine._resolve(policy, repo, "analyst" if readiness else "planner",
                                                        stacks.detect(repo)))
        try:
            res = asyncio.run(run(prompt, request, trace_path=trace,
                                  timeout_s=policy.timeout_s_per_unit, schema=schema))
        except AgentError as exc:
            if exc.rate_limited or not (use_resume or chain_from) or request.resume is None:
                raise
            # the session could not be continued (gone, other model): a fresh pass instead
            if revise is not None:
                prompt = prompts.stage_revise_prompt(name, folder, revise, rounds)
            else:
                prompt = prompts.stage_prompt(name, folder, previous)
            request = dataclasses.replace(request, resume=None)
            res = asyncio.run(run(prompt, request, trace_path=trace,
                                  timeout_s=policy.timeout_s_per_unit, schema=schema))
        result["cost"], result["session"] = res.cost_usd, res.session_id or session
        (result["status"], result["error"], result["questions"], result["notes"],
         result["nodes"]) = _evaluate(name, folder, repo, res.output)
        result["suggestions"] = list(getattr(res.output, "suggestions", []))
    except AgentError as exc:
        if exc.rate_limited:
            with state.transaction(folder) as factory:
                st = factory.stage(name)
                for field in ("status", "attempts", "error", "questions", "session_id"):
                    setattr(st, field, getattr(prior, field))
                st.cost_usd += exc.cost_usd
            raise engine.RateLimited(f"{name}: {exc}", exc.resets_at) from exc
        result.update(cost=exc.cost_usd, session=exc.session_id or session, error=str(exc))
    except BaseException as exc:  # includes Ctrl+C: never leave the stage stuck in running
        result["error"] = f"{type(exc).__name__}: {exc}"
        save()
        raise
    # The stage agent must not commit either: its commits on the feature branch are folded back
    # (after save(), which rewrites the stage warnings), and the factory commits the documents
    # itself (sync_docs below).
    undone = worktree.unwind(repo, start) if start else 0
    st = save()
    if revise is not None:  # the revised document is a draft again, whatever the agent wrote
        artifacts.write_draft(folder, name)
    if undone:
        with state.transaction(folder) as factory:
            factory.stage(name).warnings.append(
                f"the agent made {undone} commit(s); the orchestrator undid them")
            st = factory.stage(name)
    if st.status is NodeStatus.DONE:
        warning = sync_docs(folder, repo, state.load(folder), f"docs({folder.name}): {name}")
        if warning:
            with state.transaction(folder) as factory:
                factory.stage(name).warnings.append(warning)
                st = factory.stage(name)
    return st


CACHE_TTL_S = {"default": 300, "5m": 300, "1h": 3600}


def _chain_session(factory: Factory, name: str) -> str | None:
    """Session of the spec stage for the plan to continue, when `stage_context` is `chain`, the
    spec session exists and is younger than the prompt-cache TTL (an older one costs more than
    it saves). Same role (planner) only; anything else starts fresh."""
    if name != "plan" or factory.policy.stage_context != "chain":
        return None
    try:
        spec = factory.stage("spec")
    except KeyError:
        return None
    if not spec.session_id or spec.status is not NodeStatus.DONE or spec.provided or not spec.finished_at:
        return None
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(spec.finished_at)).total_seconds()
    return spec.session_id if age <= CACHE_TTL_S[factory.policy.cache_ttl] else None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def revise(folder: Path, gate: str, feedback: str, *, repo: Path | None = None,
           run: RunFn = agents.run, resume: bool = False) -> Stage:
    """Asks for changes in the document waiting at `gate` (readiness, spec or plan)."""
    gate = {"prd": "spec"}.get(gate.lower(), gate.lower())
    if gate not in ("readiness", "spec", "plan"):
        raise UnitError(f"only readiness, spec and plan can be revised (not {gate})")
    return run_stage(folder, gate, repo=repo, run=run, revise=feedback, resume=resume)


def suggestion(folder: Path, stage: str, suggestion_id: str) -> tuple[Stage, Suggestion]:
    """The suggestion `suggestion_id` that `stage` offered at its gate."""
    st = _stage(state.load(folder.resolve()), stage)
    for sg in st.suggestions:
        if sg.id == suggestion_id:
            return st, sg
    raise UnitError(f"{stage} offers no suggestion `{suggestion_id}` "
                    f"(have: {', '.join(x.id for x in st.suggestions) or 'none'})")


def act(folder: Path, stage: str, suggestion_id: str, *, repo: Path | None = None,
        run: RunFn = agents.run) -> str:
    """Takes a suggestion of a stage: `revise` runs the revision with its label as feedback, `answer`
    records the assumption as a revision too (the document is rewritten with it), `run` resets
    the unit it points to so the next `run` does it again. Returns what it did."""
    _, sg = suggestion(folder, stage, suggestion_id)
    with state.transaction(folder.resolve()) as factory:
        taken = factory.stage(stage).taken
        if sg.label.strip() not in taken:
            taken.append(sg.label.strip())
    if sg.kind == "run":
        if not sg.target:
            raise UnitError(f"suggestion `{sg.id}` has no unit to run")
        engine.reset_unit(folder.resolve(), sg.target)
        return f"unit {sg.target} reset; run again to do it"
    prefix = "Accept this assumption and state it in the document: " if sg.kind == "answer" else ""
    revise(folder, stage, prefix + sg.label, repo=repo, run=run)
    return f"{stage} revised with: {sg.label}"


def reset_verification(folder: Path) -> None:
    """Back to pending: the next `wfactory run` verifies the integration again."""
    with state.transaction(folder.resolve()) as factory:
        v = factory.verification
        v.status, v.attempts, v.error, v.result, v.head = NodeStatus.PENDING, 0, None, None, None
        factory.approvals = [a for a in factory.approvals if a != "verify"]


def reset_stage(folder: Path, name: str) -> Stage:
    with state.transaction(folder.resolve()) as factory:
        st = _stage(factory, name)
        st.status, st.attempts, st.provided, st.drafted = NodeStatus.PENDING, 0, False, False
        st.error = st.session_id = None
        st.questions = []
    return st


def _sync_gates(folder: Path) -> Factory:
    """Loads the factory with `approvals` aligned to the documents (a hand edit of a status).

    Starting from a document is approving it (conventions.md): a provided stage, or a provided
    plan with the spec and the PRD behind it, is written as `approved` when it still says `draft`.
    """
    factory = state.load(folder)
    if not factory.stages:
        provided = ["readiness", "spec", "plan"]
    else:
        provided = [s.name for s in factory.stages if s.provided]
    for gate in provided:
        if artifacts.gate_state(folder, gate) == "draft":
            artifacts.write_approval(folder, gate)
    if artifacts.sync_approvals(folder, factory.approvals) != factory.approvals:
        with state.transaction(folder) as f:
            f.approvals = artifacts.sync_approvals(folder, f.approvals)
            factory = f
    return factory


def approve(folder: Path, gate: str) -> Factory:
    """Approves a gate (readiness, spec, plan, pr). On a readiness waiting for answers, treats the
    PRD as mature instead."""
    gate = {"prd": "spec", "merge": "pr"}.get(gate.lower(), gate.lower())
    if gate not in APPROVABLE:
        raise UnitError(f"unknown gate: {gate} (use: {', '.join(APPROVABLE)})")
    with state.transaction(folder.resolve()) as factory:
        if gate == "readiness":
            st = _stage(factory, "readiness")
            if st.status is NodeStatus.RUNNING:
                raise UnitError("readiness is running")
            if st.status is NodeStatus.DONE and not st.provided:
                artifacts.write_approval(folder, gate)  # the PRD the agent wrote
                if gate not in factory.approvals:
                    factory.approvals.append(gate)
            elif not (folder / "prd.md").exists() and not (folder / "spec.md").exists():
                raise UnitError("there is no prd.md to vouch for (nor a legacy spec.md); write "
                                "it, or let the readiness stage write it from source.md")
            else:
                st.status, st.provided, st.error, st.questions = NodeStatus.DONE, True, None, []
        elif gate in ("spec", "plan"):
            if _stage(factory, gate).status is not NodeStatus.DONE:
                raise UnitError(f"{gate} is not ready for approval yet")
            artifacts.write_approval(folder, gate)
            if gate not in factory.approvals:
                factory.approvals.append(gate)
        elif gate == "verify":
            if factory.verification.status is not NodeStatus.DONE:
                raise UnitError("the verification has not finished; there is nothing to conclude")
            if gate not in factory.approvals:
                factory.approvals.append(gate)
        else:
            if factory.integration.status is not NodeStatus.DONE:
                raise UnitError("the integration has not finished; there is nothing to publish")
            if gate not in factory.approvals:
                factory.approvals.append(gate)
    return factory


# --- integration and PR ---------------------------------------------------

# Run state of the factory, relative to the feature folder: local to this machine, never versioned.
# It goes to .git/info/exclude, not to a tracked .gitignore: the rule must hold on every branch
# (a .gitignore of the feature branch disappears when the checkout goes back to main).
# `artifacts/` holds the units' phase documents, traces, test logs and answers: the dashboard reads
# them here; the pull request carries the factory.json-derived implementation-status.md instead.
# The conductor's notes (memory.md and its archive) are local too: never versioned.
NOTES = ("memory.md", "memory-archive.md")
RUN_STATE = ("factory.json", ".factory.*", "*.tmp", "implementation-status.md", "artifacts/", *NOTES)


def exclude_run_state(folder: Path, repo: Path, worktrees_dir: str = ".wfactory/worktrees") -> None:
    """Keeps the feature's run state and the factory worktrees out of git (.git/info/exclude)."""
    rel = folder.resolve().relative_to(repo.resolve()).as_posix()
    worktree.exclude(repo, f"wfactory run state: {rel}", [f"/{rel}/{p}" for p in RUN_STATE])
    relative = [d for d in (worktrees_dir, ".claude/worktrees") if not Path(d).is_absolute()]
    worktree.exclude(repo, "wfactory worktrees", sorted({f"/{d.strip('/')}/factory-*/" for d in relative}))


def gitignore_patterns(folder: Path, repo: Path, policy: Policy) -> list[str]:
    """What the factory generates and a project should not version: its whole folder
    (`wfactory_dir`: the worktrees, the links to the user's skills, `resolution.toml`), the
    worktrees when they live elsewhere, and the run state of every feature (not its documents)."""
    patterns: list[str] = []
    root = policy.wfactory_dir.strip("/")
    if not Path(policy.wfactory_dir).is_absolute():
        patterns.append(f"/{root}/")
    if not Path(policy.worktrees_dir).is_absolute():
        wt = policy.worktrees_dir.strip("/")
        if not (root and (wt == root or wt.startswith(root + "/"))):
            patterns.append(f"/{wt}/")
    parent = folder.resolve().relative_to(repo.resolve()).parent.as_posix()
    patterns += [f"/{parent}/*/{p}" if parent != "." else f"/*/{p}" for p in RUN_STATE]
    return patterns


def update_gitignore(folder: Path, repo: Path, policy: Policy) -> str | None:
    """Adds the factory's block to the project's `.gitignore` and commits that file alone, on the
    current (feature) branch, so the checkout stays clean. Returns a message to show.

    Left alone when the checkout is not a git repository, or when `.gitignore` already has
    uncommitted changes of the user's (the commit would take them along).
    """
    if not policy.update_gitignore or not worktree.toplevel(repo):
        return None
    if any(p.strip('"') == ".gitignore" for p in worktree.dirty(repo)):
        return (".gitignore has uncommitted changes; the factory's block was not added "
                "(commit them and run `wfactory init --force`, or add the paths yourself: "
                + ", ".join(gitignore_patterns(folder, repo, policy)) + ")")
    if not worktree.gitignore(repo, "wfactory (generated: not versioned)", gitignore_patterns(folder, repo, policy)):
        return None
    try:
        worktree.commit_paths(repo, [".gitignore"], "chore: ignore the folders the factory generates")
    except worktree.WorktreeError as exc:
        return f"updated .gitignore, but could not commit it: {exc}"
    return "updated .gitignore with the folders the factory generates and committed it"


def sync_docs(folder: Path, repo: Path, factory: Factory, message: str) -> str | None:
    """Commits the feature documents on the feature branch, in the project checkout.

    Only the documents are committed, never anything else the user has staged. Returns a warning instead of failing when it cannot commit.
    """
    branch = factory.feature_branch
    if not branch or not factory.policy.uses_git or not factory.policy.commit_docs:
        return None
    folder, repo = folder.resolve(), repo.resolve()
    current = worktree.current_branch(repo)
    if current != branch:
        return (f"the project is on `{current}`, not on `{branch}`; the feature documents were "
                "not committed")
    # implementation-status.md is regenerated all the time: tracking it here would leave the
    # checkout always modified; it goes once, with the integration (see _commit_docs)
    paths = [str(p.relative_to(repo)) for p in feature_docs(folder)
             if p.name != state.IMPLEMENTATION_STATUS_FILE]
    if not paths:
        return None
    try:
        worktree.commit_paths(repo, paths, message)
    except worktree.WorktreeError as exc:
        return f"the feature documents were not committed: {exc}"
    return None


def wrong_branch(repo: Path, factory: Factory) -> str | None:
    """Reason to stop when the project checkout left the feature branch, or None."""
    branch = factory.feature_branch
    if not branch or not factory.policy.uses_git or factory.integration.status is NodeStatus.DONE:
        return None  # after the integration nothing reads or writes the documents there any more
    current = worktree.current_branch(repo)
    if current == branch:
        return None
    return (f"the project is on `{current or 'a detached HEAD'}`, but the feature documents live on "
            f"`{branch}`; run `git switch {branch}` and `wfactory run` again")


def feature_docs(folder: Path) -> list[Path]:
    """Markdown documents of the feature that go to the pull request with the code.

    Only the top-level ones (source, PRD, spec, architecture, plan, codebase analysis,
    implementation status), not the local notes (`memory.md`). `artifacts/` (the units' phase
    documents, traces, logs and the answers given to the agents) is run state and stays local: the
    handoffs and reviews are in factory.json and the summary in implementation-status.md and the
    pull request body.
    """
    return sorted(p for p in folder.glob("*.md")
                  if p.is_file() and not p.is_symlink() and p.name not in NOTES)


def _commit_docs(folder: Path, repo: Path, path: Path, feature: str) -> str | None:
    """Copies the feature documents into the integration worktree and commits them.

    Returns a warning when they cannot be committed; never fails the integration.
    """
    try:
        rel = folder.resolve().relative_to(repo.resolve())
    except ValueError:
        return "the feature folder is outside the repository; its documents were not committed"
    if worktree.is_ignored(path, str(rel)):
        return (f"`{rel}` is ignored by the project's .gitignore; the feature documents were not "
                "committed")
    target = path / rel
    forced = []
    for doc in feature_docs(folder):
        dest = target / doc.relative_to(folder.resolve())
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(doc.read_bytes())
        if doc.name == state.IMPLEMENTATION_STATUS_FILE:
            forced.append(str(dest.relative_to(path)))  # run state in .git/info/exclude
    worktree.commit_paths(path, [str(rel)], f"docs({feature}): add the feature documents",
                          force=forced)
    return None


def _suite(folder: Path, path: Path, factory: Factory, *, e2e: bool = False) -> tuple[list, str | None]:
    """Runs every test command on the integration worktree; (runs, failing command or None)."""
    log = folder / "artifacts" / "integration" / "test-output.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    runs = []
    for command in _commands(factory, e2e=e2e):
        run = tester.run_tests(command, path, timeout_s=factory.policy.test_timeout_s, log_path=log)
        runs.append(run)
        if not run.passed:
            return runs, command
    return runs, None


def _commands(factory: Factory, *, e2e: bool = False) -> list[str]:
    """Test commands of the integration: the suites, then (final integration only: the units
    built so far rarely make a whole journey) the end-to-end suite."""
    commands = list(dict.fromkeys([*factory.policy.test_commands.values(),
                                   *(c for cs in factory.policy.validations.values() for c in cs)]))
    extra = factory.policy.e2e_command if e2e else None
    return commands + ([extra] if extra and extra not in commands else [])


def _e2e_warning(folder: Path, factory: Factory) -> str | None:
    """Warning when the spec has `[e2e]` scenarios and no end-to-end command runs them."""
    if factory.policy.e2e_command:
        return None
    found = coverage.e2e_scenarios((folder / "spec.md").read_text()
                                   if (folder / "spec.md").exists() else "")
    if not found:
        return None
    return (f"{len(found)} [e2e] scenario(s) not run by the factory ({', '.join(found)}): no "
            "e2e_command in the policy (`wfactory init --e2e-command`); check them by hand")


def _tested_key(path: Path, factory: Factory, *, e2e: bool = False) -> str:
    """Integration commit plus the test commands: a green run counts only for both."""
    commands = "|".join(sorted(set(_commands(factory, e2e=e2e))))
    return f"{worktree.head(path)} {commands}"


def integrate_done(folder: Path, repo: Path) -> str | None:
    """Incremental integration: merges the units done since the last call into the integration
    branch and runs the suite there when its head changed. Returns the problem, if any.

    Conflicts and broken combinations show up as soon as the unit that causes them is done, not
    at the end; the units that start later branch from the integration branch.
    """
    factory = state.load(folder)
    if not (factory.policy.worktree and factory.policy.incremental_integration):
        return None
    integ = factory.integration
    done = [n for n in factory.nodes if n.status is NodeStatus.DONE and n.branch]
    fresh = [n for n in done if n.id not in integ.merged]
    if integ.cleaned or (not fresh and (not integ.branch or integ.status is NodeStatus.DONE)):
        return None  # nothing new, or already finished (and maybe cleaned): leave it alone
    ids = ", ".join(n.id for n in fresh)
    # the feature branch goes in too: documents committed after the integration branch was cut
    # (an answered spec, an updated plan) reach the units that start from it
    sources = ([factory.feature_branch] if factory.feature_branch else []) + [n.branch for n in fresh]
    try:
        path, branch = worktree.ensure(repo, factory.feature, "integration", sources,
                                       base=factory.feature_branch,
                                       root=factory.policy.worktrees_dir)
    except (worktree.WorktreeError, OSError) as exc:
        with state.transaction(folder) as f:
            f.integration.status, f.integration.error = NodeStatus.FAILED, str(exc)
        return f"integration failed while merging {ids}: {exc}"
    with state.transaction(folder) as f:
        i = f.integration
        i.branch, i.worktree, i.error = branch, str(path), None
        i.status = NodeStatus.PENDING
        i.merged += [n.id for n in fresh if n.id not in i.merged]
    current = _tested_key(path, factory)
    if current == integ.tested_head or not _commands(factory):
        return None
    runs, failing = _suite(folder, path, factory)
    with state.transaction(folder) as f:
        i = f.integration
        i.tests = runs
        if failing:
            i.status = NodeStatus.FAILED
            i.error = f"the suite fails on the integration branch: `{failing}`"
        else:
            i.tested_head = current
    if failing:
        what = f" after merging {ids}" if ids else ""
        return (f"the suite fails on the integration branch{what}: `{failing}`. Fix it in "
                f"{path} (commit there) and run again; log: {runs[-1].log}")
    return None


def integrate(folder: Path, repo: Path) -> None:
    """Final integration: every unit on the integration branch, the suite on the result, and the
    final documents commit. With incremental integration most of it is already done."""
    factory = state.load(folder)
    if factory.policy.in_place:
        _integrate_in_place(folder, repo, factory)
        return
    branches = [n.branch for n in factory.nodes if n.branch]
    if not factory.policy.worktree or (not branches and not factory.integration.branch):
        with state.transaction(folder) as f:  # no-worktree mode: the work is in the project
            f.integration.status, f.integration.error = NodeStatus.DONE, None
        return
    with state.transaction(folder) as f:
        f.integration.status = NodeStatus.RUNNING
    error, tests, path, branch = None, factory.integration.tests, None, None
    try:
        sources = ([factory.feature_branch] if factory.feature_branch else []) + branches
        path, branch = worktree.ensure(repo, factory.feature, "integration", sources,
                                       base=factory.feature_branch,
                                       root=factory.policy.worktrees_dir)
        current = _tested_key(path, factory, e2e=True)
        if current != factory.integration.tested_head:  # else: nothing new since the last green run
            tests, failing = _suite(folder, path, factory, e2e=True)
            if failing:
                error = f"the suite failed on the integration branch: `{failing}`"
            else:
                factory.integration.tested_head = current
    except (worktree.WorktreeError, OSError) as exc:
        error = str(exc)
    with state.transaction(folder) as f:
        i = f.integration
        i.status = NodeStatus.FAILED if error else NodeStatus.DONE
        i.error, i.tests = error, tests
        i.warnings = [w for w in [_e2e_warning(folder, factory)] if w]
        i.tested_head = factory.integration.tested_head
        i.merged = [n.id for n in f.nodes if n.branch or n.id in i.merged]
        if branch:
            i.branch, i.worktree = branch, str(path)
    # After the state is saved, so implementation-status.md already shows the integration done.
    if not error and path and factory.policy.commit_docs:
        folder = folder.resolve()
        try:
            warning = _commit_docs(folder, repo, path, factory.feature)
        except (worktree.WorktreeError, OSError) as exc:
            warning = f"the feature documents were not committed: {exc}"
        if warning:
            with state.transaction(folder) as f:
                f.integration.warnings.append(warning)
    if not error and factory.policy.delete_unit_branches:
        _delete_integrated_units(folder, repo)


def _integrate_in_place(folder: Path, repo: Path, factory: Factory) -> None:
    """In-place integration: the units are already committed one after another on the feature
    branch, in the project checkout. Runs the suite (and the end-to-end suite) there, unless
    nothing changed since the last green run, then commits the final documents."""
    with state.transaction(folder) as f:
        f.integration.status = NodeStatus.RUNNING
    error, tests = None, factory.integration.tests
    branch = factory.feature_branch
    try:
        current = worktree.current_branch(repo)
        if branch and current != branch:
            raise worktree.WorktreeError(f"the project is on `{current or 'a detached HEAD'}`, "
                                         f"not on `{branch}`; run `git switch {branch}`")
        key = _tested_key(repo, factory, e2e=True)
        if key != factory.integration.tested_head:
            tests, failing = _suite(folder, repo, factory, e2e=True)
            if failing:
                error = (f"the suite failed on `{branch}`: `{failing}`. Fix it in {repo} "
                         "(commit there) and run again")
            else:
                factory.integration.tested_head = key
    except (worktree.WorktreeError, OSError) as exc:
        error = str(exc)
    with state.transaction(folder) as f:
        i = f.integration
        i.status = NodeStatus.FAILED if error else NodeStatus.DONE
        i.error, i.tests = error, tests
        i.warnings = [w for w in [_e2e_warning(folder, factory)] if w]
        i.tested_head = factory.integration.tested_head
        i.merged = [n.id for n in f.nodes if n.status is NodeStatus.DONE]
        i.branch, i.worktree = branch, str(repo)  # the PR goes from the feature branch
    if not error and factory.policy.commit_docs:
        try:
            warning = _commit_docs_in_place(folder.resolve(), repo, factory.feature)
        except (worktree.WorktreeError, OSError) as exc:
            warning = f"the feature documents were not committed: {exc}"
        if warning:
            with state.transaction(folder) as f:
                f.integration.warnings.append(warning)


def _commit_docs_in_place(folder: Path, repo: Path, feature: str) -> str | None:
    """Commits the final feature documents on the feature branch, in the project checkout, and
    nothing else. Returns a warning when they cannot be committed."""
    try:
        rel = folder.relative_to(repo.resolve())
    except ValueError:
        return "the feature folder is outside the repository; its documents were not committed"
    if worktree.is_ignored(repo, str(rel)):
        return (f"`{rel}` is ignored by the project's .gitignore; the feature documents were not "
                "committed")
    docs = [str(d.relative_to(repo.resolve())) for d in feature_docs(folder)]
    status = str(rel / state.IMPLEMENTATION_STATUS_FILE)
    forced = [d for d in docs if d == status]  # run state in .git/info/exclude
    paths = [d for d in docs if d != status]
    if paths:  # never empty in practice: plan.md is there
        worktree.commit_paths(repo, paths, f"docs({feature}): add the feature documents",
                              force=forced)
    return None


def _delete_integrated_units(folder: Path, repo: Path) -> list[str]:
    """Removes the worktree, branch and attempt refs of every unit the integration contains.

    A worktree with uncommitted changes to tracked files is kept (untracked caches and build
    output are not a reason to keep it). Returns the ids removed.
    """
    factory = state.load(folder)
    integ = factory.integration.branch
    gone = []
    for n in factory.nodes:
        if not n.branch or not worktree.branch_exists(repo, n.branch):
            continue
        if not worktree.is_ancestor(repo, n.branch, integ):
            continue
        path = Path(n.worktree) if n.worktree else None
        if path and path.exists() and worktree.tracked_changes(path):
            continue
        try:
            worktree.remove(repo, path if path and path.exists() else None, n.branch)
            worktree.delete_refs(repo, engine.attempts_prefix(factory, n))
        except worktree.WorktreeError:
            continue
        gone.append(n.id)
    if gone:
        with state.transaction(folder) as f:
            for n in f.nodes:
                if n.id in gone:
                    n.worktree = n.branch = None
                    n.attempt_refs = []
    return gone


def gh_create(path: Path, base: str | None, branch: str, title: str, body: str) -> str:
    """Opens the PR with the GitHub CLI and returns its URL."""
    args = ["gh", "pr", "create", "--head", branch, "--title", title, "--body", body]
    if base:
        args += ["--base", base]
    try:
        proc = subprocess.run(args, cwd=path, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise RuntimeError("GitHub CLI (`gh`) is not installed") from exc
    if proc.returncode != 0:
        raise RuntimeError(f"gh pr create: {(proc.stderr or proc.stdout).strip()}")
    lines = proc.stdout.strip().splitlines()
    return lines[-1] if lines else ""


def publish(folder: Path, gh: GhFn = gh_create) -> str | None:
    """Pushes the integration branch and opens the PR. Returns the error, if any."""
    factory = state.load(folder)
    integ = factory.integration
    path = Path(integ.worktree or "")
    title = f"feat: {factory.feature.split('-', 3)[-1].replace('-', ' ')}"
    pushed, url, error = integ.pushed, None, None
    try:
        worktree.publish(path, integ.branch or "")
        pushed = True
        url = gh(path, factory.base_branch, integ.branch or "", title, prompts.pr_body(factory))
    except (worktree.WorktreeError, RuntimeError, OSError) as exc:
        error = str(exc)
    with state.transaction(folder) as f:
        f.integration.pushed, f.integration.pr_url, f.integration.pr_error = pushed, url, error
    return error


# --- cleanup --------------------------------------------------------------

@dataclass
class CleanItem:
    label: str  # unit id or "integration"
    path: str | None
    branch: str | None
    remove: bool
    reason: str
    discards: list[str]  # uncommitted changes that go away with the worktree


def clean(folder: Path, *, repo: Path | None = None, apply: bool = False,
          force: bool = False) -> list[CleanItem]:
    """Removes the local worktrees and branches of the feature. Without `apply`, only reports.

    Without `force`, only what is kept somewhere else goes: a unit branch contained in
    the integration branch; the integration branch once pushed or contained in the base.
    """
    folder = folder.resolve()
    repo = (repo or engine.repo_root(folder)).resolve()
    factory = state.load(folder)
    if factory.policy.in_place:
        return []  # in place: no worktrees or factory branches; the work is on the feature branch
    integ = factory.integration
    busy = [n.id for n in factory.nodes if n.status is NodeStatus.RUNNING]
    if busy or integ.status is NodeStatus.RUNNING:
        raise UnitError(f"work is running ({', '.join(busy) or 'integration'}); "
                        "wait for it to finish or use `wfactory reset`")

    def item(label: str, path: str | None, branch: str | None, safe: bool, why: str) -> CleanItem:
        p = Path(path) if path else None
        left = worktree.dirty(p) if p and p.exists() else []
        if safe:
            return CleanItem(label, path, branch, True, why, left)
        if force:
            return CleanItem(label, path, branch, True, f"FORCED: {why}", left)
        return CleanItem(label, path, branch, False, why, left)

    items: list[CleanItem] = []
    integrated = integ.status is NodeStatus.DONE and bool(integ.branch)
    for n in factory.nodes:
        if not (n.worktree or n.branch):
            continue
        merged = integrated and bool(n.branch) and worktree.is_ancestor(repo, n.branch, integ.branch)
        items.append(item(n.id, n.worktree, n.branch, merged,
                          f"contained in `{integ.branch}`" if merged
                          else "not in the integration branch yet"))
    if integ.branch and (integ.worktree or worktree.branch_exists(repo, integ.branch)):
        base = factory.base_branch
        in_base = bool(base) and worktree.is_ancestor(repo, integ.branch, base)
        why = (f"contained in `{base}`" if in_base else "pushed to the remote" if integ.pushed
               else f"neither pushed nor merged into `{base or 'unknown base'}`")
        items.append(item("integration", integ.worktree, integ.branch, in_base or integ.pushed, why))

    if apply:
        by_id = {n.id: n for n in factory.nodes}
        for it in items:
            if it.remove:
                worktree.remove(repo, Path(it.path) if it.path else None, it.branch)
                if it.label in by_id:
                    worktree.delete_refs(repo, engine.attempts_prefix(factory, by_id[it.label]))
        gone = {it.label for it in items if it.remove}
        with state.transaction(folder) as f:
            for n in f.nodes:
                if n.id in gone:
                    n.worktree = n.branch = None
                    n.attempt_refs = []
            if "integration" in gone:
                f.integration.worktree, f.integration.cleaned = None, True
    return items


# --- verification of the integrated feature ---------------------------------

def set_plan_status(folder: Path, status: str) -> bool:
    """Sets `status:` in the frontmatter of plan.md; False when there is no plan or no frontmatter."""
    return artifacts.set_status(folder / "plan.md", status)


def verify_base(factory: Factory) -> str | None:
    """What the feature diff is taken from: the branch the units started from (it carries the
    documents and any earlier work of the branch), or the base branch when the work is on the
    feature branch itself (in place)."""
    if factory.policy.in_place:
        return factory.base_branch or None
    return factory.feature_branch or factory.base_branch or None


def render_verify_report(factory: Factory) -> str:
    v = factory.verification
    r = v.result
    if r is None:
        return ""
    names = {"approved": "Approved", "approved_with_minor_fixes": "Approved with minor fixes",
             "requires_changes": "Requires changes"}
    lines = [f"# Verification — {factory.feature}", "",
             f"**Assessment:** {names[r.assessment]} — verdict `{r.verdict}`  ",
             f"**Verified:** `{v.base}...{(v.head or '')[:12]}`", "", r.summary, ""]
    if r.findings:
        lines += ["## Findings", ""]
        for f in r.findings:
            where = f"{f.file}:{f.line}" if f.file and f.line else f.file
            owner = f" ({f.unit})" if f.unit else ""
            lines.append(f"- **{f.id}** · **{f.severity}**{owner} `{where}` {f.description}"
                         + (f" — _{f.suggestion}_" if f.suggestion else ""))
        lines.append("")
    if r.matrix:
        label = {"met": "✅ Met", "partial": "⚠️ Partial", "not_met": "❌ Not met",
                 "not_verifiable": "❔ Not verifiable"}
        lines += ["## Acceptance matrix", "",
                  "| Scenario | Unit | Level | Proves | Status | Evidence |",
                  "|----------|------|-------|--------|--------|----------|"]
        lines += [f"| {m.scenario} | {m.unit} | {m.level} | {m.proves} | {label[m.status]} | "
                  f"{m.evidence} |" for m in r.matrix]
        lines.append("")
    if r.pending_for_person:
        lines += ["## Pending for a person", ""] + [f"- {p}" for p in r.pending_for_person] + [""]
    return "\n".join(lines)


def no_commit(factory: Factory) -> bool:
    """The units ran in the project directory and the factory commits nothing (`--no-commit`)."""
    return not factory.policy.worktree and not factory.policy.in_place


def _git_project(repo: Path) -> bool:
    return worktree.toplevel(repo) is not None and worktree.has_commits(repo)


def workspace_scope(folder: Path, repo: Path, factory: Factory) -> tuple[str | None, list[str], str]:
    """What a feature without commits changed: (base to diff from or None, the files, a fingerprint).

    In a git project the files are the changes of the checkout outside the feature folder and
    `.claude/`, and the base is the branch recorded at init; outside git they are the files the
    units declared in their handoffs. The fingerprint (paths and contents) says whether the work
    changed since the last verification."""
    import hashlib
    if _git_project(repo):
        files = sorted(engine.undeclared_changes(repo, repo, folder))
        base = factory.base_branch if factory.base_branch and worktree.branch_exists(repo, factory.base_branch) else None
    else:
        files = sorted({f for n in factory.nodes if n.handoff for f in n.handoff.files})
        base = None
    digest = hashlib.sha1()
    for name in files:
        p = (repo / name)
        digest.update(name.encode() + b"\0")
        if p.is_file():
            digest.update(hashlib.sha1(p.read_bytes()).digest())
    return base, files, digest.hexdigest()[:16]


def _verify_cwd(factory: Factory, repo: Path) -> Path | None:
    if no_commit(factory):
        return repo if repo.exists() and factory.integration.status is NodeStatus.DONE else None
    integ = factory.integration
    if integ.cleaned or not integ.worktree:
        return None
    path = Path(integ.worktree)
    return path if path.exists() else None


def verify_feature(folder: Path, repo: Path, run: RunFn = agents.run) -> Outcome | None:
    """Verifies the integrated feature against the PRD and the spec (report only).

    Runs once per integration commit, in a clean agent session. The plan is `verifying` while it
    runs and afterwards, until the user concludes it. Returns an outcome only when the run must
    stop (usage limit, failure); None when the verification is on record.
    """
    factory = state.load(folder)
    cwd = _verify_cwd(factory, repo)
    scope = ""
    if no_commit(factory):  # nothing was committed: the scope is the files, the key their contents
        if not factory.policy.verify or cwd is None:
            return None
        base, files, head = workspace_scope(folder, repo, factory)
        scope = prompts.workspace_scope_text(base, files, in_git=_git_project(repo))
    else:
        base = verify_base(factory)
        if not factory.policy.verify or cwd is None or base is None or not worktree.toplevel(cwd):
            return None
        head = worktree.head(cwd)
    v = factory.verification
    if v.status is NodeStatus.DONE and v.head == head:
        return None  # already verified this integration
    if v.status is not NodeStatus.DONE and v.attempts >= factory.policy.max_attempts:
        return Outcome(ATTENTION, f"the verification failed and has no attempts left: {v.error} "
                                  "(`wfactory reset <folder> verify` to try again)")
    with state.transaction(folder) as f:
        f.verification.status, f.verification.error = NodeStatus.RUNNING, None
        f.verification.attempts += 1
        f.approvals = [a for a in f.approvals if a != "verify"]  # a new verification, a new decision
        policy = f.policy.model_copy(deep=True)
    set_plan_status(folder, "verifying")
    art = folder / "artifacts" / "_verify"  # run state: ignored by git, like the unit artifacts
    art.mkdir(parents=True, exist_ok=True)
    trace = art / "trace.jsonl"
    tests = factory.integration.tests
    suite = ("it passed" if tests and tests[-1].passed else "no suite was configured")
    result: VerifyResult | None = None
    cost, error = 0.0, None
    try:
        request = AgentRequest(role="reviewer", cwd=cwd, policy=policy,
                               stack=stacks.detect(repo), add_dirs=(folder,),
                               schema=VerifyResult, access="read_only_subagents",
                               resolved=engine._resolve(policy, repo, "reviewer", stacks.detect(repo)))
        res = asyncio.run(run(prompts.verify_prompt(folder, factory, base or "", head, suite, scope=scope), request,
                              trace_path=trace, timeout_s=policy.timeout_s_per_unit,
                              schema=VerifyResult))
        cost, result = res.cost_usd, res.output
    except AgentError as exc:
        if exc.rate_limited:
            with state.transaction(folder) as f:
                f.verification.status = NodeStatus.PENDING
                f.verification.attempts -= 1
                f.verification.cost_usd += exc.cost_usd
            return Outcome(RATE_LIMIT, f"verify: {exc}. Run `wfactory run` again after that",
                           exc.resets_at)
        cost, error = exc.cost_usd, f"verify: {exc}"
    except BaseException as exc:  # includes Ctrl+C: never leave it stuck in running
        with state.transaction(folder) as f:
            f.verification.status = NodeStatus.FAILED
            f.verification.error = f"{type(exc).__name__}: {exc}"
        raise
    with state.transaction(folder) as f:
        v = f.verification
        v.cost_usd += cost
        v.trace, v.base, v.head, v.error = str(trace), base, head, error
        if result is None:
            v.status = NodeStatus.FAILED
        else:
            v.status, v.result = NodeStatus.DONE, result
            v.report = str(art / "verify.md")
    factory = state.load(folder)
    if result is None:
        return Outcome(ATTENTION, error or "the verification failed")
    (art / "verify.md").write_text(render_verify_report(factory))
    return None


def fix_problem(factory: Factory, folder: Path) -> str | None:
    """Why the findings cannot be fixed now (`wfactory fix`); None when they can."""
    v = factory.verification
    if v.status is not NodeStatus.DONE or v.result is None:
        return "there is no finished verification to fix"
    if "verify" in factory.approvals:
        return "the verification was already concluded; reset it (`wfactory reset <folder> verify`) to look again"
    if factory.integration.pr_url or factory.integration.pushed:
        return "the branch was already published; fix it with a new commit and a new pull request review"
    if factory.policy.max_verify_fix_rounds == 0:
        return "fix rounds at the verify gate are off in this policy (`max_verify_fix_rounds`)"
    if v.fix_rounds >= factory.policy.max_verify_fix_rounds:
        return (f"{v.fix_rounds} fix round(s) were already taken (the limit is "
                f"{factory.policy.max_verify_fix_rounds}); conclude the verification, or fix by hand")
    if _verify_cwd(factory, engine.repo_root(folder)) is None:
        return "there is nothing to fix in: the integration worktree was already cleaned; fix it by hand"
    return None


def _tracked_outside(cwd: Path, repo: Path, folder: Path) -> list[str]:
    """Tracked files with uncommitted changes, outside the feature folder and `.claude/`: real work.
    Untracked files (test caches, build output) are left out: the suite makes them."""
    tracked = set(worktree.tracked_changes(cwd))
    return [p for p in engine.undeclared_changes(cwd, repo, folder) if p in tracked]


def fix_verification(folder: Path, feedback: str = "", finding_ids: list[str] | None = None, *,
                     repo: Path | None = None, run: RunFn = agents.run) -> VerifyResult | None:
    """One round of fixes at the verify gate: an implementer works in the integration worktree on
    the findings and the person's comments, the suite runs, the result is committed and the
    verification goes back to pending, so the next `run` verifies the new commit.

    `finding_ids` picks findings by id; by default the blocking ones (critical and high). With no
    finding and no feedback there is nothing to do. Raises UnitError when it cannot finish.
    """
    folder = folder.resolve()
    repo = (repo or engine.repo_root(folder)).resolve()
    factory = state.load(folder)
    problem = fix_problem(factory, folder)
    if problem:
        raise UnitError(problem)
    result = factory.verification.result
    assert result is not None
    if finding_ids:
        wanted = {i.upper() for i in finding_ids}
        unknown = wanted - {f.id.upper() for f in result.findings}
        if unknown:
            raise UnitError(f"the verification has no finding {', '.join(sorted(unknown))} "
                            f"(have: {', '.join(f.id for f in result.findings) or 'none'})")
        findings = [f for f in result.findings if f.id.upper() in wanted]
    else:
        findings = list(result.blocking)
    if not findings and not feedback.strip():
        raise UnitError("nothing to fix: no critical or high finding, and no comments; "
                        "say what to change or pick findings by id")
    cwd = _verify_cwd(factory, repo)
    assert cwd is not None
    if factory.policy.in_place and factory.feature_branch:
        current = worktree.current_branch(cwd)
        if current != factory.feature_branch:
            raise UnitError(f"the project is on `{current or 'a detached HEAD'}`, not on "
                            f"`{factory.feature_branch}`; run `git switch {factory.feature_branch}`")
    nc = no_commit(factory)  # the work is uncommitted by design: nothing to protect, nothing to commit
    left = [] if nc else _tracked_outside(cwd, repo, folder)  # untracked caches of the suite do not count
    if left:
        raise UnitError(f"{cwd} has uncommitted changes ({', '.join(left[:8])}); commit or discard them first")
    art = folder / "artifacts" / "_verify"
    art.mkdir(parents=True, exist_ok=True)
    n = factory.verification.fix_rounds + 1
    trace = art / f"fix-{n}-trace.jsonl"
    policy = factory.policy.model_copy(deep=True)
    stack = stacks.detect(repo)
    base = None if nc else worktree.head(cwd)

    async def call(text: str, session: str | None):
        request = AgentRequest(role="implementer", cwd=cwd, policy=policy, stack=stack, add_dirs=(folder,),
                               resume=session, schema=Handoff,
                               resolved=engine._resolve(policy, repo, "implementer", stack))
        return await run(text, request, trace_path=trace, timeout_s=policy.timeout_s_per_unit, schema=Handoff)

    def spent(cost: float) -> None:
        with state.transaction(folder) as f:
            f.verification.cost_usd += cost

    cost = 0.0
    try:
        res = asyncio.run(call(prompts.verify_fix_prompt(factory, findings, feedback,
                                                          factory.verification.report or "verify.md"), None))
        cost += res.cost_usd
        handoff, session = res.output, res.session_id
        rounds = 0
        while True:
            if base:
                worktree.unwind(cwd, base)  # the agent must not commit: keep its changes for our commit
            if handoff.status != "done":
                raise UnitError(f"the fix stopped ({handoff.status}): {handoff.notes or 'see the trace'}")
            runs, failed = _suite(folder, cwd, state.load(folder))
            if failed is None:
                break
            if rounds >= policy.max_test_fix_rounds:
                raise UnitError(f"tests still failing after {rounds} fix round(s): `{failed}`")
            rounds += 1
            res = asyncio.run(call(prompts.test_fix_prompt(runs[-1]), session))
            cost += res.cost_usd
            handoff, session = res.output, res.session_id or session
    except AgentError as exc:
        spent(cost + exc.cost_usd)
        raise UnitError(f"fix: {exc}") from exc
    except BaseException:
        spent(cost)
        raise
    ids = ", ".join(f.id for f in findings) or "comments"
    if not nc:
        files = list(handoff.files)  # what it declared, plus the tracked files it changed (the tree was clean)
        files += [p for p in _tracked_outside(cwd, repo, folder) if p not in files]
        worktree.commit(cwd, f"fix({factory.feature}): verification adjustments ({ids})", files or None)
    with state.transaction(folder) as f:
        v = f.verification
        v.cost_usd += cost
        v.fix_rounds += 1
        v.status, v.attempts, v.error, v.result, v.head = NodeStatus.PENDING, 0, None, None, None
        f.approvals = [a for a in f.approvals if a != "verify"]
        f.integration.tests = runs
        if not nc:
            f.integration.tested_head = _tested_key(cwd, f)
    return result


def _verify_outcome(factory: Factory) -> Outcome | None:
    """The `verify` gate: report the result and wait for the decision to conclude."""
    v = factory.verification
    if v.status is not NodeStatus.DONE or v.result is None:
        return None
    r = v.result
    counts: dict[str, int] = {}
    for f in r.findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1
    found = ", ".join(f"{n} {k}" for k, n in counts.items()) or "no findings"
    not_met = sum(1 for m in r.matrix if m.status in ("not_met", "partial"))
    text = (f"verification {r.assessment.replace('_', ' ')} ({found}; {not_met} scenario(s) not fully "
            f"met; {len(r.pending_for_person)} pending for a person). Report: {v.report}")
    gates = factory.policy.active_gates()
    if "verify" in gates and "verify" not in factory.approvals:
        return Outcome(GATE, f"gate verify: {text}. Conclude with `wfactory approve <folder> "
                             "verify` and `wfactory run` again, or `wfactory fix <folder>` to fix what it found first")
    return None


# --- scheduler ------------------------------------------------------------

def _run_pool(folder: Path, repo: Path, run: RunFn, workers: int) -> Outcome | None:
    """Runs units dynamically as worker slots free up, integrating completed units along the way."""
    def one(node_id: str) -> UnitError | None:
        try:
            engine.run_unit(folder, node_id, repo=repo, run=run)
        except UnitError as exc:
            return exc
        return None

    in_flight: dict[Future[UnitError | None], str] = {}
    stop_reason: Outcome | None = None

    def submit_ready(pool: ThreadPoolExecutor) -> None:
        if stop_reason is not None or len(in_flight) >= workers:
            return
        factory = state.load(folder)
        running_ids = set(in_flight.values())
        candidates = [n for n in state.runnable(factory) if n.id not in running_ids]
        for node in candidates[: workers - len(in_flight)]:
            in_flight[pool.submit(one, node.id)] = node.id

    with ThreadPoolExecutor(max_workers=workers) as pool:
        submit_ready(pool)
        while in_flight:
            done_futs, _ = wait(in_flight, return_when=FIRST_COMPLETED)
            errors: list[UnitError] = []
            for fut in done_futs:
                in_flight.pop(fut)
                err = fut.result()
                if err is not None:
                    errors.append(err)

            if stop_reason is not None:
                continue

            if errors:
                limited = [e for e in errors if isinstance(e, engine.RateLimited)]
                if limited:
                    stop_reason = Outcome(
                        RATE_LIMIT,
                        f"{limited[0]}. Nothing was lost or counted as an attempt; "
                        "run `wfactory run` again after that",
                        limited[0].resets_at,
                    )
                else:
                    stop_reason = Outcome(ATTENTION, "; ".join(str(e) for e in errors))
            else:
                # Submit newly unblocked units before integrating so free slots don't wait on the suite.
                submit_ready(pool)

            with state.transaction(folder) as changed:  # units changed: integrate again
                changed.integration.status = NodeStatus.PENDING
            problem = integrate_done(folder, repo)  # early: conflicts surface with the unit
            if problem and stop_reason is None:
                stop_reason = Outcome(ATTENTION, problem)

    return stop_reason


def _run_units(folder: Path, repo: Path, run: RunFn,
               ids: list[str]) -> tuple[str | None, engine.RateLimited | None]:
    """Runs a batch of units (in parallel when there is more than one).

    Returns (error, the usage limit error when the account hit it).
    """
    def one(node_id: str) -> UnitError | None:
        try:
            engine.run_unit(folder, node_id, repo=repo, run=run)
        except UnitError as exc:
            return exc
        return None

    if len(ids) == 1:
        errors = [e for e in [one(ids[0])] if e]
    else:
        with ThreadPoolExecutor(max_workers=len(ids)) as pool:
            errors = [e for e in pool.map(one, ids) if e]
    limited = [e for e in errors if isinstance(e, engine.RateLimited)]
    if limited:  # one message is enough: every unit hit the same limit
        return str(limited[0]), limited[0]
    return "; ".join(str(e) for e in errors) or None, None


def _describe(nodes: list[Node]) -> str:
    return ", ".join(f"{n.id} ({n.status.value})" for n in nodes)


def advance(folder: Path, *, repo: Path | None = None, run: RunFn = agents.run,
            parallel: int | None = None, gh: GhFn = gh_create) -> Outcome:
    """Takes the feature forward: stages, units, integration and PR, honouring the gates."""
    folder = folder.resolve()
    repo = (repo or engine.repo_root(folder)).resolve()
    reason = wrong_branch(repo, state.load(folder))
    if reason:
        return Outcome(ATTENTION, reason)

    # 1. Stages before the plan
    while True:
        factory = _sync_gates(folder)
        gate = state.pending_gate(factory, folder)
        if gate:
            doc = state.GATE_DOCS.get(gate, f"{gate}.md")
            return Outcome(GATE, f"gate {gate}: review {doc} and approve it with "
                                 f"`wfactory approve <folder> {gate}`")
        st = next((s for s in factory.stages if s.status is not NodeStatus.DONE), None)
        if st is None:
            break
        if st.status is NodeStatus.NEEDS_HUMAN:
            return Outcome(ATTENTION, f"stage {st.name} is waiting for answers "
                                      f"(`wfactory answer <folder> {st.name}`)")
        if st.status is NodeStatus.RUNNING:
            return Outcome(ATTENTION, f"stage {st.name} is marked as running; if it is stuck, "
                                      f"`wfactory reset <folder> {st.name}`")
        if st.attempts >= factory.policy.max_attempts:
            return Outcome(ATTENTION, f"stage {st.name} is {st.status.value} and has no "
                                      f"attempts left: {st.error}")
        try:
            run_stage(folder, st.name, repo=repo, run=run)
        except engine.RateLimited as exc:
            return Outcome(RATE_LIMIT, f"{exc}. Run `wfactory run` again after that", exc.resets_at)

    # 2. Units
    factory = state.load(folder)
    if not factory.nodes:
        return Outcome(ATTENTION, "the plan has no units")
    if artifacts.read_status(folder / "plan.md") in ("draft", "approved"):
        set_plan_status(folder, "implementing")  # never lowers verifying or done
    # The units start from the feature branch: whatever changed in the documents goes in first.
    sync_docs(folder, repo, factory, f"docs({factory.feature}): update the feature documents")
    # A broken integration (left by an earlier run) would break every unit that starts from it:
    # check it before spending any agent run. Cheap when nothing changed since the last green run.
    problem = integrate_done(folder, repo)
    if problem:
        return Outcome(ATTENTION, problem)
    gates = factory.policy.active_gates()
    isolated = factory.policy.worktree and worktree.toplevel(repo) is not None
    workers = (parallel or factory.policy.parallel) if isolated else 1
    if workers > 1 and "unit" not in gates:
        stop = _run_pool(folder, repo, run, workers)
        if stop is not None:
            return stop
    else:
        while True:
            factory = state.load(folder)
            candidates = state.runnable(factory)
            if factory.policy.in_place:  # a retry first: it resumes on what it left in the checkout
                candidates.sort(key=lambda n: n.status is NodeStatus.PENDING)
            batch = candidates[:workers]
            if not batch:
                break
            error, limited = _run_units(folder, repo, run, [n.id for n in batch])
            with state.transaction(folder) as changed:  # units changed: integrate again
                changed.integration.status = NodeStatus.PENDING
            problem = integrate_done(folder, repo)  # early: conflicts surface with the unit
            if problem:
                return Outcome(ATTENTION, problem)
            if limited:
                return Outcome(RATE_LIMIT, f"{error}. Nothing was lost or counted as an attempt; "
                                           "run `wfactory run` again after that", limited.resets_at)
            if error:
                return Outcome(ATTENTION, error)
            factory = state.load(folder)
            if "unit" in gates and any(n.status is not NodeStatus.DONE for n in factory.nodes):
                ran = _describe([factory.node(n.id) for n in batch])
                return Outcome(GATE, f"gate unit: {ran}. Review and run `wfactory run` again "
                                     "to continue")
    factory = state.load(folder)
    open_ = [n for n in factory.nodes if n.status is not NodeStatus.DONE]
    if open_:
        stuck = [n for n in open_ if n.status is not NodeStatus.PENDING]
        return Outcome(ATTENTION, f"units that need attention: {_describe(stuck)}"
                       + (f"; waiting: {', '.join(n.id for n in open_ if n not in stuck)}"
                          if len(stuck) < len(open_) else ""))

    # 3. Integration
    if factory.integration.status is not NodeStatus.DONE:
        integrate(folder, repo)
        factory = state.load(folder)
        if factory.integration.status is not NodeStatus.DONE:
            return Outcome(ATTENTION, f"integration failed: {factory.integration.error}")

    # 3b. Verification of the integrated feature against the PRD and the spec
    stop = verify_feature(folder, repo, run)
    if stop:
        return stop
    factory = state.load(folder)
    stop = _verify_outcome(factory)
    if stop:
        return stop

    # 4. PR
    integ = factory.integration
    if integ.cleaned:
        return Outcome(COMPLETE, "complete; the worktrees were already removed"
                       + (f"; PR: {integ.pr_url}" if integ.pr_url else ""))
    if integ.pr_url:
        return Outcome(COMPLETE, f"complete; PR: {integ.pr_url}")
    if not integ.branch:
        return Outcome(COMPLETE, "complete (no worktree: the work is in the project directory)")
    if not factory.policy.open_pr:
        return Outcome(COMPLETE, f"complete; branch `{integ.branch}` (PR turned off in the policy)")
    if not worktree.remote_url(repo):
        return Outcome(COMPLETE, f"complete; branch `{integ.branch}` (no `origin` remote, "
                                 "PR not opened)")
    if "pr" in gates and "pr" not in factory.approvals:
        return Outcome(GATE, f"gate pr: branch `{integ.branch}` is ready. Push it and open "
                             "the PR with `wfactory approve <folder> pr` and `wfactory run` again")
    error = publish(folder, gh)
    if error:
        return Outcome(ATTENTION, f"publishing failed: {error}")
    return Outcome(COMPLETE, f"complete; PR: {state.load(folder).integration.pr_url}")
