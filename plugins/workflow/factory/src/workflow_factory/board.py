"""Kanban board model of the dashboard: columns, cards and swimlanes (one per feature).

Pure functions over `Factory` + the heartbeat; the server only serializes the result.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from . import coverage, discovery, heartbeat, pipeline, prompts, state
from .models import Factory, Node, NodeStatus, Stage

COLUMNS: list[dict[str, str]] = [
    {"id": "backlog", "title": "Backlog", "hint": "dependencies not done yet"},
    {"id": "ready", "title": "Ready", "hint": "the next run can start it"},
    {"id": "running", "title": "Running", "hint": ""},
    {"id": "human", "title": "Waiting for you", "hint": "a question or an approval gate"},
    {"id": "blocked", "title": "Blocked", "hint": "criteria, test suite or review did not pass"},
    {"id": "failed", "title": "Failed", "hint": "agent error, timeout, git"},
    {"id": "done", "title": "Done", "hint": ""},
]

_STATUS_COLUMN = {
    NodeStatus.RUNNING: "running",
    NodeStatus.NEEDS_HUMAN: "human",
    NodeStatus.BLOCKED: "blocked",
    NodeStatus.FAILED: "failed",
    NodeStatus.DONE: "done",
}


def feature_key(folder: Path) -> str:
    """Stable, opaque id of the feature, used in URLs (never a path)."""
    return hashlib.sha1(str(folder.resolve()).encode()).hexdigest()[:12]


def _cmd(folder: Path, *args: str) -> str:
    return " ".join(["wfactory", *args[:1], str(folder), *args[1:]])


def _last_test(tests: list) -> dict | None:
    if not tests:
        return None
    t = tests[-1]
    return {"passed": t.passed, "command": t.command, "timed_out": t.timed_out,
            "exit_code": t.exit_code, "runs": len(tests)}


def _review(n: Node) -> dict | None:
    if not n.reviews:
        return None
    return {"approved": not n.reviews[-1].blocking, "rounds": len(n.reviews),
            "blocking": len(n.reviews[-1].blocking)}


def _node_card(factory: Factory, folder: Path, n: Node, done: set[str], live: str) -> dict[str, Any]:
    max_attempts = factory.policy.max_attempts
    if n.status is NodeStatus.PENDING:
        column = "ready" if set(n.depends_on) <= done else "backlog"
    else:
        column = _STATUS_COLUMN[n.status]
    reason = n.error
    action = None
    flags: list[str] = []
    if n.status is NodeStatus.NEEDS_HUMAN:
        qs = n.handoff.questions if n.handoff else []
        reason = reason or ("; ".join(qs) if qs else "the agent needs a decision")
        action = _cmd(folder, "answer", n.id, '"<answers>"')
    elif n.status in (NodeStatus.BLOCKED, NodeStatus.FAILED):
        if n.handoff and n.handoff.criteria_unmet and not reason:
            reason = "unmet criterion: " + "; ".join(coverage.describe(folder, n.handoff.criteria_unmet))
        if n.tests and not n.tests[-1].passed and not reason:
            reason = f"failing test suite: `{n.tests[-1].command}`"
        if n.attempts >= max_attempts:
            flags.append("exhausted")
            action = _cmd(folder, "reset", n.id)
        else:
            flags.append("retry")
            action = _cmd(folder, "run")
    elif n.status is NodeStatus.RUNNING and live != "alive":
        flags.append("stale")
        reason = reason or "marked as running, but no process is running (crash?)"
        action = _cmd(folder, "reset", n.id)
    files = trace_files(folder, factory, n.id)
    return {
        "id": n.id, "type": n.kind, "title": n.title, "stack": n.stack, "status": n.status.value,
        "phase": n.phase if n.status is NodeStatus.RUNNING else None,
        "column": column, "depends_on": n.depends_on,
        "waiting_on": [d for d in n.depends_on if d not in done],
        "attempts": n.attempts, "max_attempts": max_attempts, "cost_usd": round(n.cost_usd, 4),
        "started_at": n.started_at, "finished_at": n.finished_at,
        "reason": reason, "action": action, "flags": flags,
        "tests": _last_test(n.tests), "review": _review(n),
        "has_trace": bool(files), "cost_breakdown": cost_breakdown(files), "approve": None,
        "answer": n.status is NodeStatus.NEEDS_HUMAN and bool(n.session_id),
    }


def _stage_card(factory: Factory, folder: Path, s: Stage, prev_done: bool, gate: str | None,
                live: str) -> dict[str, Any]:
    reason, action, flags = s.error, None, []
    approve = None
    if s.provided:
        column = "done"
        flags.append("provided")
    elif s.status is NodeStatus.DONE and s.name == gate:
        column = "human"
        reason = f"{state.GATE_DOCS.get(s.name, s.name + '.md')} is ready; waiting for approval"
        action = _cmd(folder, "approve", s.name)
        approve = s.name
        flags.append("gate")
    elif s.status is NodeStatus.PENDING:
        column = "ready" if prev_done else "backlog"
    else:
        column = _STATUS_COLUMN[s.status]
    if s.status is NodeStatus.NEEDS_HUMAN:
        reason = reason or "; ".join(s.questions) or "waiting for answers"
        action = _cmd(folder, "answer", s.name, '"<answers>"')
        if s.name == "readiness":
            approve = "readiness"  # treat the PRD as mature without answering
    elif s.status in (NodeStatus.BLOCKED, NodeStatus.FAILED):
        exhausted = s.attempts >= factory.policy.max_attempts
        flags.append("exhausted" if exhausted else "retry")
        action = _cmd(folder, "reset" if exhausted else "run", *([s.name] if exhausted else []))
    elif s.status is NodeStatus.RUNNING and live != "alive":
        flags.append("stale")
        reason = reason or "marked as running, but no process is running (crash?)"
        action = _cmd(folder, "reset", s.name)
    files = trace_files(folder, factory, s.name)
    return {
        "id": s.name, "type": "stage", "title": {"readiness": "PRD readiness",
                                                 "spec": "Spec", "plan": "Plan"}[s.name],
        "stack": None, "status": s.status.value, "column": column, "depends_on": [],
        "waiting_on": [], "attempts": s.attempts, "max_attempts": factory.policy.max_attempts,
        "cost_usd": round(s.cost_usd, 4), "started_at": None, "finished_at": None,
        "reason": reason, "action": action, "flags": flags, "tests": None, "review": None,
        "has_trace": bool(files), "cost_breakdown": cost_breakdown(files), "approve": approve,
        "answer": s.status is NodeStatus.NEEDS_HUMAN and bool(s.session_id),
        # at its gate the document can also be revised: the person asks, the stage edits it
        "revise": s.name if (s.status is NodeStatus.DONE and s.name == gate and not s.provided) else None,
        "revisions": len(s.revisions),
        "suggestions": ([sg.model_dump(exclude_none=True) for sg in s.suggestions]
                        if s.name == gate and s.status is NodeStatus.DONE else []),
    }


def _verify_gate_pending(factory: Factory) -> bool:
    """The feature verification finished and waits for the decision to conclude (comes before `pr`)."""
    v = factory.verification
    return (v.status is NodeStatus.DONE and v.result is not None
            and "verify" in factory.policy.active_gates() and "verify" not in factory.approvals)


def _pr_gate_pending(factory: Factory) -> bool:
    i = factory.integration
    return (i.status is NodeStatus.DONE and bool(i.branch) and not i.pr_url and not i.cleaned
            and factory.policy.open_pr and "pr" in factory.policy.active_gates()
            and "pr" not in factory.approvals and not _verify_gate_pending(factory))


def _integration_card(factory: Factory, folder: Path, all_done: bool, live: str) -> dict[str, Any]:
    i = factory.integration
    reason, action, flags, approve = i.error, None, [], None
    if i.status is NodeStatus.PENDING:
        column = "ready" if all_done else "backlog"
    elif i.status is NodeStatus.DONE and _verify_gate_pending(factory):
        column = "human"
        reason = (f"feature verification finished ({factory.verification.result.assessment.replace('_', ' ')}); "
                  f"read the report and conclude it before the PR ({factory.verification.report or 'verify.md'})")
        action = _cmd(folder, "approve", "verify")
        flags.append("gate")
        approve = "verify"
    elif _pr_gate_pending(factory):
        column = "human"
        reason = f"branch `{i.branch}` is ready; waiting for approval to publish it and open the PR"
        action = _cmd(folder, "approve", "pr")
        flags.append("gate")
        approve = "pr"
    else:
        column = _STATUS_COLUMN[i.status]
    if i.status is NodeStatus.RUNNING and live != "alive":
        flags.append("stale")
    if i.status is NodeStatus.DONE and i.pr_error and not i.pr_url:
        reason = f"PR: {i.pr_error}"
    return {
        "id": "PR", "type": "integration", "title": "Integration and pull request", "stack": None,
        "status": i.status.value, "column": column, "depends_on": [],
        "waiting_on": [n.id for n in factory.nodes if n.status is not NodeStatus.DONE], "attempts": 0, "max_attempts": 0, "cost_usd": 0.0,
        "started_at": None, "finished_at": None, "reason": reason, "action": action,
        "flags": flags, "tests": _last_test(i.tests), "review": None, "has_trace": False,
        "pr_url": i.pr_url, "branch": i.branch, "approve": approve, "answer": False,
        "fix": _fix_offer(factory, folder) if approve == "verify" else None,
    }


def _fix_offer(factory: Factory, folder: Path) -> dict[str, Any] | None:
    """At the verify gate: the findings can be fixed on the integration branch (`wfactory fix`)."""
    try:
        if pipeline.fix_problem(factory, folder) is not None:
            return None
    except (OSError, ValueError):
        return None
    v, r = factory.verification, factory.verification.result
    return {"round": v.fix_rounds + 1, "max": factory.policy.max_verify_fix_rounds,
            "findings": [{"id": f.id, "severity": f.severity, "description": f.description,
                          "file": f.file, "line": f.line} for f in (r.findings if r else [])],
            "blocking": [f.id for f in (r.blocking if r else [])]}


def _discovery_card(folder: Path, step: discovery.Step, current: bool) -> dict[str, Any]:
    """PRD, spec or plan of a feature in discovery: its state comes from the document."""
    if step.state == "approved":
        column, status, reason, action = "done", "done", "", None
    elif step.state == "draft":
        column, status = "human", "needs_human"
        ids = [s[0] for s in discovery.STEPS]
        after = discovery.STEPS[ids.index(step.id) + 1][3] if step.id != ids[-1] else None
        reason = f"{step.doc} is a draft: review it, comment on it, then approve it (`status: approved`)"
        action = f"{after} {folder}" if after else f"wfactory init {folder}"
    else:
        column, status = ("ready", "pending") if current else ("backlog", "pending")
        reason = f"{step.doc} is being written" if current else ""
        action = f"{step.skill} {folder}" if current else None
    return {
        "id": step.id, "type": "stage", "title": step.title, "stack": None, "status": status,
        "column": column, "depends_on": [], "waiting_on": [], "attempts": 0, "max_attempts": 0,
        "cost_usd": 0.0, "started_at": None, "finished_at": None, "reason": reason, "action": action,
        "flags": ["discovery"], "tests": None, "review": None, "has_trace": False, "cost_breakdown": [],
        "approve": None, "answer": False, "revise": None, "revisions": 0, "suggestions": [],
    }


def discovery_lane(folder: Path, factory: Factory, repo: str) -> dict[str, Any]:
    """Swimlane of a feature in discovery: PRD, spec and plan, with the phase being built."""
    current = discovery.phase(folder)
    cards, found = [], False
    for step in discovery.steps(folder):
        is_current = not found and step.state != "approved"
        found = found or is_current
        cards.append(_discovery_card(folder, step, is_current))
    docs = list_docs(folder)
    for card in cards:
        card["docs"] = card_docs(folder, factory, card["id"], docs)
    return {
        "key": feature_key(folder), "feature": factory.feature, "folder": str(folder),
        "repo": repo, "project": Path(repo).name, "base_branch": None, "run_state": "discovery",
        "process": None, "gate": None, "autonomy": None, "cost_usd": 0.0, "cost_breakdown": [],
        "units_done": 0, "units_total": 0, "pr_url": None, "cards": cards, "error": None,
        "docs": len(docs), "can_run": False,
        "discovery": {"phase": current, "label": discovery.label(folder),
                      "next": f"wfactory init {folder}" if current == "ready" else None},
    }


def feature_lane(folder: Path, factory: Factory, repo: str) -> dict[str, Any]:
    """One swimlane: the feature summary and all its cards."""
    if factory.discovery:
        return discovery_lane(folder, factory, repo)
    live, info = heartbeat.liveness(folder)
    gate = state.pending_gate(factory, folder)
    cards: list[dict[str, Any]] = []
    prev_done = True
    for s in factory.stages:
        cards.append(_stage_card(factory, folder, s, prev_done, gate, live))
        prev_done = prev_done and s.status is NodeStatus.DONE and s.name != gate
    done = {n.id for n in factory.nodes if n.status is NodeStatus.DONE}
    for n in factory.nodes:
        card = _node_card(factory, folder, n, done, live)
        if not prev_done and card["column"] == "ready":
            card["column"] = "backlog"  # earlier stages still open
        cards.append(card)
    all_done = bool(factory.nodes) and len(done) == len(factory.nodes)
    if factory.nodes:
        cards.append(_integration_card(factory, folder, all_done, live))
    docs = list_docs(folder)
    for card in cards:
        card["docs"] = card_docs(folder, factory, card["id"], docs)
    if _verify_gate_pending(factory):
        gate = "verify"
    elif _pr_gate_pending(factory):
        gate = "pr"
    cost = lane_cost(factory, cards)
    running = any(c["status"] == "running" for c in cards)
    if live == "alive":
        run_state = "running"
    elif live == "dead" or running:
        run_state = "dead"
    elif all_done and factory.integration.status is NodeStatus.DONE and not gate:
        run_state = "complete"
    elif gate:
        run_state = "gate"
    elif any(c["column"] in ("human", "blocked", "failed") for c in cards):
        run_state = "attention"
    else:
        run_state = "idle"
    return {
        "key": feature_key(folder), "feature": factory.feature, "folder": str(folder),
        "repo": repo, "project": Path(repo).name, "base_branch": factory.base_branch,
        "run_state": run_state, "process": info, "gate": gate,
        "autonomy": factory.policy.autonomy.value, **cost,
        "units_done": len(done), "units_total": len(factory.nodes),
        "pr_url": factory.integration.pr_url, "cards": cards, "error": None, "docs": len(docs),
        # `wfactory run` can be started: no live process and something left to do
        "can_run": live != "alive" and run_state not in ("complete",),
    }


def broken_lane(folder: Path, repo: str, error: str) -> dict[str, Any]:
    """Swimlane of a registered feature whose factory.json is gone or could not be read."""
    return {
        "key": feature_key(folder), "feature": folder.name, "folder": str(folder), "repo": repo,
        "project": Path(repo).name, "base_branch": None, "run_state": "orphan", "process": None,
        "gate": None, "autonomy": None, "cost_usd": 0.0, "cost_breakdown": [],
        "units_done": 0, "units_total": 0,
        "pr_url": None, "cards": [], "error": error, "can_run": False, "docs": 0,
    }


# --------------------------------------------------------------------------- documents

# Reading order of the feature documents (the ones not listed here come after, by name).
_DOC_ORDER = ["prd.md", "source.md", "spec.md", "architecture.md", "codebase-analysis.md",
              "plan.md", "implementation-status.md"]
_STAGE_DOCS = {"readiness": ["prd.md", "source.md"],
               "spec": ["spec.md", "architecture.md", "codebase-analysis.md"], "plan": ["plan.md"]}
MAX_DOC_BYTES = 2_000_000


def list_docs(folder: Path) -> list[str]:
    """Markdown files of the feature, relative to its folder: the top-level ones and the units' ones in artifacts/."""
    folder = folder.resolve()
    top = sorted((p.name for p in folder.glob("*.md") if p.is_file() and not p.is_symlink()),
                 key=lambda n: (_DOC_ORDER.index(n) if n in _DOC_ORDER else len(_DOC_ORDER), n))
    art = folder / "artifacts"
    nested = sorted(str(p.relative_to(folder)) for p in art.glob("**/*.md")
                    if p.is_file() and not p.is_symlink()) if art.is_dir() else []
    return top + nested


def card_docs(folder: Path, factory: Factory, item: str, all_docs: list[str]) -> list[str]:
    """Documents linked to a card: the stage's, the unit's or the integration tracker."""
    key = item.lower()
    if key in _STAGE_DOCS:
        return [d for d in _STAGE_DOCS[key] if d in all_docs]
    if item.upper() == "PR":
        return [d for d in ("artifacts/_verify/verify.md", "implementation-status.md") if d in all_docs]
    try:
        prefix = str(prompts.artifacts_dir(folder, factory.node(item)).relative_to(folder)) + "/"
    except (KeyError, ValueError):
        return []
    return [d for d in all_docs if d.startswith(prefix)]


def read_doc(folder: Path, rel: str) -> str:
    """Content of a listed document; any other path is refused."""
    if rel not in list_docs(folder):
        raise KeyError(rel)
    path = folder.resolve() / rel
    data = path.read_bytes()[:MAX_DOC_BYTES]
    return data.decode("utf-8", errors="replace")


# --------------------------------------------------------------------------- trace


def trace_files(folder: Path, factory: Factory, item: str) -> dict[str, Path]:
    """Traces that exist for a unit (implementer, reviewer) or a stage."""
    stage = item.lower()
    if stage in ("readiness", "spec", "plan"):
        candidates = {stage: folder / "artifacts" / "_stages" / f"{stage}-trace.jsonl"}
    else:
        try:
            art = prompts.artifacts_dir(folder, factory.node(item))
        except KeyError:
            return {}
        candidates = {"implementer": art / "trace.jsonl", "reviewer": art / "review-trace.jsonl"}
    return {who: p for who, p in candidates.items() if p.is_file()}


_USAGE_FIELDS = (("input", "input_tokens"), ("cache_write", "cache_creation_input_tokens"),
                 ("cache_read", "cache_read_input_tokens"), ("output", "output_tokens"))
# path -> (mtime_ns, size, runs): the dashboard polls, and a finished trace never changes
_RUNS_CACHE: dict[Path, tuple[int, int, list[dict[str, Any]]]] = {}


def _result_run(rec: dict[str, Any]) -> dict[str, Any] | None:
    """The cost, turns and tokens of one agent run, from its result record (either trace format)."""
    if rec.get("v") == 1 and rec.get("kind") == "result":
        turns, cost, usage = rec.get("turns"), rec.get("cost_usd"), rec.get("usage")
    elif rec.get("type") == "ResultMessage":
        data = rec.get("data") or {}
        turns, cost, usage = data.get("num_turns"), data.get("total_cost_usd"), data.get("usage")
    else:
        return None
    tokens = ({name: int(usage.get(key) or 0) for name, key in _USAGE_FIELDS}
              if isinstance(usage, dict) and usage else None)  # None: the adapter reports no usage
    return {"turns": int(turns or 0), "cost_usd": float(cost or 0.0), "tokens": tokens}


def _runs(path: Path) -> list[dict[str, Any]]:
    """The agent runs recorded in a trace, in order (one result record per run)."""
    try:
        st = path.stat()
    except OSError:
        return []
    hit = _RUNS_CACHE.get(path)
    if hit and hit[:2] == (st.st_mtime_ns, st.st_size):
        return hit[2]
    runs: list[dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8", errors="replace") as f:
            for ln in f:
                if "ResultMessage" not in ln and '"result"' not in ln:  # skip parsing the rest
                    continue
                try:
                    rec = json.loads(ln)
                except json.JSONDecodeError:
                    continue
                if isinstance(rec, dict) and (run := _result_run(rec)):
                    runs.append(run)
    except OSError:
        return []
    _RUNS_CACHE[path] = (st.st_mtime_ns, st.st_size, runs)
    return runs


def _group(label: str, runs: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not runs:
        return None
    with_usage = [r["tokens"] for r in runs if r["tokens"]]
    return {"label": label, "runs": len(runs), "turns": sum(r["turns"] for r in runs),
            "cost_usd": round(sum(r["cost_usd"] for r in runs), 4),
            "tokens": ({name: sum(t[name] for t in with_usage) for name, _ in _USAGE_FIELDS}
                       if with_usage else None)}


STAGES_LABEL = "Stages (PRD readiness, spec, plan)"
VERIFY_LABEL = "Feature verification"


def merge_groups(groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Adds up the cost groups of several cards by label (order of first appearance)."""
    merged: dict[str, dict[str, Any]] = {}
    for g in groups:
        m = merged.setdefault(g["label"], {"label": g["label"], "runs": 0, "turns": 0, "cost_usd": 0.0,
                                           "tokens": None})
        m["runs"] += g["runs"]
        m["turns"] += g["turns"]
        m["cost_usd"] = round(m["cost_usd"] + g["cost_usd"], 4)
        if g["tokens"]:
            m["tokens"] = {k: (m["tokens"] or {}).get(k, 0) + v for k, v in g["tokens"].items()}
    return list(merged.values())


def lane_cost(factory: Factory, cards: list[dict[str, Any]]) -> dict[str, Any]:
    """The whole development's cost: the total and where it went by kind of run (every unit, stage
    and the feature verification)."""
    groups: list[dict[str, Any]] = []
    for c in cards:
        for g in c.get("cost_breakdown") or []:
            groups.append({**g, "label": STAGES_LABEL} if c["type"] == "stage" else g)
    v = factory.verification
    verify_group = _group(VERIFY_LABEL, _runs(Path(v.trace))) if v.trace else None
    if verify_group:
        groups.append(verify_group)
    total = (sum(n.cost_usd for n in factory.nodes) + sum(s.cost_usd for s in factory.stages)
             + v.cost_usd)
    return {"cost_usd": round(total, 4), "cost_breakdown": merge_groups(groups)}


def cost_breakdown(files: dict[str, Path]) -> list[dict[str, Any]]:
    """Where a card's cost went, from its traces: the implementer's first run, the later runs
    of the same trace (fix rounds and retries), the reviewer, or a stage's runs. Read from the
    files, so it also covers runs made before the factory recorded usage."""
    groups: list[dict[str, Any] | None] = []
    for who, path in files.items():
        runs = _runs(path)
        if who == "implementer":
            groups += [_group("Implementer, first run", runs[:1]),
                       _group("Implementer, later runs (fixes, retries)", runs[1:])]
        elif who == "reviewer":
            groups.append(_group("Reviewer", runs))
        else:
            groups.append(_group("Agent runs", runs))
    return [g for g in groups if g]


def _clip(text: Any, limit: int = 600) -> str:
    s = text if isinstance(text, str) else json.dumps(text, ensure_ascii=False, default=str)
    return s if len(s) <= limit else s[:limit] + f"… (+{len(s) - limit})"


def _blocks(content: Any) -> list[dict[str, Any]]:
    if isinstance(content, str):
        return [{"kind": "text", "text": _clip(content)}]
    out = []
    for b in content or []:
        if not isinstance(b, dict):
            continue
        if "thinking" in b:
            out.append({"kind": "thinking", "text": _clip(b["thinking"], 400)})
        elif "tool_use_id" in b:
            out.append({"kind": "tool_result", "error": bool(b.get("is_error")),
                        "text": _clip(b.get("content"), 400)})
        elif "name" in b and "input" in b:
            out.append({"kind": "tool_use", "tool": b["name"], "text": _clip(b["input"], 400)})
        elif "text" in b:
            out.append({"kind": "text", "text": _clip(b["text"])})
    return out


def summarize_trace_line(line: str) -> dict[str, Any] | None:
    """One trace.jsonl line as a compact event for the page."""
    try:
        rec = json.loads(line)
    except json.JSONDecodeError:
        return None
    if rec.get("v") == 1:  # normalized trace, written by every adapter (agents/trace.py)
        return _summarize_v1(rec)
    kind, data, ts = rec.get("type", "?"), rec.get("data") or {}, rec.get("ts")
    if kind == "AssistantMessage":
        return {"ts": ts, "role": "assistant", "blocks": _blocks(data.get("content"))}
    if kind == "UserMessage":
        return {"ts": ts, "role": "user", "blocks": _blocks(data.get("content"))}
    if kind == "ResultMessage":
        cost = data.get("total_cost_usd")
        text = f"end: {data.get('subtype', '')}, {data.get('num_turns', '?')} turns"
        if cost is not None:
            text += f", ${cost:.2f}"
        return {"ts": ts, "role": "result", "error": bool(data.get("is_error")),
                "blocks": [{"kind": "text", "text": text}]}
    if "RateLimit" in kind and (data.get("rate_limit_info") or {}).get("status") == "rejected":
        return {"ts": ts, "role": "system", "blocks": [{"kind": "text", "text": "usage limit reached"}]}
    return None  # SystemMessage, usage warnings and the like: noise for the page


def _summarize_v1(rec: dict[str, Any]) -> dict[str, Any] | None:
    kind, ts = rec.get("kind"), rec.get("ts")
    if kind in ("assistant", "user"):
        blocks = []
        for b in rec.get("blocks") or []:
            k = b.get("kind")
            if k == "text":
                blocks.append({"kind": "text", "text": _clip(b.get("text", ""))})
            elif k == "thinking":
                blocks.append({"kind": "thinking", "text": _clip(b.get("text", ""), 400)})
            elif k == "tool_use":
                blocks.append({"kind": "tool_use", "tool": b.get("tool"),
                               "text": _clip(b.get("input"), 400)})
            elif k == "tool_result":
                blocks.append({"kind": "tool_result", "error": bool(b.get("error")),
                               "text": _clip(b.get("content"), 400)})
        return {"ts": ts, "role": kind, "blocks": blocks}
    if kind == "result":
        cost = rec.get("cost_usd")
        text = f"end: {rec.get('subtype', '')}, {rec.get('turns', '?')} turns"
        if cost is not None:
            text += f", ${cost:.2f}"
        return {"ts": ts, "role": "result", "error": bool(rec.get("is_error")),
                "blocks": [{"kind": "text", "text": text}]}
    if kind == "rate_limit" and rec.get("status") == "rejected":
        return {"ts": ts, "role": "system", "blocks": [{"kind": "text", "text": "usage limit reached"}]}
    return None


def read_trace(path: Path, offset: int, *, max_bytes: int = 256_000) -> tuple[list[dict], int]:
    """New events from `offset` (in bytes). Only consumes complete lines."""
    size = path.stat().st_size
    if offset > size:  # file truncated or recreated
        offset = 0
    if offset == 0 and size > max_bytes:  # first read of a long trace: only the end
        offset = size - max_bytes
        skip_partial = True
    else:
        skip_partial = False
    with path.open("rb") as f:
        f.seek(offset)
        chunk = f.read(max_bytes)
    end = chunk.rfind(b"\n")
    if end < 0:
        return [], offset
    body = chunk[: end + 1]
    lines = body.decode("utf-8", errors="replace").splitlines()
    if skip_partial and lines:
        lines = lines[1:]
    events = [e for e in (summarize_trace_line(ln) for ln in lines if ln.strip()) if e]
    return events, offset + len(body)
