#!/usr/bin/env python3
"""The only writer of `implementation-status.md`. Standard library only.

    impl_status.py init    <feature-folder> [--repo DIR] [--force]
    impl_status.py set     <feature-folder> <unit> [--status S] [--tests T] [--review R] [--artifact P] [--note TEXT]
    impl_status.py feature <feature-folder> (--text TEXT | --file FILE)
    impl_status.py append  <feature-folder> (--text TEXT | --file FILE)
    impl_status.py show    <feature-folder>
    impl_status.py done    <feature-folder> [--ids]

`init` writes the tracker from `plan.md` (every unit pending). `set` changes cells of one unit row; the status
is one of pending, in_progress, done, partial, failed, the review one of none, approved, minor, required.
`feature` replaces the "Feature Verification" section, `append` adds a section at the end (the final report).
`show` prints the rows as JSON; `done` prints the ids per status (with --ids: the finished ones as `E1,S1`,
ready for `plan_units.py --done`). The skill never edits the file by hand, so a resume reads one format.
Exit 2 on an unknown unit, state or a missing file.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wfcore import plan  # noqa: E402

FILE = "implementation-status.md"
STATUS = {"pending": "⏳ Pending", "in_progress": "🔄 In progress", "done": "✅ Done",
          "partial": "⚠️ Partial", "failed": "❌ Failed"}
REVIEW = {"none": "—", "approved": "✅ Approved", "minor": "⚠️ Minor fixes", "required": "❌ Changes required"}
_CELL = re.compile(r"(?<!\\)\|")
_ROW = re.compile(r"^\|\s*([ES]\d+)\s*\|")
_FEATURE = "## Feature Verification"
ENABLER_COLS = ["id", "title", "status", "tests", "review", "artifacts"]
STORY_COLS = ["id", "title", "depends_on", "status", "tests", "review", "artifacts"]


def _cells(line: str) -> list[str]:
    return [c.strip().replace("\\|", "|") for c in _CELL.split(line.strip().strip("|"))]


def _esc(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _row(cols: list[str], values: dict[str, str]) -> str:
    return "| " + " | ".join(_esc(values[c]) for c in cols) + " |"


def _render(feature: str, folder: Path, units: list[plan.Unit], stacks_seen: list[str]) -> str:
    enablers = [u for u in units if u.kind == "enabler"]
    stories = [u for u in units if u.kind == "story"]
    out = [f"# Implementation Status: {feature}", "",
           f"**Started:** {datetime.now():%Y-%m-%d %H:%M}",
           f"**Plan:** .specs/features/{folder.name}/plan.md",
           f"**Stack:** {', '.join(stacks_seen) or 'not detected'}", ""]
    if enablers:
        out += ["## Technical Enablers", "| # | Title | Status | Tests | Review | Artifacts |",
                "|---|-------|--------|-------|--------|-----------|"]
        out += [_row(ENABLER_COLS, {"id": u.id, "title": u.title, "status": STATUS["pending"], "tests": "—",
                                    "review": "—", "artifacts": "—"}) for u in enablers]
        out.append("")
    out += ["## User Stories", "| # | Title | Depends On | Status | Tests | Review | Artifacts |",
            "|---|-------|------------|--------|-------|--------|-----------|"]
    out += [_row(STORY_COLS, {"id": u.id, "title": u.title, "depends_on": ", ".join(u.depends_on) or "—",
                              "status": STATUS["pending"], "tests": "—", "review": "—", "artifacts": "—"})
            for u in stories]
    out += ["", _FEATURE, "Not run yet.", ""]
    return "\n".join(out)


def _write(path: Path, text: str) -> None:
    tmp = path.with_suffix(".md.tmp")
    tmp.write_text(text)
    tmp.replace(path)


def _load(folder: Path) -> tuple[Path, list[str]]:
    path = folder / FILE
    if not path.exists():
        raise FileNotFoundError(f"{path} does not exist: run `impl_status.py init` first")
    return path, path.read_text().split("\n")


def _rows(lines: list[str]) -> dict[str, tuple[int, dict[str, str]]]:
    out: dict[str, tuple[int, dict[str, str]]] = {}
    for i, line in enumerate(lines):
        m = _ROW.match(line)
        if m:
            cols = ENABLER_COLS if m.group(1)[0] == "E" else STORY_COLS
            cells = _cells(line)
            out[m.group(1)] = (i, dict(zip(cols, cells + [""] * (len(cols) - len(cells)))))
    return out


def _state(cell: str) -> str:
    for key, label in STATUS.items():
        if cell == label or cell.endswith(label.split(" ", 1)[1]):
            return key
    return "pending"


def _section_bounds(lines: list[str], title: str) -> tuple[int, int] | None:
    start = next((i for i, ln in enumerate(lines) if ln.strip() == title), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return start, end


def cmd_init(a: argparse.Namespace) -> None:
    folder = a.folder.resolve()
    path = folder / FILE
    if path.exists() and not a.force:
        raise ValueError(f"{path} already exists (resume it, or pass --force to start fresh)")
    root = (a.repo or plan.repo_root(folder)).resolve()
    units = plan.parse_plan(folder, root)
    stacks_seen = list(dict.fromkeys(p["stack"] for p in plan.project_report(folder, root)))
    _write(path, _render(folder.name, folder, units, stacks_seen))
    print(json.dumps({"file": str(path), "units": [u.id for u in units]}))


def set_unit(folder: Path, unit: str, *, status: str | None = None, tests: str | None = None,
             review: str | None = None, artifact: str | None = None, note: str | None = None) -> dict[str, str]:
    """Changes the named cells of one unit row (and appends a note); returns the row."""
    path, lines = _load(folder)
    rows = _rows(lines)
    unit = unit.upper()
    if unit not in rows:
        raise ValueError(f"unit {unit} is not in {path.name} (units: {', '.join(rows)})")
    i, cells = rows[unit]
    if status:
        cells["status"] = STATUS[status]
    if tests is not None:
        cells["tests"] = tests
    if review:
        cells["review"] = REVIEW[review]
    if artifact is not None:
        cells["artifacts"] = artifact
    lines[i] = _row(ENABLER_COLS if unit[0] == "E" else STORY_COLS, cells)
    if note:
        bounds = _section_bounds(lines, "## Notes")
        line = f"- {unit}: {note}"
        if bounds:
            end = bounds[1]
            while end > bounds[0] + 1 and not lines[end - 1].strip():
                end -= 1
            lines.insert(end, line)
        else:
            while lines and not lines[-1].strip():
                lines.pop()
            lines += ["", "## Notes", line, ""]
    _write(path, "\n".join(lines))
    return {"unit": unit, **cells}


def cmd_set(a: argparse.Namespace) -> None:
    print(json.dumps(set_unit(a.folder.resolve(), a.unit, status=a.status, tests=a.tests, review=a.review,
                              artifact=a.artifact, note=a.note), ensure_ascii=False))


def _text(a: argparse.Namespace) -> str:
    return (a.file.read_text() if a.file else a.text).strip("\n")


def cmd_feature(a: argparse.Namespace) -> None:
    path, lines = _load(a.folder.resolve())
    bounds = _section_bounds(lines, _FEATURE)
    body = [_FEATURE, *_text(a).split("\n"), ""]
    if bounds:
        lines[bounds[0]:bounds[1]] = body
    else:
        lines += ["", *body]
    _write(path, "\n".join(lines))


def cmd_append(a: argparse.Namespace) -> None:
    path, lines = _load(a.folder.resolve())
    while lines and not lines[-1].strip():
        lines.pop()
    _write(path, "\n".join([*lines, "", _text(a), ""]))


def _summary(folder: Path) -> dict[str, list[str]]:
    _, lines = _load(folder)
    out: dict[str, list[str]] = {k: [] for k in STATUS}
    for ident, (_, cells) in _rows(lines).items():
        out[_state(cells["status"])].append(ident)
    return out


def cmd_show(a: argparse.Namespace) -> None:
    _, lines = _load(a.folder.resolve())
    print(json.dumps([{"unit": i, "state": _state(c["status"]), **c} for i, (_, c) in _rows(lines).items()],
                     indent=2, ensure_ascii=False))


def cmd_done(a: argparse.Namespace) -> None:
    summary = _summary(a.folder.resolve())
    print(",".join(summary["done"]) if a.ids else json.dumps(summary))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name)
        p.add_argument("folder", type=Path)
        return p

    p = add("init")
    p.add_argument("--repo", type=Path)
    p.add_argument("--force", action="store_true")
    p = add("set")
    p.add_argument("unit")
    p.add_argument("--status", choices=list(STATUS))
    p.add_argument("--tests")
    p.add_argument("--review", choices=list(REVIEW))
    p.add_argument("--artifact")
    p.add_argument("--note")
    for name in ("feature", "append"):
        p = add(name)
        g = p.add_mutually_exclusive_group(required=True)
        g.add_argument("--text")
        g.add_argument("--file", type=Path)
    add("show")
    p = add("done")
    p.add_argument("--ids", action="store_true")
    a = ap.parse_args(argv)
    try:
        {"init": cmd_init, "set": cmd_set, "feature": cmd_feature, "append": cmd_append,
         "show": cmd_show, "done": cmd_done}[a.cmd](a)
    except (ValueError, FileNotFoundError) as exc:
        print(f"impl_status: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
