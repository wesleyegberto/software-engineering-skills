"""Sample run of `workflow-implement` with parallel agents and the terminal monitor, for screenshots.

    uv run python scripts/demo_implement.py            # build the sample feature, open tmux, attach
    uv run python scripts/demo_implement.py --fast     # no pauses: the screen is already in its final state
    uv run python scripts/demo_implement.py --no-attach

The orchestrator pane runs the real `plan_units.py` and `extract_unit.py` of the skill on a sample feature.
The two agent panes are scripted: no agent runs and nothing is built. Everything stays inside --dir.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

FACTORY = Path(__file__).resolve().parents[1]
SCRIPTS = FACTORY.parent / "skills" / "workflow-implement" / "scripts"
FEATURE = "2026-12-18-export-orders"
SESSION = "agent-monitor-demo"

PLAN = """# Plan: Export orders

## Technical Enablers

## Enabler 1: Create exports table
**Project:** .
**Blocks:** Story 1, Story 2

### Tasks
1. [x] **[Database]** add the `exports` table and its migration

### Acceptance Criteria
- [x] E1-AC1: the migration applies and rolls back cleanly

## User Stories

## Story 1: Export orders as CSV
**Project:** .
**Depends on:** Enabler 1

### Tasks
1. [ ] **[Backend]** build the CSV from the orders of a period
2. [ ] **[Backend]** add `POST /exports` and store the result in `exports`
3. [ ] **[Backend]** reject a period longer than 12 months

### Acceptance Criteria
- [ ] SC-1
- [ ] SC-2

## Story 2: List past exports
**Project:** .
**Depends on:** Enabler 1

### Tasks
1. [ ] **[Backend]** add `GET /exports` with paging, newest first

### Acceptance Criteria
- [ ] SC-3

## Story 3: Download an export
**Project:** .
**Depends on:** Story 1, Story 2

### Tasks
1. [ ] **[Backend]** add `GET /exports/{id}/file`

### Acceptance Criteria
- [ ] SC-4
"""

SPEC = """# Spec: Export orders

### UC-1: Export orders
- **SC-1 — exports the orders of a period as CSV** `[integration]`
  - Given 3 orders placed in March
  - When the user exports March
  - Then a CSV with 3 rows is stored and its id is returned
- **SC-2 — rejects a period longer than 12 months** `[unit]`
  - Given a period of 13 months
  - When the user exports it
  - Then the request fails with 422

### UC-2: List exports
- **SC-3 — lists the exports newest first** `[integration]`
  - Given 2 stored exports
  - When the user lists them
  - Then the newest comes first

### UC-3: Download
- **SC-4 — downloads a stored export** `[integration]`
  - Given a stored export
  - When the user downloads it
  - Then the CSV file is returned
"""

# (seconds to wait, line) per agent; `{ok}` and `{end}` are replaced by colors in the pane.
S1 = [
    (0.5, "starting in worktree {wt}"),
    (1.0, "read plan.md, spec.md, codebase-analysis.md"),
    (1.0, "unit loaded: 3 tasks, scenarios SC-1 [integration], SC-2 [unit]"),
    (1.5, "task 1/3  ExportService.build_csv()            src/exports/service.py"),
    (1.5, "task 2/3  POST /exports                         src/exports/api.py"),
    (1.5, "task 3/3  period limit of 12 months             src/exports/service.py"),
    (1.0, "tests     SC-1 tests/test_export_csv.py::test_exports_orders_of_a_period"),
    (0.5, "tests     SC-2 tests/test_export_period.py::test_rejects_more_than_12_months"),
    (1.5, "verify.sh build {ok}PASS{end}  lint {ok}PASS{end}  tests {ok}12/12{end}  coverage 91%"),
    (0.5, "wrote artifacts/python/s1-export-orders-as-csv/implementation.md + quality.md"),
]
S2 = [
    (0.8, "starting in worktree {wt}"),
    (1.0, "read plan.md, spec.md, codebase-analysis.md"),
    (1.0, "unit loaded: 1 task, scenario SC-3 [integration]"),
    (2.0, "task 1/1  GET /exports, newest first, paged    src/exports/api.py"),
    (1.0, "tests     SC-3 tests/test_list_exports.py::test_lists_newest_first"),
    (2.0, "verify.sh build {ok}PASS{end}  lint {ok}PASS{end}  tests {ok}9/9{end}  coverage 88%"),
    (0.5, "wrote artifacts/python/s2-list-past-exports/implementation.md + quality.md"),
]

COLORS = {"ok": "\\033[32m", "end": "\\033[0m", "dim": "\\033[2m", "bold": "\\033[1m", "cyan": "\\033[36m"}


def build_feature(root: Path) -> Path:
    repo = root / "repo"
    folder = repo / ".specs" / "features" / FEATURE
    folder.mkdir(parents=True, exist_ok=True)
    (repo / "pyproject.toml").write_text("[project]\nname = 'shop'\n")
    (folder / "plan.md").write_text(PLAN)
    (folder / "spec.md").write_text(SPEC)
    return folder


def wf(*args: str) -> str:
    """`wfactory ...` as the skill calls it."""
    return f"uv run --quiet --project {shlex.quote(str(FACTORY))} wfactory " + " ".join(shlex.quote(a) for a in args)


def repo_of(folder: Path) -> str:
    return str(folder.parents[2])


def agent_script(unit: str, title: str, name: str, steps: list[tuple[float, str]], wt: Path, root: Path,
                 scale: float) -> str:
    c = COLORS
    lines = [f"printf '{c['bold']}=== {title} ==={c['end']}\\n'",
             f"until [ -f {shlex.quote(str(root / 'go'))} ]; do sleep 0.2; done  # the pane is open before the agent is spawned",
             f"printf '{c['dim']}[{name}] agent started{c['end']}\\n'"]
    for wait, text in steps:
        text = text.format(wt=wt, ok=c["ok"], end=c["end"]).replace("'", "'\\''")
        if wait * scale:
            lines.append(f"sleep {wait * scale:g}")
        lines.append(f"printf '{c['dim']}[{name}]{c['end']} %b\\n' '{text}'")
    lines += [f"printf '{c['bold']}=== {title} finished ==={c['end']}\\n'", f"touch {shlex.quote(str(root / f'done-{unit}'))}",
              "exec sleep 86400"]  # no shell prompt: a screenshot should not show the user's name and path
    return "\n".join(lines) + "\n"


def orchestrator_script(root: Path, scale: float) -> str:
    """The orchestrator pane runs this file in `--render-orchestrator` mode (stdlib only)."""
    return f"exec python3 {shlex.quote(str(Path(__file__).resolve()))} --render-orchestrator --dir {shlex.quote(str(root))} --scale {scale}\n"


# --- the orchestrator pane: a Claude Code-like session ------------------------------------------

ORANGE, GREEN, DIM, BOLD, END = "\033[38;5;208m", "\033[32m", "\033[2m", "\033[1m", "\033[0m"
# (seconds from spawn until the agent is in that phase, label, tool uses, tokens)
PHASES = {
    "S1": [(0, "Reading the plan and the spec", 3, 6200), (3.5, "Writing code", 9, 17400),
           (7.5, "Writing tests", 13, 26800), (9.5, "Running verify.sh", 16, 31200)],
    "S2": [(0, "Reading the plan and the spec", 3, 5800), (3, "Writing code", 7, 13900),
           (6, "Writing tests", 9, 19600), (7.5, "Running verify.sh", 11, 23400)],
}
TITLES = {"S1": "Story: Export orders as CSV", "S2": "Story: List past exports"}
DURATION = {"S1": 11.0, "S2": 8.8}


def say(text: str = "", wait: float = 0.0) -> None:
    print(text, flush=True)
    if wait:
        time.sleep(wait)


def tool(call: str, result: list[str], wait: float, gap: bool = True) -> None:
    say(f"{GREEN}⏺{END} {BOLD}{call}{END}")
    for i, line in enumerate(result):
        say(f"  {DIM}{'⎿ ' if i == 0 else '  '}{END} {line}")
    if gap:
        say("", wait)
    else:
        time.sleep(wait)


def wf_json(*args: str) -> dict:
    cmd = [sys.executable, str(SCRIPTS / args[0]), *args[1:]]
    return json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout)


def agents_block(elapsed: float) -> list[str]:
    done = {u: elapsed >= DURATION[u] for u in TITLES}
    head = (f"{GREEN}⏺{END} {BOLD}Both agents finished{END}" if all(done.values())
            else f"{GREEN}⏺{END} {BOLD}Running 2 Agents…{END} {DIM}(ctrl+o to expand){END}")
    lines = [head]
    for n, unit in enumerate(TITLES):
        last = n == len(TITLES) - 1
        t = min(elapsed, DURATION[unit])
        phase = [p for p in PHASES[unit] if p[0] <= t][-1]
        tools, tokens = (phase[2], phase[3]) if not done[unit] else (PHASES[unit][-1][2] + 2, PHASES[unit][-1][3] + 3100)
        state = f"{GREEN}Done{END}" if done[unit] else phase[1]
        lines.append(f"   {'└─' if last else '├─'} {BOLD}{TITLES[unit]}{END} {DIM}· {tools} tool uses · {tokens / 1000:.1f}k tokens{END}")
        lines.append(f"   {' ' if last else '│'}  {DIM}⎿{END}  {state}")
    return lines


def render_orchestrator(root: Path, scale: float) -> int:
    folder = root / "repo" / ".specs" / "features" / FEATURE
    repo = str(root / "repo")
    wt = root / "worktrees"
    sleep = lambda x: time.sleep(x * scale)  # noqa: E731
    sys.stdout.write("\033[2J\033[H")
    say(f"{ORANGE}╭{'─' * 58}╮{END}")
    for text in (f"{ORANGE}✻{END} {BOLD}Welcome to Claude Code!{END}", "", f"  {DIM}/help for help, /status for your current setup{END}", "",
                 f"  {DIM}cwd: {repo}{END}"):
        pad = 58 - len(re.sub(r"\033\[[0-9;]*m", "", text)) - 2
        say(f"{ORANGE}│{END} {text}{' ' * pad} {ORANGE}│{END}")
    say(f"{ORANGE}╰{'─' * 58}╯{END}\n", 0.6 * scale)

    sys.stdout.write(f"{BOLD}>{END} ")
    for ch in "/workflow-implement --worktree --monitor":
        sys.stdout.write(ch)
        sys.stdout.flush()
        sleep(0.03)
    say("\n", 0.5 * scale)

    say(f"{GREEN}⏺{END} Plan found: {DIM}.specs/features/{FEATURE}/plan.md{END}. 1 enabler (done), 3 stories.\n", 0.6 * scale)
    units = wf_json("plan_units.py", str(folder), "--done", "E1")
    tool(f"Bash(python3 scripts/plan_units.py .specs/features/{FEATURE} --done E1)",
         [f"enabler_order: {units['enabler_order']}", f"story_tiers:   {units['story_tiers']}"], 0.8 * scale)
    say(f"{GREEN}⏺{END} Tier 0 has two independent stories, S1 and S2. Opening a monitor pane for each, then spawning both agents.\n", 0.8 * scale)

    spawns = {}
    for unit in TITLES:
        spawns[unit] = wf_json("extract_unit.py", str(folder), unit, "--repo", repo,
                               "--worktree-root", str(wt / unit.lower()), "--monitor")
        tool(f"terminal-monitor(mode=agent, pane-name={unit})", [f"Opened pane agent-monitor:{unit}"], 0.3 * scale, gap=False)
    for unit, sp in spawns.items():
        tool(f"Bash(python3 scripts/extract_unit.py .specs/features/{FEATURE} {unit} --worktree-root …/worktrees/{unit.lower()} --monitor)",
             [f"{{ \"subagent_type\": \"{sp['subagent_type']}\", \"name\": \"{sp['name']}\",",
              f"  \"prompt\": \"Your complete task is in …/{Path(sp['prompt_file']).parent.name}/prompt.md …\" }}"], 0.5 * scale, gap=False)

    (root / "go").write_text("")  # the agents start now
    started = time.time()
    shown = 0
    while True:
        elapsed = (time.time() - started) / scale if scale else 99.0
        block = agents_block(elapsed)
        if shown:
            sys.stdout.write(f"\033[{shown}A\033[J")
        say("\n".join(block))
        shown = len(block)
        if all(elapsed >= d for d in DURATION.values()):
            break
        time.sleep(0.5)

    say("", 0.4 * scale)
    say(f"{GREEN}⏺{END} Tier 0 done. Both units passed their own tests and gates:")
    say(f"  {DIM}S1{END}  {GREEN}done{END}   tests 12/12   SC-1 SC-2 covered")
    say(f"  {DIM}S2{END}  {GREEN}done{END}   tests 9/9     SC-3 covered")
    say(f"\n{GREEN}⏺{END} Next: tier 1 = S3 (depends on S1 and S2).\n")
    say(f"{DIM}╭{'─' * 58}╮{END}\n{DIM}│{END} {BOLD}>{END}{' ' * 56}{DIM}│{END}\n{DIM}╰{'─' * 58}╯{END}\n  {DIM}? for shortcuts{END}")
    time.sleep(86400)
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dir", type=Path, default=Path("/tmp/wf-implement-demo"))
    p.add_argument("--fast", action="store_true", help="no pauses: the panes reach their final state at once")
    p.add_argument("--no-attach", action="store_true", help="create the tmux session and leave it detached")
    p.add_argument("--render-orchestrator", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--scale", type=float, default=1.0, help=argparse.SUPPRESS)
    p.add_argument("--size", default="220x50", help="tmux window size, COLUMNSxROWS (default 220x50)")
    a = p.parse_args()
    if a.render_orchestrator:
        return render_orchestrator(a.dir.resolve(), a.scale)
    if not shutil.which("tmux"):
        print("error: tmux is required", file=sys.stderr)
        return 2
    root = a.dir.resolve()
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    folder = build_feature(root)
    wt, scale = root / "worktrees", 0.0 if a.fast else 1.0

    scripts = {
        "orch": orchestrator_script(root, scale),
        "s1": agent_script("S1", "Story: Export orders as CSV", "s1-export-orders-as-csv", S1, wt / "s1", root, scale),
        "s2": agent_script("S2", "Story: List past exports", "s2-list-past-exports", S2, wt / "s2", root, scale),
    }
    for name, text in scripts.items():
        (root / f"{name}.sh").write_text(text)

    cols, rows = a.size.split("x")
    subprocess.run(["tmux", "kill-session", "-t", SESSION], capture_output=True)

    def tmux(*c: str) -> str:
        return subprocess.run(["tmux", *c], check=True, capture_output=True, text=True).stdout.strip()

    run = lambda *c: tmux(*c)  # noqa: E731
    fmt = ["-P", "-F", "#{pane_id}"]  # pane ids: the user's pane-base-index may not be 0
    orch = tmux("new-session", "-d", "-s", SESSION, "-x", cols, "-y", rows, "-n", "tier-0", *fmt, f"bash {root / 'orch.sh'}")
    pane1 = tmux("split-window", "-h", "-t", orch, "-p", "52", *fmt, f"bash {root / 's1.sh'}")
    pane2 = tmux("split-window", "-v", "-t", pane1, "-p", "50", *fmt, f"bash {root / 's2.sh'}")
    for pane, title in ((orch, "orchestrator"), (pane1, "S1  Export orders as CSV"), (pane2, "S2  List past exports")):
        run("select-pane", "-t", pane, "-T", title)
    run("set-option", "-t", SESSION, "pane-border-status", "top")
    run("set-option", "-t", SESSION, "pane-border-format", " #{pane_title} ")
    run("set-option", "-t", SESSION, "status", "off")
    print(f"sample feature: {folder}\ntmux session:   {SESSION}  (tmux attach -t {SESSION}; stop: tmux kill-session -t {SESSION})")
    if not a.no_attach:
        subprocess.run(["tmux", "attach", "-t", SESSION])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
