"""The feature documents as the state of the gates.

`prd.md`, `spec.md` and `plan.md` carry `status` in their frontmatter (conventions.md, "Status
values"). A stage gate is satisfied when the document says so; `factory.approvals` is a cache
derived from it. A folder whose documents have no status (older runs) falls back to the cache.
"""

from __future__ import annotations

import re
from pathlib import Path

# Documents that make up each stage gate (a missing file is skipped).
GATE_FILES = {
    "readiness": ("prd.md",),
    "spec": ("spec.md", "architecture.md"),
    "plan": ("plan.md",),
}
# Statuses that mean "approved" (or later) for each gate.
APPROVED = {
    "readiness": {"approved"},
    "spec": {"approved"},
    "plan": {"approved", "implementing", "verifying", "done"},
}
# What `approve` writes into the documents of a gate.
APPROVE_AS = "approved"

_STATUS = re.compile(r"^status:[ \t]*(\S*)[ \t]*$")


def _split(text: str) -> tuple[list[str], int] | None:
    """Lines of the text and the index of the closing `---`, or None without frontmatter."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return lines, i
    return None


def read_status(path: Path) -> str | None:
    """`status` of the frontmatter, lowercase; None when the file, the frontmatter or the field is missing."""
    try:
        parts = _split(path.read_text(errors="replace"))
    except OSError:
        return None
    if parts is None:
        return None
    lines, end = parts
    for line in lines[1:end]:
        m = _STATUS.match(line)
        if m:
            return m.group(1).strip("\"'").lower() or None
    return None


def set_status(path: Path, status: str) -> bool:
    """Sets `status` inside the frontmatter only; adds the field when it is missing.

    False when there is no file or no frontmatter (nothing is written).
    """
    try:
        text = path.read_text()
    except OSError:
        return False
    parts = _split(text)
    if parts is None:
        return False
    lines, end = parts
    for i in range(1, end):
        m = _STATUS.match(lines[i])
        if m:
            if m.group(1).strip("\"'") == status:
                return True
            lines[i] = f"status: {status}"
            break
    else:
        lines.insert(end, f"status: {status}")
    path.write_text("\n".join(lines))
    return True


def gate_state(folder: Path, gate: str) -> str | None:
    """`approved` or `draft` according to the documents of the gate; None without any status.

    Every document of the gate that has a status must be approved. One that is not (`draft`, or
    anything else) keeps the gate open.
    """
    found = [s for f in GATE_FILES.get(gate, ()) if (s := read_status(folder / f)) is not None]
    if not found:
        return None
    return "approved" if all(s in APPROVED[gate] for s in found) else "draft"


def is_approved(approvals: list[str], folder: Path | None, gate: str) -> bool:
    """The document decides; the cache (`approvals`) only when the documents say nothing."""
    if folder is not None:
        doc = gate_state(folder, gate)
        if doc is not None:
            return doc == "approved"
    return gate in approvals


def write_approval(folder: Path, gate: str) -> None:
    """Marks the documents of the gate as approved (those that exist and have frontmatter).

    Never lowers a later status (`plan.md` already `implementing` stays so).
    """
    for f in GATE_FILES.get(gate, ()):
        path = folder / f
        current = read_status(path)
        if current is not None and current in APPROVED[gate]:
            continue
        set_status(path, APPROVE_AS)


def write_draft(folder: Path, gate: str) -> None:
    """Returns the documents of the gate to `draft` (a revision was requested)."""
    for f in GATE_FILES.get(gate, ()):
        set_status(folder / f, "draft")


def sync_approvals(folder: Path, approvals: list[str]) -> list[str]:
    """`approvals` with the stage gates aligned to the documents; other gates untouched."""
    out = list(approvals)
    for gate in GATE_FILES:
        doc = gate_state(folder, gate)
        if doc == "approved" and gate not in out:
            out.append(gate)
        elif doc == "draft" and gate in out:
            out.remove(gate)
    return out
