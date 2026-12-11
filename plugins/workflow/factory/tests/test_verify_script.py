"""scripts/shared/verify.sh in a monorepo: projects found below the root, `--project`, labels."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "shared" / "verify.sh"
pytestmark = pytest.mark.skipif(shutil.which("npm") is None or not SCRIPT.is_file(), reason="needs npm and the repository's scripts/")


def _pkg(folder: Path, **scripts: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "package.json").write_text(json.dumps({"scripts": scripts}))


def _verify(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(SCRIPT), "--root", str(root), "--skip", "security,secrets", *args],
                          capture_output=True, text=True, timeout=120)


@pytest.fixture
def monorepo(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"workspaces": ["apps/*"]}))
    (tmp_path / "turbo.json").write_text("{}")
    _pkg(tmp_path / "apps" / "web", lint="true", test="true")
    (tmp_path / "apps" / "web" / "next.config.js").write_text("")
    _pkg(tmp_path / "apps" / "api", test="exit 1")
    (tmp_path / "apps" / "api" / "nest-cli.json").write_text("{}")
    _pkg(tmp_path / "node_modules" / "dep", test="true")  # never a project
    (tmp_path / "services" / "billing").mkdir(parents=True)
    (tmp_path / "services" / "billing" / "go.mod").write_text("module x\n")
    return tmp_path


def test_a_workspace_root_verifies_every_project_below_it(monorepo):
    out = _verify(monorepo)
    assert out.returncode == 1  # apps/api's tests fail
    stacks_line = next(line for line in out.stdout.splitlines() if "stacks:" in line)
    for label in ("node (apps/api)", "nextjs (apps/web)", "go (services/billing)"):
        assert label in stacks_line
    assert "node_modules" not in out.stdout
    assert "| nextjs (apps/web) | lint | `npm run lint` | PASS" in out.stdout
    assert "| node (apps/api) | test | `npm run test` | FAIL" in out.stdout
    assert "### [node (apps/api)] test" in out.stdout  # the failing log names its project


def test_project_flag_verifies_only_the_units_projects(monorepo):
    out = _verify(monorepo, "--project", "apps/web")
    assert out.returncode == 0 and "apps/api" not in out.stdout and "go (" not in out.stdout
    both = _verify(monorepo, "--project", "apps/web", "--project", "apps/api:node")
    assert both.returncode == 1 and "nextjs (apps/web)" in both.stdout and "node (apps/api)" in both.stdout


def test_project_flag_errors_are_usage_errors(monorepo):
    assert _verify(monorepo, "--project", "nope").returncode == 2
    assert "use services:STACK" in _verify(monorepo, "--project", "services").stderr


def test_a_single_project_root_is_verified_as_before(tmp_path):
    _pkg(tmp_path, lint="true", test="true")
    out = _verify(tmp_path)
    assert out.returncode == 0 and "| node | test |" in out.stdout and "(" not in next(
        line for line in out.stdout.splitlines() if "stacks:" in line).split("stacks:")[1]
