"""`terminal-monitor/scripts/monitor.py` against a fake `tmux` that records its calls."""

import base64
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = (Path(__file__).resolve().parents[2].parent / "programming-skills" / "skills" / "terminal-monitor"
          / "scripts" / "monitor.py")

FAKE = """#!/bin/sh
printf '%s\\n' "$*" >> "$TMUX_LOG"
[ "$1" = "has-session" ] && [ ! -f "$TMUX_LOG.session" ] && exit 1
[ "$1" = "new-session" ] && : > "$TMUX_LOG.session"
exit 0
"""


@pytest.fixture
def env(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "tmux").write_text(FAKE)
    (bin_dir / "tmux").chmod(0o755)
    log = tmp_path / "tmux.log"
    e = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "TMUX": "/tmp/x,1,0", "TMUX_LOG": str(log)}
    e.pop("ITERM_SESSION_ID", None)
    return e, log


def monitor(env, *args):
    done = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env)
    return done, (json.loads(done.stdout) if done.stdout.strip() else None)


def decode(cmd: str) -> str:
    return base64.b64decode(re.search(r"echo (\S+) \| base64 -d", cmd).group(1)).decode()


def test_open_creates_the_session_once_and_a_window_per_pane(env):
    e, log = env
    done, out = monitor(e, "open", "S1", "--label", "Story: Export")
    assert done.returncode == 0 and out["terminal"] == "tmux" and out["target"] == "agent-monitor:S1"
    monitor(e, "open", "S2", "--label", "Story: List")
    calls = log.read_text().splitlines()
    assert sum(c.startswith("new-session") for c in calls) == 1
    windows = [c for c in calls if c.startswith("new-window")]
    assert len(windows) == 2 and "-n S1" in windows[0] and decode(windows[0]) == "=== Story: Export ==="


def test_push_sends_the_text_safely_encoded(env):
    e, log = env
    tricky = "it's \"quoted\"; $(rm -rf /) ação\nsecond line"
    done, out = monitor(e, "push", "S1", "--text", tricky)
    assert out["ok"]
    call = log.read_text().splitlines()[0]
    assert call.startswith("send-keys -t agent-monitor:S1") and decode(call) == tricky


def test_close_leaves_the_pane_open_with_a_closing_line(env):
    e, log = env
    monitor(e, "close", "S1", "--label", "Story: Export")
    call = log.read_text()
    assert decode(call) == "=== Story: Export finished ===" and "kill-window" not in call


def test_tail_mode_follows_the_output_file(env):
    e, log = env
    monitor(e, "open", "B1", "--label", "build", "--tail", "/tmp/it's out.log")
    window = next(c for c in log.read_text().splitlines() if c.startswith("new-window"))
    assert "tail -f '/tmp/it'\\''s out.log'" in window


def test_without_a_terminal_it_answers_none_and_does_not_fail(tmp_path):
    e = {k: v for k, v in os.environ.items() if k not in ("TMUX", "ITERM_SESSION_ID", "TERM_PROGRAM")}
    done, out = monitor(e, "open", "S1", "--label", "x")
    assert done.returncode == 0 and out["terminal"] == "none" and not out["ok"] and "tmux" in out["message"]


@pytest.mark.parametrize("bad", ["a\"b", "x$(id)", "a:b", "v1.2", "tab\there", ""])
def test_a_bad_pane_name_is_refused(env, bad):
    e, log = env
    done, _ = monitor(e, "push", bad, "--text", "x")
    assert done.returncode == 2 and not log.exists()


def test_an_emoji_pane_name_is_accepted(env):
    e, log = env
    _, out = monitor(e, "push", "🔍 explorer", "--text", "x")
    assert out["ok"] and "-t agent-monitor:🔍 explorer" in log.read_text()


def test_kill_ends_the_session(env):
    e, log = env
    _, out = monitor(e, "kill")
    assert out["ok"] and log.read_text().strip() == "kill-session -t agent-monitor"
