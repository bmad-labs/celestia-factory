from pathlib import Path

import pytest

from celestia.shared.files.repositories.jsonl_record_repository import RECORD_KINDS
from celestia.shared.files.repositories.schema_files import SCHEMAS

DESIGNS = (
    Path(__file__).resolve().parents[5]
    / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs"
)
DESIGN_RECORD_SCHEMAS = sorted((DESIGNS / "02-factory-records").glob("*.schema.json"))
DATA_MODEL_SCHEMAS = [
    "06-data-modeling/_common.schema.json",
    "06-data-modeling/factory-plan.schema.json",
]


def test_should_find_the_design_record_schemas_when_the_design_folder_is_read():
    # Arrange
    folder = DESIGNS / "02-factory-records"

    # Act
    found = folder.is_dir()

    # Assert
    assert found
    assert DESIGN_RECORD_SCHEMAS


def test_should_ship_every_record_schema_and_the_common_schema_when_the_schemas_folder_is_listed():
    # Arrange
    expected = {f"02-factory-records/{path.name}" for path in DESIGN_RECORD_SCHEMAS}
    expected.update(DATA_MODEL_SCHEMAS)

    # Act
    shipped = {path.relative_to(SCHEMAS).as_posix() for path in SCHEMAS.rglob("*.schema.json")}

    # Assert
    assert shipped == expected


@pytest.mark.parametrize(
    "relative",
    [f"02-factory-records/{path.name}" for path in DESIGN_RECORD_SCHEMAS] + DATA_MODEL_SCHEMAS,
)
def test_should_equal_the_design_schema_when_a_copy_ships(relative):
    # Arrange
    expected = (DESIGNS / relative).read_text(encoding="utf-8")

    # Act
    shipped = (SCHEMAS / relative).read_text(encoding="utf-8")

    # Assert
    assert shipped == expected


def test_should_know_the_39_catalog_kinds_when_the_record_schemas_are_read():
    # Arrange
    expected_count = 39

    # Act
    kinds = RECORD_KINDS

    # Assert
    assert len(kinds) == expected_count
    assert {"session.started", "runner.sleep", "inbox.item"} <= kinds
