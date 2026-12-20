"""Claude Code adapter: runs an agent through the Claude Agent SDK (local `claude` binary, on the
user's subscription).

Maps the role's access intent to Claude Code tools and permissions, uses its native JSON-schema
output, resumes sessions, reads the cost and the usage-limit events from the stream, and writes
the normalized trace.
"""

from __future__ import annotations

import asyncio
import dataclasses
import os
import shutil
import warnings
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions, RateLimitEvent, ResultMessage,
                              SystemMessage, UserMessage, query)
from pydantic import BaseModel, ValidationError

from .. import stacks
from ..models import Handoff, Policy
from . import trace
from .base import ROLE_ACCESS, Access, AgentError, AgentRequest, AgentResult, describe_reset

QueryFn = Callable[..., AsyncIterator[Any]]

REPAIR_PROMPT = (
    "Your final answer did not match the required output schema. Do not do any more work: "
    "reply again with only the structured output, describing what you already did."
)


@dataclass(frozen=True)
class Profile:
    """Tools and permissions of an access intent, in Claude Code terms.

    `tools` is the set of built-in tools the agent sees: the others do not even enter the
    prompt (each schema costs tokens on every request). `allowed_tools` is what runs without
    asking for permission; in headless mode, anything not allowed is denied.
    """

    tools: tuple[str, ...]
    allowed_tools: tuple[str, ...]
    disallowed_tools: tuple[str, ...] = ()
    permission_mode: str = "default"


_NO_PUBLISH = tuple(f"Bash({c}:*)" for c in ("git " + "push", "git commit", "gh", "sudo"))

ACCESS_PROFILES: dict[Access, Profile] = {
    "edit_and_shell": Profile(
        tools=("Read", "Glob", "Grep", "Edit", "Write", "NotebookEdit", "Bash", "Skill", "Task"),
        allowed_tools=("Read", "Glob", "Grep", "Edit", "Write", "NotebookEdit", "Bash",
                       "Skill", "Agent", "Task", "TodoWrite"),
        # The orchestrator is the one that commits and publishes.
        disallowed_tools=_NO_PUBLISH,
        permission_mode="acceptEdits",
    ),
    # Inspects the diff, changes nothing.
    "read_only": Profile(tools=("Read", "Glob", "Grep", "Bash", "Skill"),
                         allowed_tools=("Read", "Glob", "Grep", "Skill", "Bash(git diff:*)",
                                        "Bash(git status:*)", "Bash(git log:*)",
                                        "Bash(git show:*)", "Bash(git ls-files:*)",
                                        "Bash(ls:*)", "Bash(wc:*)")),
    # The feature verification: the reviewer's tools plus subagents, so that a large feature is
    # split into review lenses that run in parallel, each in a clean context (skill
    # `workflow-verify`, `references/fan-out.md`). Still read-only, subagents included.
    "read_only_subagents": Profile(
        tools=("Read", "Glob", "Grep", "Bash", "Skill", "Task"),
        allowed_tools=("Read", "Glob", "Grep", "Skill", "Agent", "Task", "Bash(git diff:*)",
                       "Bash(git status:*)", "Bash(git log:*)", "Bash(git show:*)",
                       "Bash(git ls-files:*)", "Bash(ls:*)", "Bash(wc:*)")),
    # Writes documents in the feature folder, no shell.
    "docs_only": Profile(tools=("Read", "Glob", "Grep", "Edit", "Write", "Skill"),
                         allowed_tools=("Read", "Glob", "Grep", "Edit", "Write", "Skill"),
                         permission_mode="acceptEdits"),
    "no_tools": Profile(tools=(), allowed_tools=()),
    "docs_and_git_read": Profile(
        tools=("Read", "Glob", "Grep", "Edit", "Write", "Bash", "Skill", "Task"),
        allowed_tools=("Read", "Glob", "Grep", "Edit", "Write", "Skill", "Agent", "Task",
                       "TodoWrite", "Bash(git log:*)", "Bash(git status:*)", "Bash(git show:*)",
                       "Bash(ls:*)"),
        permission_mode="acceptEdits"),
}

# Per role, for callers and tests that think in roles.
PROFILES: dict[str, Profile] = {role: ACCESS_PROFILES[a] for role, a in ROLE_ACCESS.items()}
PROFILES["verifier"] = ACCESS_PROFILES["read_only_subagents"]
PROFILES["no_tools"] = ACCESS_PROFILES["no_tools"]


# an access that differs from the role's own picks its profile by name
_PROFILE_OF_ACCESS: dict[Access | None, str | None] = {"read_only_subagents": "verifier",
                                                       "no_tools": "no_tools"}


def _env(policy: Policy | None = None) -> dict[str, str]:
    """Ensures the subscription is used (with ANTHROPIC_API_KEY the CLI bills per token) and
    passes the prompt-cache TTL the policy asks for."""
    env: dict[str, str] = {}
    if os.environ.get("ANTHROPIC_API_KEY"):
        warnings.warn(
            "ANTHROPIC_API_KEY is set: cleared in the child process so the subscription is used.",
            stacklevel=2,
        )
        env["ANTHROPIC_API_KEY"] = ""
    ttl = policy.cache_ttl if policy else "default"
    if ttl == "1h":
        env["ENABLE_PROMPT_CACHING_1H"] = "1"
    elif ttl == "5m":
        env["FORCE_PROMPT_CACHING_5M"] = "1"
    return env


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
    resolved: Any = None,
) -> ClaudeAgentOptions:
    """`role` picks the model (`Policy.models`); `profile_name`, when given, picks the tools
    instead of the role's own profile (the feature verification is a `reviewer` that may spawn
    subagents: profile `verifier`)."""
    policy = policy or Policy()
    profile = PROFILES[profile_name or role]
    # The planner writes the spec and the architecture (L/XL): it also gets the architecture skills.
    extra = ("architecture",) if role == "planner" else ()
    lean = policy.context == "lean"
    dirs = (resolved.plugin_dirs if lean and resolved is not None
            else stacks.plugin_dirs(stack, extra) if lean else None)
    restrict: dict[str, Any] = {}
    if dirs and resolved is not None and resolved.restrict and resolved.skills:
        restrict = {"skills": list(resolved.skills)}  # hides every skill not listed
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
        env=_env(policy),
        # No MCP: the account connectors join after the first turn, add tens of thousands
        # of tokens per request and invalidate the prompt cache. The factory does not use them.
        # MCP: none unless the resolution lists servers for this stack and task
        mcp_servers=dict(resolved.mcp) if lean and resolved is not None else {},
        strict_mcp_config=True,
        **restrict,
        output_format={"type": "json_schema", "schema": schema.model_json_schema()},
    )


def options_for(request: AgentRequest) -> ClaudeAgentOptions:
    return build_options(role=request.role, cwd=request.cwd, policy=request.policy,
                         stack=request.stack, add_dirs=list(request.add_dirs),
                         resume=request.resume, schema=request.schema,
                         profile_name=_PROFILE_OF_ACCESS.get(request.access),
                         resolved=request.resolved)


def _trace_line(msg: Any) -> str:
    """One SDK message as a normalized trace line (see agents/trace.py)."""
    if isinstance(msg, AssistantMessage):
        return trace.line("assistant", trace.blocks_from(msg.content), model=msg.model)
    if isinstance(msg, UserMessage):
        return trace.line("user", trace.blocks_from(msg.content))
    if isinstance(msg, ResultMessage):
        return trace.line("result", subtype=msg.subtype, is_error=msg.is_error,
                          turns=msg.num_turns, cost_usd=msg.total_cost_usd,
                          session=msg.session_id,
                          # tokens by billing class (input, cache writes, cache reads, output)
                          usage=getattr(msg, "usage", None))
    if isinstance(msg, RateLimitEvent):
        info = msg.rate_limit_info
        return trace.line("rate_limit", status=info.status, limit=info.rate_limit_type,
                          resets_at=info.resets_at)
    if isinstance(msg, SystemMessage):
        return trace.line("system", subtype=getattr(msg, "subtype", None))
    return trace.line(type(msg).__name__.lower())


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
        out = trace_path.open("a") if trace_path else None
        try:
            async for msg in query_fn(prompt=p, options=opts):
                if out:
                    out.write(_trace_line(msg) + "\n")
                    out.flush()
                if isinstance(msg, RateLimitEvent) and msg.rate_limit_info.status == "rejected":
                    info = msg.rate_limit_info
                    limit.update(hit=True, resets_at=info.resets_at or limit["resets_at"],
                                 kind=info.rate_limit_type or limit["kind"])
                elif isinstance(msg, AssistantMessage) and msg.error == "rate_limit":
                    limit["hit"] = True
                if isinstance(msg, ResultMessage):
                    result = msg
        finally:
            if out:
                out.close()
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


class ClaudeAdapter:
    name = "claude"

    def __init__(self, query_fn: QueryFn = query) -> None:
        self.query_fn = query_fn

    async def run(self, prompt: str, request: AgentRequest, *, trace_path: Path | None = None,
                  timeout_s: float | None = None,
                  schema: type[BaseModel] = Handoff) -> AgentResult:
        return await run_agent(prompt, options_for(request), trace_path=trace_path,
                               timeout_s=timeout_s, schema=schema, query_fn=self.query_fn)

    def check(self) -> str | None:
        if shutil.which("claude") is None:
            return "`claude` (Claude Code) is not installed or not on the PATH"
        return None
