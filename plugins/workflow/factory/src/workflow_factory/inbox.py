"""What waits for a person, across projects, and where we stopped.

Two sources, never merged into a state of their own:
  - the registered features: `factory.json` and the documents say which gate, question or failure
    waits for someone (`waiting_on`);
  - the interactive Claude sessions started with `session_settings` hooks: each one keeps a small
    file in `<state dir>/inbox/<session id>.json` with its last event (waiting, working, ended).
The file of a session is the contract; the screen of a terminal is never read.

Hook events (Claude Code, checked with `--settings`): `Notification` carries `message` and
`notification_type` (`permission_prompt`, `idle_prompt`, `elicitation_dialog`, ...), `Stop` marks the
end of a turn, `UserPromptSubmit` the start of one, `SessionEnd` the end of the session. All carry
`session_id` and `cwd`.
"""

from __future__ import annotations

import json
import os
import shlex
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import board, registry, state
from .models import Factory, NodeStatus

INBOX_DIR = "inbox"
STALE_AFTER_S = 24 * 3600  # a session file this old is ignored (the terminal is long gone)
MEMORY_FILE = "memory.md"

# notification_type -> what the person is asked to do
_REASONS = {
    "permission_prompt": "asks for a permission",
    "idle_prompt": "is idle, waiting for your input",
    "elicitation_dialog": "asks you a question",
    "elicitation_url_dialog": "asks you to open a link",
    "agent_needs_input": "needs your input",
}


@dataclass
class Item:
    """One thing that waits for a person."""

    kind: str  # gate | question | failure | session
    feature: str
    project: str
    what: str
    command: str = ""
    folder: str = ""
    pane: str = ""
    at: str = ""


# --- features ------------------------------------------------------------------------------

def waiting_on(folder: Path, factory: Factory) -> list[Item]:
    """What a person must do for this feature: decide a gate, answer, look at a failure."""
    repo = _project(folder)
    feature = factory.feature

    def item(kind: str, what: str, command: str) -> Item:
        return Item(kind, feature, repo, what, command, str(folder))

    out: list[Item] = []
    if factory.discovery:
        return out  # the person is working on the documents; the factory has nothing to ask yet
    gate = state.pending_gate(factory, folder)
    if gate:
        doc = state.GATE_DOCS.get(gate, f"{gate}.md")
        out.append(item("gate", f"gate {gate}: review {doc}",
                        f"wfactory review {folder}  (or approve {gate} / revise {gate})"))
    for s in factory.stages:
        if s.status is NodeStatus.NEEDS_HUMAN:
            out.append(item("question", f"stage {s.name} asks: {'; '.join(s.questions) or '?'}",
                            f"wfactory answer {folder} {s.name} --file <answers>"))
        elif s.status in (NodeStatus.FAILED, NodeStatus.BLOCKED) and s.attempts >= factory.policy.max_attempts:
            out.append(item("failure", f"stage {s.name} {s.status.value}: {s.error or 'see status'}",
                            f"wfactory reset {folder} {s.name}"))
    for n in factory.nodes:
        if n.status is NodeStatus.NEEDS_HUMAN:
            qs = "; ".join(n.handoff.questions) if n.handoff else ""
            out.append(item("question", f"unit {n.id} asks: {qs or '?'}",
                            f"wfactory answer {folder} {n.id} --file <answers>"))
        elif n.status in (NodeStatus.FAILED, NodeStatus.BLOCKED) and n.attempts >= factory.policy.max_attempts:
            out.append(item("failure", f"unit {n.id} {n.status.value} after {n.attempts} attempts",
                            f"wfactory reset {folder} {n.id}"))
    if board._verify_gate_pending(factory):
        out.append(item("gate", "gate verify: read artifacts/_verify/verify.md and conclude",
                        f"wfactory approve {folder} verify"))
    elif board._pr_gate_pending(factory):
        out.append(item("gate", f"gate pr: publish {factory.integration.branch}",
                        f"wfactory approve {folder} pr"))
    if factory.integration.status is NodeStatus.FAILED:
        out.append(item("failure", f"integration failed: {factory.integration.error or 'see status'}",
                        f"wfactory status {folder}"))
    return out


def _project(folder: Path) -> str:
    """Project root of a feature folder (`<project>/.specs/features/<name>`)."""
    parts = folder.parts
    if ".specs" in parts:
        return str(Path(*parts[: parts.index(".specs")]))
    return str(folder.parent)


def features() -> list[tuple[Path, Factory | None, str]]:
    """Registered features: folder, factory (None when unreadable or removed), error text."""
    out = []
    for e in registry.entries():
        folder = Path(e.folder)
        if not e.exists:
            continue
        try:
            out.append((folder, state.load(folder), ""))
        except Exception as exc:  # a broken factory.json must not hide the other features
            out.append((folder, None, f"{type(exc).__name__}: {exc}"))
    return out


# --- interactive sessions (hooks) ---------------------------------------------------------

def inbox_dir() -> Path:
    return registry.state_dir() / INBOX_DIR


def session_settings(feature: str, folder: Path, pane: str = "", python: str | None = None) -> dict[str, Any]:
    """The `--settings` object that makes an interactive session report to the inbox.

    Every hook runs `wfactory`'s own `inbox-event` command with the feature, folder and pane; the
    event itself arrives on stdin.
    """
    head = " ".join(shlex.quote(x) for x in [python or sys.executable, "-m", "workflow_factory.cli",
                                             "inbox-event", "--feature", feature,
                                             "--folder", str(folder), "--pane"])
    # `$TMUX_PANE` is for the shell that runs the hook to expand (the pane is only known at run time)
    base = f'{head} "$TMUX_PANE"' if pane == "$TMUX_PANE" else f"{head} {shlex.quote(pane)}"
    hook = [{"hooks": [{"type": "command", "command": base}]}]
    return {"hooks": {"Notification": hook, "Stop": hook, "UserPromptSubmit": hook, "SessionEnd": hook}}


def record_event(raw: str, *, feature: str, folder: str, pane: str = "") -> dict[str, Any] | None:
    """Turns one hook event (JSON on stdin) into the session's file. None: not an event we track."""
    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(event, dict):
        return None
    sid = str(event.get("session_id") or "")
    name = event.get("hook_event_name")
    if not sid or "/" in sid or name not in ("Notification", "Stop", "UserPromptSubmit", "SessionEnd"):
        return None
    if name == "Notification":
        kind = event.get("notification_type") or ""
        if kind in _REASONS or kind == "":
            status, reason = "waiting", _REASONS.get(kind, event.get("message") or "needs you")
        else:  # information only (auth done, quota resumed, ...): nobody has to act
            status, reason = "working", ""
    elif name == "Stop":
        status, reason = "waiting", "finished its turn"
    elif name == "UserPromptSubmit":
        status, reason = "working", ""
    else:
        status, reason = "ended", ""
    rec = {"session_id": sid, "feature": feature, "folder": folder, "pane": pane,
           "cwd": event.get("cwd", ""), "state": status, "reason": reason,
           "message": str(event.get("message") or event.get("last_assistant_message") or "")[:300],
           "event": name, "at": _now()}
    d = inbox_dir()
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f"{sid}.json.tmp"
    tmp.write_text(json.dumps(rec) + "\n")
    os.replace(tmp, d / f"{sid}.json")
    return rec


def sessions() -> list[dict[str, Any]]:
    """Session files, newest first; the stale ones are skipped."""
    out = []
    d = inbox_dir()
    if not d.is_dir():
        return out
    now = time.time()
    for p in d.glob("*.json"):
        try:
            rec = json.loads(p.read_text())
            if now - p.stat().st_mtime > STALE_AFTER_S:
                continue
        except (OSError, json.JSONDecodeError):
            continue
        out.append(rec)
    return sorted(out, key=lambda r: r.get("at", ""), reverse=True)


def session_items() -> list[Item]:
    """Live sessions that wait for the person (a session that ended or is working does not)."""
    return [Item("session", r.get("feature", ""), r.get("cwd", ""),
                 f"session {r.get('reason') or 'waits for you'}"
                 + (f": {r['message']}" if r.get("message") and r.get("event") == "Notification" else ""),
                 f"claude --resume {r['session_id']}  (cwd {r.get('cwd', '')})",
                 r.get("folder", ""), r.get("pane", ""), r.get("at", ""))
            for r in sessions() if r.get("state") == "waiting"]


def inbox() -> list[Item]:
    """Everything that waits for a person, questions and gates first."""
    items: list[Item] = []
    for folder, factory, _ in features():
        if factory is not None:
            items += waiting_on(folder, factory)
    order = {"question": 0, "gate": 1, "failure": 2, "session": 3}
    return sorted(items + session_items(), key=lambda i: (order.get(i.kind, 9), i.project, i.feature))


def render_inbox(items: list[Item]) -> str:
    if not items:
        return "nothing waits for you"
    lines = []
    for i in items:
        where = f"{i.project} · {i.feature}" if i.feature else i.project
        lines.append(f"[{i.kind}] {where}\n    {i.what}" + (f"\n    → {i.command}" if i.command else ""))
    return "\n".join(lines)


def inbox_json(items: list[Item]) -> str:
    return json.dumps([asdict(i) for i in items], indent=2, ensure_ascii=False)


# --- summary: where did we stop ----------------------------------------------------------------

def memory_tail(folder: Path, entries: int = 3, limit: int = 1200) -> str:
    """Last `entries` notes of `memory.md` (each starts at a `## ` heading); empty without file."""
    try:
        text = (folder / MEMORY_FILE).read_text()
    except OSError:
        return ""
    chunks = [c for c in text.split("\n## ") if c.strip()]
    if len(chunks) > 1:
        chunks = [chunks[0]] + [f"## {c}" for c in chunks[1:]]
    return "\n".join(chunks[-entries:]).strip()[-limit:]


def summarize(folder: Path, factory: Factory) -> dict[str, Any]:
    """Where a feature stands, from the same sources as `status`, plus what waits and the notes."""
    if factory.discovery:
        from . import discovery
        try:
            stamp = (folder / state.STATE_FILE).stat().st_mtime
            last = datetime.fromtimestamp(stamp, timezone.utc).isoformat(timespec="seconds")
        except OSError:
            last = ""
        return {"feature": factory.feature, "project": _project(folder), "folder": str(folder),
                "where": discovery.label(folder), "units_done": 0, "units_total": 0,
                "last_activity": last, "waiting": [], "notes": memory_tail(folder)}
    stage = next((s for s in factory.stages if s.status is not NodeStatus.DONE), None)
    gate = state.pending_gate(factory, folder)
    done = sum(1 for n in factory.nodes if n.status is NodeStatus.DONE)
    if factory.integration.pr_url:
        where = f"pull request {factory.integration.pr_url}"
    elif gate:
        where = f"at gate {gate}"
    elif stage:
        where = f"stage {stage.name} ({stage.status.value})"
    elif factory.nodes and done == len(factory.nodes):
        where = "units done; integration, verification or publishing pending"
    else:
        where = f"units {done}/{len(factory.nodes)}"
    try:
        stamp = (folder / state.STATE_FILE).stat().st_mtime
        last = datetime.fromtimestamp(stamp, timezone.utc).isoformat(timespec="seconds")
    except OSError:
        last = ""
    return {"feature": factory.feature, "project": _project(folder), "folder": str(folder),
            "where": where, "units_done": done, "units_total": len(factory.nodes),
            "last_activity": last, "waiting": [asdict(i) for i in waiting_on(folder, factory)],
            "notes": memory_tail(folder)}


def render_summary(s: dict[str, Any]) -> str:
    lines = [f"{s['feature']}  ({s['project']})",
             f"  where: {s['where']}" + (f"; units {s['units_done']}/{s['units_total']}"
                                          if s["units_total"] else ""),
             f"  last activity: {s['last_activity'] or 'unknown'}"]
    for w in s["waiting"]:
        lines.append(f"  waits: [{w['kind']}] {w['what']}")
    if s["notes"]:
        lines.append("  notes:")
        lines += [f"    {ln}" for ln in s["notes"].splitlines()]
    return "\n".join(lines)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
