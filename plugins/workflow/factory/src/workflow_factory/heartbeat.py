"""Heartbeat of a `wfactory run`: tells the dashboard whether a live process runs the feature.

The `running` status in factory.json is not enough: after a `kill -9` it stays there.
The process that runs agents writes `.factory.run` with its pid and refreshes `heartbeat_at`;
the dashboard checks the pid and the age of the heartbeat.
"""

from __future__ import annotations

import json
import os
import socket
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

RUN_FILE = ".factory.run"
INTERVAL_S = 10.0
STALE_AFTER_S = 3 * INTERVAL_S

Liveness = Literal["alive", "dead", "idle"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _write(path: Path, data: dict) -> None:
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data))
    os.replace(tmp, path)


@contextmanager
def beat(folder: Path, command: str, *, interval: float = INTERVAL_S) -> Iterator[None]:
    """Keeps `.factory.run` up to date while the block runs; removes it on exit."""
    path = folder.resolve() / RUN_FILE
    started = _now().isoformat(timespec="seconds")
    info = {"pid": os.getpid(), "host": socket.gethostname(), "command": command,
            "started_at": started, "heartbeat_at": started}
    stop = threading.Event()

    def refresh() -> None:
        while not stop.wait(interval):
            info["heartbeat_at"] = _now().isoformat(timespec="seconds")
            try:
                _write(path, info)
            except OSError:
                pass

    try:
        _write(path, info)
    except OSError:
        yield  # no heartbeat; the run goes on
        return
    t = threading.Thread(target=refresh, name="wfactory-heartbeat", daemon=True)
    t.start()
    try:
        yield
    finally:
        stop.set()
        t.join(timeout=2)
        try:
            current = json.loads(path.read_text())
            if current.get("pid") == os.getpid():
                path.unlink()
        except (OSError, json.JSONDecodeError):
            pass


def read(folder: Path) -> dict | None:
    try:
        return json.loads((folder / RUN_FILE).read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _pid_alive(pid: int) -> bool:
    if pid <= 0:  # 0 and negative values address process groups, not a pid
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # exists, but belongs to another user
    return True


def liveness(folder: Path, *, now: datetime | None = None) -> tuple[Liveness, dict | None]:
    """`alive`: a process is running; `dead`: the file of a process that died was left behind;
    `idle`: no process."""
    info = read(folder)
    if info is None:
        return "idle", None
    now = now or _now()
    try:
        age = (now - datetime.fromisoformat(info["heartbeat_at"])).total_seconds()
    except (KeyError, ValueError, TypeError):
        return "dead", info
    same_host = info.get("host") == socket.gethostname()
    pid = info.get("pid")
    if not isinstance(pid, int) or (same_host and not _pid_alive(pid)):
        return "dead", info
    return ("alive" if age <= STALE_AFTER_S else "dead"), info
