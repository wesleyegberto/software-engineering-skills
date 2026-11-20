"""Ids of the feature documents: the scenarios of a unit, and the coverage checks between the PRD,
the spec and the plan (workflow 2.0: prd.md -> spec.md -> plan.md).

The checks only look for ids; they do not judge content. Ids are read from the body only: the
frontmatter (`source: jira:BR-12`), code blocks and HTML comments do not count. A line marked
`(dropped: <reason>)` withdraws the ids on it (ids are never renumbered, see conventions.md).
Legacy folders (a spec.md without scenario ids) are not checked: they come from before the ids
existed.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import plan

_SCENARIO = re.compile(r"^(?P<indent>[ \t]*)[-*] +\*\*(?P<id>SC-\d+)\b(?P<rest>.*)$", re.M)
_USE_CASE = re.compile(r"^#{2,4} +(UC-\d+\b.*)$", re.M)
_PRD_IDS = re.compile(r"\b(?:J|BR|VC)-\d+\b")
_SPEC_ITEMS = re.compile(r"\b(?:API|DATA|INT|NFR)-\d+\b")
_SC = re.compile(r"\bSC-\d+\b")
_TAG = re.compile(r"`\[(unit|integration|e2e|manual)\]`")
_ACCEPTANCE = re.compile(r"^###+ +Acceptance Criteria\b.*$", re.M | re.I)
_DROPPED = re.compile(r"\(dropped\b", re.I)
_NOT_PLANNED = re.compile(r"\bnot planned\b", re.I)
_FRONTMATTER = re.compile(r"\A---[ \t]*\n.*?^---[ \t]*$\n?", re.S | re.M)
_FENCE = re.compile(r"^[ \t]*(```|~~~).*?^[ \t]*\1[ \t]*$", re.S | re.M)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_SIZE = re.compile(r"^size:\s*[\"']?(XS|S|M|L|XL)\b", re.M | re.I)


def _read(path: Path) -> str:
    return path.read_text() if path.exists() else ""


def _ordered(found: list[str]) -> list[str]:
    return list(dict.fromkeys(found))


def body(text: str) -> str:
    """The text the ids are read from: no frontmatter, code blocks or HTML comments."""
    return _COMMENT.sub("", _FENCE.sub("", _FRONTMATTER.sub("", text, count=1)))


def _live_ids(text: str, pattern: re.Pattern[str]) -> list[str]:
    """Ids in the body, leaving out the ones withdrawn by a `(dropped: ...)` line."""
    live, dropped = [], set()
    for line in body(text).splitlines():
        found = pattern.findall(line)
        if _DROPPED.search(line):
            dropped.update(found)
        else:
            live += found
    return [i for i in _ordered(live) if i not in dropped]


def _scenario_marks(spec_text: str) -> list[re.Match[str]]:
    return [m for m in _SCENARIO.finditer(body(spec_text)) if not _DROPPED.search(m.group("rest"))]


def scenarios(spec_text: str) -> dict[str, str]:
    """Each live scenario of the spec (`- **SC-n — title**` and its indented steps), by id,
    preceded by the heading of its use case. A duplicated id keeps its first occurrence."""
    out: dict[str, str] = {}
    lines = body(spec_text).splitlines()
    use_case, i = None, 0
    while i < len(lines):
        uc, m = _USE_CASE.match(lines[i]), _SCENARIO.match(lines[i])
        if uc:
            use_case = uc.group(1).strip()
        if not m:
            i += 1
            continue
        indent = len(m.group("indent").expandtabs())
        j = i + 1
        while j < len(lines) and not (lines[j].strip() and
                                      len(lines[j].expandtabs()) - len(lines[j].lstrip()) <= indent):
            j += 1
        if not _DROPPED.search(m.group("rest")):
            block = "\n".join(lines[i:j]).rstrip()
            out.setdefault(m.group("id"), f"{use_case}\n{block}" if use_case else block)
        i = j
    return out


def scenario_titles(spec_text: str) -> dict[str, str]:
    """Title of each scenario, by id (`SC-3` -> `rejects an expired coupon`)."""
    out = {}
    for m in _scenario_marks(spec_text):
        title = re.sub(r"`[^`]*`|←.*$", "", m.group("rest")).strip(" *—-:\t")
        out.setdefault(m.group("id"), title)
    return out


def scenario_tags(spec_text: str) -> dict[str, list[str]]:
    """Test-level tags of each scenario, by id (exactly one is expected)."""
    out: dict[str, list[str]] = {}
    for m in _scenario_marks(spec_text):
        out.setdefault(m.group("id"), _TAG.findall(m.group("rest")))
    return out


def _acceptance(unit_block: str, *, strict: bool = False) -> str:
    """The acceptance criteria section of a unit. Without the heading: the whole block, or
    nothing when `strict` (an id in the tasks is not a criterion)."""
    m = _ACCEPTANCE.search(unit_block)
    if not m:
        return "" if strict else unit_block
    rest = unit_block[m.end():]
    nxt = re.search(r"^#{1,3} ", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def unit_scenario_ids(unit_block: str) -> list[str]:
    return _ordered(_SC.findall(_acceptance(unit_block)))


def unit_scenarios(spec_text: str, unit_block: str) -> tuple[list[str], list[str]]:
    """(scenario blocks the unit delivers, ids it cites that the spec does not have)."""
    found = scenarios(spec_text)
    ids = unit_scenario_ids(unit_block)
    return [found[i] for i in ids if i in found], [i for i in ids if i not in found]


def e2e_scenarios(spec_text: str) -> list[str]:
    """Ids of the scenarios tagged `[e2e]`."""
    return [i for i, tags in scenario_tags(spec_text).items() if "e2e" in tags]


def is_technical_spec(spec_text: str) -> bool:
    return bool(_SCENARIO.search(body(spec_text)))


def _section(text: str, title: str) -> str:
    m = re.search(rf"^## +{re.escape(title)}\s*$(.*?)(?=^## |\Z)", body(text), re.S | re.M | re.I)
    return m.group(1) if m else ""


def _open_questions(spec_text: str) -> list[str]:
    lines = [ln.strip() for ln in _section(spec_text, "Open Questions").splitlines()]
    return [ln for ln in lines if re.match(r"[-*] +\S", ln)
            and not re.fullmatch(r"[-*] +(none|n/?a|-)\.?", ln, re.I) and "<" not in ln]


def _size(*texts: str) -> str | None:
    for text in texts:
        fm = _FRONTMATTER.match(text)
        m = _SIZE.search(fm.group(0)) if fm else None
        if m:
            return m.group(1).upper()
    return None


def check_spec(folder: Path) -> list[str]:
    """Problems of a technical spec: no or duplicated scenarios, a scenario without exactly one
    test-level tag, PRD items not covered, open questions, missing architecture.md for L/XL."""
    spec_text = _read(folder / "spec.md")
    if not is_technical_spec(spec_text):
        return ["spec.md has no test scenarios (`- **SC-n — <title>**` with Given/When/Then); "
                "write the technical spec, not the product document"]
    prd_text = _read(folder / "prd.md")
    problems = []
    ids = [m.group("id") for m in _scenario_marks(spec_text)]
    twice = _ordered([i for i in ids if ids.count(i) > 1])
    if twice:
        problems.append("scenario ids used more than once: " + ", ".join(twice))
    untagged = [i for i, tags in scenario_tags(spec_text).items() if len(tags) != 1]
    if untagged:
        problems.append("scenarios without exactly one test-level tag (`[unit]`, `[integration]`, "
                        "`[e2e]` or `[manual]`, in backticks, on the scenario line): "
                        + ", ".join(untagged))
    text = body(spec_text)
    missing = [i for i in _live_ids(prd_text, _PRD_IDS)
               if not re.search(rf"\b{re.escape(i)}\b", text)]
    if missing:
        problems.append("PRD items absent from spec.md (link them from a use case or scenario, "
                        "`← <id>`, or list them under \"Not Covered\" as "
                        "`- <id> — not covered: <reason>`): " + ", ".join(missing))
    questions = _open_questions(spec_text)
    if questions:
        problems.append(f"{len(questions)} open question(s) in spec.md: decide them, or ask the "
                        "user (needs_human); the plan is not written on open questions")
    if _size(spec_text, prd_text) in ("L", "XL") and not (folder / "architecture.md").exists():
        problems.append("size L/XL needs architecture.md (modules, components, impacts)")
    return problems


def check_plan(folder: Path) -> list[str]:
    """Problems of the plan against the spec: every scenario in exactly one unit, every cited
    scenario exists, every contract item delivered by a unit. Empty for legacy specs.

    A scenario counts as delivered only from a unit's acceptance criteria, and an item only from
    a unit's block; summary tables ("Breakdown", or the "Spec Coverage" of older plans) do not
    count. A line marked `not planned: <reason>` anywhere in the plan waives its ids.
    """
    spec_text = _read(folder / "spec.md")
    if not is_technical_spec(spec_text):
        return []
    plan_text = body(_read(folder / "plan.md"))
    blocks = plan.unit_blocks(plan_text)
    spec_ids = list(scenarios(spec_text))
    waived = {i for line in plan_text.splitlines() if _NOT_PLANNED.search(line)
              for i in _SC.findall(line) + _SPEC_ITEMS.findall(line)}
    owners: dict[str, list[str]] = {}
    for unit, block in blocks.items():
        for sc in _ordered(_SC.findall(_acceptance(block, strict=True))):
            owners.setdefault(sc, []).append(unit)
    problems = []
    headless = [u for u, b in blocks.items() if not _ACCEPTANCE.search(b)]
    if headless:
        problems.append("units without a `### Acceptance Criteria` section: " + ", ".join(headless))
    unknown = [sc for sc in owners if sc not in spec_ids]
    if unknown:
        problems.append("scenarios cited in plan.md that spec.md does not have (or dropped): "
                        + ", ".join(unknown))
    orphan = [sc for sc in spec_ids if sc not in owners and sc not in waived]
    if orphan:
        problems.append("spec scenarios in no unit's acceptance criteria: " + ", ".join(orphan))
    shared = [f"{sc} ({', '.join(units)})" for sc, units in owners.items() if len(units) > 1]
    if shared:
        problems.append("scenarios in more than one unit (each belongs to exactly one): "
                        + ", ".join(shared))
    units_text = "\n".join(blocks.values())
    items = [i for i in _live_ids(spec_text, _SPEC_ITEMS)
             if i not in waived and not re.search(rf"\b{re.escape(i)}\b", units_text)]
    if items:
        problems.append("spec items no unit delivers (add them to a unit's **Delivers:**, or mark "
                        "them `- <id> — not planned: <reason>` in the \"Not planned\" list): "
                        + ", ".join(items))
    return problems


def check(folder: Path) -> tuple[list[str], list[str]]:
    """(problems, notes) of the feature folder: the spec against the PRD and the plan against
    the spec, for whatever of them exists."""
    spec_text = _read(folder / "spec.md")
    if not spec_text:
        return [], ["no spec.md: nothing to check"]
    if not is_technical_spec(spec_text):
        return [], ["spec.md has no scenario ids (legacy product document or old spec): "
                    "coverage not checked"]
    problems = [f"spec: {p}" for p in check_spec(folder)]
    if (folder / "plan.md").exists():
        problems += [f"plan: {p}" for p in check_plan(folder)]
    return problems, []


def untested(spec_text: str, unit_block: str, cwd: Path, files: list[str],
             scenario_tests: list[str]) -> list[str]:
    """`[unit]`/`[integration]` scenarios of the unit whose id appears in none of the files the
    unit changed or mapped to a test. An objective floor, not a proof: the reviewer still checks
    that the test asserts the scenario."""
    tags = scenario_tags(spec_text)
    wanted = [i for i in unit_scenario_ids(unit_block)
              if any(t in ("unit", "integration") for t in tags.get(i, []))]
    if not wanted:
        return []
    paths = list(files)
    for entry in scenario_tests:
        _, _, target = entry.partition(":")
        path = target.strip().split("::", 1)[0].strip()
        if path:
            paths.append(path)
    text = ""
    for rel in dict.fromkeys(paths):
        p = cwd / rel
        try:
            if p.is_file() and p.stat().st_size < 2_000_000:
                text += p.read_text(errors="ignore") + "\n"
        except OSError:
            continue
    return [i for i in wanted if not re.search(rf"\b{re.escape(i)}\b", text)]


def describe(folder: Path, criteria: list[str]) -> list[str]:
    """Criteria ids with the scenario title from the spec (`SC-3` -> `SC-3 — rejects ...`)."""
    titles = scenario_titles(_read(folder / "spec.md")) if criteria else {}
    out = []
    for c in criteria:
        m = re.fullmatch(r"\s*\**(SC-\d+)\**\s*", c)
        out.append(f"{m.group(1)} — {titles[m.group(1)]}" if m and titles.get(m.group(1)) else c)
    return out
