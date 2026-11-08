import json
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
# `AGENTS.md` keeps `designs/` read-only during build, so a schema change waits for the User to apply
# its proposal. Each entry holds the design block the correction follows and the shipped block it
# replaces it with, both verbatim: the copy must carry those sub-schemas exactly, and every other byte
# must equal the design.
PENDING_DESIGN_CORRECTIONS = {
    "02-factory-records/P_COST_READING.schema.json": (
        """            "description": "Cumulative session cost at this moment"
          }
""",
        """            "description": "Cumulative session cost at this moment"
          },
          "cache_write_tokens": {
            "type": "integer",
            "minimum": 0,
            "description": "Prompt-cache tokens written, when the status line reported them (AD-13)"
          },
          "recache_tokens_if_cold": {
            "type": "integer",
            "minimum": 0,
            "description": "Tokens a cold wake would re-read, when the status line reported them (AD-13)"
          }
""",
    ),
}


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
    pending = PENDING_DESIGN_CORRECTIONS.get(relative)
    if pending is None:
        assert shipped == expected
        return
    design_block, shipped_block = pending
    assert expected.count(design_block) == 1
    assert shipped.count(shipped_block) == 1
    assert shipped.replace(shipped_block, design_block) == expected


def test_should_know_the_40_catalog_kinds_when_the_record_schemas_are_read():
    # Arrange
    expected_count = 40

    # Act
    kinds = RECORD_KINDS

    # Assert
    assert len(kinds) == expected_count
    assert {"session.started", "runner.sleep", "inbox.item"} <= kinds


def test_should_read_the_corrected_document_as_json_when_a_pending_correction_is_declared():
    # Arrange
    pending = PENDING_DESIGN_CORRECTIONS

    # Act
    # A block is a verbatim slice of a document, not a document: no wrapper parses it alone. Each block
    # must sit in its own file exactly once, and the body the pair splices must read as JSON.
    splices = {
        relative: (
            (DESIGNS / relative).read_text(encoding="utf-8"),
            (SCHEMAS / relative).read_text(encoding="utf-8"),
        )
        for relative in pending
    }

    # Assert
    for relative, (design, shipped) in splices.items():
        design_block, shipped_block = pending[relative]
        assert design.count(design_block) == 1
        assert shipped.count(shipped_block) == 1
        assert isinstance(json.loads(design.replace(design_block, shipped_block)), dict)
        assert isinstance(json.loads(shipped), dict)
