"""A feature in discovery: documents written with the interactive skills, before the factory runs.

`wfc idea` creates the feature folder and a `factory.json` with `discovery: true`, so the feature
is on the dashboard from the first minute. Nothing here is stored: the phase comes from the
documents (`prd.md`, `spec.md`, `plan.md` and their `status`), as the gates do. `wfactory init`
turns the feature into a factory run and replaces this file.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import artifacts

# (stage id as the board knows it, title, document, skill that writes it)
STEPS = (
    ("readiness", "PRD", "prd.md", "/workflow-explore-idea"),
    ("spec", "Spec", "spec.md", "/workflow-specify"),
    ("plan", "Plan", "plan.md", "/workflow-plan"),
)


@dataclass
class Step:
    id: str
    title: str
    doc: str
    skill: str
    state: str  # missing | draft | approved


def steps(folder: Path) -> list[Step]:
    out = []
    for sid, title, doc, skill in STEPS:
        path = folder / doc
        if not path.is_file():
            st = "missing"
        elif artifacts.read_status(path) in artifacts.APPROVED[sid]:
            st = "approved"
        else:
            st = "draft"
        out.append(Step(sid, title, doc, skill, st))
    return out


def phase(folder: Path) -> str:
    """What is being built now: `prd`, `spec` or `plan`; `ready` when the three are approved."""
    for step in steps(folder):
        if step.state != "approved":
            return {"readiness": "prd"}.get(step.id, step.id)
    return "ready"


def label(folder: Path) -> str:
    """One line for the dashboard and `wfactory status`."""
    current = phase(folder)
    if current == "ready":
        return "documents approved: hand it to the factory with `wfactory init`"
    step = next(s for s in steps(folder) if {"readiness": "prd"}.get(s.id, s.id) == current)
    verb = "writing" if step.state == "missing" else "reviewing"
    return f"discovery: {verb} the {step.title}"
