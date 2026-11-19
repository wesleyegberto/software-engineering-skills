"""Generate sample features to try `wfactory dashboard` without running agents.

    uv run python scripts/demo_dashboard.py --dir /tmp/wf-demo           # generate only
    uv run python scripts/demo_dashboard.py --dir /tmp/wf-demo --live    # generate and simulate a run

Everything stays inside --dir, including the registry (`<dir>/state`): the user's real
registry is never touched. Running it again rewrites the same files.

With --live, the process keeps the heartbeat of `ecommerce/export-orders` and appends to the
trace of S1 every 2 s, as an agent would. Ctrl+C stops it: S1 stays `running` with no live
process and the board shows "process dead", as after a crash.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

NOW = datetime.now(timezone.utc)


def ago(minutes: float) -> str:
    return (NOW - timedelta(minutes=minutes)).isoformat(timespec="seconds")


def trace_rec(kind: str, content: list[dict] | dict, minutes: float = 0) -> dict:
    data = content if isinstance(content, dict) else {"content": content}
    return {"ts": ago(minutes), "type": kind, "data": data}


def say(text: str, m: float = 0) -> dict:
    return trace_rec("AssistantMessage", [{"text": text}], m)


def tool(name: str, inp: dict, m: float = 0, tid: str = "t") -> dict:
    return trace_rec("AssistantMessage", [{"id": tid, "name": name, "input": inp}], m)


def result(text: str, m: float = 0, tid: str = "t", error: bool = False) -> dict:
    return trace_rec("UserMessage", [{"tool_use_id": tid, "content": text, "is_error": error}], m)


def done(m: float, cost: float, turns: int) -> dict:
    return trace_rec("ResultMessage", {"subtype": "success", "num_turns": turns,
                                       "total_cost_usd": cost, "is_error": False}, m)


def write_trace(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))


SPEC = """---
title: Export orders
status: approved
size: M
prd: prd.md
---
# Spec: Export orders

## Use Cases

### UC-1: Export orders of a date range ← J-1
**Actor:** store manager · **Preconditions:** signed in, store has orders

**Scenarios:**
- **SC-1 — Exports the orders of the range as CSV** `[integration]` ← VC-1
  - Given 3 orders between 2026-01-01 and 2026-01-07
  - When the manager exports that range
  - Then the file has a header row and 3 order rows
- **SC-2 — Rejects an inverted range** `[unit]` ← BR-1
  - Given a range from 2026-01-07 to 2026-01-01
  - When the manager exports it
  - Then the export is refused with `INVALID_RANGE`

## API Contract
- **API-1:** `POST /exports` — starts an export; 202 with the export id; 400 `INVALID_RANGE`.

```java
public interface OrderExporter {
    void export(LocalDate from, LocalDate to, OutputStream out);
}
```

## PRD Coverage
| PRD id | Covered by |
|--------|------------|
| J-1 | UC-1 |
| VC-1 | SC-1 |
| BR-1 | SC-2 |

See the [PRD](prd.md) and the [plan](plan.md).
"""

PRD = """---
title: Export orders
status: approved
---
# PRD: Export orders

## Problem
Store managers copy orders by hand into spreadsheets every Monday.

## Goals and Success Metrics
1. Cut the weekly manual export from **2 hours** to *one click*.
2. Keep exports for 30 days.

## User Journeys
### J-1: Export a week of orders
**Actor:** store manager · **Trigger:** weekly closing · **Outcome:** a CSV for finance

## Business Rules
- **BR-1:** the start of the range comes before its end.

## Validation Criteria
- **VC-1:** the manager gets every order of the chosen range in one CSV file ← J-1

## Scope and Out of Scope
> The exporter already streams rows; the spec reuses it.

**Out of scope:** XLSX format, scheduled exports.
"""

PLAN = """# Plan: Export orders

## Architectural Decisions
Use the existing `OrderExporter`; store files in S3 with a 30-day lifecycle rule.

---

## Enabler 1: Exports table
**Blocks:** Story 1, Story 2

### Tasks
1. [x] **[Database]** add the `exports` table
2. [x] **[Database]** index by `store_id, created_at`

## Story 1: Export orders as CSV
**Depends on:** Enabler 1

### Acceptance Criteria
- [ ] the CSV has a header row
- [ ] commas inside fields are escaped

## Story 2: List exports
**Depends on:** Enabler 1

### Acceptance Criteria
- [ ] the list is paginated (20 per page)
"""

IMPLEMENTATION = """# Implementation: S2 — List exports

## What changed
- `ExportController#list` returns the exports of the store
- `ExportListTest` covers the empty list and the first page

## Pending
- [ ] Pagination (criterion not met — see review)
"""


def seed(root: Path) -> Path:
    from workflow_factory import prompts, registry, state
    from workflow_factory.models import (Factory, Finding, Handoff, Integration, Node, NodeStatus,
                                        Policy, Review, Stage, TestRun)

    def feature(project: str, f: Factory) -> Path:
        folder = root / project / ".specs" / "features" / f.feature
        folder.mkdir(parents=True, exist_ok=True)
        state.save(folder, f)
        registry.register(folder, root / project)
        return folder

    def test_log(folder: Path, node: Node, text: str) -> str:
        p = prompts.artifacts_dir(folder, node) / "test-output.log"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return str(p)

    # 1. ecommerce / export-orders — live run (with --live), units in several states
    e1 = Node(id="E1", kind="enabler", title="Exports table", stack="java",
              status=NodeStatus.DONE, attempts=1, cost_usd=0.42, started_at=ago(55),
              finished_at=ago(41), tests=[TestRun(command="mvn test", passed=True, duration_s=48)],
              reviews=[Review(verdict="approved", summary="migration looks good")])
    s1 = Node(id="S1", kind="story", title="Export orders as CSV", stack="java",
              depends_on=["E1"], status=NodeStatus.RUNNING, attempts=1, cost_usd=0.31,
              started_at=ago(12))
    s2 = Node(id="S2", kind="story", title="List exports", stack="java", depends_on=["E1"],
              status=NodeStatus.BLOCKED, attempts=1, cost_usd=0.88, started_at=ago(38),
              finished_at=ago(20),
              handoff=Handoff(status="done", criteria_unmet=["the list is paginated (20 per page)"]),
              reviews=[Review(verdict="changes_requested", findings=[
                  Finding(severity="high", file="src/main/java/ExportController.java", line=42,
                          description="endpoint without pagination loads every export"),
                  Finding(severity="low", file="src/test/java/ExportListTest.java",
                          description="generic test name")])])
    s3 = Node(id="S3", kind="story", title="Download exported file", stack="java",
              depends_on=["S1", "S2"])
    s4 = Node(id="S4", kind="story", title="Notify when the export finishes", stack="java",
              depends_on=["E1"])
    export = Factory(feature="export-orders", base_branch="main", nodes=[e1, s1, s2, s3, s4])
    folder = root / "ecommerce" / ".specs" / "features" / "export-orders"
    s2.tests = [TestRun(command="mvn test", passed=False, exit_code=1, duration_s=61,
                        log=test_log(folder, s2, "[ERROR] Tests run: 14, Failures: 3\n"
                                     "[ERROR] ExportListTest.listsSecondPage:58 expected 20 but was 57\n"
                                     "[ERROR] ExportListTest.emptyList:31 NullPointer\n"))]
    export_folder = feature("ecommerce", export)
    (export_folder / "spec.md").write_text(SPEC)
    (export_folder / "prd.md").write_text(PRD)
    (export_folder / "plan.md").write_text(PLAN)
    impl = prompts.artifacts_dir(export_folder, s2) / "implementation.md"
    impl.parent.mkdir(parents=True, exist_ok=True)
    impl.write_text(IMPLEMENTATION)
    art = prompts.artifacts_dir(export_folder, s1)
    write_trace(art / "trace.jsonl", [
        say("Reading OrderExporter and the existing tests before changing anything.", 11.5),
        tool("Read", {"file_path": "src/main/java/com/ecommerce/export/OrderExporter.java"}, 11.4, "t1"),
        result("public class OrderExporter {\n  public byte[] export(List<Order> orders) {...}\n}", 11.3, "t1"),
        trace_rec("AssistantMessage", [{"thinking": "the CSV needs a header row and comma escaping",
                                        "signature": ""}], 10),
        tool("Write", {"file_path": "src/main/java/com/ecommerce/export/CsvOrderWriter.java"}, 9, "t2"),
        result("ok", 8.9, "t2"),
        tool("Bash", {"command": "mvn -q test -Dtest=CsvOrderWriterTest"}, 8, "t3"),
        result("Tests run: 6, Failures: 1 - escapesCommas expected \"a,b\" but was a,b", 7, "t3", True),
        say("One test failed on comma escaping; fixing the writer.", 6.5),
    ])
    write_trace(prompts.artifacts_dir(export_folder, s2) / "review-trace.jsonl", [
        say("Reviewing the S2 diff against the acceptance criteria.", 22),
        tool("Read", {"file_path": "src/main/java/ExportController.java"}, 21.8, "r1"),
        result("@GetMapping(\"/exports\") List<Export> all() { return repo.findAll(); }", 21.7, "r1"),
        say("The endpoint does not paginate; criterion 'paginated list' is not met.", 21),
        done(20.5, 0.12, 7),
    ])

    # 2. ecommerce / refunds — readiness with questions for a person
    feature("ecommerce", Factory(feature="refunds", stages=[
        Stage(name="readiness", status=NodeStatus.NEEDS_HUMAN, attempts=1, cost_usd=0.11,
              session_id="demo-readiness-session",
              questions=["Are partial refunds allowed, or only the full amount?",
                         "Who approves refunds above $1,000?"]),
        Stage(name="spec"), Stage(name="plan")]))

    # 3. web-checkout / cart-coupons — waiting for a person, failed, retry and attempts exhausted
    feature("web-checkout", Factory(feature="cart-coupons", base_branch="develop",
                                    policy=Policy(max_attempts=2), nodes=[
        Node(id="E1", kind="enabler", title="Coupon model", stack="react",
             status=NodeStatus.DONE, attempts=1, cost_usd=0.21),
        Node(id="S1", kind="story", title="Apply coupon to cart", stack="react",
             depends_on=["E1"], status=NodeStatus.NEEDS_HUMAN, attempts=1, cost_usd=0.35,
             session_id="demo-implementer-session",
             handoff=Handoff(status="needs_human",
                             questions=["Can a coupon be combined with free shipping?"],
                             notes="Validation is done; the stacking rule is still missing.")),
        Node(id="S2", kind="story", title="Remove coupon", stack="react", depends_on=["E1"],
             status=NodeStatus.FAILED, attempts=1, cost_usd=0.5,
             error="timeout: the agent ran past 3600 s"),
        Node(id="S3", kind="story", title="Show discount in the summary", stack="react",
             depends_on=["E1"], status=NodeStatus.BLOCKED, attempts=2, cost_usd=1.12,
             error="review not approved after 2 rounds",
             permission_denials=["Bash(git push:*)"]),
        Node(id="S4", kind="story", title="Coupon via link", stack="react", depends_on=["S1"]),
    ]))

    # 4. web-checkout / dark-mode — complete, with a PR
    feature("web-checkout", Factory(feature="dark-mode", base_branch="main", nodes=[
        Node(id="S1", kind="story", title="Dark theme", stack="react", status=NodeStatus.DONE,
             attempts=1, cost_usd=0.48, tests=[TestRun(command="npm test", passed=True)],
             reviews=[Review(verdict="approved")])],
        integration=Integration(status=NodeStatus.DONE, branch="factory/dark-mode/integration",
                                merged=["S1"], pushed=True,
                                pr_url="https://github.com/acme/web-checkout/pull/42")))

    # 5. web-checkout / search-v2 — integrated, waiting at the pr gate
    feature("web-checkout", Factory(feature="search-v2", base_branch="main", nodes=[
        Node(id="E1", kind="enabler", title="Search index", stack="nextjs",
             status=NodeStatus.DONE, attempts=1, cost_usd=0.6),
        Node(id="S1", kind="story", title="Search with filters", stack="nextjs", depends_on=["E1"],
             status=NodeStatus.DONE, attempts=2, cost_usd=1.3)],
        integration=Integration(status=NodeStatus.DONE, branch="factory/search-v2/integration",
                                merged=["E1", "S1"],
                                tests=[TestRun(command="npm test", passed=True)])))

    # 6. billing-py / invoices — crash: unit running with no live process
    feature("billing-py", Factory(feature="invoices", nodes=[
        Node(id="E1", kind="enabler", title="Invoice model", stack="python",
             status=NodeStatus.RUNNING, attempts=1, cost_usd=0.17, started_at=ago(140)),
        Node(id="S1", kind="story", title="Issue invoice as PDF", stack="python",
             depends_on=["E1"])]))

    # 7. registered, but the folder is gone: shows up as an orphan
    registry.register(root / "legacy-app" / ".specs" / "features" / "old-feature",
                      root / "legacy-app")
    return export_folder


LIVE_EVENTS = [
    lambda: tool("Read", {"file_path": "src/test/java/com/ecommerce/export/CsvOrderWriterTest.java"}, tid="l1"),
    lambda: result("@Test void escapesCommas() { ... }", tid="l1"),
    lambda: say("Escaping must wrap the field in quotes when it contains a comma."),
    lambda: tool("Edit", {"file_path": "src/main/java/com/ecommerce/export/CsvOrderWriter.java"}, tid="l2"),
    lambda: result("ok", tid="l2"),
    lambda: tool("Bash", {"command": "mvn -q test -Dtest=CsvOrderWriterTest"}, tid="l3"),
    lambda: result("Tests run: 6, Failures: 0", tid="l3"),
    lambda: say("Writer tests pass; moving on to the export endpoint."),
]


def live(folder: Path) -> None:
    from workflow_factory import heartbeat, prompts, state

    node = state.load(folder).node("S1")
    trace = prompts.artifacts_dir(folder, node) / "trace.jsonl"
    print("simulating a run in ecommerce/export-orders (Ctrl+C to stop)...")
    with heartbeat.beat(folder, "run", interval=2):
        try:
            for make in itertools.cycle(LIVE_EVENTS):
                rec = make()
                rec["ts"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                with trace.open("a") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                time.sleep(2)
        except KeyboardInterrupt:
            pass
    print("stopped: S1 stays `running` with no process; the board should show 'process dead'")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dir", type=Path, required=True, help="where to create the projects and the registry")
    p.add_argument("--live", action="store_true", help="simulate a live run after generating")
    a = p.parse_args()
    root = a.dir.expanduser().resolve()
    os.environ["WFACTORY_STATE_DIR"] = str(root / "state")  # never the real registry
    folder = seed(root / "projects")
    print(f"sample data in {root / 'projects'}\n"
          f"open the board with:\n  WFACTORY_STATE_DIR={root / 'state'} uv run wfactory dashboard --open")
    if a.live:
        live(folder)
    return 0


if __name__ == "__main__":
    sys.exit(main())
