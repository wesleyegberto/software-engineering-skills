"""Resolution of plugins, skills and MCP servers by stack and task."""

import json
from pathlib import Path

import pytest

from workflow_factory import resolution, stacks
from workflow_factory.agents.claude import build_options
from workflow_factory.cli import main
from workflow_factory.models import Policy


def _skill(root: Path, name: str, description: str) -> None:
    (root / name).mkdir(parents=True)
    (root / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {description}\n---\nbody\n")


@pytest.fixture(autouse=True)
def _fresh_catalog():
    resolution.clear_cache()
    yield
    resolution.clear_cache()


@pytest.fixture
def env(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "pom.xml").parent.mkdir()
    (repo / "pom.xml").write_text("")
    home = tmp_path / "home-skills"
    _skill(home, "acme-kafka", "Kafka topics and consumers of the Acme platform")
    _skill(home, "acme-adr", "Architecture decision records of Acme")
    _skill(home, "acme-misc", "Something with no stack word")
    _skill(home, "java-tools", "same name as a skill of the java plugin")
    monkeypatch.setenv("WFACTORY_USER_SKILLS_DIR", str(home))
    monkeypatch.setenv("WFACTORY_CLAUDE_JSON", str(tmp_path / "none.json"))
    monkeypatch.setenv("WFACTORY_INSTALLED_PLUGINS", str(tmp_path / "none-plugins.json"))
    return repo


def test_defaults_follow_the_stack_profile(env):
    cfg = resolution.default_config()
    assert "java:java-feature-development" in cfg["stacks"]["java"]["implement"]
    assert "java:java-code-review" in cfg["stacks"]["java"]["review"]
    assert "programming-skills:tests-expert" in cfg["common"]["test"]
    assert cfg["stacks"]["python"]["implement"][0] == "python:python-feature-development"


def test_without_a_config_file_user_skills_are_discovered_each_run(env):
    cfg = resolution.load_config(env)
    assert cfg["dynamic"] and "acme-kafka" in cfg["stacks"]["java"]["implement"]
    assert "acme-misc" not in str(cfg)  # no stack word: not added on its own
    assert "java-tools" not in cfg["stacks"]["java"]["review"]  # same name as a plugin skill: not duplicated
    _skill(Path(resolution.user_skills_dir()), "acme-jpa", "JPA conventions of Acme")  # a new skill shows up
    resolution.clear_cache()  # (a run sees it within seconds)
    assert "acme-jpa" in resolution.load_config(env)["stacks"]["java"]["implement"]


def test_a_config_file_freezes_the_mapping_and_can_turn_it_off(env):
    path = resolution.config_file(env)
    path.parent.mkdir()
    path.write_text('[stacks.java]\nimplement = ["java:java-tools"]\n')
    cfg = resolution.load_config(env)
    assert not cfg.get("dynamic")
    assert cfg["stacks"]["java"]["implement"] == ["java:java-tools"]
    assert cfg["stacks"]["python"]["implement"]  # untouched entries keep their default
    path.write_text("enabled = false\n")
    assert resolution.resolve(env, "implementer", "java") is None


def test_resolve_picks_plugins_skills_and_links_user_skills(env):
    res = resolution.resolve(env, "implementer", "java")
    names = {p.name for p in res.plugin_dirs}
    assert {"java", "programming-skills", "workflow", "user-skills"} <= names
    assert "frontend" not in names and "python" not in names
    assert "user-skills:acme-kafka" in res.skills
    link = next(p for p in res.plugin_dirs if p.name == "user-skills") / "skills" / "acme-kafka"
    assert link.is_symlink() and (link / "SKILL.md").is_file()
    assert (env / ".wfactory" / ".generated" / ".gitignore").read_text() == "*\n"


def test_kinds_follow_the_role_and_the_unit_tags(env):
    reviewer = resolution.resolve(env, "reviewer", "java").skills
    assert "java:java-code-review" in reviewer and "java:java-feature-development" not in reviewer
    plain = resolution.resolve(env, "implementer", "java", block="1. [ ] **[Backend]** x").skills
    docs = resolution.resolve(env, "implementer", "java", block="1. [ ] **[Docs]** readme").skills
    assert "docs:code-documenter" not in plain and "docs:code-documenter" in docs


def test_mcp_servers_come_from_the_users_config(env, tmp_path, monkeypatch):
    claude = tmp_path / "claude.json"
    claude.write_text(json.dumps({"mcpServers": {"jira": {"command": "jira-mcp"}}}))
    monkeypatch.setenv("WFACTORY_CLAUDE_JSON", str(claude))
    path = resolution.config_file(env)
    path.parent.mkdir()
    path.write_text('[stacks.java]\nmcp = ["jira", "ghost"]\n')
    res = resolution.resolve(env, "implementer", "java")
    assert res.mcp == {"jira": {"command": "jira-mcp"}}
    assert any("ghost" in n for n in res.notes)


def test_suggest_flags_company_skills_and_uses_extra_keywords(env):
    found, unplaced = resolution.suggest(env, resolution.default_config())
    by = {s.name: s for s in found}
    assert by["acme-kafka"].company and by["acme-kafka"].stacks == ("java",)
    assert by["acme-adr"].kind == "architecture"
    assert "acme-misc" in unplaced
    cfg = resolution.default_config()
    cfg["keywords"] = {"java": ["something"]}
    assert "acme-misc" in {s.name for s in resolution.suggest(env, cfg)[0]}


def test_the_written_config_round_trips(env):
    cfg = resolution.default_config()
    resolution.write_config(env, cfg)
    again = resolution.load_config(env)
    assert again["stacks"]["java"]["implement"] == cfg["stacks"]["java"]["implement"]


def test_adapter_uses_the_resolved_plugins_and_restrict_option(env):
    res = resolution.resolve(env, "implementer", "java")
    opts = build_options(role="implementer", cwd=env, policy=Policy(), stack="java", resolved=res)
    assert {Path(p["path"]).name for p in opts.plugins} == {p.name for p in res.plugin_dirs}
    assert not opts.skills and opts.mcp_servers == {}
    res.restrict = True
    assert build_options(role="implementer", cwd=env, policy=Policy(), stack="java", resolved=res).skills == res.skills
    off = build_options(role="implementer", cwd=env, policy=Policy(), stack="java", resolved=None)
    assert {Path(p["path"]).name for p in off.plugins} == {"programming-skills", "workflow", "java"}


def test_cli_init_show_and_suggest(env, capsys):
    assert main(["resolve", "init", "--repo", str(env)]) == 0
    assert resolution.config_file(env).is_file()
    assert main(["resolve", "show", "java", "--repo", str(env)]) == 0
    assert "java:java-feature-development" in capsys.readouterr().out
    assert main(["resolve", "suggest", "--apply", "--repo", str(env)]) == 0
    assert "acme-kafka" in resolution.config_file(env).read_text()
    assert stacks.detect(env) == ["java"]


def _fake_run(items):
    async def run(prompt, request, **kw):
        from workflow_factory.agents import AgentResult
        run.seen = (prompt, request)
        return AgentResult(resolution.SkillMap(skills=items), 0.01, None, 1, [])
    return run


def test_classify_maps_skills_with_a_model_and_no_keywords(env):
    run = _fake_run([
        resolution.SkillClass(skill="acme-misc", stacks=["java", "react", "ghost"], kinds=["implement", "test", "nope"]),
        resolution.SkillClass(skill="acme-adr", stacks=[], kinds=["architecture"]),
        resolution.SkillClass(skill="not-sent", stacks=["java"], kinds=["review"]),
        resolution.SkillClass(skill="acme-kafka", stacks=["react"], kinds=["implement"]),
    ])
    found, cost = resolution.classify(env, run=run)
    prompt, request = run.seen
    assert request.access == "no_tools" and request.policy.model("analyst") == resolution.CLASSIFY_MODEL
    assert "acme-misc: Something with no stack word" in prompt and "java-tools" not in prompt
    got = {(s.name, s.kind): s.stacks for s in found}
    assert got == {("acme-adr", "architecture"): (), ("acme-misc", "implement"): ("java",),
                   ("acme-misc", "test"): ("java",)}  # unknown stack/kind/skill dropped; react absent from the repo
    assert cost == 0.01
    cfg = resolution.apply_suggestions(env, found, resolution.default_config())
    assert "acme-misc" in cfg["stacks"]["java"]["test"] and "acme-adr" in cfg["common"]["architecture"]


def test_the_no_tools_access_gives_the_agent_no_tools(env):
    from workflow_factory.agents import AgentRequest
    from workflow_factory.agents.claude import options_for
    opts = options_for(AgentRequest(role="analyst", cwd=env, access="no_tools"))
    assert opts.tools == [] and opts.allowed_tools == []


def test_skills_of_installed_plugins_are_found_mapped_and_loaded(env, tmp_path, monkeypatch):
    plug = tmp_path / "cache" / "acme-harness" / "1.0"
    _skill(plug / "skills", "rswag-api-docs", "Document the Java REST API with OpenAPI")
    _skill(plug / "skills", "ledger", "Spring ledger rules")
    own = tmp_path / "cache" / "java" / "1.0"  # same name as a plugin of this repository: ignored
    _skill(own / "skills", "ghost", "never seen")
    installed = tmp_path / "installed_plugins.json"
    installed.write_text(json.dumps({"plugins": {
        "acme-harness@acme": [{"scope": "user", "installPath": str(plug)}],
        "java@mkt": [{"scope": "user", "installPath": str(own)}]}}))
    monkeypatch.setenv("WFACTORY_INSTALLED_PLUGINS", str(installed))
    assert set(resolution.installed_plugin_skills()) == {"acme-harness:rswag-api-docs", "acme-harness:ledger"}
    found, _ = resolution.suggest(env, resolution.default_config())
    assert {"acme-harness:rswag-api-docs", "acme-harness:ledger"} <= {s.name for s in found}
    cfg = resolution.load_config(env)  # dynamic: matched to the java stack on its own
    assert "acme-harness:ledger" in cfg["stacks"]["java"]["implement"]
    res = resolution.resolve(env, "implementer", "java")
    assert plug in res.plugin_dirs and "acme-harness:ledger" in res.skills


def test_suggestions_print_as_a_table_with_one_row_per_skill(env, capsys):
    assert main(["resolve", "suggest", "--repo", str(env)]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0].split() == ["Skill", "Origin", "Stacks", "Tasks", "Why"]
    assert sum(1 for line in out.splitlines() if line.startswith("acme-adr")) == 1


def test_new_kinds_have_defaults_and_follow_their_roles(env):
    cfg = resolution.default_config()
    assert {"security", "planning", "devops", "data", "performance"} <= set(cfg["kinds"])
    assert "java:java-spring-boot-security" in cfg["stacks"]["java"]["security"]
    reviewer = resolution.resolve(env, "reviewer", "java").skills
    assert "devops:secrets-management" in reviewer and "devops:terraform-engineer" not in reviewer
    planner = resolution.resolve(env, "planner", "java").skills
    assert "programming-skills:planning-phase" in planner


def test_unit_tags_are_configurable_and_new_kinds_can_be_defined(env):
    block = "1. [ ] **[Infra]** pipeline\n2. [ ] **[Compliance]** audit log"
    assert resolution.extra_kinds(block, resolution.default_config()) == ("devops",)
    path = resolution.config_file(env)
    path.parent.mkdir()
    path.write_text('[kinds.compliance]\ndescription = "regulatory rules"\nroles = ["reviewer"]\n'
                    'tags = ["compliance"]\nwords = ["lgpd"]\n'
                    '[kinds.devops]\ntags = ["platform"]\n'
                    '[common]\ncompliance = ["programming-skills:clean-code"]\n')
    cfg = resolution.load_config(env)
    assert resolution.extra_kinds(block, cfg) == ("compliance",)  # [Infra] no longer matches devops
    assert resolution.extra_kinds("1. **[Platform]** x", cfg) == ("devops",)
    assert "programming-skills:clean-code" in resolution.resolve(env, "reviewer", "java", cfg=cfg).skills
    assert resolution.resolve(env, "implementer", "java", block="**[Compliance]** x", cfg=cfg).skills.count(
        "programming-skills:clean-code") == 1
    assert "compliance: regulatory rules" in resolution._classify_prompt([], ["java"], cfg)
    resolution.write_config(env, cfg)  # a custom kind survives the round trip
    assert resolution.load_config(env)["kinds"]["compliance"]["tags"] == ["compliance"]


def test_domain_kinds_load_only_for_tagged_units_and_catch_user_skills_without_a_stack(env, tmp_path):
    cfg = resolution.default_config()
    assert {"ai", "big-data", "mobile", "ux", "api", "messaging", "observability", "cloud", "e2e"} <= set(cfg["kinds"])
    assert all(not cfg["kinds"][k]["roles"] for k in ("ai", "big-data", "mobile", "ux", "e2e"))
    _skill(resolution.user_skills_dir(), "acme-rag", "RAG pipelines with a vector database and embeddings")
    _skill(resolution.user_skills_dir(), "acme-spark", "Tune Spark jobs on the data lake")
    dyn = resolution.load_config(env)
    assert "acme-rag" in dyn["common"]["ai"] and "acme-spark" in dyn["common"]["big-data"]
    plain = resolution.resolve(env, "implementer", "java", block="1. [ ] **[Backend]** x", cfg=dyn).skills
    tagged = resolution.resolve(env, "implementer", "java", block="1. [ ] **[AI]** index docs", cfg=dyn).skills
    assert "user-skills:acme-rag" not in plain and "user-skills:acme-rag" in tagged
    assert resolution.extra_kinds("**[Big-Data]** job and **[Mobile]** app", dyn) == ("big-data", "mobile")


def test_classify_also_maps_mcp_servers_without_leaking_secrets(env, tmp_path, monkeypatch):
    claude = tmp_path / "claude.json"
    claude.write_text(json.dumps({"mcpServers": {
        "pg": {"command": "/usr/bin/npx", "args": ["-y", "@mcp/postgres", "--token=SECRET", "postgres://u:p@h/db"],
               "env": {"KEY": "SECRET2"}},
        "jira": {"type": "http", "url": "https://acme.atlassian.net/mcp?token=SECRET3", "headers": {"A": "SECRET4"}},
        "ghost": {"command": "x"}}}))
    monkeypatch.setenv("WFACTORY_CLAUDE_JSON", str(claude))
    answer = resolution.SkillMap(mcp=[
        resolution.McpClass(server="pg", kinds=["data"]),
        resolution.McpClass(server="jira", kinds=["planning", "document"]),
        resolution.McpClass(server="nope", kinds=["data"]),
        resolution.McpClass(server="ghost", kinds=[])])

    async def run(prompt, request, **kw):
        from workflow_factory.agents import AgentResult
        run.prompt = prompt
        return AgentResult(answer, 0.0, None, 1, [])

    found, _ = resolution.classify(env, run=run)
    assert "pg: stdio server: npx @mcp/postgres" in run.prompt and "acme.atlassian.net" in run.prompt
    leaked = [x for x in ("SECRET", "postgres://", "token=") if x in run.prompt]
    assert not leaked, run.prompt[-900:]
    assert {(s.name, s.kind) for s in found} == {("pg", "data"), ("jira", "planning"), ("jira", "document")}
    cfg = resolution.apply_suggestions(env, found, resolution.default_config())
    assert cfg["kinds"]["data"]["mcp"] == ["pg"] and cfg["kinds"]["planning"]["mcp"] == ["jira"]
    # loaded only with the kind: a tagged unit gets `pg`, a plain one does not
    resolution.write_config(env, cfg)
    again = resolution.load_config(env)
    assert resolution.resolve(env, "implementer", "java", block="**[Data]** x", cfg=again).mcp.keys() == {"pg"}
    assert resolution.resolve(env, "implementer", "java", block="**[Backend]** x", cfg=again).mcp == {}
    assert resolution.resolve(env, "planner", "java", cfg=again).mcp.keys() == {"jira"}


def test_relational_and_non_relational_databases_have_their_own_tags(env):
    cfg = resolution.default_config()
    assert resolution.extra_kinds("**[SQL]** index **[MongoDB]** collection **[Data]** model", cfg) == ("data", "sql", "nosql")
    _skill(resolution.user_skills_dir(), "acme-pg", "PostgreSQL tuning: indexes and query plans")
    _skill(resolution.user_skills_dir(), "acme-mongo", "MongoDB schema design for documents")
    dyn = resolution.load_config(env)
    tables = [dyn["common"], *dyn["stacks"].values()]
    assert any("acme-pg" in t.get("sql", []) for t in tables)
    assert any("acme-mongo" in t.get("nosql", []) for t in tables)
    assert not any("acme-mongo" in t.get("sql", []) or "acme-pg" in t.get("nosql", []) for t in tables)


def test_in_a_monorepo_classify_scopes_skills_to_projects_and_builds_validation_groups(env):
    (env / "web").mkdir()
    (env / "web" / "package.json").write_text(json.dumps({"scripts": {"lint": "eslint .", "build": "vite build", "test": "vitest"}}))
    (env / "web" / "next.config.js").write_text("")
    answer = resolution.SkillMap(skills=[
        resolution.SkillClass(skill="acme-misc", stacks=["nextjs"], kinds=["implement"], projects=["web", "ghost"]),
        resolution.SkillClass(skill="acme-adr", stacks=[], kinds=["architecture"])])

    async def run(prompt, request, **kw):
        from workflow_factory.agents import AgentResult
        run.prompt = prompt
        return AgentResult(answer, 0.0, None, 1, [])

    found, _ = resolution.classify(env, run=run)
    assert "monorepo with these projects" in run.prompt and "- web: Next.js" in run.prompt and "- .: Java" in run.prompt
    scoped = next(s for s in found if s.name == "acme-misc")
    assert scoped.projects == ("web",)  # a folder that does not exist is dropped
    cfg = resolution.apply_suggestions(env, found, resolution.default_config())
    cfg = resolution.add_project_groups(env, cfg)
    assert cfg["projects"]["web"]["implement"] == ["acme-misc"]  # only for that project, not under stacks.nextjs
    assert "acme-misc" not in cfg["stacks"]["nextjs"]["implement"]
    assert cfg["projects"]["web"]["validate"] == ["cd web && npm run lint", "cd web && npm run build"]
    assert cfg["projects"]["web"]["test_command"] == "cd web && npm test"
    assert cfg["projects"]["."]["validate"] == ["mvn -B -DskipTests verify"]
    resolution.write_config(env, cfg)
    again = resolution.load_config(env)
    assert again["projects"]["web"]["validate"] == cfg["projects"]["web"]["validate"]
    # only the units of that project load it
    assert "user-skills:acme-misc" in resolution.resolve(env, "implementer", "nextjs", cfg=again, project="web").skills
    assert "user-skills:acme-misc" not in resolution.resolve(env, "implementer", "nextjs", cfg=again, project=".").skills
    assert resolution.effective(env, "nextjs", again, project="web")["implement"][-1] == "acme-misc"


def test_a_single_project_gets_no_project_groups(env):
    assert resolution.add_project_groups(env, resolution.default_config())["projects"] == {}


def test_units_in_parallel_threads_share_the_generated_plugin_safely(env):
    import threading
    errors: list[Exception] = []

    def unit():
        try:
            for _ in range(20):
                resolution.resolve(env, "implementer", "java")
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=unit) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors
    links = env / ".wfactory" / ".generated" / "user-skills" / "skills"
    assert (links / "acme-kafka" / "SKILL.md").is_file()


def test_the_factory_folder_is_configurable(env, monkeypatch):
    assert resolution.config_file(env) == env / ".wfactory" / "resolution.toml"
    assert resolution.config_file(env, "tools/wf") == env / "tools" / "wf" / "resolution.toml"
    monkeypatch.setenv("WFACTORY_DIR", ".factory")
    assert resolution.config_file(env) == env / ".factory" / "resolution.toml"
    assert resolution.config_file(env, ".other") == env / ".other" / "resolution.toml"  # the argument wins
    assert resolution.config_file(env, "/abs/wf") == Path("/abs/wf/resolution.toml")
    with pytest.raises(ValueError, match="no '..'"):
        resolution.dir_name("../outside")
    # the links of the user's skills and the config both follow it
    res = resolution.resolve(env, "implementer", "java", wdir="tools/wf")  # no file yet: skills are discovered
    assert (env / "tools" / "wf" / ".generated" / "user-skills" / "skills" / "acme-kafka").is_symlink()
    assert any(p.name == "user-skills" and "tools/wf" in str(p) for p in res.plugin_dirs)
    assert not (env / ".wfactory").exists()
    resolution.write_config(env, resolution.default_config(), "tools/wf")
    assert (env / "tools" / "wf" / "resolution.toml").is_file()
    assert resolution.load_config(env, "tools/wf").get("dynamic") is None  # the file now fixes the mapping


def test_cli_resolve_honors_wfactory_dir(env, capsys):
    assert main(["resolve", "init", "--repo", str(env), "--wfactory-dir", "cfg"]) == 0
    assert (env / "cfg" / "resolution.toml").is_file() and not (env / ".wfactory").exists()
    assert main(["resolve", "show", "--repo", str(env), "--wfactory-dir", "cfg"]) == 0
    assert "cfg/resolution.toml (edited by you)" in capsys.readouterr().out
