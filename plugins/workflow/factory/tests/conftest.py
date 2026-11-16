import pytest


@pytest.fixture(autouse=True)
def _isolated_registry(tmp_path_factory, monkeypatch):
    """No test writes to the user's global registry (~/.local/state/wfactory)."""
    monkeypatch.setenv("WFACTORY_STATE_DIR", str(tmp_path_factory.mktemp("wfactory-state")))
