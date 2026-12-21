"""`wfc idea`, `wfc pane` and the launcher. tmux tests use a private server and a fake `claude`."""

import io
import json
import os
import shutil
import stat
import subprocess
import time
import uuid
from pathlib import Path

import pytest

from workflow_factory import inbox, wf
from workflow_factory.wf import WfError, main


# --- idea ------------------------------------------------------------------------------------------

def test_the_idea_is_copied_byte_for_byte(tmp_path):
    raw = "# Ideia\r\n\r\nExportar pedidos — com acentuação, `código` e tabs\t\x00fim".encode()
    folder = wf.create_idea(tmp_path, "Export Orders (CSV)!", raw, today="2026-12-19")
    assert folder == tmp_path / ".specs/features/2026-12-19-export-orders-csv"
    assert (folder / "source.md").read_bytes() == raw
    with pytest.raises(WfError, match="already exists"):
        wf.create_idea(tmp_path, "Export Orders (CSV)!", b"other", today="2026-12-19")
    wf.create_idea(tmp_path, "Export Orders (CSV)!", b"other", today="2026-12-19", force=True)
    assert (folder / "source.md").read_bytes() == b"other"


@pytest.mark.parametrize("name, expected", [("Ação rápida", "acao-rapida"), ("  a/b  c ", "a-b-c"),
                                            ("x" * 80, "x" * 48)])
def test_slug(name, expected):
    assert wf.slug(name) == expected


def test_idea_rejects_empty_input_and_names_without_letters(tmp_path):
    with pytest.raises(WfError, match="empty"):
        wf.create_idea(tmp_path, "x", b"  \n")
    with pytest.raises(WfError, match="folder name"):
        wf.create_idea(tmp_path, "!!!", b"text")


def test_cli_idea_from_file_stdin_and_clipboard(tmp_path, monkeypatch, capsys):
    (tmp_path / "idea.md").write_bytes(b"from a file")
    assert main(["idea", "one", "--file", str(tmp_path / "idea.md"), "--project", str(tmp_path)]) == 0
    folder = Path(capsys.readouterr().out.strip())
    assert (folder / "source.md").read_bytes() == b"from a file"

    class Stdin:
        buffer = io.BytesIO(b"from stdin")
    monkeypatch.setattr("sys.stdin", Stdin)
    assert main(["idea", "two", "--stdin", "--project", str(tmp_path)]) == 0
    assert (Path(capsys.readouterr().out.strip()) / "source.md").read_bytes() == b"from stdin"
    monkeypatch.setattr(wf, "clipboard_bytes", lambda: b"from the clipboard")
    assert main(["idea", "three", "--clipboard", "--project", str(tmp_path)]) == 0
    assert (Path(capsys.readouterr().out.strip()) / "source.md").read_bytes() == b"from the clipboard"
    assert main(["idea", "one", "--file", str(tmp_path / "idea.md"), "--project", str(tmp_path)]) == 2
    assert "already exists" in capsys.readouterr().err


# --- discovery state -------------------------------------------------------------------------------

def test_discovery_state_is_read_from_files(tmp_path):
    assert wf.discovery_state(tmp_path) == "none"
    (tmp_path / "source.md").write_text("idea")
    assert wf.discovery_state(tmp_path) == "exploring"
    (tmp_path / "prd.md").write_text("---\nstatus: draft\n---\n# PRD\n")
    assert wf.discovery_state(tmp_path) == "prd-draft"  # the done signal
    (tmp_path / "prd.md").write_text("---\nstatus: approved\n---\n# PRD\n")
    assert wf.discovery_state(tmp_path) == "prd-approved"
    (tmp_path / "prd.md").write_text("---\nstatus: draft\n---\n# PRD\n")
    (tmp_path / "spec.md").write_text("x")
    assert wf.discovery_state(tmp_path) == "prd-approved"  # later documents: it moved on


# --- the claude command of a pane ------------------------------------------------------------------

def test_the_pane_command_carries_the_path_not_the_text(tmp_path):
    folder = tmp_path / "p" / ".specs" / "features" / "2026-12-19-export"
    folder.mkdir(parents=True)
    (folder / "source.md").write_text("A" * 100_000)
    argv = wf.claude_argv(folder, session_id="sid-1")
    assert argv[:3] == ["claude", "--name", "2026-12-19-export"]
    assert argv[-1] == f"/workflow-explore-idea {folder / 'source.md'}"
    assert "--session-id" in argv and "sid-1" in argv and "--resume" not in argv
    assert sum(len(a) for a in argv) < 2_000  # never the text of the idea
    settings = json.loads(argv[argv.index("--settings") + 1])
    assert set(settings["hooks"]) == {"Notification", "Stop", "UserPromptSubmit", "SessionEnd"}
    again = wf.claude_argv(folder, session_id="sid-1", resume=True)
    assert again[-2:] == ["--resume", "sid-1"] and "--session-id" not in again


def test_the_hook_expands_the_pane_of_the_shell_that_runs_it(tmp_path):
    cmd = inbox.session_settings("f", tmp_path, "$TMUX_PANE", python="python3")["hooks"]["Stop"][0]["hooks"][0]["command"]
    assert cmd.endswith('--pane "$TMUX_PANE"')
    env = {**os.environ, "TMUX_PANE": "%9", "PYTHONPATH": str(Path(wf.__file__).parents[1])}
    event = json.dumps({"session_id": "hk-1", "hook_event_name": "Stop", "cwd": str(tmp_path)})
    done = subprocess.run(["sh", "-c", cmd.replace("python3", "python3", 1)], input=event, text=True,
                          env=env, capture_output=True)
    assert done.returncode == 0, done.stderr
    assert inbox.sessions()[0]["pane"] == "%9"


# --- panes in a real (private) tmux server ----------------------------------------------------------

needs_tmux = pytest.mark.skipif(shutil.which("tmux") is None, reason="tmux is not installed")


@pytest.fixture
def tmux_server():
    socket = f"wftest-{uuid.uuid4().hex[:8]}"

    def tmux(args):
        return wf.real_tmux(["-L", socket, *args])
    subprocess.run(["tmux", "-L", socket, "new-session", "-d", "-s", "t", "-x", "120", "-y", "30", "sleep 120"],
                   check=True)
    yield tmux
    subprocess.run(["tmux", "-L", socket, "kill-server"], capture_output=True)


@pytest.fixture
def fake_claude(tmp_path):
    """A `claude` that writes its arguments to a file and stays alive."""
    out = tmp_path / "args.txt"
    script = tmp_path / "fake-claude"
    script.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > {out}\nsleep 120\n')
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script), out


def _wait(path: Path, seconds=5.0) -> str:
    end = time.time() + seconds
    while time.time() < end:
        if path.exists() and path.read_text():
            return path.read_text()
        time.sleep(0.05)
    raise AssertionError(f"{path} was not written")


@needs_tmux
def test_open_pane_records_the_session_and_reopens_a_dead_one(tmp_path, tmux_server, fake_claude):
    claude, args_file = fake_claude
    project = tmp_path / "shop"
    folder = wf.create_idea(project, "export", b"the idea", today="2026-12-19")
    rec = wf.open_pane(folder, tmux=tmux_server, in_tmux=True, claude=claude)
    args = _wait(args_file).splitlines()
    assert args[0] == "--name" and "--session-id" in args and rec["session_id"] in args
    assert args[-1].endswith("source.md") and args[-1].startswith("/workflow-explore-idea ")
    assert rec["pane_id"].startswith("%") and rec["project"] == str(project)
    assert wf.read_record(folder)["session_id"] == rec["session_id"]
    with pytest.raises(WfError, match="still open"):
        wf.open_pane(folder, tmux=tmux_server, in_tmux=True, claude=claude)
    tmux_server(["kill-pane", "-t", rec["pane_id"]])  # the pane dies
    assert wf.pane_alive(rec["pane_id"], tmux_server) is False
    with pytest.raises(WfError, match="already recorded"):
        wf.open_pane(folder, tmux=tmux_server, in_tmux=True, claude=claude)
    args_file.unlink()
    again = wf.open_pane(folder, tmux=tmux_server, in_tmux=True, claude=claude, reopen=True)
    resumed = _wait(args_file).splitlines()
    assert again["session_id"] == rec["session_id"] and resumed[-2:] == ["--resume", rec["session_id"]]
    assert again["pane_id"] != rec["pane_id"]


def test_pane_needs_tmux_and_a_folder(tmp_path):
    with pytest.raises(WfError, match="not inside tmux"):
        wf.open_pane(tmp_path, in_tmux=False)
    with pytest.raises(WfError, match="not a feature folder"):
        wf.open_pane(tmp_path / "missing", in_tmux=True)
    with pytest.raises(WfError, match="no session was recorded"):
        wf.open_pane(tmp_path, in_tmux=True, reopen=True, tmux=lambda a: "")


# --- the launcher ----------------------------------------------------------------------------------

def test_launcher_argv(tmp_path):
    inside = wf.launcher_argv(tmp_path, in_tmux=True, session_exists=False)
    assert inside[0] == "claude" and inside[-2:] == ["--agent", "workflow:factory-conductor"]
    assert "--plugin-dir" in inside and Path(inside[inside.index("--plugin-dir") + 1]).name == "workflow"
    outside = wf.launcher_argv(tmp_path, in_tmux=False, session_exists=False)
    assert outside[:6] == ["tmux", "new-session", "-s", "wfc", "-n", "conductor"] and "--agent" in outside[-1]
    assert wf.launcher_argv(tmp_path, in_tmux=False, session_exists=True) == ["tmux", "attach-session", "-t", "wfc"]


def test_wfactory_chat_delegates_to_the_launcher(monkeypatch):
    from workflow_factory import cli

    seen = []
    monkeypatch.setattr(wf, "main", lambda argv=None: seen.append(argv) or 0)
    assert cli.main(["chat", "idea", "x", "--stdin"]) == 0
    assert cli.main(["chat"]) == 0
    assert seen == [["idea", "x", "--stdin"], []]


# --- the dashboard tab ----------------------------------------------------------------------------

def test_dashboard_argv_uses_this_install():
    argv = wf.dashboard_argv(port=9001, open_browser=True, python="py")
    assert argv == ["py", "-m", "workflow_factory.cli", "dashboard", "--port", "9001", "--open"]
    assert "--open" not in wf.dashboard_argv()


def test_dashboard_needs_tmux():
    with pytest.raises(WfError, match="not inside tmux"):
        wf.open_dashboard(in_tmux=False)


def test_dashboard_tab_is_recorded_and_not_duplicated(tmp_path, monkeypatch):
    monkeypatch.setenv("WFACTORY_STATE_DIR", str(tmp_path / "state"))
    calls = []

    def tmux(args):
        calls.append(args)
        return "%7" if args[0] == "new-window" else "%7\n%1"

    rec = wf.open_dashboard(port=9002, tmux=tmux, in_tmux=True, cwd=tmp_path, python="py")
    tab = calls[0]
    assert tab[:4] == ["new-window", "-d", "-n", "dashboard"] and "-t" not in tab  # own tab, keeps the focus
    assert "workflow_factory.cli dashboard --port 9002" in tab[-1]
    assert rec["pane_id"] == "%7" and rec["url"] == "http://localhost:9002"
    assert json.loads(wf.dashboard_record_path().read_text())["pane_id"] == "%7"
    with pytest.raises(WfError, match=r"already open \(tab 'dashboard', pane %7\)"):
        wf.open_dashboard(tmux=tmux, in_tmux=True)
    # the pane died: a new one opens
    rec = wf.open_dashboard(tmux=lambda a: "%8" if a[0] == "new-window" else "%1", in_tmux=True)
    assert rec["pane_id"] == "%8"


def test_dashboard_can_target_the_wfc_session_from_outside_tmux(tmp_path, monkeypatch):
    monkeypatch.setenv("WFACTORY_STATE_DIR", str(tmp_path / "state"))
    calls = []
    wf.open_dashboard(tmux=lambda a: calls.append(a) or "%2", in_tmux=False, target="wfc:", cwd=tmp_path)
    assert calls[0][calls[0].index("-t") + 1] == "wfc:"


def test_wfc_dashboard_option_opens_the_tab_before_the_conductor(monkeypatch):
    seen = {}
    monkeypatch.setenv("TMUX", "/tmp/tmux-1/default,1,0")
    monkeypatch.setattr(wf.shutil, "which", lambda name: f"/bin/{name}")
    monkeypatch.setattr(wf, "open_dashboard", lambda **kw: seen.setdefault("dash", kw))
    monkeypatch.setattr(wf, "real_tmux", lambda a: seen.setdefault("tmux", a))
    monkeypatch.setattr(wf.os, "execvp", lambda cmd, argv: seen.setdefault("exec", argv))
    main(["--dashboard", "--port", "9100", "--open"])
    assert seen["tmux"] == ["rename-window", "conductor"]
    assert seen["dash"]["port"] == 9100 and seen["dash"]["open_browser"] is True
    assert seen["exec"][-2:] == ["--agent", "workflow:factory-conductor"]


def test_wfc_dashboard_failure_does_not_stop_the_conductor(monkeypatch, capsys):
    seen = {}
    monkeypatch.setenv("TMUX", "x")
    monkeypatch.setattr(wf.shutil, "which", lambda name: f"/bin/{name}")

    def boom(**kw):
        raise WfError("the dashboard is already open in pane %3")
    monkeypatch.setattr(wf, "open_dashboard", boom)
    monkeypatch.setattr(wf, "real_tmux", lambda a: "")
    monkeypatch.setattr(wf.os, "execvp", lambda cmd, argv: seen.setdefault("exec", argv))
    main(["--dashboard"])
    assert "exec" in seen and "already open" in capsys.readouterr().err


def test_wfc_dashboard_subcommand(monkeypatch, capsys):
    monkeypatch.setattr(wf, "open_dashboard", lambda **kw: {"pane_id": "%4", "url": "http://localhost:8765"})
    assert main(["dashboard"]) == 0
    out = capsys.readouterr().out
    assert "tab 'dashboard'" in out and "http://localhost:8765" in out


def test_wfactory_chat_passes_the_dashboard_option(monkeypatch):
    from workflow_factory import cli

    seen = []
    monkeypatch.setattr(wf, "main", lambda argv=None: seen.append(argv) or 0)
    assert cli.main(["chat", "--dashboard", "--port", "9100"]) == 0
    assert cli.main(["chat", "dashboard", "--open"]) == 0
    assert seen == [["--dashboard", "--port", "9100"], ["dashboard", "--open"]]


@needs_tmux
def test_dashboard_tab_in_a_real_tmux(tmp_path, monkeypatch, tmux_server):
    monkeypatch.setenv("WFACTORY_STATE_DIR", str(tmp_path / "state"))
    out = tmp_path / "args.txt"
    fake = tmp_path / "fake-python"
    fake.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > {out}\nsleep 120\n')
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    rec = wf.open_dashboard(port=9003, tmux=tmux_server, in_tmux=True, cwd=tmp_path, python=str(fake),
                            target="t:")
    assert _wait(out).splitlines() == ["-m", "workflow_factory.cli", "dashboard", "--port", "9003"]
    assert wf.pane_alive(rec["pane_id"], tmux_server)
    with pytest.raises(WfError, match="already open"):
        wf.open_dashboard(tmux=tmux_server, in_tmux=True, python=str(fake), target="t:")


# --- discovery factory.json -----------------------------------------------------------------------

def test_the_idea_registers_the_feature_in_discovery(tmp_path):
    from workflow_factory import registry, state
    folder = wf.create_idea(tmp_path, "Export", b"idea", today="2026-12-19")
    assert state.is_discovery(folder)
    assert state.load(folder).discovery is True
    assert str(folder.resolve()) in [str(Path(e.folder).resolve()) for e in registry.entries()]
    assert wf.discovery_state(folder) == "exploring"
    (folder / "prd.md").write_text("---\nstatus: draft\n---\n# PRD\n")
    assert wf.discovery_state(folder) == "prd-draft"  # the discovery file is not "a started run"


def test_a_second_idea_with_force_keeps_the_discovery_file(tmp_path):
    from workflow_factory import state
    folder = wf.create_idea(tmp_path, "Export", b"idea", today="2026-12-19")
    before = (folder / "factory.json").read_text()
    wf.create_idea(tmp_path, "Export", b"other", today="2026-12-19", force=True)
    assert (folder / "factory.json").read_text() == before and state.is_discovery(folder)
