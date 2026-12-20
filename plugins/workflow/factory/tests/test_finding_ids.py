"""Findings are numbered by the tool: F1, F2, ... most severe first (S1-F1 in a unit review)."""

from workflow_factory.models import Finding, Review, VerifyResult
from workflow_factory.pipeline import render_verify_report
from workflow_factory import prompts


def _review(*sev):
    return Review(verdict="changes_requested",
                  findings=[Finding(severity=s, file=f"a{i}.py", description=f"d{i}") for i, s in enumerate(sev)])


def test_numbered_most_severe_first():
    r = _review("low", "critical", "medium", "high")
    assert [(f.id, f.severity) for f in r.findings] == [
        ("F1", "critical"), ("F2", "high"), ("F3", "medium"), ("F4", "low")]


def test_ids_survive_a_round_trip():
    r = _review("high", "low")
    for f in r.findings:
        f.id = f"S1-{f.id}"
    again = Review.model_validate(r.model_dump())
    assert [f.id for f in again.findings] == ["S1-F1", "S1-F2"]


def test_fix_prompt_and_report_show_the_ids():
    r = _review("medium", "high")
    assert "F1. [high]" in prompts.fix_prompt(r)
    from workflow_factory.models import Factory
    v = VerifyResult(verdict="changes_requested", assessment="requires_changes", findings=r.findings)
    f = Factory(feature="x", base_branch="main")
    f.verification.result = v
    f.verification.base, f.verification.head = "a", "b"
    assert "**F1** · **high**" in render_verify_report(f)
