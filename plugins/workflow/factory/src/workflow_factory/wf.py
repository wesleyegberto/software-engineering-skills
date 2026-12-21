"""`wfc`: one terminal for discovery, specification and the factory.

    wf                      starts the conductor (the `factory-conductor` agent) in tmux, in this directory
    wfc idea <name> ...      puts a raw idea in .specs/features/<date>-<slug>/source.md, byte for byte
    wfc pane <folder> ...    opens a real `claude` session in a tmux pane, in the project, for the
                            interactive discovery (`/workflow-explore-idea`), and reopens it if it dies
    wfc dashboard            opens the dashboard (`wfactory dashboard`) in a tmux tab named `dashboard`
    wfc --dashboard          starts the conductor (tab `conductor`) and the dashboard (tab `dashboard`)

Large input never goes through a command line or the model: `wfc idea` copies the clipboard, a file
or stdin with a script. The panes report back through the hooks of `inbox.py`; the signal that a
discovery is done is a file (`prd.md` with `status: draft`), never the screen.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import unicodedata
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import artifacts, inbox, registry, state, worktree

AGENT = "workflow:factory-conductor"
DEFAULT_COMMAND = "/workflow-explore-idea"
SESSION = "wfc"
DEFAULT_PORT = 8765
CONDUCTOR_TAB = "conductor"
DASHBOARD_TAB = "dashboard"

Tmux = Callable[[list[str]], str]


class WfError(Exception):
    """A problem the person can fix; printed as `error: ...`, exit 2."""


# --- idea: the raw text of the idea, as a file ---------------------------------------------

def slug(text: str) -> str:
    """kebab-case, ASCII, at most 48 characters."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    out = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:48].strip("-")
    if not out:
        raise WfError(f"cannot make a folder name from {text!r}; use letters or digits")
    return out


def project_root(start: Path) -> Path:
    """Git top level of `start`, or `start` itself outside a repository."""
    done = subprocess.run(["git", "-C", str(start), "rev-parse", "--show-toplevel"],
                          capture_output=True, text=True)
    return Path(done.stdout.strip()) if done.returncode == 0 and done.stdout.strip() else start


def clipboard_bytes() -> bytes:
    for cmd in (["pbpaste"], ["wl-paste", "--no-newline"], ["xclip", "-selection", "clipboard", "-o"]):
        if shutil.which(cmd[0]):
            done = subprocess.run(cmd, capture_output=True)
            if done.returncode == 0:
                return done.stdout
    raise WfError("no clipboard tool found (pbpaste, wl-paste or xclip); use --file or --stdin instead")


def ensure_discovery(folder: Path, project: Path) -> bool:
    """Puts a feature folder on the dashboard in `discovery`: a `factory.json` that only says so
    (`wfactory init` replaces it) and an entry in the registry. A folder that already has a
    `factory.json` is left alone. True when the file was created."""
    created = state.init_discovery(folder)
    if created:
        try:  # run state stays out of git, as `wfactory init` does
            if worktree.toplevel(project) is not None:
                from . import pipeline
                pipeline.exclude_run_state(folder, project)
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    try:
        registry.register(folder, project)
    except OSError as exc:
        print(f"warning: could not register the feature for the dashboard: {exc}", file=sys.stderr)
    return created


def create_idea(project: Path, name: str, data: bytes, *, today: str | None = None,
                force: bool = False) -> Path:
    """Writes `source.md` of a new feature folder and returns the folder. The bytes are not touched.

    The feature is also registered in `discovery` so it shows on the dashboard from the start."""
    if not data.strip():
        raise WfError("the idea is empty")
    day = today or datetime.now().strftime("%Y-%m-%d")
    folder = project / ".specs" / "features" / f"{day}-{slug(name)}"
    source = folder / "source.md"
    if source.exists() and not force:
        raise WfError(f"{source} already exists; use --force to replace it, or pick another name")
    folder.mkdir(parents=True, exist_ok=True)
    source.write_bytes(data)
    ensure_discovery(folder, project)
    return folder


# --- discovery state: files, not screens -------------------------------------------------------

def discovery_state(folder: Path) -> str:
    """`none` (no source or PRD), `exploring` (source.md, no PRD yet), `prd-draft` (the discovery is
    done: prd.md waits for review), `prd-approved` (prd.md approved, or later documents exist)."""
    prd = folder / "prd.md"
    if prd.exists():
        later = any((folder / n).exists() for n in ("spec.md", "plan.md")) or (
            (folder / state.STATE_FILE).exists() and not state.is_discovery(folder))
        return "prd-approved" if later or artifacts.read_status(prd) == "approved" else "prd-draft"
    return "exploring" if (folder / "source.md").exists() else "none"


# --- panes ----------------------------------------------------------------------------------------

def panes_dir() -> Path:
    return registry.state_dir() / "panes"


def _record_path(folder: Path) -> Path:
    return panes_dir() / (hashlib.sha1(str(folder.resolve()).encode()).hexdigest()[:12] + ".json")


def read_record(folder: Path) -> dict[str, Any] | None:
    try:
        return json.loads(_record_path(folder).read_text())
    except (OSError, json.JSONDecodeError):
        return None


def write_record(folder: Path, rec: dict[str, Any]) -> None:
    path = _record_path(folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(rec, indent=2) + "\n")
    os.replace(tmp, path)


def claude_argv(folder: Path, *, session_id: str, command: str = DEFAULT_COMMAND,
                resume: bool = False, claude: str = "claude") -> list[str]:
    """The `claude` command of a discovery pane. The prompt is the slash command and the path of
    `source.md`: the text of the idea stays in the file. The hooks tell the inbox which pane is
    which (`$TMUX_PANE` is expanded by the shell that runs the hook)."""
    feature = folder.name
    settings = json.dumps(inbox.session_settings(feature, folder, "$TMUX_PANE"), separators=(",", ":"))
    argv = [claude, "--name", feature, "--settings", settings]
    if resume:
        return argv + ["--resume", session_id]
    argv += ["--session-id", session_id]
    source = folder / "source.md"
    return argv + [f"{command} {source}" if source.exists() else command]


def real_tmux(args: list[str]) -> str:
    done = subprocess.run(["tmux", *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise WfError(f"tmux {' '.join(args[:2])} failed: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout.strip()


def pane_alive(pane_id: str, tmux: Tmux) -> bool:
    if not pane_id:
        return False
    try:
        return pane_id in tmux(["list-panes", "-a", "-F", "#{pane_id}"]).split()
    except WfError:
        return False


def open_pane(folder: Path, *, command: str = DEFAULT_COMMAND, tmux: Tmux = real_tmux,
              in_tmux: bool | None = None, claude: str = "claude", reopen: bool = False) -> dict[str, Any]:
    """Opens (or, with `reopen`, reopens) the discovery pane of a feature and records it."""
    folder = folder.resolve()
    if not folder.is_dir():
        raise WfError(f"{folder} is not a feature folder")
    if in_tmux is None:
        in_tmux = bool(os.environ.get("TMUX"))
    if not in_tmux:
        raise WfError("not inside tmux: start the conductor with `wfc`, which opens tmux for you")
    project = Path(inbox._project(folder))
    ensure_discovery(folder, project)
    rec = read_record(folder)
    if rec and pane_alive(rec.get("pane_id", ""), tmux):
        raise WfError(f"the pane {rec['pane_id']} of this feature is still open")
    if reopen and not rec:
        raise WfError("no session was recorded for this feature; open it without --reopen")
    if not reopen and rec:
        raise WfError("a session was already recorded for this feature; use --reopen to continue it")
    session_id = rec["session_id"] if reopen and rec else str(uuid.uuid4())
    argv = claude_argv(folder, session_id=session_id, command=command, resume=reopen, claude=claude)
    pane_id = tmux(["split-window", "-h", "-P", "-F", "#{pane_id}", "-c", str(project),
                    " ".join(shlex.quote(a) for a in argv)])
    new = {"folder": str(folder), "project": str(project), "session_id": session_id,
           "pane_id": pane_id, "command": command, "started_at": _now()}
    write_record(folder, new)
    return new


def pane_status(folder: Path, tmux: Tmux = real_tmux) -> dict[str, Any]:
    folder = folder.resolve()
    rec = read_record(folder)
    alive = pane_alive(rec.get("pane_id", ""), tmux) if rec and os.environ.get("TMUX") else None
    return {"folder": str(folder), "discovery": discovery_state(folder),
            "session_id": rec.get("session_id") if rec else None,
            "pane_id": rec.get("pane_id") if rec else None, "pane_alive": alive}


# --- the dashboard pane -----------------------------------------------------------------------

def dashboard_record_path() -> Path:
    return panes_dir() / "dashboard.json"


def dashboard_argv(*, port: int = DEFAULT_PORT, open_browser: bool = False,
                   python: str | None = None) -> list[str]:
    """The dashboard command, run with the interpreter of this install so it always matches."""
    argv = [python or sys.executable, "-m", "workflow_factory.cli", "dashboard", "--port", str(port)]
    return argv + ["--open"] if open_browser else argv


def open_dashboard(*, port: int = DEFAULT_PORT, open_browser: bool = False, tmux: Tmux = real_tmux,
                   in_tmux: bool | None = None, cwd: Path | None = None, target: str | None = None,
                   python: str | None = None) -> dict[str, Any]:
    """Opens the dashboard in its own tmux tab (window `dashboard`) without taking the focus, and
    records its pane.

    A second call while that pane is alive raises instead of starting a second server on the same
    port. `target` names the tmux session (`wfc:`) for a call made from outside it."""
    if in_tmux is None:
        in_tmux = bool(os.environ.get("TMUX"))
    if not in_tmux and target is None:
        raise WfError("not inside tmux: start with `wfc`, which opens tmux for you")
    try:
        rec = json.loads(dashboard_record_path().read_text())
    except (OSError, json.JSONDecodeError):
        rec = None
    if rec and pane_alive(rec.get("pane_id", ""), tmux):
        raise WfError(f"the dashboard is already open (tab '{DASHBOARD_TAB}', pane {rec['pane_id']}) "
                      f"(http://localhost:{rec.get('port', port)})")
    argv = dashboard_argv(port=port, open_browser=open_browser, python=python)
    new_tab = ["new-window", "-d", "-n", DASHBOARD_TAB, "-P", "-F", "#{pane_id}", "-c", str(cwd or Path.cwd())]
    if target:
        new_tab += ["-t", target]
    pane_id = tmux(new_tab + [" ".join(shlex.quote(a) for a in argv)])
    new = {"pane_id": pane_id, "port": port, "url": f"http://localhost:{port}", "started_at": _now()}
    path = dashboard_record_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(new, indent=2) + "\n")
    os.replace(tmp, path)
    return new


# --- the launcher -----------------------------------------------------------------------------

def plugin_dir() -> Path | None:
    """The workflow plugin folder this factory lives in (an editable install), if it has the agent."""
    d = Path(__file__).resolve().parents[3]
    return d if (d / "agents" / "factory-conductor.agent.md").is_file() else None


def conductor_argv(claude: str = "claude") -> list[str]:
    plugin = plugin_dir()
    return ([claude, "--plugin-dir", str(plugin)] if plugin else [claude]) + ["--agent", AGENT]


def launcher_argv(cwd: Path, *, in_tmux: bool, session_exists: bool, claude: str = "claude") -> list[str]:
    """What `wfc` runs: the conductor here when already in tmux; otherwise a tmux session `wfc` with
    the conductor in its first pane (or an attach, when the session is already there)."""
    if in_tmux:
        return conductor_argv(claude)
    if session_exists:
        return ["tmux", "attach-session", "-t", SESSION]
    shell = " ".join(shlex.quote(a) for a in conductor_argv(claude))
    return ["tmux", "new-session", "-s", SESSION, "-n", CONDUCTOR_TAB, "-c", str(cwd), shell]


def _session_exists() -> bool:
    return subprocess.run(["tmux", "has-session", "-t", SESSION], capture_output=True).returncode == 0


# --- command line -------------------------------------------------------------------------------

def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _start_with_dashboard(args: argparse.Namespace, cmd: list[str], *, in_tmux: bool,
                          session_exists: bool) -> None:
    """Opens the dashboard tab before the launcher takes over the terminal. Outside tmux the session
    is created detached first (its tab is `conductor`); `cmd` then becomes the attach. Inside tmux
    the current tab is renamed `conductor`."""
    try:
        if in_tmux:
            real_tmux(["rename-window", CONDUCTOR_TAB])
            open_dashboard(port=args.port, open_browser=args.open, in_tmux=True)
            return
        if not session_exists:
            made = subprocess.run([*cmd[:2], "-d", *cmd[2:]], capture_output=True, text=True)  # new-session -d
            if made.returncode != 0:
                raise WfError(f"tmux new-session failed: {made.stderr.strip()}")
            cmd[:] = ["tmux", "attach-session", "-t", SESSION]
        open_dashboard(port=args.port, open_browser=args.open, target=f"{SESSION}:", cwd=Path.cwd())
    except WfError as exc:
        print(f"warning: {exc}", file=sys.stderr)  # an open dashboard must not stop the conductor


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="wfc", description=(__doc__ or "wf").split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dashboard", action="store_true",
                   help="also open the dashboard in its own tmux tab")
    p.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"dashboard port (default {DEFAULT_PORT})")
    p.add_argument("--open", action="store_true", help="open the dashboard in the browser")
    sub = p.add_subparsers(dest="cmd")
    d = sub.add_parser("dashboard", help="open the dashboard in a tmux tab")
    d.add_argument("--port", type=int, default=DEFAULT_PORT, dest="dport")
    d.add_argument("--open", action="store_true", dest="dopen", help="open the browser")
    d.add_argument("--json", action="store_true")
    i = sub.add_parser("idea", help="put the raw text of an idea in a new feature folder (source.md)")
    i.add_argument("name", help="short name of the feature (becomes the folder slug)")
    src = i.add_mutually_exclusive_group(required=True)
    src.add_argument("--clipboard", action="store_true", help="the clipboard")
    src.add_argument("--file", type=Path, help="a file")
    src.add_argument("--stdin", action="store_true", help="standard input")
    i.add_argument("--project", type=Path, help="project directory (default: the git root of here)")
    i.add_argument("--force", action="store_true", help="replace an existing source.md")
    pn = sub.add_parser("pane", help="open a Claude session for the discovery in a tmux pane")
    pn.add_argument("folder", type=Path, help="feature folder")
    pn.add_argument("--command", default=DEFAULT_COMMAND, help=f"slash command (default {DEFAULT_COMMAND})")
    pn.add_argument("--reopen", action="store_true", help="reopen a dead pane with --resume")
    pn.add_argument("--status", action="store_true", help="only show the discovery state and the pane")
    pn.add_argument("--json", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.cmd == "idea":
            if args.clipboard:
                data = clipboard_bytes()
            elif args.file:
                data = args.file.read_bytes()
            else:
                data = sys.stdin.buffer.read()
            project = (args.project or project_root(Path.cwd())).resolve()
            print(create_idea(project, args.name, data, force=args.force))
            return 0
        if args.cmd == "pane":
            if args.status:
                st = pane_status(args.folder)
                print(json.dumps(st, indent=2) if args.json else
                      "\n".join(f"{k}: {v}" for k, v in st.items()))
                return 0
            rec = open_pane(args.folder, command=args.command, reopen=args.reopen)
            print(json.dumps(rec, indent=2) if args.json else
                  f"opened pane {rec['pane_id']} in {rec['project']} (session {rec['session_id']}); "
                  "the folder-trust question of a new directory is yours to answer once")
            return 0
        if args.cmd == "dashboard":
            rec = open_dashboard(port=args.dport, open_browser=args.dopen)
            print(json.dumps(rec, indent=2) if args.json else
                  f"dashboard opened in tab '{DASHBOARD_TAB}': {rec['url']}")
            return 0
        if shutil.which("claude") is None:
            raise WfError("claude not found on the PATH")
        in_tmux = bool(os.environ.get("TMUX"))
        if not in_tmux and shutil.which("tmux") is None:
            raise WfError("tmux not found: install it, or run `claude --agent workflow:factory-conductor`")
        exists = False if in_tmux else _session_exists()
        cmd = launcher_argv(Path.cwd(), in_tmux=in_tmux, session_exists=exists)
        if args.dashboard:
            _start_with_dashboard(args, cmd, in_tmux=in_tmux, session_exists=exists)
        os.execvp(cmd[0], cmd)
    except (WfError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
