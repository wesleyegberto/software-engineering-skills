#!/usr/bin/env python3
"""Reads a unit's `quality.md` and applies the fixed rules of `references/quality.md`
("Reading a unit's quality result"). Standard library only.

    quality_result.py <feature-folder> <unit> [--repo DIR] [--record]

Looks for `artifacts/<stack>/<slug>/quality.md` and parses its `## Quality result` block(s) (a monorepo unit has
one per project, headed `## Quality result - <folder>`). Prints JSON: `status` (`done` or `partial`), `tests`
(the cell for the Tests column: `✅ n/n`, `❌ k failing` or `—`), `reasons` (why it is not `done`), the
scenarios the unit must test and the ones missing or failing, and one entry per project block.

`done` needs: a quality.md with a block per project; tests pass (and at least one ran); build and lint did not
fail; no unresolved item; every `[unit]`/`[integration]` scenario the unit cites has a "Scenario tests" line that
passes. Anything else is `partial`; whether a unit `failed` outright (the agent died, no result) is the
orchestrator's call. With --record the result is written to `implementation-status.md` (see impl_status.py).
Exit 2 when the plan or the unit is unknown.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import impl_status  # noqa: E402
from wfcore import coverage, plan, unit as unit_text  # noqa: E402

_HEAD = re.compile(r"^##\s+Quality result\b[ \t]*(?:[—–-]+[ \t]*(?P<project>.+?))?[ \t]*$", re.M | re.I)
_TESTS = re.compile(r"^Tests:\s*(?P<passed>\d+)\s*/\s*(?P<total>\d+)", re.M | re.I)
_GATE = re.compile(r"^(?P<name>Build/type-check|Build|Lint):\s*(?P<value>.+?)\s*$", re.M | re.I)
_UNRESOLVED = re.compile(r"Unresolved items:\s*(?P<value>.*)$", re.M | re.I)
_SCENARIO = re.compile(r"^\s*[-*]\s+(?P<id>SC-\d+)\b[^:\n]*:\s*(?P<rest>.*)$", re.M)
_NEEDS_TEST = ("unit", "integration")


def parse_blocks(text: str) -> list[dict]:
    """One dict per `## Quality result` block: project, tests, gates, unresolved, scenarios."""
    marks = list(_HEAD.finditer(text))
    blocks = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        nxt = re.search(r"^## (?!Quality result)", text[m.end():end], re.M)
        body = text[m.end(): m.end() + nxt.start()] if nxt else text[m.end():end]
        tests = _TESTS.search(body)
        unresolved = _UNRESOLVED.search(body)
        scenarios: dict[str, str] = {}
        for s in _SCENARIO.finditer(body):
            rest = s.group("rest").upper()
            state = "FAIL" if "FAIL" in rest else "PASS" if "PASS" in rest else "NO_TEST"
            scenarios.setdefault(s.group("id"), state)
        blocks.append({
            "project": (m.group("project") or ".").strip(),
            "passed": int(tests.group("passed")) if tests else None,
            "total": int(tests.group("total")) if tests else None,
            "gates": {g.group("name").lower().split("/")[0]: g.group("value").strip().upper()
                      for g in _GATE.finditer(body)},
            "unresolved": (unresolved.group("value").strip() if unresolved else ""),
            "scenarios": scenarios,
        })
    return blocks


def _no_items(value: str) -> bool:
    return value.strip().strip(".`\"'").lower() in ("", "none", "n/a", "-", "—")


def evaluate(folder: Path, node: plan.Unit, block_text: str, quality_text: str | None, *, projects: list[str]) -> dict:
    spec = folder / "spec.md"
    spec_text = spec.read_text() if spec.exists() else ""
    tags = coverage.scenario_tags(spec_text) if spec_text else {}
    cited = coverage.unit_scenario_ids(block_text)
    needed = [s for s in cited if not tags.get(s) or any(t in _NEEDS_TEST for t in tags[s])]
    result: dict = {"unit": node.id, "status": "partial", "tests": "—", "reasons": [], "scenarios": needed,
                    "missing_scenarios": [], "failing_scenarios": [], "projects": []}
    reasons: list[str] = result["reasons"]
    if quality_text is None:
        reasons.append("quality phase not run (no quality.md)")
        return result
    blocks = parse_blocks(quality_text)
    if not blocks:
        reasons.append("quality.md has no `## Quality result` block")
        return result
    if len(projects) > 1:
        seen = {b["project"].strip("/") for b in blocks}
        for p in projects:
            if p.strip("/") not in seen:
                reasons.append(f"no Quality result block for project {p}")
    passed = total = 0
    known = True
    scenario_state: dict[str, str] = {}
    for b in blocks:
        who = "" if b["project"] in (".", "") else b["project"] + ": "
        result["projects"].append({k: b[k] for k in ("project", "passed", "total", "gates", "unresolved")})
        if b["total"] is None:
            known = False
            reasons.append(f"{who}no Tests line")
        else:
            passed += b["passed"]
            total += b["total"]
            if b["passed"] != b["total"]:
                reasons.append(f"{who}{b['total'] - b['passed']} test(s) failing")
        for name, value in b["gates"].items():
            if value.startswith("FAIL"):
                reasons.append(f"{who}{name} failed")
        if not _no_items(b["unresolved"]):
            reasons.append(f"{who}unresolved items: {b['unresolved']}")
        for sid, state in b["scenarios"].items():
            if scenario_state.get(sid) != "FAIL":
                scenario_state[sid] = state
    if known and total:
        result["tests"] = f"✅ {passed}/{total}" if passed == total else f"❌ {total - passed} failing"
    elif known:
        reasons.append("no test ran")
    result["failing_scenarios"] = [s for s in needed if scenario_state.get(s) == "FAIL"]
    result["missing_scenarios"] = [s for s in needed if scenario_state.get(s) in (None, "NO_TEST")]
    if result["failing_scenarios"]:
        reasons.append("scenario test failing: " + ", ".join(result["failing_scenarios"]))
    if result["missing_scenarios"]:
        reasons.append("scenario without a test: " + ", ".join(result["missing_scenarios"]))
    result["status"] = "partial" if reasons else "done"
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("unit", help="E1, S2, ...")
    ap.add_argument("--repo", type=Path)
    ap.add_argument("--record", action="store_true", help="write the result to implementation-status.md")
    a = ap.parse_args(argv)
    folder = a.folder.resolve()
    root = (a.repo or plan.repo_root(folder)).resolve()
    try:
        units = {u.id: u for u in plan.parse_plan(folder, root)}
        node = units.get(a.unit.upper())
        if node is None:
            raise ValueError(f"unit {a.unit} is not in plan.md (units: {', '.join(units)})")
        block = plan.unit_blocks((folder / "plan.md").read_text())[node.id]
        art = unit_text.artifacts_dir(folder, node)
        qpath = art / "quality.md"
        result = evaluate(folder, node, block, qpath.read_text() if qpath.exists() else None,
                          projects=node.all_projects())
        result["artifact"] = f".specs/features/{folder.name}/artifacts/{node.stack or 'generic'}/{node.slug}/"
        if a.record:
            impl_status.set_unit(folder, node.id, status=result["status"], tests=result["tests"],
                                 artifact=result["artifact"], note="; ".join(result["reasons"]) or None)
    except (ValueError, FileNotFoundError) as exc:
        print(f"quality_result: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
