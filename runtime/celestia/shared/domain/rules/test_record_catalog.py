"""The generated record catalog must match the design package (D3, AD-5)."""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[5]
RENDER = REPO / "tools" / "render_record_catalog.py"
RECORDS = (
    REPO
    / ".ai-aftifacts"
    / "planning-artifacts"
    / "architecture"
    / "architecture-celestia-factory-2026-10-29"
    / "designs"
    / "02-factory-records"
    / "_catalog.json"
)


def test_should_match_the_design_when_the_record_catalog_is_rendered_again():
    # Arrange
    if not RECORDS.exists() or not RENDER.exists():
        pytest.skip("the design package is not in this checkout")
    target = _render_script()

    # Act
    drift = target.main(["--check"])

    # Assert
    assert drift == 0


def _render_script():
    """`tools/render_record_catalog.py` loaded by path: the repo tool is not an installed package."""
    spec = importlib.util.spec_from_file_location("render_record_catalog", RENDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
