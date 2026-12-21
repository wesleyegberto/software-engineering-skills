"""Agent prompts. Mirrors workflow-implement/references/agent-prompt.md,
adapted for headless runs (absolute paths, no checkpoints with the user)."""

from __future__ import annotations

from pathlib import Path

from . import stacks
from .models import Factory, Handoff, Node, Review, TestRun
from .profiles import SECURITY_CHECKLIST, TEST_RULES, StackProfile, profile
from .stacks import STACKS, skill_path
from .wfcore.unit import acceptance_rule, artifacts_dir, project_note, references, section_of, unit_scenarios  # noqa: F401

# Label -> file name (fixed names, conventions.md; old names are migrated by workflow-specify).
_CONVENTIONS = "workflow/skills/workflow-intake/references/conventions.md"
_CONVENTIONS_REL = _CONVENTIONS
_QUALITY = "workflow/skills/workflow-implement/references/quality.md"
_PRD_TEMPLATE = "workflow/skills/workflow-intake/references/prd-template.md"


def reference_section(rel: str, title: str) -> str:
    """Body of the `## <title>` section of a workflow reference file (its single source), or a
    pointer to it when the plugins folder cannot be found."""
    root = stacks.plugins_root()
    path = root / rel if root else None
    if path and path.exists():
        found = section_of(path.read_text(), title)
        if found is not None:
            return found
    return (f"the \"{title}\" section of {Path(rel).name} (find it with Glob "
            f"`**/{'/'.join(Path(rel).parts[-3:])}`)")


def acceptance_tests(level: str = "##") -> str:
    """The acceptance-scenario rule, read from quality.md (its single source)."""
    return acceptance_rule(reference_section(_QUALITY, "Acceptance scenarios"), level)


def _verifyreferences(folder: Path) -> list[str]:
    """What the feature verification reads: the PRD (its validation criteria and business rules
    are what it checks coverage against) and the usual references."""
    prd = folder / "prd.md"
    return ([f"- PRD: {prd}"] if prd.exists() else []) + references(folder)


def _conventions_line() -> str:
    """The conventions file of the workflow, by absolute path (a reviewer's working directory is
    the project, where a Glob would not find the plugin); a pointer when it cannot be found."""
    root = stacks.plugins_root()
    path = root / _CONVENTIONS_REL if root else None
    if path and path.exists():
        return f"Conventions of the workflow (read only if an id or status is unclear): {path}"
    return ("Conventions of the workflow (only if an id or status is unclear): find conventions.md "
            "with Glob `**/workflow-intake/references/conventions.md`; go on without it if not found.")


def implement_prompt(folder: Path, factory: Factory, node: Node, block: str,
                     previous: str | None = None) -> str:
    enabler = node.kind == "enabler"
    stack = STACKS.get(node.stack or "")
    scope = ("Stay within the enabler's scope; do not implement user stories."
             if enabler else
             "Implement all tasks of this story, verify each acceptance criterion, "
             "do not implement other stories.")
    command = factory.policy.test_command(node.stack, node.project) or (stack.test_command if stack else None)
    tests = (f" Run the tests with `{command}`: the orchestrator runs this same command after your "
             "handoff and sends the unit back to you if it fails." if command else "")
    how = (f"{_load(stack.skill)} and follow it, starting at its implementation phase.{tests}"
           if stack and stack.skill else
           f"No stack-specific skill was detected: implement directly, following the project's patterns.{tests}")
    retry = (f"\n## Previous attempt\nA previous attempt ended with: {previous}\n"
             "The working directory may hold partial work from it: inspect it before changing anything.\n"
             if previous else "")
    refs = "\n".join(references(folder)) or "- (none found besides the unit block above)"
    # With the factory review on, the skill's own review would be duplicate work.
    external = ("""## External review (factory mode)
After your handoff the orchestrator runs the test suite itself and a separate, independent agent
reviews your work; its findings come back to you to fix. So skip your skill's own code review
step (no reviewer subagent, no review file). Still write the tests, run them and run the
verification step.

""" if factory.policy.max_review_rounds > 0 else "")
    return f"""Implement this {'enabler' if enabler else 'user story'} as part of the {factory.feature} feature.

## {'Enabler' if enabler else 'Story'} to implement
{block}{project_note(node)}{unit_scenarios(folder, block)}
## How
{how}

## Reference files (read before implementing; paths only)
{refs}
{retry}
## Pre-supplied context (workflow mode)
This run is headless, started by the workflow factory orchestrator. Requirements, codebase analysis and
architecture are already approved. There is no user to talk to: do not interview, do not redo
discovery, codebase-analysis or architecture phases, and skip every approval checkpoint of the
skill. If you truly cannot proceed without a human decision, stop and return status
"needs_human" with the questions. Do not guess requirements.

{external}## Rules
- Follow the existing code patterns of this project.
- Tests: follow the project's testing strategy. Test behavior through the public interface; prefer
  few meaningful tests over one test per input; do not mock internal collaborators; do not test
  trivial code (getters, DTOs, mappers, wiring).
- {scope}
- Do not commit, push or open a pull request: the orchestrator versions the work.

{acceptance_tests()}

## Artifact destination override
At the Completion phase, move only implementation.md and quality.md to:
  {artifacts_dir(folder, node)}
Create the directory if needed. Do NOT move them to docs/features/. Write no summary.md and delete
your temp dir afterwards: the other phase files are working copies, and your handoff is the record.

## Handoff (your final answer)
- status "done": every task is implemented, every acceptance criterion is verified and the tests pass.
- status "blocked": you could not finish; explain why in notes and list criteria_unmet.
- status "needs_human": a decision is required; put the questions in questions.
- files: every source file you created, modified or deleted, as paths relative to the working
  directory. Only these are committed, so leave out generated files (caches, build output).
- criteria_verified / criteria_unmet: the acceptance criteria ids (`SC-3`, `E1-AC1`), one per entry. A
  `[manual]` scenario, or an `[e2e]` one left without a test, counts as verified only when the code
  that delivers it is in place; say so in notes.
- scenario_tests: one entry per acceptance criterion that has a test, as
  `SC-3: <test file>::<test name>` (several tests: one entry each). The reviewer starts from it.
"""


def _bullets(items) -> str:
    return "\n".join(f"- {i}" for i in items)


def _load(name: str) -> str:
    """How to load a skill on any CLI: its Skill tool, or the SKILL.md file itself."""
    path = skill_path(name)
    if path is None:
        return f"Load the skill `{name}` with your Skill tool"
    return f"Load the skill `{name}` (with your Skill tool if you have one; otherwise read `{path}`)"


def _skills(pairs) -> str:
    lines = []
    for name, when in pairs:
        path = skill_path(name)
        lines.append(f"- `{name}`: {when}" + (f" (file: `{path}`)" if path else ""))
    return "\n".join(lines)


def internal_implement_prompt(folder: Path, factory: Factory, node: Node, block: str,
                              previous: str | None = None) -> str:
    """Implementer prompt in `internal` mode: the process comes from the stack profile, not from a
    `*-feature-development` skill. The knowledge skills are loaded on demand."""
    p: StackProfile = profile(node.stack)
    enabler = node.kind == "enabler"
    command = factory.policy.test_command(node.stack, node.project)
    scope = ("Stay within the enabler's scope; do not implement user stories."
             if enabler else
             "Implement all tasks of this story and nothing from other stories.")
    retry = (f"\n## Previous attempt\nA previous attempt ended with: {previous}\n"
             "The working directory may hold partial work from it: inspect it before changing anything.\n"
             if previous else "")
    refs = "\n".join(references(folder)) or "- (none found besides the unit block above)"
    skills = (f"\nKnowledge skills (load only the ones this unit needs: with your Skill tool, or by "
              f"reading the file):\n"
              f"{_skills(p.skills)}\n" if p.skills else "")
    test_skills = (f"\nTesting skills (load before writing tests):\n{_skills(p.test_skills)}\n"
                   if p.test_skills else "")
    security = f"\n{SECURITY_CHECKLIST}\n" if p.security else ""
    suite = (f"\nThe test gate must use `{command}`: the orchestrator runs this same command after "
             "your handoff and sends the unit back to you if it fails." if command else "")
    review = ("An independent agent reviews your work after the handoff and its findings come "
              "back to you; do not review your own code and do not spawn a reviewer."
              if factory.policy.max_review_rounds > 0 else
              "No one reviews this unit after you: before the handoff, reread your diff for "
              "correctness, scope and security, and fix what you find.")
    return f"""You are {p.persona}. Implement this {'enabler' if enabler else 'user story'} of the {factory.feature} feature.

## {'Enabler' if enabler else 'Story'} to implement
{block}{project_note(node)}{unit_scenarios(folder, block)}
## Reference files (read before implementing; paths only)
{refs}
{retry}
## Context
This run is headless, started by the workflow factory orchestrator. Requirements, codebase
analysis and architecture are already approved in the files above: do not redo them and do
not ask questions. If you truly cannot proceed without a human decision, stop and return
status "needs_human" with the questions. Do not guess requirements.

## 1. Implement
A unit of this stack usually delivers: {p.structure}. Build what the unit's tasks ask for,
following the architectural decisions of the plan.

{_bullets(p.instructions)}
- Follow the existing code patterns described in the codebase analysis.
- Comments only where the business logic is not obvious.
- No new dependencies unless the plan approves them or the project already has them.
- {scope}
{security}{skills}
## 2. Test
{TEST_RULES[p.test_rules]}

{acceptance_tests('###')}

Run the tests you wrote. A failure that points to a bug in the implementation is fixed in the
implementation, not by weakening the test. Never weaken any check to make it pass: no skipped or deleted tests,
loosened assertions, added suppressions (`eslint-disable`, `# noqa`, `@SuppressWarnings`), lowered thresholds
or bypassed gates. A check that is wrong or cannot apply is a blocker: report it, do not work around it.
{test_skills}
## 3. Verify
Run each gate yourself on the current tree and record the real result. Use the project's own
scripts. A gate the project does not configure is "not_configured", not "passed". Never state
that something builds or passes unless the command ran. Fix what fails, at most 2 rounds.

{_bullets(f"{g.name}: {g.how}" for g in p.gates)}{suite}

## Delegation
Work in this session by default. For a unit that touches more than about 8 files, and if you
can delegate to subagents, you may give them the paths above and the rules of the matching
section: implementation to `{p.team.developer}`, tests to `{p.team.tester}`.
You stay responsible for the result and for the gates.

## Rules
- {review}
- Do not commit, push or open a pull request: the orchestrator versions the work.
- Write no report files: your handoff is the record.

## Handoff (your final answer)
- status "done": every task is implemented, every acceptance criterion is verified, and no
  gate failed. status "blocked": you could not finish; explain in notes and list
  criteria_unmet. status "needs_human": put the questions in questions.
- files: every source file you created, modified or deleted, as paths relative to the working
  directory. Only these are committed, so leave out generated files (caches, build output).
- criteria_verified / criteria_unmet: the acceptance criteria ids (`SC-3`, `E1-AC1`), one per entry. A
  `[manual]` scenario, or an `[e2e]` one left without a test, counts as verified only when the code
  that delivers it is in place; say so in notes.
- scenario_tests: one entry per acceptance criterion that has a test, as
  `SC-3: <test file>::<test name>` (several tests: one entry each). The reviewer starts from it.
- gates: one entry per gate above, with the command you ran and passed | failed |
  not_configured.
- notes: key decisions, deviations from the plan and why, what you deliberately did not test.
"""


def answer_prompt(answers: str) -> str:
    return f"""The user answered your questions:

{answers}

Continue the unit from where you stopped, under the same rules, and finish with the handoff."""


_DEFAULT_REVIEW_SKILL = "programming-skills:code-review-expert"


def review_criteria(skill: str) -> str:
    """What the verifier applies in its code review step: the absolute path of the skill's
    criteria-only file (`references/criteria.md`) when it exists, which spares loading the whole
    review skill; otherwise the skill name."""
    root = stacks.plugins_root()
    plugin, _, name = skill.partition(":")
    path = root / plugin / "skills" / name / "references" / "criteria.md" if root and name else None
    if path and path.exists():
        return f"`{path}` (criteria of `{skill}`)"
    return f"`{skill}`"


def review_prompt(folder: Path, factory: Factory, node: Node, block: str, handoff: Handoff) -> str:
    stack = STACKS.get(node.stack or "")
    skill = review_criteria(stack.review_skill if stack else _DEFAULT_REVIEW_SKILL)
    p = profile(node.stack)
    focus = (f"\nFor this stack, also check:\n{_bullets(p.review_focus)}\n" if p.review_focus else "")
    if p.security:
        focus += f"\n{SECURITY_CHECKLIST}\n"
    files = "\n".join(f"- {f}" for f in handoff.files) or "- (the implementer listed none; rely on git)"
    mapped = "\n".join(f"- {t}" for t in handoff.scenario_tests) or "- (none given: find the tests yourself)"
    refs = "\n".join(references(folder)) or "- (none)"
    return f"""Review the implementation of this {'enabler' if node.kind == 'enabler' else 'user story'} of the {factory.feature} feature.

## Unit under review
{block}{project_note(node)}{unit_scenarios(folder, block)}
## What to review
Only the uncommitted work in the current directory: run `git status`, `git diff HEAD` and read the
untracked files. Do not review code that was already committed. Files the implementer reported:
{files}

Tests the implementer mapped to each acceptance criterion:
{mapped}

## How
{_load("workflow:workflow-verify")} and follow its mode `unit`, with
`context: clean` (this session exists only to verify this unit). Code review skill: {skill}. You
are read-only: do not edit files, do not run the tests, do not fix anything. This run is headless:
do not ask questions.

Where the skill asks for inputs, they are above: the diff is `git diff HEAD` plus the untracked
files (list them with `git status --porcelain -uall` and open them with the Read tool; do not use
`cd`, `git -C`, `cat` or shell loops: only simple git commands and ls are allowed), the unit
block and its scenarios, and the implementer's map of tests.
{focus}
## Reference files
{refs}
- {_conventions_line()}

## Output (your final answer)
The skill's verdict and findings, in the answer schema (leave `id` empty: the tool numbers the findings);
summary: two or three sentences.
"""


def verification_groups(factory: Factory) -> dict[tuple[str, str], list[str]]:
    """What the feature verification reviews, by project: `(label, stack) -> files`.

    A monorepo is split by project folder (two Java services are two groups, each with the files
    of its units under its folder); a single project, or a unit with no project, by stack. A unit
    that marks several projects contributes to each: its files go to the project whose folder
    holds them, and the ones outside every folder to its main project.
    """
    stack_of = {p.path: p.stack for p in factory.projects}
    groups: dict[tuple[str, str], list[str]] = {}
    for n in factory.nodes:
        paths = n.all_projects()
        if not paths or paths == ["."]:
            if n.stack in STACKS:
                groups.setdefault((n.stack, n.stack), []).extend(n.handoff.files if n.handoff else [])
            continue
        owned = {path: [] for path in paths}
        for f in (n.handoff.files if n.handoff else []):
            inside = [p for p in paths if f == p or f.startswith(p.rstrip("/") + "/")]
            owned[max(inside, key=len) if inside else paths[0]].append(f)
        for path, files in owned.items():
            stack = n.stack if path == n.project else stack_of.get(path)
            if stack in STACKS:
                groups.setdefault((f"{path} ({stack})", stack), []).extend(files)
    return dict(sorted(groups.items()))


def workspace_scope_text(base: str | None, files: list[str], *, in_git: bool) -> str:
    """What the verifier reads instead of a commit range, when the factory committed nothing."""
    shown = "\n".join(f"  - {f}" for f in files[:200]) or "  - (none found)"
    more = f"\n  - ... and {len(files) - 200} more" if len(files) > 200 else ""
    if in_git and base:
        return (f"The factory commits nothing in this mode: the feature is the uncommitted work of the "
                f"checkout. See it with `git diff {base} -- <file>` for a file that exists on `{base}`; "
                f"new files are not in that diff, read them directly. Files changed:\n{shown}{more}")
    where = "the changes of the checkout" if in_git else "the files the units declared in their handoffs (there is no git)"
    return f"The factory commits nothing in this mode and there is no diff to read. The feature is {where}; read them directly:\n{shown}{more}"


def verify_prompt(folder: Path, factory: Factory, base: str, head: str, suite: str, scope: str = "") -> str:
    """Feature verification: the integrated work against the PRD and the spec (read-only)."""
    refs = "\n".join(_verifyreferences(folder)) or "- (none)"
    groups = verification_groups(factory)
    if len(groups) > 1:
        review = "\n" + "\n".join(
            f"- {label} → {review_criteria(STACKS[stack].review_skill)} → "
            + (", ".join(sorted(set(files))) or "its units' files")
            for (label, stack), files in groups.items())
    else:
        stack = next(iter(groups), ("", ""))[1]
        review = review_criteria(STACKS[stack].review_skill if stack else _DEFAULT_REVIEW_SKILL)
    mapped = "\n".join(f"- {n.id}: {t}" for n in factory.nodes if n.handoff
                       for t in n.handoff.scenario_tests) or "- (none given: find the tests yourself)"
    diff_input = scope or (f"Diff: `git diff {base}...{head}` (the commits of this feature only; the base is "
                           "the branch the units started from).")
    return f"""Verify the whole {factory.feature} feature against its PRD and spec, now that every unit is integrated.

## Inputs
- {diff_input}
  Each unit was already reviewed alone.
- Code review skill: {review}
- Test suite: the orchestrator ran it on this integration and {suite}.
- Tests each unit mapped to its scenarios (check them in the code):
{mapped}

## How
{_load("workflow:workflow-verify")} and follow its mode `feature`, with
`context: clean` (this session exists only to verify the feature). Above the skill's fan-out
threshold it splits the work into review lenses run as parallel subagents and merges their
findings; below it, it runs every check itself. You and the subagents are read-only: do not edit
files, do not run the tests, do not fix anything. This run is headless: do not ask questions. Only
simple git commands and ls are allowed in the shell (no `cd`, `git -C`, `cat` or loops); use Read,
Glob and Grep for the rest.

## Reference files
{refs}
- {_conventions_line()}

## Output (your final answer)
The skill's verdict, findings (each with its unit; leave `id` empty: the tool numbers them),
assessment, matrix and pending list, in the answer schema.
"""


def test_fix_prompt(run: TestRun) -> str:
    outcome = "timed out" if run.timed_out else f"exited with code {run.exit_code}"
    return f"""After your handoff the orchestrator ran the test suite in this directory and it failed.

- Command: `{run.command}`
- Result: {outcome} after {run.duration_s}s
- Full log: {run.log}

## Last lines of the output
```
{run.output_tail.strip()}
```

If you need more than these lines, search the full log with `grep` (or `tail` a range of it);
do not read the whole file: it can be large.

Make the suite pass with this exact command. Fix the code, not the tests, unless a test is wrong
for the unit's acceptance criteria. If the failure already existed before this unit and is
unrelated to it, do not touch unrelated code: return status "blocked" and explain in notes.
Finish with the handoff under the same rules as before (do not commit)."""


test_fix_prompt.__test__ = False  # not a pytest test


def missing_tests_prompt(missing: list[str]) -> str:
    return f"""After your handoff the orchestrator looked for the acceptance scenarios of this unit in
the files you changed and in your scenario_tests, and found no test naming these `[unit]` /
`[integration]` scenarios: {', '.join(missing)}.

Write the missing tests at the scenario's level, from its Given/When/Then (under "Scenarios of
this unit" in the first message), with the scenario id in the test name or in a comment on the
test. List the test files in files and in scenario_tests (`SC-3: <test file>::<test name>`). If a
test already exists under another name, add the id to it. Run the tests, and finish with the
handoff under the same rules as before (do not commit)."""


def verify_fix_prompt(factory: Factory, findings: list, feedback: str, report: str) -> str:
    """What the person asked at the verify gate: fix on the integration branch, in one round."""
    lines = []
    for f in findings:
        where = f"{f.file}:{f.line}" if f.file and f.line else f.file or "(no file given)"
        owner = f" (unit {f.unit})" if f.unit else ""
        tip = f"\n   Suggestion: {f.suggestion}" if f.suggestion else ""
        lines.append(f"{f.id}. [{f.severity}] {where}{owner}\n   {f.description}{tip}")
    listed = "\n".join(lines) if lines else "(none selected: follow only the person's comments below)"
    asked = feedback.strip() or "(no comments: fix the findings above)"
    return f"""The feature `{factory.feature}` was integrated and verified against its PRD and spec. The person
read the verification report ({report}) and asked for final adjustments before concluding it.
You work in the integration worktree, on the integrated code of every unit.

## Findings to fix
{listed}

## What the person asked
{asked}

Rules:
- Do only what is above. Do not widen the scope, refactor unrelated code or rewrite the documents.
- Fix the code; change a test only when it is wrong for the spec's scenarios. Add or adjust tests
  for what you change, naming the scenario id (SC-n) they prove.
- A comment of the person that quotes a line of the report refers to that line; read the report if you need the context.
- If something asked contradicts the PRD or the spec, or needs a decision that is not yours, do not
  guess: return status "blocked" or "needs_human" and explain in notes.
- Run the tests of what you touched. Finish with the handoff under the usual rules (do not commit)."""


def fix_prompt(review: Review) -> str:
    lines = []
    for i, f in enumerate(review.blocking, 1):
        label = f.id or str(i)
        where = f"{f.file}:{f.line}" if f.file and f.line else f.file or "(no file given)"
        tip = f"\n   Suggestion: {f.suggestion}" if f.suggestion else ""
        lines.append(f"{label}. [{f.severity}] {where}\n   {f.description}{tip}")
    return f"""An independent code review of your work requested changes.

## Findings to fix
{chr(10).join(lines)}

Fix each finding. If one does not apply, do not change the code for it and explain why in notes.
Stay within the unit's scope, rerun the tests, and finish with the handoff under the same rules
as before (do not commit)."""


# --- stages before the plan -----------------------------------------------

_HEADLESS = """This run is headless: there is no user to talk to. Never call AskUserQuestion and skip every
confirmation, interview and approval step of the skill. Decide what the documents and the code
answer; if a decision truly belongs to the user and cannot be derived, stop and report it instead
of guessing. Write only inside the feature folder: do not change source code."""

def prd_checklist() -> str:
    """The PRD maturity checklist, read from prd-template.md (its single source)."""
    return reference_section(_PRD_TEMPLATE, "PRD maturity checklist")


def _tag(name: str) -> str:
    return f"[factory stage: {name}]"


def stage_prompt(name: str, folder: Path, previous: str | None = None, chained: bool = False) -> str:
    if chained:  # the plan continues the session that wrote the spec
        return stage_prompt(name, folder, previous) + (
            "\n\nYou are continuing the session that wrote the spec: use what you already know, "
            "but the files in the folder are the source of truth; re-read one when unsure.\n")
    retry = (f"\n## Previous attempt\nA previous attempt of this stage ended with: {previous}\n"
             "Fix that.\n" if previous else "")
    if name == "readiness":
        return f"""{_tag(name)}
Assess whether the PRD of this feature is mature enough to write the technical spec and the
implementation plan without asking the user anything else.

Feature folder: {folder}
Read `prd.md` there. If it does not exist, create it first, using the template found with Glob
`**/workflow-intake/references/prd-template.md`, from `source.md` or from `spec.md` when it has
no test scenarios (`SC-n`): the product document of earlier versions, or a hand-written one.
Leave that file as it is; the spec stage replaces it. Copy what the
source says, keep acceptance criteria of the source verbatim as validation criteria `VC-n`, put
technical detail under "Technical Notes", give ids (`J-n`, `BR-n`, `VC-n`) and leave open sections
empty. Look at the code of the project when it helps.

## Checklist
{prd_checklist()}

Here, judge each item only as covered or missing, and ask nothing during the stage. An item that does not apply to this delivery, or that you
can verify in the code, counts as covered. An item is missing only when writing the spec or the
plan would force you to guess a product decision that belongs to the user. Technical items (API,
data, integrations, NFRs) are not PRD items: the next stage covers them.
{retry}
{_HEADLESS}

## Output (your final answer)
- ready: true only when nothing is missing.
- covered / missing: the checklist items.
- questions: one precise question per missing decision, answerable in a sentence or two.
- summary: two or three sentences.
- suggestions (optional, at most three): see the handoff of the other stages.
"""
    if name == "spec":
        return f"""{_tag(name)}
Write the technical spec of this feature. {_load("workflow:workflow-specify")} and follow it
for the feature folder below.
Feature folder: {folder}
The PRD (`prd.md`) was already assessed as mature.

How to apply the skill here:
- Step 0: the folder is given; do not triage or offer other workflows. Apply the legacy-folder
  rule when it applies.
- Step 1: do the codebase analysis yourself, inline, and save `codebase-analysis.md`.
- Step 2: no interview. Decide what the PRD, its "Technical Notes" and the code answer; a
  technical decision with several valid options and no basis to choose is a question for the user.
- Steps 3 to 6 as written. Size L/XL: write `architecture.md` yourself, following the template.
- Step 7: save `spec.md` (and `architecture.md`); skip the approval gates.
- Step 8: nothing to hand over.

The plan stage and the implementers rely on the spec's ids: every use case `UC-n`, every scenario
`SC-n` with Given / When / Then and exactly one test-level tag, every contract `API-n`, `DATA-n`,
`INT-n`, `NFR-n`, and every `J-n` linked from a use case and every `BR-n` and `VC-n` from a
scenario (`← VC-n`); a PRD item deliberately left out goes to "Not Covered" with its reason.
{retry}
{_HEADLESS}

## Handoff (your final answer)
- status "done": `spec.md` and `codebase-analysis.md` (and `architecture.md` for L/XL) are saved
  in the feature folder.
- status "needs_human": a decision belongs to the user; put the questions in questions.
- status "blocked": you could not finish; explain in notes.
- files: the files you wrote. notes: the main decisions you took.
- suggestions (optional, at most three): changes the person may want at the gate, each with an `id`, a
  `label` written as an instruction and kind `revise`, or kind `answer` when it states an assumption you
  made that they should confirm.
"""
    if name == "plan":
        return f"""{_tag(name)}
Write the implementation plan of this feature. {_load("workflow:workflow-plan")} and follow it
for the feature folder below.
Feature folder: {folder}
The spec (`spec.md`, and `architecture.md` for L/XL) is approved.

How to apply the skill here:
- Steps 0 to 4 as written, exploring inline; reuse `codebase-analysis.md`.
- Step 5: skip the approval gate.
- Step 6: save `plan.md`.
- Step 7: nothing to hand over.

The plan is read by a tool, so the format of the units is strict:
- each unit is a level-2 heading, exactly `## Enabler N: <title>` or `## Story N: <title>`;
- each unit has a line `**Depends on:** <Enabler N, Story M | none>` (no `Blocks` line);
- no dependency cycles, and every referenced unit exists;
- every unit has `### Tasks` and `### Acceptance Criteria`; each criterion is a checkbox line with
  the id of a spec scenario and nothing else (`- [ ] **SC-3**`: its title, tag and Given / When /
  Then stay in `spec.md`) or, for an enabler with no scenario, its own id `E<n>-AC<m>`, title and
  tag;
- every `SC-n` of `spec.md` is in one unit's acceptance criteria and every `API-n`, `DATA-n`,
  `INT-n` and `NFR-n` in one unit's `**Delivers:**` line; a "Breakdown" table (one row per unit:
  #, type, title, depends on, scenarios, delivers) summarizes them and is the plan's only
  summary table (no other breakdown, summary or per-item coverage table). An item deliberately left out goes to a "Not planned" list:
  `- <id> — not planned: <reason>`.
Keep units small enough to be implemented and reviewed one at a time.
{retry}
{_HEADLESS}

## Handoff (your final answer)
- status "done": `plan.md` is saved in the feature folder.
- status "needs_human": a decision belongs to the user; put the questions in questions.
- status "blocked": you could not finish; explain in notes.
- files: the files you wrote. notes: the main decisions you took.
- suggestions (optional, at most three): changes the person may want at the gate, each with an `id`, a
  `label` written as an instruction and kind `revise`, or kind `answer` when it states an assumption you
  made that they should confirm.
"""
    raise ValueError(f"unknown stage: {name}")


# What each stage's document is built from: read before editing it.
_CHAIN = {"readiness": ("source.md",),
          "spec": ("prd.md", "codebase-analysis.md"),
          "plan": ("spec.md", "architecture.md", "codebase-analysis.md")}


def stage_revise_prompt(name: str, folder: Path, feedback: str, rounds: list[str] | None = None,
                        resumed: bool = False) -> str:
    docs = {"readiness": "`prd.md`", "spec": "`spec.md` (and `architecture.md`, if there is one)",
            "plan": "`plan.md`"}[name]
    output = ("Finish with the same Readiness output as before." if name == "readiness"
              else "Finish with the same handoff as before (status done, files, notes).")
    sources = [f"`{f}`" for f in _CHAIN[name] if (folder / f).exists()]
    read = (f"Before editing, read {docs} as it is now (it may have been edited by hand)"
            + (f", and what it is built from: {', '.join(sources)}" if sources else "") + ".")
    if resumed:
        read += (" You are continuing the session that wrote it: trust the files over your "
                 "memory, and re-read a file when unsure.")
    earlier = ("\n## Earlier rounds (already applied; do not undo them)\n"
               + "\n".join(f"{i}. {r}" for i, r in enumerate(rounds, 1)) + "\n") if rounds else ""
    return f"""{_tag(name)}
The person reviewed the {name} stage's document and asked for changes.

Feature folder: {folder}
Document: {docs}
{read}
{earlier}
## Requested changes
{feedback}

Edit the document in place; do not start over. Change what was asked and what it forces you to
change, nothing else. Keep every existing id (`J-n`, `BR-n`, `VC-n`, `UC-n`, `SC-n`, `API-n`,
`DATA-n`, `INT-n`, `NFR-n`, the unit headings and numbers of the plan): never renumber. A new item
takes the next free id. Keep the `status: draft` line of the frontmatter. If the request is
ambiguous in a way that changes the result, do not guess: answer with needs_human and the question.
{_HEADLESS}

{output} In `suggestions` you may offer up to three next changes you noticed but did not make
(`id`, a `label` written as an instruction, kind `revise`).
"""


def stage_answer_prompt(name: str, answers: str) -> str:
    update = ("First record the answers in `prd.md`, in the sections they belong to. Then assess "
              "the PRD again." if name == "readiness" else
              "Continue the stage from where you stopped, under the same rules.")
    return f"""{_tag(name)}
The user answered your questions:

{answers}

{update} Finish with the same output format as before."""


def pr_body(factory: Factory) -> str:
    rows = ["| Unit | Title | Tests | Review |", "|------|-------|-------|--------|"]
    for n in factory.nodes:
        tests = f"passed ({n.tests[-1].command})" if n.tests and n.tests[-1].passed else "not run"
        review = f"approved after {len(n.reviews)} review(s)" if n.reviews else "not run"
        rows.append(f"| {n.id} | {n.title} | {tests} | {review} |")
    integ = factory.integration
    suite = ("; ".join(f"`{t.command}` passed" for t in integ.tests)
             or "no test command configured")
    notes = [f"- {n.id}: {n.handoff.notes}" for n in factory.nodes if n.handoff and n.handoff.notes]
    return "\n".join([
        f"Implements the plan in `.specs/features/{factory.feature}/plan.md`.",
        "",
        "## Units",
        *rows,
        "",
        "## Integration",
        f"All unit branches were merged into `{integ.branch}`. Suite on the result: {suite}.",
        "",
        *(["## Warnings", *(f"- {w}" for w in integ.warnings), ""] if integ.warnings else []),
        "## Implementation notes",
        *(notes or ["- (none)"]),
        "",
        "Generated by the workflow factory: each unit was implemented by a headless agent, "
        "tested by the orchestrator and reviewed by a separate read-only agent.",
    ])
