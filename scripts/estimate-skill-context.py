#!/usr/bin/env python3
"""Estimate how much context the skills of a plugin take during a session.

Three layers are reported for each skill:
  description  always loaded: the frontmatter description in the skill listing
  SKILL.md     loaded when the skill is invoked (body, frontmatter excluded)
  references   files the SKILL.md points to (`references/x.md`, `<other-skill>/references/x.md`,
               or a bare `x.md` found in a references folder it cites), read on demand

`min` is the SKILL.md body alone; `max` adds every reference it cites. A
templated reference such as `references/stacks/<stack>.md` counts only its
largest match, since a single one is read.

Flows sum the skills invoked in one session (e.g. idea -> PRD -> spec -> plan
-> implement). Shared references (such as workflow-intake's conventions.md)
are counted once (`dedup`) and once per skill that reads them (`no dedup`, the
worst case when the harness does not deduplicate re-reads).

Tokens are estimated as characters / --chars-per-token (default 4, roughly
+-15% for English markdown). For exact numbers in a live session, use
`/context` in Claude Code.

Usage:
  scripts/estimate-skill-context.py                       # workflow plugin, default flows
  scripts/estimate-skill-context.py --plugin java
  scripts/estimate-skill-context.py --plugin all          # every plugin, no flows
  scripts/estimate-skill-context.py --flow workflow-intake,workflow-plan
  scripts/estimate-skill-context.py --json
"""
import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGINS = ROOT / "plugins"

DEFAULT_FLOWS = {
    "workflow": {
        "full (idea -> implement)": [
            "workflow-explore-idea", "workflow-specify", "workflow-plan", "workflow-implement",
        ],
        "intake -> implement": [
            "workflow-intake", "workflow-specify", "workflow-plan", "workflow-implement",
        ],
        "factory": ["workflow-factory-run"],
        "quick fix": ["workflow-quick-fix"],
    },
}

REF_PATTERN = re.compile(r"(?:\b([a-z0-9][\w-]*)/)?references/([\w/<>.*-]+?\.md)")
BARE_PATTERN = re.compile(r"(?<![\w/.-])([\w-]+\.md)\b")


@dataclass
class Ref:
    path: Path
    chars: int
    label: str
    note: str = ""


@dataclass
class Skill:
    name: str
    plugin: str
    desc_chars: int
    body_chars: int
    refs: list[Ref] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


def split_frontmatter(text: str) -> tuple[str, str]:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[3:end], text[end + 4:].lstrip("\n")
    return "", text


def parse_description(frontmatter: str) -> str:
    lines = frontmatter.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"description:\s*(.*)$", line)
        if not m:
            continue
        value = m.group(1).strip()
        if value and value[0] not in ">|":
            return value.strip("\"'")
        block = []
        for nxt in lines[i + 1:]:
            if nxt and not nxt[0].isspace():
                break
            block.append(nxt.strip())
        return " ".join(b for b in block if b)
    return ""


def resolve_refs(body: str, skill_dir: Path, skills_dir: Path) -> tuple[list[Ref], list[str]]:
    refs: dict[Path, Ref] = {}
    missing: list[str] = []
    for owner, rel in REF_PATTERN.findall(body):
        base = skills_dir / owner if owner and (skills_dir / owner).is_dir() else skill_dir
        label = f"{base.name}/references/{rel}" if base != skill_dir else f"references/{rel}"
        if "<" in rel or "*" in rel:
            matches = sorted((base / "references").glob(re.sub(r"<[^>]+>", "*", rel)))
            matches = [p for p in matches if p.is_file()]
            if not matches:
                missing.append(label)
                continue
            largest = max(matches, key=lambda p: len(p.read_text()))
            if largest not in refs:
                refs[largest] = Ref(largest, len(largest.read_text()), label,
                                    f"largest of {len(matches)}: {largest.name}")
            continue
        path = base / "references" / rel
        if not path.is_file():
            if label not in missing:
                missing.append(label)
            continue
        if path not in refs:
            refs[path] = Ref(path, len(path.read_text()), label)
    # Bare file names (`size-triage.md`) that live in a references folder already cited.
    ref_dirs = {skill_dir / "references"} | {p.parent for p in refs if p.parent.name == "references"}
    for name in set(BARE_PATTERN.findall(body)):
        for d in sorted(ref_dirs):
            path = d / name
            if path.is_file() and path not in refs:
                label = f"references/{name}" if d.parent == skill_dir else f"{d.parent.name}/references/{name}"
                refs[path] = Ref(path, len(path.read_text()), label)
    return list(refs.values()), missing


def load_skills(plugin_dirs: list[Path]) -> dict[str, Skill]:
    skills: dict[str, Skill] = {}
    for pdir in plugin_dirs:
        skills_dir = pdir / "skills"
        if not skills_dir.is_dir():
            continue
        for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
            frontmatter, body = split_frontmatter(skill_md.read_text())
            refs, missing = resolve_refs(body, skill_md.parent, skills_dir)
            name = skill_md.parent.name
            skills[name] = Skill(
                name=name,
                plugin=pdir.name,
                desc_chars=len(parse_description(frontmatter)),
                body_chars=len(body),
                refs=refs,
                missing=missing,
            )
    return skills


def tok(chars: int, cpt: float) -> int:
    return round(chars / cpt)


def fmt(n: int) -> str:
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def flow_totals(names: list[str], skills: dict[str, Skill]) -> dict:
    unknown = [n for n in names if n not in skills]
    if unknown:
        sys.exit(f"Unknown skill(s) in flow: {', '.join(unknown)}")
    chosen = [skills[n] for n in names]
    bodies = sum(s.body_chars for s in chosen)
    no_dedup = bodies + sum(r.chars for s in chosen for r in s.refs)
    unique = {r.path: r.chars for s in chosen for r in s.refs}
    return {"skills": names, "dedup_chars": bodies + sum(unique.values()), "no_dedup_chars": no_dedup}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plugin", default="workflow", help="plugin name, or 'all' (default: workflow)")
    ap.add_argument("--flow", action="append", default=[],
                    help="comma-separated skills invoked in one session (repeatable); replaces default flows")
    ap.add_argument("--chars-per-token", type=float, default=4.0)
    ap.add_argument("--json", action="store_true", help="print JSON instead of tables")
    args = ap.parse_args()

    if args.plugin == "all":
        plugin_dirs = sorted(p for p in PLUGINS.iterdir() if (p / "skills").is_dir())
    else:
        pdir = PLUGINS / args.plugin
        if not (pdir / "skills").is_dir():
            sys.exit(f"Plugin not found or without skills: {pdir}")
        plugin_dirs = [pdir]

    skills = load_skills(plugin_dirs)
    cpt = args.chars_per_token

    if args.flow:
        flows = {f: [s.strip() for s in f.split(",") if s.strip()] for f in args.flow}
    elif args.plugin != "all":
        flows = DEFAULT_FLOWS.get(args.plugin, {})
    else:
        flows = {}
    flow_results = {label: flow_totals(names, skills) for label, names in flows.items()}

    if args.json:
        print(json.dumps({
            "chars_per_token": cpt,
            "skills": {
                s.name: {
                    "plugin": s.plugin,
                    "description_tokens": tok(s.desc_chars, cpt),
                    "skill_md_tokens": tok(s.body_chars, cpt),
                    "references": [
                        {"file": r.label, "tokens": tok(r.chars, cpt), **({"note": r.note} if r.note else {})}
                        for r in s.refs
                    ],
                    "missing_references": s.missing,
                    "min_tokens": tok(s.body_chars, cpt),
                    "max_tokens": tok(s.body_chars + sum(r.chars for r in s.refs), cpt),
                } for s in skills.values()
            },
            "always_loaded_description_tokens": tok(sum(s.desc_chars for s in skills.values()), cpt),
            "flows": {
                label: {
                    "skills": r["skills"],
                    "dedup_tokens": tok(r["dedup_chars"], cpt),
                    "no_dedup_tokens": tok(r["no_dedup_chars"], cpt),
                } for label, r in flow_results.items()
            },
        }, indent=2))
        return

    name_w = max((len(s.name) for s in skills.values()), default=10)
    print(f"Estimate: 1 token ~ {cpt:g} chars (+-15%). Exact live numbers: /context in Claude Code.\n")
    print(f"{'skill':<{name_w}}  {'desc':>6}  {'SKILL.md':>8}  {'refs':>6}  {'min':>6}  {'max':>6}")
    print("-" * (name_w + 44))
    for s in skills.values():
        refs = sum(r.chars for r in s.refs)
        print(f"{s.name:<{name_w}}  {fmt(tok(s.desc_chars, cpt)):>6}  {fmt(tok(s.body_chars, cpt)):>8}  "
              f"{fmt(tok(refs, cpt)):>6}  {fmt(tok(s.body_chars, cpt)):>6}  "
              f"{fmt(tok(s.body_chars + refs, cpt)):>6}")
    total_desc = tok(sum(s.desc_chars for s in skills.values()), cpt)
    print(f"\nAlways loaded (descriptions of {len(skills)} skills): {fmt(total_desc)} tokens")

    print("\nReferences per skill:")
    for s in skills.values():
        if not s.refs and not s.missing:
            continue
        print(f"  {s.name}")
        for r in sorted(s.refs, key=lambda r: -r.chars):
            note = f"  ({r.note})" if r.note else ""
            print(f"    {fmt(tok(r.chars, cpt)):>6}  {r.label}{note}")
        for m in s.missing:
            print(f"    {'-':>6}  {m}  (not found, ignored)")

    if flow_results:
        print("\nFlows (instructions only; artifacts, tool output and agent summaries not included):")
        label_w = max(len(label) for label in flow_results)
        for label, r in flow_results.items():
            print(f"  {label:<{label_w}}  dedup {fmt(tok(r['dedup_chars'], cpt)):>6}  "
                  f"no dedup {fmt(tok(r['no_dedup_chars'], cpt)):>6}  "
                  f"(+{fmt(total_desc)} descriptions)")


if __name__ == "__main__":
    main()
