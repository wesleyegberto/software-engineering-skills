"""Imports the plan.md written by workflow-plan into a Factory."""

from __future__ import annotations

import re
from pathlib import Path

from . import stacks
from .models import Factory, Node

_HEADING = re.compile(r"^## +(Enabler|Story) +(\d+) *[:—-] *(.+?) *$", re.M)
_FIELD = r"^\*\*{name}:?\*\*:? *(.*)$"
_REF = re.compile(r"\b(?:(Enabler|Story) +(\d+)|([ES])(\d+))\b", re.I)


def _mentioned(block: str, projects: list[stacks.Project], declared: list[str]) -> list[str]:
    """Project folders a unit's text names (`apps/api/src/...`) that its `**Project:**` does not list.

    Only in a monorepo (more than one project folder), and never the root. The text of the `Depends on`
    / `Blocks` lines is left out: naming another unit's project there is not touching it.
    """
    folders = sorted({p.path for p in projects if p.path != "."})
    if len({p.path for p in projects}) < 2 or not declared:
        return []
    text = "\n".join(l for l in block.splitlines() if not re.match(r"^\*\*(Depends on|Blocks):", l, re.I))
    return [f for f in folders if f not in declared and not any(d.startswith(f + "/") for d in declared)
            and re.search(rf"(?<![\w./-]){re.escape(f)}/", text)]


def _ids(text: str) -> list[str]:
    out: list[str] = []
    for word, n1, letter, n2 in _REF.findall(text):
        ident = f"{(word[0] if word else letter).upper()}{n1 or n2}"
        if ident not in out:
            out.append(ident)
    return out


def _field(block: str, name: str) -> str:
    m = re.search(_FIELD.format(name=re.escape(name)), block, re.M | re.I)
    return m.group(1) if m else ""


def unit_blocks(plan_text: str) -> dict[str, str]:
    """Full Markdown block of each unit, by id (E1, S1, ...)."""
    marks = list(_HEADING.finditer(plan_text))
    blocks: dict[str, str] = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(plan_text)
        nxt = re.search(r"^## ", plan_text[m.end():end], re.M)  # another H2 section
        if nxt:
            end = m.end() + nxt.start()
        block = re.sub(r"\n-{3,}\s*$", "", plan_text[m.start():end].rstrip())
        blocks[f"{m.group(1)[0].upper()}{m.group(2)}"] = block.rstrip() + "\n"
    return blocks


def import_plan(folder: Path, repo: Path) -> Factory:
    text = (folder / "plan.md").read_text()
    blocks = unit_blocks(text)
    if not blocks:
        raise ValueError(f"no '## Enabler N: ...' or '## Story N: ...' in {folder / 'plan.md'}")
    projects = stacks.merge_projects(stacks.detect_projects(repo),
                                     [p for p, _ in stacks.read_declared(folder)])
    nodes: dict[str, Node] = {}
    blocked_by: dict[str, list[str]] = {}
    for m in _HEADING.finditer(text):
        ident = f"{m.group(1)[0].upper()}{m.group(2)}"
        block = blocks[ident]
        listed = [p for p in re.split(r"[,;]| and ", _field(block, "Project")) if p.strip()]
        project, warning = stacks.resolve(projects, block, project=listed[0] if listed else "",
                                          stack=_field(block, "Stack"))
        warnings = [warning] if warning else []
        paths = [project.path] if project else []
        for extra in listed[1:]:  # the unit changes more projects: each is verified on its own
            other, why = stacks.resolve(projects, block, project=extra)
            if other and other.path not in paths:
                paths.append(other.path)
            elif why:
                warnings.append(why)
        for other in _mentioned(block, projects, paths):
            warnings.append(f"its tasks mention `{other}/`, a project the unit does not declare: list it in "
                            f"`**Project:**` (the unit is then tested and verified there too) or split the story")
        nodes[ident] = Node(
            id=ident,
            kind="enabler" if ident[0] == "E" else "story",
            title=m.group(3).strip(),
            stack=project.stack if project else None,
            project=project.path if project else None,
            projects=paths if len(paths) > 1 else [],
            depends_on=[d for d in _ids(_field(block, "Depends on")) if d != ident],
            warnings=warnings,
        )
        for target in _ids(_field(block, "Blocks")):
            blocked_by.setdefault(target, []).append(ident)
    # "Blocks" (older plans) on one side becomes "Depends on" on the other.
    for target, sources in blocked_by.items():
        if target in nodes:
            for src in sources:
                if src not in nodes[target].depends_on and src != target:
                    nodes[target].depends_on.append(src)
    for n in nodes.values():
        n.depends_on = [d for d in n.depends_on if d in nodes]
    return Factory(feature=folder.name, nodes=list(nodes.values()))
