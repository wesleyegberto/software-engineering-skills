import json
import os
import re
import subprocess
import threading
from pathlib import Path

import pytest
from claude_agent_sdk import ResultMessage

from workflow_factory import engine, pipeline, plan, profiles, prompts, stacks, state, tester, worktree
from workflow_factory.cli import main
from workflow_factory.models import GateResult
from workflow_factory.models import (Factory, Finding, Handoff, Node, NodeStatus, Policy,
                                    Readiness, Review, Stage)
from workflow_factory.runner import PROFILES, AgentError, AgentResult, build_options, run_agent

PLAN = """---
title: Plan — Export
status: draft
---
# Plan: Export

## Architectural Decisions
Use the existing exporter.

---

## Technical Enablers

## Enabler 1: Create schema
**Blocks:** Story 1, Story 2

### Tasks
1. [ ] **[Database]** add table

### Acceptance Criteria
- [ ] migration applies

---

## User Stories

## Story 1: Export orders
**Description:** As a user, I want to export
**Depends on:** Enabler 1
**Blocks:** none

### Acceptance Criteria
- [ ] csv is generated

## Story 2: List exports
**Depends on:** Enabler 1, Story 1

### Acceptance Criteria
- [ ] list is shown
"""


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture
def project(tmp_path: Path) -> tuple[Path, Path]:
    """Git repo with an imported plan. Returns (repo, feature folder)."""
    repo = tmp_path / "repo"
    folder = repo / ".specs" / "features" / "2026-01-01-export"
    folder.mkdir(parents=True)
    (folder / "plan.md").write_text(PLAN)
    (repo / "pyproject.toml").write_text("[project]\nname='x'\n")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    _git(repo, "add", "pyproject.toml")
    _git(repo, "commit", "-q", "-m", "init")
    assert main(["init", str(folder), "--no-tests"]) == 0  # suite: see "test step"
    return repo, folder


APPROVED = Review(verdict="approved")


def _agent(handoff, calls: list | None = None, touch=None, reviews=()):
    """Simulated agent. `handoff` and `reviews` are consumed in order (the last one repeats);
    an item that is an exception is raised. Reviews not given approve. `touch` is the file
    the implementer creates in the cwd on every call (list: one per call; None creates nothing)."""
    handoffs = list(handoff) if isinstance(handoff, list) else [handoff]
    verdicts = list(reviews) or [APPROVED]

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        role = "reviewer" if schema is Review else "implementer"
        if calls is not None:
            calls.append((prompt, options, role))
        queue = verdicts if role == "reviewer" else handoffs
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if role == "implementer" and touch:
            name = (touch.pop(0) if len(touch) > 1 else touch[0]) if isinstance(touch, list) else touch
            if name:
                (Path(options.cwd) / name).write_text("x")
        if isinstance(item, BaseException):
            raise item
        cost = 0.1 if role == "reviewer" else 0.5
        return AgentResult(item, cost_usd=cost, session_id=f"{role}-sess", num_turns=2)
    return run


# --- plan and stacks ------------------------------------------------------

def test_import_plan_builds_dag_from_depends_on_and_blocks(project):
    _, folder = project
    f = state.load(folder)
    assert [(n.id, n.kind, n.title, n.depends_on) for n in f.nodes] == [
        ("E1", "enabler", "Create schema", []),
        ("S1", "story", "Export orders", ["E1"]),
        ("S2", "story", "List exports", ["E1", "S1"]),
    ]
    assert {n.stack for n in f.nodes} == {"python"}
    assert f.feature == "2026-01-01-export"


def test_unit_block_stops_at_next_section():
    blocks = plan.unit_blocks(PLAN)
    assert blocks["E1"].startswith("## Enabler 1: Create schema")
    assert "migration applies" in blocks["E1"]
    assert "User Stories" not in blocks["E1"] and "Story 1" not in blocks["E1"].split("\n", 2)[2]
    assert "list is shown" not in blocks["S1"]


def test_import_plan_without_units_fails(tmp_path):
    (tmp_path / "plan.md").write_text("# Plan\nnothing here\n")
    with pytest.raises(ValueError, match="no '## Enabler N"):
        plan.import_plan(tmp_path, tmp_path)


def test_stack_detection_and_fullstack_pick(tmp_path):
    (tmp_path / "pom.xml").write_text("")
    (tmp_path / "package.json").write_text("{}")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "App.tsx").write_text("")
    found = stacks.detect(tmp_path)
    assert found == ["java", "react"]
    assert stacks.pick(found, "1. [ ] **[Frontend]** screen") == "react"
    assert stacks.pick(found, "1. [ ] **[Backend]** endpoint") == "java"
    assert stacks.pick([], "x") is None


# --- state ----------------------------------------------------------------

def test_validate_dag_detects_cycle_and_missing():
    f = Factory(feature="f", nodes=[Node(id="E1", kind="enabler", title="a", depends_on=["S1"]),
                                   Node(id="S1", kind="story", title="b", depends_on=["E1"])])
    with pytest.raises(ValueError, match="cycle"):
        state.validate_dag(f)
    f.nodes[0].depends_on = ["X9"]
    with pytest.raises(ValueError, match="unknown unit"):
        state.validate_dag(f)


def test_transaction_serializes_concurrent_updates(project):
    _, folder = project

    def bump():
        for _ in range(25):
            with state.transaction(folder) as f:
                f.node("E1").attempts += 1

    threads = [threading.Thread(target=bump) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert state.load(folder).node("E1").attempts == 100


def test_transaction_does_not_save_on_error(project):
    _, folder = project
    with pytest.raises(RuntimeError):
        with state.transaction(folder) as f:
            f.node("E1").attempts = 9
            raise RuntimeError("boom")
    assert state.load(folder).node("E1").attempts == 0


def test_save_creates_and_updates_implementation_status(project):
    _, folder = project
    status_file = folder / "implementation-status.md"
    assert status_file.exists()
    content = status_file.read_text()
    assert "# Implementation Status: 2026-01-01-export" in content
    assert "## Technical Enablers" in content
    assert "| E1 | Create schema | ⏳ Pending | — | — | — |" in content
    assert "## User Stories" in content
    assert "| S1 | Export orders | E1 | ⏳ Pending | — | — | — |" in content
    assert "### Summary" in content
    assert "- **Total units:** 3 (1 enablers, 2 stories)" in content

    # Moves a unit to DONE and checks that the file is updated
    with state.transaction(folder) as f:
        node = f.node("E1")
        node.status = NodeStatus.DONE
        node.stack = "python"
        node.handoff = Handoff(status="done", files=["a.py"], notes="Migration created successfully")
        node.tests = [tester.TestRun(command="pytest", passed=True)]
        node.reviews = [Review(verdict="approved")]

    updated = status_file.read_text()
    assert "| E1 | Create schema | ✅ Done | ✅ pass | ✅ Approved | `artifacts/python/e1-create-schema/` |" in updated
    assert "- **E1:** Migration created successfully" in updated
    assert "- **Completed:** 1/3" in updated


def test_render_implementation_status_with_integration():
    f = Factory(
        feature="2026-05-01-feature",
        nodes=[
            Node(id="S1", kind="story", title="First story", status=NodeStatus.DONE, slug="s1-first", stack="node"),
        ],
    )
    f.integration.status = NodeStatus.DONE
    f.integration.branch = "factory/2026-05-01-feature/integration"
    f.integration.tests = [tester.TestRun(command="npm test", passed=True)]
    f.integration.pr_url = "https://github.com/org/repo/pull/42"

    md = state.render_implementation_status(f)
    assert "## Feature Verification" in md
    assert "✅ Integrated into `factory/2026-05-01-feature/integration`" in md
    assert "`npm test` passed" in md
    assert "https://github.com/org/repo/pull/42" in md
    assert "- **Status:** Complete" in md


def test_implementation_status_not_created_without_nodes(tmp_path):
    f = Factory(feature="empty-feature", stages=[Stage(name="readiness")])
    folder = tmp_path / "feat"
    folder.mkdir()
    state.save(folder, f)
    assert not (folder / "implementation-status.md").exists()


# --- lifecycle ------------------------------------------------------------

def test_done_unit_commits_in_its_own_worktree(project):
    repo, folder = project
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done", files=["a.py"],
                           criteria_verified=["migration applies"]), calls, touch="a.py"))
    assert node.status is NodeStatus.DONE and node.attempts == 1 and node.cost_usd == pytest.approx(0.6)
    assert node.handoff.criteria_verified == ["migration applies"]
    wt = Path(node.worktree)
    assert wt.parent == repo / ".wfactory" / "worktrees" and node.branch.startswith("factory/")
    assert _git(wt, "log", "-1", "--format=%s") == "feat(2026-01-01-export): E1 Create schema"
    assert not (repo / "a.py").exists()  # isolated from the main checkout
    prompt, options, _ = calls[0]
    assert "## Enabler to implement" in prompt and "migration applies" in prompt
    assert "python:python-feature-development" in prompt and str(folder / "plan.md") in prompt
    assert Path(options.cwd) == wt and folder in options.add_dirs
    assert (Path(node.trace).parent).is_dir()


def test_dependent_unit_starts_from_dependency_branch(project):
    _, folder = project
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), touch="schema.sql"))
    seen: list = []
    engine.run_unit(folder, "S1", run=_agent(Handoff(status="done"), seen))
    assert (Path(seen[0][1].cwd) / "schema.sql").exists()


def test_preconditions_do_not_change_state(project):
    _, folder = project
    with pytest.raises(engine.UnitError, match="not done yet: E1"):
        engine.run_unit(folder, "S1", run=_agent(Handoff(status="done")))
    with pytest.raises(engine.UnitError, match="unknown unit"):
        engine.run_unit(folder, "Z9", run=_agent(Handoff(status="done")))
    assert state.load(folder).node("S1").status is NodeStatus.PENDING
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="done")))
    with pytest.raises(engine.UnitError, match="is already done"):
        engine.run_unit(folder, "E1", run=_agent(Handoff(status="done")))


def test_agent_failure_keeps_cost_and_respects_max_attempts(project):
    _, folder = project
    boom = AgentError("agente falhou (error_max_turns)", cost_usd=1.25, session_id="s1",
                      permission_denials=["WebFetch"])
    node = engine.run_unit(folder, "E1", run=_agent(boom))
    assert (node.status, node.cost_usd, node.session_id) == (NodeStatus.FAILED, 1.25, "s1")
    assert node.permission_denials == ["WebFetch"] and "error_max_turns" in node.error
    calls: list = []
    engine.run_unit(folder, "E1", run=_agent(boom, calls))
    assert "## Previous attempt" in calls[0][0] and "error_max_turns" in calls[0][0]
    with pytest.raises(engine.UnitError, match="max_attempts"):
        engine.run_unit(folder, "E1", run=_agent(Handoff(status="done")))
    assert state.load(folder).node("E1").cost_usd == 2.5
    engine.reset_unit(folder, "E1")
    assert engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"))).status is NodeStatus.DONE


def test_unexpected_exception_never_leaves_unit_running(project):
    _, folder = project
    with pytest.raises(KeyboardInterrupt):
        engine.run_unit(folder, "E1", run=_agent(KeyboardInterrupt()))
    node = state.load(folder).node("E1")
    assert node.status is NodeStatus.FAILED and "KeyboardInterrupt" in node.error


def test_needs_human_then_answer_resumes_session(project):
    _, folder = project
    asked = Handoff(status="needs_human", questions=["Which column?"])
    node = engine.run_unit(folder, "E1", run=_agent(asked))
    assert node.status is NodeStatus.NEEDS_HUMAN and node.handoff.questions == ["Which column?"]
    assert "Which column?" in state.render_status(state.load(folder))
    with pytest.raises(engine.UnitError, match="wfactory answer"):
        engine.run_unit(folder, "E1", run=_agent(Handoff(status="done")))
    calls: list = []
    node = engine.answer_unit(folder, "E1", "use order_id", run=_agent(Handoff(status="done"), calls))
    prompt, options, _ = calls[0]
    assert "use order_id" in prompt and options.resume == "implementer-sess"
    assert node.status is NodeStatus.DONE and node.attempts == 1 and node.cost_usd == pytest.approx(1.1)


def test_done_with_unmet_criteria_becomes_blocked(project):
    _, folder = project
    node = engine.run_unit(folder, "E1", run=_agent(
        Handoff(status="done", criteria_unmet=["migration applies"])))
    assert node.status is NodeStatus.BLOCKED and "unmet criteria" in node.error


def test_no_worktree_policy_runs_in_repo(project):
    repo, folder = project
    assert main(["init", str(folder), "--force", "--no-worktree"]) == 0
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls))
    assert Path(calls[0][1].cwd) == repo.resolve() and node.worktree is None


def test_cli_errors_and_status(project, capsys):
    _, folder = project
    assert main(["init", str(folder)]) == 2  # already exists
    assert main(["run-unit", str(folder), "S1"]) == 2
    assert main(["status", str(folder / "missing")]) == 2
    assert main(["status", str(folder)]) == 0
    assert "Export orders" in capsys.readouterr().out


def test_worktree_merge_conflict_is_reported(project):
    repo, _ = project
    for name in ("a", "b"):
        path, _branch = worktree.ensure(repo, "f", name, [])
        (path / "pyproject.toml").write_text(name)
        worktree.commit(path, f"change {name}")
    with pytest.raises(worktree.WorktreeError, match="conflict"):
        worktree.ensure(repo, "f", "c", ["factory/f/a", "factory/f/b"])


def test_commit_takes_only_declared_files(project):
    _, folder = project
    _with_tests(folder, "echo cache > junk.pyc", max_review_rounds=0)  # the suite leaves junk
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done", files=["a.py"]), touch="a.py"))
    wt = Path(node.worktree)
    assert _git(wt, "show", "--name-only", "--format=", "HEAD") == "a.py"
    assert node.status is NodeStatus.DONE and "junk.pyc" in node.warnings[0]
    assert "warning: left out of the commit" in state.render_status(state.load(folder))


def test_commit_fails_when_declared_files_have_no_changes(project):
    _, folder = project
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done", files=["other.py"]), touch="a.py"))
    assert node.status is NodeStatus.FAILED and "a.py" in node.error


def test_commit_accepts_absolute_paths_and_deletions(project):
    repo, _ = project
    path, _b = worktree.ensure(repo, "f", "x", [])
    (path / "pyproject.toml").unlink()
    (path / "new.py").write_text("x")
    left = worktree.commit(path, "m", ["pyproject.toml", str(path / "new.py"), "/etc/hosts"])
    assert left == [] and _git(path, "show", "--name-status", "--format=", "HEAD").split() == [
        "A", "new.py", "D", "pyproject.toml"]


def test_next_reports_ready_attention_and_completion(project, capsys):
    _, folder = project
    assert main(["next", str(folder)]) == 0
    assert capsys.readouterr().out.splitlines() == ["ready: E1", "attention: -", "waiting: S1 S2"]
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="needs_human", questions=["?"])))
    assert main(["next", str(folder)]) == 1  # nothing ready, but not finished
    assert "attention: E1 (needs_human)" in capsys.readouterr().out
    engine.answer_unit(folder, "E1", "x", run=_agent(Handoff(status="done")))
    for unit in ("S1", "S2"):
        assert main(["next", str(folder)]) == 0
        assert f"ready: {unit}" in capsys.readouterr().out
        engine.run_unit(folder, unit, run=_agent(Handoff(status="done")))
    assert main(["next", str(folder)]) == 3
    assert capsys.readouterr().out.splitlines() == ["ready: -", "attention: -", "waiting: -"]


# --- review loop ----------------------------------------------------------

def _changes(desc="null check missing", severity="high"):
    return Review(verdict="changes_requested", summary="needs work",
                  findings=[Finding(severity=severity, file="a.py", line=3, description=desc)])


def test_review_requests_changes_then_approves(project):
    _, folder = project
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(
        Handoff(status="done"), calls, touch="a.py", reviews=[_changes(), APPROVED]))
    assert [c[2] for c in calls] == ["implementer", "reviewer", "implementer", "reviewer"]
    review_prompt, review_opts, _ = calls[1]
    assert "git diff HEAD" in review_prompt and "migration applies" in review_prompt
    assert review_opts.resume is None and review_opts.access == "read_only"
    fix_prompt, fix_opts, _ = calls[2]
    assert "null check missing" in fix_prompt and "a.py:3" in fix_prompt
    assert fix_opts.resume == "implementer-sess"  # the fix runs in the same implementer session
    assert node.status is NodeStatus.DONE and len(node.reviews) == 2
    assert node.cost_usd == pytest.approx(1.2) and node.session_id == "implementer-sess"
    assert _git(Path(node.worktree), "log", "-1", "--format=%s").startswith("feat(")


def test_review_rounds_are_bounded_and_nothing_is_committed(project):
    _, folder = project
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(
        Handoff(status="done"), calls, touch="a.py", reviews=[_changes()]))
    # 2 fix rounds (default): implementer + 3 reviews + 2 fixes
    assert [c[2] for c in calls].count("reviewer") == 3 and len(calls) == 6
    assert node.status is NodeStatus.BLOCKED and "2 fix round(s)" in node.error
    # nothing committed by the unit: the worktree is still at the tip of the feature branch
    assert _git(Path(node.worktree), "rev-parse", "HEAD") == _git(Path(node.worktree), "rev-parse", "feature/2026-01-01-export")
    assert "review [high] a.py:3 null check missing" in state.render_status(state.load(folder))
    retry: list = []
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), retry))
    assert "null check missing" in retry[0][0]  # the new attempt knows the findings


def test_approved_verdict_with_high_finding_still_blocks(project):
    _, folder = project
    sloppy = Review(verdict="approved", findings=[Finding(severity="critical", description="sql injection")])
    calls: list = []
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls, reviews=[sloppy, APPROVED]))
    assert "sql injection" in calls[2][0]


def test_medium_findings_do_not_block(project):
    _, folder = project
    minor = Review(verdict="approved", findings=[Finding(severity="medium", description="naming")])
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls, reviews=[minor]))
    assert len(calls) == 2 and node.status is NodeStatus.DONE


def test_review_is_skipped_when_disabled_or_unit_not_done(project):
    _, folder = project
    calls: list = []
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="needs_human", questions=["?"]), calls))
    assert [c[2] for c in calls] == ["implementer"]
    engine.reset_unit(folder, "E1")
    with state.transaction(folder) as f:
        f.policy.max_review_rounds = 0
    calls.clear()
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls))
    assert [c[2] for c in calls] == ["implementer"] and node.status is NodeStatus.DONE


def test_fix_round_can_end_in_needs_human(project):
    _, folder = project
    node = engine.run_unit(folder, "E1", run=_agent(
        [Handoff(status="done"), Handoff(status="needs_human", questions=["keep API?"])],
        reviews=[_changes()]))
    assert node.status is NodeStatus.NEEDS_HUMAN and len(node.reviews) == 1


def test_reviewer_failure_keeps_implementer_session_and_cost(project):
    _, folder = project
    boom = AgentError("timeout after 10s", cost_usd=0.3, session_id="reviewer-x")
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), reviews=[boom]))
    assert node.status is NodeStatus.FAILED and node.error.startswith("reviewer: timeout")
    assert node.session_id == "implementer-sess" and node.cost_usd == pytest.approx(0.8)
    assert node.handoff.status == "done"


def test_internal_review_is_skipped_only_when_the_factory_reviews(project):
    _, folder = project
    calls: list = []
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls))
    assert "## External review (factory mode)" in calls[0][0]
    engine.reset_unit(folder, "E1")
    with state.transaction(folder) as f:
        f.policy.max_review_rounds = 0  # no factory review: the skill keeps its own
        f.node("E1").status = NodeStatus.PENDING
    calls.clear()
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls))
    assert "External review" not in calls[0][0]


# --- test step ------------------------------------------------------------

def _with_tests(folder: Path, command: str, **policy) -> None:
    with state.transaction(folder) as f:
        f.policy.test_commands = {"*": command}
        for key, value in policy.items():
            setattr(f.policy, key, value)


def test_failing_suite_goes_back_to_implementer_before_review(project):
    _, folder = project
    _with_tests(folder, "echo checking && test -f fixed.txt")
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls,
                                                    touch=[None, "fixed.txt"]))
    # implementer -> suite fails -> fix -> suite passes -> only then the review
    assert [c[2] for c in calls] == ["implementer", "implementer", "reviewer"]
    fix_prompt, fix_opts, _ = calls[1]
    assert "test -f fixed.txt" in fix_prompt and "exited with code 1" in fix_prompt
    assert "checking" in fix_prompt and fix_opts.resume == "implementer-sess"
    assert [t.passed for t in node.tests] == [False, True] and node.status is NodeStatus.DONE
    log = Path(node.tests[0].log).read_text()
    assert log.count("===== $ echo checking") == 2 and Path(node.tests[0].log).name == "test-output.log"
    assert Path(node.tests[0].log).parent == Path(node.trace).parent


def test_suite_still_failing_blocks_without_review_or_commit(project):
    _, folder = project
    _with_tests(folder, "echo boom-output; exit 3")
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls, touch="a.py"))
    assert [c[2] for c in calls] == ["implementer"] * 3  # 1 + 2 fix rounds, no review
    assert node.status is NodeStatus.BLOCKED and "tests still failing after 2 fix round(s)" in node.error
    assert len(node.tests) == 3 and node.tests[-1].exit_code == 3 and not node.reviews
    # nothing committed by the unit: the worktree is still at the tip of the feature branch
    assert _git(Path(node.worktree), "rev-parse", "HEAD") == _git(Path(node.worktree), "rev-parse", "feature/2026-01-01-export")
    shown = state.render_status(state.load(folder))
    assert "✗ (3)" in shown and "exited with 3" in shown
    retry: list = []
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), retry))
    assert "boom-output" in retry[0][0]  # the new attempt gets the suite output


def test_suite_reruns_after_a_review_fix(project):
    _, folder = project
    _with_tests(folder, "true")
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls,
                                                    reviews=[_changes(), APPROVED]))
    assert [c[2] for c in calls] == ["implementer", "reviewer", "implementer", "reviewer"]
    assert len(node.tests) == 2 and node.status is NodeStatus.DONE


def test_suite_runs_in_the_unit_worktree_with_ci_set(project):
    repo, folder = project
    _with_tests(folder, "test \"$CI\" = true && test -f made-by-agent.txt", max_review_rounds=0)
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), touch="made-by-agent.txt"))
    assert node.status is NodeStatus.DONE and node.tests[0].passed
    assert not (repo / "made-by-agent.txt").exists()


def test_suite_is_not_run_when_unit_is_not_done(project):
    _, folder = project
    _with_tests(folder, "exit 1")
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="needs_human", questions=["?"])))
    assert node.status is NodeStatus.NEEDS_HUMAN and not node.tests


def test_suite_timeout_kills_the_process_group(tmp_path):
    run = tester.run_tests("sleep 30 & sleep 30", tmp_path, timeout_s=0.5, log_path=tmp_path / "t.log")
    assert run.timed_out and not run.passed and run.exit_code is None and run.duration_s < 5
    assert "timeout" in (tmp_path / "t.log").read_text()


def test_detect_test_command(tmp_path):
    assert tester.detect_command(tmp_path, "python") == "python -m pytest"
    (tmp_path / "uv.lock").write_text("")
    assert tester.detect_command(tmp_path, "python") == "uv run pytest"
    assert tester.detect_command(tmp_path, "node") is None
    (tmp_path / "package.json").write_text('{"scripts": {"build": "x"}}')
    assert tester.detect_command(tmp_path, "node") is None
    (tmp_path / "package.json").write_text('{"scripts": {"test": "jest"}}')
    assert tester.detect_command(tmp_path, "react") == "npm test"
    (tmp_path / "pnpm-lock.yaml").write_text("")
    assert tester.detect_command(tmp_path, "nextjs") == "pnpm test"
    (tmp_path / "pom.xml").write_text("")
    assert tester.detect_command(tmp_path, "java") == "mvn test"
    (tmp_path / "mvnw").write_text("")
    assert tester.detect_command(tmp_path, "java") == "./mvnw test"


def test_init_sets_test_commands(project, capsys):
    _, folder = project
    assert main(["init", str(folder), "--force"]) == 0
    assert state.load(folder).policy.test_commands == {"python": "python -m pytest"}
    assert "python: `python -m pytest`" in capsys.readouterr().out
    assert main(["init", str(folder), "--force", "--test-command", "make test"]) == 0
    assert state.load(folder).policy.test_commands == {"*": "make test"}
    assert main(["init", str(folder), "--force", "--no-tests"]) == 0
    assert state.load(folder).policy.test_commands == {}
    assert "off (no command configured)" in capsys.readouterr().out


# --- runner ---------------------------------------------------------------

def _result(**kw):
    base = dict(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False,
                num_turns=3, session_id="sess", total_cost_usd=0.12, result="",
                structured_output=None)
    return ResultMessage(**{**base, **kw})


def _query(*results):
    it = iter(results)
    seen: list = []

    async def q(*, prompt, options):
        seen.append((prompt, options))
        yield next(it)
    q.seen = seen
    return q


def _opts(tmp_path):
    return build_options(role="implementer", cwd=tmp_path)


async def test_run_agent_parses_handoff_and_writes_trace(tmp_path):
    out = Handoff(status="done", files=["a.py"]).model_dump()
    trace = tmp_path / "trace.jsonl"
    res = await run_agent("p", _opts(tmp_path), trace_path=trace,
                          query_fn=_query(_result(structured_output=out,
                                                  permission_denials=[{"tool_name": "WebFetch"}])))
    assert res.handoff.files == ["a.py"] and res.cost_usd == 0.12 and res.session_id == "sess"
    assert res.permission_denials == ["WebFetch"]
    assert '"kind": "result"' in trace.read_text() and '"v": 1' in trace.read_text()


async def test_run_agent_repairs_invalid_handoff_once(tmp_path):
    good = Handoff(status="blocked", notes="n").model_dump()
    q = _query(_result(structured_output={"status": "?"}), _result(structured_output=good))
    res = await run_agent("p", _opts(tmp_path), query_fn=q)
    assert res.handoff.status == "blocked" and res.cost_usd == pytest.approx(0.24)
    assert q.seen[1][1].resume == "sess" and "structured output" in q.seen[1][0]


async def test_run_agent_validates_against_requested_schema(tmp_path):
    out = Review(verdict="approved", summary="ok").model_dump()
    opts = build_options(role="reviewer", cwd=tmp_path, schema=Review)
    assert opts.output_format["schema"] == Review.model_json_schema()
    res = await run_agent("p", opts, schema=Review, query_fn=_query(_result(structured_output=out)))
    assert isinstance(res.output, Review) and res.output.verdict == "approved"


async def test_run_agent_errors_carry_cost_and_session(tmp_path):
    bad = _result(structured_output=None)
    with pytest.raises(AgentError, match="repair attempt") as e:
        await run_agent("p", _opts(tmp_path), query_fn=_query(bad, bad))
    assert e.value.cost_usd == pytest.approx(0.24) and e.value.session_id == "sess"
    with pytest.raises(AgentError, match="error_max_turns") as e:
        await run_agent("p", _opts(tmp_path),
                        query_fn=_query(_result(is_error=True, subtype="error_max_turns")))
    assert e.value.cost_usd == pytest.approx(0.12)

    async def crash(*, prompt, options):
        raise OSError("claude not found")
        yield
    with pytest.raises(AgentError, match="OSError"):
        await run_agent("p", _opts(tmp_path), query_fn=crash)


def test_profiles_and_lean_context(tmp_path, monkeypatch):
    opts = build_options(role="implementer", cwd=tmp_path, stack="python")
    assert "Bash" in opts.allowed_tools and opts.permission_mode == "acceptEdits"
    assert opts.strict_mcp_config and opts.mcp_servers == {}  # no account connectors
    assert "Bash" in opts.tools and not {"WebFetch", "WebSearch"} & set(opts.tools)
    for name, profile in PROFILES.items():  # nothing allowed that the agent cannot see
        seen = set(profile.tools) | {"Agent", "TodoWrite"}
        assert {t.split("(")[0] for t in profile.allowed_tools} <= seen, name
    assert not {"Edit", "Write"} & set(PROFILES["reviewer"].tools)
    assert any("push" in rule for rule in opts.disallowed_tools)
    assert opts.setting_sources == ["project"]
    assert {Path(p["path"]).name for p in opts.plugins} == {"programming-skills", "workflow", "python"}
    assert not {"Bash", "Edit", "Write"} & set(PROFILES["reviewer"].allowed_tools)
    monkeypatch.setenv("WFACTORY_PLUGINS_DIR", str(tmp_path))  # plugins not found
    assert build_options(role="implementer", cwd=tmp_path).setting_sources == ["user", "project"]


def test_api_key_is_blanked_for_the_child(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    with pytest.warns(UserWarning, match="subscription"):
        assert _opts(tmp_path).env == {"ANTHROPIC_API_KEY": ""}


# --- pipeline: stages, scheduler, gates, integration and PR ---------------

READY = Readiness(ready=True, summary="ok")
FLAT_PLAN = PLAN.replace("**Depends on:** Enabler 1, Story 1", "**Depends on:** Enabler 1")


@pytest.fixture
def spec_project(tmp_path: Path) -> tuple[Path, Path]:
    """Git repo with only spec.md (no PRD or plan), and no factory.json yet."""
    repo = tmp_path / "repo"
    folder = repo / ".specs" / "features" / "2026-01-01-export"
    folder.mkdir(parents=True)
    (folder / "spec.md").write_text("# Spec\nExport orders as CSV.\n")
    (repo / "pyproject.toml").write_text("[project]\nname='x'\n")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    _git(repo, "add", "pyproject.toml")
    _git(repo, "commit", "-q", "-m", "init")
    return repo, folder


def _writes(folder: Path, name: str, text: str = "x", extra: Path | None = None):
    """Script item: the stage writes `name` to the feature folder and ends done."""
    def item():
        (folder / name).write_text(text)
        if extra:
            extra.write_text("x")
        return Handoff(status="done", files=[name], notes=f"wrote {name}")
    return item


def _stages(folder: Path, **override):
    script = {"readiness": [READY], "prd": [_writes(folder, "prd.md")],
              "plan": [_writes(folder, "plan.md", PLAN)]}
    script.update(override)
    return script


def _pipeline_agent(script: dict, unit=None, calls: list | None = None):
    """Simulated agent for stages (script per stage, in order; the last item repeats);
    unit prompts go to `unit`."""
    unit = unit or _agent(Handoff(status="done"), touch=["e1.txt", "s1.txt", "s2.txt"])

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        found = re.search(r"\[factory stage: (\w+)\]", prompt)
        if not found:
            return await unit(prompt, options, trace_path=trace_path, timeout_s=timeout_s, schema=schema)
        name = found.group(1)
        if calls is not None:
            calls.append((name, prompt, options))
        queue = script[name]
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if callable(item):
            item = item()
        if isinstance(item, BaseException):
            raise item
        return AgentResult(item, cost_usd=0.2, session_id=f"{name}-sess", num_turns=1)
    return run


def test_init_picks_the_stages_from_what_the_folder_has(spec_project, capsys):
    _, folder = spec_project
    assert main(["init", str(folder), "--no-tests"]) == 0
    f = state.load(folder)
    assert [(s.name, s.status.value, s.provided) for s in f.stages] == [
        ("readiness", "pending", False), ("prd", "pending", False), ("plan", "pending", False)]
    assert f.nodes == [] and f.base_branch == "main"
    assert "Stages: readiness" in capsys.readouterr().out
    assert main(["next", str(folder)]) == 1 and "stage: readiness (pending)" in capsys.readouterr().out
    (folder / "prd.md").write_text("# PRD")
    assert main(["init", str(folder), "--no-tests", "--force"]) == 0
    assert [(s.name, s.provided) for s in state.load(folder).stages] == [
        ("readiness", True), ("prd", True), ("plan", False)]
    (folder / "plan.md").write_text(PLAN)
    assert main(["init", str(folder), "--no-tests", "--force"]) == 0
    assert state.load(folder).stages == [] and len(state.load(folder).nodes) == 3
    for name in ("spec.md", "prd.md", "plan.md", "factory.json"):
        (folder / name).unlink()
    assert main(["init", str(folder)]) == 2


def test_full_autonomy_goes_from_spec_to_integrated_branch(spec_project):
    repo, folder = spec_project
    assert main(["init", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt"]) == 0
    calls: list = []
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder), calls=calls))
    assert out.code == pipeline.COMPLETE and "no `origin` remote" in out.reason
    assert [c[0] for c in calls] == ["readiness", "prd", "plan"]
    assert "workflow:workflow-create-prd" in calls[1][1] and "workflow:workflow-prd-to-plan" in calls[2][1]
    assert calls[0][2].access == "docs_only" and Path(calls[1][2].cwd) == repo.resolve()
    f = state.load(folder)
    assert all(s.status is NodeStatus.DONE for s in f.stages)
    assert [n.status for n in f.nodes] == [NodeStatus.DONE] * 3
    integ = f.integration
    assert integ.status is NodeStatus.DONE and integ.merged == ["E1", "S1", "S2"]
    assert integ.branch == "factory/2026-01-01-export/integration" and integ.tests[0].passed
    assert all((Path(integ.worktree) / n).exists() for n in ("e1.txt", "s1.txt", "s2.txt"))
    assert not (repo / "e1.txt").exists() and not integ.pushed
    assert "Integration: ✅ done" in state.render_status(f)


def test_gates_stop_the_run_until_approved_and_pr_is_opened(spec_project, tmp_path):
    repo, folder = spec_project
    bare = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    _git(repo, "remote", "add", "origin", str(bare))
    assert main(["init", str(folder), "--no-tests"]) == 0  # default autonomy: gated
    calls: list = []
    agent = _pipeline_agent(_stages(folder), calls=calls)
    opened: list = []

    def gh(path, base, branch, title, body):
        opened.append((base, branch, title, body))
        return "https://example.com/pr/1"

    out = pipeline.advance(folder, run=agent, gh=gh)
    assert out.code == pipeline.GATE and "gate prd" in out.reason
    assert pipeline.advance(folder, run=agent, gh=gh).code == pipeline.GATE
    assert [c[0] for c in calls] == ["readiness", "prd"]  # stopped: nothing runs again
    assert "prd ✅ done (waiting for approval)" in state.render_status(state.load(folder))
    with pytest.raises(engine.UnitError, match="not ready for approval yet"):
        pipeline.approve(folder, "plan")
    pipeline.approve(folder, "prd")
    out = pipeline.advance(folder, run=agent, gh=gh)
    assert "gate plan" in out.reason and len(state.load(folder).nodes) == 3
    assert all(n.status is NodeStatus.PENDING for n in state.load(folder).nodes)
    with pytest.raises(engine.UnitError, match="integration"):
        pipeline.approve(folder, "pr")
    pipeline.approve(folder, "plan")
    out = pipeline.advance(folder, run=agent, gh=gh)
    assert out.code == pipeline.GATE and "gate pr" in out.reason
    assert state.load(folder).integration.status is NodeStatus.DONE and not opened
    assert _git(bare, "branch", "--list") == ""  # nothing pushed before the approval
    pipeline.approve(folder, "pr")
    out = pipeline.advance(folder, run=agent, gh=gh)
    assert out.code == pipeline.COMPLETE and "https://example.com/pr/1" in out.reason
    base, branch, title, body = opened[0]
    assert (base, branch, title) == ("main", "factory/2026-01-01-export/integration", "feat: export")
    assert "| E1 | Create schema |" in body
    assert _git(bare, "branch", "--list").strip() == "factory/2026-01-01-export/integration"
    assert pipeline.advance(folder, run=agent, gh=gh).code == pipeline.COMPLETE and len(opened) == 1
    assert "PR: https://example.com/pr/1" in state.render_status(state.load(folder))


def test_pr_failure_is_reported_and_retried(spec_project, tmp_path):
    repo, folder = spec_project
    bare = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    _git(repo, "remote", "add", "origin", str(bare))
    assert main(["init", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    agent = _pipeline_agent(_stages(folder))

    def broken(*args):
        raise RuntimeError("gh pr create: not logged in")

    out = pipeline.advance(folder, run=agent, gh=broken)
    assert out.code == pipeline.ATTENTION and "not logged in" in out.reason
    integ = state.load(folder).integration
    assert integ.pushed and integ.pr_url is None and "not logged in" in integ.pr_error
    out = pipeline.advance(folder, run=agent, gh=lambda *a: "https://example.com/pr/2")
    assert out.code == pipeline.COMPLETE and state.load(folder).integration.pr_error is None


def test_no_pr_policy_ends_at_the_integration_branch(spec_project, tmp_path):
    repo, folder = spec_project
    _git(repo, "remote", "add", "origin", str(tmp_path / "nowhere.git"))
    assert main(["init", str(folder), "--no-tests", "--autonomy", "full", "--no-pr"]) == 0
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder)),
                           gh=lambda *a: pytest.fail("gh must not be called"))
    assert out.code == pipeline.COMPLETE and "PR turned off" in out.reason


def test_immature_spec_asks_and_resumes_with_the_answers(spec_project):
    _, folder = spec_project
    assert main(["init", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    asks = Readiness(ready=False, missing=["scope"], questions=["Which formats?"])
    calls: list = []
    agent = _pipeline_agent(_stages(folder, readiness=[asks, READY]), calls=calls)
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.ATTENTION and "readiness is waiting for answers" in out.reason
    assert "readiness: ? Which formats?" in state.render_status(state.load(folder))
    assert pipeline.advance(folder, run=agent).code == pipeline.ATTENTION and len(calls) == 1
    st = pipeline.run_stage(folder, "readiness", answers="only CSV", run=agent)
    name, prompt, options = calls[1]
    assert "only CSV" in prompt and "spec.md" in prompt and options.resume == "readiness-sess"
    assert st.status is NodeStatus.DONE and st.attempts == 1 and st.cost_usd == pytest.approx(0.4)
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE


def test_user_can_vouch_for_the_spec(spec_project):
    _, folder = spec_project
    assert main(["init", str(folder), "--no-tests"]) == 0
    assert main(["approve", str(folder), "readiness"]) == 0
    st = state.load(folder).stage("readiness")
    assert st.status is NodeStatus.DONE and st.provided
    assert main(["approve", str(folder), "banana"]) == 2


def test_unparsable_plan_is_retried_with_the_error_then_gives_up(spec_project):
    _, folder = spec_project
    assert main(["init", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    calls: list = []
    bad = _writes(folder, "plan.md", "# Plan\nno units here\n")
    agent = _pipeline_agent(_stages(folder, plan=[bad, _writes(folder, "plan.md", PLAN)]), calls=calls)
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE
    plans = [c for c in calls if c[0] == "plan"]
    assert len(plans) == 2 and "not in the expected format" in plans[1][1]
    (folder / "plan.md").unlink()
    (folder / "prd.md").unlink()
    assert main(["init", str(folder), "--no-tests", "--autonomy", "full", "--force"]) == 0
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder, plan=[bad])))
    assert out.code == pipeline.ATTENTION and "has no attempts left" in out.reason
    assert state.load(folder).stage("plan").attempts == 2
    assert main(["reset", str(folder), "plan"]) == 0
    assert state.load(folder).stage("plan").status is NodeStatus.PENDING


def test_stage_missing_document_fails_and_outside_changes_are_flagged(spec_project):
    repo, folder = spec_project
    assert main(["init", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    forgot = Handoff(status="done")  # says done without writing prd.md
    sneaky = _writes(folder, "prd.md", extra=repo / "hack.py")
    agent = _pipeline_agent(_stages(folder, prd=[forgot, sneaky]))
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE
    st = state.load(folder).stage("prd")
    assert st.attempts == 2 and st.warnings == ["changed outside the feature folder: hack.py"]


def test_run_retries_blocked_units_and_stops_on_questions(project):
    _, folder = project
    flaky = _agent([Handoff(status="blocked", notes="flaky"), Handoff(status="done")])
    out = pipeline.advance(folder, run=flaky)
    assert out.code == pipeline.COMPLETE and state.load(folder).node("E1").attempts == 2
    assert main(["init", str(folder), "--no-tests", "--force"]) == 0
    out = pipeline.advance(folder, run=_agent(Handoff(status="needs_human", questions=["?"])))
    assert out.code == pipeline.ATTENTION
    assert "E1 (needs_human)" in out.reason and "waiting: S1, S2" in out.reason
    assert state.load(folder).integration.status is NodeStatus.PENDING
    assert main(["init", str(folder), "--no-tests", "--force"]) == 0
    out = pipeline.advance(folder, run=_agent(Handoff(status="blocked", notes="never")))
    assert out.code == pipeline.ATTENTION and "E1 (blocked)" in out.reason
    assert state.load(folder).node("E1").attempts == 2  # honours max_attempts


def _parallel_project(folder: Path, *extra: str) -> None:
    (folder / "plan.md").write_text(FLAT_PLAN)
    assert main(["init", str(folder), "--no-tests", "--force", *extra]) == 0


def test_independent_units_run_at_the_same_time(project):
    _, folder = project
    _parallel_project(folder, "--parallel", "2")
    barrier = threading.Barrier(2, timeout=10)  # only passes when both stories run together

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        if schema is Review:
            return AgentResult(APPROVED, cost_usd=0.1, session_id="r", num_turns=1)
        if "## Story to implement" in prompt:
            barrier.wait()
        cwd = Path(options.cwd)
        (cwd / f"{cwd.name}.txt").write_text("x")
        return AgentResult(Handoff(status="done"), cost_usd=0.5, session_id="i", num_turns=1)

    out = pipeline.advance(folder, run=run)
    assert out.code == pipeline.COMPLETE and not barrier.broken
    f = state.load(folder)
    assert [n.status for n in f.nodes] == [NodeStatus.DONE] * 3 and f.node("E1").attempts == 1
    assert len(list(Path(f.integration.worktree).glob("factory-*.txt"))) == 3


def test_supervised_stops_after_each_unit(project):
    _, folder = project
    assert main(["init", str(folder), "--no-tests", "--force", "--autonomy", "supervised"]) == 0
    agent = _agent(Handoff(status="done"))
    done = lambda: [n.id for n in state.load(folder).nodes if n.status is NodeStatus.DONE]  # noqa: E731
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.GATE and "gate unit: E1 (done)" in out.reason and done() == ["E1"]
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE and done() == ["E1", "S1"]
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE and done() == ["E1", "S1", "S2"]


def test_integration_conflict_and_failing_suite_are_reported(project):
    _, folder = project
    _parallel_project(folder, "--parallel", "2")  # S1 and S2 run together from the same base

    async def clash(prompt, options, *, trace_path, timeout_s, schema):
        if schema is Review:
            return AgentResult(APPROVED, cost_usd=0.1, session_id="r", num_turns=1)
        cwd = Path(options.cwd)
        (cwd / "same.txt").write_text(cwd.name)  # every unit touches the same file
        return AgentResult(Handoff(status="done"), cost_usd=0.5, session_id="i", num_turns=1)

    out = pipeline.advance(folder, run=clash)
    assert out.code == pipeline.ATTENTION and "conflict" in out.reason and "git merge" in out.reason
    assert "integration failed while merging S" in out.reason  # right after the batch, not at the end
    assert state.load(folder).integration.status is NodeStatus.FAILED
    assert "Integration: ❌ failed" in state.render_status(state.load(folder))

    _parallel_project(folder)
    with state.transaction(folder) as f:  # worktrees from the previous round: use another feature name
        f.feature = "second"
    assert pipeline.advance(folder, run=_agent(Handoff(status="done"),
                                               touch=["a.txt", "b.txt", "c.txt"])).code == pipeline.COMPLETE
    with state.transaction(folder) as f:
        f.policy.test_commands = {"*": "echo integration-suite; exit 1"}
        f.integration.status = NodeStatus.PENDING
    calls: list = []
    out = pipeline.advance(folder, run=_agent(Handoff(status="done"), calls=calls))
    # caught by the integration check before any unit, not by the final integration
    assert out.code == pipeline.ATTENTION and "the suite fails on the integration branch" in out.reason
    assert calls == []
    log = Path(state.load(folder).integration.tests[0].log)
    assert log.parent.name == "integration" and "integration-suite" in log.read_text()


def test_cli_run_reports_result_and_exit_code(project, capsys):
    _, folder = project
    for unit in ("E1", "S1", "S2"):
        engine.run_unit(folder, unit, run=_agent(Handoff(status="done")))
    assert main(["approve", str(folder), "pr"]) == 2  # the integration has not run yet
    capsys.readouterr()
    assert main(["run", str(folder)]) == 0  # nothing for the agents: only integrates
    out = capsys.readouterr().out
    assert "result: complete" in out and "Gates: plan, pr, prd" in out


def test_model_per_role_defaults_and_overrides(project, tmp_path, capsys):
    _, folder = project
    assert {r: Policy().model(r) for r in ("analyst", "planner", "implementer", "reviewer")} == {
        "analyst": "sonnet", "planner": "opus", "implementer": "sonnet", "reviewer": "sonnet"}
    assert build_options(role="reviewer", cwd=tmp_path).model == "sonnet"
    assert build_options(role="planner", cwd=tmp_path).model == "opus"
    custom = Policy(models={"reviewer": "haiku", "implementer": "inherit"})
    assert build_options(role="reviewer", cwd=tmp_path, policy=custom).model == "haiku"
    assert build_options(role="implementer", cwd=tmp_path, policy=custom).model is None
    assert build_options(role="analyst", cwd=tmp_path, policy=custom).model == "sonnet"
    assert main(["init", str(folder), "--force", "--no-tests", "--model", "all=haiku",
                 "--model", "planner=opus"]) == 0
    assert state.load(folder).policy.models == {
        "analyst": "haiku", "planner": "opus", "implementer": "haiku", "reviewer": "haiku"}
    assert "Models: analyst haiku, planner opus, implementer haiku, reviewer haiku" in capsys.readouterr().out
    assert main(["init", str(folder), "--force", "--model", "tester=haiku"]) == 2
    assert main(["init", str(folder), "--force", "--model", "reviewer"]) == 2


def test_gate_presets_and_legacy_alias():
    assert Policy().active_gates() == {"prd", "plan", "pr"}
    assert Policy(autonomy="full").active_gates() == set()
    assert Policy(autonomy="supervised").active_gates() == {"prd", "plan", "unit", "pr"}
    assert Policy(autonomy="full", gates=["prd", "plan", "merge"]).active_gates() == {"prd", "plan", "pr"}
    assert Factory.model_validate({"feature": "old", "policy": {"gates": ["prd", "plan", "merge"]},
                                  "nodes": []}).stages == []


# --- cleanup --------------------------------------------------------------

def _branches(repo: Path) -> set[str]:
    return set(_git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").split())


def test_clean_previews_then_removes_only_what_is_integrated(project, capsys):
    repo, folder = project
    with state.transaction(folder) as f:
        f.policy.delete_unit_branches = False  # this test drives the cleanup by hand
    agent = _agent(Handoff(status="done"), touch=["e1.txt", "s1.txt", "s2.txt"])
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE
    before = state.load(folder)
    paths = [Path(n.worktree) for n in before.nodes]
    (paths[0] / "junk.pyc").write_text("x")
    capsys.readouterr()

    assert main(["clean", str(folder)]) == 0  # preview: nothing is removed
    out = capsys.readouterr().out
    assert "remove   E1" in out and "keep     integration" in out and "junk.pyc" in out
    assert "nothing was removed" in out and all(p.exists() for p in paths)
    assert len(_branches(repo)) == 6  # main, feature, 3 units, integration

    assert main(["clean", str(folder), "--yes"]) == 0
    assert "removed  E1" in capsys.readouterr().out
    assert not any(p.exists() for p in paths)
    integ = "factory/2026-01-01-export/integration"
    assert _branches(repo) == {"main", "feature/2026-01-01-export", integ}
    after = state.load(folder)
    assert all(n.worktree is None and n.branch is None for n in after.nodes)
    kept = Path(after.integration.worktree)
    assert all((kept / f).exists() for f in ("e1.txt", "s1.txt", "s2.txt"))  # the work is here
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE  # run stays idempotent

    _git(repo, "switch", "-q", "main")  # the user merges into the base
    _git(repo, "merge", "-q", "--no-edit", integ)
    assert main(["clean", str(folder), "--yes"]) == 0
    assert "contained in `main`" in capsys.readouterr().out
    assert _branches(repo) == {"main", "feature/2026-01-01-export"} and not kept.exists()  # the feature branch is the user's
    assert (repo / "s2.txt").exists()
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.COMPLETE and "were already removed" in out.reason
    assert main(["clean", str(folder)]) == 0 and "nothing to clean" in capsys.readouterr().out


def test_clean_keeps_unintegrated_work_unless_forced(project, capsys):
    repo, folder = project
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), touch="e1.txt"))
    assert main(["clean", str(folder), "--yes"]) == 0
    out = capsys.readouterr().out
    assert "kept     E1" in out and "not in the integration branch yet" in out
    assert Path(node.worktree).exists() and node.branch in _branches(repo)
    assert main(["clean", str(folder), "--yes", "--force"]) == 0
    assert "FORCED" in capsys.readouterr().out
    assert not Path(node.worktree).exists() and _branches(repo) == {"main", "feature/2026-01-01-export"}


def test_clean_treats_a_published_integration_as_safe_and_refuses_while_running(project):
    repo, folder = project
    agent = _agent(Handoff(status="done"), touch=["e1.txt", "s1.txt", "s2.txt"])
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE
    assert not {i.label: i for i in pipeline.clean(folder)}["integration"].remove
    with state.transaction(folder) as f:
        f.integration.pushed = True
    items = {i.label: i for i in pipeline.clean(folder)}
    assert items["integration"].remove and "pushed" in items["integration"].reason
    with state.transaction(folder) as f:
        f.node("S1").status = NodeStatus.RUNNING
    with pytest.raises(engine.UnitError, match="work is running"):
        pipeline.clean(folder, apply=True)


# --- stack profiles and internal implementer ------------------------------

def test_every_stack_has_a_profile_and_its_references_exist():
    root = stacks.plugins_root()
    assert root is not None and set(profiles.PROFILES) == set(stacks.STACKS)

    def agent_exists(ref: str) -> bool:
        plugin, name = ref.split(":")
        return (root / plugin / "agents" / f"{name}.agent.md").exists() or any(
            f"name: {name}" in f.read_text() for f in (root / plugin / "agents").glob("*.md"))

    def skill_exists(ref: str) -> bool:
        plugin, name = ref.split(":")
        return (root / plugin / "skills" / name / "SKILL.md").exists()

    for key, p in {**profiles.PROFILES, "generic": profiles.GENERIC}.items():
        for role in ("explorer", "designer", "developer", "tester", "reviewer"):
            assert agent_exists(getattr(p.team, role)), f"{key}: agente {getattr(p.team, role)}"
        for name, _ in (*p.skills, *p.test_skills, *p.review_skills):
            assert skill_exists(name), f"{key}: skill {name}"
        assert p.test_rules in profiles.TEST_RULES and p.gates and p.instructions
        if key in stacks.STACKS:  # plugins loaded in the lean context cover what the profile names
            loaded = {"programming-skills", "workflow", stacks.STACKS[key].plugin}
            cited = {ref.split(":")[0] for ref, _ in (*p.skills, *p.test_skills, *p.review_skills)}
            cited |= {getattr(p.team, r).split(":")[0] for r in ("developer", "tester", "reviewer")}
            assert cited <= loaded, f"{key}: plugins fora do contexto: {cited - loaded}"
    assert profiles.profile(None) is profiles.GENERIC and profiles.profile("java").security


def test_internal_implementer_prompt_carries_the_stack_profile(project):
    _, folder = project
    assert main(["init", str(folder), "--force", "--implementer", "internal",
                 "--test-command", "true"]) == 0
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls))
    prompt = calls[0][0]
    assert "You are a senior Python backend engineer" in prompt and "## Enabler to implement" in prompt
    assert "python-feature-development" not in prompt  # does not load the process skill
    for expected in ("python:python-testing-patterns", "python:python-developer",
                     "programming-skills:test-automator", "SMALLEST test suite", "ruff check",
                     "no IDOR", "The test gate must use `true`", "migration applies",
                     "do not review your own code", "gates: one entry per gate"):
        assert expected in prompt, expected
    assert "also check" in calls[1][0] and "N+1 queries" in calls[1][0]  # review with the stack focus
    assert node.status is NodeStatus.DONE
    assert "Implementer: internal" in state.render_status(state.load(folder))
    with state.transaction(folder) as f:  # without the factory review, the implementer re-reads its own diff
        f.policy.max_review_rounds = 0
    calls.clear()
    engine.run_unit(folder, "S1", run=_agent(Handoff(status="done"), calls))
    assert "reread your diff" in calls[0][0] and "## Story to implement" in calls[0][0]


def test_skill_mode_stays_the_default(project):
    _, folder = project
    calls: list = []
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls))
    assert "python:python-feature-development" in calls[0][0]
    assert state.load(folder).policy.implementer == "skill"


def test_done_with_a_failed_gate_becomes_blocked(project):
    _, folder = project
    bad = Handoff(status="done", gates=[GateResult(gate="tests", command="pytest", result="passed"),
                                        GateResult(gate="lint", command="ruff check", result="failed",
                                                   details="E501")])
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(bad, calls))
    assert node.status is NodeStatus.BLOCKED and "failing gates: lint" in node.error
    assert [c[2] for c in calls] == ["implementer"]  # never reaches the review
    assert "gate lint: failed (ruff check) E501" in state.render_status(state.load(folder))
    ok = Handoff(status="done", gates=[GateResult(gate="lint", result="not_configured")])
    assert engine.run_unit(folder, "E1", run=_agent(ok)).status is NodeStatus.DONE


def test_stacks_command_prints_the_mapping(capsys):
    assert main(["stacks"]) == 0
    out = capsys.readouterr().out
    for expected in ("## Java / Spring Boot (java)", "developer  java:java-spring-boot",
                     "designer   frontend:ui-ux-designer", "java:java-spring-boot-verification-loop",
                     "## Next.js (nextjs)", "Test rules: frontend"):
        assert expected in out, expected
    assert main(["stacks", "python"]) == 0 and "## Java" not in capsys.readouterr().out
    assert main(["stacks", "cobol"]) == 2


# --- usage limit ----------------------------------------------------------

from claude_agent_sdk import AssistantMessage, RateLimitEvent, RateLimitInfo  # noqa: E402

LIMIT = AgentError("account usage limit reached (five_hour); resets at 18:10",
                   cost_usd=0.0, rate_limited=True, resets_at=1794863400)


async def test_runner_detects_the_rate_limit_from_the_stream(tmp_path):
    async def limited(*, prompt, options):
        yield RateLimitEvent(rate_limit_info=RateLimitInfo(status="rejected", resets_at=1794863400,
                                                           rate_limit_type="five_hour"),
                             uuid="u", session_id="s")
        yield AssistantMessage(content=[], model="<synthetic>", error="rate_limit")
        raise RuntimeError("Claude Code returned an error result")
    with pytest.raises(AgentError) as e:
        await run_agent("p", _opts(tmp_path), query_fn=limited)
    assert e.value.rate_limited and e.value.resets_at == 1794863400
    assert "account usage limit reached (five_hour); resets at" in str(e.value)

    async def warning_only(*, prompt, options):  # a high-usage warning is not the limit
        yield RateLimitEvent(rate_limit_info=RateLimitInfo(status="allowed_warning"), uuid="u", session_id="s")
        raise RuntimeError("boom")
    with pytest.raises(AgentError) as e:
        await run_agent("p", _opts(tmp_path), query_fn=warning_only)
    assert not e.value.rate_limited and "boom" in str(e.value)


def test_rate_limit_does_not_spend_the_attempt(project):
    _, folder = project
    with pytest.raises(engine.RateLimited, match="resets at 18:10"):
        engine.run_unit(folder, "E1", run=_agent(LIMIT))
    node = state.load(folder).node("E1")
    assert node.status is NodeStatus.PENDING and node.attempts == 0 and node.error is None
    assert node.worktree  # the worktree created stays for the next time
    assert engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"))).status is NodeStatus.DONE


def test_rate_limit_in_review_or_answer_restores_the_previous_state(project):
    _, folder = project
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="blocked", notes="first try")))
    with pytest.raises(engine.RateLimited):
        engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), reviews=[LIMIT]))
    node = state.load(folder).node("E1")
    assert node.status is NodeStatus.BLOCKED and node.attempts == 1
    assert node.handoff.notes == "first try" and node.cost_usd == pytest.approx(1.0)
    engine.reset_unit(folder, "E1")
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="needs_human", questions=["?"])))
    with pytest.raises(engine.RateLimited):
        engine.answer_unit(folder, "E1", "x", run=_agent(LIMIT))
    node = state.load(folder).node("E1")
    assert node.status is NodeStatus.NEEDS_HUMAN and node.session_id == "implementer-sess"


def test_run_stops_on_the_rate_limit_and_resumes(project, monkeypatch, capsys):
    _, folder = project
    out = pipeline.advance(folder, run=_agent(LIMIT))
    assert out.code == pipeline.RATE_LIMIT and "resets at 18:10" in out.reason
    assert state.load(folder).node("E1").attempts == 0
    assert pipeline.advance(folder, run=_agent(Handoff(status="done"))).code == pipeline.COMPLETE
    monkeypatch.setattr(pipeline, "advance", lambda *a, **k: pipeline.Outcome(pipeline.RATE_LIMIT, "x"))
    capsys.readouterr()
    assert main(["run", str(folder)]) == pipeline.RATE_LIMIT
    assert "result: rate_limit — x" in capsys.readouterr().out


def test_rate_limit_in_a_stage_keeps_its_attempts(spec_project):
    _, spec_folder = spec_project
    assert main(["init", str(spec_folder), "--no-tests", "--autonomy", "full"]) == 0
    out = pipeline.advance(spec_folder, run=_pipeline_agent(_stages(spec_folder, readiness=[LIMIT])))
    assert out.code == pipeline.RATE_LIMIT
    st = state.load(spec_folder).stage("readiness")
    assert st.status is NodeStatus.PENDING and st.attempts == 0
    assert pipeline.advance(spec_folder, run=_pipeline_agent(_stages(spec_folder))).code == pipeline.COMPLETE


# --- feature documents on the integration branch ---------------------------


def _integrated(spec_project, extra_init: tuple[str, ...] = ()) -> tuple[Path, Path, Factory]:
    repo, folder = spec_project
    assert main(["init", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt",
                 *extra_init]) == 0
    art = folder / "artifacts" / "python" / "s1-export-orders"
    art.mkdir(parents=True, exist_ok=True)
    (art / "implementation.md").write_text("# S1 implementation\n")
    (art / "trace.jsonl").write_text("{}\n")
    (folder / "artifacts" / "answers").mkdir(parents=True, exist_ok=True)
    (folder / "artifacts" / "answers" / "s1-20260101.md").write_text("yes\n")
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder)))
    assert out.code == pipeline.COMPLETE, out.reason
    return repo, folder, state.load(folder)


def test_integration_commits_the_feature_documents(spec_project):
    repo, folder, f = _integrated(spec_project)
    branch, rel = f.integration.branch, ".specs/features/2026-01-01-export"
    files = set(_git(repo, "ls-tree", "-r", "--name-only", branch, "--", rel).splitlines())
    assert {f"{rel}/{n}" for n in ("spec.md", "prd.md", "plan.md", "implementation-status.md")} <= files
    assert f"{rel}/artifacts/python/s1-export-orders/implementation.md" in files
    assert not any(n.endswith(("factory.json", ".jsonl", ".log", ".lock", ".run")) for n in files)
    assert not any("/answers/" in n for n in files)
    assert _git(repo, "log", "-1", "--format=%s", branch) == "docs(2026-01-01-export): add the feature documents"
    status = _git(repo, "show", f"{branch}:{rel}/implementation-status.md")
    assert "Integrated into" in status  # written after the integration was recorded
    assert f.integration.warnings == []
    assert _git(repo, "status", "--porcelain", "--", rel) == ""  # docs committed, run state excluded


def test_integrating_again_does_not_repeat_the_docs_commit(spec_project):
    repo, folder, f = _integrated(spec_project)
    head = _git(repo, "rev-parse", f.integration.branch)
    with state.transaction(folder) as changed:
        changed.integration.status = NodeStatus.PENDING
    pipeline.integrate(folder, repo)
    assert _git(repo, "rev-parse", f.integration.branch) == head
    (folder / "plan.md").write_text((folder / "plan.md").read_text() + "\nedited\n")
    with state.transaction(folder) as changed:
        changed.integration.status = NodeStatus.PENDING
    pipeline.integrate(folder, repo)
    assert _git(repo, "rev-list", "--count", f"{head}..{f.integration.branch}") == "1"


def test_ignored_specs_are_not_forced_into_the_branch(spec_project):
    repo, folder = spec_project
    (repo / ".gitignore").write_text(".specs/\n")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-q", "-m", "ignore specs")
    repo, folder, f = _integrated((repo, folder))
    files = _git(repo, "ls-tree", "-r", "--name-only", f.integration.branch, "--", ".specs")
    assert files == ""
    assert f.integration.status is NodeStatus.DONE
    assert "ignored by the project's .gitignore" in f.integration.warnings[0]
    assert "warning: `.specs/features/2026-01-01-export` is ignored" in state.render_status(f)


def test_commit_docs_policy_turns_it_off(spec_project):
    repo, folder = spec_project
    assert main(["init", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt"]) == 0
    with state.transaction(folder) as f:
        f.policy.commit_docs = False
    pipeline.advance(folder, run=_pipeline_agent(_stages(folder)))
    f = state.load(folder)
    rel = ".specs/features/2026-01-01-export"
    # only what init committed: no stage commits and no final docs commit
    assert _git(repo, "log", "--format=%s", f.feature_branch, "--", rel).splitlines() == [
        "docs(2026-01-01-export): add the feature documents"]
    files = _git(repo, "ls-tree", "-r", "--name-only", f.integration.branch, "--", rel)
    assert f"{rel}/prd.md" not in files and f"{rel}/plan.md" not in files


def test_feature_docs_selection(tmp_path):
    (tmp_path / "spec.md").write_text("x")
    (tmp_path / "factory.json").write_text("{}")
    (tmp_path / "artifacts" / "java" / "e1").mkdir(parents=True)
    (tmp_path / "artifacts" / "java" / "e1" / "implementation.md").write_text("x")
    (tmp_path / "artifacts" / "java" / "e1" / "trace.jsonl").write_text("{}")
    (tmp_path / "artifacts" / "answers").mkdir()
    (tmp_path / "artifacts" / "answers" / "e1.md").write_text("x")
    (tmp_path / "link.md").symlink_to(tmp_path / "spec.md")
    names = [str(p.relative_to(tmp_path)) for p in pipeline.feature_docs(tmp_path)]
    assert names == ["artifacts/java/e1/implementation.md", "spec.md"]


# --- feature branch: the documents live on it -------------------------------

FEATURE = "feature/2026-01-01-export"
REL = ".specs/features/2026-01-01-export"


def _tree(repo: Path, ref: str) -> set[str]:
    return set(_git(repo, "ls-tree", "-r", "--name-only", ref, "--", REL).splitlines())


def test_init_on_the_default_branch_creates_the_feature_branch_and_commits_the_docs(spec_project, capsys):
    repo, folder = spec_project
    assert main(["init", str(folder), "--no-tests"]) == 0
    assert "created branch `feature/2026-01-01-export`" in capsys.readouterr().out
    f = state.load(folder)
    assert (f.base_branch, f.feature_branch) == ("main", FEATURE)
    assert worktree.current_branch(repo) == FEATURE
    assert _tree(repo, FEATURE) == {f"{REL}/spec.md"}
    assert _tree(repo, "main") == set()  # main is left alone
    assert _git(repo, "log", "-1", "--format=%s", FEATURE) == "docs(2026-01-01-export): add the feature documents"
    assert _git(repo, "status", "--porcelain") == ""  # factory.json and the run state are ignored
    assert (folder / state.STATE_FILE).exists()
    assert "Branches: documents on `feature/2026-01-01-export`; pull request into `main`" in state.render_status(f)


def test_init_on_another_branch_uses_it_as_the_feature_branch(spec_project):
    repo, folder = spec_project
    _git(repo, "switch", "-q", "-c", "my-work")
    assert main(["init", str(folder), "--no-tests"]) == 0
    f = state.load(folder)
    assert (f.base_branch, f.feature_branch) == ("main", "my-work")
    assert worktree.current_branch(repo) == "my-work" and not worktree.branch_exists(repo, FEATURE)
    assert f"{REL}/spec.md" in _tree(repo, "my-work")


def test_init_base_option_and_remote_default(spec_project, tmp_path):
    repo, folder = spec_project
    _git(repo, "switch", "-q", "-c", "develop")
    assert main(["init", str(folder), "--no-tests", "--base", "develop"]) == 0
    assert state.load(folder).base_branch == "develop" and worktree.current_branch(repo) == FEATURE
    bare = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "trunk", str(bare))
    _git(repo, "remote", "add", "origin", str(bare))
    _git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
    assert worktree.default_branch(repo) == "trunk"


def test_init_refuses_an_existing_feature_branch_and_a_detached_head(spec_project):
    repo, folder = spec_project
    _git(repo, "branch", FEATURE)
    assert main(["init", str(folder), "--no-tests"]) == 2
    assert worktree.current_branch(repo) == "main" and not (folder / state.STATE_FILE).exists()
    _git(repo, "branch", "-D", FEATURE)
    _git(repo, "switch", "-q", "--detach")
    assert main(["init", str(folder), "--no-tests"]) == 2


def test_init_warns_about_changes_carried_to_the_feature_branch(spec_project, capsys):
    repo, folder = spec_project
    (repo / "pyproject.toml").write_text("[project]\nname='changed'\n")
    assert main(["init", str(folder), "--no-tests"]) == 0
    assert "pyproject.toml" in capsys.readouterr().err
    assert "pyproject.toml" not in _git(repo, "show", "--name-only", "--format=", FEATURE)  # not committed


def test_no_worktree_mode_creates_no_branch(spec_project):
    repo, folder = spec_project
    assert main(["init", str(folder), "--no-tests", "--no-worktree"]) == 0
    f = state.load(folder)
    assert f.feature_branch is None and worktree.current_branch(repo) == "main"
    assert not worktree.branch_exists(repo, FEATURE) and not (folder / ".gitignore").exists()


def test_stages_commit_their_documents_and_units_start_with_them(spec_project):
    repo, folder = spec_project
    assert main(["init", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt"]) == 0
    seen: list[set[str]] = []

    async def unit(prompt, options, *, trace_path, timeout_s, schema):
        if schema is Review:
            return AgentResult(output=Review(verdict="approved"), cost_usd=0.0, session_id="r",
                               num_turns=1)
        seen.append({p.name for p in (Path(options.cwd) / REL).glob("*.md")})
        (Path(options.cwd) / "e1.txt").write_text("x")
        return AgentResult(output=Handoff(status="done", files=["e1.txt"]), cost_usd=0.0,
                           session_id="s", num_turns=1)

    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder), unit=unit))
    assert out.code == pipeline.COMPLETE, out.reason
    subjects = _git(repo, "log", "--format=%s", FEATURE).splitlines()
    assert "docs(2026-01-01-export): prd" in subjects and "docs(2026-01-01-export): plan" in subjects
    assert {"spec.md", "prd.md", "plan.md"} <= seen[0]  # the unit's worktree has the documents


def test_run_stops_when_the_checkout_left_the_feature_branch(spec_project):
    repo, folder = spec_project
    assert main(["init", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    _git(repo, "switch", "-q", "main")
    calls: list = []
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder), calls=calls))
    assert out.code == pipeline.ATTENTION and f"git switch {FEATURE}" in out.reason
    assert calls == []  # nothing ran


def test_merging_the_pull_request_into_main_does_not_collide(spec_project):
    """The original bug: untracked copies of the documents on main blocked `git pull`."""
    repo, folder = spec_project
    assert main(["init", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt"]) == 0
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder)))
    assert out.code == pipeline.COMPLETE, out.reason
    integ = state.load(folder).integration.branch
    assert {f"{REL}/spec.md", f"{REL}/prd.md", f"{REL}/plan.md",
            f"{REL}/implementation-status.md"} <= _tree(repo, integ)
    _git(repo, "switch", "-q", "main")  # after the PR is merged, the user goes back to main
    _git(repo, "merge", "-q", "--no-edit", integ)  # what `git pull` does with the merged PR
    assert (folder / "spec.md").exists() and (folder / "plan.md").exists()
    assert (repo / "e1.txt").exists()


def test_run_state_is_excluded_locally_on_every_branch(spec_project):
    repo, folder = spec_project
    assert main(["init", str(folder), "--no-tests"]) == 0
    exclude = repo / ".git" / "info" / "exclude"
    text = exclude.read_text()
    assert f"/{REL}/factory.json" in text and f"/{REL}/implementation-status.md" in text
    assert f"/{REL}/spec.md" not in text  # the documents are versioned
    assert "/.wfactory/worktrees/factory-*/" in text and "/.claude/worktrees/factory-*/" in text
    pipeline.exclude_run_state(folder, repo)  # idempotent: the block is replaced
    assert exclude.read_text().count(f"# >>> wfactory run state: {REL}") == 1
    (folder / "implementation-status.md").write_text("report")
    (folder / "artifacts").mkdir(exist_ok=True)
    (folder / "artifacts" / "trace.jsonl").write_text("{}")
    assert _git(repo, "status", "--porcelain") == ""
    _git(repo, "switch", "-q", "main")  # the rule also holds where the feature branch is absent
    assert _git(repo, "status", "--porcelain") == ""


def test_the_status_report_goes_only_with_the_integration(spec_project):
    repo, folder = spec_project
    assert main(["init", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt"]) == 0
    assert pipeline.advance(folder, run=_pipeline_agent(_stages(folder))).code == pipeline.COMPLETE
    f = state.load(folder)
    assert f"{REL}/implementation-status.md" not in _tree(repo, FEATURE)
    assert f"{REL}/implementation-status.md" in _tree(repo, f.integration.branch)
    assert _git(repo, "status", "--porcelain") == ""  # the checkout stays clean during the run


def test_status_report_is_not_rewritten_when_unchanged(project):
    repo, folder = project
    report = folder / state.IMPLEMENTATION_STATUS_FILE
    before = report.stat().st_mtime_ns
    with state.transaction(folder):
        pass
    assert report.stat().st_mtime_ns == before


# --- incremental integration, unit branch cleanup, attempt snapshots --------

INTEG = "factory/2026-01-01-export/integration"


def test_each_unit_is_integrated_as_soon_as_it_is_done(project):
    repo, folder = project
    seen = {}

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        if schema is Review:
            return AgentResult(APPROVED, cost_usd=0.1, session_id="r", num_turns=1)
        cwd = Path(options.cwd)
        unit = re.search(r"-export-([es]\d)-", cwd.name).group(1)  # e1 / s1 / s2
        f = state.load(folder)
        seen[unit] = (sorted(p.name for p in cwd.glob("*.txt")), list(f.integration.merged))
        (cwd / f"{unit}.txt").write_text("x")
        return AgentResult(Handoff(status="done", files=[f"{unit}.txt"]), cost_usd=0.5,
                           session_id="i", num_turns=1)

    assert pipeline.advance(folder, run=run).code == pipeline.COMPLETE
    assert seen["e1"] == ([], [])
    assert seen["s1"] == (["e1.txt"], ["E1"])  # S1 started from the integration branch, E1 in it
    assert seen["s2"] == (["e1.txt", "s1.txt"], ["E1", "S1"])
    assert state.load(folder).integration.merged == ["E1", "S1", "S2"]


def test_a_broken_integration_stops_right_after_the_unit(project):
    repo, folder = project
    with state.transaction(folder) as f:
        # passes in the unit worktrees, fails on the integration branch
        f.policy.test_commands = {"*": 'case "$PWD" in *-integration) exit 1;; esac'}
    calls: list = []
    out = pipeline.advance(folder, run=_agent(Handoff(status="done"), calls=calls,
                                               touch=["e1.txt", "s1.txt", "s2.txt"]))
    assert out.code == pipeline.ATTENTION and "after merging E1" in out.reason
    f = state.load(folder)
    assert f.node("E1").status is NodeStatus.DONE and f.node("S1").status is NodeStatus.PENDING
    assert f.integration.status is NodeStatus.FAILED
    with state.transaction(folder) as f:  # the user fixes the suite (here: the command)
        f.policy.test_commands = {"*": "true"}
    assert pipeline.advance(folder, run=_agent(Handoff(status="done"),
                                               touch=["s1.txt", "s2.txt"])).code == pipeline.COMPLETE


def test_the_suite_runs_once_per_new_integration_commit(project, tmp_path):
    repo, folder = project
    counter = tmp_path / "runs.txt"
    with state.transaction(folder) as f:
        f.policy.test_commands = {"*": f"echo x >> {counter}"}
    agent = _agent(Handoff(status="done"), touch=["e1.txt", "s1.txt", "s2.txt"])
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE
    integration_runs = len(counter.read_text().splitlines())
    # each unit runs it once in its worktree, plus once per merge on the integration branch;
    # the final integration finds the same commit and does not run it again
    assert integration_runs == 3 + 3


def test_integrated_unit_branches_are_removed(project):
    repo, folder = project
    agent = _agent(Handoff(status="done"), touch=["e1.txt", "s1.txt", "s2.txt"])
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE
    f = state.load(folder)
    assert _branches(repo) == {"main", "feature/2026-01-01-export", INTEG}
    assert all(n.branch is None and n.worktree is None for n in f.nodes)
    assert f.integration.merged == ["E1", "S1", "S2"]
    assert list((repo / ".wfactory" / "worktrees").glob("factory-*"))  # the integration's
    assert not list((repo / ".wfactory" / "worktrees").glob("factory-2026-01-01-export-e1*"))


def test_a_unit_worktree_with_tracked_changes_is_kept(project):
    repo, folder = project
    with state.transaction(folder) as f:
        f.policy.max_review_rounds = 0

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        cwd = Path(options.cwd)
        (cwd / "kept.txt").write_text("x")
        if "e1-create-schema" in cwd.name:
            (cwd / "pyproject.toml").write_text("[project]\nname='edited'\n")  # tracked, not declared
        return AgentResult(Handoff(status="done", files=["kept.txt"]), cost_usd=0.1,
                           session_id="i", num_turns=1)

    assert pipeline.advance(folder, run=run).code == pipeline.COMPLETE
    f = state.load(folder)
    assert f.node("E1").branch and Path(f.node("E1").worktree).exists()
    assert f.node("S1").branch is None and f.node("S2").branch is None


def test_policy_turns_both_off(project):
    repo, folder = project
    with state.transaction(folder) as f:
        f.policy.incremental_integration = False
        f.policy.delete_unit_branches = False
    seen = []

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        if schema is Review:
            return AgentResult(APPROVED, cost_usd=0.1, session_id="r", num_turns=1)
        seen.append(worktree.branch_exists(repo, INTEG))
        (Path(options.cwd) / f"{len(seen)}.txt").write_text("x")
        return AgentResult(Handoff(status="done"), cost_usd=0.5, session_id="i", num_turns=1)

    assert pipeline.advance(folder, run=run).code == pipeline.COMPLETE
    assert seen == [False, False, False]  # integration only at the end
    assert len(_branches(repo)) == 6  # unit branches kept


def test_a_failed_attempt_is_saved_before_the_retry(project):
    repo, folder = project
    agent = _agent([Handoff(status="blocked", notes="half way"), Handoff(status="done")],
                   touch=["draft.txt", "e1.txt"])
    first = engine.run_unit(folder, "E1", run=agent)
    assert first.status is NodeStatus.BLOCKED and first.attempt_refs == []
    second = engine.run_unit(folder, "E1", run=agent)
    ref = "refs/factory-attempts/2026-01-01-export/e1-create-schema/1"
    assert second.status is NodeStatus.DONE and second.attempt_refs == [ref]
    assert "draft.txt" in _git(repo, "show", "--name-only", "--format=%s", ref)
    assert _git(repo, "log", "-1", "--format=%s", ref) == "E1 attempt 1 (blocked)"
    assert f"earlier attempt saved: `git show --stat {ref}`" in state.render_status(state.load(folder))
    assert pipeline.clean(folder, apply=True, force=True)
    assert _git(repo, "for-each-ref", "refs/factory-attempts/") == ""
    assert state.load(folder).node("E1").attempt_refs == []


def test_snapshot_without_changes_saves_nothing(project):
    repo, _ = project
    assert worktree.snapshot(repo, "refs/factory-attempts/x/1", "nothing") is None


# --- review fixes ------------------------------------------------------------


def _live_heartbeat(folder: Path, pid: int, command: str = "run") -> None:
    import json as _json
    import socket
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (folder / ".factory.run").write_text(_json.dumps({
        "pid": pid, "host": socket.gethostname(), "command": command,
        "started_at": now, "heartbeat_at": now}))


def test_a_second_run_is_refused_while_another_one_is_alive(project, capsys, monkeypatch):
    repo, folder = project
    _live_heartbeat(folder, os.getppid())  # a live process that is not this one
    assert main(["run", str(folder)]) == 2
    assert "another wfactory process is running this feature" in capsys.readouterr().err
    assert main(["run-unit", str(folder), "E1"]) == 2
    answers = folder / "a.md"
    answers.write_text("yes")
    assert main(["answer", str(folder), "E1", "--file", str(answers), "--then-run"]) == 2
    # answering one unit is allowed while a run goes on (the dashboard does it)
    called = []
    monkeypatch.setattr(engine, "answer_unit", lambda f, i, t: called.append(i))
    main(["answer", str(folder), "E1", "--file", str(answers)])
    assert called == ["E1"]


def test_a_dead_heartbeat_does_not_block_a_run(project, monkeypatch):
    repo, folder = project
    _live_heartbeat(folder, 2 ** 22 + 4321)  # no such process
    monkeypatch.setattr(pipeline, "advance", lambda f, **kw: pipeline.Outcome(0, "ok"))
    assert main(["run", str(folder)]) == 0


def test_a_broken_integration_is_caught_before_any_agent_runs(project):
    repo, folder = project
    with state.transaction(folder) as f:
        f.policy.test_commands = {"*": 'case "$PWD" in *-integration) exit 1;; esac'}
    out = pipeline.advance(folder, run=_agent(Handoff(status="done"), touch=["e1.txt"]))
    assert "after merging E1" in out.reason
    calls: list = []
    out = pipeline.advance(folder, run=_agent(Handoff(status="done"), calls=calls))
    assert out.code == pipeline.ATTENTION and "the suite fails on the integration branch" in out.reason
    assert calls == []  # S1 did not start on top of the broken integration


def test_documents_committed_later_reach_the_integration(project):
    repo, folder = project
    with state.transaction(folder) as f:
        f.policy.delete_unit_branches = False
    assert engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), touch="e1.txt")).status is NodeStatus.DONE
    assert pipeline.integrate_done(folder, repo) is None
    (folder / "plan.md").write_text((folder / "plan.md").read_text() + "\nrevised after an answer\n")
    assert pipeline.sync_docs(folder, repo, state.load(folder), "docs: revise") is None
    assert pipeline.integrate_done(folder, repo) is None
    plan = _git(repo, "show", f"{INTEG}:{REL}/plan.md")
    assert "revised after an answer" in plan


def test_a_failed_snapshot_does_not_cost_the_attempt(project, monkeypatch):
    repo, folder = project
    agent = _agent([Handoff(status="blocked"), Handoff(status="done")], touch=["draft.txt", "e1.txt"])
    engine.run_unit(folder, "E1", run=agent)

    def broken(*a, **kw):
        raise worktree.WorktreeError("disk full")

    monkeypatch.setattr(worktree, "snapshot", broken)
    node = engine.run_unit(folder, "E1", run=agent)
    assert node.status is NodeStatus.DONE and node.attempt_refs == []
    assert any("the previous attempt was not saved: disk full" in w for w in node.warnings)


def test_the_suite_leaves_no_process_behind(tmp_path):
    pid_file = tmp_path / "pid"
    run = tester.run_tests(f"sleep 30 & echo $! > {pid_file}", tmp_path, timeout_s=10,
                           log_path=tmp_path / "out.log")
    assert run.passed
    pid = int(pid_file.read_text())
    import time
    for _ in range(50):  # SIGTERM is asynchronous
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.05)
    else:
        pytest.fail("the background process outlived the suite")


def test_the_test_log_is_rotated_when_it_grows(tmp_path, monkeypatch):
    log = tmp_path / "test-output.log"
    log.write_text("x" * 200)
    monkeypatch.setattr(tester, "MAX_LOG_BYTES", 100)
    tester.run_tests("echo fresh", tmp_path, timeout_s=10, log_path=log)
    assert (tmp_path / "test-output.log.1").read_text() == "x" * 200
    assert "fresh" in log.read_text() and "xxx" not in log.read_text()


async def test_a_failed_agent_reports_in_english(tmp_path):
    from claude_agent_sdk import ResultMessage as RM

    async def failing(*, prompt, options):
        yield RM(subtype="error_during_execution", duration_ms=1, duration_api_ms=1, is_error=True,
                 num_turns=1, session_id="s", total_cost_usd=0.01, result="boom")

    with pytest.raises(AgentError, match="the agent failed \\(error_during_execution\\)"):
        await run_agent("x", build_options(role="implementer", cwd=tmp_path), query_fn=failing)


# --- phase A: agent adapters --------------------------------------------------

from workflow_factory import agents as agents_pkg  # noqa: E402
from workflow_factory.agents import trace as agent_trace  # noqa: E402
from workflow_factory.agents.base import AgentRequest as Req  # noqa: E402
from workflow_factory.agents.claude import ClaudeAdapter, options_for  # noqa: E402


def test_requests_carry_the_role_intent_and_the_configured_agent(tmp_path):
    policy = Policy(agents={"reviewer": "claude"})
    req = Req(role="reviewer", cwd=tmp_path, policy=policy, schema=Review)
    assert (req.access, req.agent, req.model) == ("read_only", "claude", "sonnet")
    assert Req(role="implementer", cwd=tmp_path).access == "edit_and_shell"
    assert Req(role="analyst", cwd=tmp_path).access == "docs_only"
    assert Req(role="planner", cwd=tmp_path).access == "docs_and_git_read"
    with pytest.raises(ValueError, match="unknown agent: codex"):
        agents_pkg.adapter("codex")


def test_the_claude_adapter_maps_the_request_to_its_options(tmp_path):
    req = Req(role="reviewer", cwd=tmp_path, schema=Review, resume="s1", add_dirs=(tmp_path,))
    opts = options_for(req)
    assert opts.resume == "s1" and opts.add_dirs == [tmp_path]
    assert "Edit" not in opts.allowed_tools and opts.output_format["schema"] == Review.model_json_schema()
    assert any("push" in r for r in options_for(Req(role="implementer", cwd=tmp_path)).disallowed_tools)


async def test_the_claude_adapter_writes_the_normalized_trace(tmp_path):
    from claude_agent_sdk import AssistantMessage, TextBlock, ToolUseBlock
    out = Handoff(status="done").model_dump()

    async def q(*, prompt, options):
        yield AssistantMessage(content=[TextBlock("reading"), ToolUseBlock("t1", "Read", {"file_path": "a.py"})],
                               model="sonnet")
        yield _result(structured_output=out)

    trace_file = tmp_path / "trace.jsonl"
    res = await ClaudeAdapter(q).run("p", Req(role="implementer", cwd=tmp_path), trace_path=trace_file)
    assert res.handoff.status == "done"
    recs = [json.loads(line) for line in trace_file.read_text().splitlines()]
    assert [r["kind"] for r in recs] == ["assistant", "result"] and all(r["v"] == 1 for r in recs)
    assert recs[0]["blocks"][1] == {"kind": "tool_use", "tool": "Read", "input": {"file_path": "a.py"}}
    from workflow_factory import board
    shown = [board.summarize_trace_line(line) for line in trace_file.read_text().splitlines()]
    assert shown[0]["blocks"][1]["tool"] == "Read" and "end: success" in shown[1]["blocks"][0]["text"]


def test_usage_warnings_are_not_shown_as_the_limit():
    from workflow_factory import board
    allowed = agent_trace.line("rate_limit", status="allowed_warning")
    rejected = agent_trace.line("rate_limit", status="rejected")
    assert board.summarize_trace_line(allowed) is None
    assert board.summarize_trace_line(rejected)["blocks"][0]["text"] == "usage limit reached"
    legacy = json.dumps({"type": "RateLimitEvent", "data": {"rate_limit_info": {"status": "allowed_warning"}}})
    assert board.summarize_trace_line(legacy) is None


def test_commits_made_by_the_agent_are_folded_into_the_unit_commit(project):
    repo, folder = project
    with state.transaction(folder) as f:
        f.policy.max_review_rounds = 0

    async def committing(prompt, request, *, trace_path, timeout_s, schema):
        cwd = Path(request.cwd)
        (cwd / "e1.txt").write_text("x")
        (cwd / "undeclared.txt").write_text("y")
        _git(cwd, "add", "-A")
        _git(cwd, "commit", "-q", "-m", "agent commit")  # a CLI that cannot forbid it
        return AgentResult(Handoff(status="done", files=["e1.txt"]), cost_usd=0.1,
                           session_id="i", num_turns=1)

    node = engine.run_unit(folder, "E1", run=committing)
    assert node.status is NodeStatus.DONE
    assert any("the agent made 1 commit(s)" in w for w in node.warnings)
    log = _git(repo, "log", "--format=%s", f"feature/2026-01-01-export..{node.branch}").splitlines()
    assert log == ["feat(2026-01-01-export): E1 Create schema"]  # only the orchestrator's commit
    files = _git(repo, "show", "--name-only", "--format=", node.branch).split()
    assert files == ["e1.txt"]  # the undeclared file stayed out, even though the agent staged it


def test_a_stage_agent_commit_is_undone(spec_project):
    repo, folder = spec_project
    assert main(["init", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    before = _git(repo, "rev-parse", "HEAD")

    def committing_prd():
        (folder / "prd.md").write_text("# PRD")
        _git(repo, "add", "-A", str(folder / "prd.md"))
        _git(repo, "commit", "-q", "-m", "agent wrote the prd")
        return Handoff(status="done")

    st = pipeline.run_stage(folder, "readiness", run=_pipeline_agent(_stages(folder)))
    assert st.status is NodeStatus.DONE
    st = pipeline.run_stage(folder, "prd", run=_pipeline_agent(_stages(folder, prd=[committing_prd])))
    assert st.status is NodeStatus.DONE
    assert any("the agent made 1 commit(s)" in w for w in st.warnings)
    subjects = _git(repo, "log", "--format=%s", f"{before}..HEAD").splitlines()
    assert "agent wrote the prd" not in subjects and "docs(2026-01-01-export): prd" in subjects


def test_prompts_load_skills_on_any_cli(project):
    repo, folder = project
    f = state.load(folder)
    node = f.node("E1")
    text = prompts.implement_prompt(folder, f, node, "## Enabler 1", None)
    assert "Use the Skill tool" not in text
    path = stacks.skill_path("python:python-feature-development")
    assert path and path.name == "SKILL.md" and str(path) in text
    assert stacks.skill_path("nope:missing") is None and stacks.skill_path("no-colon") is None
    internal = prompts.internal_implement_prompt(folder, f, node, "## Enabler 1", None)
    assert "Task tool" not in internal and "if you\ncan delegate to subagents" in internal
    stage = prompts.stage_prompt("prd", folder, None)
    assert "workflow:workflow-create-prd" in stage and "workflow-create-prd/SKILL.md" in stage


def test_new_factories_put_worktrees_under_wfactory_and_old_ones_keep_theirs(project, tmp_path):
    repo, folder = project
    assert state.load(folder).policy.worktrees_dir == ".wfactory/worktrees"
    old = state.load(folder).model_dump(mode="json")
    del old["policy"]["worktrees_dir"]  # a factory.json written before the setting existed
    assert Factory.model_validate(old).policy.worktrees_dir == ".claude/worktrees"


def _limited(resets_at=None):
    return pipeline.Outcome(pipeline.RATE_LIMIT, "account usage limit reached", resets_at)


def test_wait_on_limit_sleeps_until_the_reset_and_goes_on(project, monkeypatch, capsys):
    repo, folder = project
    import workflow_factory.cli as cli_mod
    outcomes = [_limited(resets_at=10_000 + 600), pipeline.Outcome(pipeline.COMPLETE, "done")]
    monkeypatch.setattr(pipeline, "advance", lambda f, **kw: outcomes.pop(0))
    monkeypatch.setattr(cli_mod.time, "time", lambda: 10_000)
    slept: list = []
    monkeypatch.setattr(cli_mod.time, "sleep", slept.append)
    assert main(["run", str(folder), "--wait-on-limit"]) == 0
    assert slept == [600 + cli_mod.RESET_MARGIN_S]
    assert "waiting until" in capsys.readouterr().out


def test_wait_on_limit_steps_when_the_reset_is_unknown_and_respects_max_wait(project, monkeypatch, capsys):
    repo, folder = project
    import workflow_factory.cli as cli_mod
    monkeypatch.setattr(pipeline, "advance", lambda f, **kw: _limited())
    slept: list = []
    monkeypatch.setattr(cli_mod.time, "sleep", slept.append)
    assert main(["run", str(folder), "--wait-on-limit", "--max-wait", "0.5"]) == pipeline.RATE_LIMIT
    assert slept == [cli_mod.UNKNOWN_RESET_WAIT_S] * 2  # 2 × 15 min fit in half an hour
    assert "more than --max-wait 0.5h" in capsys.readouterr().out


def test_without_wait_on_limit_the_run_stops(project, monkeypatch):
    repo, folder = project
    import workflow_factory.cli as cli_mod
    monkeypatch.setattr(pipeline, "advance", lambda f, **kw: _limited(resets_at=1))
    monkeypatch.setattr(cli_mod.time, "sleep", lambda s: pytest.fail("must not wait"))
    assert main(["run", str(folder)]) == pipeline.RATE_LIMIT


def test_init_records_the_agent_and_warns_when_its_cli_is_missing(spec_project, monkeypatch, capsys):
    repo, folder = spec_project
    import workflow_factory.agents.claude as claude_mod
    monkeypatch.setattr(claude_mod.shutil, "which", lambda name: None)
    assert main(["init", str(folder), "--no-tests", "--agent", "claude"]) == 0
    captured = capsys.readouterr()
    assert "`claude` (Claude Code) is not installed" in captured.err
    assert state.load(folder).policy.agent == "claude" and "Agent: claude" in captured.out
