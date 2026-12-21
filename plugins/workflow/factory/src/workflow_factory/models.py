"""Factory schemas: state (factory.json) and the agents' handoff contract."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .wfcore.plan import slugify

SCHEMA_VERSION = 5


class NodeStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    NEEDS_HUMAN = "needs_human"
    BLOCKED = "blocked"
    FAILED = "failed"
    DONE = "done"


class Autonomy(StrEnum):
    FULL = "full"
    GATED = "gated"
    SUPERVISED = "supervised"


# Model per role when the policy does not say otherwise. Claude Code aliases.
# Decisions that hold for the whole feature (spec, plan) go to the deepest reasoning model;
# implementing and reviewing a small unit, to the coding model.
DEFAULT_MODELS = {
    "analyst": "claude-sonnet-5-5",      # PRD readiness
    "planner": "claude-opus-5-5",        # spec and plan
    "implementer": "claude-sonnet-5-5",
    "reviewer": "claude-sonnet-5-5",
}
INHERIT = "inherit"  # uses the user's Claude Code default model

_PRESETS = {
    Autonomy.FULL: set(),
    Autonomy.GATED: {"readiness", "spec", "plan", "verify", "pr"},
    Autonomy.SUPERVISED: {"readiness", "spec", "plan", "unit", "verify", "pr"},
}

# Names from earlier versions -> current ones. Before workflow 2.0 the stage after
# readiness wrote the PRD and was called "prd"; it now writes the spec and is called "spec".
_RENAMED = {"merge": "pr", "prd": "spec"}


def _current(name: str) -> str:
    return _RENAMED.get(name, name)


class Policy(BaseModel):
    max_attempts: int = Field(2, ge=1)
    # Limits per agent run (implementer, each fix round, reviewer, stage), not per unit; the
    # names are kept for compatibility with existing factory.json files.
    max_turns_per_unit: int = Field(80, ge=1)
    max_budget_usd_per_unit: float | None = None
    timeout_s_per_unit: int = Field(3600, ge=1)
    worktree: bool = True  # one git worktree per unit
    # in place: no worktrees; the units run one after another in the project checkout, on the
    # feature branch (the one checked out at init), each committed there once done. Needs
    # `worktree` False.
    in_place: bool = False
    # where the worktrees go, relative to the project root; init writes .wfactory/worktrees,
    # the default keeps the path of factories created before it was configurable
    worktrees_dir: str = ".claude/worktrees"
    # the factory's folder in the project: the resolution config, the links to the user's skills
    # and, by default, the worktrees (`<wfactory_dir>/worktrees`); `wfactory init --wfactory-dir`
    wfactory_dir: str = ".wfactory"
    # add a marked block to the project's .gitignore with what the factory generates (worktrees, the
    # links to the user's skills, the run state); committed with the feature documents at init
    update_gitignore: bool = True
    # agent CLI that runs the roles (see workflow_factory.agents), and per-role overrides
    agent: str = "claude"
    agents: dict[str, str] = Field(default_factory=dict)
    # Stage agents: `fresh` starts every stage with an empty session (the documents are the only
    # hand-over); `chain` lets the plan continue the session that wrote the spec (same role), only
    # while the spec session is younger than the prompt-cache TTL, else it starts fresh.
    stage_context: Literal["fresh", "chain"] = "fresh"
    # Prompt-cache TTL asked of the Claude CLI for the agent runs: `default` leaves the CLI's own
    # rule, `1h` sets ENABLE_PROMPT_CACHING_1H (a 1-hour write costs twice), `5m` forces 5 minutes.
    cache_ttl: Literal["default", "5m", "1h"] = "default"
    context: Literal["lean", "full"] = "lean"  # lean: only the role's plugins
    # lean context: pick plugins, skills and MCP servers by stack and task from
    # .wfactory/resolution.toml (see resolution.py); False: only the plugins of the stack
    resolution: bool = True
    # role -> model; overrides DEFAULT_MODELS. "inherit" uses the Claude Code default.
    models: dict[str, str] = Field(default_factory=dict)
    max_review_rounds: int = Field(2, ge=0)  # fix rounds after a review; 0 turns the review off
    # verify the whole feature (PRD and spec) once the units are integrated, report only: the
    # plan is `verifying` meanwhile and the `verify` gate waits for the decision to conclude
    verify: bool = True
    # stack -> test command run by the orchestrator ("*" applies to all); empty turns it off
    test_commands: dict[str, str] = Field(default_factory=dict)
    # end-to-end suite, run once on the integration branch after the test commands (the spec's
    # `[e2e]` scenarios); None: not run, and the integration warns when the spec has such scenarios
    e2e_command: str | None = None
    max_test_fix_rounds: int = Field(2, ge=0)  # fix rounds after a failing suite
    # rounds of `wfactory fix` at the verify gate: the person asks for the findings to be fixed on the
    # integration branch, the feature is verified again; 0 turns it off
    max_verify_fix_rounds: int = Field(2, ge=0)
    test_timeout_s: int = Field(900, ge=1)
    # project folder -> checks run after its tests pass (the project's validation group:
    # lint, types, build); filled from `projects.<folder>.validate` of .wfactory/resolution.toml
    validations: dict[str, list[str]] = Field(default_factory=dict)

    # skill: the implementer follows the stack's `*-feature-development` skill;
    # internal: it follows the stack profile kept by the factory itself (profiles.py).
    implementer: Literal["skill", "internal"] = "skill"
    parallel: int = Field(1, ge=1)  # units at the same time in `wfactory run` (needs worktree)
    open_pr: bool = True  # push the integration branch and open the PR
    # commit the feature's Markdown documents (PRD, spec, plan, status, phase docs): on the feature
    # branch after init and after each stage, and the final ones on the integration branch
    commit_docs: bool = True
    # commit, besides the files the implementer declared in its handoff, every other change the
    # unit left in its worktree (outside the feature folder and `.claude/`; git-ignored files
    # such as build output stay out). Off: only the declared files are committed, and the rest
    # is reported as "left out of the commit". Turn it on when units are large refactors, where
    # the implementer often forgets some files and the integration then breaks.
    commit_undeclared: bool = False
    # merge each unit into the integration branch as soon as it is done and run the suite there,
    # so conflicts show up early; the next units start from the integration branch
    incremental_integration: bool = True
    # after the integration, remove the worktree and branch of every unit it contains (a unit
    # worktree with uncommitted changes to tracked files is kept)
    delete_unit_branches: bool = True
    # Points where `wfactory run` stops and waits for approval: readiness (only when the stage
    # wrote prd.md itself, from source.md or a legacy spec), spec, plan, unit, verify, pr.
    # An explicit `gates` wins; None derives from `autonomy`.
    autonomy: Autonomy = Autonomy.GATED
    gates: list[str] | None = None

    @property
    def uses_git(self) -> bool:
        """Whether the factory commits: worktrees, or in-place on the feature branch."""
        return self.worktree or self.in_place

    def validation_commands(self, project: str | None) -> list[str]:
        """Extra checks of a project after its tests (lint, types, build), by folder."""
        return list(self.validations.get(project or "", [])) if project and project != "." else list(
            self.validations.get(".", []))

    def test_command(self, stack: str | None, project: str | None = None) -> str | None:
        """Suite of a unit: its project's (monorepo, key = folder), else its stack's, else `*`."""
        by_project = self.test_commands.get(project) if project and project != "." else None
        return by_project or self.test_commands.get(stack or "") or self.test_commands.get("*")

    def agent_for(self, role: str) -> str:
        return self.agents.get(role, self.agent)

    def model(self, role: str) -> str | None:
        chosen = self.models.get(role) or DEFAULT_MODELS.get(role)
        return None if chosen in (None, INHERIT) else chosen

    def active_gates(self) -> set[str]:
        if self.gates is not None:
            return {_current(g) for g in self.gates}
        return set(_PRESETS[self.autonomy])


class Suggestion(BaseModel):
    """An action a stage offers at its gate, for the person to take with one click or command.

    kind: `revise` (apply this change to the document: `label` is the feedback), `answer` (accept
    the assumption stated in `label`), `run` (a follow-up on `target`, a unit id: run it again).
    """

    id: str
    label: str
    kind: Literal["revise", "answer", "run"] = "revise"
    target: str | None = None


class Revision(BaseModel):
    """One round of `wfactory revise`: when it was asked and what for."""

    at: str
    feedback: str


class GateResult(BaseModel):
    """Result of a check the implementer ran (build, lint, tests, ...)."""

    gate: str
    command: str = ""
    result: Literal["passed", "failed", "not_configured"]
    details: str = ""


class Handoff(BaseModel):
    """Output contract of every agent; validated by the orchestrator."""

    status: Literal["done", "blocked", "needs_human"]
    files: list[str] = Field(default_factory=list)
    criteria_verified: list[str] = Field(default_factory=list)
    criteria_unmet: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)
    gates: list[GateResult] = Field(default_factory=list)  # `implementer: internal` mode
    # one entry per acceptance criterion with a test: "SC-3: <test file>::<test name>"
    scenario_tests: list[str] = Field(default_factory=list)
    notes: str = ""
    suggestions: list[Suggestion] = Field(default_factory=list)  # stage handoffs: actions for the gate


_SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


class Finding(BaseModel):
    id: str = ""  # F1, F2, ... (S1-F1 in a unit review); numbered by the tool, never by the model
    severity: Literal["critical", "high", "medium", "low"]
    file: str = ""
    line: int | None = None
    description: str
    suggestion: str = ""
    unit: str = ""  # feature verification: the unit that owns it (E1, S1, ...) or "cross-unit"


class Review(BaseModel):
    """Output contract of the reviewer."""

    verdict: Literal["approved", "changes_requested"]
    findings: list[Finding] = Field(default_factory=list)
    summary: str = ""

    @model_validator(mode="after")
    def _number_findings(self) -> "Review":
        """Most severe first, numbered F1, F2, ... so a person can say "fix F3"."""
        if all(f.id for f in self.findings):
            return self  # read back from factory.json: keep the ids it was given
        self.findings.sort(key=lambda f: _SEVERITY_ORDER[f.severity])  # stable: keeps the given order
        for n, f in enumerate(self.findings, 1):
            f.id = f"F{n}"
        return self

    @property
    def blocking(self) -> list[Finding]:
        """Findings that block approval, even when the verdict says approved."""
        if self.verdict == "changes_requested":
            return self.findings or [Finding(severity="high", description=self.summary or "changes requested")]
        return [f for f in self.findings if f.severity in ("critical", "high")]


class MatrixRow(BaseModel):
    """One scenario of the acceptance matrix of the feature verification."""

    scenario: str
    unit: str = ""
    level: str = ""
    proves: str = ""
    status: Literal["met", "partial", "not_met", "not_verifiable"]
    evidence: str = ""


class VerifyResult(Review):
    """Output contract of the feature verification (`workflow:workflow-verify`, mode feature)."""

    assessment: Literal["approved", "approved_with_minor_fixes", "requires_changes"] = "approved"
    matrix: list[MatrixRow] = Field(default_factory=list)
    pending_for_person: list[str] = Field(default_factory=list)  # not verifiable by code


class TestRun(BaseModel):
    """One suite run by the orchestrator."""

    __test__ = False  # not a pytest test class

    command: str
    passed: bool
    exit_code: int | None = None  # None on timeout
    timed_out: bool = False
    duration_s: float = 0.0
    output_tail: str = ""
    log: str = ""


UnitPhase = Literal["implementing", "testing", "verifying"]


class Node(BaseModel):
    id: str  # E1, S1, ...
    kind: Literal["enabler", "story"]
    title: str
    stack: str | None = None  # key of stacks.STACKS
    project: str | None = None  # folder of the project in the repository ("." = root; monorepo: apps/api)
    # every project the unit changes, the main one (`project`) first; empty: just `project`. The
    # orchestrator verifies each one separately (its tests and its validation group).
    projects: list[str] = Field(default_factory=list)

    def all_projects(self) -> list[str]:
        return list(self.projects) or ([self.project] if self.project else [])
    depends_on: list[str] = Field(default_factory=list)
    status: NodeStatus = NodeStatus.PENDING
    phase: UnitPhase | None = None
    attempts: int = 0
    worktree: str | None = None
    branch: str | None = None
    session_id: str | None = None
    cost_usd: float = 0.0
    started_at: str | None = None
    finished_at: str | None = None
    error: str | None = None
    handoff: Handoff | None = None
    tests: list[TestRun] = Field(default_factory=list)  # suite runs of the latest attempt
    reviews: list[Review] = Field(default_factory=list)  # one per round, of the latest attempt
    permission_denials: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    trace: str | None = None
    # refs/factory-attempts/... with the worktree of each earlier attempt, saved before a retry
    attempt_refs: list[str] = Field(default_factory=list)

    @property
    def slug(self) -> str:
        return slugify(self.id, self.title)


class Readiness(BaseModel):
    """Output contract of the readiness stage: is the PRD enough to write the spec and the plan?"""

    ready: bool
    covered: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)
    summary: str = ""
    suggestions: list[Suggestion] = Field(default_factory=list)


class Stage(BaseModel):
    """Stage before the units: readiness (of the PRD), spec or plan."""

    name: Literal["readiness", "spec", "plan"]
    status: NodeStatus = NodeStatus.PENDING
    provided: bool = False  # artifact provided or vouched for by the user (no agent, no gate)
    # readiness: the agent wrote prd.md (from source.md or a legacy spec); no one reviewed it yet
    drafted: bool = False
    attempts: int = 0
    session_id: str | None = None
    cost_usd: float = 0.0
    error: str | None = None
    questions: list[str] = Field(default_factory=list)
    notes: str = ""
    warnings: list[str] = Field(default_factory=list)
    trace: str | None = None
    finished_at: str | None = None  # when the last agent run of the stage ended (UTC, ISO)
    revisions: list[Revision] = Field(default_factory=list)  # rounds of `wfactory revise`
    suggestions: list[Suggestion] = Field(default_factory=list)  # offered at the gate
    taken: list[str] = Field(default_factory=list)  # labels of the suggestions already taken

    @field_validator("name", mode="before")
    @classmethod
    def _rename(cls, v: str) -> str:
        return _current(v)


class Integration(BaseModel):
    """Merge of the unit branches, suite on the result and PR."""

    status: NodeStatus = NodeStatus.PENDING
    branch: str | None = None
    worktree: str | None = None
    merged: list[str] = Field(default_factory=list)  # ids of the integrated units
    tests: list[TestRun] = Field(default_factory=list)
    error: str | None = None
    pushed: bool = False
    pr_url: str | None = None
    pr_error: str | None = None
    cleaned: bool = False  # integration worktree removed by `wfactory clean`
    tested_head: str | None = None  # "<integration commit> <test commands>" of the last green run
    warnings: list[str] = Field(default_factory=list)


class Verification(BaseModel):
    """Verification of the integrated feature against the PRD and the spec (report only)."""

    status: NodeStatus = NodeStatus.PENDING
    head: str | None = None  # integration commit that was verified
    base: str | None = None  # what the diff was taken from
    result: VerifyResult | None = None
    report: str | None = None  # verify.md in the feature folder
    attempts: int = 0
    fix_rounds: int = 0  # `wfactory fix` rounds taken at the verify gate
    cost_usd: float = 0.0
    error: str | None = None
    trace: str | None = None
    warnings: list[str] = Field(default_factory=list)


class ProjectRef(BaseModel):
    """A project of the repository, recorded at init so later steps reuse it."""

    path: str  # "." = the root
    stack: str
    test: str | None = None


class Factory(BaseModel):
    schema_version: int = SCHEMA_VERSION
    feature: str
    base_branch: str | None = None  # branch the pull request goes to (the repo's default)
    # Branch that carries the feature documents (PRD, spec, plan); the project checkout is on it
    # during the run, and the units and the integration start from it. None: started from HEAD.
    feature_branch: str | None = None
    policy: Policy = Field(default_factory=Policy)
    projects: list[ProjectRef] = Field(default_factory=list)  # detected or declared at init
    stages: list[Stage] = Field(default_factory=list)  # empty: the plan was provided
    nodes: list[Node] = Field(default_factory=list)
    integration: Integration = Field(default_factory=Integration)
    verification: Verification = Field(default_factory=Verification)
    approvals: list[str] = Field(default_factory=list)  # approved gates
    # The feature is still in discovery (documents written with the interactive skills, see
    # discovery.py): the factory has not started and `wfactory init` replaces this file.
    discovery: bool = False

    @field_validator("approvals", mode="before")
    @classmethod
    def _rename(cls, v: list[str]) -> list[str]:
        return [_current(g) for g in v]

    def stage(self, name: str) -> Stage:
        for s in self.stages:
            if s.name == _current(name.lower()):
                return s
        raise KeyError(f"unknown stage: {name}")

    def node(self, node_id: str) -> Node:
        for n in self.nodes:
            if n.id.lower() == node_id.lower():
                return n
        raise KeyError(f"unknown unit: {node_id}")
