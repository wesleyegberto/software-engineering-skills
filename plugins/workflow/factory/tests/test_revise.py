"""`wfactory revise`, `act` and `review`: the gate actions that are not "approve"."""

import pytest

from workflow_factory import artifacts, engine, pipeline, state
from workflow_factory.cli import main
from workflow_factory.models import Handoff, NodeStatus, Suggestion

from test_factory import SPEC, STAGE_PLAN, _pipeline_agent, _stages, prd_project  # noqa: F401


def _revised(folder, extra="", status="approved", suggestions=()):
    """Script item for a revision: edits spec.md in place (and even writes `approved` back)."""
    def item():
        text = (folder / "spec.md").read_text().replace("status: draft", f"status: {status}")
        (folder / "spec.md").write_text(text + extra)
        return Handoff(status="done", files=["spec.md"], notes="revised",
                       suggestions=list(suggestions))
    return item


def _at_spec_gate(prd_project, *revisions, calls=None):
    _, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    script = _stages(folder)
    script["spec"] = [script["spec"][0], *revisions] if revisions else script["spec"]
    agent = _pipeline_agent(script, calls=calls)
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE
    return folder, agent


def test_revise_edits_the_document_and_returns_to_the_gate(prd_project):
    calls: list = []
    folder, agent = _at_spec_gate(prd_project, _revised(prd_project[1], "\n- Also export cancelled orders\n"),
                                  calls=calls)
    pipeline.approve(folder, "spec")
    assert artifacts.read_status(folder / "spec.md") == "approved"
    before = state.load(folder).stage("spec").attempts
    # a revision is only for the document waiting at its gate: approving it closed the gate
    with pytest.raises(engine.UnitError, match="not waiting at its gate"):
        pipeline.revise(folder, "spec", "x", run=agent)
    artifacts.set_status(folder / "spec.md", "draft")  # taken back by hand: the gate is open again
    st = pipeline.revise(folder, "spec", "include cancelled orders", run=agent)
    assert st.status is NodeStatus.DONE and st.attempts == before
    assert [r.feedback for r in st.revisions] == ["include cancelled orders"]
    assert "cancelled orders" in (folder / "spec.md").read_text()
    assert artifacts.read_status(folder / "spec.md") == "draft"  # the agent wrote approved; the gate wins
    assert "spec" not in state.load(folder).approvals
    name, prompt, _ = calls[-1]
    assert name == "spec" and "include cancelled orders" in prompt and "never renumber" in prompt
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE  # still at the spec gate


def test_revise_refuses_what_is_not_at_a_gate(prd_project):
    _, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    with pytest.raises(engine.UnitError, match="not a document the factory wrote"):
        pipeline.revise(folder, "spec", "x")  # stage not run yet
    with pytest.raises(engine.UnitError, match="only readiness, spec and plan"):
        pipeline.revise(folder, "pr", "x")
    agent = _pipeline_agent(_stages(folder))
    pipeline.advance(folder, run=agent)
    with pytest.raises(engine.UnitError, match="feedback is empty"):
        pipeline.revise(folder, "spec", "  ", run=agent)
    assert state.load(folder).stage("spec").revisions == []


def test_revise_breaking_the_ids_fails_the_stage_and_keeps_the_round(prd_project):
    def broken():
        (prd_project[1] / "spec.md").write_text("---\nstatus: draft\n---\n# Spec\nnothing left\n")
        return Handoff(status="done", files=["spec.md"])
    folder, agent = _at_spec_gate(prd_project, broken)
    st = pipeline.revise(folder, "spec", "rewrite it", run=agent)
    assert st.status is NodeStatus.FAILED and "spec.md is incomplete" in (st.error or "")
    assert len(st.revisions) == 1


def test_suggestions_are_kept_and_act_takes_one(prd_project):
    offered = [Suggestion(id="s1", label="Add a rate limit scenario", kind="revise"),
               Suggestion(id="s2", label="CSV is UTF-8", kind="answer")]
    folder = prd_project[1]
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    first = _stages(folder)["spec"][0]

    def with_suggestions():
        first()
        return Handoff(status="done", files=["spec.md"], suggestions=offered)
    script = _stages(folder)
    script["spec"] = [with_suggestions, _revised(folder, "\n- rate limit\n", status="draft")]
    agent = _pipeline_agent(script)
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE
    assert [s.id for s in state.load(folder).stage("spec").suggestions] == ["s1", "s2"]
    with pytest.raises(engine.UnitError, match="no suggestion `zz`"):
        pipeline.act(folder, "spec", "zz", run=agent)
    assert "revised" in pipeline.act(folder, "spec", "s1", run=agent)
    st = state.load(folder).stage("spec")
    assert st.revisions[0].feedback == "Add a rate limit scenario" and st.suggestions == []
    assert st.taken == ["Add a rate limit scenario"]
    assert "rate limit" in (folder / "spec.md").read_text()


def test_cli_revise_review_and_act(prd_project, monkeypatch, capsys):
    folder, agent = _at_spec_gate(prd_project, _revised(prd_project[1], "\n- more\n", status="draft"))
    # `run=agents.run` is bound when the function is defined: inject the fake agent explicitly,
    # so no test ever starts the real `claude`.
    real_revise, real_act = pipeline.revise, pipeline.act
    monkeypatch.setattr(pipeline, "revise", lambda *a, **k: real_revise(*a, **{**k, "run": agent}))
    monkeypatch.setattr(pipeline, "act", lambda *a, **k: real_act(*a, **{**k, "run": agent}))
    assert main(["act", str(folder), "spec"]) == 0 and "offers no suggestions" in capsys.readouterr().out
    assert main(["revise", str(folder), "spec", "add more"]) == 0
    assert state.load(folder).stage("spec").revisions[0].feedback == "add more"
    assert main(["revise", str(folder), "spec"]) == 2  # nothing said
    assert "say what to change" in capsys.readouterr().err
    answers = iter(["r", "and more", ])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers))
    assert main(["review", str(folder)]) == 0
    assert len(state.load(folder).stage("spec").revisions) == 2
    monkeypatch.setattr("builtins.input", lambda _prompt="": "a")
    assert main(["review", str(folder)]) == 0
    assert artifacts.read_status(folder / "spec.md") == "approved"
    assert main(["review", str(folder)]) == 0  # the plan gate is next, not the spec


# --- context: earlier rounds, resume, chained stages, cache TTL ------------------------------


def test_the_revise_prompt_has_the_chain_of_documents_and_the_earlier_rounds(prd_project):
    calls: list = []
    folder = prd_project[1]
    (folder / "codebase-analysis.md").write_text("# analysis\n")
    folder, agent = _at_spec_gate(prd_project, _revised(folder, "\n- one\n", status="draft"), calls=calls)
    pipeline.revise(folder, "spec", "first change", run=agent)
    pipeline.revise(folder, "spec", "second change", run=agent)
    first, second = calls[-2][1], calls[-1][1]
    assert "`prd.md`" in second and "`codebase-analysis.md`" in second and "`source.md`" not in second
    assert "Earlier rounds" not in first
    assert "Earlier rounds" in second and "1. first change" in second and "second change" in second
    assert "continuing the session" not in second  # a fresh pass by default


def test_resume_continues_the_stage_session_and_falls_back_to_a_fresh_pass(prd_project):
    calls: list = []
    folder, agent = _at_spec_gate(prd_project, _revised(prd_project[1], "\n- a\n", status="draft"), calls=calls)
    pipeline.revise(folder, "spec", "continue it", run=agent, resume=True)
    _, prompt, request = calls[-1]
    assert request.resume == "spec-sess" and "continuing the session" in prompt
    pipeline.revise(folder, "spec", "fresh by default", run=agent)
    assert calls[-1][2].resume is None

    from workflow_factory.agents import AgentError

    async def gone(prompt, request, **kw):  # the session cannot continue
        if request.resume:
            raise AgentError("no such session")
        return await agent(prompt, request, **kw)
    st = pipeline.revise(folder, "spec", "falls back", run=gone, resume=True)
    assert st.status is NodeStatus.DONE and calls[-1][2].resume is None
    assert "continuing the session" not in calls[-1][1]


def test_chain_makes_the_plan_continue_the_spec_session_while_it_is_fresh(prd_project):
    from datetime import datetime, timedelta, timezone

    def run_to_plan(finished_ago_s: float, **policy):
        calls: list = []
        _, folder = prd_project
        for generated in ("spec.md", "plan.md"):  # a clean start: only the PRD
            (folder / generated).unlink(missing_ok=True)
        assert main(["init", "--no-verify", str(folder), "--no-tests", "--force",
                     "--stage-context", "chain", *policy.get("flags", [])]) == 0
        agent = _pipeline_agent(_stages(folder), calls=calls)
        pipeline.advance(folder, run=agent)  # spec, gate
        with state.transaction(folder) as f:
            f.stage("spec").finished_at = (datetime.now(timezone.utc)
                                           - timedelta(seconds=finished_ago_s)).isoformat()
        pipeline.approve(folder, "spec")
        pipeline.advance(folder, run=agent)  # plan, gate
        return next(c for c in calls if c[0] == "plan")

    _, prompt, request = run_to_plan(10)
    assert request.resume == "spec-sess" and "continuing the session that wrote the spec" in prompt
    _, prompt, request = run_to_plan(10_000)  # past the 5-minute cache: not worth it
    assert request.resume is None and "continuing the session" not in prompt
    _, prompt, request = run_to_plan(1_800, flags=["--cache-ttl", "1h"])  # inside the 1-hour cache
    assert request.resume == "spec-sess"


def test_default_context_is_fresh_and_the_cache_ttl_reaches_the_cli(prd_project):
    from workflow_factory.agents.claude import _env
    from workflow_factory.models import Policy
    calls: list = []
    _, folder = prd_project
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    agent = _pipeline_agent(_stages(folder), calls=calls)
    pipeline.advance(folder, run=agent)
    pipeline.approve(folder, "spec")
    pipeline.advance(folder, run=agent)
    assert all(c[2].resume is None for c in calls)
    assert "ENABLE_PROMPT_CACHING_1H" not in _env(Policy())
    assert _env(Policy(cache_ttl="1h"))["ENABLE_PROMPT_CACHING_1H"] == "1"
    assert _env(Policy(cache_ttl="5m"))["FORCE_PROMPT_CACHING_5M"] == "1"


def test_a_suggestion_already_taken_is_not_offered_again(prd_project):
    offered = [Suggestion(id="s1", label="Add a rate limit scenario"),
               Suggestion(id="s2", label="Mention the CSV encoding")]
    folder = prd_project[1]
    assert main(["init", "--no-verify", str(folder), "--no-tests"]) == 0
    first = _stages(folder)["spec"][0]

    def again():  # every round offers the same two, as an agent tends to do
        first()
        return Handoff(status="done", files=["spec.md"], suggestions=offered)
    script = _stages(folder)
    script["spec"] = [again]
    agent = _pipeline_agent(script)
    assert pipeline.advance(folder, run=agent).code == pipeline.GATE
    pipeline.act(folder, "spec", "s1", run=agent)
    assert [s.id for s in state.load(folder).stage("spec").suggestions] == ["s2"]
    pipeline.act(folder, "spec", "s2", run=agent)
    assert state.load(folder).stage("spec").suggestions == []
    pipeline.revise(folder, "spec", "something else entirely", run=agent)  # free text
    assert state.load(folder).stage("spec").suggestions == []  # still not offered again
