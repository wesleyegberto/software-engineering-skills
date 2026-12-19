"""Imports the plan.md written by workflow-plan into a Factory. Parsing and ordering live in `wfcore.plan`
(shared with the `workflow-implement` scripts, which run without the factory)."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from .models import Factory, Node
from .wfcore.plan import parse_plan, schedule, unit_blocks  # noqa: F401  (re-exported)


def import_plan(folder: Path, repo: Path) -> Factory:
    return Factory(feature=folder.name, nodes=[Node(**asdict(u)) for u in parse_plan(folder, repo)])
