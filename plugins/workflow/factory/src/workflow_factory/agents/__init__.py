"""Agent CLIs the factory can drive. The engine and the pipeline only call `run(prompt, request)`.

Adapters are imported lazily, so a CLI's SDK is needed only when that CLI is used.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from ..models import Handoff
from .base import (ROLE_ACCESS, Access, AgentAdapter, AgentError, AgentRequest, AgentResult,
                   RunFn, describe_reset)

AVAILABLE = ("claude",)

_cache: dict[str, AgentAdapter] = {}


def adapter(name: str) -> AgentAdapter:
    if name not in AVAILABLE:
        raise ValueError(f"unknown agent: {name} (available: {', '.join(AVAILABLE)})")
    if name not in _cache:
        if name == "claude":
            from .claude import ClaudeAdapter
            _cache[name] = ClaudeAdapter()
    return _cache[name]


async def run(prompt: str, request: AgentRequest, *, trace_path: Path | None = None,
              timeout_s: float | None = None, schema: type[BaseModel] = Handoff) -> AgentResult:
    """Runs `request` on the adapter its role is configured for."""
    return await adapter(request.agent).run(prompt, request, trace_path=trace_path,
                                            timeout_s=timeout_s, schema=schema)


def check(names: set[str]) -> list[str]:
    """Problems that keep these CLIs from running here (empty when all are ready)."""
    return [p for n in sorted(names) if (p := adapter(n).check())]


__all__ = ["AVAILABLE", "ROLE_ACCESS", "Access", "AgentAdapter", "AgentError", "AgentRequest",
           "AgentResult", "RunFn", "adapter", "check", "describe_reset", "run"]
