"""Factory CLI: init, run, status, next, approve, answer, reset, run-unit, clean, dashboard."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from contextlib import contextmanager
from collections.abc import Iterator
from pathlib import Path

from . import (agents, coverage, engine, heartbeat, inbox, pipeline, plan, profiles, registry, resolution,
               stacks, state, tester, worktree)
from .models import DEFAULT_MODELS, Autonomy, Factory, NodeStatus, ProjectRef
from .worktree import WorktreeError

STAGES = ("readiness", "spec", "prd", "plan")  # "prd": name of the spec stage before workflow 2.0


def _register(folder: Path, repo: Path | None = None) -> None:
    """Registers the feature for the dashboard. Never makes the command fail."""
    try:
        registry.register(folder, repo or engine.repo_root(folder))
    except OSError as exc:
        print(f"warning: could not register the feature for the dashboard: {exc}",
              file=sys.stderr)


@contextmanager
def _running(folder: Path, command: str, *, exclusive: bool = True) -> Iterator[None]:
    """Registers the feature and keeps the heartbeat while the command runs agents.

    `exclusive` refuses to start while another live process runs the feature (two schedulers
    would fight over the same units). Answering one unit is not exclusive: the dashboard does it
    while a run goes on.
    """
    folder = folder.resolve()
    if state.is_discovery(folder):
        raise engine.UnitError(f"{folder.name} is still in discovery: the factory starts after "
                               f"`wfactory init {folder}`, once the PRD, spec or plan are ready")
    if exclusive:
        live, info = heartbeat.liveness(folder)
        if live == "alive" and info and info.get("pid") != os.getpid():
            raise engine.UnitError(
                f"another wfactory process is running this feature (pid {info.get('pid')}, "
                f"`{info.get('command')}`, since {info.get('started_at')}); wait for it to end "
                "or stop it first")
    _register(folder)
    with heartbeat.beat(folder, command):
        yield


def _dashboard(a: argparse.Namespace) -> int:
    from . import dashboard

    for root in a.scan or []:
        found = registry.scan(root)
        print(f"{root}: {len(found)} feature(s) registered")
    if a.prune:
        gone = registry.prune()
        print(f"{len(gone)} feature(s) removed from the registry"
              + "".join(f"\n  {e.folder}" for e in gone))
    if a.list:
        for e in registry.entries():
            print(f"{'ok    ' if e.exists else 'orphan'}  {e.folder}")
        return 0
    if a.no_serve:
        return 0
    if a.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"warning: the dashboard is reachable on {a.host}; it exposes paths, errors and agent "
              "traces" + ("" if a.read_only else ", and lets anyone with the page answer, approve gates and "
                          "start runs (use --read-only)"), file=sys.stderr)
    dashboard.serve(a.host, a.port, open_browser=a.open, read_only=a.read_only)
    return 0


def _feature_branch(folder: Path, repo: Path, base: str | None) -> tuple[str | None, str | None]:
    """Picks the pull request base and the feature branch, checking the latter out if needed.

    On the base branch, creates `feature/<folder>` and checks it out (the feature folder goes
    along, as with `git switch`). On any other branch, that branch is the feature branch.
    Returns (base, feature branch); (base, None) when there is nothing to branch from.
    """
    if worktree.toplevel(repo) is None or not worktree.has_commits(repo):
        return worktree.current_branch(repo), None
    try:
        rel = str(folder.relative_to(repo))
    except ValueError:
        print("warning: the feature folder is outside the repository; no feature branch is used",
              file=sys.stderr)
        return worktree.current_branch(repo), None
    current = worktree.current_branch(repo)
    if current is None:
        raise engine.UnitError("the project is on a detached HEAD; check out a branch and run "
                               "`wfactory init` again")
    base = base or worktree.default_branch(repo) or current
    if current != base:
        return base, current
    branch = f"feature/{folder.name}"
    if worktree.branch_exists(repo, branch):
        raise engine.UnitError(f"branch `{branch}` already exists; run `git switch {branch}` and "
                               "`wfactory init` again")
    carried = worktree.changed_outside(repo, rel)
    worktree.switch_new(repo, branch)
    print(f"created branch `{branch}` for the feature documents and checked it out "
          f"(the pull request goes to `{base}`)")
    if carried:
        print(f"warning: these uncommitted changes came along to `{branch}` and are not committed "
              f"by the factory: {', '.join(carried[:8])}", file=sys.stderr)
    return base, branch


def _init(a: argparse.Namespace) -> int:
    folder = a.folder.resolve()
    if (folder / state.STATE_FILE).exists() and not a.force and not state.is_discovery(folder):
        raise engine.UnitError(f"{folder / state.STATE_FILE} already exists; use --force to recreate it")
    repo = (a.repo or engine.repo_root(folder)).resolve()
    stages = pipeline.initial_stages(folder)
    factory = Factory(feature=folder.name, stages=stages) if stages else plan.import_plan(folder, repo)
    state.validate_dag(factory)
    policy = factory.policy
    if a.git_init and worktree.toplevel(repo) is None:
        worktree.init_repo(repo)
        print(f"created a git repository in {repo} (with an empty initial commit)", file=sys.stderr)
    has_git = worktree.toplevel(repo) is not None and worktree.has_commits(repo)
    if a.no_commit:  # nothing is committed: the units run in the project directory
        policy.worktree = policy.in_place = False
    elif a.no_worktree:  # on the current branch, committing every unit
        if not has_git:
            raise engine.UnitError("--no-worktree commits every unit on the current branch and needs a git "
                                   "repository with at least one commit; make one, add --git-init to create "
                                   "it, or use --no-commit")
        policy.worktree, policy.in_place = False, True
    elif not has_git:  # the default needs git: without it, nothing is committed
        print("warning: no git repository with a commit here, so the factory runs with --no-commit: no "
              "branches, commits or pull request; the verification reads the files the units declare. "
              "Add --git-init to create the repository.", file=sys.stderr)
        policy.worktree = policy.in_place = False
    else:
        policy.worktree, policy.in_place = True, False
    policy.update_gitignore = not a.no_gitignore
    policy.wfactory_dir = resolution.dir_name(a.wfactory_dir)
    policy.worktrees_dir = f"{policy.wfactory_dir.rstrip('/')}/worktrees"
    policy.context = a.context
    policy.resolution = not a.no_resolution
    policy.autonomy = Autonomy(a.autonomy)
    policy.stage_context, policy.cache_ttl = a.stage_context, a.cache_ttl
    policy.parallel = a.parallel
    policy.open_pr = not a.no_pr
    policy.verify = not a.no_verify
    policy.implementer = a.implementer
    policy.commit_undeclared = a.commit_undeclared
    policy.agent = a.agent
    for problem in agents.check({policy.agent, *policy.agents.values()}):
        print(f"warning: {problem}; the agents cannot run until it is fixed", file=sys.stderr)
    for item in a.model or []:
        role, sep, model = item.partition("=")
        if not sep or not model or role not in (*DEFAULT_MODELS, "all"):
            raise ValueError(f"invalid --model: {item!r} (use <role>=<model>; roles: "
                             f"{', '.join(DEFAULT_MODELS)}, all)")
        for target in (DEFAULT_MODELS if role == "all" else [role]):
            policy.models[target] = model
    policy.e2e_command = a.e2e_command
    # Projects: what the repository has, with what the feature's codebase-analysis.md declares on top
    # (its `## Projects` table); recorded so the later steps reuse them instead of detecting again.
    declared = stacks.read_declared(folder)
    projects = stacks.merge_projects(stacks.detect_projects(repo), [p for p, _ in declared])
    declared_test = {(p.path, p.stack): t for p, t in declared if t}
    group = (resolution.load_config(repo, policy.wfactory_dir).get("projects", {})
             if resolution.config_file(repo, policy.wfactory_dir).is_file() else {})
    if a.test_command:
        policy.test_commands = {"*": a.test_command}
    elif not a.no_tests:
        found = {p.key: (group.get(p.path, {}).get("test_command") or declared_test.get((p.path, p.stack))
                         or tester.detect_command(repo, p.stack, p.path)) for p in projects}
        policy.test_commands = {k: c for k, c in found.items() if c}
        if not policy.test_commands:
            print("warning: no test command detected; the test step is turned off "
                  "(use --test-command)", file=sys.stderr)
    if not a.no_tests:  # each project's validation group (lint, types, build), from the config
        policy.validations = {path: list(g["validate"]) for path, g in group.items() if g.get("validate")}
    factory.projects = [ProjectRef(path=p.path, stack=p.stack,
                                   test=policy.test_command(p.stack, p.path)) for p in projects]
    if policy.uses_git:
        factory.base_branch, factory.feature_branch = _feature_branch(folder, repo, a.base)
    else:  # no branches, no commits: the work stays in the project directory
        factory.base_branch = worktree.current_branch(repo)
    if policy.in_place:
        if not factory.feature_branch:
            raise engine.UnitError("--no-worktree needs the feature folder inside the repository")
        if policy.parallel > 1:
            print("warning: --no-worktree runs one unit at a time; --parallel is ignored",
                  file=sys.stderr)
    state.save(folder, factory)
    if factory.feature_branch:
        pipeline.exclude_run_state(folder, repo, policy.worktrees_dir)
        if policy.commit_docs:  # otherwise a modified .gitignore would leave the checkout dirty
            note = pipeline.update_gitignore(folder, repo, policy)
            if note:
                print(note, file=sys.stderr)
        warning = pipeline.sync_docs(folder, repo, factory,
                                     f"docs({factory.feature}): add the feature documents")
        if warning:
            print(f"warning: {warning}", file=sys.stderr)
    _register(folder, repo)
    if factory.nodes:  # a plan.md given at init: no plan stage checked it against the spec
        for problem in coverage.check(folder)[0]:
            print(f"warning: coverage: {problem}", file=sys.stderr)
    for n in factory.nodes:
        for w in n.warnings:
            print(f"warning: {n.id}: {w}", file=sys.stderr)
    if any(n.stack is None for n in factory.nodes):
        print("warning: no stack detected; the units run without a stack-specific skill", file=sys.stderr)
    print(state.render_status(factory, folder))
    return 0


def _check(folder: Path) -> int:
    """Coverage of the documents by id: 0 no gaps, 1 gaps (listed)."""
    problems, notes = coverage.check(folder.resolve())
    for line in notes:
        print(line)
    for line in problems:
        print(f"- {line}")
    if not problems and not notes:
        print("coverage ok: the spec covers the PRD and the plan covers the spec")
    return 1 if problems else 0


def _show(folder: Path, target: str | None = None) -> int:
    factory = state.load(folder.resolve())
    print(state.render_status(factory, folder.resolve()))
    if target is None:
        return 0
    item = factory.stage(target) if target.lower() in STAGES else factory.node(target)
    return 0 if item.status is NodeStatus.DONE else 1


def _next(folder: Path) -> int:
    """Tells what to run next. Exit: 0 units are ready; 3 everything is done; 1 nothing is ready."""
    factory = state.load(folder.resolve())
    open_stage = next((s for s in factory.stages if s.status is not NodeStatus.DONE), None)
    gate = state.pending_gate(factory, folder.resolve())
    if open_stage or gate or not factory.nodes:
        what = f"gate {gate}" if gate else (
            f"{open_stage.name} ({open_stage.status.value})" if open_stage else "no units")
        print(f"stage: {what}")
        return 1
    ready = state.ready(factory)
    rest = [n for n in factory.nodes if n.status is not NodeStatus.DONE and n not in ready]
    stuck = [n for n in rest if n.status is not NodeStatus.PENDING]
    print("ready: " + (" ".join(n.id for n in ready) or "-"))
    print("attention: " + (", ".join(f"{n.id} ({n.status.value})" for n in stuck) or "-"))
    print("waiting: " + (" ".join(n.id for n in rest if n not in stuck) or "-"))
    if ready:
        return 0
    return 3 if not rest else 1


def _report(folder: Path, outcome: pipeline.Outcome) -> int:
    print(state.render_status(state.load(folder.resolve()), folder.resolve()))
    label = {pipeline.COMPLETE: "complete", pipeline.GATE: "gate",
             pipeline.RATE_LIMIT: "rate_limit"}.get(outcome.code, "attention")
    print(f"\nresult: {label} — {outcome.reason}")
    return outcome.code


UNKNOWN_RESET_WAIT_S = 15 * 60  # the CLI did not say when the limit resets: check again then
RESET_MARGIN_S = 60
SLEEP_SLICE_S = 60  # re-check the wall clock this often while waiting (see _sleep_through)


def _sleep_through(pause: float) -> None:
    """Sleeps `pause` seconds of wall-clock time, in short slices.

    A single `time.sleep(pause)` does not count the time the machine spends suspended (on macOS
    its clock stops during system sleep), so a laptop that sleeps while we wait would wake up
    late by as long as it was asleep. Checking the wall clock every slice makes the wait end
    soon after the real deadline, whatever happened in between.
    """
    deadline = time.time() + pause
    slept = 0.0
    while slept < pause and time.time() < deadline:
        step = min(SLEEP_SLICE_S, pause - slept)
        time.sleep(step)
        slept += step


def _advance_waiting(folder: Path, *, parallel: int | None, wait: bool,
                     max_wait_h: float) -> pipeline.Outcome:
    """`advance`, and with `wait`, sleeps through usage limits and goes on by itself.

    Waits until the reset time the CLI reported (plus a margin), or in steps when it reported
    none, for at most `max_wait_h` hours in total; then stops with the rate_limit result. The
    heartbeat keeps running, so the dashboard shows the run as alive.
    """
    waited = 0.0
    while True:
        outcome = pipeline.advance(folder, parallel=parallel)
        if outcome.code != pipeline.RATE_LIMIT or not wait:
            return outcome
        if outcome.resets_at:
            pause = max(0.0, outcome.resets_at - time.time()) + RESET_MARGIN_S
        else:
            pause = UNKNOWN_RESET_WAIT_S
        if waited + pause > max_wait_h * 3600:
            outcome.reason += f" (not waiting: more than --max-wait {max_wait_h:g}h)"
            return outcome
        until = datetime.fromtimestamp(time.time() + pause).strftime("%H:%M")
        print(f"usage limit reached; waiting until {until} to go on (Ctrl+C to stop)",
              flush=True)
        _sleep_through(pause)
        waited += pause


def _run(a: argparse.Namespace) -> int:
    """Exit: 0 complete; 4 stopped at a gate; 5 usage limit; 1 something needs attention."""
    with _running(a.folder, "run"):
        outcome = _advance_waiting(a.folder, parallel=a.parallel, wait=a.wait_on_limit,
                                   max_wait_h=a.max_wait)
    return _report(a.folder, outcome)


def _gate_summary(folder: Path, factory: Factory, gate: str) -> list[str]:
    """What a person needs to decide at a gate: the document, the rounds so far, the suggestions."""
    lines = [f"gate {gate}: review {state.GATE_DOCS.get(gate, gate + '.md')} in {folder}"]
    if gate in STAGES:
        st = factory.stage(gate)
        if st.revisions:
            lines.append(f"revisions so far: {len(st.revisions)} (last: {st.revisions[-1].feedback[:80]})")
        for n, sg in enumerate(st.suggestions, 1):
            lines.append(f"  [{n}] {sg.label} ({sg.kind})")
    return lines


def _act(a: argparse.Namespace) -> int:
    """`wfactory act <folder> <stage> [id]`: lists the stage's suggestions, or takes one."""
    folder = a.folder.resolve()
    stage = a.target.lower()
    if stage not in STAGES:
        raise engine.UnitError(f"suggestions belong to a stage: {', '.join(STAGES)}")
    if not a.suggestion:
        sgs = state.load(folder).stage(stage).suggestions
        for sg in sgs:
            print(f"{sg.id}\t{sg.kind}\t{sg.label}")
        if not sgs:
            print(f"{stage} offers no suggestions")
        return 0
    with _running(folder, f"act {stage} {a.suggestion}"):
        print(pipeline.act(folder, stage, a.suggestion))
    return _show(folder)


def _review(folder: Path) -> int:
    """Interactive gate: approve, ask for changes (the text goes to `revise`), or leave."""
    folder = folder.resolve()
    factory = state.load(folder)
    gate = state.pending_gate(factory, folder)
    if gate is None:
        print("no gate is waiting for a decision")
        return 0
    print("\n".join(_gate_summary(folder, factory, gate)))
    while True:
        choice = input("[a]pprove, [r]equest changes, [number] take a suggestion, [q]uit: ").strip().lower()
        if choice in ("a", "approve"):
            pipeline.approve(folder, gate)
            return _show(folder)
        if choice in ("r", "revise") and gate in STAGES:
            text = input("what to change: ").strip()
            if text:
                with _running(folder, f"revise {gate}"):
                    pipeline.revise(folder, gate, text)
                return _show(folder)
        elif choice.isdigit() and gate in STAGES:
            sgs = factory.stage(gate).suggestions
            if 1 <= int(choice) <= len(sgs):
                with _running(folder, f"act {gate} {sgs[int(choice) - 1].id}"):
                    print(pipeline.act(folder, gate, sgs[int(choice) - 1].id))
                return _show(folder)
        elif choice in ("q", "quit", ""):
            return 0


def _summary(a: argparse.Namespace) -> int:
    """`wfactory summary [folder | --all] [--json]`: where each feature stands."""
    if a.all:
        found = [(f, fac) for f, fac, _ in inbox.features() if fac is not None]
    elif a.folder:
        found = [(a.folder.resolve(), state.load(a.folder.resolve()))]
    else:
        raise engine.UnitError("give a feature folder, or --all")
    rows = [inbox.summarize(f, fac) for f, fac in found]
    rows.sort(key=lambda r: r["last_activity"], reverse=True)
    if a.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        print("\n\n".join(inbox.render_summary(r) for r in rows) if rows else "no registered features")
    return 0


def _clean(a: argparse.Namespace) -> int:
    items = pipeline.clean(a.folder, apply=a.yes, force=a.force)
    if not items:
        print("nothing to clean: this feature has no factory worktrees or branches")
        return 0
    done, will = ("removed", "kept") if a.yes else ("remove", "keep")
    for it in items:
        print(f"{done if it.remove else will:8} {it.label:12} {it.branch or '—'}  ({it.reason})")
        if it.path:
            print(f"{'':8} {'':12} {it.path}")
        if it.remove and it.discards:
            more = f" (+{len(it.discards) - 8})" if len(it.discards) > 8 else ""
            print(f"{'':8} {'':12} discards uncommitted: {', '.join(it.discards[:8])}{more}")
    if not a.yes:
        print("\nnothing was removed; run again with --yes to apply"
              + ("" if a.force or all(i.remove for i in items)
                 else " (--force includes what is marked to keep; that work is lost)"))
    return 0


def _suggestion_table(found: list) -> str:
    """One row per skill: where it comes from, the stacks and the tasks it was mapped to."""
    rows: dict[str, dict] = {}
    for s in found:
        r = rows.setdefault(s.name, {"origin": ("mcp" if s.source == "mcp" else "plugin" if s.source not in ("user", "project")
                                                else "company" if s.company else "yours"),
                                     "stacks": s.stacks, "kinds": [], "why": s.reason})
        if s.kind:
            r["kinds"].append(s.kind)
    head = ("Skill", "Origin", "Stacks", "Tasks", "Why")
    body = [(n, r["origin"], ",".join(r["stacks"]) or "any", ",".join(r["kinds"]) or "-",
             (r["why"][:70] + "...") if len(r["why"]) > 70 else r["why"]) for n, r in rows.items()]
    width = [max(len(x[i]) for x in [head, *body]) for i in range(5)]
    line = lambda cols: "  ".join(c.ljust(w) for c, w in zip(cols, width)).rstrip()  # noqa: E731
    return "\n".join([line(head), line(["-" * w for w in width]), *(line(b) for b in body)])


def _classify(repo: Path, cfg: dict, model: str | None):
    """The model's map of the user's skills; prints what it is about to do, since it costs tokens."""
    print("Asking a model to map your skills to stacks and tasks (names and descriptions only)...",
          file=sys.stderr)
    return resolution.classify(repo, cfg=cfg, model=model or resolution.CLASSIFY_MODEL)


def _resolve_cmd(a: argparse.Namespace) -> int:
    """`wfactory resolve init|show|suggest`: what each stack and task gets loaded."""
    repo = a.repo.resolve() if a.repo else (worktree.toplevel(Path.cwd()) or Path.cwd())
    wdir = resolution.dir_name(a.wfactory_dir)
    path = resolution.config_file(repo, wdir)
    if a.action == "init":
        if path.exists() and not a.force:
            raise ValueError(f"{path} already exists (use --force to rewrite it)")
        cfg = resolution.default_config()
        cfg = resolution.add_project_groups(repo, cfg)  # monorepo: a validation group per project
        if a.classify:
            found, cost = _classify(repo, cfg, a.model)
            cfg = resolution.apply_suggestions(repo, found, cfg)
            print(f"classified {len({s.name for s in found})} skill(s) of yours (cost ${cost:.4f})")
        elif a.with_suggestions:
            found, _ = resolution.suggest(repo, cfg)
            cfg = resolution.apply_suggestions(
                repo, [s for s in found if s.stacks or not cfg["kinds"][s.kind].get("roles")], cfg)
        print(f"wrote {resolution.write_config(repo, cfg, wdir)}")
        print("edit it to change the mapping; `enabled = false` turns the resolution off")
        return 0
    cfg = resolution.load_config(repo, wdir)
    if a.action == "show":
        mode = ("off (enabled = false): only the plugins of the stack are loaded" if not cfg["enabled"] else
                f"{path} (edited by you)" if path.is_file() else
                "no config file: defaults plus the skills of yours discovered on each run")
        print(f"Resolution: {mode}")
        print(f"Restrict skills: {'yes' if cfg['restrict_skills'] else 'no'}")
        detected = [p.stack for p in stacks.detect_projects(repo)]
        for key in ([a.stack] if a.stack else list(dict.fromkeys(detected)) or list(cfg["stacks"])):
            if key not in cfg["stacks"]:
                raise ValueError(f"unknown stack: {key} (use: {', '.join(cfg['stacks'])})")
            print(f"\n== {key}")
            for kind, items in resolution.effective(repo, key, cfg).items():
                print(f"  {kind:<13} {', '.join(items) if items else '-'}")
        for kind, d in cfg["kinds"].items():
            if d.get("mcp"):
                print(f"MCP of kind {kind}: {', '.join(d['mcp'])}")
        for path, group in cfg.get("projects", {}).items():
            print(f"\n== project {path} ({group.get('stack') or '?'})")
            print(f"  test_command  {group.get('test_command') or '-'}")
            print(f"  validate      {', '.join(group.get('validate', [])) or '-'}")
            for kind in resolution.kind_names(cfg):
                if group.get(kind):
                    print(f"  {kind:<13} {', '.join(group[kind])}")
        servers = resolution.mcp_servers(repo)
        print("\nMCP servers available: " + (", ".join(sorted(servers)) or "none"))
        return 0
    if a.classify:
        found, cost = _classify(repo, cfg, a.model)
        unplaced = []
        print(f"(classified by {a.model or resolution.CLASSIFY_MODEL}, cost ${cost:.4f})")
    else:
        found, unplaced = resolution.suggest(repo, cfg)
    if not found:
        print("No skill of yours to suggest.")
    if found:
        print(_suggestion_table(found))
    if unplaced:
        print(f"\nNot placed (no stack or task word matched; add words under [keywords]): {', '.join(unplaced)}")
    if a.apply and found:
        cfg = resolution.apply_suggestions(repo, found, cfg)
        cfg = resolution.add_project_groups(repo, cfg)
        print(f"\nwrote {resolution.write_config(repo, cfg, wdir)} (this file now fixes the mapping)")
    elif found:
        print("\nAdd them to the config with `wfactory resolve suggest --apply`.")
    return 0


def _stacks(only: str | None) -> int:
    """Shows the profile of each stack: team, structure, instructions, skills, tests and gates."""
    keys = [only] if only else list(stacks.STACKS)
    for key in keys:
        if key not in stacks.STACKS:
            raise ValueError(f"unknown stack: {key} (use: {', '.join(stacks.STACKS)})")
        p, s = profiles.profile(key), stacks.STACKS[key]
        print(f"## {s.label} ({key})")
        print(f"Persona: {p.persona}")
        print(f"Delivers: {p.structure}")
        print(f"Plugin: {s.plugin or '-'} · process skill (skill mode): {s.skill or '- (generic flow)'} · review: {s.review_skill}")
        print("Team:")
        for role in ("explorer", "designer", "developer", "tester", "reviewer"):
            print(f"  {role:10} {getattr(p.team, role)}")
        print("What the developer must do well:")
        for item in p.instructions:
            print(f"  - {item}")
        if p.security:
            print("  - per-endpoint security checklist")
        print("Knowledge skills:")
        for name, when in (*p.skills, *p.test_skills, *p.review_skills):
            print(f"  - {name}: {when}")
        print(f"Test rules: {p.test_rules}")
        print("Gates:")
        for g in p.gates:
            print(f"  - {g.name}: {g.how}")
        print("Review focus:")
        for item in p.review_focus:
            print(f"  - {item}")
        print()
    return 0


def _wait_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--wait-on-limit", action="store_true",
                   help="when the usage limit is reached, wait for its reset and go on")
    p.add_argument("--max-wait", type=float, default=6.0, metavar="HOURS",
                   help="with --wait-on-limit, the longest total wait (default 6h; a weekly "
                        "limit usually exceeds it and stops the run)")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] == "chat" and not {"-h", "--help"} & set(args[1:2]):
        from . import wf  # `chat` is `wfc`: it parses its own options (--dashboard, --port, ...)
        return wf.main(args[1:])
    p = argparse.ArgumentParser(prog="wfactory", description="Agentic software factory of the workflow plugin")
    sub = p.add_subparsers(dest="cmd", required=True)

    def cmd(name: str, help_: str, target: str | None = None) -> argparse.ArgumentParser:
        sp = sub.add_parser(name, help=help_)
        sp.add_argument("folder", type=Path, help="feature folder (.specs/features/<name>)")
        if target:
            sp.add_argument("target", help=target)
        return sp

    unit_or_stage = "unit (E1, S1, ...), stage (readiness, spec, plan) or verify"
    i = cmd("init", "create factory.json from plan.md, spec.md, prd.md or source.md")
    i.add_argument("--repo", type=Path, help="project root (default: git root of the folder)")
    i.add_argument("--force", action="store_true", help="recreate an existing factory.json")
    i.add_argument("--base", help="branch the pull request goes to (default: the repo's default "
                                  "branch); on it, init creates and checks out feature/<folder>")
    i.add_argument("--autonomy", choices=[m.value for m in Autonomy], default="gated",
                   help="full: no gates; gated: readiness (when it wrote the PRD), spec, plan and pr; "
                        "supervised: also after every unit")
    i.add_argument("--parallel", type=int, default=1, help="units at the same time in `run`")
    i.add_argument("--model", action="append", metavar="PAPEL=MODELO",
                   help="model of a role (analyst, planner, implementer, reviewer or all); "
                        "`inherit` uses the Claude Code default. Repeatable")
    i.add_argument("--implementer", choices=["skill", "internal"], default="skill",
                   help="skill: follow the stack's *-feature-development skill; internal: follow the "
                        "stack profile kept by the factory (see `wfactory stacks`)")
    i.add_argument("--agent", choices=agents.AVAILABLE, default="claude",
                   help="agent CLI that runs the roles (per role: policy.agents in factory.json)")
    i.add_argument("--stage-context", choices=["fresh", "chain"], default="fresh",
                   help="fresh: every stage starts an empty session; chain: the plan continues the spec's "
                        "session while it is within the prompt-cache TTL")
    i.add_argument("--cache-ttl", choices=["default", "5m", "1h"], default="default",
                   help="prompt-cache TTL asked of the Claude CLI for the agents (1h costs twice to write)")
    i.add_argument("--no-pr", action="store_true", help="do not push the branch or open a PR")
    i.add_argument("--no-verify", action="store_true",
                   help="do not verify the integrated feature against the PRD and the spec")
    i.add_argument("--no-worktree", "--in-place", dest="no_worktree", action="store_true",
                   help="no worktrees: run the units one by one in the project checkout, on the feature "
                        "branch, committing each one there; the suite and the PR run from that branch "
                        "(`--in-place` is the same)")
    i.add_argument("--no-commit", action="store_true",
                   help="run the units in the project directory and commit nothing (no branches, no pull "
                        "request); everything stays pending in the checkout. Also what the factory does "
                        "by itself when there is no git repository")
    i.add_argument("--git-init", action="store_true",
                   help="create the git repository (with an empty initial commit) when the project has none")
    i.add_argument("--commit-undeclared", action="store_true",
                   help="also commit the changes a unit left that its handoff did not declare "
                        "(git-ignored files stay out); by default only the declared files are committed")
    i.add_argument("--context", choices=["lean", "full"], default="lean",
                   help="lean: only the role's plugins; full: every plugin the user has")
    i.add_argument("--wfactory-dir", metavar="DIR",
                   help="the factory's folder in the project: resolution.toml, the links to your skills and "
                        "the worktrees (default: $WFACTORY_DIR, else .wfactory)")
    i.add_argument("--no-gitignore", action="store_true",
                   help="do not add the folders the factory generates (worktrees, links, run state) to the "
                        "project's .gitignore; they stay excluded locally in .git/info/exclude")
    i.add_argument("--no-resolution", action="store_true",
                   help="do not pick skills and MCP servers by stack and task (.wfactory/resolution.toml): "
                        "load only the plugins of the stack")
    i.add_argument("--test-command", help="suite command (default: detected from the stack)")
    i.add_argument("--no-tests", action="store_true", help="turn off the orchestrator's test step")
    i.add_argument("--e2e-command", help="end-to-end suite run on the integration branch "
                   "(the spec's [e2e] scenarios); default: not run")
    r = cmd("run", "take the feature forward until it finishes, reaches a gate or needs attention")
    r.add_argument("--parallel", type=int, help="units at the same time (default: policy)")
    _wait_options(r)
    cmd("status", "show the factory state")
    cmd("next", "list the units ready to run (dependencies done)")
    cmd("check", "check by id that spec.md covers prd.md and plan.md covers spec.md (exit 1 on gaps)")
    cmd("approve", "approve a gate", target="gate: readiness, spec, plan, verify, pr (readiness waiting for answers: vouch for the PRD)")
    rv = cmd("revise", "ask for changes in the document waiting at its gate; the stage edits it and "
                       "returns to the gate", target="gate: readiness, spec or plan")
    rv.add_argument("text", nargs="?", help="what to change (or use --file)")
    rv.add_argument("--file", type=Path, help="file with the feedback")
    rv.add_argument("--resume", action="store_true",
                    help="continue the stage's own session (it knows what it did) instead of a fresh pass "
                         "that reads the documents; a fresh pass takes over if the session cannot continue")
    fx = cmd("fix", "at the verify gate: fix the findings (critical and high by default) and what you ask "
                    "on the integration branch, then verify again with `run`")
    fx.add_argument("text", nargs="?", help="what to fix besides the findings (or use --file)")
    fx.add_argument("--file", type=Path, help="file with the feedback")
    fx.add_argument("--finding", action="append", metavar="ID",
                    help="fix this finding (F1, F2, ...); repeatable; default: the critical and high ones")
    ac = cmd("act", "take a suggestion a stage offered at its gate", target="stage: readiness, spec or plan")
    ac.add_argument("suggestion", nargs="?", help="suggestion id (omit to list them)")
    cmd("review", "at the gate: read the document, then approve it, ask for changes or leave")
    cmd("run-unit", "run a single unit", target="unit (E1, S1, ...)")
    ans = cmd("answer", "answer a unit or stage in needs_human and resume it",
              target=unit_or_stage)
    ans.add_argument("text", nargs="?", help="answers (or use --file)")
    ans.add_argument("--file", type=Path, help="file with the answers")
    ans.add_argument("--then-run", action="store_true",
                     help="after the agent resumes, take the feature forward as `run` does")
    _wait_options(ans)
    cmd("reset", "return a unit or stage to pending", target=unit_or_stage)
    c = cmd("clean", "remove the local worktrees and branches of the feature (without --yes, only shows)")
    c.add_argument("--yes", action="store_true", help="apply the removal")
    c.add_argument("--force", action="store_true",
                   help="also remove what was not integrated, pushed or merged")
    d = sub.add_parser("dashboard", help="local kanban board of every registered feature, with "
                                         "swimlanes, documents, approvals and runs")
    d.add_argument("--host", default="127.0.0.1", help="address (default: this machine only)")
    d.add_argument("--port", type=int, default=8765)
    d.add_argument("--open", action="store_true", help="open the browser")
    d.add_argument("--scan", type=Path, action="append", metavar="DIR",
                   help="find .specs/features/*/factory.json below DIR and register them; repeatable")
    d.add_argument("--prune", action="store_true", help="remove features whose factory.json is gone from the registry")
    d.add_argument("--list", action="store_true", help="list the registered features and exit")
    d.add_argument("--read-only", action="store_true",
                   help="turn off the answer, approve and resume-run actions")
    d.add_argument("--no-serve", action="store_true", help="apply --scan/--prune without starting the server")
    r = sub.add_parser("resolve", help="plugins, skills and MCP servers each stack and task gets")
    r.add_argument("action", choices=["init", "show", "suggest"],
                   help="init: write .wfactory/resolution.toml; show: the effective mapping; "
                        "suggest: skills of yours that fit a stack")
    r.add_argument("stack", nargs="?", help="show: one stack")
    r.add_argument("--wfactory-dir", metavar="DIR",
                   help="the factory's folder in the project (default: $WFACTORY_DIR, else .wfactory)")
    r.add_argument("--repo", type=Path, help="project root (default: the current repository)")
    r.add_argument("--force", action="store_true", help="init: rewrite an existing file")
    r.add_argument("--with-suggestions", action="store_true", help="init: include the suggested skills of yours")
    r.add_argument("--classify", action="store_true",
                   help="init, suggest: have a model map your skills to stacks and tasks (any language, "
                        "no keywords); sends skill names and descriptions, costs a few cents")
    r.add_argument("--model", help=f"--classify: model (default {resolution.CLASSIFY_MODEL})")
    r.add_argument("--apply", action="store_true", help="suggest: add the suggestions to the config file")
    ib = sub.add_parser("inbox", help="what waits for you across every registered feature (gates, "
                                      "questions, failures) and in the interactive sessions that report here")
    ib.add_argument("--json", action="store_true", help="machine-readable output")
    sm = sub.add_parser("summary", help="where a feature stands, what waits for you and the tail of its "
                                        "memory.md; --all for every registered feature")
    sm.add_argument("folder", nargs="?", type=Path, help="feature folder (omit with --all)")
    sm.add_argument("--all", action="store_true", help="every registered feature")
    sm.add_argument("--json", action="store_true", help="machine-readable output")
    ch = sub.add_parser("chat", help="start the factory-conductor agent in tmux (same as the `wfc` command); "
                                     "`chat idea ...` and `chat pane ...` work as `wfc idea` and `wfc pane`")
    ch.add_argument("rest", nargs=argparse.REMAINDER, help="optional: idea|pane and their arguments")
    ev = sub.add_parser("inbox-event", help=argparse.SUPPRESS)  # run by the hooks of an interactive session
    ev.add_argument("--feature", default="")
    ev.add_argument("--folder", default="")
    ev.add_argument("--pane", default="")
    st = sub.add_parser("stacks", help="show the profile of each stack (team, structure, gates)")
    st.add_argument("stack", nargs="?", help="one stack: java, python, node, react, nextjs, angular, ruby, php, go, rust, dotnet")
    a = p.parse_args(argv)

    try:
        if a.cmd == "stacks":
            return _stacks(a.stack)
        if a.cmd == "inbox":
            items = inbox.inbox()
            print(inbox.inbox_json(items) if a.json else inbox.render_inbox(items))
            return 0
        if a.cmd == "chat":
            from . import wf
            return wf.main(a.rest)
        if a.cmd == "summary":
            return _summary(a)
        if a.cmd == "inbox-event":
            inbox.record_event(sys.stdin.read(), feature=a.feature, folder=a.folder, pane=a.pane)
            return 0  # a hook never blocks the session it observes
        if a.cmd == "resolve":
            return _resolve_cmd(a)
        if a.cmd == "dashboard":
            return _dashboard(a)
        if a.cmd == "init":
            return _init(a)
        if a.cmd == "status":
            return _show(a.folder)
        if a.cmd == "check":
            return _check(a.folder)
        if a.cmd == "next":
            return _next(a.folder)
        if a.cmd == "run":
            return _run(a)
        if a.cmd == "clean":
            return _clean(a)
        if a.cmd == "approve":
            pipeline.approve(a.folder, a.target)
            return _show(a.folder)
        if a.cmd == "review":
            return _review(a.folder)
        if a.cmd == "act":
            return _act(a)
        if a.cmd == "fix":
            text = a.file.read_text() if a.file else (a.text or "")
            with _running(a.folder, "fix"):
                pipeline.fix_verification(a.folder, text, a.finding)
            print("fixed and committed on the integration branch; run `wfactory run` to verify it again")
            return _show(a.folder)
        if a.cmd == "revise":
            text = a.file.read_text() if a.file else a.text
            if not text:
                raise engine.UnitError("say what to change (text or --file)")
            with _running(a.folder, f"revise {a.target}"):
                pipeline.revise(a.folder, a.target, text, resume=a.resume)
            return _show(a.folder)
        stage = a.target.lower() in STAGES
        if a.cmd == "run-unit":
            with _running(a.folder, f"run-unit {a.target}"):
                engine.run_unit(a.folder, a.target)
        elif a.cmd == "answer":
            text = a.file.read_text() if a.file else a.text
            if not text:
                raise engine.UnitError("provide the answers (text or --file)")
            with _running(a.folder, f"answer {a.target}" + (" + run" if a.then_run else ""),
                          exclusive=a.then_run):
                if stage:
                    pipeline.run_stage(a.folder, a.target.lower(), answers=text)
                else:
                    engine.answer_unit(a.folder, a.target, text)
                if a.then_run:  # same process, same heartbeat: no gap the board could see
                    outcome = _advance_waiting(a.folder, parallel=None, wait=a.wait_on_limit,
                                               max_wait_h=a.max_wait)
            if a.then_run:
                return _report(a.folder, outcome)
        elif a.cmd == "reset":
            if a.target.lower() == "verify":
                pipeline.reset_verification(a.folder)
            elif stage:
                pipeline.reset_stage(a.folder, a.target.lower())
            else:
                engine.reset_unit(a.folder, a.target)
            return _show(a.folder)
        return _show(a.folder, a.target)
    except engine.RateLimited as exc:
        print(f"usage limit: {exc}. Nothing was counted as an attempt; run again after that",
              file=sys.stderr)
        return pipeline.RATE_LIMIT
    except (engine.UnitError, WorktreeError, FileNotFoundError, ValueError, KeyError) as exc:
        message = exc.args[0] if isinstance(exc, KeyError) and exc.args else exc
        print(f"error: {message}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted; what was running was marked as failed", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
