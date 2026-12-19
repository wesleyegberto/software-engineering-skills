#!/usr/bin/env python3
"""Terminal panes that follow background agents and tasks (tmux or iTerm2). Standard library only.

    monitor.py open  <pane> --label TEXT [--session NAME]                 # mode agent: an idle shell, driven by `push`
    monitor.py open  <pane> --label TEXT --tail FILE [--session NAME]     # mode bash-task: the pane tails FILE
    monitor.py push  <pane> --text TEXT [--session NAME]                  # one line into the pane
    monitor.py close <pane> --label TEXT [--session NAME]                 # closing line (the pane stays open)
    monitor.py kill  [--session NAME]                                     # end the tmux session

The three panes commands print one JSON line: `terminal` (`tmux`, `iterm2` or `none`), `ok`, `target`
(`<session>:<pane>` for tmux) and, when something is off, `message`. Nothing here fails the caller: with no
tmux session and no iTerm2 the commands answer `terminal: none` and exit 0, so the unit runs without a pane.
Exit 2 only on a bad argument.

Terminal detection: `$TMUX` set means tmux, `$ITERM_SESSION_ID` or `$TERM_PROGRAM=iTerm.app` means iTerm2.
Text goes through base64, so quotes, newlines and accents never reach a shell or AppleScript unescaped.
The default session is `agent-monitor`; `kill` ends it.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys

SESSION = "agent-monitor"
# Pane and session names: printable, no quote, backslash, `$`, backtick, `:` or `.` (tmux target syntax).
_NAME = re.compile(r"^[^\x00-\x1f\x7f\"'\\$`:.\s][^\x00-\x1f\x7f\"'\\$`:.]{0,40}$")


def detect() -> str:
    if os.environ.get("TMUX") and shutil.which("tmux"):
        return "tmux"
    if os.environ.get("ITERM_SESSION_ID") or os.environ.get("TERM_PROGRAM") == "iTerm.app":
        return "iterm2" if shutil.which("osascript") else "none"
    return "none"


def echo_cmd(text: str) -> str:
    return f"echo {base64.b64encode(text.encode()).decode()} | base64 -d"


def tmux(*args: str, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(["tmux", *args], capture_output=True, text=True, check=check)


def osascript(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(["osascript", "-e", script], capture_output=True, text=True)


def _quote(path: str) -> str:
    return "'" + path.replace("'", "'\\''") + "'"


def open_pane(terminal: str, pane: str, label: str, tail: str | None, session: str) -> dict:
    banner = echo_cmd(f"=== {label} ===")
    if tail:
        body = f"{banner}; until [ -f {_quote(tail)} ]; do sleep 1; done; tail -f {_quote(tail)}; exec ${{SHELL:-bash}}"
    else:
        body = f"{banner}; exec ${{SHELL:-bash}}"
    if terminal == "tmux":
        if tmux("has-session", "-t", session).returncode != 0:
            tmux("new-session", "-d", "-s", session, "-n", "orchestrator", check=True)
        done = tmux("new-window", "-t", session, "-n", pane, body)
        return {"ok": done.returncode == 0, "target": f"{session}:{pane}",
                "message": done.stderr.strip() or f"attach with: tmux attach -t {session}"}
    script = ('tell application "iTerm2"\n tell current window\n  create tab with default profile\n'
              f'  tell current session\n   set name to "{pane}"\n   write text "{body.replace(chr(34), chr(92) + chr(34))}"\n'
              '  end tell\n end tell\nend tell')
    done = osascript(script)
    return {"ok": done.returncode == 0, "target": pane, "message": done.stderr.strip()}


def push_line(terminal: str, pane: str, text: str, session: str) -> dict:
    cmd = echo_cmd(text)
    if terminal == "tmux":
        done = tmux("send-keys", "-t", f"{session}:{pane}", cmd, "Enter")
        return {"ok": done.returncode == 0, "target": f"{session}:{pane}", "message": done.stderr.strip()}
    script = ('tell application "iTerm2"\n tell current window\n'
              f'  tell (first session whose name is "{pane}")\n   write text "{cmd}"\n'
              '  end tell\n end tell\nend tell')
    done = osascript(script)
    return {"ok": done.returncode == 0, "target": pane, "message": done.stderr.strip()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("open", "push", "close"):
        p = sub.add_parser(name)
        p.add_argument("pane", help="short name of the pane or tab: E1, S1, ...")
        p.add_argument("--session", default=SESSION)
        if name == "push":
            p.add_argument("--text", required=True)
        else:
            p.add_argument("--label", required=True)
        if name == "open":
            p.add_argument("--tail", help="bash-task mode: the output file of the background task to follow")
    k = sub.add_parser("kill")
    k.add_argument("--session", default=SESSION)
    a = ap.parse_args(argv)
    if not _NAME.match(a.session) or (a.cmd != "kill" and not _NAME.match(a.pane)):
        print("monitor: pane and session names cannot hold control characters, quotes, backslash, `$`, backtick, `:` or `.`", file=sys.stderr)
        return 2

    terminal = detect()
    if a.cmd == "kill":
        result = {"ok": terminal == "tmux" and tmux("kill-session", "-t", a.session).returncode == 0}
    elif terminal == "none":
        result = {"ok": False, "message": "no tmux session ($TMUX) and no iTerm2: the agent runs without a pane. "
                                         "Run Claude inside tmux or iTerm2 for live panes."}
    elif a.cmd == "open":
        result = open_pane(terminal, a.pane, a.label, a.tail, a.session)
    elif a.cmd == "push":
        result = push_line(terminal, a.pane, a.text, a.session)
    else:
        result = push_line(terminal, a.pane, f"=== {a.label} finished ===", a.session)
    print(json.dumps({"terminal": terminal, **result}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
