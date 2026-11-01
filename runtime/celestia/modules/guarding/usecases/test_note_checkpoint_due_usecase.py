from datetime import UTC, datetime

from celestia.modules.guarding.usecases.note_checkpoint_due_usecase import NoteCheckpointDueUseCase
from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.files.repositories.json_compaction_state_repository import (
    JsonCompactionStateRepository,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e"
NOTE = (
    "Context is at 91 % of its compaction point and no state checkpoint exists yet. "
    "The checkpoint command is celestia handover write --scope checkpoint."
)


def _target(tmp_path, due: bool | None = None) -> NoteCheckpointDueUseCase:
    states = JsonCompactionStateRepository(tmp_path / "meter")
    if due is not None:
        states.save(
            CompactionState(
                session_id=SESSION,
                phase=CompactionPhase.NORMAL,
                checkpoint_due=due,
                written_at=NOW,
                context_pct=91.4,
            )
        )
    return NoteCheckpointDueUseCase(states)


def test_should_answer_the_checkpoint_note_when_the_state_says_one_is_due(tmp_path):
    # Arrange
    target = _target(tmp_path, due=True)
    hook_input = {"session_id": SESSION, "tool_name": "Read"}

    # Act
    decision = target.execute(hook_input)

    # Assert
    assert decision.exit_code == 0
    assert decision.stdout == {
        "hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": NOTE}
    }


def test_should_answer_nothing_when_the_session_has_its_checkpoint(tmp_path):
    # Arrange
    target = _target(tmp_path, due=False)
    hook_input = {"session_id": SESSION, "tool_name": "Read"}

    # Act
    decision = target.execute(hook_input)

    # Assert
    assert (decision.exit_code, decision.stdout) == (0, None)


def test_should_answer_nothing_when_the_session_has_no_state(tmp_path):
    # Arrange
    target = _target(tmp_path)
    hook_input = {"session_id": SESSION, "tool_name": "Read"}

    # Act
    decision = target.execute(hook_input)

    # Assert
    assert (decision.exit_code, decision.stdout) == (0, None)


def test_should_answer_nothing_when_the_hook_input_names_no_session(tmp_path):
    # Arrange
    target = _target(tmp_path, due=True)
    hook_input = {"tool_name": "Read"}

    # Act
    decision = target.execute(hook_input)

    # Assert
    assert (decision.exit_code, decision.stdout) == (0, None)


def test_should_answer_nothing_when_the_state_file_does_not_read(tmp_path):
    # Arrange
    target = _target(tmp_path)
    path = tmp_path / "meter" / f"{SESSION}.state.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")
    hook_input = {"session_id": SESSION, "tool_name": "Read"}

    # Act
    decision = target.execute(hook_input)

    # Assert
    assert (decision.exit_code, decision.stdout) == (0, None)
