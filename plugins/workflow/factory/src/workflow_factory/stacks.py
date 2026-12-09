"""Stack table (mirrors workflow-implement, Step 1) and detection."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Stack:
    key: str  # also the artifacts folder
    label: str
    skill: str  # skill *-feature-development
    plugin: str  # plugin that contains the skill
    layer: str  # backend | frontend
    test_command: str
    review_skill: str = "programming-skills:code-review-expert"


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
    )
}


def detect(repo: Path) -> list[str]:
    """Stacks of the project, in the order of the workflow-implement table."""
    has = lambda *names: any(list(repo.glob(n)) for n in names)  # noqa: E731
    found: list[str] = []
    if has("pom.xml", "build.gradle*"):
        found.append("java")
    if has("package.json"):
        if has("nest-cli.json"):
            found.append("node")
        elif has("next.config.*"):
            found.append("nextjs")
        elif has("src/App.tsx"):
            found.append("react")
        else:
            found.append("node")
    if has("pyproject.toml", "Pipfile", "requirements.txt"):
        found.append("python")
    return found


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
        if STACKS[key].plugin not in names:
            names.append(STACKS[key].plugin)
    return [root / n for n in names if (root / n / ".claude-plugin").is_dir()]
