"""Text pieces of a unit prompt shared by `workflow-implement` and the factory. Standard library only."""

from __future__ import annotations

import re
from pathlib import Path

from . import coverage, stacks

REFS = (
    ("Plan", "plan.md"),
    ("Spec", "spec.md"),
    ("Codebase analysis", "codebase-analysis.md"),
    ("Architecture", "architecture.md"),
)


def section_of(text: str, title: str) -> str | None:
    """Body of the `## <title>` section of a Markdown file, or None."""
    m = re.search(rf"^## {re.escape(title)}\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return m.group(1).strip() if m else None


def acceptance_rule(section: str, level: str = "##") -> str:
    """The acceptance-scenario rule, from the body of quality.md's "Acceptance scenarios" section (its
    single source). The section's first paragraph only says where the rule is used; the bullets are the rule."""
    start = section.find("\n- ")
    bullets = section[start + 1:] if start >= 0 else section
    return (f"{level} Acceptance scenarios\nReport the scenarios left without a test in notes.\n"
            + bullets.strip())


def artifacts_dir(folder: Path, node) -> Path:
    return folder / "artifacts" / (node.stack or "generic") / node.slug


def references(folder: Path) -> list[str]:
    return [f"- {label}: {folder / name}" for label, name in REFS if (folder / name).exists()]


def project_note(node) -> str:
    """Where a monorepo unit works: its project folder(s); nothing at the root of a single project."""
    paths = node.all_projects()
    if not paths or paths == ["."]:
        return ""
    label = stacks.STACKS[node.stack].label if node.stack in stacks.STACKS else "stack not detected"
    if len(paths) == 1:
        where = f"the project in `{paths[0]}/` of this repository ({label})"
    else:
        others = ", ".join(f"`{p}/`" for p in paths[1:])
        where = (f"the projects {', '.join(f'`{p}/`' for p in paths)}: the main one, `{paths[0]}/` "
                 f"({label}), and also {others}")
    return (f"\n## Project\nThis unit belongs to {where}. Work there: run each project's build and "
            "tests from its own folder, and follow its own conventions. The orchestrator verifies "
            "every one of these projects separately, so each must pass on its own. Paths in the plan "
            "are relative to the repository root. Touch other projects only for what the unit's tasks "
            "ask.\n")


def unit_scenarios(folder: Path, block: str) -> str:
    """Section with the spec scenarios the unit delivers, copied from spec.md. The spec stays in
    the reference files for the rest (use cases, contracts); this only spares the search."""
    spec = folder / "spec.md"
    if not spec.exists():
        return ""
    found, missing = coverage.unit_scenarios(spec.read_text(), block)
    if not found and not missing:
        return ""
    body = "\n\n".join(found) or "(none found)"
    gap = (f"\nNot found in spec.md: {', '.join(missing)}. Look for them there; if they do not exist, "
           "report it in notes instead of guessing their behavior.\n" if missing else "")
    return f"\n## Scenarios of this unit (copied from spec.md)\n{body}\n{gap}"
