"""Gates read from the frontmatter of the artifacts (artifacts.py), with the cache as the fallback."""

from workflow_factory import artifacts, pipeline, state
from workflow_factory.cli import main

from test_factory import PLAN, _pipeline_agent, _stages, prd_project  # noqa: F401


def _doc(status: str | None, body: str = "# Doc\n") -> str:
    return body if status is None else f"---\nstatus: {status}\n---\n{body}"


def test_status_is_read_and_written_inside_the_frontmatter_only(tmp_path):
    f = tmp_path / "prd.md"
    f.write_text("---\ntitle: x\nstatus: Draft\n---\n# PRD\nstatus: approved\n")
    assert artifacts.read_status(f) == "draft"
    assert artifacts.set_status(f, "approved")
    assert f.read_text() == "---\ntitle: x\nstatus: approved\n---\n# PRD\nstatus: approved\n"
    f.write_text("---\ntitle: x\n---\n# PRD\n")  # frontmatter without the field
    assert artifacts.read_status(f) is None and artifacts.set_status(f, "draft")
    assert f.read_text() == "---\ntitle: x\nstatus: draft\n---\n# PRD\n"
    f.write_text("# PRD\nstatus: draft\n")  # no frontmatter: nothing to read or write
    assert artifacts.read_status(f) is None and not artifacts.set_status(f, "approved")
    assert f.read_text() == "# PRD\nstatus: draft\n"
    assert artifacts.read_status(tmp_path / "missing.md") is None


def test_gate_state_needs_every_document_of_the_gate(tmp_path):
    (tmp_path / "spec.md").write_text(_doc("approved"))
    assert artifacts.gate_state(tmp_path, "spec") == "approved"
    (tmp_path / "architecture.md").write_text(_doc("draft"))
    assert artifacts.gate_state(tmp_path, "spec") == "draft"
    (tmp_path / "plan.md").write_text(_doc("implementing"))
    assert artifacts.gate_state(tmp_path, "plan") == "approved"
    assert artifacts.gate_state(tmp_path, "readiness") is None  # no prd.md


def test_a_hand_edit_releases_the_gate_and_approve_writes_the_file(prd_project):
    _, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    agent = _pipeline_agent(_stages(folder))
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.GATE and "gate spec" in out.reason
    assert artifacts.read_status(folder / "spec.md") == "draft"
    artifacts.set_status(folder / "spec.md", "approved")  # a hand edit
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.GATE and "gate plan" in out.reason  # went past spec
    assert "spec" in state.load(folder).approvals  # the cache follows the file
    pipeline.approve(folder, "plan")
    assert artifacts.read_status(folder / "plan.md") == "approved"


def test_the_file_wins_over_the_cache(prd_project):
    _, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    agent = _pipeline_agent(_stages(folder))
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE
    pipeline.approve(folder, "spec")
    assert artifacts.read_status(folder / "spec.md") == "approved"
    assert state.load(folder).approvals == ["spec"]
    artifacts.set_status(folder / "spec.md", "draft")  # taken back by hand
    out = pipeline.advance(folder, run=agent)
    assert out.code == pipeline.GATE and "gate spec" in out.reason
    assert "spec" not in state.load(folder).approvals


def test_a_folder_without_status_falls_back_to_the_cache(prd_project):
    _, folder = prd_project  # prd.md has no frontmatter
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    agent = _pipeline_agent(_stages(folder))
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE
    (folder / "spec.md").write_text((folder / "spec.md").read_text().split("---\n", 2)[2])  # no frontmatter
    pipeline.approve(folder, "spec")  # a spec with no status: the cache decides
    assert state.load(folder).approvals == ["spec"]
    assert artifacts.read_status(folder / "spec.md") is None
    assert "gate plan" in pipeline.advance(folder, run=agent).reason


def test_starting_from_a_document_approves_it_and_units_mark_the_plan_implementing(prd_project):
    _, folder = prd_project
    (folder / "plan.md").write_text(PLAN)
    (folder / "prd.md").write_text(_doc("draft"))
    assert main(["init", "--no-verify", str(folder), "--no-tests", "--autonomy", "full"]) == 0
    assert artifacts.read_status(folder / "plan.md") == "draft"
    pipeline.advance(folder, run=_pipeline_agent(_stages(folder)))
    assert artifacts.read_status(folder / "prd.md") == "approved"
    assert artifacts.read_status(folder / "plan.md") in ("implementing", "verifying", "done")


def test_the_conductor_notes_stay_local(prd_project):
    _, folder = prd_project
    (folder / "memory.md").write_text("## 2026-12-19 10:00\nwaiting for payments\n")
    assert [p.name for p in pipeline.feature_docs(folder)] == ["prd.md"]
    assert "memory.md" in pipeline.RUN_STATE
