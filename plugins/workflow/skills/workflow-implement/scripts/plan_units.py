#!/usr/bin/env python3
"""Units of a plan.md, their order and the repository's projects, as JSON. Standard library only.

    plan_units.py <feature-folder> [--repo DIR] [--done E1,S1]

Prints: feature, projects (folder, stack, agent, session folder, artifacts folder, test command), units
(id, kind, title, slug, stack, agent, project(s), depends_on, warnings, done), enabler_order (one at a
time) and story_tiers (stories of a tier have no dependency on each other). Exit 2 on a bad plan (no units,
a dependency on an unknown unit, a cycle).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wfcore import plan, stacks  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--repo", type=Path, help="repository root (default: the git root of the folder)")
    ap.add_argument("--done", default="", help="comma-separated units already finished (resume)")
    a = ap.parse_args(argv)
    folder = a.folder.resolve()
    root = (a.repo or plan.repo_root(folder)).resolve()
    try:
        units = plan.parse_plan(folder, root)
        finished = {u.strip().upper() for u in a.done.split(",") if u.strip()}
        enablers, tiers = plan.schedule(units, finished)
    except (ValueError, FileNotFoundError) as exc:
        print(f"plan_units: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "feature": folder.name,
        "projects": plan.project_report(folder, root),
        "units": [{
            "id": u.id, "kind": u.kind, "title": u.title, "slug": u.slug, "stack": u.stack,
            "agent": stacks.unit_agent(u.stack), "project": u.project, "projects": u.all_projects(),
            "depends_on": u.depends_on, "warnings": u.warnings, "done": u.id in finished,
        } for u in units],
        "enabler_order": enablers,
        "story_tiers": tiers,
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
