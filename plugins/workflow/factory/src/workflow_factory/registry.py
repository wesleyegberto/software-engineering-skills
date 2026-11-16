"""Global registry of the factory features, so the dashboard can see every project.

Every `wfactory init`/`run` records the feature folder in
`$WFACTORY_STATE_DIR` (or `$XDG_STATE_HOME/wfactory`, or `~/.local/state/wfactory`).
The registry only points to the folders; the state stays in each `factory.json`.
"""

from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .state import STATE_FILE

REGISTRY_FILE = "registry.json"
_LOCK_FILE = ".registry.lock"
_SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "target", "build", "dist", "__pycache__",
              ".claude"}


@dataclass
class Entry:
    folder: str  # feature folder (.specs/features/<name>), absolute
    repo: str  # project root
    added_at: str

    @property
    def exists(self) -> bool:
        return (Path(self.folder) / STATE_FILE).is_file()


def state_dir() -> Path:
    if env := os.environ.get("WFACTORY_STATE_DIR"):
        return Path(env)
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "wfactory"


def _read(path: Path) -> list[Entry]:
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return []
    out = []
    for item in raw.get("features", []):
        try:
            out.append(Entry(folder=item["folder"], repo=item["repo"],
                             added_at=item.get("added_at", "")))
        except (KeyError, TypeError):
            continue
    return out


@contextmanager
def _transaction() -> Iterator[list[Entry]]:
    d = state_dir()
    d.mkdir(parents=True, exist_ok=True)
    with open(d / _LOCK_FILE, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        entries = _read(d / REGISTRY_FILE)
        yield entries
        tmp = d / f"{REGISTRY_FILE}.tmp"
        tmp.write_text(json.dumps({"features": [asdict(e) for e in entries]}, indent=2) + "\n")
        os.replace(tmp, d / REGISTRY_FILE)


def entries() -> list[Entry]:
    return _read(state_dir() / REGISTRY_FILE)


def register(folder: Path, repo: Path) -> bool:
    """Registers the feature; returns True when it was not in the registry yet."""
    folder, repo = folder.resolve(), repo.resolve()
    with _transaction() as items:
        for e in items:
            if Path(e.folder) == folder:
                e.repo = str(repo)
                return False
        items.append(Entry(folder=str(folder), repo=str(repo),
                           added_at=datetime.now(timezone.utc).isoformat(timespec="seconds")))
        return True


def unregister(folder: Path) -> bool:
    folder = folder.resolve()
    with _transaction() as items:
        before = len(items)
        items[:] = [e for e in items if Path(e.folder) != folder]
        return len(items) < before


def prune() -> list[Entry]:
    """Removes from the registry the features whose factory.json no longer exists."""
    with _transaction() as items:
        gone = [e for e in items if not e.exists]
        items[:] = [e for e in items if e.exists]
        return gone


def _repo_of(folder: Path) -> Path:
    # .specs/features/<name> -> project root
    parts = folder.parts
    for i in range(len(parts) - 2, 0, -1):
        if parts[i] == "features" and parts[i - 1] == ".specs":
            return Path(*parts[: i - 1])
    return folder.parent


def scan(root: Path, *, max_depth: int = 6) -> list[Path]:
    """Finds `.specs/features/*/factory.json` below `root` and registers what it finds."""
    root = root.expanduser().resolve()
    found: list[Path] = []
    for dirpath, dirnames, _ in os.walk(root):
        here = Path(dirpath)
        depth = len(here.relative_to(root).parts)
        if (here / ".specs" / "features").is_dir():
            for f in sorted((here / ".specs" / "features").iterdir()):
                if (f / STATE_FILE).is_file():
                    found.append(f)
        if depth >= max_depth:
            dirnames[:] = []
        else:
            dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS and not d.startswith(".")]
    for f in found:
        register(f, _repo_of(f))
    return found
