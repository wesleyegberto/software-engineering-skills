"""`wfactory inbox` and `summary`, and the hook events of interactive sessions."""

import io
import json
import os
import shlex
import time

from workflow_factory import inbox, registry, state
from workflow_factory.cli import main
from workflow_factory.models import Handoff, Node, NodeStatus, Stage

from test_dashboard import _factory, _feature  # noqa: F401


def _event(name, sid="s-1", **extra):
    return json.dumps({"session_id": sid, "hook_event_name": name, "cwd": "/work/api", **extra})


def test_what_waits_for_a_person_in_a_feature(tmp_path):
    q = Node(id="S1", kind="story", title="Coupons", status=NodeStatus.NEEDS_HUMAN, attempts=1,
             handoff=Handoff(status="needs_human", questions=["Stack with free shipping?"]))
    bad = Node(id="S2", kind="story", title="List", status=NodeStatus.FAILED, attempts=2)
    stages = [Stage(name="readiness", status=NodeStatus.DONE, provided=True),
              Stage(name="spec", status=NodeStatus.DONE), Stage(name="plan")]
    folder = _feature(tmp_path, "export", _factory(nodes=[q, bad], stages=stages))
    items = inbox.waiting_on(folder, state.load(folder))
    kinds = {(i.kind, i.what.split(":")[0]) for i in items}
    assert ("gate", "gate spec") in kinds and ("question", "unit S1 asks") in kinds
    assert ("failure", "unit S2 failed after 2 attempts") in kinds
    assert all(i.project == str(tmp_path) and i.feature == "export" for i in items)
    assert any("wfactory answer" in i.command for i in items)


def test_a_feature_with_nothing_to_decide_is_quiet(tmp_path):
    folder = _feature(tmp_path, "quiet", _factory(nodes=[Node(id="E1", kind="enabler", title="x",
                                                              status=NodeStatus.RUNNING)]))
    assert inbox.waiting_on(folder, state.load(folder)) == []


def test_session_events_become_one_file_per_session():
    ctx = dict(feature="export", folder="/work/api/.specs/features/export", pane="%3")
    assert inbox.record_event(_event("UserPromptSubmit"), **ctx)["state"] == "working"
    rec = inbox.record_event(_event("Notification", notification_type="permission_prompt",
                                    message="Claude needs your permission"), **ctx)
    assert rec["state"] == "waiting" and "permission" in rec["reason"] and rec["pane"] == "%3"
    assert [r["state"] for r in inbox.sessions()] == ["waiting"]  # same session, one file
    assert inbox.record_event(_event("Notification", notification_type="auth_success"), **ctx)["state"] == "working"
    assert inbox.record_event(_event("Stop", last_assistant_message="done"), **ctx)["reason"] == "finished its turn"
    assert inbox.record_event(_event("SessionEnd"), **ctx)["state"] == "ended"
    assert inbox.session_items() == []  # an ended session waits for no one


def test_events_that_are_not_ours_are_ignored(tmp_path):
    assert inbox.record_event("not json", feature="f", folder="") is None
    assert inbox.record_event("[1]", feature="f", folder="") is None
    assert inbox.record_event(_event("PreToolUse"), feature="f", folder="") is None
    assert inbox.record_event(_event("Stop", sid="../evil"), feature="f", folder="") is None
    assert inbox.record_event(json.dumps({"hook_event_name": "Stop"}), feature="f", folder="") is None
    assert not inbox.inbox_dir().exists() or not list(inbox.inbox_dir().glob("*.json"))


def test_stale_sessions_are_skipped():
    inbox.record_event(_event("Stop"), feature="f", folder="")
    path = next(inbox.inbox_dir().glob("*.json"))
    old = time.time() - inbox.STALE_AFTER_S - 10
    os.utime(path, (old, old))
    assert inbox.sessions() == []


def test_inbox_unions_features_and_sessions_questions_first(tmp_path, capsys):
    q = Node(id="S1", kind="story", title="Coupons", status=NodeStatus.NEEDS_HUMAN, attempts=1,
             handoff=Handoff(status="needs_human", questions=["Partial refunds?"]))
    stages = [Stage(name="readiness", status=NodeStatus.DONE, provided=True),
              Stage(name="spec", status=NodeStatus.DONE), Stage(name="plan")]
    folder = _feature(tmp_path, "export", _factory(nodes=[q], stages=stages))
    registry.register(folder, tmp_path)
    inbox.record_event(_event("Stop", sid="s-9"), feature="idea", folder="", pane="%1")
    kinds = [i.kind for i in inbox.inbox()]
    assert kinds == ["question", "gate", "session"]
    assert main(["inbox"]) == 0
    out = capsys.readouterr().out
    assert "[question]" in out and "Partial refunds?" in out and "claude --resume s-9" in out
    assert main(["inbox", "--json"]) == 0
    assert [i["kind"] for i in json.loads(capsys.readouterr().out)] == kinds


def test_empty_inbox(capsys):
    assert main(["inbox"]) == 0 and "nothing waits for you" in capsys.readouterr().out


def test_summary_says_where_we_stopped_with_the_tail_of_the_notes(tmp_path, capsys):
    stages = [Stage(name="readiness", status=NodeStatus.DONE, provided=True),
              Stage(name="spec", status=NodeStatus.DONE), Stage(name="plan")]
    folder = _feature(tmp_path, "export", _factory(nodes=[], stages=stages))
    (folder / "memory.md").write_text("# Notes\n" + "".join(
        f"\n## 2026-12-0{i} 10:00\nnote {i}\n" for i in range(1, 6)))
    registry.register(folder, tmp_path)
    s = inbox.summarize(folder, state.load(folder))
    assert s["where"] == "at gate spec" and s["units_total"] == 0
    assert "note 5" in s["notes"] and "note 3" in s["notes"] and "note 2" not in s["notes"]
    assert main(["summary", "--all"]) == 0
    out = capsys.readouterr().out
    assert "where: at gate spec" in out and "waits: [gate] gate spec" in out and "note 5" in out
    assert main(["summary", str(folder), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["feature"] == "export"
    assert main(["summary"]) == 2  # neither a folder nor --all


def test_hook_settings_run_the_inbox_event_command(monkeypatch, tmp_path):
    cfg = inbox.session_settings("my feature", tmp_path / "f", pane="%2", python="/usr/bin/python3")
    assert set(cfg["hooks"]) == {"Notification", "Stop", "UserPromptSubmit", "SessionEnd"}
    cmd = cfg["hooks"]["Stop"][0]["hooks"][0]["command"]
    argv = shlex.split(cmd)
    assert argv[:4] == ["/usr/bin/python3", "-m", "workflow_factory.cli", "inbox-event"]
    assert argv[argv.index("--feature") + 1] == "my feature" and argv[argv.index("--pane") + 1] == "%2"
    # the command works end to end: the event arrives on stdin and a hook never fails the session
    monkeypatch.setattr("sys.stdin", io.StringIO(_event("Stop", sid="s-7")))
    assert main(argv[3:]) == 0
    assert inbox.sessions()[0]["session_id"] == "s-7"
    monkeypatch.setattr("sys.stdin", io.StringIO("garbage"))
    assert main(["inbox-event"]) == 0
