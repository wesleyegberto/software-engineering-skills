#!/usr/bin/env python3
"""Claude Code tool hints: the canonical form in the source and its removal for other hosts.

Skills, commands and agents are written as prose that works on any host, with the Claude Code
tool as a hint in parentheses right after the action:

  ask the user (`AskUserQuestion`)            start the `code-reviewer` subagent (`Agent`)
  load the `java-code-review` skill (`Skill`)  stop the agent (`TaskStop`)
  switch to the worktree (`EnterWorktree`)     return to the original directory (`ExitWorktree`)

A hint may carry details after the tool name: (`Agent`, `subagent_type: "plugin:name"`).
Two structured forms are also allowed:

  Agent:                                      a subagent spec block; on other hosts it becomes
    subagent_type: "plugin:name"              `Subagent:` / `agent: "name"`
  a line that mentions EnterPlanMode/ExitPlanMode, removed on other hosts

`strip()` turns the source into the text for a non-Claude host: it removes the hints and the plan
mode lines, rewrites the spec blocks, drops this repo's plugin prefixes from `plugin:name`
references (other hosts name agents and skills without them) and, when the text starts
subagents, adds one line on what to do when the host cannot.

Usage:
  scripts/tool_hints.py --check   # exit 1 if a source file names a Claude Code tool outside the
                                  # canonical forms (listed with file:line)
  scripts/tool_hints.py FILE      # print FILE as another host would get it
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_NAMES = ("architecture", "devops", "docs", "frontend", "java", "node",
                "programming-skills", "python", "workflow")
# Claude Code only: not linted (they still get stripped when staged).
CLAUDE_ONLY = ("plugins/workflow/factory/", "plugins/workflow/skills/workflow-factory-run/",
               "plugins/programming-skills/skills/terminal-monitor/")

HINT = re.compile(r" ?\(`(?:AskUserQuestion|Agent|Skill|TaskStop|EnterWorktree|ExitWorktree)`[^()\n]*\)")
PLAN_LINE = re.compile(r"^.*\b(?:EnterPlanMode|ExitPlanMode)\b.*\n", re.M)
SPEC_HEAD = re.compile(r"^(\s*)Agent:[ \t]*$", re.M)
SPEC_TYPE = re.compile(r'^(\s*)subagent_type:[ \t]*"?([^"#\n]+?)"?([ \t]*#.*)?$', re.M)
PREFIX = re.compile(r"(?<=[`\"'])(?:%s):(?=[\w-]+[`\"'])" % "|".join(PLUGIN_NAMES))
BARE_PREFIX = re.compile(r"\b(?:%s):(?=[\w-])" % "|".join(PLUGIN_NAMES))
LEFTOVER = re.compile(r"AskUserQuestion|TaskStop|EnterPlanMode|ExitPlanMode|EnterWorktree|ExitWorktree|subagent_type"
                      r"|`Agent`|`Skill`|\bAgent tool\b|\bSkill tool\b|\bAgent\(")
NO_SUBAGENTS = ("If you cannot start subagents, do each subagent step yourself in this session, "
                "in order, following the prompt the subagent would receive.")


def strip(text: str) -> str:
    """Source text -> text for a non-Claude host."""
    starts_subagents = bool(SPEC_HEAD.search(text) or re.search(r"\(`Agent`", text))
    text = PLAN_LINE.sub("", text)
    text = HINT.sub("", text)
    text = SPEC_HEAD.sub(r"\1Subagent:", text)
    text = SPEC_TYPE.sub(lambda m: f'{m.group(1)}agent: "{m.group(2).split(":")[-1]}"'
                         + BARE_PREFIX.sub("", m.group(3) or ""), text)
    text = PREFIX.sub("", text)
    if starts_subagents:
        text = add_note(text, NO_SUBAGENTS)
    return text


def add_note(text: str, note: str) -> str:
    """Insert `note` before the first `## ` heading outside code fences (else at the end)."""
    lines = text.splitlines(keepends=True)
    in_fence = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence and line.startswith("## "):
            return "".join(lines[:i]) + f"> {note}\n\n" + "".join(lines[i:])
    return text.rstrip("\n") + f"\n\n> {note}\n"


def violations(text: str) -> list[tuple[int, str]]:
    """Lines whose Claude Code tool names are outside the canonical forms."""
    clean = PLAN_LINE.sub(lambda _: "\n", text)  # keep line numbers
    clean = HINT.sub("", clean)
    clean = SPEC_HEAD.sub(r"\1Subagent:", clean)
    clean = SPEC_TYPE.sub(r"\1agent: x", clean)
    return [(n, line.strip()) for n, line in enumerate(clean.splitlines(), 1) if LEFTOVER.search(line)]


def source_files() -> list[Path]:
    files = [p for p in (ROOT / "plugins").rglob("*") if p.suffix in (".md", ".toml") and p.is_file()]
    return sorted(p for p in files if not str(p.relative_to(ROOT)).startswith(CLAUDE_ONLY))


def main() -> int:
    args = sys.argv[1:]
    if args == ["--check"]:
        found = 0
        for path in source_files():
            for n, line in violations(path.read_text()):
                print(f"{path.relative_to(ROOT)}:{n}: {line[:140]}")
                found += 1
        if found:
            print(f"{found} Claude Code tool reference(s) outside the canonical hint forms "
                  "(see scripts/tool_hints.py)", file=sys.stderr)
            return 1
        print("all Claude Code tool references use the canonical hint forms")
        return 0
    if len(args) == 1 and Path(args[0]).is_file():
        sys.stdout.write(strip(Path(args[0]).read_text()))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
