"""Stack detection in a monorepo: projects by folder, the plan's Project field, per-project tests."""

import json
from pathlib import Path

from workflow_factory import plan, prompts, stacks, tester
from workflow_factory.models import Factory, Policy
from workflow_factory.stacks import Project


def _touch(root: Path, *names: str, text: str = "") -> None:
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def _monorepo(root: Path) -> Path:
    _touch(root, "package.json", text=json.dumps({"workspaces": ["apps/*"], "scripts": {"test": "turbo test"}}))
    _touch(root, "turbo.json", text="{}")
    _touch(root, "apps/api/pom.xml", "apps/api/mvnw")
    _touch(root, "apps/api/service/pom.xml")  # a Maven module: part of apps/api
    _touch(root, "apps/web/package.json", "apps/web/next.config.js",
           text=json.dumps({"scripts": {"test": "vitest run"}}))
    _touch(root, "apps/web/node_modules/dep/package.json")  # never a project
    _touch(root, "services/billing/pyproject.toml", "services/billing/uv.lock")
    return root


def test_detects_the_projects_of_a_monorepo(tmp_path):
    projects = stacks.detect_projects(_monorepo(tmp_path))
    assert projects == [Project("java", "apps/api"), Project("nextjs", "apps/web"),
                        Project("python", "services/billing")]
    assert stacks.detect(tmp_path) == ["java", "nextjs", "python"]


def test_a_single_project_at_the_root_is_unchanged(tmp_path):
    _touch(tmp_path, "pom.xml", "package.json", "src/App.tsx")
    assert stacks.detect_projects(tmp_path) == [Project("java"), Project("react")]
    assert Project("java").key == "java" and Project("java", "apps/api").key == "apps/api"


def test_a_plain_root_project_does_not_hide_nested_stacks(tmp_path):
    _touch(tmp_path, "package.json")  # tooling only, no workspaces
    _touch(tmp_path, "backend/pom.xml")
    assert stacks.detect_projects(tmp_path) == [Project("node"), Project("java", "backend")]


def test_resolve_uses_explicit_fields_then_mentioned_paths_then_layer(tmp_path):
    projects = stacks.detect_projects(_monorepo(tmp_path))
    api, web = projects[0], projects[1]
    assert stacks.resolve(projects, "x", project="apps/web") == (web, None)
    assert stacks.resolve(projects, "x", project="apps/web/src") == (web, None)  # a folder inside it
    assert stacks.resolve(projects, "x", stack="java") == (api, None)
    assert stacks.resolve(projects, "1. edit `apps/web/src/a.tsx` and apps/web/b.ts") == (web, None)
    assert stacks.resolve(projects, "1. [ ] **[Frontend]** screen") == (web, None)
    assert stacks.resolve(projects, "1. [ ] **[Backend]** endpoint")[0] == api
    p, warning = stacks.resolve(projects, "x", project="libs/none")
    assert p is None and "not a project" in warning


def test_resolve_warns_when_two_projects_fit(tmp_path):
    _touch(tmp_path, "svc/a/pom.xml", "svc/b/pom.xml")
    projects = stacks.detect_projects(tmp_path)
    p, warning = stacks.resolve(projects, "no path here")
    assert p == Project("java", "svc/a") and "svc/a, svc/b" in warning
    assert stacks.resolve(projects, "x", project="svc/b") == (Project("java", "svc/b"), None)


def test_test_command_runs_from_the_project_folder(tmp_path):
    root = _monorepo(tmp_path)
    assert tester.detect_command(root, "java", "apps/api") == "cd apps/api && ./mvnw test"
    assert tester.detect_command(root, "nextjs", "apps/web") == "cd apps/web && npm test"
    assert tester.detect_command(root, "python", "services/billing") == "cd services/billing && uv run pytest"
    assert tester.detect_command(root, "node") == "npm test"  # the root keeps its plain command


def test_policy_prefers_the_project_command():
    policy = Policy(test_commands={"apps/api": "cd apps/api && mvn test", "java": "mvn test", "*": "make"})
    assert policy.test_command("java", "apps/api") == "cd apps/api && mvn test"
    assert policy.test_command("java", ".") == "mvn test"
    assert policy.test_command("python", "tools/x") == "make"


PLAN = """# Plan

## Enabler 1: Schema
**Project:** apps/api
**Depends on:** none

### Tasks
1. [ ] **[Database]** add table

## Story 1: Screen
**Stack:** nextjs
**Depends on:** Enabler 1

### Tasks
1. [ ] **[Frontend]** screen

## Story 2: Report
**Depends on:** Enabler 1

### Tasks
1. [ ] **[Backend]** edit `services/billing/app/report.py`
"""


def test_import_plan_marks_each_unit_with_its_project(tmp_path):
    repo = _monorepo(tmp_path / "repo")
    folder = tmp_path / "feat"
    folder.mkdir()
    (folder / "plan.md").write_text(PLAN)
    f = plan.import_plan(folder, repo)
    got = {n.id: (n.stack, n.project) for n in f.nodes}
    assert got == {"E1": ("java", "apps/api"), "S1": ("nextjs", "apps/web"),
                   "S2": ("python", "services/billing")}


def test_unit_prompt_tells_the_project_folder(tmp_path):
    repo = _monorepo(tmp_path / "repo")
    folder = tmp_path / "feat"
    folder.mkdir()
    (folder / "plan.md").write_text(PLAN)
    f = plan.import_plan(folder, repo)
    f.policy.test_commands = {"apps/api": "cd apps/api && ./mvnw test"}
    node = f.nodes[0]
    text = prompts.implement_prompt(folder, f, node, plan.unit_blocks(PLAN)["E1"])
    assert "`apps/api/`" in text and "cd apps/api && ./mvnw test" in text
    assert prompts.project_note(node.model_copy(update={"project": "."})) == ""


def test_new_stacks_are_detected_with_their_test_commands(tmp_path):
    _touch(tmp_path, "web/angular.json", "web/package.json", text="{}")
    _touch(tmp_path, "svc-ruby/Gemfile", "svc-ruby/spec/a_spec.rb")
    _touch(tmp_path, "svc-php/composer.json", text=json.dumps({"scripts": {"test": "phpunit"}}))
    _touch(tmp_path, "svc-go/go.mod")
    _touch(tmp_path, "svc-rust/Cargo.toml", text='[package]\nname = "x"\n')
    _touch(tmp_path, "svc-net/App.csproj")
    _touch(tmp_path, "crates/Cargo.toml", text='[workspace]\nmembers = ["a"]\n')  # members only: no project
    got = {p.path: p.stack for p in stacks.detect_projects(tmp_path)}
    assert got == {"svc-go": "go", "svc-net": "dotnet", "svc-php": "php", "svc-ruby": "ruby",
                   "svc-rust": "rust", "web": "angular"}
    cmd = lambda path: tester.detect_command(tmp_path, got[path], path)  # noqa: E731
    assert cmd("svc-go") == "cd svc-go && go test ./..."
    assert cmd("svc-rust") == "cd svc-rust && cargo test"
    assert cmd("svc-net") == "cd svc-net && dotnet test"
    assert cmd("svc-ruby") == "cd svc-ruby && bundle exec rspec"
    assert cmd("svc-php") == "cd svc-php && composer test"
    assert stacks.STACKS["go"].plugin == "programming-skills" and stacks.plugin_dirs("go") is not None


def test_stacks_without_a_skill_of_their_own_use_the_generic_feature_development(tmp_path):
    from workflow_factory.models import Node
    root = stacks.plugins_root()
    for key in ("angular", "ruby", "php", "go", "rust", "dotnet"):
        assert stacks.STACKS[key].skill == stacks.GENERIC_SKILL
    for key, st in stacks.STACKS.items():  # every skill a stack names exists in the plugins
        plugin, name = st.skill.split(":")
        assert (root / plugin / "skills" / name / "SKILL.md").is_file(), key
    f = Factory(feature="f", nodes=[Node(id="S1", kind="story", title="t", stack="go", project="svc-go")])
    text = prompts.implement_prompt(tmp_path, f, f.nodes[0], "## Story 1: t\n")
    assert "programming-skills:feature-development" in text and "No stack-specific skill" not in text
    assert "Go" in text
    # no stack at all: still the plain fallback
    bare = Factory(feature="f", nodes=[Node(id="S1", kind="story", title="t")])
    assert "No stack-specific skill was detected" in prompts.implement_prompt(tmp_path, bare, bare.nodes[0], "## Story 1: t\n")


MULTI_PLAN = """# Plan

## Story 1: Export screen
**Project:** apps/web, apps/api
**Depends on:** none

### Tasks
1. [ ] **[Frontend]** screen
2. [ ] **[Backend]** endpoint
"""


def test_a_unit_can_mark_several_projects_and_each_is_verified_on_its_own(tmp_path):
    from workflow_factory import engine
    from workflow_factory.models import ProjectRef
    repo = _monorepo(tmp_path / "repo")
    folder = tmp_path / "feat"
    folder.mkdir()
    (folder / "plan.md").write_text(MULTI_PLAN)
    f = plan.import_plan(folder, repo)
    node = f.nodes[0]
    assert (node.stack, node.project, node.projects) == ("nextjs", "apps/web", ["apps/web", "apps/api"])
    f.projects = [ProjectRef(path=p.path, stack=p.stack) for p in stacks.detect_projects(repo)]
    f.policy.test_commands = {"apps/web": "cd apps/web && npm test", "apps/api": "cd apps/api && ./mvnw test"}
    f.policy.validations = {"apps/web": ["cd apps/web && npm run lint"], "apps/api": []}
    assert engine.unit_checks(f, node) == ["cd apps/web && npm test", "cd apps/web && npm run lint",
                                           "cd apps/api && ./mvnw test"]
    assert engine.unit_stacks(f, node) == ["nextjs", "java"]
    text = prompts.implement_prompt(folder, f, node, plan.unit_blocks(MULTI_PLAN)["S1"])
    assert "`apps/web/`" in text and "also `apps/api/`" in text and "verifies every one" in text


def test_a_single_project_unit_keeps_its_single_check(tmp_path):
    from workflow_factory import engine
    from workflow_factory.models import Node
    f = Factory(feature="f", policy=Policy(test_commands={"*": "make test"}), nodes=[Node(id="S1", kind="story", title="t")])
    assert engine.unit_checks(f, f.nodes[0]) == ["make test"]


def test_the_feature_verification_is_split_by_project_not_by_stack(tmp_path):
    from workflow_factory.models import Handoff, Node, ProjectRef
    mk = lambda i, stack, project, files, **kw: Node(  # noqa: E731
        id=i, kind="story", title=i, stack=stack, project=project, handoff=Handoff(status="done", files=files), **kw)
    f = Factory(feature="f", projects=[ProjectRef(path="svc/a", stack="java"), ProjectRef(path="svc/b", stack="java"),
                                       ProjectRef(path="web", stack="react")],
                nodes=[mk("S1", "java", "svc/a", ["svc/a/A.java"]),
                       mk("S2", "java", "svc/b", ["svc/b/B.java"]),
                       mk("S3", "react", "web", ["web/x.tsx", "shared/y.ts"], projects=["web", "svc/a"])])
    groups = prompts.verification_groups(f)
    assert groups == {("svc/a (java)", "java"): ["svc/a/A.java"], ("svc/b (java)", "java"): ["svc/b/B.java"],
                      ("web (react)", "react"): ["web/x.tsx", "shared/y.ts"]}  # two Java services stay two groups
    assert not groups[("svc/a (java)", "java")].count("web/x.tsx")
    text = prompts.verify_prompt(tmp_path, f, "base", "head", "it passed")
    assert "- svc/a (java) →" in text and "- svc/b (java) →" in text and "- web (react) →" in text
    # a single project, or no project, keeps the by-stack form
    single = Factory(feature="f", nodes=[mk("S1", "java", ".", ["A.java"]), mk("S2", "react", None, ["x.tsx"])])
    assert list(prompts.verification_groups(single)) == [("java", "java"), ("react", "react")]


CITING_PLAN = """# Plan

## Story 1: Export screen
**Project:** apps/web
**Depends on:** none

### Tasks
1. [ ] **[Frontend]** edit `apps/web/src/Screen.tsx`
2. [ ] **[Backend]** add the field to `apps/api/src/main/Dto.java`

## Story 2: Report
**Project:** apps/api
**Depends on:** Story 1 (the screen in apps/web/ calls this)

### Tasks
1. [ ] **[Backend]** edit `apps/api/src/R.java`

## Story 3: Both declared
**Project:** apps/web, apps/api

### Tasks
1. [ ] **[Frontend]** `apps/web/a.ts` and **[Backend]** `apps/api/b.java`
"""


def test_a_unit_that_names_a_project_it_does_not_declare_gets_a_warning(tmp_path):
    repo = _monorepo(tmp_path / "repo")
    folder = tmp_path / "feat"
    folder.mkdir()
    (folder / "plan.md").write_text(CITING_PLAN)
    f = plan.import_plan(folder, repo)
    warnings = {n.id: n.warnings for n in f.nodes}
    assert len(warnings["S1"]) == 1 and "`apps/api/`" in warnings["S1"][0] and "split the story" in warnings["S1"][0]
    assert warnings["S2"] == []  # the mention is in its Depends on line, not in its tasks
    assert warnings["S3"] == []  # both declared
    # a single project has nothing to compare against
    single = tmp_path / "single"
    single.mkdir()
    (single / "pom.xml").write_text("")
    (folder / "plan.md").write_text("## Story 1: x\n**Depends on:** none\n\n1. [ ] **[Backend]** edit `apps/api/src/A.java`\n")
    assert [n.warnings for n in plan.import_plan(folder, single).nodes] == [[]]
