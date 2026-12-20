"""Local dashboard: kanban board of every registered feature, with swimlanes.

Standard-library server, no dependencies. Listens on 127.0.0.1 by default and rejects an
unknown `Host` (DNS rebinding protection). Features are addressed by an opaque id
(`board.feature_key`), never by a path taken from the URL.

Three actions write: approving a gate (`pipeline.approve`), answering a unit or stage and
starting `wfactory run`, the last two in the background. All are POST and require the random
token created when the server starts, which only the page knows (header `X-WFactory-Token`:
another site cannot read it nor send the header without a CORS preflight the server never
answers), plus a local `Origin`. With `read_only` they are all turned off.
"""

from __future__ import annotations

import hmac
import json
import re
import secrets
import subprocess
import sys
import threading
import webbrowser
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import board, engine, heartbeat, pipeline, registry, state
from .models import Factory, NodeStatus

_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]"}


def _features() -> dict[str, registry.Entry]:
    return {board.feature_key(Path(e.folder)): e for e in registry.entries()}


def board_payload() -> dict[str, Any]:
    lanes = []
    for e in registry.entries():
        folder = Path(e.folder)
        try:
            lanes.append(board.feature_lane(folder, state.load(folder), e.repo))
        except FileNotFoundError:
            lanes.append(board.broken_lane(folder, e.repo, "factory.json no longer exists"))
        except (ValueError, OSError) as exc:
            lanes.append(board.broken_lane(folder, e.repo, f"factory.json is unreadable: {exc}"))
    return {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "columns": board.COLUMNS, "lanes": lanes}


def _tail(path: str | None, limit: int = 8000) -> str | None:
    if not path:
        return None
    p = Path(path)
    try:
        data = p.read_bytes()
    except OSError:
        return None
    return data[-limit:].decode("utf-8", errors="replace")


def card_payload(key: str, item: str) -> dict[str, Any] | None:
    entry = _features().get(key)
    if entry is None:
        return None
    folder = Path(entry.folder)
    factory = state.load(folder)
    if item.upper() == "PR":
        raw = factory.integration.model_dump(mode="json")
        tests = factory.integration.tests
    elif item.lower() in ("readiness", "spec", "plan"):
        raw = factory.stage(item).model_dump(mode="json")
        tests = []
    else:
        node = factory.node(item)
        raw = node.model_dump(mode="json")
        tests = node.tests
    return {
        "feature": factory.feature, "folder": str(folder), "item": item, "data": raw,
        "test_log_tail": _tail(tests[-1].log) if tests else None,
        "traces": sorted(board.trace_files(folder, factory, item)),
    }


def docs_payload(key: str) -> dict[str, Any] | None:
    entry = _features().get(key)
    if entry is None:
        return None
    folder = Path(entry.folder)
    return {"feature": folder.name, "docs": board.list_docs(folder)}


def doc_payload(key: str, rel: str) -> dict[str, Any] | None:
    entry = _features().get(key)
    if entry is None:
        return None
    return {"path": rel, "content": board.read_doc(Path(entry.folder), rel)}


def trace_payload(key: str, item: str, who: str, offset: int) -> dict[str, Any] | None:
    entry = _features().get(key)
    if entry is None:
        return None
    folder = Path(entry.folder)
    files = board.trace_files(folder, state.load(folder), item)
    path = files.get(who)
    if path is None:
        return {"events": [], "offset": 0, "exists": False}
    events, new_offset = board.read_trace(path, max(0, offset))
    return {"events": events, "offset": new_offset, "exists": True}


def _logo_svg() -> bytes:
    return resources.files("workflow_factory").joinpath("logo.svg").read_bytes()


def _index_html(token: str, read_only: bool) -> bytes:
    html = resources.files("workflow_factory").joinpath("dashboard.html").read_text()
    return (html.replace("__WF_TOKEN__", token)
                .replace("__WF_READ_ONLY__", "true" if read_only else "false")).encode()


class ActionError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _entry(key: str) -> registry.Entry:
    entry = _features().get(key)
    if entry is None:
        raise ActionError(HTTPStatus.NOT_FOUND, "unknown feature")
    return entry


def _approval_problem(factory: Factory, gate: str) -> str | None:
    """Why the gate cannot be approved now (same rules as `pipeline.approve`)."""
    if gate == "readiness":
        try:
            st = factory.stage("readiness")
        except KeyError:
            return "this feature has no readiness stage"
        return "readiness is running" if st.status is NodeStatus.RUNNING else None
    if gate in ("spec", "plan"):
        try:
            st = factory.stage(gate)
        except KeyError:
            return f"this feature has no {gate} stage"
        return None if st.status is NodeStatus.DONE else f"{gate} is not ready for approval yet"
    if gate == "verify":
        if factory.verification.status is not NodeStatus.DONE:
            return "the verification has not finished; there is nothing to conclude"
        return None
    if factory.integration.status is not NodeStatus.DONE:
        return "the integration has not finished; there is nothing to publish"
    if board._verify_gate_pending(factory):
        return "the feature verification is waiting for a decision; conclude it (approve verify) before the PR"
    return None


def approve_action(key: str, gate: str) -> dict[str, Any]:
    folder = Path(_entry(key).folder)
    if gate not in pipeline.APPROVABLE:
        raise ActionError(HTTPStatus.BAD_REQUEST, f"unknown gate: {gate}")
    problem = _approval_problem(state.load(folder), gate)
    if problem:
        raise ActionError(HTTPStatus.CONFLICT, problem)
    try:
        pipeline.approve(folder, gate)
    except engine.UnitError as exc:  # race with another process
        raise ActionError(HTTPStatus.CONFLICT, str(exc)) from exc
    return {"ok": True, "gate": gate, "message": f"gate {gate} approved"}


MAX_ANSWER_CHARS = 20_000


def _launch(folder: Path, args: list[str], log: Path) -> int:
    """Starts `wfactory <args>` detached from the server; returns the pid.

    No shell is involved: `args` goes to the process as a list.
    """
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("ab") as out:
        proc = subprocess.Popen(
            [sys.executable, "-m", "workflow_factory.cli", *args],
            cwd=str(folder), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
            start_new_session=True)  # survives Ctrl+C on the dashboard
    return proc.pid


def _log(folder: Path) -> Path:
    return folder / "artifacts" / "dashboard-run.log"


def run_action(key: str, launch=_launch) -> dict[str, Any]:
    entry = _entry(key)
    folder = Path(entry.folder)
    if not (folder / state.STATE_FILE).is_file():
        raise ActionError(HTTPStatus.NOT_FOUND, "factory.json no longer exists")
    live, info = heartbeat.liveness(folder)
    if live == "alive":
        raise ActionError(HTTPStatus.CONFLICT,
                          f"a process is already running this feature (pid {info.get('pid')})")
    log = _log(folder)
    pid = launch(folder, ["run", str(folder), "--wait-on-limit"], log)
    return {"ok": True, "pid": pid, "log": str(log),
            "message": f"wfactory run started (pid {pid}); output in {log}"}


def _answer_problem(factory: Factory, item: str) -> str | None:
    """Why `item` cannot be answered now (same rules as `wfactory answer`)."""
    try:
        target = (factory.stage(item) if item.lower() in ("readiness", "spec", "plan")
                  else factory.node(item))
    except KeyError:
        return f"unknown unit or stage: {item}"
    if target.status is not NodeStatus.NEEDS_HUMAN:
        return f"{item} is not waiting for an answer (status: {target.status.value})"
    if not target.session_id:
        return f"{item} has no session to resume; use `wfactory reset`"
    return None


def answer_action(key: str, item: str, text: str, then_run: bool,
                  launch=_launch) -> dict[str, Any]:
    """Saves the answers next to the artifacts and resumes the agent in the background."""
    folder = Path(_entry(key).folder)
    text = text.strip()
    if not text:
        raise ActionError(HTTPStatus.BAD_REQUEST, "the answers are empty")
    if len(text) > MAX_ANSWER_CHARS:
        raise ActionError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                          f"the answers are longer than {MAX_ANSWER_CHARS} characters")
    problem = _answer_problem(state.load(folder), item)
    if problem:
        raise ActionError(HTTPStatus.CONFLICT, problem)
    if then_run and heartbeat.liveness(folder)[0] == "alive":
        then_run = False  # the live run picks the feature up again by itself
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    answers = folder / "artifacts" / "answers" / f"{item.lower()}-{stamp}.md"
    answers.parent.mkdir(parents=True, exist_ok=True)
    answers.write_text(text + "\n")
    args = (["answer", str(folder), item, "--file", str(answers)]
            + (["--then-run", "--wait-on-limit"] if then_run else []))
    log = _log(folder)
    pid = launch(folder, args, log)
    what = "the agent resumes" + (" and the run continues" if then_run else "")
    return {"ok": True, "pid": pid, "log": str(log), "answers": str(answers), "then_run": then_run,
            "message": f"answers sent to {item}; {what} (pid {pid})"}


def _revise_problem(factory: Factory, folder: Path, stage: str) -> str | None:
    """Why `stage` cannot be revised now (same rules as `wfactory revise`)."""
    if stage not in ("readiness", "spec", "plan"):
        return f"only readiness, spec and plan can be revised (not {stage})"
    try:
        st = factory.stage(stage)
    except KeyError:
        return f"this feature has no {stage} stage"
    if st.status is not NodeStatus.DONE or st.provided or state.pending_gate(factory, folder) != stage:
        return f"{stage} is not waiting at its gate"
    if any(n.status is not NodeStatus.PENDING for n in factory.nodes):
        return "units already started; reset them before revising the plan"
    return None


def revise_action(key: str, stage: str, text: str, launch=_launch, resume: bool = False) -> dict[str, Any]:
    """Saves the feedback next to the artifacts and starts `wfactory revise` in the background."""
    folder = Path(_entry(key).folder)
    text = text.strip()
    if not text:
        raise ActionError(HTTPStatus.BAD_REQUEST, "say what to change: the feedback is empty")
    if len(text) > MAX_ANSWER_CHARS:
        raise ActionError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                          f"the feedback is longer than {MAX_ANSWER_CHARS} characters")
    problem = _revise_problem(state.load(folder), folder, stage)
    if problem:
        raise ActionError(HTTPStatus.CONFLICT, problem)
    if heartbeat.liveness(folder)[0] == "alive":
        raise ActionError(HTTPStatus.CONFLICT, "a process is running this feature; wait for it")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    feedback = folder / "artifacts" / "answers" / f"revise-{stage}-{stamp}.md"
    feedback.parent.mkdir(parents=True, exist_ok=True)
    feedback.write_text(text + "\n")
    log = _log(folder)
    pid = launch(folder, ["revise", str(folder), stage, "--file", str(feedback),
                          *(["--resume"] if resume else [])], log)
    return {"ok": True, "pid": pid, "log": str(log), "feedback": str(feedback),
            "message": f"changes sent to {stage}; the agent edits the document (pid {pid})"}


def fix_action(key: str, text: str, findings: list[str] | None = None, launch=_launch) -> dict[str, Any]:
    """Fixes the findings of the verification on the integration branch, in the background."""
    folder = Path(_entry(key).folder)
    text = text.strip()
    if len(text) > MAX_ANSWER_CHARS:
        raise ActionError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                          f"the feedback is longer than {MAX_ANSWER_CHARS} characters")
    factory = state.load(folder)
    problem = pipeline.fix_problem(factory, folder)
    if problem:
        raise ActionError(HTTPStatus.CONFLICT, problem)
    if not text and not findings and not (factory.verification.result and factory.verification.result.blocking):
        raise ActionError(HTTPStatus.BAD_REQUEST, "say what to fix, or pick findings: there is no critical or high one")
    if heartbeat.liveness(folder)[0] == "alive":
        raise ActionError(HTTPStatus.CONFLICT, "a process is running this feature; wait for it")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    feedback = folder / "artifacts" / "answers" / f"fix-{stamp}.md"
    feedback.parent.mkdir(parents=True, exist_ok=True)
    feedback.write_text(text + "\n")
    ids = [str(i) for i in (findings or []) if re.fullmatch(r"[A-Za-z0-9-]{1,20}", str(i))]
    log = _log(folder)
    pid = launch(folder, ["fix", str(folder), "--file", str(feedback),
                          *[x for i in ids for x in ("--finding", i)]], log)
    return {"ok": True, "pid": pid, "log": str(log), "feedback": str(feedback),
            "message": f"fixing on the integration branch (pid {pid}); then run to verify again"}


def act_action(key: str, stage: str, suggestion_id: str, launch=_launch) -> dict[str, Any]:
    """Takes a suggestion of a stage at its gate, in the background."""
    folder = Path(_entry(key).folder)
    try:
        _, sg = pipeline.suggestion(folder, stage, suggestion_id)
    except engine.UnitError as exc:
        raise ActionError(HTTPStatus.NOT_FOUND, str(exc)) from exc
    if sg.kind != "run":
        problem = _revise_problem(state.load(folder), folder, stage)
        if problem:
            raise ActionError(HTTPStatus.CONFLICT, problem)
    if heartbeat.liveness(folder)[0] == "alive":
        raise ActionError(HTTPStatus.CONFLICT, "a process is running this feature; wait for it")
    log = _log(folder)
    pid = launch(folder, ["act", str(folder), stage, suggestion_id], log)
    return {"ok": True, "pid": pid, "log": str(log),
            "message": f"{sg.label}: started (pid {pid})"}


class Handler(BaseHTTPRequestHandler):
    server_version = "wfactory-dashboard"

    def log_message(self, format: str, *args: Any) -> None:  # quiet
        pass

    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "script-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data: Any, status: int = HTTPStatus.OK) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False, default=str).encode(),
                   "application/json; charset=utf-8")

    def _host_ok(self) -> bool:
        if not getattr(self.server, "local_only", True):
            return True
        raw = self.headers.get("Host") or ""
        host = raw.split("]")[0] + "]" if raw.startswith("[") else raw.rsplit(":", 1)[0]
        return host in _LOCAL_HOSTS

    def do_GET(self) -> None:  # noqa: N802
        if not self._host_ok():
            self._json({"error": "host not allowed"}, HTTPStatus.FORBIDDEN)
            return
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path in ("/", "/index.html"):
                self._send(HTTPStatus.OK, _index_html(self.server.token, self.server.read_only),
                           "text/html; charset=utf-8")
            elif url.path in ("/favicon.svg", "/logo.svg"):
                self._send(HTTPStatus.OK, _logo_svg(), "image/svg+xml")
            elif url.path == "/favicon.ico":
                self._send(HTTPStatus.NO_CONTENT, b"", "image/x-icon")
            elif url.path == "/api/board":
                self._json(board_payload())
            elif url.path == "/api/card":
                data = card_payload(q.get("f", ""), q.get("id", ""))
                self._json(data if data else {"error": "unknown feature"},
                           HTTPStatus.OK if data else HTTPStatus.NOT_FOUND)
            elif url.path in ("/api/docs", "/api/doc"):
                data = (docs_payload(q.get("f", "")) if url.path == "/api/docs"
                        else doc_payload(q.get("f", ""), q.get("path", "")))
                self._json(data if data else {"error": "unknown feature"},
                           HTTPStatus.OK if data else HTTPStatus.NOT_FOUND)
            elif url.path == "/api/trace":
                try:
                    offset = int(q.get("offset", "0"))
                except ValueError:
                    offset = 0
                data = trace_payload(q.get("f", ""), q.get("id", ""), q.get("who", ""), offset)
                self._json(data if data else {"error": "unknown feature"},
                           HTTPStatus.OK if data else HTTPStatus.NOT_FOUND)
            else:
                self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
        except KeyError as exc:
            self._json({"error": f"unknown item: {exc.args[0] if exc.args else ''}"},
                       HTTPStatus.NOT_FOUND)
        except (FileNotFoundError, ValueError, OSError) as exc:
            self._json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)


    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if origin is None:  # browsers always send Origin on POST; local clients do not
            return True
        host = urlparse(origin).hostname or ""
        return (host in _LOCAL_HOSTS or f"[{host}]" in _LOCAL_HOSTS) or \
            not getattr(self.server, "local_only", True)

    def do_POST(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        try:
            if not self._host_ok() or not self._origin_ok():
                raise ActionError(HTTPStatus.FORBIDDEN, "origin not allowed")
            if self.server.read_only:
                raise ActionError(HTTPStatus.FORBIDDEN, "the dashboard is read-only")
            sent = self.headers.get("X-WFactory-Token", "")
            if not hmac.compare_digest(sent.encode(), self.server.token.encode()):
                raise ActionError(HTTPStatus.FORBIDDEN, "invalid token; reload the page")
            length = int(self.headers.get("Content-Length") or 0)
            if length > 4 * MAX_ANSWER_CHARS + 1_000:  # answers in UTF-8, plus the JSON around them
                raise ActionError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "request body too large")
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError as exc:
                raise ActionError(HTTPStatus.BAD_REQUEST, "invalid JSON") from exc
            if not isinstance(body, dict):
                raise ActionError(HTTPStatus.BAD_REQUEST, "invalid JSON")
            key = str(body.get("f", ""))
            if url.path == "/api/approve":
                self._json(approve_action(key, str(body.get("gate", "")).lower()))
            elif url.path == "/api/revise":
                self._json(revise_action(key, str(body.get("stage", "")).lower(),
                                         str(body.get("text", "")), self.server.launch,
                                         bool(body.get("resume"))))
            elif url.path == "/api/fix":
                fnd = body.get("findings")
                self._json(fix_action(key, str(body.get("text", "")),
                                      fnd if isinstance(fnd, list) else None, self.server.launch))
            elif url.path == "/api/action":
                self._json(act_action(key, str(body.get("stage", "")).lower(),
                                      str(body.get("id", "")), self.server.launch))
            elif url.path == "/api/run":
                self._json(run_action(key, self.server.launch))
            elif url.path == "/api/answer":
                self._json(answer_action(key, str(body.get("id", "")), str(body.get("text", "")),
                                         bool(body.get("then_run")), self.server.launch))
            else:
                raise ActionError(HTTPStatus.NOT_FOUND, "not found")
        except ActionError as exc:
            self._json({"error": str(exc)}, exc.status)
        except (FileNotFoundError, ValueError, OSError) as exc:
            self._json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)


def make_server(host: str = "127.0.0.1", port: int = 8765, *, read_only: bool = False,
                token: str | None = None, launch=_launch) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer((host, port), Handler)
    srv.daemon_threads = True
    srv.local_only = host in _LOCAL_HOSTS  # type: ignore[attr-defined]
    srv.read_only = read_only  # type: ignore[attr-defined]
    srv.token = token or secrets.token_urlsafe(32)  # type: ignore[attr-defined]
    srv.launch = launch  # type: ignore[attr-defined]
    return srv


def serve(host: str = "127.0.0.1", port: int = 8765, *, open_browser: bool = False,
          read_only: bool = False) -> None:
    srv = make_server(host, port, read_only=read_only)
    url = f"http://{'localhost' if host in _LOCAL_HOSTS else host}:{srv.server_address[1]}/"
    print(f"dashboard at {url} (Ctrl+C to quit)"
          + (" (read-only)" if read_only else " (answer, approve and resume run enabled)"))
    if open_browser:
        threading.Timer(0.3, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
