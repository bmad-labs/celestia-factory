import json
from datetime import UTC, datetime
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.files.repositories.json_compaction_state_repository import (
    JsonCompactionStateRepository,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DESIGNS = (
    Path(__file__).resolve().parents[5]
    / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    / "designs"
)
SESSION = "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e"
CHECKPOINT = "0199a6f0-0800-7000-8000-000000000800"


def _state(session_id: str = SESSION, **changes) -> CompactionState:
    fields = {
        "session_id": session_id,
        "phase": CompactionPhase.COMPACT_SENT,
        "checkpoint_due": False,
        "written_at": NOW,
        "context_pct": 82.5,
        "last_checkpoint_id": CHECKPOINT,
    }
    return CompactionState(**{**fields, **changes})


def _target(tmp_path) -> JsonCompactionStateRepository:
    return JsonCompactionStateRepository(tmp_path / "meter")


def test_should_answer_the_same_state_when_one_is_saved_and_read(tmp_path):
    # Arrange
    target = _target(tmp_path)
    state = _state()

    # Act
    target.save(state)
    read = target.read(SESSION)

    # Assert
    assert read == state


def test_should_answer_none_when_the_session_never_wrote_a_state(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    read = target.read(SESSION)

    # Assert
    assert read is None


def test_should_answer_none_when_the_file_names_another_session(tmp_path):
    # Arrange
    target = _target(tmp_path)
    target.save(_state("0199a6f0-0900-7000-8000-000000000900"))

    # Act
    read = target.read(SESSION)

    # Assert
    assert read is None


def test_should_answer_none_when_the_file_is_half_written(tmp_path):
    # Arrange
    target = _target(tmp_path)
    path = tmp_path / "meter" / f"{SESSION}.state.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"session_id": ', encoding="utf-8")

    # Act
    read = target.read(SESSION)

    # Assert
    assert read is None


def test_should_write_one_file_per_session_when_two_sessions_are_saved(tmp_path):
    # Arrange
    target = _target(tmp_path)
    other = "0199a6f0-0900-7000-8000-000000000900"

    # Act
    target.save(_state())
    target.save(_state(other))

    # Assert
    saved = sorted(path.name for path in (tmp_path / "meter").glob("*.state.json"))
    assert saved == [f"{other}.state.json", f"{SESSION}.state.json"]


def test_should_write_the_design_document_when_a_state_is_saved(tmp_path):
    # Arrange
    target = _target(tmp_path)
    state = _state()

    # Act
    target.save(state)

    # Assert
    document = json.loads((tmp_path / "meter" / f"{SESSION}.state.json").read_text(encoding="utf-8"))
    assert document == {
        "session_id": SESSION,
        "context_pct": 82.5,
        "phase": "compact-sent",
        "checkpoint_due": False,
        "written_at": "2026-11-02T09:00:00Z",
        "last_checkpoint_id": CHECKPOINT,
    }


def test_should_match_the_design_schema_when_a_state_file_is_written(tmp_path):
    # Arrange
    target = _target(tmp_path)
    state = _state()
    common = json.loads((DESIGNS / "06-data-modeling/_common.schema.json").read_text(encoding="utf-8"))
    schema = json.loads(
        (DESIGNS / "05-claude-code-integration/compaction-state.schema.json").read_text(encoding="utf-8")
    )
    # The schema names the shared definitions by their path from its own folder.
    registry = Registry().with_resource(
        "../06-data-modeling/_common.schema.json", Resource.from_contents(common)
    )
    target.save(state)

    # Act
    document = json.loads((tmp_path / "meter" / f"{SESSION}.state.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema, registry=registry).validate(document)

    # Assert
    assert document["phase"] == "compact-sent"
