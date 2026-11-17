"""Normalized trace: one JSON line per agent event, the same for every CLI.

    {"v": 1, "ts": "...", "kind": "assistant" | "user" | "result" | "rate_limit" | "system",
     "blocks": [{"kind": "text", "text": ...}, {"kind": "thinking", "text": ...},
                {"kind": "tool_use", "tool": ..., "input": ...},
                {"kind": "tool_result", "content": ..., "error": bool}],
     ...extra fields of the kind (session, cost_usd, turns, subtype, is_error, ...)}

Adapters write it; the dashboard reads it without knowing which CLI ran.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import datetime, timezone
from typing import Any

VERSION = 1


def line(kind: str, blocks: list[dict[str, Any]] | None = None, **extra: Any) -> str:
    rec = {"v": VERSION, "ts": datetime.now(timezone.utc).isoformat(), "kind": kind,
           "blocks": blocks or [], **extra}
    return json.dumps(rec, default=str, ensure_ascii=False)


def blocks_from(content: Any) -> list[dict[str, Any]]:
    """Content blocks in the shape most CLIs use (text, thinking, tool use and result)."""
    if isinstance(content, str):
        return [{"kind": "text", "text": content}]
    out: list[dict[str, Any]] = []
    for b in content or []:
        if dataclasses.is_dataclass(b):
            b = dataclasses.asdict(b)
        if not isinstance(b, dict):
            continue
        if "thinking" in b:
            out.append({"kind": "thinking", "text": b["thinking"]})
        elif "tool_use_id" in b:
            out.append({"kind": "tool_result", "content": b.get("content"),
                        "error": bool(b.get("is_error"))})
        elif "name" in b and "input" in b:
            out.append({"kind": "tool_use", "tool": b["name"], "input": b["input"]})
        elif "text" in b:
            out.append({"kind": "text", "text": b["text"]})
    return out
