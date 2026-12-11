"""What the factory knows about an agent CLI, independent of which one runs.

The orchestrator builds an `AgentRequest` (role, working directory, schema, session to resume)
and gets an `AgentResult` back. Each adapter (`agents/claude.py`, ...) translates the request
to its CLI: tools and permissions, structured output, session resume, cost, usage limits and
the trace.
"""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel

from ..models import Handoff, Policy

# What a role may do, as an intent; each adapter maps it to its own permission model.
#   edit_and_shell     edit files and run commands in its worktree; never commit, push or gh
#   read_only          read files and inspect git (diff, status, log, show); change nothing
#   docs_only          read the project, write documents in the feature folder; no shell
#   docs_and_git_read  docs_only, plus read-only git and ls
#   read_only_subagents  read_only, plus subagents (the feature verification fans out into
#                      review lenses); still changes nothing
#   no_tools           answers from the prompt alone: no file, shell or skill access
Access = Literal["edit_and_shell", "read_only", "read_only_subagents", "docs_only",
                 "docs_and_git_read", "no_tools"]

ROLE_ACCESS: dict[str, Access] = {
    "implementer": "edit_and_shell",
    "reviewer": "read_only",
    "analyst": "docs_only",
    "planner": "docs_and_git_read",
}


@dataclass(frozen=True)
class AgentRequest:
    """One agent run, as the orchestrator sees it."""

    role: str
    cwd: Path
    policy: Policy = field(default_factory=Policy)
    schema: type[BaseModel] = Handoff
    stack: str | list[str] | None = None
    add_dirs: tuple[Path, ...] = ()
    resume: str | None = None  # session to continue (fix rounds, answers, output repair)
    # what the run may do; defaults to the role's own access (ROLE_ACCESS)
    access: Access | None = None
    # plugins, skills and MCP servers picked for this run (resolution.resolve); None: the adapter
    # keeps its own rule (the plugins of the stack)
    resolved: Any = None

    def __post_init__(self) -> None:
        if self.access is None:
            object.__setattr__(self, "access", ROLE_ACCESS[self.role])

    @property
    def agent(self) -> str:
        """Adapter that runs this role (`policy.agents[role]`, else `policy.agent`)."""
        return self.policy.agent_for(self.role)

    @property
    def model(self) -> str | None:
        return self.policy.model(self.role)


class AgentError(RuntimeError):
    """The agent did not deliver a valid output. Keeps the cost and the session."""

    def __init__(self, message: str, *, cost_usd: float = 0.0, session_id: str | None = None,
                 permission_denials: list[str] | None = None, rate_limited: bool = False,
                 resets_at: int | None = None) -> None:
        super().__init__(message)
        self.cost_usd = cost_usd
        self.session_id = session_id
        self.permission_denials = permission_denials or []
        self.rate_limited = rate_limited  # account usage limit: not a failure of the work
        self.resets_at = resets_at  # epoch in seconds, when the CLI reports it


@dataclass
class AgentResult:
    output: Any  # instance of the requested schema (Handoff by default)
    cost_usd: float  # nominal cost reported by the CLI; 0.0 when it reports none
    session_id: str | None
    num_turns: int
    permission_denials: list[str] = field(default_factory=list)

    @property
    def handoff(self) -> Handoff:
        return self.output


def describe_reset(resets_at: int | None) -> str:
    if not resets_at:
        return "reset time not reported"
    when = datetime.fromtimestamp(resets_at)
    fmt = "%H:%M" if when.date() == datetime.now().date() else "%d/%m %H:%M"
    return f"resets at {when.strftime(fmt)}"


# What the engine and the pipeline call: run(prompt, request, trace_path=, timeout_s=, schema=)
RunFn = Callable[..., Coroutine[Any, Any, AgentResult]]


class AgentAdapter(Protocol):
    """An agent CLI the factory can drive headless."""

    name: str

    async def run(self, prompt: str, request: AgentRequest, *, trace_path: Path | None = None,
                  timeout_s: float | None = None,
                  schema: type[BaseModel] = Handoff) -> AgentResult: ...

    def check(self) -> str | None:
        """Why this CLI cannot run here (missing binary, not logged in), or None."""
        ...
