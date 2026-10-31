"""The generated catalog and the Role command lists must match `_api.json` (D19, D20)."""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[5]
RENDER = REPO / "tools" / "render_agent_commands.py"
API = (
    REPO
    / ".ai-aftifacts"
    / "planning-artifacts"
    / "architecture"
    / "architecture-celestia-factory-2026-10-29"
    / "designs"
    / "03-ingress-api"
    / "_api.json"
)


def test_should_match_the_api_when_the_catalog_and_the_role_skills_are_rendered_again():
    # Arrange
    if not API.exists() or not RENDER.exists():
        pytest.skip("the design package is not in this checkout")
    target = _render_script()

    # Act
    drift = target.main(["--check"])

    # Assert
    assert drift == 0


def _render_script():
    """`tools/render_agent_commands.py` loaded by path: the repo tool is not an installed package."""
    spec = importlib.util.spec_from_file_location("render_agent_commands", RENDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
