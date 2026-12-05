"""Runs an agent through the Claude Agent SDK (local claude binary, subscription).

Thin layer: the rest of the factory only knows `build_options`, `run_agent`,
`AgentResult` and `AgentError`.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import warnings
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions, RateLimitEvent, ResultMessage,
                              query)
from pydantic import BaseModel, ValidationError

from . import stacks
from .models import Handoff, Policy

QueryFn = Callable[..., AsyncIterator[Any]]

REPAIR_PROMPT = (
    "Your final answer did not match the required output schema. Do not do any more work: "
    "reply again with only the structured output, describing what you already did."
)


@dataclass(frozen=True)
class Profile:
    """Tools and permissions of a role.

    `tools` is the set of built-in tools the agent sees: the others do not even enter the
    prompt (each schema costs tokens on every request). `allowed_tools` is what runs without
    asking for permission; in headless mode, anything not allowed is denied.
    """

    tools: tuple[str, ...]
    allowed_tools: tuple[str, ...]
    disallowed_tools: tuple[str, ...] = ()
    permission_mode: str = "default"


PROFILES = {
    "implementer": Profile(
        tools=("Read", "Glob", "Grep", "Edit", "Write", "NotebookEdit", "Bash", "Skill", "Task"),
        allowed_tools=("Read", "Glob", "Grep", "Edit", "Write", "NotebookEdit", "Bash",
                       "Skill", "Agent", "Task", "TodoWrite"),
        # The orchestrator is the one that commits and publishes.
        disallowed_tools=("Bash(git push:*)", "Bash(git commit:*)", "Bash(gh:*)", "Bash(sudo:*)"),
        permission_mode="acceptEdits",
    ),
    # Read-only: inspects the diff, changes nothing.
    "reviewer": Profile(tools=("Read", "Glob", "Grep", "Bash", "Skill"),
                        allowed_tools=("Read", "Glob", "Grep", "Skill", "Bash(git diff:*)",
                                       "Bash(git status:*)", "Bash(git log:*)",
                                       "Bash(git show:*)", "Bash(git ls-files:*)",
                                       "Bash(ls:*)", "Bash(wc:*)")),
    # The feature verification: the reviewer's tools plus subagents, so that a large feature is
    # split into review lenses that run in parallel, each in a clean context (skill
    # `workflow-verify`, `references/fan-out.md`). Still read-only, subagents included.
    "verifier": Profile(tools=("Read", "Glob", "Grep", "Bash", "Skill", "Task"),
                        allowed_tools=("Read", "Glob", "Grep", "Skill", "Agent", "Task",
                                       "Bash(git diff:*)", "Bash(git status:*)",
                                       "Bash(git log:*)", "Bash(git show:*)",
                                       "Bash(git ls-files:*)", "Bash(ls:*)", "Bash(wc:*)")),
    # Stages before the plan: write documents in the feature folder, no free shell.
    "analyst": Profile(tools=("Read", "Glob", "Grep", "Edit", "Write", "Skill"),
                       allowed_tools=("Read", "Glob", "Grep", "Edit", "Write", "Skill"),
                       permission_mode="acceptEdits"),
    "planner": Profile(tools=("Read", "Glob", "Grep", "Edit", "Write", "Bash", "Skill", "Task"),
                       allowed_tools=("Read", "Glob", "Grep", "Edit", "Write", "Skill", "Agent",
                                      "Task", "TodoWrite", "Bash(git log:*)", "Bash(git status:*)",
                                      "Bash(git show:*)", "Bash(ls:*)"),
                       permission_mode="acceptEdits"),
}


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


def describe_reset(resets_at: int | None) -> str:
    if not resets_at:
        return "reset time not reported"
    when = datetime.fromtimestamp(resets_at)
    fmt = "%H:%M" if when.date() == datetime.now().date() else "%d/%m %H:%M"
    return f"resets at {when.strftime(fmt)}"


@dataclass
class AgentResult:
    output: Any  # instance of the requested schema (Handoff by default)
    cost_usd: float
    session_id: str | None
    num_turns: int
    permission_denials: list[str] = field(default_factory=list)

    @property
    def handoff(self) -> Handoff:
        return self.output


def _env() -> dict[str, str]:
    """Ensures the subscription is used: with ANTHROPIC_API_KEY the CLI bills per token."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        warnings.warn(
            "ANTHROPIC_API_KEY is set: cleared in the child process so the subscription is used.",
            stacklevel=2,
        )
        return {"ANTHROPIC_API_KEY": ""}
    return {}


def build_options(
    *,
    role: str,
    cwd: Path,
    policy: Policy | None = None,
    stack: str | list[str] | None = None,
    add_dirs: list[Path] | None = None,
    resume: str | None = None,
    schema: type[BaseModel] = Handoff,
    profile_name: str | None = None,
) -> ClaudeAgentOptions:
    """`role` picks the model (`Policy.models`); `profile_name`, when given, picks the tools
    instead of the role's own profile (the feature verification is a `reviewer` that may spawn
    subagents: profile `verifier`)."""
    policy = policy or Policy()
    profile = PROFILES[profile_name or role]
    # The planner writes the spec and the architecture (L/XL): it also gets the architecture skills.
    extra = ("architecture",) if role == "planner" else ()
    dirs = stacks.plugin_dirs(stack, extra) if policy.context == "lean" else None
    if dirs:  # lean context: project settings + only the role's plugins
        sources, plugins = ["project"], [{"type": "local", "path": str(d)} for d in dirs]
    else:  # full context: everything the user has installed
        sources, plugins = ["user", "project"], []
    return ClaudeAgentOptions(
        cwd=cwd,
        model=policy.model(role),
        max_turns=policy.max_turns_per_unit,
        max_budget_usd=policy.max_budget_usd_per_unit,
        tools=list(profile.tools),
        allowed_tools=list(profile.allowed_tools),
        disallowed_tools=list(profile.disallowed_tools),
        permission_mode=profile.permission_mode,  # type: ignore[arg-type]
        add_dirs=list(add_dirs or []),
        resume=resume,
        setting_sources=sources,  # type: ignore[arg-type]
        plugins=plugins,  # type: ignore[arg-type]
        env=_env(),
        # No MCP: the account connectors join after the first turn, add tens of thousands
        # of tokens per request and invalidate the prompt cache. The factory does not use them.
        mcp_servers={},
        strict_mcp_config=True,
        output_format={"type": "json_schema", "schema": schema.model_json_schema()},
    )


def _trace_line(msg: Any) -> str:
    data = dataclasses.asdict(msg) if dataclasses.is_dataclass(msg) else {"repr": repr(msg)}
    rec = {"ts": datetime.now(timezone.utc).isoformat(), "type": type(msg).__name__, "data": data}
    return json.dumps(rec, default=str, ensure_ascii=False)


def _denials(result: ResultMessage) -> list[str]:
    out: list[str] = []
    for d in result.permission_denials or []:
        name = d.get("tool_name", str(d)) if isinstance(d, dict) else str(d)
        if name not in out:
            out.append(name)
    return out


async def run_agent(
    prompt: str,
    options: ClaudeAgentOptions,
    *,
    trace_path: Path | None = None,
    timeout_s: float | None = None,
    schema: type[BaseModel] = Handoff,
    query_fn: QueryFn = query,
) -> AgentResult:
    """Runs an agent to the end and returns the output validated against `schema`.

    When the output does not match the schema, resumes the session once asking only for the output.
    Any failure becomes an AgentError with the cost and the session accumulated so far.
    """
    cost, session, turns = 0.0, None, 0
    denials: list[str] = []
    limit: dict[str, Any] = {"hit": False, "resets_at": None, "kind": None}

    async def once(p: str, opts: ClaudeAgentOptions) -> ResultMessage:
        nonlocal cost, session, turns
        result: ResultMessage | None = None
        trace = trace_path.open("a") if trace_path else None
        try:
            async for msg in query_fn(prompt=p, options=opts):
                if trace:
                    trace.write(_trace_line(msg) + "\n")
                    trace.flush()
                if isinstance(msg, RateLimitEvent) and msg.rate_limit_info.status == "rejected":
                    info = msg.rate_limit_info
                    limit.update(hit=True, resets_at=info.resets_at or limit["resets_at"],
                                 kind=info.rate_limit_type or limit["kind"])
                elif isinstance(msg, AssistantMessage) and msg.error == "rate_limit":
                    limit["hit"] = True
                if isinstance(msg, ResultMessage):
                    result = msg
        finally:
            if trace:
                trace.close()
        if result is None:
            raise AgentError("the agent ended without a result message")
        cost += result.total_cost_usd or 0.0
        session = result.session_id or session
        turns += result.num_turns
        for d in _denials(result):
            if d not in denials:
                denials.append(d)
        if result.is_error:
            raise AgentError(f"the agent failed ({result.subtype}): {result.errors or result.result}")
        return result

    def parse(result: ResultMessage) -> BaseModel | None:
        try:
            return schema.model_validate(result.structured_output)
        except ValidationError:
            return None

    try:
        async with asyncio.timeout(timeout_s):
            output = parse(await once(prompt, options))
            if output is None and session:
                repair = dataclasses.replace(options, resume=session, max_turns=3)
                output = parse(await once(REPAIR_PROMPT, repair))
            if output is None:
                raise AgentError("invalid output even after the repair attempt")
    except Exception as exc:  # AgentError, timeout and SDK/CLI errors (ProcessError, ...)
        if limit["hit"]:
            kind = f" ({limit['kind']})" if limit["kind"] else ""
            message = (f"account usage limit reached{kind}; "
                       f"{describe_reset(limit['resets_at'])}")
        elif isinstance(exc, AgentError):
            message = str(exc)
        elif isinstance(exc, TimeoutError):
            message = f"timeout after {timeout_s}s"
        else:
            message = f"{type(exc).__name__}: {exc}"
        raise AgentError(message, cost_usd=cost, session_id=session, permission_denials=denials,
                         rate_limited=limit["hit"], resets_at=limit["resets_at"]) from exc
    return AgentResult(output, cost, session, turns, denials)
