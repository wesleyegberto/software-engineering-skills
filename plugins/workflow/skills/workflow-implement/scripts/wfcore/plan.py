"""Reads the plan.md written by workflow-plan: its units, their stack and project, and their order."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import stacks

@dataclass
class Unit:
    """An enabler or a story of the plan."""

    id: str  # E1, S1, ...
    kind: str  # enabler | story
    title: str
    stack: str | None = None  # key of stacks.STACKS
    project: str | None = None  # folder of the project ("." = root; monorepo: apps/api)
    projects: list[str] = field(default_factory=list)  # every project the unit changes, main first
    depends_on: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def all_projects(self) -> list[str]:
        return list(self.projects) or ([self.project] if self.project else [])

    @property
    def slug(self) -> str:
        return slugify(self.id, self.title)


def slugify(ident: str, title: str) -> str:
    """Folder name of a unit: `s1-short-title` (id plus the title, at most 40 characters)."""
    tail = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-")
    return f"{ident.lower()}-{tail}" if tail else ident.lower()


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
    text = "\n".join(ln for ln in block.splitlines() if not re.match(r"^\*\*(Depends on|Blocks):", ln, re.I))
    return [f for f in folders if f not in declared and not any(d.startswith(f + "/") for d in declared)
            and re.search(rf"(?<![\w./-]){re.escape(f)}/", text)]


def _ids(text: str) -> list[str]:
    out: list[str] = []
    for word, n1, letter, n2 in _REF.findall(text):
        ident = f"{(word[0] if word else letter).upper()}{n1 or n2}"
        if ident not in out:
            out.append(ident)
    return out


def unit_field(block: str, name: str) -> str:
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


def parse_plan(folder: Path, repo: Path) -> list[Unit]:
    """Units of `<folder>/plan.md` with their stack and project resolved against `repo`."""
    text = (folder / "plan.md").read_text()
    blocks = unit_blocks(text)
    if not blocks:
        raise ValueError(f"no '## Enabler N: ...' or '## Story N: ...' in {folder / 'plan.md'}")
    projects = stacks.merge_projects(stacks.detect_projects(repo),
                                     [p for p, _ in stacks.read_declared(folder)])
    nodes: dict[str, Unit] = {}
    blocked_by: dict[str, list[str]] = {}
    for m in _HEADING.finditer(text):
        ident = f"{m.group(1)[0].upper()}{m.group(2)}"
        block = blocks[ident]
        listed = [p for p in re.split(r"[,;]| and ", unit_field(block, "Project")) if p.strip()]
        project, warning = stacks.resolve(projects, block, project=listed[0] if listed else "",
                                          stack=unit_field(block, "Stack"))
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
        nodes[ident] = Unit(
            id=ident,
            kind="enabler" if ident[0] == "E" else "story",
            title=m.group(3).strip(),
            stack=project.stack if project else None,
            project=project.path if project else None,
            projects=paths if len(paths) > 1 else [],
            depends_on=[d for d in _ids(unit_field(block, "Depends on")) if d != ident],
            warnings=warnings,
        )
        for target in _ids(unit_field(block, "Blocks")):
            blocked_by.setdefault(target, []).append(ident)
    # "Blocks" (older plans) on one side becomes "Depends on" on the other.
    for target, sources in blocked_by.items():
        if target in nodes:
            for src in sources:
                if src not in nodes[target].depends_on and src != target:
                    nodes[target].depends_on.append(src)
    for n in nodes.values():
        n.depends_on = [d for d in n.depends_on if d in nodes]
    return list(nodes.values())


def schedule(nodes: list[Unit], done: set[str] | None = None) -> tuple[list[str], list[list[str]]]:
    """Execution order of `workflow-implement`: (enablers one at a time in dependency order, story
    tiers). A tier holds the stories whose dependencies are all in lower tiers or already done
    (enablers count as done once run). Units in `done` are left out. Raises ValueError on a cycle.
    """
    done = set(done or ())
    by_id = {n.id: n for n in nodes}
    unknown = sorted(d for n in nodes for d in n.depends_on if d not in by_id)
    if unknown:
        raise ValueError(f"depends on a unit that is not in plan.md: {', '.join(unknown)}")
    pending = [n for n in nodes if n.id not in done]
    enablers = [n for n in pending if n.kind == "enabler"]
    stories = [n for n in pending if n.kind == "story"]

    def layers(units: list[Unit], satisfied: set[str]) -> list[list[Unit]]:
        out: list[list[Unit]] = []
        left, have = list(units), set(satisfied)
        while left:
            tier = [n for n in left if set(n.depends_on) <= have]
            if not tier:
                raise ValueError("dependency cycle between " + ", ".join(n.id for n in left))
            out.append(tier)
            have |= {n.id for n in tier}
            left = [n for n in left if n not in tier]
        return out

    # Enablers run one at a time: a tier is flattened in plan order. An enabler that depends on a
    # story is reported as a cycle (enablers are prerequisites of stories, never the reverse).
    enabler_order = [n.id for tier in layers(enablers, done) for n in tier]
    satisfied = done | set(enabler_order)
    tiers = [[n.id for n in tier] for tier in layers(stories, satisfied)]
    return enabler_order, tiers


def repo_root(folder: Path) -> Path:
    """Repository that holds the feature `folder`: the nearest parent with a `.git`, else the parent of its
    `.specs` folder, else `folder` itself."""
    folder = folder.resolve()
    for parent in (folder, *folder.parents):
        if (parent / ".git").exists():
            return parent
    for parent in folder.parents:
        if parent.name == ".specs":
            return parent.parent
    return folder


def project_report(folder: Path | None, root: Path) -> list[dict]:
    """Projects of the repository (root and monorepo packages) with what `workflow-implement` needs per
    stack: agent, session folder, artifacts folder, test command. A feature folder's `codebase-analysis.md`
    `## Projects` table wins over detection, including its test command."""
    declared = stacks.read_declared(folder) if folder else []
    tests = {p.path: cmd for p, cmd in declared if cmd}
    found = stacks.merge_projects(stacks.detect_projects(root), [p for p, _ in declared])
    out = []
    for p in found:
        s = stacks.STACKS[p.stack]
        out.append({"path": p.path, "stack": p.stack, "label": s.label, "layer": s.layer,
                    "agent": stacks.unit_agent(p.stack), "temp_dir": s.temp_dir,
                    "artifacts": p.stack, "test_command": tests.get(p.path, s.test_command)})
    return out
