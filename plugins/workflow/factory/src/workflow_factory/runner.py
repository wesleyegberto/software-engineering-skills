"""Compatibility module: the agent layer moved to `workflow_factory.agents`.

`agents.base` holds what is common to every CLI (request, result, errors); `agents.claude` is
the Claude Code adapter. These names stay importable from here.
"""

from __future__ import annotations

from .agents.base import AgentError, AgentRequest, AgentResult, describe_reset
from .agents.claude import (ACCESS_PROFILES, PROFILES, REPAIR_PROMPT, Profile, QueryFn,
                            build_options, options_for, run_agent)

__all__ = ["ACCESS_PROFILES", "PROFILES", "REPAIR_PROMPT", "AgentError", "AgentRequest",
           "AgentResult", "Profile", "QueryFn", "build_options", "describe_reset", "options_for",
           "run_agent"]
