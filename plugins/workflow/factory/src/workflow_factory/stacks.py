"""Stack table (mirrors workflow-implement, Step 1) and detection."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Stack:
    key: str  # also the artifacts folder
    label: str
    skill: str  # skill *-feature-development; "" when the stack has none (generic flow)
    plugin: str  # plugin that contains the skill; "" when the stack has no plugin of its own
    layer: str  # backend | frontend
    test_command: str
    review_skill: str = "programming-skills:code-review-expert"
    skills: tuple[str, ...] = ()  # more `plugin:skill` for the implement kind, besides `skill`


GENERIC_SKILL = "programming-skills:feature-development"  # for stacks with no skill of their own

STACKS = {
    s.key: s
    for s in (
        Stack("java", "Java / Spring Boot", "java:java-feature-development", "java", "backend", "./mvnw test | ./gradlew test",
              review_skill="java:java-code-review"),
        Stack("node", "Node.js / NestJS", "node:node-feature-development", "node", "backend", "npm test"),
        Stack("nextjs", "Next.js", "frontend:nextjs-feature-development", "frontend", "frontend", "npm test"),
        Stack("react", "React (SPA)", "frontend:react-feature-development", "frontend", "frontend", "npm test"),
        Stack("python", "Python", "python:python-feature-development", "python", "backend", "pytest",
              review_skill="python:python-code-review"),
        # Stacks without a `*-feature-development` skill of their own use the generic one
        # (programming-skills:feature-development), with the common skills plus the ones the
        # resolution maps to them (.wfactory/resolution.toml).
        Stack("angular", "Angular", GENERIC_SKILL, "programming-skills", "frontend", "npm test",
              skills=("frontend:angular-expert",)),
        Stack("ruby", "Ruby / Rails", GENERIC_SKILL, "programming-skills", "backend", "bundle exec rspec"),
        Stack("php", "PHP / Laravel", GENERIC_SKILL, "programming-skills", "backend", "vendor/bin/phpunit"),
        Stack("go", "Go", GENERIC_SKILL, "programming-skills", "backend", "go test ./..."),
        Stack("rust", "Rust", GENERIC_SKILL, "programming-skills", "backend", "cargo test"),
        Stack("dotnet", ".NET / C#", GENERIC_SKILL, "programming-skills", "backend", "dotnet test"),
    )
}


@dataclass(frozen=True)
class Project:
    """A buildable project of the repository: its stack and its folder (`.` = the root)."""

    stack: str
    path: str = "."

    @property
    def key(self) -> str:
        """Key of its test command in `Policy.test_commands`: the stack at the root, else the path."""
        return self.stack if self.path == "." else self.path


# Folders that never hold a project of the repository (dependencies, build output, run state).
SKIP_DIRS = frozenset({
    "node_modules", "target", "build", "dist", "out", "venv", "env", "site-packages",
    "__pycache__", "vendor", "coverage", "specs", "worktrees",
})
MAX_DEPTH = 3  # apps/api, packages/web/app, services/billing/api
_NODE_FAMILY = ("node", "nextjs", "react", "angular")
_WORKSPACE_FILES = ("pnpm-workspace.yaml", "turbo.json", "nx.json", "lerna.json")


def _read(path: Path) -> str:
    try:
        return path.read_text()
    except OSError:
        return ""


def _is_workspace_root(folder: Path) -> bool:
    """A folder that only groups packages: npm/yarn/pnpm/turbo/nx/lerna or uv workspaces."""
    if any((folder / n).is_file() for n in _WORKSPACE_FILES):
        return True
    return '"workspaces"' in _read(folder / "package.json") or "[tool.uv.workspace]" in _read(
        folder / "pyproject.toml")


def _classify(folder: Path) -> list[str]:
    """Stacks whose own signals are in `folder` (no recursion), in the workflow-implement order."""
    has = lambda *names: any(list(folder.glob(n)) for n in names)  # noqa: E731
    found: list[str] = []
    if has("pom.xml", "build.gradle*"):
        found.append("java")
    if has("package.json"):
        if has("angular.json"):
            found.append("angular")
        elif has("nest-cli.json"):
            found.append("node")
        elif has("next.config.*"):
            found.append("nextjs")
        elif has("src/App.tsx", "src/App.jsx"):
            found.append("react")
        elif not _is_workspace_root(folder):  # a workspace root without its own app is no project
            found.append("node")
    if has("pyproject.toml", "Pipfile", "requirements.txt") and not (
            "[tool.uv.workspace]" in _read(folder / "pyproject.toml")
            and not has("Pipfile", "requirements.txt")):
        found.append("python")
    if has("Gemfile"):
        found.append("ruby")
    if has("composer.json"):
        found.append("php")
    if has("go.mod"):
        found.append("go")
    if has("Cargo.toml") and not _is_cargo_workspace(folder):
        found.append("rust")
    if has("*.csproj", "*.fsproj", "*.sln", "*.slnx"):
        found.append("dotnet")
    return found


def _is_cargo_workspace(folder: Path) -> bool:
    """A Cargo.toml that only lists members (`[workspace]`, no `[package]`): no project of its own."""
    text = _read(folder / "Cargo.toml")
    return "[workspace]" in text and "[package]" not in text


def _family(stack: str) -> str:
    return "node" if stack in _NODE_FAMILY else stack


def detect_projects(repo: Path, max_depth: int = MAX_DEPTH) -> list[Project]:
    """Projects of the repository: the root and, in a monorepo, the packages below it.

    A folder is a project when it has the signals of a stack (`pom.xml`, `nest-cli.json`, ...).
    Modules of a project are part of it: a Maven/Gradle module, or a package of the same family
    inside a project that is not a workspace root, is not listed apart. Order: by path, root first.
    """
    out: list[Project] = []

    def walk(folder: Path, depth: int, claimed: frozenset[str]) -> None:
        rel = "." if folder == repo else folder.relative_to(repo).as_posix()
        mine = [s for s in _classify(folder) if _family(s) not in claimed]
        out.extend(Project(s, rel) for s in mine)
        if depth >= max_depth:
            return
        claimed = claimed | {_family(s) for s in mine}
        try:
            children = sorted(c for c in folder.iterdir() if c.is_dir())
        except OSError:
            return
        for child in children:
            if child.name.startswith(".") or child.name in SKIP_DIRS or child.is_symlink():
                continue
            walk(child, depth + 1, claimed)

    walk(repo, 0, frozenset())
    return out


def read_declared(folder: Path) -> list[tuple[Project, str | None]]:
    """Projects (and their test command) the feature's `codebase-analysis.md` declares in its
    `## Projects` table: `| Folder | Stack | Test command | Touched |`. Empty when there is none."""
    lines = _read(folder / "codebase-analysis.md").splitlines()
    out: list[tuple[Project, str | None]] = []
    inside = False
    for line in lines:
        if re.match(r"^#{1,6}\s+Projects\s*$", line.strip(), re.I):
            inside = True
            continue
        if inside and line.startswith("#"):
            break
        if not inside or not line.strip().startswith("|"):
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[1].lower() not in STACKS:
            continue  # header, separator or an unknown stack
        folder_cell = cells[0].strip("/").removeprefix("./") or "."
        test = cells[2] if len(cells) > 2 and cells[2] not in ("", "-", "—") else None
        out.append((Project(cells[1].lower(), folder_cell), test))
    return out


def merge_projects(detected: list[Project], declared: list[Project]) -> list[Project]:
    """The declared projects win over the detected ones of the same folder; the rest is kept."""
    taken = {p.path for p in declared}
    return [*(p for p in detected if p.path not in taken), *declared]


def detect(repo: Path) -> list[str]:
    """Stacks of the project (any folder of a monorepo), in the order of the workflow-implement table."""
    keys = {p.stack for p in detect_projects(repo)}
    return [k for k in STACKS if k in keys]


def pick(stacks: list[str], unit_text: str) -> str | None:
    """Stack of a unit: the only one, or by the [Frontend]/[Backend] tag in fullstack projects."""
    if not stacks:
        return None
    if len(stacks) == 1:
        return stacks[0]
    text = unit_text.lower()
    front, back = text.count("[frontend]"), text.count("[backend]")
    want = "frontend" if front > back else "backend"
    for key in stacks:
        if STACKS[key].layer == want:
            return key
    return stacks[0]


def resolve(projects: list[Project], unit_text: str, *, project: str = "",
            stack: str = "") -> tuple[Project | None, str | None]:
    """Project of a unit and, when it had to guess, a warning.

    In order: the plan's `**Project:**` (a path) and `**Stack:**` fields; the project folder the
    unit's tasks mention (`apps/api/src/...`, the one mentioned most); the [Frontend]/[Backend]
    tag. Several projects of that stack: the first one, with a warning.
    """
    if not projects:
        return None, None
    path = project.strip().strip("`").strip("/").removeprefix("./") or ""
    stack = stack.strip().strip("`").lower()
    if path:
        for p in projects:
            if p.path == path and (not stack or p.stack == stack):
                return p, None
        under = [p for p in projects if path.startswith(p.path + "/")]  # a folder inside a project
        if under:
            return max(under, key=lambda p: len(p.path)), None
        return None, f"project `{path}` is not a project of the repository"
    pool = [p for p in projects if not stack or p.stack == stack]
    if stack and not pool:
        return None, f"no project of stack `{stack}` in the repository"
    if not stack:
        counts = {p: len(re.findall(rf"(?<![\w./-]){re.escape(p.path)}/", unit_text))
                  for p in pool if p.path != "."}
        best = max(counts.values(), default=0)
        if best:
            top = [p for p, n in counts.items() if n == best]
            return top[0], None
        key = pick(list(dict.fromkeys(p.stack for p in pool)), unit_text)
        pool = [p for p in pool if p.stack == key]
    if len(pool) > 1:
        return pool[0], (f"{len(pool)} projects fit this unit ({', '.join(p.path for p in pool)}); "
                         f"using `{pool[0].path}`: add `**Project:**` to the unit in plan.md")
    return pool[0], None


def plugins_root() -> Path | None:
    """`plugins/` folder of this repository (or WFACTORY_PLUGINS_DIR)."""
    env = os.environ.get("WFACTORY_PLUGINS_DIR")
    root = Path(env) if env else Path(__file__).resolve().parents[4]
    return root if (root / "programming-skills" / ".claude-plugin").is_dir() else None


def skill_path(name: str) -> Path | None:
    """SKILL.md of a `plugin:skill` name in this repository, for CLIs without a Skill tool."""
    plugin, sep, skill = name.partition(":")
    root = plugins_root()
    if not sep or root is None:
        return None
    path = root / plugin / "skills" / skill / "SKILL.md"
    return path if path.is_file() else None


def plugin_dirs(stack: str | list[str] | None, extra: tuple[str, ...] = ()) -> list[Path] | None:
    """Minimal plugins for the role; None when they cannot be found (use the full context)."""
    root = plugins_root()
    if root is None:
        return None
    names = ["programming-skills", "workflow", *extra]
    for key in ([stack] if isinstance(stack, str) else stack or []):
        if STACKS[key].plugin and STACKS[key].plugin not in names:
            names.append(STACKS[key].plugin)
    return [root / n for n in names if (root / n / ".claude-plugin").is_dir()]
