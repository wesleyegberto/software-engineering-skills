"""The standalone scripts of workflow-implement (`plan_units.py`, `extract_unit.py`, `detect_stack.py`).

They run with plain `python3`, without the factory: each call goes through a subprocess that also checks
that neither `workflow_factory` nor `pydantic` was imported.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from workflow_factory import plan, stacks

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "workflow-implement" / "scripts"

_RUNNER = """
import runpy, sys
sys.argv = sys.argv[1:]
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit as exc:
    code = exc.code or 0
else:
    code = 0
bad = [m for m in sys.modules if m.split(".")[0] in ("workflow_factory", "pydantic")]
assert not bad, f"the script imported {bad}"
sys.exit(code)
"""


def run(script: str, *args: object) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", _RUNNER, str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True)


def ok(script: str, *args: object) -> dict | list:
    done = run(script, *args)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


PLAN = """# Plan: Export

## Technical Enablers

## Enabler 1: Create schema
**Blocks:** Story 1

### Tasks
1. [ ] add table

### Acceptance Criteria
- [ ] migration applies

## Enabler 2: Add queue

### Acceptance Criteria
- [ ] queue exists

## User Stories

## Story 1: Export orders
**Depends on:** Enabler 1, Enabler 2

### Tasks
1. [ ] **[Backend]** write the exporter

### Acceptance Criteria
- [ ] SC-1

## Story 2: List exports
**Depends on:** Enabler 1

### Acceptance Criteria
- [ ] SC-2

## Story 3: Download
**Depends on:** Story 1, Story 2

### Acceptance Criteria
- [ ] SC-9
"""

SPEC = """# Spec

### UC-1: Export
- **SC-1 — exports a csv** `[integration]`
  - Given an order
  - When the user exports
  - Then a csv is generated
- **SC-2 — lists exports** `[unit]`
  - Given an export
  - When listing
  - Then it is shown
"""


@pytest.fixture
def feature(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    folder = repo / ".specs" / "features" / "2026-01-01-export"
    folder.mkdir(parents=True)
    (folder / "plan.md").write_text(PLAN)
    (repo / "pyproject.toml").write_text("[project]\nname='x'\n")
    return folder


def test_units_order_enablers_and_tier_stories(feature):
    out = ok("plan_units.py", feature)
    assert out["enabler_order"] == ["E1", "E2"]
    assert out["story_tiers"] == [["S1", "S2"], ["S3"]]


def test_units_skip_done_ones_on_resume(feature):
    out = ok("plan_units.py", feature, "--done", "E1,E2,S1")
    assert out["enabler_order"] == [] and out["story_tiers"] == [["S2"], ["S3"]]
    e1 = next(u for u in out["units"] if u["id"] == "E1")
    assert e1["done"] and e1["stack"] == "python" and e1["agent"] == "python:python-developer"
    assert e1["slug"] == "e1-create-schema"


def test_units_reject_a_cycle(feature):
    (feature / "plan.md").write_text((feature / "plan.md").read_text().replace(
        "## Enabler 2: Add queue\n", "## Enabler 2: Add queue\n**Depends on:** Story 3\n"))
    done = run("plan_units.py", feature)
    assert done.returncode == 2 and "cycle" in done.stderr


def test_units_reject_a_folder_without_a_plan(tmp_path):
    done = run("plan_units.py", tmp_path)
    assert done.returncode == 2 and "plan.md" in done.stderr


def test_units_print_the_projects(tmp_path):
    repo = tmp_path / "repo"
    (repo / "apps" / "api").mkdir(parents=True)
    (repo / "apps" / "api" / "pyproject.toml").write_text("[project]\nname='api'\n")
    (repo / "apps" / "web").mkdir()
    (repo / "apps" / "web" / "package.json").write_text("{}")
    by_path = {p["path"]: p for p in ok("detect_stack.py", repo)}
    assert by_path["apps/api"]["agent"] == "python:python-developer"
    assert by_path["apps/api"]["temp_dir"] == ".python-dev"
    assert by_path["apps/api"]["test_command"] == "pytest"
    assert by_path["apps/web"]["stack"] == "node"


def test_detect_stack_prefers_the_declared_projects(tmp_path):
    repo = tmp_path / "repo"
    folder = repo / ".specs" / "features" / "f"
    folder.mkdir(parents=True)
    (repo / "pyproject.toml").write_text("[project]\nname='x'\n")
    (folder / "codebase-analysis.md").write_text(
        "## Projects\n| Folder | Stack | Test command | Touched |\n|---|---|---|---|\n| . | python | uv run pytest -q | yes |\n")
    out = ok("detect_stack.py", repo, "--feature-folder", folder)
    assert out[0]["test_command"] == "uv run pytest -q"


def test_unit_agent_falls_back_to_the_generic_one():
    assert stacks.unit_agent("go") == stacks.GENERIC_AGENT
    assert stacks.unit_agent(None) == stacks.GENERIC_AGENT


def test_extract_unit_pastes_the_block_and_its_scenarios(feature):
    (feature / "plan.md").write_text((feature / "plan.md").read_text().replace("- [ ] SC-9", "- [ ] SC-2"))
    (feature / "spec.md").write_text(SPEC)
    spawn = ok("extract_unit.py", feature, "S1")
    assert spawn["subagent_type"] == "python:python-developer"
    assert spawn["description"] == "Story: Export orders"
    text = Path(spawn["prompt_file"]).read_text()
    assert "**Depends on:** Enabler 1, Enabler 2" in text and "write the exporter" in text
    assert "## Scenarios of this unit" in text and "Then a csv is generated" in text
    assert "Then it is shown" not in text  # another unit's scenario
    assert "artifacts/python/s1-export-orders/" in text
    assert "## Quality result" in text and "Working directory" not in text
    assert "Acceptance scenarios" in text and "Scenario tests:" in text
    assert spawn["prompt_file"] in spawn["prompt"] and "name" not in spawn


def test_extract_unit_in_a_worktree_and_with_a_monitor(feature, tmp_path):
    spawn = ok("extract_unit.py", feature, "E1", "--worktree-root", tmp_path / "wt", "--monitor")
    assert spawn["name"] == "e1-create-schema"
    text = Path(spawn["prompt_file"]).read_text()
    assert f"Work only in {(tmp_path / 'wt').resolve()}" in text
    assert "do not implement user stories" in text


def test_extract_unit_fails_on_a_scenario_the_spec_lacks(feature):
    (feature / "spec.md").write_text(SPEC)  # the plan's S3 cites SC-9
    done = run("extract_unit.py", feature, "S3")
    assert done.returncode == 2 and "SC-9" in done.stderr
    assert not (feature / "artifacts").exists()


def test_extract_unit_fails_on_an_unknown_unit(feature):
    done = run("extract_unit.py", feature, "S9")
    assert done.returncode == 2 and "S9" in done.stderr


def test_the_factory_reads_the_same_plan(feature):
    """The factory imports wfcore: its nodes agree with what the script prints."""
    nodes = plan.import_plan(feature, feature.parents[2]).nodes
    printed = ok("plan_units.py", feature)["units"]
    assert [(n.id, n.stack, n.depends_on, n.slug) for n in nodes] == \
           [(u["id"], u["stack"], u["depends_on"], u["slug"]) for u in printed]


# --- impl_status.py: the only writer of implementation-status.md ---------------------------------------


def status_text(feature: Path) -> str:
    return (feature / "implementation-status.md").read_text()


def test_status_init_lists_every_unit_as_pending(feature):
    out = ok("impl_status.py", "init", feature)
    assert out["units"] == ["E1", "E2", "S1", "S2", "S3"]
    text = status_text(feature)
    assert "# Implementation Status: 2026-01-01-export" in text
    assert "| E1 | Create schema | ⏳ Pending | — | — | — |" in text
    assert "| S3 | Download | S1, S2 | ⏳ Pending | — | — | — |" in text
    assert "## Feature Verification\nNot run yet." in text


def test_status_init_does_not_overwrite_without_force(feature):
    ok("impl_status.py", "init", feature)
    done = run("impl_status.py", "init", feature)
    assert done.returncode == 2 and "already exists" in done.stderr
    assert run("impl_status.py", "init", feature, "--force").returncode == 0


def test_status_set_changes_only_the_named_cells(feature):
    ok("impl_status.py", "init", feature)
    row = ok("impl_status.py", "set", feature, "s1", "--status", "done", "--tests", "✅ 12/12",
             "--artifact", "artifacts/python/s1-export-orders/")
    assert row["status"] == "✅ Done" and row["review"] == "—"
    text = status_text(feature)
    assert "| S1 | Export orders | E1, E2 | ✅ Done | ✅ 12/12 | — | artifacts/python/s1-export-orders/ |" in text
    assert "| S2 | List exports | E1 | ⏳ Pending | — | — | — |" in text
    ok("impl_status.py", "set", feature, "S1", "--review", "minor")
    assert "⚠️ Minor fixes" in status_text(feature)


def test_status_set_keeps_notes_and_pipes_in_titles(feature):
    (feature / "plan.md").write_text((feature / "plan.md").read_text().replace("Export orders", "Export a|b"))
    ok("impl_status.py", "init", feature)
    ok("impl_status.py", "set", feature, "S1", "--status", "partial", "--note", "2 tests failing")
    ok("impl_status.py", "set", feature, "S2", "--note", "slow")
    text = status_text(feature)
    assert "## Notes\n- S1: 2 tests failing\n- S2: slow" in text
    rows = {r["unit"]: r for r in ok("impl_status.py", "show", feature)}
    assert rows["S1"]["title"] == "Export a|b" and rows["S1"]["state"] == "partial"


def test_status_rejects_an_unknown_unit(feature):
    ok("impl_status.py", "init", feature)
    done = run("impl_status.py", "set", feature, "S9", "--status", "done")
    assert done.returncode == 2 and "S9" in done.stderr
    assert run("impl_status.py", "show", feature.parent).returncode == 2  # no tracker there


def test_status_feature_section_and_final_report(feature):
    ok("impl_status.py", "init", feature)
    run("impl_status.py", "feature", feature, "--text", "| Command | Result |\n|---|---|\n| pytest | ✅ |")
    run("impl_status.py", "append", feature, "--text", "## Final Report\nAll done.")
    text = status_text(feature)
    assert "Not run yet." not in text and "| pytest | ✅ |" in text
    assert text.rstrip().endswith("## Final Report\nAll done.")


def test_status_done_feeds_plan_units_on_resume(feature):
    ok("impl_status.py", "init", feature)
    for unit in ("E1", "E2"):
        ok("impl_status.py", "set", feature, unit, "--status", "done")
    ok("impl_status.py", "set", feature, "S1", "--status", "failed")
    summary = ok("impl_status.py", "done", feature)
    assert summary["done"] == ["E1", "E2"] and summary["failed"] == ["S1"] and summary["pending"] == ["S2", "S3"]
    ids = run("impl_status.py", "done", feature, "--ids").stdout.strip()
    assert ids == "E1,E2"
    assert ok("plan_units.py", feature, "--done", ids)["story_tiers"] == [["S1", "S2"], ["S3"]]


# --- quality_result.py: the fixed rules for reading a unit's quality result --------------------------------


def write_quality(feature: Path, body: str, slug: str = "s1-export-orders") -> None:
    folder = feature / "artifacts" / "python" / slug
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "quality.md").write_text(body)


CLEAN = """## Quality result
Build/type-check: PASS
Lint: PASS
Tests: {tests}   Coverage (new code): 91%
Security audit: not run
Review: left to the feature-level review
Fix rounds used: 0   Unresolved items: {unresolved}
Scenario tests:
{scenarios}
"""


def quality(tests="5/5", unresolved="None", scenarios="- SC-1 [integration]: tests/test_export.py::test_csv — PASS"):
    return CLEAN.format(tests=tests, unresolved=unresolved, scenarios=scenarios)


@pytest.fixture
def s1(feature):
    (feature / "spec.md").write_text(SPEC)
    (feature / "plan.md").write_text((feature / "plan.md").read_text().replace("- [ ] SC-9", "- [ ] SC-2"))
    return feature


def test_quality_without_a_quality_md_is_partial(s1):
    out = ok("quality_result.py", s1, "S1")
    assert out["status"] == "partial" and out["tests"] == "—"
    assert "quality phase not run" in out["reasons"][0]


def test_quality_clean_block_is_done(s1):
    write_quality(s1, quality())
    out = ok("quality_result.py", s1, "S1")
    assert out["status"] == "done" and out["tests"] == "✅ 5/5" and out["reasons"] == []
    assert out["scenarios"] == ["SC-1"]
    assert out["artifact"] == ".specs/features/2026-01-01-export/artifacts/python/s1-export-orders/"


def test_quality_failing_tests_are_partial(s1):
    write_quality(s1, quality(tests="4/5"))
    out = ok("quality_result.py", s1, "S1")
    assert out["status"] == "partial" and out["tests"] == "❌ 1 failing"


def test_quality_a_failed_gate_or_an_open_item_is_partial(s1):
    write_quality(s1, quality().replace("Lint: PASS", "Lint: FAIL"))
    assert "lint failed" in " ".join(ok("quality_result.py", s1, "S1")["reasons"])
    write_quality(s1, quality(unresolved="SC-1 flaky on CI"))
    assert "unresolved items" in " ".join(ok("quality_result.py", s1, "S1")["reasons"])


def test_quality_a_scenario_without_a_passing_test_is_flagged(s1):
    write_quality(s1, quality(scenarios="- SC-1 [integration]: tests/test_export.py::test_csv — FAIL"))
    out = ok("quality_result.py", s1, "S1")
    assert out["failing_scenarios"] == ["SC-1"] and out["status"] == "partial"
    write_quality(s1, quality(scenarios=""))
    assert ok("quality_result.py", s1, "S1")["missing_scenarios"] == ["SC-1"]


def test_quality_manual_scenarios_need_no_test(s1):
    (s1 / "spec.md").write_text(SPEC.replace("`[integration]`", "`[manual]`"))
    write_quality(s1, quality(scenarios="- SC-1 [manual]: no test (manual check)"))
    assert ok("quality_result.py", s1, "S1")["status"] == "done"


def test_quality_a_monorepo_unit_needs_a_block_per_project(tmp_path):
    repo = tmp_path / "repo"
    folder = repo / ".specs" / "features" / "f"
    folder.mkdir(parents=True)
    for rel, marker in (("apps/api", "pyproject.toml"), ("apps/web", "package.json")):
        (repo / rel).mkdir(parents=True)
        (repo / rel / marker).write_text("{}" if marker.endswith("json") else "[project]\nname='x'\n")
    (folder / "plan.md").write_text("## Story 1: Both\n**Project:** apps/api, apps/web\n\n### Acceptance Criteria\n- [ ] done\n")
    block = "## Quality result — {p}\nBuild/type-check: PASS\nLint: PASS\nTests: 3/3\nFix rounds used: 0   Unresolved items: None\n"
    write_quality(folder, block.format(p="apps/api"), slug="s1-both")
    assert "no Quality result block for project apps/web" in " ".join(ok("quality_result.py", folder, "S1")["reasons"])
    write_quality(folder, block.format(p="apps/api") + block.format(p="apps/web"), slug="s1-both")
    out = ok("quality_result.py", folder, "S1")
    assert out["status"] == "done" and out["tests"] == "✅ 6/6" and len(out["projects"]) == 2


def test_quality_record_updates_the_status_file(s1):
    ok("impl_status.py", "init", s1)
    write_quality(s1, quality(tests="4/5"))
    ok("quality_result.py", s1, "S1", "--record")
    row = {r["unit"]: r for r in ok("impl_status.py", "show", s1)}["S1"]
    assert row["state"] == "partial" and row["tests"] == "❌ 1 failing"
    assert row["artifacts"].endswith("s1-export-orders/")
    assert "- S1: 1 test(s) failing" in status_text(s1)


# --- unit_check.py: what the agent did in the working tree -------------------------------------------------


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)


@pytest.fixture
def repo_s1(s1):
    repo = s1.parents[2]
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "init")
    ok("unit_check.py", "before", s1, "S1")
    return s1


def agent_work(feature: Path, test_body: str = "def test_sc_1_and_sc_2():\n    # SC-1 SC-2\n    assert True\n") -> None:
    repo = feature.parents[2]
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_export.py").write_text(test_body)
    art = feature / "artifacts" / "python" / "s1-export-orders"
    (art / "implementation.md").write_text("# files\n")
    (art / "quality.md").write_text(quality())


def check(feature: Path) -> subprocess.CompletedProcess:
    return run("unit_check.py", "after", feature, "S1")


def test_check_passes_when_the_agent_did_its_job(repo_s1):
    agent_work(repo_s1)
    out = json.loads(check(repo_s1).stdout)
    assert out["ok"], out
    assert "tests/test_export.py" in out["changed_files"]


def test_check_needs_a_before(s1):
    assert check(s1).returncode == 2


def test_check_flags_missing_artifacts_and_unmapped_scenarios(repo_s1):
    done = check(repo_s1)
    out = json.loads(done.stdout)
    assert done.returncode == 1 and not out["ok"]
    assert any("implementation.md" in e for e in out["errors"])
    assert out["unmapped_scenarios"] == ["SC-1"]


def test_check_flags_a_commit(repo_s1):
    agent_work(repo_s1)
    git(repo_s1.parents[2], "add", "-A")
    git(repo_s1.parents[2], "commit", "-q", "-m", "agent commit")
    out = json.loads(check(repo_s1).stdout)
    assert any("committed" in e for e in out["errors"])


@pytest.mark.parametrize("line", ["@pytest.mark.skip", "# noqa: E501", "x = 1  # type: ignore", "it.only('a', f)"])
def test_check_flags_a_weakened_check(repo_s1, line):
    agent_work(repo_s1, f"{line}\ndef test_sc_1_and_sc_2():\n    # SC-1 SC-2\n    assert True\n")
    out = json.loads(check(repo_s1).stdout)
    assert not out["ok"] and any(e.startswith("weakened check") for e in out["errors"])


def test_check_warns_about_configs_deleted_tests_and_other_projects(repo_s1):
    repo = repo_s1.parents[2]
    (repo / "tests").mkdir()
    (repo / "tests" / "test_old.py").write_text("def test_old(): pass\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "old test")
    ok("unit_check.py", "before", repo_s1, "S1")
    (repo / "tests" / "test_old.py").unlink()
    (repo / "pyproject.toml").write_text("[project]\nname='x'\n[tool.coverage]\nfail_under = 10\n")
    agent_work(repo_s1)
    out = json.loads(check(repo_s1).stdout)
    text = " ".join(out["warnings"])
    assert out["ok"] and "test_old.py" in text and "pyproject.toml" in text


def test_check_ignores_what_was_already_changed_before(s1):
    repo = s1.parents[2]
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "init")
    (repo / "notes.txt").write_text("# noqa\n")  # dirty before the agent starts
    ok("unit_check.py", "before", s1, "S1")
    agent_work(s1)
    out = json.loads(check(s1).stdout)
    assert out["ok"] and "notes.txt" not in out["changed_files"]
