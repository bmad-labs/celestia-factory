from pathlib import Path

import pytest

from celestia.shared.config.load_config import SCHEMAS

DATA_MODELING = (
    Path(__file__).resolve().parents[4]
    / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    / "designs/06-data-modeling"
)
SCHEMA_NAMES = ["factory-config", "profile", "term-set", "quality"]


def test_should_ship_only_the_config_schemas_when_the_schemas_folder_is_listed():
    # Arrange
    expected = {f"{name}.schema.json" for name in SCHEMA_NAMES}

    # Act
    shipped = {path.name for path in SCHEMAS.iterdir()}

    # Assert
    assert shipped == expected


@pytest.mark.parametrize("name", SCHEMA_NAMES)
def test_should_equal_the_design_schema_when_a_copy_ships(name):
    # Arrange
    expected = (DATA_MODELING / f"{name}.schema.json").read_text(encoding="utf-8")

    # Act
    shipped = (SCHEMAS / f"{name}.schema.json").read_text(encoding="utf-8")

    # Assert
    assert shipped == expected
