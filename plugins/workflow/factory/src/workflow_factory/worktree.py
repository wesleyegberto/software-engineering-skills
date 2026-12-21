"""Git worktrees of the factory, under the policy's `worktrees_dir` (default .wfactory/worktrees)."""

from __future__ import annotations

import subprocess
import threading
from pathlib import Path

_CREATE = threading.Lock()  # `git worktree add` is not safe across threads of the same repo


class WorktreeError(RuntimeError):
    pass


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise WorktreeError(f"git {' '.join(args)}: {(proc.stderr or proc.stdout).strip()}")
    return proc


def toplevel(path: Path) -> Path | None:
    proc = _git(path, "rev-parse", "--show-toplevel", check=False)
    return Path(proc.stdout.strip()) if proc.returncode == 0 else None


def current_branch(repo: Path) -> str | None:
    """Branch the project is on (None outside a repo or on a detached HEAD)."""
    proc = _git(repo, "branch", "--show-current", check=False)
    return proc.stdout.strip() or None if proc.returncode == 0 else None


def default_branch(repo: Path) -> str | None:
    """Branch pull requests go to: the remote's default, else `main` or `master`, else the current."""
    proc = _git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD", check=False)
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip().split("/", 1)[-1]
    for name in ("main", "master"):
        if branch_exists(repo, name):
            return name
    return current_branch(repo)


def has_commits(repo: Path) -> bool:
    return _git(repo, "rev-parse", "--verify", "HEAD", check=False).returncode == 0


def switch_new(repo: Path, branch: str) -> None:
    """Creates `branch` from HEAD and checks it out; uncommitted files go along, as with `git switch`."""
    _git(repo, "switch", "-c", branch)


def changed_outside(repo: Path, rel: str) -> list[str]:
    """Tracked files with uncommitted changes outside `rel` (untracked files are not listed)."""
    out = _git(repo, "status", "--porcelain", "--untracked-files=no").stdout
    paths = [line[3:] for line in out.splitlines() if line.strip()]
    return [p for p in paths if not (p == rel or p.startswith(rel.rstrip("/") + "/"))]


def remote_url(repo: Path, name: str = "origin") -> str | None:
    proc = _git(repo, "remote", "get-url", name, check=False)
    return proc.stdout.strip() or None if proc.returncode == 0 else None


def merge(path: Path, branches: list[str], into: str) -> None:
    """Merges `branches` into the worktree. Idempotent: what is already contained changes nothing."""
    for dep in branches:
        proc = _git(path, "merge", "--no-edit", dep, check=False)
        if proc.returncode != 0:
            reason = (proc.stdout or proc.stderr).strip().splitlines()
            _git(path, "merge", "--abort", check=False)
            raise WorktreeError(
                f"conflict while merging dependency {dep} into {into}"
                f"{': ' + reason[-1] if reason else ''}. Resolve it in {path} "
                f"(`git merge {dep}`, fix, commit) and run again")


def ensure(repo: Path, feature: str, slug: str, dep_branches: list[str],
           base: str | None = None, root: str = ".claude/worktrees") -> tuple[Path, str]:
    """Creates (or reuses) the `slug` worktree and merges the dependency branches.

    A new branch starts from `base` (the feature branch, which carries the feature documents)
    or, without one, from HEAD.
    """
    path = repo / root / f"factory-{feature}-{slug}"
    branch = f"factory/{feature}/{slug}"
    with _CREATE:
        if not path.exists():
            if _git(repo, "rev-parse", "--verify", "HEAD", check=False).returncode != 0:
                raise WorktreeError("repository has no commits; make an initial commit or use --no-commit")
            known = _git(repo, "rev-parse", "--verify", f"refs/heads/{branch}", check=False)
            if known.returncode == 0:
                _git(repo, "worktree", "add", str(path), branch)
            else:
                _git(repo, "worktree", "add", "-b", branch, str(path), base or "HEAD")
    merge(path, dep_branches, branch)
    return path, branch


def init_repo(path: Path) -> None:
    """`git init` plus an empty initial commit, so branches and worktrees have something to start from."""
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-q")
    _git(path, "commit", "-q", "--allow-empty", "-m", "chore: initial commit")


def dirty(path: Path) -> list[str]:
    """Paths with uncommitted changes (untracked included)."""
    out = _git(path, "status", "--porcelain").stdout
    return [line[3:] for line in out.splitlines() if line.strip()]


def changed_files(path: Path) -> list[str]:
    """Every file with uncommitted changes, one by one (inside untracked folders too)."""
    out = _git(path, "status", "--porcelain", "-uall").stdout
    return [line[3:].split(" -> ")[-1].strip('"') for line in out.splitlines() if line.strip()]


def commit(path: Path, message: str, files: list[str] | None = None) -> list[str]:
    """Commits the work of the unit and returns the paths left out.

    With `files` (the ones the implementer declared), only those go in: files generated by
    builds and tests (caches, lockfiles) are left out. Without `files`, everything goes in.
    """
    if files:
        _git(path, "reset", "-q")  # unstage what the agent may have staged: only `files` go in
        root = path.resolve()
        for name in files:
            p = Path(name)
            if p.is_absolute():
                try:
                    p = p.resolve().relative_to(root)
                except ValueError:
                    continue  # outside the worktree
            _git(path, "add", "-A", "--", str(p), check=False)
    else:
        _git(path, "add", "-A")
    if _git(path, "diff", "--cached", "--quiet", check=False).returncode == 0:
        left = dirty(path)
        if files and left:
            raise WorktreeError("none of the files declared in the handoff has changes, but the "
                                f"worktree has: {', '.join(left[:10])}")
        return left
    _git(path, "commit", "-m", message)
    return dirty(path)


def commit_paths(path: Path, paths: list[str], message: str, force: list[str] | None = None) -> bool:
    """Commits `paths` (relative to the worktree) and nothing else; True when a commit was made.

    `force` lists files to add even though a .gitignore ignores them.
    """
    _git(path, "add", "-A", "--", *paths)
    if force:
        _git(path, "add", "-f", "--", *force)
        paths = [*paths, *force]
    if _git(path, "diff", "--cached", "--quiet", "--", *paths, check=False).returncode == 0:
        return False  # nothing changed since the last commit of these paths
    _git(path, "commit", "-m", message, "--", *paths)
    return True


def gitignore(repo: Path, marker: str, patterns: list[str]) -> bool:
    """Writes a marked block of patterns to the project's `.gitignore` (versioned, shared with the
    team). Idempotent: the block of the same marker is replaced, never duplicated, and nothing
    outside it is touched. Returns True when the file changed."""
    path = repo / ".gitignore"
    old = path.read_text() if path.exists() else ""
    begin, end = f"# >>> {marker}", f"# <<< {marker}"
    lines = old.splitlines()
    if begin in lines and end in lines:
        del lines[lines.index(begin):lines.index(end) + 1]
    new = "\n".join([*lines, begin, *patterns, end]) + "\n"
    if new == old:
        return False
    path.write_text(new)
    return True


def exclude(repo: Path, marker: str, patterns: list[str]) -> Path:
    """Writes a marked block of patterns to .git/info/exclude (local, shared by every worktree).

    Idempotent: the block of the same marker is replaced, never duplicated.
    """
    common = Path(_git(repo, "rev-parse", "--git-common-dir").stdout.strip())
    path = (common if common.is_absolute() else repo / common) / "info" / "exclude"
    path.parent.mkdir(parents=True, exist_ok=True)
    begin, end = f"# >>> {marker}", f"# <<< {marker}"
    lines = path.read_text().splitlines() if path.exists() else []
    if begin in lines and end in lines:
        del lines[lines.index(begin):lines.index(end) + 1]
    path.write_text("\n".join([*lines, begin, *patterns, end]) + "\n")
    return path


def head(path: Path) -> str:
    return _git(path, "rev-parse", "HEAD").stdout.strip()


def unwind(path: Path, to: str) -> int:
    """Undoes the commits made on top of `to`, keeping their changes in the working tree
    (unstaged). Returns how many commits were undone."""
    count = int(_git(path, "rev-list", "--count", f"{to}..HEAD").stdout.strip() or 0)
    if count:
        _git(path, "reset", "-q", to)
    return count


def tracked_changes(path: Path) -> list[str]:
    """Tracked files with uncommitted changes (untracked files, such as caches, are left out)."""
    out = _git(path, "status", "--porcelain", "--untracked-files=no").stdout
    return [line[3:] for line in out.splitlines() if line.strip()]


def snapshot(path: Path, ref: str, message: str) -> str | None:
    """Saves the worktree as it is (tracked and untracked, honouring .gitignore) to `ref`.

    Uses a temporary index, so neither the worktree, the index nor the branch change.
    Returns the commit, or None when there is nothing beyond HEAD to save.
    """
    import os
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(tmp) / "index")}

        def git(*args: str) -> str:
            proc = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True,
                                  env=env)
            if proc.returncode != 0:
                raise WorktreeError(f"git {' '.join(args)}: {(proc.stderr or proc.stdout).strip()}")
            return proc.stdout.strip()

        git("read-tree", "HEAD")
        git("add", "-A")
        tree = git("write-tree")
        if tree == git("rev-parse", "HEAD^{tree}"):
            return None
        commit = git("commit-tree", tree, "-p", "HEAD", "-m", message)
    _git(path, "update-ref", ref, commit)
    return commit


def delete_refs(repo: Path, prefix: str) -> list[str]:
    """Deletes every ref under `prefix` (e.g. refs/factory-attempts/<feature>/<slug>/)."""
    out = _git(repo, "for-each-ref", "--format=%(refname)", prefix).stdout.split()
    for ref in out:
        _git(repo, "update-ref", "-d", ref)
    return out


def is_ignored(path: Path, rel: str) -> bool:
    """True when `rel` is ignored by the project's .gitignore files."""
    return _git(path, "check-ignore", "-q", rel, check=False).returncode == 0


def branch_exists(repo: Path, branch: str) -> bool:
    return _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}",
                check=False).returncode == 0


def is_ancestor(repo: Path, branch: str, of: str) -> bool:
    """True when the whole history of `branch` is already contained in `of`."""
    if not (branch_exists(repo, branch) and branch_exists(repo, of)):
        return False
    return _git(repo, "merge-base", "--is-ancestor", branch, of, check=False).returncode == 0


def remove(repo: Path, path: Path | None, branch: str | None) -> None:
    """Removes the worktree (discarding what was not committed) and deletes the local branch.

    The caller decides whether it is safe: there is no merge check here.
    """
    if path and path.exists():
        _git(repo, "worktree", "remove", "--force", str(path))
    _git(repo, "worktree", "prune", check=False)
    if branch and branch_exists(repo, branch):
        _git(repo, "branch", "-D", branch)


def publish(path: Path, branch: str, remote: str = "origin") -> None:
    """Pushes the branch to the remote (without forcing) and sets the upstream."""
    _git(path, "push", "-u", remote, branch)
