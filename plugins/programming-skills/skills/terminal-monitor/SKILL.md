---
name: terminal-monitor
description: >
  Utility skill for opening a named terminal pane (tmux or iTerm2) to monitor
  a background Agent-tool teammate or a plain Bash background task in real
  time. For agents (mode: agent), the pane is driven by pushing the native
  <teammate-message>/idle_notification events the orchestrator already
  receives — no output file involved. For plain Bash background tasks (mode:
  bash-task), the pane tails the task's real output_file. Call this skill
  before launching any Agent or Bash background task, passing mode, label,
  pane-name, and the relevant identifier as context. Detects terminal type
  once per session and reuses it across calls.
license: MIT
metadata:
  author: Wesley Egberto
  version: "2.1.0"
  domain: developer-experience
  scope: utility
  role: helper
  triggers: open pane, monitor agent, terminal pane, tmux pane, iterm pane, monitor teammate, agent pane, bash task pane
  related-skills: java-feature-development, react-feature-development, node-feature-development
---

# Terminal Monitor — Utility Skill

Opens a dedicated terminal pane (tmux or iTerm2) to let the user follow a
background Agent-tool teammate, or a plain Bash background task, in real
time.

**Two genuinely different mechanisms, two modes:**

- **`mode: agent`** — for teammates spawned via the `Agent` tool with a
  `name`. These do **not** write to any known output file and are **not**
  tracked under any `.team/<name>/` directory — they communicate
  exclusively through the native mailbox protocol, delivered to the
  orchestrator as `<teammate-message>` blocks and `idle_notification`
  events. The pane is driven by **pushing** those events into it (via
  `tmux send-keys` / iTerm2 `write text`) as they arrive — never by reading
  a file.
- **`mode: bash-task`** — for a plain `Bash(run_in_background: true)`
  command. This genuinely writes to a real `output_file`; there is no
  native message channel for it, so tailing that file is the correct (and
  only) approach here.

Do not try to use `mode: agent` for a raw Bash background task, or
`mode: bash-task` for an `Agent`-spawned teammate — neither will find
anything to read/push.

---

## Parameters (passed by the calling skill via context)

| Parameter | Required | Description |
|-----------|----------|-------------|
| `mode` | yes | `agent` or `bash-task` |
| `label` | yes | Header text displayed in the pane |
| `pane-name` | yes | Short name for the tab/window (no quotes, backslash, `$`, backtick, `:` or `.`; emoji and spaces are fine) |
| `agent-name` | if `mode: agent` | The exact `name` passed to `Agent(name: ...)` when spawning the teammate |
| `output-file` | if `mode: bash-task` | The `output_file` path returned by the Bash tool when the command was launched with `run_in_background: true` |

---

## Protocol

Every terminal operation is one call to `scripts/monitor.py` in this skill's folder (standard library only; run it with `python3`). It detects tmux or iTerm2 itself, encodes the text so quotes and accents are safe, and prints one JSON line (`terminal`, `ok`, `target`, `message`). With no tmux session and no iTerm2 it answers `terminal: none` and exits 0: tell the user **once** ("no tmux/iTerm2: agents run without panes; run Claude inside tmux or iTerm2 for live panes"), then skip the monitor calls for the rest of the session.

### Step 1 — Open the pane (before launching the agent or task)

```bash
# mode: agent: an idle shell, driven by the events you push (Step 2)
python3 <skill folder>/scripts/monitor.py open <pane-name> --label "<label>"

# mode: bash-task: the pane tails the task's real output file
python3 <skill folder>/scripts/monitor.py open <pane-name> --label "<label>" --tail <output-file>
```

In tmux it creates the `agent-monitor` session on first use (one window per pane) and says how to attach (`tmux attach -t agent-monitor`). Remember the mapping `<agent-name> → <pane-name>` for the conversation (kept in context, written to no file). Return to the caller right away: it launches the agent without waiting.

### Step 2 — Relay events (only `mode: agent`)

For every `<teammate-message teammate_id="<agent-name>">` or `{"type":"idle_notification","from":"<agent-name>"}` received for a monitored agent, push a short line **immediately**, for the whole life of the agent (not only at spawn):

```bash
python3 <skill folder>/scripts/monitor.py push <pane-name> --text "[<agent-name>] <summary or message excerpt>"
```

The pane is driven only by the native events the orchestrator already receives, never by polling or reading a file.

### Step 3 — Closing line (only `mode: agent`)

When the agent finishes (final idle notification, explicit stop, task completion):

```bash
python3 <skill folder>/scripts/monitor.py close <pane-name> --label "<label>"
```

It pushes `=== <label> finished ===` and leaves the pane open so the user can scroll back. To end the whole tmux session: `python3 <skill folder>/scripts/monitor.py kill`.

### Without `python3`

The script is a thin layer over `tmux new-session/new-window/send-keys` (AppleScript for iTerm2): open a window per pane with `tmux new-window -t agent-monitor -n <pane-name> "echo '=== <label> ==='; exec ${SHELL:-bash}"` and push lines with `tmux send-keys -t agent-monitor:<pane-name> "echo <base64 of the line> | base64 -d" Enter`. Always round-trip the text through base64.
