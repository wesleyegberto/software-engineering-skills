import json
import os
import socket
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from workflow_factory import board, dashboard, heartbeat, registry, state
from workflow_factory.cli import main
from workflow_factory.models import (Factory, Finding, Handoff, Integration, Node, NodeStatus,
                                    Policy, Review, Stage, TestRun, Verification, VerifyResult)


def _feature(root: Path, name: str, factory: Factory) -> Path:
    folder = root / ".specs" / "features" / name
    folder.mkdir(parents=True)
    state.save(folder, factory)
    return folder


def _factory(**kw) -> Factory:
    nodes = kw.pop("nodes", [
        Node(id="E1", kind="enabler", title="Schema", stack="java", status=NodeStatus.DONE),
        Node(id="S1", kind="story", title="Export", stack="java", depends_on=["E1"]),
        Node(id="S2", kind="story", title="List", stack="java", depends_on=["S1"]),
    ])
    return Factory(feature=kw.pop("feature", "export"), nodes=nodes, **kw)


def _cards(lane: dict) -> dict[str, dict]:
    return {c["id"]: c for c in lane["cards"]}


# --------------------------------------------------------------------------- registry


def test_registry_register_is_idempotent_and_prunes_missing(tmp_path):
    a = _feature(tmp_path / "p1", "a", _factory())
    b = _feature(tmp_path / "p2", "b", _factory())
    assert registry.register(a, tmp_path / "p1") is True
    assert registry.register(a, tmp_path / "p1") is False
    registry.register(b, tmp_path / "p2")
    assert [Path(e.folder) for e in registry.entries()] == [a.resolve(), b.resolve()]

    (b / state.STATE_FILE).unlink()
    gone = registry.prune()
    assert [Path(e.folder) for e in gone] == [b.resolve()]
    assert [Path(e.folder) for e in registry.entries()] == [a.resolve()]


def test_registry_uses_env_state_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("WFACTORY_STATE_DIR", str(tmp_path / "s"))
    registry.register(_feature(tmp_path, "x", _factory()), tmp_path)
    assert (tmp_path / "s" / registry.REGISTRY_FILE).is_file()


def test_registry_ignores_corrupt_file(tmp_path):
    registry.state_dir().mkdir(parents=True, exist_ok=True)
    (registry.state_dir() / registry.REGISTRY_FILE).write_text("{nope")
    assert registry.entries() == []
    registry.register(_feature(tmp_path, "x", _factory()), tmp_path)
    assert len(registry.entries()) == 1


def test_registry_scan_finds_features_and_infers_repo(tmp_path):
    f1 = _feature(tmp_path / "work" / "api", "orders", _factory())
    f2 = _feature(tmp_path / "work" / "web", "cart", _factory())
    (tmp_path / "work" / "web" / "node_modules" / ".specs" / "features" / "junk").mkdir(parents=True)
    (tmp_path / "work" / "api" / ".specs" / "features" / "no-factory").mkdir()

    found = registry.scan(tmp_path / "work")

    assert sorted(found) == sorted([f1.resolve(), f2.resolve()])
    repos = {Path(e.folder).name: Path(e.repo) for e in registry.entries()}
    assert repos == {"orders": (tmp_path / "work" / "api").resolve(),
                     "cart": (tmp_path / "work" / "web").resolve()}


# --------------------------------------------------------------------------- heartbeat


def test_heartbeat_alive_while_running_and_removed_after(tmp_path):
    assert heartbeat.liveness(tmp_path)[0] == "idle"
    with heartbeat.beat(tmp_path, "run", interval=0.05):
        live, info = heartbeat.liveness(tmp_path)
        assert live == "alive" and info["pid"] == os.getpid() and info["command"] == "run"
    assert not (tmp_path / heartbeat.RUN_FILE).exists()
    assert heartbeat.liveness(tmp_path)[0] == "idle"


def test_heartbeat_refreshes_timestamp(tmp_path):
    import time

    with heartbeat.beat(tmp_path, "run", interval=0.05):
        first = heartbeat.read(tmp_path)["heartbeat_at"]
        old = (datetime.fromisoformat(first) - timedelta(seconds=5)).isoformat()
        data = heartbeat.read(tmp_path) | {"heartbeat_at": old}
        (tmp_path / heartbeat.RUN_FILE).write_text(json.dumps(data))
        time.sleep(0.3)
        assert heartbeat.read(tmp_path)["heartbeat_at"] > old


def _write_run(folder: Path, **kw) -> None:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    data = {"pid": os.getpid(), "host": socket.gethostname(), "command": "run",
            "started_at": now, "heartbeat_at": now} | kw
    (folder / heartbeat.RUN_FILE).write_text(json.dumps(data))


@pytest.mark.parametrize("override, expected", [
    ({}, "alive"),
    ({"pid": 2 ** 22 + 12345}, "dead"),  # a pid that does not exist
    ({"pid": 0}, "dead"),  # never treats a process group as alive
    ({"pid": "x"}, "dead"),
    ({"heartbeat_at": "2020-01-01T00:00:00+00:00"}, "dead"),  # old heartbeat
    ({"heartbeat_at": "not-a-date"}, "dead"),
    ({"host": "another-host", "pid": 999999}, "alive"),  # another host: decided by age only
    ({"host": "another-host", "heartbeat_at": "2020-01-01T00:00:00+00:00"}, "dead"),
])
def test_heartbeat_liveness_cases(tmp_path, override, expected):
    _write_run(tmp_path, **override)
    assert heartbeat.liveness(tmp_path)[0] == expected


def test_heartbeat_does_not_remove_file_of_another_process(tmp_path):
    with heartbeat.beat(tmp_path, "run", interval=10):
        _write_run(tmp_path, pid=os.getpid() + 1)
    assert (tmp_path / heartbeat.RUN_FILE).exists()


# --------------------------------------------------------------------------- board


def test_board_splits_pending_into_backlog_and_ready(tmp_path):
    folder = _feature(tmp_path, "export", _factory())
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    cards = _cards(lane)
    assert cards["E1"]["column"] == "done"
    assert cards["S1"]["column"] == "ready"
    assert cards["S2"]["column"] == "backlog" and cards["S2"]["waiting_on"] == ["S1"]
    assert cards["PR"]["column"] == "backlog" and cards["PR"]["waiting_on"] == ["S1", "S2"]
    assert lane["units_done"] == 1 and lane["units_total"] == 3
    assert lane["project"] == tmp_path.name and lane["feature"] == "export"


@pytest.mark.parametrize("status, attempts, column, flag, action", [
    (NodeStatus.BLOCKED, 1, "blocked", "retry", "wfactory run"),
    (NodeStatus.BLOCKED, 2, "blocked", "exhausted", "wfactory reset"),
    (NodeStatus.FAILED, 0, "failed", "retry", "wfactory run"),
    (NodeStatus.FAILED, 5, "failed", "exhausted", "wfactory reset"),
    (NodeStatus.NEEDS_HUMAN, 1, "human", None, "wfactory answer"),
])
def test_board_attention_columns_flags_and_actions(tmp_path, status, attempts, column, flag, action):
    node = Node(id="S1", kind="story", title="Export", status=status, attempts=attempts,
                handoff=Handoff(status="needs_human", questions=["CSV or XLSX?"])
                if status is NodeStatus.NEEDS_HUMAN else None)
    folder = _feature(tmp_path, "f", _factory(nodes=[node], policy=Policy(max_attempts=2)))
    card = _cards(board.feature_lane(folder, state.load(folder), str(tmp_path)))["S1"]
    assert card["column"] == column
    if flag:
        assert flag in card["flags"]
    assert card["action"].startswith(action) and str(folder) in card["action"]
    if status is NodeStatus.NEEDS_HUMAN:
        assert card["reason"] == "CSV or XLSX?"


def test_board_reason_from_unmet_criteria_and_failing_suite(tmp_path):
    n1 = Node(id="S1", kind="story", title="A", status=NodeStatus.BLOCKED,
              handoff=Handoff(status="blocked", criteria_unmet=["csv has a header row"]))
    n2 = Node(id="S2", kind="story", title="B", status=NodeStatus.BLOCKED,
              tests=[TestRun(command="mvn test", passed=False, exit_code=1)])
    folder = _feature(tmp_path, "f", _factory(nodes=[n1, n2]))
    cards = _cards(board.feature_lane(folder, state.load(folder), str(tmp_path)))
    assert "csv has a header row" in cards["S1"]["reason"]
    assert "mvn test" in cards["S2"]["reason"]
    assert cards["S2"]["tests"] == {"passed": False, "command": "mvn test", "timed_out": False,
                                    "exit_code": 1, "runs": 1}


def test_board_running_without_process_is_flagged_stale(tmp_path):
    node = Node(id="S1", kind="story", title="A", status=NodeStatus.RUNNING)
    folder = _feature(tmp_path, "f", _factory(nodes=[node]))
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    card = _cards(lane)["S1"]
    assert card["column"] == "running" and "stale" in card["flags"]
    assert card["action"].startswith("wfactory reset")
    assert lane["run_state"] == "dead"

    _write_run(folder)
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    assert "stale" not in _cards(lane)["S1"]["flags"] and lane["run_state"] == "running"


def test_board_stages_gate_and_units_wait_behind_open_stages(tmp_path):
    stages = [Stage(name="readiness", status=NodeStatus.DONE),
              Stage(name="spec", status=NodeStatus.DONE),
              Stage(name="plan", status=NodeStatus.PENDING)]
    folder = _feature(tmp_path, "f", _factory(stages=stages))
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    cards = _cards(lane)
    assert cards["readiness"]["column"] == "done"
    assert cards["spec"]["column"] == "human" and "gate" in cards["spec"]["flags"]
    assert cards["spec"]["action"].startswith("wfactory approve") and cards["spec"]["action"].endswith("spec")
    assert cards["plan"]["column"] == "backlog"
    assert cards["S1"]["column"] == "backlog"  # without an approved plan nothing is "ready"
    assert lane["gate"] == "spec" and lane["run_state"] == "gate"


def test_board_verify_gate_comes_before_the_pr_gate(tmp_path):
    nodes = [Node(id="S1", kind="story", title="A", status=NodeStatus.DONE)]
    verification = Verification(status=NodeStatus.DONE, result=VerifyResult(verdict="changes_requested", assessment="requires_changes"),
                                report="artifacts/_verify/verify.md")
    factory = _factory(nodes=nodes, verification=verification,
                       integration=Integration(status=NodeStatus.DONE, branch="factory/f/integration"))
    folder = _feature(tmp_path, "f", factory)
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    card = _cards(lane)["PR"]
    assert lane["gate"] == "verify" and card["approve"] == "verify"
    assert card["action"].endswith("approve " + str(folder) + " verify") or card["action"].endswith("verify")
    assert "PR" not in card["reason"].split(";")[0]

    loaded = state.load(folder)
    loaded.approvals.append("verify")
    state.save(folder, loaded)
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    card = _cards(lane)["PR"]
    assert lane["gate"] == "pr" and card["approve"] == "pr"
    assert "publish" in card["reason"]


def test_dashboard_refuses_pr_approval_while_verify_is_pending(tmp_path):
    verification = Verification(status=NodeStatus.DONE, result=VerifyResult(verdict="approved"))
    factory = _factory(verification=verification, integration=Integration(status=NodeStatus.DONE, branch="b"))
    assert "verification" in dashboard._approval_problem(factory, "pr")
    assert dashboard._approval_problem(factory, "verify") is None
    factory.approvals.append("verify")
    assert dashboard._approval_problem(factory, "pr") is None


def test_board_provided_stage_is_done(tmp_path):
    stages = [Stage(name="spec", status=NodeStatus.DONE, provided=True),
              Stage(name="plan", status=NodeStatus.PENDING)]
    folder = _feature(tmp_path, "f", _factory(stages=stages, nodes=[]))
    cards = _cards(board.feature_lane(folder, state.load(folder), str(tmp_path)))
    assert cards["spec"]["column"] == "done" and "provided" in cards["spec"]["flags"]
    assert cards["plan"]["column"] == "ready"
    assert "PR" not in cards  # no units, no integration card


def test_board_pr_gate_and_complete(tmp_path):
    nodes = [Node(id="S1", kind="story", title="A", status=NodeStatus.DONE)]
    integ = Integration(status=NodeStatus.DONE, branch="factory/f/integration")
    folder = _feature(tmp_path, "f", _factory(nodes=nodes, integration=integ))
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    assert _cards(lane)["PR"]["column"] == "human" and lane["gate"] == "pr"
    assert _cards(lane)["PR"]["action"].endswith("approve " + str(folder) + " pr")

    with state.transaction(folder) as f:
        f.integration.pr_url = "https://github.com/o/r/pull/1"
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    assert _cards(lane)["PR"]["column"] == "done"
    assert lane["run_state"] == "complete" and lane["pr_url"].endswith("/1")


def test_board_review_summary(tmp_path):
    node = Node(id="S1", kind="story", title="A", status=NodeStatus.BLOCKED, reviews=[
        Review(verdict="changes_requested", findings=[Finding(severity="high", description="missing test")]),
    ])
    folder = _feature(tmp_path, "f", _factory(nodes=[node]))
    card = _cards(board.feature_lane(folder, state.load(folder), str(tmp_path)))["S1"]
    assert card["review"] == {"approved": False, "rounds": 1, "blocking": 1}


def test_feature_key_is_stable_and_opaque(tmp_path):
    k = board.feature_key(tmp_path)
    assert k == board.feature_key(tmp_path) and len(k) == 12 and "/" not in k


# --------------------------------------------------------------------------- trace


def _trace(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")


ASSISTANT = {"ts": "2026-11-16T10:00:00+00:00", "type": "AssistantMessage", "data": {
    "content": [{"text": "Reading the code"}, {"thinking": "hmm", "signature": "x"},
                {"id": "t1", "name": "Read", "input": {"file_path": "/a.py"}}], "model": "sonnet"}}
TOOL_RESULT = {"ts": "2026-11-16T10:00:01+00:00", "type": "UserMessage", "data": {
    "content": [{"tool_use_id": "t1", "content": "file content", "is_error": True}]}}
RESULT = {"ts": "2026-11-16T10:00:02+00:00", "type": "ResultMessage", "data": {
    "subtype": "success", "num_turns": 3, "total_cost_usd": 0.5, "is_error": False}}
SYSTEM = {"ts": "2026-11-16T10:00:00+00:00", "type": "SystemMessage", "data": {"subtype": "init"}}


def test_summarize_trace_line_kinds():
    ev = board.summarize_trace_line(json.dumps(ASSISTANT))
    assert [b["kind"] for b in ev["blocks"]] == ["text", "thinking", "tool_use"]
    assert ev["blocks"][2]["tool"] == "Read" and "/a.py" in ev["blocks"][2]["text"]
    ev = board.summarize_trace_line(json.dumps(TOOL_RESULT))
    assert ev["blocks"][0] == {"kind": "tool_result", "error": True, "text": "file content"}
    assert "$0.50" in board.summarize_trace_line(json.dumps(RESULT))["blocks"][0]["text"]
    assert board.summarize_trace_line(json.dumps(SYSTEM)) is None
    assert board.summarize_trace_line("{quebrado") is None


def test_summarize_clips_long_text():
    rec = {"type": "AssistantMessage", "data": {"content": [{"text": "x" * 5000}]}}
    text = board.summarize_trace_line(json.dumps(rec))["blocks"][0]["text"]
    assert len(text) < 700 and text.endswith("(+4400)")


def test_read_trace_is_incremental_and_skips_partial_line(tmp_path):
    p = tmp_path / "trace.jsonl"
    _trace(p, [ASSISTANT])
    events, off = board.read_trace(p, 0)
    assert len(events) == 1 and off == p.stat().st_size

    with p.open("a") as f:
        f.write(json.dumps(RESULT)[:20])  # line still being written
    events, off2 = board.read_trace(p, off)
    assert events == [] and off2 == off
    with p.open("a") as f:
        f.write(json.dumps(RESULT)[20:] + "\n")
    events, off3 = board.read_trace(p, off2)
    assert events[0]["role"] == "result" and off3 == p.stat().st_size


def test_read_trace_resets_when_file_shrinks_and_tails_large_files(tmp_path):
    p = tmp_path / "trace.jsonl"
    _trace(p, [ASSISTANT])
    events, _ = board.read_trace(p, 10_000)
    assert len(events) == 1
    _trace(p, [ASSISTANT] * 200)
    events, off = board.read_trace(p, 0, max_bytes=2000)
    assert 0 < len(events) < 201 and off == p.stat().st_size


def test_trace_files_for_unit_and_stage(tmp_path):
    node = Node(id="S1", kind="story", title="Export orders", stack="java")
    folder = _feature(tmp_path, "f", _factory(nodes=[node]))
    factory = state.load(folder)
    assert board.trace_files(folder, factory, "S1") == {}
    art = folder / "artifacts" / "java" / "s1-export-orders"
    _trace(art / "review-trace.jsonl", [ASSISTANT])
    assert set(board.trace_files(folder, factory, "S1")) == {"reviewer"}  # only the reviewer one
    _trace(art / "trace.jsonl", [ASSISTANT])
    _trace(folder / "artifacts" / "_stages" / "spec-trace.jsonl", [ASSISTANT])
    assert set(board.trace_files(folder, factory, "S1")) == {"implementer", "reviewer"}
    assert set(board.trace_files(folder, factory, "spec")) == {"spec"}
    assert board.trace_files(folder, factory, "S9") == {}


def _result_v1(turns, cost, usage=None):
    rec = {"v": 1, "ts": "2026-11-16T10:00:02+00:00", "kind": "result", "blocks": [],
           "subtype": "success", "is_error": False, "turns": turns, "cost_usd": cost}
    if usage is not None:
        rec["usage"] = usage
    return rec


def _legacy_result(turns, cost, usage):
    return {"ts": "2026-11-16T10:00:02+00:00", "type": "ResultMessage", "data": {
        "subtype": "success", "num_turns": turns, "total_cost_usd": cost, "usage": usage}}


def test_cost_breakdown_splits_first_run_fixes_and_review(tmp_path):
    node = Node(id="S1", kind="story", title="Export orders", stack="java")
    folder = _feature(tmp_path, "f", _factory(nodes=[node]))
    factory = state.load(folder)
    art = folder / "artifacts" / "java" / "s1-export-orders"
    usage = {"input_tokens": 20, "cache_creation_input_tokens": 1000,
             "cache_read_input_tokens": 5000, "output_tokens": 300}
    _trace(art / "trace.jsonl", [ASSISTANT, _result_v1(30, 2.0, usage),
                                 _legacy_result(10, 1.0, usage), _result_v1(5, 0.5)])
    _trace(art / "review-trace.jsonl", [ASSISTANT, _legacy_result(12, 0.4, usage)])
    groups = board.cost_breakdown(board.trace_files(folder, factory, "S1"))
    first, later, review = groups
    assert (first["label"], first["runs"], first["turns"], first["cost_usd"]) == (
        "Implementer, first run", 1, 30, 2.0)
    assert first["tokens"] == {"input": 20, "cache_write": 1000, "cache_read": 5000, "output": 300}
    assert (later["runs"], later["turns"], later["cost_usd"]) == (2, 15, 1.5)
    # one of the two later runs reports no usage: its tokens are left out, not counted as zero
    assert later["tokens"]["cache_read"] == 5000
    assert (review["label"], review["runs"], review["cost_usd"]) == ("Reviewer", 1, 0.4)
    assert board.cost_breakdown({}) == []


def test_cost_breakdown_without_usage_has_no_tokens(tmp_path):
    p = tmp_path / "trace.jsonl"
    _trace(p, [_result_v1(3, 0.5)])
    (group,) = board.cost_breakdown({"implementer": p})
    assert group["tokens"] is None and group["cost_usd"] == 0.5


def test_cost_breakdown_is_refreshed_when_the_trace_grows(tmp_path):
    p = tmp_path / "trace.jsonl"
    _trace(p, [_result_v1(3, 0.5)])
    assert board.cost_breakdown({"implementer": p})[0]["runs"] == 1
    _trace(p, [_result_v1(4, 0.7)])
    groups = board.cost_breakdown({"implementer": p})
    assert [g["runs"] for g in groups] == [1, 1]


def test_card_carries_the_cost_breakdown(tmp_path):
    node = Node(id="S1", kind="story", title="Export orders", stack="java")
    folder = _feature(tmp_path, "f", _factory(nodes=[node]))
    art = folder / "artifacts" / "java" / "s1-export-orders"
    _trace(art / "trace.jsonl", [_result_v1(3, 0.5)])
    card = _cards(board.feature_lane(folder, state.load(folder), str(tmp_path)))["S1"]
    assert card["cost_breakdown"][0]["label"] == "Implementer, first run"


# --------------------------------------------------------------------------- server


@pytest.fixture
def server():
    srv = dashboard.make_server("127.0.0.1", 0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def _get(url: str, host: str | None = None) -> tuple[int, dict | str]:
    req = urllib.request.Request(url, headers={"Host": host} if host else {})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            body = r.read().decode()
            return r.status, json.loads(body) if "json" in r.headers["Content-Type"] else body
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def test_server_board_lists_all_projects_with_lanes(tmp_path, server):
    a = _feature(tmp_path / "api", "orders", _factory(feature="orders"))
    b = _feature(tmp_path / "web", "cart", _factory(feature="cart"))
    registry.register(a, tmp_path / "api")
    registry.register(b, tmp_path / "web")
    registry.register(tmp_path / "gone" / ".specs" / "features" / "x", tmp_path / "gone")

    status, data = _get(server + "/api/board")
    assert status == 200
    assert [c["id"] for c in data["columns"]] == ["backlog", "ready", "running", "human",
                                                  "blocked", "failed", "done"]
    lanes = {l["feature"]: l for l in data["lanes"]}
    assert lanes["orders"]["project"] == "api" and lanes["cart"]["project"] == "web"
    assert lanes["x"]["run_state"] == "orphan" and lanes["x"]["error"]


def test_server_card_and_trace(tmp_path, server):
    node = Node(id="S1", kind="story", title="Export orders", stack="java",
                tests=[TestRun(command="mvn test", passed=False, log=str(tmp_path / "t.log"))])
    (tmp_path / "t.log").write_text("FALHOU: OrdersTest")
    folder = _feature(tmp_path, "f", _factory(nodes=[node]))
    registry.register(folder, tmp_path)
    key = board.feature_key(folder)
    _trace(folder / "artifacts" / "java" / "s1-export-orders" / "trace.jsonl", [ASSISTANT, RESULT])

    status, card = _get(f"{server}/api/card?f={key}&id=S1")
    assert status == 200 and card["data"]["id"] == "S1"
    assert card["test_log_tail"] == "FALHOU: OrdersTest" and card["traces"] == ["implementer"]

    status, tr = _get(f"{server}/api/trace?f={key}&id=S1&who=implementer&offset=0")
    assert status == 200 and len(tr["events"]) == 2 and tr["exists"]
    status, tr2 = _get(f"{server}/api/trace?f={key}&id=S1&who=implementer&offset={tr['offset']}")
    assert tr2["events"] == []
    status, tr3 = _get(f"{server}/api/trace?f={key}&id=S1&who=reviewer&offset=x")
    assert status == 200 and tr3 == {"events": [], "offset": 0, "exists": False}


def test_server_rejects_unknown_ids_and_paths(tmp_path, server):
    folder = _feature(tmp_path, "f", _factory())
    registry.register(folder, tmp_path)
    key = board.feature_key(folder)
    assert _get(f"{server}/api/card?f=/etc/passwd&id=S1")[0] == 404
    assert _get(f"{server}/api/card?f={key}&id=../../x")[0] == 404
    assert _get(f"{server}/api/trace?f={key}&id=S1&who=../../factory.json")[1]["exists"] is False
    assert _get(f"{server}/nada")[0] == 404


def test_server_rejects_foreign_host_header(server):
    assert _get(server + "/api/board", host="evil.example.com")[0] == 403
    assert _get(server + "/api/board", host="localhost:1234")[0] == 200


def test_server_serves_index(server):
    status, body = _get(server + "/")
    assert status == 200 and "<title>wfactory" in body
    assert 'rel="icon"' in body and "/logo.svg" in body


def test_server_serves_logo_and_favicon(server):
    for path in ("/logo.svg", "/favicon.svg"):
        status, body = _get(server + path)
        assert status == 200 and body.lstrip().startswith("<svg")


# --------------------------------------------------------------------------- CLI


def test_cli_dashboard_scan_list_prune(tmp_path, capsys):
    f = _feature(tmp_path / "proj", "feat", _factory())
    assert main(["dashboard", "--scan", str(tmp_path), "--no-serve"]) == 0
    assert "1 feature(s) registered" in capsys.readouterr().out
    assert main(["dashboard", "--list"]) == 0
    assert str(f.resolve()) in capsys.readouterr().out
    (f / state.STATE_FILE).unlink()
    assert main(["dashboard", "--prune", "--no-serve"]) == 0
    assert "1 feature(s) removed" in capsys.readouterr().out
    assert registry.entries() == []


# --------------------------------------------------------------------------- actions


launched_args: list[list[str]] = []


@pytest.fixture
def action_server():
    launched: list[Path] = []
    launched_args.clear()

    def fake_launch(folder: Path, args: list[str], log: Path) -> int:
        launched.append(folder)
        launched_args.append(args)
        return 4242

    srv = dashboard.make_server("127.0.0.1", 0, token="secret", launch=fake_launch)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", launched, srv
    srv.shutdown()
    srv.server_close()


def _post(url: str, body: dict, token: str | None = "secret",
          headers: dict | None = None) -> tuple[int, dict]:
    h = {"Content-Type": "application/json", **(headers or {})}
    if token is not None:
        h["X-WFactory-Token"] = token
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _gated(tmp_path: Path) -> tuple[Path, str]:
    stages = [Stage(name="spec", status=NodeStatus.DONE), Stage(name="plan")]
    folder = _feature(tmp_path, "f", _factory(stages=stages, nodes=[]))
    registry.register(folder, tmp_path)
    return folder, board.feature_key(folder)


def test_index_embeds_token_and_mode(action_server):
    url, _, _ = action_server
    status, body = _get(url + "/")
    assert 'content="secret"' in body and 'name="wf-read-only" content="false"' in body


def test_board_exposes_approve_and_can_run(tmp_path):
    folder, _ = _gated(tmp_path)
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    assert _cards(lane)["spec"]["approve"] == "spec" and _cards(lane)["plan"]["approve"] is None
    assert lane["can_run"] is True
    _write_run(folder)
    assert board.feature_lane(folder, state.load(folder), str(tmp_path))["can_run"] is False


def test_board_readiness_questions_can_be_vouched(tmp_path):
    stages = [Stage(name="readiness", status=NodeStatus.NEEDS_HUMAN, questions=["?"]),
              Stage(name="spec"), Stage(name="plan")]
    folder = _feature(tmp_path, "f", _factory(stages=stages, nodes=[]))
    cards = _cards(board.feature_lane(folder, state.load(folder), str(tmp_path)))
    assert cards["readiness"]["approve"] == "readiness"


def test_approve_endpoint_records_the_gate(tmp_path, action_server):
    url, _, _ = action_server
    folder, key = _gated(tmp_path)
    status, data = _post(url + "/api/approve", {"f": key, "gate": "spec"})
    assert status == 200 and data["ok"]
    assert "spec" in state.load(folder).approvals
    assert state.pending_gate(state.load(folder)) is None


def test_approve_endpoint_rejects_gate_not_ready(tmp_path, action_server):
    url, _, _ = action_server
    folder, key = _gated(tmp_path)
    status, data = _post(url + "/api/approve", {"f": key, "gate": "plan"})
    assert status == 409 and "plan" in data["error"]
    assert _post(url + "/api/approve", {"f": key, "gate": "deploy"})[0] == 400
    assert _post(url + "/api/approve", {"f": "nao-existe", "gate": "spec"})[0] == 404
    assert state.load(folder).approvals == []


@pytest.mark.parametrize("token, headers", [
    (None, {}),  # no token
    ("errado", {}),
    ("secret", {"Origin": "https://evil.example.com"}),
    ("secret", {"Origin": "null"}),
    ("secret", {"Host": "evil.example.com"}),
])
def test_actions_require_token_and_local_origin(tmp_path, action_server, token, headers):
    url, launched, _ = action_server
    folder, key = _gated(tmp_path)
    assert _post(url + "/api/approve", {"f": key, "gate": "spec"}, token, headers)[0] == 403
    assert _post(url + "/api/run", {"f": key}, token, headers)[0] == 403
    assert state.load(folder).approvals == [] and launched == []


def test_actions_accept_local_origin(tmp_path, action_server):
    url, _, _ = action_server
    _, key = _gated(tmp_path)
    port = url.rsplit(":", 1)[1]
    status, _ = _post(url + "/api/approve", {"f": key, "gate": "spec"},
                      headers={"Origin": f"http://localhost:{port}"})
    assert status == 200


def test_actions_reject_bad_bodies(tmp_path, action_server):
    url, _, _ = action_server
    req = urllib.request.Request(url + "/api/approve", data=b"[1, 2]", method="POST",
                                 headers={"X-WFactory-Token": "secret"})
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(req, timeout=5)
    assert exc.value.code == 400
    assert _post(url + "/api/nothing", {})[0] == 404


def test_read_only_server_refuses_actions(tmp_path):
    srv = dashboard.make_server("127.0.0.1", 0, read_only=True, token="secret")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}"
        folder, key = _gated(tmp_path)
        status, data = _post(url + "/api/approve", {"f": key, "gate": "spec"})
        assert status == 403 and "read-only" in data["error"]
        assert 'name="wf-read-only" content="true"' in _get(url + "/")[1]
    finally:
        srv.shutdown()
        srv.server_close()


def test_run_endpoint_launches_once_per_feature(tmp_path, action_server):
    url, launched, _ = action_server
    folder, key = _gated(tmp_path)
    status, data = _post(url + "/api/run", {"f": key})
    assert status == 200 and data["pid"] == 4242 and launched == [folder.resolve()]
    assert data["log"].endswith("artifacts/dashboard-run.log")

    _write_run(folder)  # now a live process runs the feature
    status, data = _post(url + "/api/run", {"f": key})
    assert status == 409 and "already running" in data["error"] and len(launched) == 1


def test_launch_starts_the_cli_detached_without_a_shell(tmp_path, monkeypatch):
    calls = {}

    class FakePopen:
        def __init__(self, args, **kw):
            calls["args"], calls["kw"] = args, kw
            self.pid = 99

    monkeypatch.setattr(dashboard.subprocess, "Popen", FakePopen)
    pid = dashboard._launch(tmp_path, ["run", str(tmp_path)], tmp_path / "artifacts" / "run.log")
    assert pid == 99
    assert calls["args"][1:] == ["-m", "workflow_factory.cli", "run", str(tmp_path)]
    assert calls["kw"]["start_new_session"] is True and calls["kw"]["cwd"] == str(tmp_path)
    assert "shell" not in calls["kw"]
    assert (tmp_path / "artifacts" / "run.log").exists()


# --------------------------------------------------------------------------- documents


def _with_docs(tmp_path: Path) -> Path:
    node = Node(id="S1", kind="story", title="Export orders", stack="java")
    stages = [Stage(name="readiness", status=NodeStatus.DONE), Stage(name="spec", status=NodeStatus.DONE),
              Stage(name="plan", status=NodeStatus.DONE)]
    folder = _feature(tmp_path, "f", _factory(nodes=[node], stages=stages))
    for name in ("plan.md", "notes.md", "prd.md", "spec.md", "codebase-analysis.md"):
        (folder / name).write_text(f"# {name}\n")
    art = folder / "artifacts" / "java" / "s1-export-orders"
    art.mkdir(parents=True)
    (art / "implementation.md").write_text("# impl\n")
    (art / "trace.jsonl").write_text("{}\n")
    return folder


def test_list_docs_orders_feature_docs_then_unit_docs(tmp_path):
    folder = _with_docs(tmp_path)
    assert board.list_docs(folder) == [
        "prd.md", "spec.md", "codebase-analysis.md", "plan.md", "implementation-status.md",
        "notes.md", "artifacts/java/s1-export-orders/implementation.md"]


def test_card_docs_link_each_card_to_its_documents(tmp_path):
    folder = _with_docs(tmp_path)
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    cards = _cards(lane)
    assert cards["readiness"]["docs"] == ["prd.md"]
    assert cards["spec"]["docs"] == ["spec.md", "codebase-analysis.md"]
    assert cards["plan"]["docs"] == ["plan.md"]
    assert cards["S1"]["docs"] == ["artifacts/java/s1-export-orders/implementation.md"]
    assert cards["PR"]["docs"] == ["implementation-status.md"]
    assert lane["docs"] == 7


def test_read_doc_only_serves_listed_markdown(tmp_path):
    folder = _with_docs(tmp_path)
    (tmp_path / "secret.md").write_text("secret")
    (folder / "link.md").symlink_to(tmp_path / "secret.md")
    assert board.read_doc(folder, "prd.md") == "# prd.md\n"
    for bad in ("factory.json", "../secret.md", "link.md", "/etc/hosts",
                "artifacts/java/s1-export-orders/trace.jsonl", "artifacts/../prd.md"):
        with pytest.raises(KeyError):
            board.read_doc(folder, bad)
    assert "link.md" not in board.list_docs(folder)


def test_server_docs_endpoints(tmp_path, server):
    folder = _with_docs(tmp_path)
    registry.register(folder, tmp_path)
    key = board.feature_key(folder)
    status, data = _get(f"{server}/api/docs?f={key}")
    assert status == 200 and data["docs"][0] == "prd.md"
    status, doc = _get(f"{server}/api/doc?f={key}&path=artifacts/java/s1-export-orders/implementation.md")
    assert status == 200 and doc["content"] == "# impl\n"
    assert _get(f"{server}/api/doc?f={key}&path=../factory.json")[0] == 404
    assert _get(f"{server}/api/doc?f={key}&path=factory.json")[0] == 404
    assert _get(f"{server}/api/docs?f=nada")[0] == 404


@pytest.mark.parametrize("stages, integration, gate, expected", [
    ([Stage(name="spec"), Stage(name="plan")], None, "spec", "spec is not ready for approval yet"),
    ([Stage(name="plan")], None, "spec", "this feature has no spec stage"),
    ([], None, "readiness", "this feature has no readiness stage"),
    ([Stage(name="readiness", status=NodeStatus.RUNNING)], None, "readiness", "readiness is running"),
    ([], Integration(status=NodeStatus.RUNNING), "pr",
     "the integration has not finished; there is nothing to publish"),
    ([Stage(name="spec", status=NodeStatus.DONE)], None, "spec", None),
    ([], Integration(status=NodeStatus.DONE), "pr", None),
])
def test_approval_problems_are_reported_in_english(stages, integration, gate, expected):
    f = _factory(stages=stages, nodes=[], **({"integration": integration} if integration else {}))
    assert dashboard._approval_problem(f, gate) == expected


# --------------------------------------------------------------------------- answers


def _waiting(tmp_path: Path, *, session: str | None = "sess-1") -> tuple[Path, str]:
    node = Node(id="S1", kind="story", title="Coupons", status=NodeStatus.NEEDS_HUMAN, attempts=1,
                session_id=session, handoff=Handoff(status="needs_human",
                                                    questions=["Stack with free shipping?"]))
    stages = [Stage(name="readiness", status=NodeStatus.NEEDS_HUMAN, session_id="sess-r",
                    questions=["Partial refunds?"]), Stage(name="spec"), Stage(name="plan")]
    folder = _feature(tmp_path, "f", _factory(nodes=[node], stages=stages))
    registry.register(folder, tmp_path)
    return folder, board.feature_key(folder)


def test_board_marks_answerable_cards(tmp_path):
    folder, _ = _waiting(tmp_path)
    cards = _cards(board.feature_lane(folder, state.load(folder), str(tmp_path)))
    assert cards["S1"]["answer"] is True and cards["readiness"]["answer"] is True
    assert cards["spec"]["answer"] is False and cards["PR"]["answer"] is False
    folder2, _ = _waiting(tmp_path / "other", session=None)
    assert _cards(board.feature_lane(folder2, state.load(folder2), str(tmp_path)))["S1"]["answer"] is False


@pytest.mark.parametrize("item, then_run, expected_args", [
    ("S1", True, ["--then-run", "--wait-on-limit"]),
    ("S1", False, []),
    ("readiness", True, ["--then-run", "--wait-on-limit"]),
])
def test_answer_endpoint_saves_the_answers_and_resumes_the_agent(tmp_path, action_server, item,
                                                                 then_run, expected_args):
    url, launched, _ = action_server
    folder, key = _waiting(tmp_path)
    status, data = _post(url + "/api/answer", {"f": key, "id": item, "then_run": then_run,
                                                "text": "  1. Yes, it stacks.\n→ only above $50  "})
    assert status == 200 and data["pid"] == 4242 and data["then_run"] is then_run
    saved = Path(data["answers"])
    assert saved.parent == folder / "artifacts" / "answers" and saved.name.startswith(item.lower())
    assert saved.read_text() == "1. Yes, it stacks.\n→ only above $50\n"
    assert launched == [folder.resolve()]
    assert launched_args == [["answer", str(folder), item, "--file", str(saved), *expected_args]]


def test_answer_endpoint_does_not_chain_a_run_while_one_is_alive(tmp_path, action_server):
    url, _, _ = action_server
    folder, key = _waiting(tmp_path)
    _write_run(folder)
    status, data = _post(url + "/api/answer", {"f": key, "id": "S1", "text": "yes", "then_run": True})
    assert status == 200 and data["then_run"] is False and "--then-run" not in launched_args[0]


@pytest.mark.parametrize("item, text, status, message", [
    ("S1", "   ", 400, "empty"),
    ("S1", "x" * (dashboard.MAX_ANSWER_CHARS + 1), 413, "longer than"),
    ("S9", "yes", 409, "unknown unit or stage: S9"),
    ("spec", "yes", 409, "spec is not waiting for an answer (status: pending)"),
])
def test_answer_endpoint_rejects_bad_requests(tmp_path, action_server, item, text, status, message):
    url, launched, _ = action_server
    folder, key = _waiting(tmp_path)
    got, data = _post(url + "/api/answer", {"f": key, "id": item, "text": text})
    assert got == status and message in data["error"]
    assert launched == [] and not (folder / "artifacts" / "answers").exists()


def test_answer_endpoint_needs_a_session_and_the_token(tmp_path, action_server):
    url, launched, _ = action_server
    folder, key = _waiting(tmp_path, session=None)
    got, data = _post(url + "/api/answer", {"f": key, "id": "S1", "text": "yes"})
    assert got == 409 and "no session to resume" in data["error"]
    assert _post(url + "/api/answer", {"f": key, "id": "S1", "text": "yes"}, token="wrong")[0] == 403
    assert launched == []


def test_cli_answer_then_run_continues_the_feature(tmp_path, monkeypatch, capsys):
    from workflow_factory import engine, pipeline
    folder, _ = _waiting(tmp_path)
    calls = []
    monkeypatch.setattr(engine, "answer_unit", lambda f, i, t: calls.append(("answer", i, t)))
    monkeypatch.setattr(pipeline, "advance",
                        lambda f, **kw: calls.append(("advance",)) or pipeline.Outcome(4, "gate spec"))
    answers = tmp_path / "a.md"
    answers.write_text("yes")
    assert main(["answer", str(folder), "S1", "--file", str(answers), "--then-run"]) == 4
    assert calls == [("answer", "S1", "yes"), ("advance",)]
    assert "result: gate — gate spec" in capsys.readouterr().out
    assert not (folder / heartbeat.RUN_FILE).exists()  # heartbeat removed at the end


def test_the_lane_carries_the_cost_of_the_whole_development(tmp_path):
    """Total and where it went (kinds of run across every card, plus the feature verification)."""
    from workflow_factory import board
    from workflow_factory.models import Factory, Node, NodeStatus, Stage, Verification
    f = Factory(feature="feat", nodes=[Node(id="E1", kind="enabler", title="Schema", cost_usd=0.7, status=NodeStatus.DONE),
                                       Node(id="S1", kind="story", title="Export", cost_usd=0.3, status=NodeStatus.DONE)],
                stages=[Stage(name="plan", cost_usd=0.4, status=NodeStatus.DONE)],
                verification=Verification(status=NodeStatus.DONE, cost_usd=0.25))
    cards = [{"id": "plan", "title": "Plan", "type": "stage", "cost_usd": 0.4,
              "cost_breakdown": [{"label": "Agent runs", "runs": 1, "turns": 4, "cost_usd": 0.4, "tokens": None}]},
             {"id": "E1", "title": "Schema", "type": "enabler", "cost_usd": 0.7,
              "cost_breakdown": [{"label": "Implementer, first run", "runs": 1, "turns": 5, "cost_usd": 0.5,
                                  "tokens": {"input": 10, "cache_write": 1, "cache_read": 2, "output": 3}},
                                 {"label": "Reviewer", "runs": 1, "turns": 2, "cost_usd": 0.2, "tokens": None}]},
             {"id": "S1", "title": "Export", "type": "story", "cost_usd": 0.3,
              "cost_breakdown": [{"label": "Implementer, first run", "runs": 1, "turns": 3, "cost_usd": 0.3,
                                  "tokens": {"input": 5, "cache_write": 0, "cache_read": 1, "output": 2}}]},
             {"id": "PR", "title": "Integration and pull request", "type": "integration", "cost_usd": 0.0}]
    out = board.lane_cost(f, cards)
    assert out["cost_usd"] == 1.65  # 0.7 + 0.3 + 0.4 + the verification's 0.25
    groups = {g["label"]: g for g in out["cost_breakdown"]}
    assert groups[board.STAGES_LABEL]["cost_usd"] == 0.4  # the stage's "Agent runs" is named for what it is
    first = groups["Implementer, first run"]
    assert (first["runs"], first["turns"], first["cost_usd"]) == (2, 8, 0.8)
    assert first["tokens"] == {"input": 15, "cache_write": 1, "cache_read": 3, "output": 5}  # summed across units
    assert groups["Reviewer"]["tokens"] is None
    assert "cost_by_card" not in out  # the overview only: no card-by-card list


# --------------------------------------------------------------------------- revise and suggestions


def _at_gate(tmp_path: Path, **spec) -> tuple[Path, str]:
    from workflow_factory.models import Suggestion
    sg = [Suggestion(id="s1", label="Add a rate limit scenario"),
          Suggestion(id="u1", label="Run S1 again", kind="run", target="S1")]
    stages = [Stage(name="readiness", status=NodeStatus.DONE, provided=True),
              Stage(name="spec", status=NodeStatus.DONE, suggestions=sg, **spec), Stage(name="plan")]
    folder = _feature(tmp_path, "f", _factory(nodes=[], stages=stages))
    registry.register(folder, tmp_path)
    return folder, board.feature_key(folder)


def test_board_offers_revise_and_suggestions_at_the_gate_only(tmp_path):
    folder, _ = _at_gate(tmp_path)
    cards = _cards(board.feature_lane(folder, state.load(folder), str(tmp_path)))
    assert cards["spec"]["revise"] == "spec" and cards["spec"]["approve"] == "spec"
    assert [s["id"] for s in cards["spec"]["suggestions"]] == ["s1", "u1"]
    assert cards["plan"]["revise"] is None and cards["plan"]["suggestions"] == []
    assert cards["readiness"]["revise"] is None  # provided: not the factory's document


def test_revise_endpoint_saves_the_feedback_and_starts_the_revision(tmp_path, action_server):
    url, launched, _ = action_server
    folder, key = _at_gate(tmp_path)
    status, data = _post(url + "/api/revise", {"f": key, "stage": "spec", "text": "  add refunds  "})
    assert status == 200 and data["pid"] == 4242
    saved = Path(data["feedback"])
    assert saved.read_text() == "add refunds\n" and saved.parent == folder / "artifacts" / "answers"
    assert launched_args[-1] == ["revise", str(folder), "spec", "--file", str(saved)]


@pytest.mark.parametrize("stage, text, status, message", [
    ("spec", "  ", 400, "empty"),
    ("plan", "x", 409, "plan is not waiting at its gate"),
    ("pr", "x", 409, "only readiness, spec and plan"),
])
def test_revise_endpoint_rejects_bad_requests(tmp_path, action_server, stage, text, status, message):
    url, launched, _ = action_server
    _, key = _at_gate(tmp_path)
    got, data = _post(url + "/api/revise", {"f": key, "stage": stage, "text": text})
    assert got == status and message in data["error"] and launched == []


def test_revise_endpoint_waits_for_a_live_run_and_needs_the_token(tmp_path, action_server):
    url, launched, _ = action_server
    folder, key = _at_gate(tmp_path)
    assert _post(url + "/api/revise", {"f": key, "stage": "spec", "text": "x"}, token="bad")[0] == 403
    _write_run(folder)
    got, data = _post(url + "/api/revise", {"f": key, "stage": "spec", "text": "x"})
    assert got == 409 and "is running" in data["error"] and launched == []


def test_action_endpoint_takes_a_suggestion(tmp_path, action_server):
    url, _, _ = action_server
    folder, key = _at_gate(tmp_path)
    got, data = _post(url + "/api/action", {"f": key, "stage": "spec", "id": "s1"})
    assert got == 200 and launched_args[-1] == ["act", str(folder), "spec", "s1"]
    got, data = _post(url + "/api/action", {"f": key, "stage": "spec", "id": "zz"})
    assert got == 404 and "no suggestion `zz`" in data["error"]


def test_the_page_uses_its_own_modal_not_the_browser_dialogs():
    """Questions, requests for changes and confirmations share one form modal: no `prompt()`,
    `confirm()` or `alert()` of the browser, and no free-text textarea for the answers."""
    html = (Path(__file__).resolve().parents[1] / "src" / "workflow_factory" / "dashboard.html").read_text()
    for call in ("prompt(", "confirm(", "alert("):
        assert call not in html.replace("askConfirm(", "").replace("openModal(", ""), call
    assert 'id="modal"' in html and "openAnswerModal" in html and "answer-text" not in html


def test_the_page_has_a_full_screen_trace_view():
    html = (Path(__file__).resolve().parents[1] / "src" / "workflow_factory" / "dashboard.html").read_text()
    for needle in ('id="term"', "openTerm(", "data-term-card", "data-term-open", 'id="term-follow"'):
        assert needle in html, needle


def test_the_page_has_line_comments_and_the_document_beside_the_form():
    html = (Path(__file__).resolve().parents[1] / "src" / "workflow_factory" / "dashboard.html").read_text()
    for needle in ("enableComments(", "composeReview(", "data-line", "mountSideDocs(", "docsReviewCtx(", 'id="docs-review"'):
        assert needle in html, needle
    # the buttons of the document tree sit inside the form: they must not submit it
    assert 'nav += `<button type="button"' in html


def test_draft_documents_can_be_reviewed_and_the_answer_fields_are_tall():
    html = (Path(__file__).resolve().parents[1] / "src" / "workflow_factory" / "dashboard.html").read_text()
    for needle in ("docStatus(", 'kind: "copy"', "copyReview(", "📋 Copy review", "rows: doc ? 8 : 6"):
        assert needle in html, needle


# --------------------------------------------------------------------------- discovery

def _discovery(tmp_path, **docs):
    folder = _feature(tmp_path, "2026-12-19-export", Factory(feature="2026-12-19-export", discovery=True))
    for name, status in docs.items():
        (folder / f"{name}.md").write_text(f"---\nstatus: {status}\n---\n# {name}\n")
    return folder


@pytest.mark.parametrize("docs, phase, columns", [
    ({}, "prd", {"readiness": "ready", "spec": "backlog", "plan": "backlog"}),
    ({"prd": "draft"}, "prd", {"readiness": "human", "spec": "backlog", "plan": "backlog"}),
    ({"prd": "approved"}, "spec", {"readiness": "done", "spec": "ready", "plan": "backlog"}),
    ({"prd": "approved", "spec": "draft"}, "spec", {"readiness": "done", "spec": "human", "plan": "backlog"}),
    ({"prd": "approved", "spec": "approved", "plan": "approved"}, "ready",
     {"readiness": "done", "spec": "done", "plan": "done"}),
])
def test_board_shows_a_discovery_feature_by_its_documents(tmp_path, docs, phase, columns):
    folder = _discovery(tmp_path, **docs)
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    assert lane["run_state"] == "discovery" and lane["can_run"] is False
    assert lane["discovery"]["phase"] == phase
    assert {c["id"]: c["column"] for c in lane["cards"]} == columns


def test_a_discovery_feature_cannot_run_but_init_replaces_it(tmp_path, capsys):
    folder = _discovery(tmp_path, prd="approved")
    assert main(["run", str(folder)]) != 0
    assert "discovery" in capsys.readouterr().err
    assert state.is_discovery(folder)


def test_init_replaces_the_discovery_file_without_force(tmp_path):
    import subprocess
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    folder = _discovery(tmp_path, prd="approved", spec="approved", plan="approved")
    (folder / "plan.md").write_text("---\nstatus: approved\n---\n# Plan\n\n## Story 1: Export\n\n- [ ] task\n")
    assert main(["init", str(folder), "--repo", str(tmp_path), "--no-commit"]) == 0
    assert not state.is_discovery(folder) and state.load(folder).discovery is False


def test_status_of_a_discovery_feature_names_the_phase(tmp_path):
    folder = _discovery(tmp_path, prd="approved", spec="draft")
    text = state.render_status(state.load(folder), folder)
    assert "reviewing the Spec" in text and "wfactory init" in text


def test_the_page_labels_the_discovery_state():
    html = (Path(__file__).resolve().parents[1] / "src" / "workflow_factory" / "dashboard.html").read_text()
    assert 'discovery: "discovery"' in html and "l.discovery" in html


def test_approving_warns_about_line_comments_that_would_be_left_behind():
    html = (Path(__file__).resolve().parents[1] / "src" / "workflow_factory" / "dashboard.html").read_text()
    for needle in ("not sent", "Request changes with the comments", "Approve anyway"):
        assert needle in html, needle


def test_the_plus_of_the_reading_view_opens_the_request_changes_form_on_that_line():
    html = (Path(__file__).resolve().parents[1] / "src" / "workflow_factory" / "dashboard.html").read_text()
    for needle in ("let sideFocus", "sideFocus = {path: docsState.path", 'c.kind === "copy"'):
        assert needle in html, needle


def test_the_verification_report_can_be_commented_and_copied():
    html = (Path(__file__).resolve().parents[1] / "src" / "workflow_factory" / "dashboard.html").read_text()
    for needle in ('x.approve === "verify"', 'endsWith("/verify.md")', "card ? card.id : gate"):
        assert needle in html, needle


# --------------------------------------------------------------------------- fix at the verify gate

def _verified(tmp_path, **kw):
    from workflow_factory.models import VerifyResult
    wt = tmp_path / "integration"
    wt.mkdir()
    f = _factory(nodes=[Node(id="S1", kind="story", title="Export", stack="java", status=NodeStatus.DONE)])
    f.integration.status, f.integration.branch, f.integration.worktree = NodeStatus.DONE, "factory/x", str(wt)
    f.verification.status = NodeStatus.DONE
    f.verification.result = VerifyResult(verdict="approved", summary="ok", assessment="approved_with_minor_fixes",
                                         findings=[Finding(severity="high", description="boom", file="a.py", line=3)])
    f.verification.report = "artifacts/_verify/verify.md"
    for k, v in kw.items():
        setattr(f.policy, k, v)
    return _feature(tmp_path, "export", f)


def test_the_verify_gate_offers_to_fix_the_findings(tmp_path):
    folder = _verified(tmp_path)
    lane = board.feature_lane(folder, state.load(folder), str(tmp_path))
    fix = _cards(lane)["PR"]["fix"]
    assert fix["round"] == 1 and fix["blocking"] == ["F1"] and fix["findings"][0]["severity"] == "high"
    (tmp_path / "x").mkdir()
    off = _verified(tmp_path / "x", max_verify_fix_rounds=0)
    assert _cards(board.feature_lane(off, state.load(off), str(tmp_path)))["PR"]["fix"] is None


def test_fix_action_saves_the_feedback_and_starts_wfactory_fix(tmp_path):
    folder = _verified(tmp_path)
    registry.register(folder, tmp_path)
    key = board.feature_key(folder)
    seen = {}

    def launch(f, args, log):
        seen["args"] = args
        return 4242
    out = dashboard.fix_action(key, "  rename the helper ", ["F1", "bad id!"], launch)
    assert out["pid"] == 4242 and Path(out["feedback"]).read_text().strip() == "rename the helper"
    assert seen["args"][0] == "fix" and seen["args"][-2:] == ["--finding", "F1"] and "bad id!" not in seen["args"]


def test_fix_action_refuses_when_it_cannot_fix(tmp_path):
    folder = _verified(tmp_path, max_verify_fix_rounds=0)
    registry.register(folder, tmp_path)
    with pytest.raises(dashboard.ActionError, match="off in this policy"):
        dashboard.fix_action(board.feature_key(folder), "x", None, lambda *a: 1)


def test_the_page_can_apply_fixes_at_the_verify_gate():
    html = (Path(__file__).resolve().parents[1] / "src" / "workflow_factory" / "dashboard.html").read_text()
    for needle in ("fixFindings(", "data-fix=", '"/api/fix"', "🛠 Apply fixes", 'kind: v.fix ? "fix" : "copy"'):
        assert needle in html, needle
