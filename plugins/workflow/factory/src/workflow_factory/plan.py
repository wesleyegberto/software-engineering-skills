"""Imports the plan.md written by workflow-prd-to-plan into a Factory."""

from __future__ import annotations

import re
from pathlib import Path

from . import stacks
from .models import Factory, Node

_HEADING = re.compile(r"^## +(Enabler|Story) +(\d+) *[:—-] *(.+?) *$", re.M)
_FIELD = r"^\*\*{name}:?\*\*:? *(.*)$"
_REF = re.compile(r"\b(?:(Enabler|Story) +(\d+)|([ES])(\d+))\b", re.I)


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
    detected = stacks.detect(repo)
    nodes: dict[str, Node] = {}
    blocked_by: dict[str, list[str]] = {}
    for m in _HEADING.finditer(text):
        ident = f"{m.group(1)[0].upper()}{m.group(2)}"
        block = blocks[ident]
        nodes[ident] = Node(
            id=ident,
            kind="enabler" if ident[0] == "E" else "story",
            title=m.group(3).strip(),
            stack=stacks.pick(detected, block),
            depends_on=[d for d in _ids(_field(block, "Depends on")) if d != ident],
        )
        for target in _ids(_field(block, "Blocks")):
            blocked_by.setdefault(target, []).append(ident)
    # "Blocks" on one side becomes "Depends on" on the other (enablers only declare Blocks).
    for target, sources in blocked_by.items():
        if target in nodes:
            for src in sources:
                if src not in nodes[target].depends_on and src != target:
                    nodes[target].depends_on.append(src)
    for n in nodes.values():
        n.depends_on = [d for d in n.depends_on if d in nodes]
    return Factory(feature=folder.name, nodes=list(nodes.values()))
