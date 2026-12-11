import pytest


@pytest.fixture(autouse=True)
def _isolated_registry(tmp_path_factory, monkeypatch):
    """No test writes to the user's global registry (~/.local/state/wfactory)."""
    monkeypatch.setenv("WFACTORY_STATE_DIR", str(tmp_path_factory.mktemp("wfactory-state")))


@pytest.fixture(autouse=True)
def _hermetic_skill_catalog(tmp_path_factory, monkeypatch):
    """No test reads the skills, plugins or MCP servers of whoever runs the suite."""
    empty = tmp_path_factory.mktemp("no-user-skills")
    monkeypatch.setenv("WFACTORY_USER_SKILLS_DIR", str(empty))
    monkeypatch.setenv("WFACTORY_INSTALLED_PLUGINS", str(empty / "none.json"))
    monkeypatch.setenv("WFACTORY_CLAUDE_JSON", str(empty / "none.json"))
