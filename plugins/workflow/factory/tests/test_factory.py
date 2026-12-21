import json
import os
import re
import subprocess
import threading
from pathlib import Path

import pytest
from claude_agent_sdk import ResultMessage

from workflow_factory import (board, coverage, engine, pipeline, plan, profiles, prompts, stacks,
                              state, tester, worktree)
from workflow_factory.cli import main
from workflow_factory.models import GateResult, VerifyResult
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
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0  # suite: see "test step"
    with state.transaction(folder) as f:
        f.policy.verify = False  # the feature verification has its own tests (see "verify")
    return repo, folder


APPROVED = Review(verdict="approved")


def _agent(handoff, calls: list | None = None, touch=None, reviews=()):
    """Simulated agent. `handoff` and `reviews` are consumed in order (the last one repeats);
    an item that is an exception is raised. Reviews not given approve. `touch` is the file
    the implementer creates in the cwd on every call (list: one per call; None creates nothing)."""
    handoffs = list(handoff) if isinstance(handoff, list) else [handoff]
    verdicts = list(reviews) or [APPROVED]

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        if schema is VerifyResult:  # feature verification, once the units are integrated
            if calls is not None:
                calls.append((prompt, options, "verifier"))
            return AgentResult(VerifyResult(verdict="approved", summary="ok"), cost_usd=0.1,
                               session_id="verifier-sess", num_turns=1)
        role = "reviewer" if schema is Review else "implementer"
        if calls is not None:
            calls.append((prompt, options, role))
        queue = verdicts if role == "reviewer" else handoffs
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if role == "implementer" and touch:
            name = (touch.pop(0) if len(touch) > 1 else touch[0]) if isinstance(touch, list) else touch
            if name:  # names the scenarios of the prompt, as a test would
                ids = " ".join(dict.fromkeys(re.findall(r"\bSC-\d+\b", prompt)))
                (Path(options.cwd) / name).write_text(f"x {ids}".strip())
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


SCENARIO_PLAN = """# Plan: Orders

## Architectural Decisions
Reuse the cart service.

---

## Definition of Done
- [ ] Every acceptance scenario has a passing test

---

## Spec Coverage

| Spec criterion | Scenarios |
|----------------|-----------|
| AC-1 | S1-AC1, S1-AC2 |

---

## User Stories

## Story 1: Create order
**Depends on:** none

### Acceptance Criteria
- [ ] **S1-AC1 — Creates an order from a valid cart** `[integration]` ← AC-1
  - Given a cart with 2 items in stock
  - When the customer submits the order
  - Then the response is 201 with status PENDING
- [ ] **S1-AC2 — Rejects an empty cart** `[integration]` ← AC-1
  - Given an empty cart
  - When the customer submits the order
  - Then the response is 422 with code CART_EMPTY
"""


def test_scenario_plan_keeps_given_when_then_in_the_unit_block(tmp_path):
    (tmp_path / "plan.md").write_text(SCENARIO_PLAN)
    f = plan.import_plan(tmp_path, tmp_path)
    assert [(n.id, n.depends_on) for n in f.nodes] == [("S1", [])]
    block = plan.unit_blocks(SCENARIO_PLAN)["S1"]
    assert "S1-AC2" in block and "Then the response is 422" in block
    assert "Spec Coverage" not in block and "Definition of Done" not in block


def test_prompts_tie_tests_and_review_to_scenario_ids(tmp_path):
    (tmp_path / "plan.md").write_text(SCENARIO_PLAN)
    f = plan.import_plan(tmp_path, tmp_path)
    node, block = f.nodes[0], plan.unit_blocks(SCENARIO_PLAN)["S1"]
    for text in (prompts.implement_prompt(tmp_path, f, node, block),
                 prompts.internal_implement_prompt(tmp_path, f, node, block)):
        assert "scenario id in the test name" in text
        assert "acceptance criteria ids (`SC-3`, `E1-AC1`)" in text
    review = prompts.review_prompt(tmp_path, f, node, block, Handoff(status="done"))
    assert "workflow:workflow-verify" in review and "mode `unit`" in review
    skill = (Path(prompts.__file__).resolve().parents[3] / "skills" / "workflow-verify" / "references" / "unit.md").read_text()
    assert "identifiable by the" in skill and "**high** finding" in skill
    plan_prompt = prompts.stage_prompt("plan", tmp_path)
    assert "\"Breakdown\" table" in plan_prompt and "not planned: <reason>" in plan_prompt
    spec = prompts.stage_prompt("spec", tmp_path)
    assert "workflow:workflow-specify" in spec and "Not Covered" in spec
    assert "prd-template.md" in prompts.stage_prompt("readiness", tmp_path)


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
    assert main(["init", "--no-verify", str(folder), "--force", "--no-commit"]) == 0
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls))
    assert Path(calls[0][1].cwd) == repo.resolve() and node.worktree is None


def test_cli_errors_and_status(project, capsys):
    _, folder = project
    assert main(["init", "--no-verify", str(folder)]) == 2  # already exists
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


def test_commit_undeclared_policy_takes_what_the_handoff_forgot(project):
    _, folder = project
    # the suite leaves a file the implementer did not declare; with the policy on it is committed
    _with_tests(folder, "echo extra > b.py", max_review_rounds=0, commit_undeclared=True)
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done", files=["a.py"]), touch="a.py"))
    wt = Path(node.worktree)
    assert sorted(_git(wt, "show", "--name-only", "--format=", "HEAD").split()) == ["a.py", "b.py"]
    assert node.status is NodeStatus.DONE and not node.warnings
    assert _git(wt, "status", "--porcelain") == ""


def test_commit_undeclared_policy_keeps_the_feature_folder_out(project):
    _, folder = project
    _with_tests(folder, "true", max_review_rounds=0, commit_undeclared=True)
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done", files=["a.py"]), touch="a.py"))
    assert node.status is NodeStatus.DONE
    changed = _git(Path(node.worktree), "show", "--name-only", "--format=", "HEAD").split()
    assert changed == ["a.py"] and not any(p.startswith(".specs") for p in changed)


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
    assert main(["init", "--no-verify", str(folder), "--force"]) == 0
    assert state.load(folder).policy.test_commands == {"python": "python -m pytest"}
    assert "python: `python -m pytest`" in capsys.readouterr().out
    assert main(["init", "--no-verify", str(folder), "--force", "--test-command", "make test"]) == 0
    assert state.load(folder).policy.test_commands == {"*": "make test"}
    assert main(["init", "--no-verify", str(folder), "--force", "--no-tests"]) == 0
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
    # the verifier is the reviewer plus subagents, still read-only
    verifier, reviewer = PROFILES["verifier"], PROFILES["reviewer"]
    assert set(verifier.tools) == set(reviewer.tools) | {"Task"}
    assert set(verifier.allowed_tools) == set(reviewer.allowed_tools) | {"Agent", "Task"}
    opts = build_options(role="reviewer", cwd=tmp_path, profile_name="verifier")
    assert "Task" in opts.tools and opts.model == Policy().model("reviewer")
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
def prd_project(tmp_path: Path) -> tuple[Path, Path]:
    """Git repo with only prd.md (no spec or plan), and no factory.json yet."""
    repo = tmp_path / "repo"
    folder = repo / ".specs" / "features" / "2026-01-01-export"
    folder.mkdir(parents=True)
    (folder / "prd.md").write_text("# PRD\nExport orders as CSV.\n")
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


SPEC = """---
status: draft
---
# Spec: Export

## Use Cases

### UC-1: Export orders ← J-1
**Scenarios:**
- **SC-1 — Migration creates the table** `[integration]`
  - Given an empty database
  - When the migration runs
  - Then the exports table exists
- **SC-2 — Exports orders as CSV** `[integration]` ← VC-1
  - Given 2 orders
  - When the user exports them
  - Then a CSV with 2 rows is generated
- **SC-3 — Lists past exports** `[e2e]`
  - Given 1 export
  - When the user opens the exports page
  - Then the export is listed
"""

# PLAN with its criteria as the ids of SPEC's scenarios (what the plan stage writes).
STAGE_PLAN = (PLAN.replace("- [ ] migration applies", "- [ ] **SC-1** `[integration]` — migration")
              .replace("- [ ] csv is generated", "- [ ] **SC-2** `[integration]` — csv")
              .replace("- [ ] list is shown", "- [ ] **SC-3** `[e2e]` — list"))


def _stages(folder: Path, **override):
    script = {"readiness": [READY], "spec": [_writes(folder, "spec.md", SPEC)],
              "plan": [_writes(folder, "plan.md", STAGE_PLAN)]}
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


def test_init_picks_the_stages_from_what_the_folder_has(prd_project, capsys):
    _, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    f = state.load(folder)
    assert [(s.name, s.status.value, s.provided) for s in f.stages] == [
        ("readiness", "pending", False), ("spec", "pending", False), ("plan", "pending", False)]
    assert f.nodes == [] and f.base_branch == "main"
    assert "Stages: readiness" in capsys.readouterr().out
    assert main(["next", str(folder)]) == 1 and "stage: readiness (pending)" in capsys.readouterr().out
    (folder / "spec.md").write_text("# Spec")  # no scenarios: not a spec to plan from
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force"]) == 0
    assert [(s.name, s.provided) for s in state.load(folder).stages] == [
        ("readiness", False), ("spec", False), ("plan", False)]
    (folder / "spec.md").write_text(SPEC)
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force"]) == 0
    assert [(s.name, s.provided) for s in state.load(folder).stages] == [
        ("readiness", True), ("spec", True), ("plan", False)]
    (folder / "plan.md").write_text(PLAN)
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force"]) == 0
    assert state.load(folder).stages == [] and len(state.load(folder).nodes) == 3
    for name in ("spec.md", "prd.md", "plan.md", "factory.json"):
        (folder / name).unlink()
    assert main(["init", "--no-verify", str(folder)]) == 2


def test_legacy_product_spec_starts_at_readiness(tmp_path):
    (tmp_path / "spec.md").write_text("---\nstatus: specified\n---\n# Spec\n")
    assert [(s.name, s.status.value) for s in pipeline.initial_stages(tmp_path)] == [
        ("readiness", "pending"), ("spec", "pending"), ("plan", "pending")]
    (tmp_path / "prd.md").write_text("# PRD\n")  # the old pair: migrated by the spec stage
    assert [(s.name, s.provided) for s in pipeline.initial_stages(tmp_path)] == [
        ("readiness", False), ("spec", False), ("plan", False)]
    (tmp_path / "prd.md").unlink()
    (tmp_path / "spec.md").write_text("---\ntitle: x\nstatus: draft\n---\n# Spec\n")
    assert not pipeline.initial_stages(tmp_path)[1].provided  # a draft with no scenarios
    (tmp_path / "spec.md").write_text("# Hand-written product notes\n")  # no frontmatter either
    assert not pipeline.initial_stages(tmp_path)[1].provided
    (tmp_path / "spec.md").write_text(SPEC)
    assert pipeline.initial_stages(tmp_path)[1].provided  # new technical spec


def test_prd_is_an_alias_of_the_spec_stage(prd_project):
    _, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    agent = _pipeline_agent(_stages(folder))
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE
    pipeline.approve(folder, "prd")  # name of the gate before workflow 2.0
    assert state.load(folder).approvals == ["spec"]


def test_full_autonomy_goes_from_prd_to_integrated_branch(prd_project):
    repo, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt"]) == 0
    calls: list = []
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder), calls=calls))
    assert out.code == pipeline.COMPLETE and "no `origin` remote" in out.reason
    assert [c[0] for c in calls] == ["readiness", "spec", "plan"]
    assert "workflow:workflow-specify" in calls[1][1] and "workflow:workflow-plan" in calls[2][1]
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


def test_gates_stop_the_run_until_approved_and_pr_is_opened(prd_project, tmp_path):
    repo, folder = prd_project
    bare = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    _git(repo, "remote", "add", "origin", str(bare))
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0  # default autonomy: gated
    calls: list = []
    agent = _pipeline_agent(_stages(folder), calls=calls)
    opened: list = []

    def gh(path, base, branch, title, body):
        opened.append((base, branch, title, body))
        return "https://example.com/pr/1"

    out = pipeline.advance(folder, run=agent, gh=gh)
    assert out.code == pipeline.GATE and "gate spec" in out.reason
    assert pipeline.advance(folder, run=agent, gh=gh).code == pipeline.GATE
    assert [c[0] for c in calls] == ["readiness", "spec"]  # stopped: nothing runs again
    assert "spec ✅ done (waiting for approval)" in state.render_status(state.load(folder))
    with pytest.raises(engine.UnitError, match="not ready for approval yet"):
        pipeline.approve(folder, "plan")
    pipeline.approve(folder, "spec")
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


def test_pr_failure_is_reported_and_retried(prd_project, tmp_path):
    repo, folder = prd_project
    bare = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    _git(repo, "remote", "add", "origin", str(bare))
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    agent = _pipeline_agent(_stages(folder))

    def broken(*args):
        raise RuntimeError("gh pr create: not logged in")

    out = pipeline.advance(folder, run=agent, gh=broken)
    assert out.code == pipeline.ATTENTION and "not logged in" in out.reason
    integ = state.load(folder).integration
    assert integ.pushed and integ.pr_url is None and "not logged in" in integ.pr_error
    out = pipeline.advance(folder, run=agent, gh=lambda *a: "https://example.com/pr/2")
    assert out.code == pipeline.COMPLETE and state.load(folder).integration.pr_error is None


def test_no_pr_policy_ends_at_the_integration_branch(prd_project, tmp_path):
    repo, folder = prd_project
    _git(repo, "remote", "add", "origin", str(tmp_path / "nowhere.git"))
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--autonomy", "full", "--no-pr"]) == 0
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder)),
                           gh=lambda *a: pytest.fail("gh must not be called"))
    assert out.code == pipeline.COMPLETE and "PR turned off" in out.reason


def test_immature_prd_asks_and_resumes_with_the_answers(prd_project):
    _, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    asks = Readiness(ready=False, missing=["scope"], questions=["Which formats?"])
    calls: list = []
    agent = _pipeline_agent(_stages(folder, readiness=[asks, READY]), calls=calls)
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.ATTENTION and "readiness is waiting for answers" in out.reason
    assert "readiness: ? Which formats?" in state.render_status(state.load(folder))
    assert pipeline.advance(folder, run=agent).code == pipeline.ATTENTION and len(calls) == 1
    st = pipeline.run_stage(folder, "readiness", answers="only CSV", run=agent)
    name, prompt, options = calls[1]
    assert "only CSV" in prompt and "prd.md" in prompt and options.resume == "readiness-sess"
    assert st.status is NodeStatus.DONE and st.attempts == 1 and st.cost_usd == pytest.approx(0.4)
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE


def test_user_can_vouch_for_the_prd(prd_project):
    _, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    assert main(["approve", str(folder), "readiness"]) == 0
    st = state.load(folder).stage("readiness")
    assert st.status is NodeStatus.DONE and st.provided
    assert main(["approve", str(folder), "banana"]) == 2


def test_unparsable_plan_is_retried_with_the_error_then_gives_up(prd_project):
    _, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    calls: list = []
    bad = _writes(folder, "plan.md", "# Plan\nno units here\n")
    agent = _pipeline_agent(_stages(folder, plan=[bad, _writes(folder, "plan.md", STAGE_PLAN)]), calls=calls)
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE
    plans = [c for c in calls if c[0] == "plan"]
    assert len(plans) == 2 and "not in the expected format" in plans[1][1]
    (folder / "plan.md").unlink()
    (folder / "spec.md").unlink()
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--autonomy", "full", "--force"]) == 0
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder, plan=[bad])))
    assert out.code == pipeline.ATTENTION and "has no attempts left" in out.reason
    assert state.load(folder).stage("plan").attempts == 2
    assert main(["reset", str(folder), "plan"]) == 0
    assert state.load(folder).stage("plan").status is NodeStatus.PENDING


def test_stage_missing_document_fails_and_outside_changes_are_flagged(prd_project):
    repo, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    forgot = Handoff(status="done")  # says done without writing spec.md
    sneaky = _writes(folder, "spec.md", SPEC, extra=repo / "hack.py")
    agent = _pipeline_agent(_stages(folder, spec=[forgot, sneaky]))
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE
    st = state.load(folder).stage("spec")
    assert st.attempts == 2 and st.warnings == ["changed outside the feature folder: hack.py"]


def test_run_retries_blocked_units_and_stops_on_questions(project):
    _, folder = project
    flaky = _agent([Handoff(status="blocked", notes="flaky"), Handoff(status="done")])
    out = pipeline.advance(folder, run=flaky)
    assert out.code == pipeline.COMPLETE and state.load(folder).node("E1").attempts == 2
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force"]) == 0
    out = pipeline.advance(folder, run=_agent(Handoff(status="needs_human", questions=["?"])))
    assert out.code == pipeline.ATTENTION
    assert "E1 (needs_human)" in out.reason and "waiting: S1, S2" in out.reason
    assert state.load(folder).integration.status is NodeStatus.PENDING
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force"]) == 0
    out = pipeline.advance(folder, run=_agent(Handoff(status="blocked", notes="never")))
    assert out.code == pipeline.ATTENTION and "E1 (blocked)" in out.reason
    assert state.load(folder).node("E1").attempts == 2  # honours max_attempts


def _parallel_project(folder: Path, *extra: str) -> None:
    (folder / "plan.md").write_text(FLAT_PLAN)
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force", *extra]) == 0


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
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force", "--autonomy", "supervised"]) == 0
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
    assert "result: complete" in out and "Gates: plan, pr, readiness, spec" in out


def test_model_per_role_defaults_and_overrides(project, tmp_path, capsys):
    _, folder = project
    assert {r: Policy().model(r) for r in ("analyst", "planner", "implementer", "reviewer")} == {
        "analyst": "claude-sonnet-5-5", "planner": "claude-opus-5-5", "implementer": "claude-sonnet-5-5", "reviewer": "claude-sonnet-5-5"}
    assert build_options(role="reviewer", cwd=tmp_path).model == "claude-sonnet-5-5"
    assert build_options(role="planner", cwd=tmp_path).model == "claude-opus-5-5"
    custom = Policy(models={"reviewer": "claude-haiku-5-5", "implementer": "inherit"})
    assert build_options(role="reviewer", cwd=tmp_path, policy=custom).model == "claude-haiku-5-5"
    assert build_options(role="implementer", cwd=tmp_path, policy=custom).model is None
    assert build_options(role="analyst", cwd=tmp_path, policy=custom).model == "claude-sonnet-5-5"
    assert main(["init", "--no-verify", str(folder), "--force", "--no-tests", "--model", "all=claude-haiku-5-5",
                 "--model", "planner=claude-opus-5-5"]) == 0
    assert state.load(folder).policy.models == {
        "analyst": "claude-haiku-5-5", "planner": "claude-opus-5-5", "implementer": "claude-haiku-5-5", "reviewer": "claude-haiku-5-5"}
    assert "Models: analyst claude-haiku-5-5, planner claude-opus-5-5, implementer claude-haiku-5-5, reviewer claude-haiku-5-5" in capsys.readouterr().out
    assert main(["init", "--no-verify", str(folder), "--force", "--model", "tester=claude-haiku-5-5"]) == 2
    assert main(["init", "--no-verify", str(folder), "--force", "--model", "reviewer"]) == 2


def test_gate_presets_and_legacy_alias():
    assert Policy().active_gates() == {"readiness", "spec", "plan", "verify", "pr"}
    assert Policy(autonomy="full").active_gates() == set()
    assert Policy(autonomy="supervised").active_gates() == {"readiness", "spec", "plan", "unit", "verify", "pr"}
    assert Policy(autonomy="full", gates=["prd", "plan", "merge"]).active_gates() == {"spec", "plan", "pr"}
    assert Factory.model_validate({"feature": "old", "policy": {"gates": ["prd", "plan", "merge"]},
                                  "nodes": []}).stages == []


def test_factory_json_from_before_the_spec_stage_still_loads():
    old = Factory.model_validate({"feature": "old", "approvals": ["prd"], "nodes": [],
                                  "stages": [{"name": "readiness", "status": "done"},
                                             {"name": "prd", "status": "done"}, {"name": "plan"}]})
    assert [s.name for s in old.stages] == ["readiness", "spec", "plan"]
    assert old.approvals == ["spec"] and old.stage("prd").name == "spec"
    assert state.pending_gate(old) is None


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
    assert root is not None and set(profiles.PROFILES) <= set(stacks.STACKS)  # the others use GENERIC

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
    assert main(["init", "--no-verify", str(folder), "--force", "--implementer", "internal",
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
    for expected in ("## Java / Spring Boot (java)", "developer  java:java-developer",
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


def test_rate_limit_in_a_stage_keeps_its_attempts(prd_project):
    _, spec_folder = prd_project
    assert main(["init", "--no-verify", str(spec_folder), "--no-tests", "--autonomy", "full"]) == 0
    out = pipeline.advance(spec_folder, run=_pipeline_agent(_stages(spec_folder, readiness=[LIMIT])))
    assert out.code == pipeline.RATE_LIMIT
    st = state.load(spec_folder).stage("readiness")
    assert st.status is NodeStatus.PENDING and st.attempts == 0
    assert pipeline.advance(spec_folder, run=_pipeline_agent(_stages(spec_folder))).code == pipeline.COMPLETE


# --- feature documents on the integration branch ---------------------------


def _integrated(prd_project, extra_init: tuple[str, ...] = ()) -> tuple[Path, Path, Factory]:
    repo, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt",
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


def test_integration_commits_the_feature_documents(prd_project):
    repo, folder, f = _integrated(prd_project)
    branch, rel = f.integration.branch, ".specs/features/2026-01-01-export"
    files = set(_git(repo, "ls-tree", "-r", "--name-only", branch, "--", rel).splitlines())
    assert {f"{rel}/{n}" for n in ("spec.md", "prd.md", "plan.md", "implementation-status.md")} <= files
    assert not any("/artifacts/" in n for n in files)
    assert not any(n.endswith(("factory.json", ".jsonl", ".log", ".lock", ".run")) for n in files)
    assert not any("/answers/" in n for n in files)
    assert _git(repo, "log", "-1", "--format=%s", branch) == "docs(2026-01-01-export): add the feature documents"
    status = _git(repo, "show", f"{branch}:{rel}/implementation-status.md")
    assert "Integrated into" in status  # written after the integration was recorded
    # SPEC has an [e2e] scenario and the policy no e2e_command: said once, nothing else
    assert f.integration.warnings == [
        "1 [e2e] scenario(s) not run by the factory (SC-3): no e2e_command in the policy "
        "(`wfactory init --e2e-command`); check them by hand"]
    assert _git(repo, "status", "--porcelain", "--", rel) == ""  # docs committed, run state excluded


def test_integrating_again_does_not_repeat_the_docs_commit(prd_project):
    repo, folder, f = _integrated(prd_project)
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


def test_ignored_specs_are_not_forced_into_the_branch(prd_project):
    repo, folder = prd_project
    (repo / ".gitignore").write_text(".specs/\n")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-q", "-m", "ignore specs")
    repo, folder, f = _integrated((repo, folder))
    files = _git(repo, "ls-tree", "-r", "--name-only", f.integration.branch, "--", ".specs")
    assert files == ""
    assert f.integration.status is NodeStatus.DONE
    assert "ignored by the project's .gitignore" in f.integration.warnings[-1]
    assert "warning: `.specs/features/2026-01-01-export` is ignored" in state.render_status(f)


def test_commit_docs_policy_turns_it_off(prd_project):
    repo, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt"]) == 0
    with state.transaction(folder) as f:
        f.policy.commit_docs = False
    pipeline.advance(folder, run=_pipeline_agent(_stages(folder)))
    f = state.load(folder)
    rel = ".specs/features/2026-01-01-export"
    # only what init committed: no stage commits and no final docs commit
    assert _git(repo, "log", "--format=%s", f.feature_branch, "--", rel).splitlines() == [
        "docs(2026-01-01-export): add the feature documents"]
    files = _git(repo, "ls-tree", "-r", "--name-only", f.integration.branch, "--", rel)
    assert f"{rel}/spec.md" not in files and f"{rel}/plan.md" not in files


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
    assert names == ["spec.md"]


# --- feature branch: the documents live on it -------------------------------

FEATURE = "feature/2026-01-01-export"
REL = ".specs/features/2026-01-01-export"


def _tree(repo: Path, ref: str) -> set[str]:
    return set(_git(repo, "ls-tree", "-r", "--name-only", ref, "--", REL).splitlines())


def test_init_on_the_default_branch_creates_the_feature_branch_and_commits_the_docs(prd_project, capsys):
    repo, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    assert "created branch `feature/2026-01-01-export`" in capsys.readouterr().out
    f = state.load(folder)
    assert (f.base_branch, f.feature_branch) == ("main", FEATURE)
    assert worktree.current_branch(repo) == FEATURE
    assert _tree(repo, FEATURE) == {f"{REL}/prd.md"}
    assert _tree(repo, "main") == set()  # main is left alone
    assert _git(repo, "log", "-1", "--format=%s", FEATURE) == "docs(2026-01-01-export): add the feature documents"
    assert _git(repo, "status", "--porcelain") == ""  # factory.json and the run state are ignored
    assert (folder / state.STATE_FILE).exists()
    assert "Branches: documents on `feature/2026-01-01-export`; pull request into `main`" in state.render_status(f)


def test_init_on_another_branch_uses_it_as_the_feature_branch(prd_project):
    repo, folder = prd_project
    _git(repo, "switch", "-q", "-c", "my-work")
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    f = state.load(folder)
    assert (f.base_branch, f.feature_branch) == ("main", "my-work")
    assert worktree.current_branch(repo) == "my-work" and not worktree.branch_exists(repo, FEATURE)
    assert f"{REL}/prd.md" in _tree(repo, "my-work")


def test_init_base_option_and_remote_default(prd_project, tmp_path):
    repo, folder = prd_project
    _git(repo, "switch", "-q", "-c", "develop")
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--base", "develop"]) == 0
    assert state.load(folder).base_branch == "develop" and worktree.current_branch(repo) == FEATURE
    bare = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "trunk", str(bare))
    _git(repo, "remote", "add", "origin", str(bare))
    _git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
    assert worktree.default_branch(repo) == "trunk"


def test_init_refuses_an_existing_feature_branch_and_a_detached_head(prd_project):
    repo, folder = prd_project
    _git(repo, "branch", FEATURE)
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 2
    assert worktree.current_branch(repo) == "main" and not (folder / state.STATE_FILE).exists()
    _git(repo, "branch", "-D", FEATURE)
    _git(repo, "switch", "-q", "--detach")
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 2


def test_init_warns_about_changes_carried_to_the_feature_branch(prd_project, capsys):
    repo, folder = prd_project
    (repo / "pyproject.toml").write_text("[project]\nname='changed'\n")
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    assert "pyproject.toml" in capsys.readouterr().err
    assert "pyproject.toml" not in _git(repo, "show", "--name-only", "--format=", FEATURE)  # not committed


def test_no_worktree_mode_creates_no_branch(prd_project):
    repo, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--no-commit"]) == 0
    f = state.load(folder)
    assert f.feature_branch is None and worktree.current_branch(repo) == "main"
    assert not worktree.branch_exists(repo, FEATURE) and not (folder / ".gitignore").exists()


def test_stages_commit_their_documents_and_units_start_with_them(prd_project):
    repo, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt"]) == 0
    seen: list[set[str]] = []

    async def unit(prompt, options, *, trace_path, timeout_s, schema):
        if schema is Review:
            return AgentResult(output=Review(verdict="approved"), cost_usd=0.0, session_id="r",
                               num_turns=1)
        seen.append({p.name for p in (Path(options.cwd) / REL).glob("*.md")})
        (Path(options.cwd) / "e1.txt").write_text(" ".join(re.findall(r"\bSC-\d+\b", prompt)))
        return AgentResult(output=Handoff(status="done", files=["e1.txt"]), cost_usd=0.0,
                           session_id="s", num_turns=1)

    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder), unit=unit))
    assert out.code == pipeline.COMPLETE, out.reason
    subjects = _git(repo, "log", "--format=%s", FEATURE).splitlines()
    assert "docs(2026-01-01-export): spec" in subjects and "docs(2026-01-01-export): plan" in subjects
    assert {"spec.md", "prd.md", "plan.md"} <= seen[0]  # the unit's worktree has the documents


def test_run_stops_when_the_checkout_left_the_feature_branch(prd_project):
    repo, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    _git(repo, "switch", "-q", "main")
    calls: list = []
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder), calls=calls))
    assert out.code == pipeline.ATTENTION and f"git switch {FEATURE}" in out.reason
    assert calls == []  # nothing ran


def test_merging_the_pull_request_into_main_does_not_collide(prd_project):
    """The original bug: untracked copies of the documents on main blocked `git pull`."""
    repo, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt"]) == 0
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder)))
    assert out.code == pipeline.COMPLETE, out.reason
    integ = state.load(folder).integration.branch
    assert {f"{REL}/spec.md", f"{REL}/prd.md", f"{REL}/plan.md",
            f"{REL}/implementation-status.md"} <= _tree(repo, integ)
    _git(repo, "switch", "-q", "main")  # after the PR is merged, the user goes back to main
    _git(repo, "merge", "-q", "--no-edit", integ)  # what `git pull` does with the merged PR
    assert (folder / "spec.md").exists() and (folder / "plan.md").exists()
    assert (repo / "e1.txt").exists()


def test_run_state_is_excluded_locally_on_every_branch(prd_project):
    repo, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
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


def test_the_status_report_goes_only_with_the_integration(prd_project):
    repo, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--autonomy", "full", "--test-command", "test -f e1.txt"]) == 0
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


# --- coverage between PRD, spec and plan (workflow 2.0) --------------------

def test_unit_prompts_carry_the_unit_scenarios_from_the_spec(tmp_path):
    (tmp_path / "spec.md").write_text(SPEC)
    (tmp_path / "plan.md").write_text(STAGE_PLAN)
    f = plan.import_plan(tmp_path, tmp_path)
    node = f.node("S1")
    block = plan.unit_blocks(STAGE_PLAN)["S1"]
    for text in (prompts.implement_prompt(tmp_path, f, node, block),
                 prompts.internal_implement_prompt(tmp_path, f, node, block),
                 prompts.review_prompt(tmp_path, f, node, block,
                                       Handoff(status="done", scenario_tests=["SC-2: t.py::test_csv"]))):
        assert "## Scenarios of this unit" in text
        assert "UC-1: Export orders" in text and "Then a CSV with 2 rows is generated" in text
        assert "Migration creates the table" not in text  # SC-1 belongs to E1
        assert f"Spec: {tmp_path / 'spec.md'}" in text  # the spec stays a reference
    assert "SC-2: t.py::test_csv" in text  # the reviewer starts from the implementer's map
    ghost = block.replace("**SC-2**", "**SC-9**")
    assert "Not found in spec.md: SC-9" in prompts.implement_prompt(tmp_path, f, node, ghost)


def test_spec_check_wants_scenarios_and_every_prd_item(tmp_path):
    (tmp_path / "prd.md").write_text("### J-1: Export\n- **BR-1:** x\n- **VC-1:** csv ← J-1\n")
    (tmp_path / "spec.md").write_text("---\nstatus: explored\n---\n# Old product spec\n")
    assert "has no test scenarios" in coverage.check_spec(tmp_path)[0]
    (tmp_path / "spec.md").write_text(SPEC)
    assert coverage.check_spec(tmp_path) == [
        'PRD items absent from spec.md (link them from a use case or scenario, `← <id>`, or list '
        'them under "Not Covered" as `- <id> — not covered: <reason>`): BR-1']
    (tmp_path / "spec.md").write_text(SPEC + "\n## Not Covered\n- BR-1 — not covered: later\n")
    assert coverage.check_spec(tmp_path) == []


def test_plan_check_assigns_each_scenario_to_one_unit(tmp_path):
    (tmp_path / "spec.md").write_text(SPEC + "\n### API-1: GET /exports\n")
    (tmp_path / "plan.md").write_text(STAGE_PLAN.replace("**SC-3**", "**SC-2**") + "\n**SC-7**\n")
    problems = coverage.check_plan(tmp_path)
    assert "spec scenarios in no unit's acceptance criteria: SC-3" in problems
    assert "scenarios in more than one unit (each belongs to exactly one): SC-2 (S1, S2)" in problems
    assert any("SC-7" in p for p in problems)
    assert any(p.startswith("spec items no unit delivers") and "API-1" in p for p in problems)
    (tmp_path / "plan.md").write_text(STAGE_PLAN + "\n| API-1 | S1 |\n")
    assert coverage.check_plan(tmp_path) == []
    (tmp_path / "spec.md").write_text("# Legacy spec, no scenario ids\n")
    assert coverage.check_plan(tmp_path) == []  # nothing to check against


def test_spec_and_plan_stages_are_retried_until_they_cover_the_documents(prd_project):
    _, folder = prd_project
    (folder / "prd.md").write_text("# PRD\n### J-1: Export\n- **VC-1:** csv ← J-1\n- **VC-2:** zip ← J-1\n")
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    calls: list = []
    full = SPEC + "\n| VC-2 | not covered: next release |\n"
    gap = _writes(folder, "plan.md", STAGE_PLAN.replace("- [ ] **SC-3** `[e2e]` — list", "- [ ] list"))
    agent = _pipeline_agent(_stages(folder, spec=[_writes(folder, "spec.md", SPEC),
                                                  _writes(folder, "spec.md", full)],
                                    plan=[gap, _writes(folder, "plan.md", STAGE_PLAN)]), calls=calls)
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE
    specs = [c[1] for c in calls if c[0] == "spec"]
    plans = [c[1] for c in calls if c[0] == "plan"]
    assert len(specs) == 2 and "PRD items absent from spec.md" in specs[1] and "VC-2" in specs[1]
    assert len(plans) == 2 and "no unit's acceptance criteria: SC-3" in plans[1]


def test_a_prd_written_by_the_agent_waits_for_approval(prd_project):
    _, folder = prd_project
    (folder / "prd.md").rename(folder / "source.md")
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0  # gated

    def drafts():
        (folder / "prd.md").write_text("# PRD\n")
        return READY

    calls: list = []
    agent = _pipeline_agent(_stages(folder, readiness=[drafts]), calls=calls)
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.GATE and out.reason.startswith("gate readiness: review prd.md")
    assert [c[0] for c in calls] == ["readiness"]
    pipeline.approve(folder, "readiness")
    out = pipeline.advance(folder, run=agent)
    assert "gate spec" in out.reason and [c[0] for c in calls] == ["readiness", "spec"]


def test_a_prd_given_by_the_user_needs_no_approval(prd_project):
    _, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder)))
    assert "gate spec" in out.reason and not state.load(folder).stage("readiness").drafted


def test_the_e2e_command_runs_on_the_integration_branch(prd_project):
    repo, folder, f = _integrated(prd_project, ("--e2e-command", "test -f s2.txt"))
    assert [t.command for t in f.integration.tests] == ["test -f e1.txt", "test -f s2.txt"]
    assert all(t.passed for t in f.integration.tests) and f.integration.warnings == []


def test_unmet_scenarios_show_their_title(project):
    _, folder = project
    (folder / "spec.md").write_text(SPEC)
    engine.run_unit(folder, "E1", run=_agent(Handoff(status="blocked", criteria_unmet=["SC-1"])))
    f = state.load(folder)
    assert "unmet criterion: SC-1 — Migration creates the table" in state.render_status(f, folder)
    card = next(c for c in board.feature_lane(folder, f, str(folder))["cards"] if c["id"] == "E1")
    assert card["reason"] == "unmet criterion: SC-1 — Migration creates the table"
    assert coverage.describe(folder, ["SC-1: no table", "E1-AC1"]) == ["SC-1: no table", "E1-AC1"]


def test_readiness_reads_the_checklist_from_the_prd_template():
    text = prompts.stage_prompt("readiness", Path("/tmp/feature"))
    assert "validation criteria" in text and "out of scope" in text
    assert "prd-template.md (find it with Glob" not in text  # found next to the factory


def test_the_planner_also_gets_the_architecture_plugin(tmp_path):
    names = lambda role: [p["path"].rsplit("/", 1)[-1]  # noqa: E731
                          for p in build_options(role=role, cwd=tmp_path).plugins]
    assert "architecture" in names("planner")
    assert "architecture" not in names("implementer")


# --- review round: dropped ids, ids outside the body, check command, scenario tests ----------

def test_dropped_ids_leave_the_coverage_checks(tmp_path):
    (tmp_path / "prd.md").write_text("---\nsource: jira:BR-123\n---\n### J-1: Export\n"
                                     "- **VC-1:** csv ← J-1\n- **VC-2:** zip (dropped: later)\n"
                                     "<!-- VC-9 is only an example -->\n```\nBR-77\n```\n")
    spec = SPEC.replace("- **SC-3 — Lists past exports** `[e2e]`",
                        "- **SC-3 — Lists past exports** `[e2e]` (dropped: next release)")
    (tmp_path / "spec.md").write_text(spec + "\n### API-1: GET /exports\n- API-2 (dropped: merged into API-1)\n")
    assert coverage.check_spec(tmp_path) == []  # BR-123, VC-2, VC-9 and BR-77 are not PRD items
    plan_text = (STAGE_PLAN.replace("- [ ] **SC-3** `[e2e]` — list", "- [ ] list")
                 .replace("**Blocks:** Story 1, Story 2", "**Blocks:** Story 1, Story 2\n**Delivers:** API-1"))
    (tmp_path / "plan.md").write_text(plan_text)
    assert coverage.check_plan(tmp_path) == []  # SC-3 and API-2 are dropped
    assert "SC-3" not in coverage.scenarios(spec) and coverage.e2e_scenarios(spec) == []


def test_spec_check_catches_duplicates_tags_questions_and_architecture(tmp_path):
    spec = (SPEC.replace("`[e2e]`", "[e2e]")  # tag without backticks
            .replace("SC-2 — Exports", "SC-1 — Exports")
            + "\n## Open Questions\n- Which delimiter?\n")
    (tmp_path / "spec.md").write_text(spec.replace("status: draft", "status: draft\nsize: L"))
    problems = coverage.check_spec(tmp_path)
    assert "scenario ids used more than once: SC-1" in problems
    assert any(p.startswith("scenarios without exactly one test-level tag") and "SC-3" in p
               for p in problems)
    assert any("1 open question(s)" in p for p in problems)
    assert "size L/XL needs architecture.md (modules, components, impacts)" in problems
    (tmp_path / "spec.md").write_text(SPEC + "\n## Open Questions\n- None\n")
    assert coverage.check_spec(tmp_path) == []


def test_plan_check_counts_only_acceptance_criteria_and_unit_blocks(tmp_path):
    (tmp_path / "spec.md").write_text(SPEC + "\n### API-1: GET /exports\n")
    no_heading = STAGE_PLAN.replace("### Acceptance Criteria\n- [ ] **SC-3**", "- [ ] **SC-3**")
    (tmp_path / "plan.md").write_text(no_heading + "\n## Spec Coverage\n| API-1 | S1 |\n")  # table only
    problems = coverage.check_plan(tmp_path)
    assert "units without a `### Acceptance Criteria` section: S2" in problems
    assert "spec scenarios in no unit's acceptance criteria: SC-3" in problems  # not from tasks
    assert any(p.startswith("spec items no unit delivers") and "API-1" in p for p in problems)
    waived = STAGE_PLAN.replace("- [ ] **SC-3** `[e2e]` — list", "- [ ] list")
    (tmp_path / "plan.md").write_text(waived + "\n## Spec Coverage\n| SC-3 | not planned: manual demo |\n"
                                      "| API-1 | not planned: exists already |\n")
    assert coverage.check_plan(tmp_path) == []


def test_plan_check_ignores_the_breakdown_table_and_honours_the_not_planned_list(tmp_path):
    (tmp_path / "spec.md").write_text(SPEC + "\n### API-1: GET /exports\n")
    breakdown = ("\n## Breakdown\n\n| # | Type | Title | Depends on | Scenarios | Delivers |\n"
                 "|---|---|---|---|---|---|\n| S2 | Story | list | S1 | SC-3 | API-1 |\n")
    waived = STAGE_PLAN.replace("- [ ] **SC-3** `[e2e]` — list", "- [ ] list")
    (tmp_path / "plan.md").write_text(breakdown + waived)
    problems = coverage.check_plan(tmp_path)
    assert "spec scenarios in no unit's acceptance criteria: SC-3" in problems  # table only
    assert any(p.startswith("spec items no unit delivers") and "Not planned" in p for p in problems)
    (tmp_path / "plan.md").write_text(breakdown + waived + "\n## Not planned\n\n"
                                      "- SC-3 — not planned: manual demo\n"
                                      "- API-1 — not planned: exists already\n")
    assert coverage.check_plan(tmp_path) == []


def test_check_command_reports_the_gaps(tmp_path, capsys):
    folder = tmp_path / "f"
    folder.mkdir()
    (folder / "spec.md").write_text("---\nstatus: explored\n---\n# Old\n")
    assert main(["check", str(folder)]) == 0 and "coverage not checked" in capsys.readouterr().out
    (folder / "spec.md").write_text(SPEC)
    (folder / "plan.md").write_text(STAGE_PLAN)
    assert main(["check", str(folder)]) == 0 and "coverage ok" in capsys.readouterr().out
    (folder / "plan.md").write_text(STAGE_PLAN.replace("**SC-3**", "**SC-1**"))
    assert main(["check", str(folder)]) == 1
    out = capsys.readouterr().out
    assert "- plan: spec scenarios in no unit's acceptance criteria: SC-3" in out


def test_init_warns_when_a_given_plan_misses_spec_scenarios(prd_project, capsys):
    _, folder = prd_project
    (folder / "spec.md").write_text(SPEC)
    (folder / "plan.md").write_text(PLAN)  # criteria with no scenario ids
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    err = capsys.readouterr().err
    assert "warning: coverage: plan: spec scenarios in no unit's acceptance criteria: SC-1, SC-2, SC-3" in err


def test_a_unit_without_tests_naming_its_scenarios_is_sent_back(project):
    _, folder = project
    (folder / "spec.md").write_text(SPEC)
    (folder / "plan.md").write_text(STAGE_PLAN)
    calls: list = []
    agent = _agent(Handoff(status="done", files=["e1.txt"]), calls=calls, touch=["e1.txt"])

    async def forgetful(prompt, options, *, trace_path, timeout_s, schema):
        if schema is not Review and "orchestrator looked for the acceptance scenarios" not in prompt:
            (Path(options.cwd) / "e1.txt").write_text("no ids here")
            return AgentResult(Handoff(status="done", files=["e1.txt"]), cost_usd=0.1,
                               session_id="s", num_turns=1)
        return await agent(prompt, options, trace_path=trace_path, timeout_s=timeout_s, schema=schema)

    node = engine.run_unit(folder, "E1", run=forgetful)
    assert node.status is NodeStatus.DONE
    fix = [c[0] for c in calls if "orchestrator looked for the acceptance scenarios" in c[0]]
    assert len(fix) == 1 and "SC-1" in fix[0]

    async def never(prompt, options, *, trace_path, timeout_s, schema):
        return AgentResult(Handoff(status="done"), cost_usd=0.1, session_id="s", num_turns=1)

    engine.reset_unit(folder, "E1")
    node = engine.run_unit(folder, "E1", run=never)
    assert node.status is NodeStatus.BLOCKED
    assert node.error == "scenarios without a test that names them: SC-1"


def test_approve_readiness_needs_a_prd(prd_project):
    _, folder = prd_project
    (folder / "prd.md").rename(folder / "source.md")
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    with pytest.raises(engine.UnitError, match="no prd.md to vouch for"):
        pipeline.approve(folder, "readiness")
    (folder / "prd.md").write_text("# PRD\n")
    pipeline.approve(folder, "readiness")
    assert state.load(folder).stage("readiness").provided


def test_reset_readiness_forgets_that_the_agent_drafted_the_prd(prd_project):
    _, folder = prd_project
    (folder / "prd.md").rename(folder / "source.md")
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0

    def drafts():
        (folder / "prd.md").write_text("# PRD\n")
        return READY

    assert pipeline.advance(folder, run=_pipeline_agent(_stages(folder, readiness=[drafts]))).code == pipeline.GATE
    assert main(["reset", str(folder), "readiness"]) == 0
    assert not state.load(folder).stage("readiness").drafted
    out = pipeline.advance(folder, run=_pipeline_agent(_stages(folder)))  # prd.md now exists
    assert "gate spec" in out.reason


# --- no-worktree mode (on the current branch, committing; --in-place is the same) ----------------------------------------------------------

def _in_place(project) -> tuple[Path, Path]:
    repo, folder = project
    assert main(["init", "--no-verify", str(folder), "--force", "--no-worktree", "--no-tests"]) == 0
    return repo, folder


def test_in_place_init_keeps_the_feature_branch_and_turns_worktrees_off(project):
    repo, folder = _in_place(project)
    f = state.load(folder)
    assert f.policy.in_place and not f.policy.worktree and f.policy.uses_git
    assert f.feature_branch == FEATURE == worktree.current_branch(repo) and f.base_branch == "main"


def test_in_place_is_an_alias_of_no_worktree_and_needs_a_repository_with_commits(project, tmp_path, capsys):
    _, folder = project
    assert main(["init", "--no-verify", str(folder), "--force", "--in-place", "--no-tests"]) == 0
    assert state.load(folder).policy.in_place
    bare = tmp_path / "bare" / ".specs" / "features" / "x"
    bare.mkdir(parents=True)
    (bare / "plan.md").write_text(PLAN)
    _git(tmp_path / "bare", "init", "-q")  # a repository, but no commit
    assert main(["init", "--no-verify", str(bare), "--no-worktree", "--no-tests"]) == 2
    assert "--git-init" in capsys.readouterr().err


def test_no_commit_runs_in_the_project_and_commits_nothing(project):
    repo, folder = project
    assert main(["init", "--no-verify", str(folder), "--force", "--no-commit", "--no-tests"]) == 0
    p = state.load(folder).policy
    assert not p.worktree and not p.in_place and not p.uses_git


def test_without_git_the_default_runs_with_no_commit_and_git_init_creates_the_repository(tmp_path, capsys):
    folder = tmp_path / "proj" / ".specs" / "features" / "x"
    folder.mkdir(parents=True)
    (folder / "plan.md").write_text(PLAN)
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    p = state.load(folder).policy
    assert not p.worktree and not p.in_place and "--no-commit" in capsys.readouterr().err
    assert not (tmp_path / "proj" / ".git").exists()  # never created behind your back
    assert main(["init", "--no-verify", str(folder), "--force", "--no-tests", "--git-init",
                 "--repo", str(tmp_path / "proj")]) == 0
    assert (tmp_path / "proj" / ".git").exists() and state.load(folder).policy.worktree


def test_in_place_runs_every_unit_in_the_checkout_and_commits_each_on_the_feature_branch(project):
    repo, folder = _in_place(project)
    calls: list = []
    out = pipeline.advance(folder, run=_agent(Handoff(status="done"), calls,
                                              touch=["e1.txt", "s1.txt", "s2.txt"]))
    assert out.code == pipeline.COMPLETE, out.reason
    assert {Path(c[1].cwd) for c in calls} == {repo.resolve()}
    subjects = _git(repo, "log", "--format=%s", FEATURE).splitlines()
    assert [s for s in subjects if s.startswith("feat(")] == [
        "feat(2026-01-01-export): S2 List exports", "feat(2026-01-01-export): S1 Export orders",
        "feat(2026-01-01-export): E1 Create schema"]
    # each unit's commit holds only its own file
    assert _git(repo, "show", "--name-only", "--format=", f"{FEATURE}~1").count(".txt") <= 1
    f = state.load(folder)
    assert f.integration.status is NodeStatus.DONE and f.integration.branch == FEATURE
    assert all(n.branch is None and n.worktree is None for n in f.nodes)
    assert not _git(repo, "branch", "--list", "factory/*")
    assert not (repo / ".claude" / "worktrees").exists()
    assert worktree.current_branch(repo) == FEATURE and not engine.in_place_changes(repo, folder)


def test_in_place_reviewer_sees_only_the_unit_under_review(project):
    repo, folder = _in_place(project)
    seen: list[list[str]] = []
    names = ["e1.txt", "s1.txt", "s2.txt"]

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        cwd = Path(options.cwd)
        if schema is Review:
            seen.append(engine.in_place_changes(cwd, folder))
            return AgentResult(APPROVED, cost_usd=0.0, session_id="r", num_turns=1)
        (cwd / names.pop(0)).write_text("x")
        return AgentResult(Handoff(status="done"), cost_usd=0.0, session_id="s", num_turns=1)

    assert pipeline.advance(folder, run=run).code == pipeline.COMPLETE
    assert seen == [["e1.txt"], ["s1.txt"], ["s2.txt"]]


def test_in_place_unit_does_not_start_on_a_dirty_checkout_and_spends_no_attempt(project):
    repo, folder = _in_place(project)
    (repo / "pyproject.toml").write_text("[project]\nname='dirty'\n")
    with pytest.raises(engine.UnitError, match="uncommitted changes: pyproject.toml"):
        engine.run_unit(folder, "E1", run=_agent(Handoff(status="done")))
    assert state.load(folder).node("E1").attempts == 0
    out = pipeline.advance(folder, run=_agent(Handoff(status="done")))
    assert out.code == pipeline.ATTENTION and "pyproject.toml" in out.reason


def test_in_place_retry_resumes_on_its_leftovers_and_saves_them_first(project):
    repo, folder = _in_place(project)
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="blocked"), touch="e1.txt"))
    assert node.status is NodeStatus.BLOCKED and (repo / "e1.txt").exists()
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), touch="e1.txt"))
    assert node.status is NodeStatus.DONE and node.attempt_refs
    assert "e1.txt" in _git(repo, "show", "--name-only", "--format=", node.attempt_refs[0])
    assert "e1.txt" in _git(repo, "show", "--name-only", "--format=", "HEAD")


def test_in_place_scheduler_retries_the_unit_with_leftovers_first():
    f = Factory(feature="x", policy=Policy(worktree=False, in_place=True), nodes=[
        Node(id="E1", kind="enabler", title="a"),
        Node(id="E2", kind="enabler", title="b", status=NodeStatus.FAILED, attempts=1)])
    candidates = state.runnable(f)
    candidates.sort(key=lambda n: n.status is NodeStatus.PENDING)
    assert [n.id for n in candidates] == ["E2", "E1"]


def test_in_place_final_suite_runs_on_the_checkout_and_failure_names_it(project):
    repo, folder = _in_place(project)
    _with_tests(folder, "true", e2e_command="test -f e2e-ok", max_review_rounds=0)
    agent = _agent(Handoff(status="done"), touch=["e1.txt", "s1.txt", "s2.txt"])
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.ATTENTION and "integration failed" in out.reason
    assert str(repo.resolve()) in out.reason and "test -f e2e-ok" in out.reason
    (repo / "e2e-ok").write_text("x")
    _git(repo, "add", "e2e-ok")
    _git(repo, "commit", "-q", "-m", "fix e2e")
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.COMPLETE, out.reason
    assert [t.command for t in state.load(folder).integration.tests] == ["true", "test -f e2e-ok"]
    assert "implementation-status.md" in _git(repo, "show", "--name-only", "--format=", "HEAD")


def test_in_place_clean_has_nothing_to_remove(project):
    repo, folder = _in_place(project)
    assert pipeline.advance(folder, run=_agent(Handoff(status="done"),
                                               touch=["e1.txt", "s1.txt", "s2.txt"])).code == 0
    assert pipeline.clean(folder, apply=True, force=True) == []
    assert worktree.branch_exists(repo, FEATURE)


def test_in_place_publishes_the_feature_branch(project):
    repo, folder = _in_place(project)
    remote = repo.parent / "remote.git"
    _git(repo.parent, "init", "-q", "--bare", str(remote))
    _git(repo, "remote", "add", "origin", str(remote))
    _git(repo, "push", "-q", "origin", "main")
    with state.transaction(folder) as f:
        f.policy.gates = []
    opened: list = []

    def gh(path, base, branch, title, body):
        opened.append((Path(path), base, branch))
        return "https://example.com/pr/1"

    out = pipeline.advance(folder, run=_agent(Handoff(status="done"),
                                              touch=["e1.txt", "s1.txt", "s2.txt"]), gh=gh)
    assert out.code == pipeline.COMPLETE and "pr/1" in out.reason
    assert opened == [(repo.resolve(), "main", FEATURE)]
    assert _git(remote, "rev-parse", FEATURE) == _git(repo, "rev-parse", FEATURE)


def test_import_plan_with_depends_on_only(tmp_path):
    """Current format: every unit declares only **Depends on:**; criteria are bare scenario ids."""
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n")
    folder = tmp_path / "feat"
    folder.mkdir()
    (folder / "plan.md").write_text(
        "## Enabler 1: Schema\n**Depends on:** none\n### Acceptance Criteria\n"
        "- [ ] **E1-AC1 — migration applies** `[integration]`\n\n"
        "## Enabler 2: Seed\n**Depends on:** Enabler 1\n### Acceptance Criteria\n- [ ] **SC-2**\n\n"
        "## Story 1: Export\n**Depends on:** Enabler 2\n### Acceptance Criteria\n- [ ] **SC-1**\n")
    f = plan.import_plan(folder, tmp_path)
    assert {n.id: n.depends_on for n in f.nodes} == {"E1": [], "E2": ["E1"], "S1": ["E2"]}
    block = plan.unit_blocks((folder / "plan.md").read_text())["S1"]
    assert coverage.unit_scenario_ids(block) == ["SC-1"]


def test_acceptance_rule_comes_from_quality_md(monkeypatch):
    """The scenario->test rule has one source: workflow-implement/references/quality.md."""
    quality = (stacks.plugins_root() / "workflow/skills/workflow-implement/references/quality.md").read_text()
    rule = prompts.acceptance_tests()
    assert rule.startswith("## Acceptance scenarios")
    assert "Given = arrange" in rule and "Given = arrange" in quality
    assert "single source" not in rule  # the intro paragraph is not part of the rule
    monkeypatch.setattr(stacks, "plugins_root", lambda: None)
    assert "quality.md" in prompts.acceptance_tests()  # fallback: a pointer to the file


# --- verify: the integrated feature against the PRD and the spec -------------

def _verifying_agent(calls: list, result: VerifyResult | None = None, error: BaseException | None = None):
    """Units are done and approved; the verifier answers `result` (or raises `error`)."""
    base = _agent(Handoff(status="done"), touch=["e1.txt", "s1.txt", "s2.txt"])

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        if schema is VerifyResult:
            calls.append((prompt, options, "verifier"))
            if error:
                raise error
            return AgentResult(result or VerifyResult(verdict="approved", summary="ok"),
                               cost_usd=0.3, session_id="v", num_turns=1)
        return await base(prompt, options, trace_path=trace_path, timeout_s=timeout_s, schema=schema)
    return run


def _enable_verify(folder: Path, **policy) -> None:
    with state.transaction(folder) as f:
        f.policy.verify = True
        for k, v in policy.items():
            setattr(f.policy, k, v)


def test_verify_runs_after_the_integration_and_waits_for_the_decision(project):
    repo, folder = project
    _enable_verify(folder)
    calls: list = []
    result = VerifyResult(
        verdict="changes_requested", assessment="requires_changes", summary="VC-2 not proven",
        findings=[Finding(severity="high", file="a.py", line=3, description="VC-2 has no scenario")],
        pending_for_person=["SC-9 [manual]"])
    agent = _verifying_agent(calls, result)
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.GATE and "gate verify" in out.reason
    assert "1 high" in out.reason and "1 pending for a person" in out.reason
    f = state.load(folder)
    assert f.verification.status is NodeStatus.DONE and f.verification.result.findings
    assert re.search(r"(?m)^status: verifying$", (folder / "plan.md").read_text())
    report = Path(f.verification.report).read_text()
    assert "Requires changes" in report and "VC-2 has no scenario" in report and "SC-9" in report
    # the verifier read-only, in a clean session, on the integration worktree, from the feature branch
    prompt, options, _ = calls[0]
    assert "workflow:workflow-verify" in prompt and "mode `feature`" in prompt
    assert f"git diff {f.feature_branch}...{worktree.head(Path(f.integration.worktree))}" in prompt
    assert Path(options.cwd) == Path(f.integration.worktree)
    assert "context: clean" in prompt and options.access == "read_only_subagents"  # may fan out
    assert options.model == "claude-sonnet-5-5"
    assert "Verification:" in state.render_status(f) and "[high] a.py:3" in state.render_status(f)
    # nothing runs again until the user decides
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE and len(calls) == 1
    pipeline.approve(folder, "verify")
    assert pipeline.advance(folder, run=agent).code == pipeline.COMPLETE and len(calls) == 1


def test_verify_without_the_gate_still_records_and_completes(project):
    repo, folder = project
    _enable_verify(folder, autonomy="full")
    calls: list = []
    assert pipeline.advance(folder, run=_verifying_agent(calls)).code == pipeline.COMPLETE
    f = state.load(folder)
    assert len(calls) == 1 and f.verification.status is NodeStatus.DONE
    assert re.search(r"(?m)^status: verifying$", (folder / "plan.md").read_text())


def test_verify_is_repeated_when_the_integration_changes(project):
    repo, folder = project
    _enable_verify(folder, autonomy="full")
    calls: list = []
    agent = _verifying_agent(calls)
    pipeline.advance(folder, run=agent)
    path = Path(state.load(folder).integration.worktree)
    (path / "fix.txt").write_text("x")
    _git(path, "add", "fix.txt")
    _git(path, "commit", "-q", "-m", "fix after the verification")
    pipeline.advance(folder, run=agent)
    assert len(calls) == 2


def test_verify_can_be_turned_off(project):
    repo, folder = project
    calls: list = []
    pipeline.advance(folder, run=_verifying_agent(calls))
    assert not calls and state.load(folder).verification.status is NodeStatus.PENDING


def test_verify_failure_is_retried_and_reset(project):
    repo, folder = project
    _enable_verify(folder, autonomy="full", max_attempts=1)
    calls: list = []
    agent = _verifying_agent(calls, error=AgentError("boom"))
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.ATTENTION and "boom" in out.reason
    assert state.load(folder).verification.status is NodeStatus.FAILED
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.ATTENTION and "no attempts left" in out.reason and len(calls) == 1
    pipeline.reset_verification(folder)
    assert state.load(folder).verification.status is NodeStatus.PENDING
    assert pipeline.advance(folder, run=_verifying_agent(calls)).code == pipeline.COMPLETE


def test_verify_stops_on_the_usage_limit_without_counting_the_attempt(project):
    repo, folder = project
    _enable_verify(folder, autonomy="full")
    limit = AgentError("limit", rate_limited=True, resets_at=None)
    out = pipeline.advance(folder, run=_verifying_agent([], error=limit))
    assert out.code == pipeline.RATE_LIMIT
    v = state.load(folder).verification
    assert v.status is NodeStatus.PENDING and v.attempts == 0


# --- fix: final adjustments at the verify gate ---------------------------------

_FINDINGS = VerifyResult(
    verdict="approved", assessment="approved_with_minor_fixes", summary="two points",
    findings=[Finding(severity="high", file="a.py", line=3, description="VC-2 has no scenario"),
              Finding(severity="low", file="b.py", description="typo in the message")])


def _fixing_agent(calls: list, result: VerifyResult = _FINDINGS, handoff: Handoff | None = None):
    """The verifier answers `result`; the implementer writes `fix.txt` and hands off."""
    base = _verifying_agent([], result)

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        if schema is Handoff and "asked for final adjustments" in prompt:
            calls.append((prompt, options))
            (Path(options.cwd) / "fix.txt").write_text("fixed")
            return AgentResult(handoff or Handoff(status="done", files=["fix.txt"]), cost_usd=0.4,
                               session_id="fix", num_turns=1)
        return await base(prompt, options, trace_path=trace_path, timeout_s=timeout_s, schema=schema)
    return run


def test_fix_at_the_verify_gate_commits_on_the_integration_branch_and_verifies_again(project):
    repo, folder = project
    _enable_verify(folder)
    calls: list = []
    agent = _fixing_agent(calls)
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE
    f = state.load(folder)
    wt = Path(f.integration.worktree)
    before = worktree.head(wt)
    pipeline.fix_verification(folder, "also rename the helper", run=agent)
    prompt, options = calls[0]
    assert "F1" in prompt and "VC-2 has no scenario" in prompt and "also rename the helper" in prompt
    assert "F2" not in prompt  # only the blocking findings by default
    assert Path(options.cwd) == wt and options.role == "implementer"
    f = state.load(folder)
    assert worktree.head(wt) != before and (wt / "fix.txt").read_text() == "fixed"
    v = f.verification
    assert v.status is NodeStatus.PENDING and v.result is None and v.fix_rounds == 1 and v.cost_usd > 0.3
    assert "verify" not in f.approvals
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE  # verified again, at the new head
    assert state.load(folder).verification.head == worktree.head(wt)


def test_fix_ignores_untracked_caches_that_the_suite_left_in_the_worktree(project):
    repo, folder = project
    _enable_verify(folder)
    agent = _fixing_agent([])
    pipeline.advance(folder, run=agent)
    wt = Path(state.load(folder).integration.worktree)
    (wt / "__pycache__").mkdir()
    (wt / "__pycache__" / "x.pyc").write_text("cache")
    pipeline.fix_verification(folder, "polish", run=agent)
    assert "__pycache__" not in _git(wt, "show", "--name-only", "--format=", "HEAD")
    assert (wt / "__pycache__" / "x.pyc").exists()


def test_fix_picks_findings_by_id_and_rejects_unknown_ones(project):
    repo, folder = project
    _enable_verify(folder)
    calls: list = []
    agent = _fixing_agent(calls)
    pipeline.advance(folder, run=agent)
    with pytest.raises(engine.UnitError, match="no finding F9"):
        pipeline.fix_verification(folder, "", ["F9"], run=agent)
    pipeline.fix_verification(folder, "", ["f2"], run=agent)
    assert "typo in the message" in calls[0][0] and "VC-2" not in calls[0][0]


def test_fix_has_a_round_limit_and_refuses_when_there_is_nothing_to_do(project):
    repo, folder = project
    _enable_verify(folder, max_verify_fix_rounds=1)
    agent = _fixing_agent([])
    pipeline.advance(folder, run=agent)
    pipeline.fix_verification(folder, "one", run=agent)
    pipeline.advance(folder, run=agent)
    with pytest.raises(engine.UnitError, match="1 fix round"):
        pipeline.fix_verification(folder, "two", run=agent)
    f = state.load(folder)
    assert pipeline.fix_problem(f, folder)
    _enable_verify(folder, max_verify_fix_rounds=3)
    clean = VerifyResult(verdict="approved", summary="ok")
    pipeline.reset_verification(folder)
    pipeline.advance(folder, run=_fixing_agent([], clean))
    with pytest.raises(engine.UnitError, match="nothing to fix"):
        pipeline.fix_verification(folder, "  ", run=_fixing_agent([], clean))


def test_fix_is_refused_once_concluded_or_published_and_a_blocked_agent_leaves_the_state(project):
    repo, folder = project
    _enable_verify(folder)
    agent = _fixing_agent([])
    pipeline.advance(folder, run=agent)
    blocked = _fixing_agent([], handoff=Handoff(status="blocked", notes="needs a decision"))
    with pytest.raises(engine.UnitError, match="needs a decision"):
        pipeline.fix_verification(folder, "x", run=blocked)
    v = state.load(folder).verification
    assert v.status is NodeStatus.DONE and v.result is not None and v.fix_rounds == 0
    pipeline.approve(folder, "verify")
    assert "already concluded" in pipeline.fix_problem(state.load(folder), folder)


def test_approving_verify_needs_a_finished_verification(project):
    repo, folder = project
    with pytest.raises(engine.UnitError, match="verification has not finished"):
        pipeline.approve(folder, "verify")


def test_verify_prompt_passes_the_prd_the_conventions_and_the_code_review_skill(tmp_path):
    (tmp_path / "plan.md").write_text(SCENARIO_PLAN)
    (tmp_path / "prd.md").write_text("# PRD\n")
    f = plan.import_plan(tmp_path, tmp_path)
    f.nodes[0].handoff = Handoff(status="done", scenario_tests=["SC-1: tests/test_x.py::test_sc1"])
    text = prompts.verify_prompt(tmp_path, f, "main", "abc123", "it passed")
    assert f"PRD: {tmp_path / 'prd.md'}" in text
    assert "conventions.md" in text and "Code review skill:" in text
    assert "mode `feature`" in text and "git diff main...abc123" in text
    assert "- S1: SC-1: tests/test_x.py::test_sc1" in text


def test_review_criteria_points_to_the_criteria_file_when_it_exists():
    expert = prompts.review_criteria("programming-skills:code-review-expert")
    assert "code-review-expert/references/criteria.md" in expert
    assert "java-code-review/references/criteria.md" in prompts.review_criteria("java:java-code-review")
    assert "python-code-review/references/criteria.md" in prompts.review_criteria("python:python-code-review")
    assert prompts.review_criteria("nope:missing-skill") == "`nope:missing-skill`"


def test_verify_prompt_lists_one_review_skill_per_stack_in_fullstack(tmp_path):
    (tmp_path / "plan.md").write_text(SCENARIO_PLAN)
    f = plan.import_plan(tmp_path, tmp_path)
    back = f.nodes[0]
    back.stack, back.handoff = "java", Handoff(status="done", files=["src/A.java"])
    front = back.model_copy(update={"id": "S9", "stack": "react",
                                    "handoff": Handoff(status="done", files=["src/a.tsx"])})
    f.nodes.append(front)
    text = prompts.verify_prompt(tmp_path, f, "main", "abc", "it passed")
    assert "- java → `" in text and "java-code-review/references/criteria.md" in text
    assert "→ src/A.java" in text
    assert "- react → " in text and "code-review-expert" in text and "→ src/a.tsx" in text


def test_dynamic_pool_starts_unblocked_unit_before_slow_peer_finishes(project):
    _, folder = project
    (folder / "plan.md").write_text(
        "## Enabler 1: Base\n\n## Enabler 2: Fast\n\nDepends on: E1\n\n"
        "## Story 1: Slow\n\nDepends on: E1\n\n## Story 2: After Fast\n\nDepends on: E2\n"
    )
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force", "--parallel", "2"]) == 0
    s2_started = threading.Event()

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        if schema is Review:
            return AgentResult(APPROVED, cost_usd=0.1, session_id="r", num_turns=1)
        cwd = Path(options.cwd)
        if "-s2-" in cwd.name:
            s2_started.set()
        elif "-s1-" in cwd.name:
            # S1 only finishes after S2 (which depends on E2) has started in parallel.
            assert s2_started.wait(timeout=10)
        (cwd / f"{cwd.name}.txt").write_text("x")
        return AgentResult(Handoff(status="done"), cost_usd=0.5, session_id="i", num_turns=1)

    out = pipeline.advance(folder, run=run)
    assert out.code == pipeline.COMPLETE
    assert s2_started.is_set()
    assert [n.status for n in state.load(folder).nodes] == [NodeStatus.DONE] * 4


def test_integrate_done_resets_failed_status_when_suite_passes(project):
    repo, folder = project
    with state.transaction(folder) as f:
        f.policy.test_commands = {"*": 'case "$PWD" in *-integration) exit 1;; esac'}
    out = pipeline.advance(folder, run=_agent(Handoff(status="done"), touch=["e1.txt"]))
    assert out.code == pipeline.ATTENTION
    assert state.load(folder).integration.status is NodeStatus.FAILED

    with state.transaction(folder) as f:
        f.policy.test_commands = {"*": "true"}
    assert pipeline.integrate_done(folder, repo) is None
    integ = state.load(folder).integration
    assert integ.status is NodeStatus.PENDING
    assert integ.error is None


def test_unit_phase_tracks_implementing_testing_verifying_and_clears(project, monkeypatch):
    from workflow_factory import board

    repo, folder = project
    with state.transaction(folder) as f:
        f.policy.test_commands = {"*": "true"}

    seen: list[tuple[str | None, str | None]] = []
    real_run_tests = tester.run_tests

    def record_phase():
        n = state.load(folder).node("E1")
        lane = board.feature_lane(folder, state.load(folder), str(repo))
        card = next(c for c in lane["cards"] if c["id"] == "E1")
        seen.append((n.phase, card["phase"]))

    def tracked_tests(*args, **kwargs):
        record_phase()
        return real_run_tests(*args, **kwargs)

    monkeypatch.setattr(tester, "run_tests", tracked_tests)

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        record_phase()
        if schema is Review:
            return AgentResult(APPROVED, cost_usd=0.1, session_id="r", num_turns=1)
        return AgentResult(Handoff(status="done"), cost_usd=0.5, session_id="i", num_turns=1)

    node = engine.run_unit(folder, "E1", repo=repo, run=run)
    assert seen == [
        ("implementing", "implementing"),
        ("testing", "testing"),
        ("verifying", "verifying"),
    ]
    assert node.status is NodeStatus.DONE
    assert node.phase is None
    lane = board.feature_lane(folder, state.load(folder), str(repo))
    card = next(c for c in lane["cards"] if c["id"] == "E1")
    assert card["phase"] is None


# --- phase A: agent adapters --------------------------------------------------

from workflow_factory import agents as agents_pkg  # noqa: E402
from workflow_factory.agents import trace as agent_trace  # noqa: E402
from workflow_factory.agents.base import AgentRequest as Req  # noqa: E402
from workflow_factory.agents.claude import ClaudeAdapter, options_for  # noqa: E402


def test_requests_carry_the_role_intent_and_the_configured_agent(tmp_path):
    policy = Policy(agents={"reviewer": "claude"})
    req = Req(role="reviewer", cwd=tmp_path, policy=policy, schema=Review)
    assert (req.access, req.agent, req.model) == ("read_only", "claude", "claude-sonnet-5-5")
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
                               model="claude-sonnet-5-5")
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


def test_a_stage_agent_commit_is_undone(prd_project):
    repo, folder = prd_project
    assert main(["init", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    before = _git(repo, "rev-parse", "HEAD")

    def committing_spec():
        (folder / "spec.md").write_text(SPEC)
        _git(repo, "add", "-A", str(folder / "spec.md"))
        _git(repo, "commit", "-q", "-m", "agent wrote the spec")
        return Handoff(status="done")

    st = pipeline.run_stage(folder, "readiness", run=_pipeline_agent(_stages(folder)))
    assert st.status is NodeStatus.DONE
    st = pipeline.run_stage(folder, "spec", run=_pipeline_agent(_stages(folder, spec=[committing_spec])))
    assert st.status is NodeStatus.DONE
    assert any("the agent made 1 commit(s)" in w for w in st.warnings)
    subjects = _git(repo, "log", "--format=%s", f"{before}..HEAD").splitlines()
    assert "agent wrote the spec" not in subjects and "docs(2026-01-01-export): spec" in subjects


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
    stage = prompts.stage_prompt("spec", folder, None)
    assert "workflow:workflow-specify" in stage and "workflow-specify/SKILL.md" in stage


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
    assert sum(slept) == 600 + cli_mod.RESET_MARGIN_S and max(slept) <= cli_mod.SLEEP_SLICE_S
    assert "waiting until" in capsys.readouterr().out


def test_wait_on_limit_steps_when_the_reset_is_unknown_and_respects_max_wait(project, monkeypatch, capsys):
    repo, folder = project
    import workflow_factory.cli as cli_mod
    monkeypatch.setattr(pipeline, "advance", lambda f, **kw: _limited())
    slept: list = []
    monkeypatch.setattr(cli_mod.time, "sleep", slept.append)
    assert main(["run", str(folder), "--wait-on-limit", "--max-wait", "0.5"]) == pipeline.RATE_LIMIT
    assert sum(slept) == cli_mod.UNKNOWN_RESET_WAIT_S * 2  # 2 × 15 min fit in half an hour
    assert "more than --max-wait 0.5h" in capsys.readouterr().out


def test_wait_on_limit_ends_early_when_the_wall_clock_passed_the_deadline_during_a_suspend(monkeypatch):
    import workflow_factory.cli as cli_mod
    clock = [10_000.0]
    monkeypatch.setattr(cli_mod.time, "time", lambda: clock[0])
    slept: list = []

    def fake_sleep(s):  # the machine was suspended: the wall clock jumped an hour during this slice
        slept.append(s)
        clock[0] += 3600

    monkeypatch.setattr(cli_mod.time, "sleep", fake_sleep)
    cli_mod._sleep_through(900)
    assert slept == [cli_mod.SLEEP_SLICE_S]


def test_without_wait_on_limit_the_run_stops(project, monkeypatch):
    repo, folder = project
    import workflow_factory.cli as cli_mod
    monkeypatch.setattr(pipeline, "advance", lambda f, **kw: _limited(resets_at=1))
    monkeypatch.setattr(cli_mod.time, "sleep", lambda s: pytest.fail("must not wait"))
    assert main(["run", str(folder)]) == pipeline.RATE_LIMIT


def test_init_records_the_agent_and_warns_when_its_cli_is_missing(prd_project, monkeypatch, capsys):
    repo, folder = prd_project
    import workflow_factory.agents.claude as claude_mod
    monkeypatch.setattr(claude_mod.shutil, "which", lambda name: None)
    assert main(["init", str(folder), "--no-tests", "--agent", "claude"]) == 0
    captured = capsys.readouterr()
    assert "`claude` (Claude Code) is not installed" in captured.err
    assert state.load(folder).policy.agent == "claude" and "Agent: claude" in captured.out


def test_project_validation_group_runs_after_the_tests_and_sends_the_unit_back(project):
    _, folder = project
    _with_tests(folder, "true")
    f = state.load(folder)
    f.policy.validations = {".": ["test -f lint-ok.txt"]}  # the project's group: here, one check
    state.save(folder, f)
    calls: list = []
    node = engine.run_unit(folder, "E1", run=_agent(Handoff(status="done"), calls,
                                                    touch=[None, "lint-ok.txt"]))
    assert [c[2] for c in calls] == ["implementer", "implementer", "reviewer"]
    assert "test -f lint-ok.txt" in calls[1][0]  # the fix prompt names the failing check
    assert [(t.command, t.passed) for t in node.tests] == [
        ("true", True), ("test -f lint-ok.txt", False), ("true", True), ("test -f lint-ok.txt", True)]
    assert node.status is NodeStatus.DONE


def test_init_records_the_projects_and_reuses_what_the_analysis_declares(project, tmp_path, capsys):
    repo, folder = project
    (repo / "apps" / "api").mkdir(parents=True)
    (repo / "apps" / "api" / "go.mod").write_text("module x\n")
    (folder / "codebase-analysis.md").write_text(
        "# Analysis\n\n## Projects\n| Folder | Stack | Test command | Touched |\n|---|---|---|---|\n"
        "| apps/api | go | `cd apps/api && go test -race ./...` | yes |\n"
        "| tools/legacy | ruby | - | no |\n\n## Other\n")
    assert main(["init", "--no-verify", str(folder), "--force"]) == 0
    f = state.load(folder)
    got = {(p.path, p.stack): p.test for p in f.projects}
    assert got[("apps/api", "go")] == "cd apps/api && go test -race ./..."  # the declared command wins
    assert ("tools/legacy", "ruby") in got  # declared, though the repository has no Gemfile there
    assert f.policy.test_commands["apps/api"] == "cd apps/api && go test -race ./..."


def test_a_configured_project_group_sets_the_test_and_the_validations_at_init(project):
    from workflow_factory import resolution
    repo, folder = project
    (repo / "apps" / "api").mkdir(parents=True)
    (repo / "apps" / "api" / "go.mod").write_text("module x\n")
    cfg = resolution.add_project_groups(repo, resolution.default_config())
    assert cfg["projects"]["apps/api"]["validate"] == ["cd apps/api && go vet ./..."]
    cfg["projects"]["apps/api"]["test_command"] = "cd apps/api && go test -short ./..."
    resolution.write_config(repo, cfg)
    assert main(["init", "--no-verify", str(folder), "--force"]) == 0
    f = state.load(folder)
    assert f.policy.test_commands["apps/api"] == "cd apps/api && go test -short ./..."
    assert f.policy.validations["apps/api"] == ["cd apps/api && go vet ./..."]
    assert main(["init", "--no-verify", str(folder), "--force", "--no-tests"]) == 0
    assert state.load(folder).policy.validations == {}


def test_init_wfactory_dir_moves_the_worktrees_and_the_config(project, monkeypatch):
    from workflow_factory import resolution
    repo, folder = project
    cfg = resolution.default_config()
    cfg["projects"] = {".": {"stack": "python", "validate": ["true"]}}
    resolution.write_config(repo, cfg, "tools/wf")
    assert main(["init", "--no-verify", str(folder), "--force", "--wfactory-dir", "tools/wf"]) == 0
    p = state.load(folder).policy
    assert (p.wfactory_dir, p.worktrees_dir) == ("tools/wf", "tools/wf/worktrees")
    assert p.validations == {".": ["true"]}  # read from the custom folder
    exclude = (repo / ".git" / "info" / "exclude").read_text()
    assert "/tools/wf/worktrees/factory-*/" in exclude
    monkeypatch.setenv("WFACTORY_DIR", ".fx")  # the environment is the default when the flag is absent
    assert main(["init", "--no-verify", str(folder), "--force"]) == 0
    assert (state.load(folder).policy.wfactory_dir, state.load(folder).policy.worktrees_dir) == (".fx", ".fx/worktrees")
    assert main(["init", "--no-verify", str(folder), "--force", "--wfactory-dir", "../out"]) == 2  # outside the project


def test_init_adds_the_generated_folders_to_the_gitignore_and_commits_it_with_the_docs(project):
    repo, folder = project  # the fixture already ran `init`
    text = (repo / ".gitignore").read_text()
    assert "# >>> wfactory (generated: not versioned)" in text and "# <<< wfactory (generated: not versioned)" in text
    for pattern in ("/.wfactory/", "/.specs/features/*/factory.json",
                    "/.specs/features/*/artifacts/", "/.specs/features/*/implementation-status.md"):
        assert pattern in text.splitlines()
    assert "/.wfactory/worktrees/" not in text  # the whole folder is ignored: no need for its parts
    # committed with the documents, so the checkout is clean and the units can start
    assert _git(repo, "status", "--porcelain", "--untracked-files=no") == ""
    assert ".gitignore" in _git(repo, "log", "--name-only", "--format=", "-5")
    before = (repo / ".gitignore").read_text()
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force"]) == 0  # idempotent
    assert (repo / ".gitignore").read_text() == before and before.count("# >>> wfactory") == 1


def test_gitignore_block_follows_the_folders_and_keeps_the_users_rules(project):
    repo, folder = project
    (repo / ".gitignore").write_text("node_modules/\n*.log\n")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-q", "-m", "ignore")
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force", "--wfactory-dir", "tools/wf"]) == 0
    lines = (repo / ".gitignore").read_text().splitlines()
    assert lines[:2] == ["node_modules/", "*.log"]  # the user's rules are untouched
    assert "/tools/wf/" in lines and "/.wfactory/" not in lines  # the block follows the configured folder
    assert "/tools/wf/worktrees/" not in lines  # it is inside the folder already


def test_no_gitignore_and_a_dirty_gitignore_leave_the_file_alone(project, capsys):
    repo, folder = project
    _git(repo, "rm", "-q", "--cached", ".gitignore")
    (repo / ".gitignore").unlink()
    _git(repo, "commit", "-q", "-m", "drop")
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force", "--no-gitignore"]) == 0
    assert not (repo / ".gitignore").exists()
    (repo / ".gitignore").write_text("mine\n")
    _git(repo, "add", ".gitignore")  # staged, not committed: the user's work in progress
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--force"]) == 0
    assert (repo / ".gitignore").read_text() == "mine\n"
    assert "uncommitted changes; the factory's block was not added" in capsys.readouterr().err
    assert _git(repo, "diff", "--cached", "--name-only") == ".gitignore"  # the user's WIP is still staged, not committed


def test_gitignore_lists_worktrees_that_live_outside_the_factory_folder(tmp_path):
    repo = tmp_path / "r"
    folder = repo / ".specs" / "features" / "f"
    folder.mkdir(parents=True)
    far = pipeline.gitignore_patterns(folder, repo, Policy(wfactory_dir=".wf", worktrees_dir="/fast/disk/wt"))
    assert far[0] == "/.wf/" and "/fast/disk/wt/" not in far  # absolute: nothing to ignore in the repository
    old = pipeline.gitignore_patterns(folder, repo, Policy(worktrees_dir=".claude/worktrees"))  # factories created before
    assert old[:2] == ["/.wfactory/", "/.claude/worktrees/"]



def test_fix_in_place_commits_on_the_feature_branch_and_leaves_the_documents_alone(project):
    repo, folder = _in_place(project)
    _enable_verify(folder)
    calls: list = []
    agent = _fixing_agent(calls)
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE
    f = state.load(folder)
    assert Path(f.integration.worktree).resolve() == repo.resolve()
    before = worktree.head(repo)
    pipeline.fix_verification(folder, "polish", run=agent)
    assert Path(calls[0][1].cwd).resolve() == repo.resolve()
    assert worktree.head(repo) != before and worktree.current_branch(repo) == FEATURE
    assert _git(repo, "show", "--name-only", "--format=%s", "HEAD").splitlines() == [
        "fix(2026-01-01-export): verification adjustments (F1)", "", "fix.txt"]
    assert not engine.in_place_changes(repo, folder)
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE  # verified again
    assert state.load(folder).verification.fix_rounds == 1


def test_fix_in_place_refuses_on_another_branch_or_a_dirty_checkout(project):
    repo, folder = _in_place(project)
    _enable_verify(folder)
    agent = _fixing_agent([])
    pipeline.advance(folder, run=agent)
    (repo / "pyproject.toml").write_text("[project]\nname='dirty'\n")
    with pytest.raises(engine.UnitError, match="uncommitted changes.*pyproject.toml"):
        pipeline.fix_verification(folder, "x", run=agent)
    _git(repo, "checkout", "-q", "pyproject.toml")
    _git(repo, "switch", "-q", "-c", "elsewhere")
    with pytest.raises(engine.UnitError, match=f"not on `{FEATURE}`"):
        pipeline.fix_verification(folder, "x", run=agent)
    assert state.load(folder).verification.fix_rounds == 0


# --- no-commit: verify and fix over the files, with or without git ----------------------

def _no_commit_agent(calls: list, touch_files: bool = True):
    """Units write a file each and declare it; the verifier reports a high finding; a fix writes fix.txt."""
    names = ["e1.txt", "s1.txt", "s2.txt"]

    async def run(prompt, options, *, trace_path, timeout_s, schema):
        cwd = Path(options.cwd)
        if schema is VerifyResult:
            calls.append(("verify", prompt))
            return AgentResult(_FINDINGS, cost_usd=0.1, session_id="v", num_turns=1)
        if schema is Review:
            return AgentResult(APPROVED, cost_usd=0.0, session_id="r", num_turns=1)
        if "asked for final adjustments" in prompt:
            calls.append(("fix", prompt))
            (cwd / "fix.txt").write_text("fixed")
            return AgentResult(Handoff(status="done", files=["fix.txt"]), cost_usd=0.2, session_id="f", num_turns=1)
        name = names.pop(0)
        (cwd / name).write_text("x")
        return AgentResult(Handoff(status="done", files=[name]), cost_usd=0.0, session_id="s", num_turns=1)
    return run


def test_no_commit_with_git_verifies_the_working_tree_against_the_base_and_fixes_without_committing(project):
    repo, folder = project
    assert main(["init", "--no-verify", str(folder), "--force", "--no-commit", "--no-tests"]) == 0
    _enable_verify(folder, autonomy="gated")
    calls: list = []
    agent = _no_commit_agent(calls)
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.GATE and "gate verify" in out.reason, out.reason
    prompt = calls[0][1]
    assert "commits nothing" in prompt and f"git diff {FEATURE}" in prompt  # the branch it sits on: HEAD
    assert "e1.txt" in prompt and "s2.txt" in prompt and ".specs" not in prompt.split("Files changed:")[1].split("\n- ")[0]
    head = _git(repo, "rev-parse", "HEAD")
    first = state.load(folder).verification.head
    pipeline.fix_verification(folder, "polish", run=agent)
    assert _git(repo, "rev-parse", "HEAD") == head and (repo / "fix.txt").read_text() == "fixed"
    assert state.load(folder).verification.status is NodeStatus.PENDING
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE
    v = state.load(folder).verification
    assert v.head != first and "fix.txt" in calls[-1][1] and v.fix_rounds == 1


def test_no_commit_without_git_verifies_the_files_the_units_declared(tmp_path):
    proj = tmp_path / "proj"
    folder = proj / ".specs" / "features" / "2026-01-01-export"
    folder.mkdir(parents=True)
    (folder / "plan.md").write_text(PLAN)
    (proj / "pyproject.toml").write_text("[project]\nname='x'\n")
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    assert engine.repo_root(folder) == proj  # found from the `.specs/features/` layout, not from git
    _enable_verify(folder, autonomy="gated")
    calls: list = []
    agent = _no_commit_agent(calls)
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.GATE, out.reason
    prompt = calls[0][1]
    assert "there is no git" in prompt and "e1.txt" in prompt and "git diff" not in prompt.split("## How")[0]
    pipeline.fix_verification(folder, "", run=agent)
    assert (proj / "fix.txt").exists()
