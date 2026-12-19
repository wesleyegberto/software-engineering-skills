"""Stack table and detection live in `wfcore.stacks` (shared with the `workflow-implement` scripts, which run
without the factory). This module re-exports them and adds where the plugins of this repository are."""

from __future__ import annotations

import os
from pathlib import Path

from .wfcore.stacks import (  # noqa: F401  (re-exported)
    GENERIC_AGENT, GENERIC_SKILL, MAX_DEPTH, SKIP_DIRS, STACKS, UNIT_AGENTS, Project, Stack, detect,
    detect_projects, merge_projects, pick, read_declared, resolve, unit_agent,
)


def plugins_root() -> Path | None:
    """`plugins/` folder of this repository (or WFACTORY_PLUGINS_DIR)."""
    env = os.environ.get("WFACTORY_PLUGINS_DIR")
    root = Path(env) if env else Path(__file__).resolve().parents[4]
    return root if (root / "programming-skills" / ".claude-plugin").is_dir() else None


def skill_path(name: str) -> Path | None:
    """SKILL.md of a `plugin:skill` name in this repository, for CLIs without a Skill tool."""
    plugin, sep, skill = name.partition(":")
    root = plugins_root()
    if not sep or root is None:
        return None
    path = root / plugin / "skills" / skill / "SKILL.md"
    return path if path.is_file() else None


def plugin_dirs(stack: str | list[str] | None, extra: tuple[str, ...] = ()) -> list[Path] | None:
    """Minimal plugins for the role; None when they cannot be found (use the full context)."""
    root = plugins_root()
    if root is None:
        return None
    names = ["programming-skills", "workflow", *extra]
    for key in ([stack] if isinstance(stack, str) else stack or []):
        if STACKS[key].plugin and STACKS[key].plugin not in names:
            names.append(STACKS[key].plugin)
    return [root / n for n in names if (root / n / ".claude-plugin").is_dir()]
