from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.reading.models.requests.tail_records_request import TailRecordsRequest
from celestia.modules.reading.usecases.fakes import FakeRecords
from celestia.modules.reading.usecases.restore_read import RestoreRead
from celestia.modules.reading.usecases.tail_records_usecase import TailRecordsUseCase
from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_read import OUTPUT_TOKEN_CAP
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DIARY = "labs/lab-1/agents/lab-1-dev/diary/entries.jsonl"
PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e6")
CALLER = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


class FakeStates:
    """The compaction state of one session; None for a session the runner never compacted."""

    def __init__(self, state=None):
        self.state = state

    def read(self, session_id):
        return self.state

    def save(self, state):
        self.state = state


def _entry(sequence: int, length: int = 20) -> Record:
    return Record.create(
        "lab-1-dev",
        "diary.journal",
        f"lab-1-dev:diary:{sequence:04d}",
        {"text": f"{sequence}:" + "x" * length},
        NOW + timedelta(minutes=sequence),
    )


def _request(**changes) -> TailRecordsRequest:
    params = {"record": "diary", "n": 2, **changes}
    return TailRecordsRequest.from_params(params, CALLER)


def test_should_answer_the_newest_records_in_time_order_when_the_diary_is_tailed():
    # Arrange
    records = FakeRecords({DIARY: [_entry(1), _entry(2), _entry(3)]})
    target = TailRecordsUseCase(records, RestoreRead(FakeStates()))

    # Act
    presenter = target.execute(_request())

    # Assert
    assert [record.fields["text"][:2] for record in presenter.records] == ["2:", "3:"]


def test_should_read_the_callers_own_file_when_no_agent_is_named():
    # Arrange
    records = FakeRecords()
    target = TailRecordsUseCase(records, RestoreRead(FakeStates()))

    # Act
    target.execute(_request())

    # Assert
    assert records.queried == [DIARY]


def test_should_read_another_agents_file_when_the_agent_is_named():
    # Arrange
    other = "agents/operations-director/diary/entries.jsonl"
    records = FakeRecords({other: [_entry(1)]})
    target = TailRecordsUseCase(records, RestoreRead(FakeStates()))

    # Act
    presenter = target.execute(_request(agent_id="operations-director"))

    # Assert
    assert (records.queried, len(presenter.records)) == ([other], 1)


def test_should_say_no_records_when_the_log_does_not_exist():
    # Arrange
    target = TailRecordsUseCase(FakeRecords(), RestoreRead(FakeStates()))

    # Act
    presenter = target.execute(_request())

    # Assert
    assert (presenter.records, presenter.message) == ((), "No records")


def test_should_say_where_it_stopped_when_the_page_is_over_the_cap():
    # Arrange
    records = FakeRecords({DIARY: [_entry(sequence, 30_000) for sequence in range(1, 9)]})
    target = TailRecordsUseCase(records, RestoreRead(FakeStates()))

    # Act
    presenter = target.execute(_request(n=8))

    # Assert
    assert len(presenter.records) < 8
    assert f"{OUTPUT_TOKEN_CAP:,}-token cap" in presenter.message
    assert presenter.message.endswith("pass a smaller n")


def test_should_keep_the_newest_record_when_the_cap_cuts_the_page():
    # Arrange
    records = FakeRecords({DIARY: [_entry(sequence, 30_000) for sequence in range(1, 9)]})
    target = TailRecordsUseCase(records, RestoreRead(FakeStates()))

    # Act
    presenter = target.execute(_request(n=8))

    # Assert
    assert presenter.records[-1].fields["text"].startswith("8:")


def test_should_refuse_cf102_when_the_record_name_is_not_in_the_catalog():
    # Arrange
    target = TailRecordsUseCase(FakeRecords(), RestoreRead(FakeStates()))

    # Act
    act = lambda: target.execute(_request(record="nope"))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_refuse_cf102_when_a_run_record_has_no_story():
    # Arrange
    target = TailRecordsUseCase(FakeRecords(), RestoreRead(FakeStates()))

    # Act
    act = lambda: target.execute(_request(record="run-state"))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert "story_id" in caught.value.message


def test_should_refuse_cf207_when_the_caller_is_not_a_factory_session():
    # Arrange
    user = Caller()

    # Act
    act = lambda: TailRecordsRequest.from_params({"record": "diary"}, user)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.SESSION_NOT_FACTORY


@pytest.mark.parametrize(
    ("checkpoint", "expected"),
    [("newest", CompactionPhase.NORMAL), ("an older one", CompactionPhase.RESTORE_SENT)],
)
def test_should_end_the_restore_only_when_the_answer_holds_the_sessions_checkpoint(checkpoint, expected):
    # Arrange
    notes = [
        Record.create(
            "po", "handover.written", f"po:checkpoint:{n}", {"scope": "checkpoint", "text": "x"}, NOW
        )
        for n in (1, 2)
    ]
    wanted = notes[1] if checkpoint == "newest" else notes[0]
    states = FakeStates(
        CompactionState(PO.session_id, CompactionPhase.RESTORE_SENT, False, NOW, last_checkpoint_id=wanted.id)
    )
    records = FakeRecords({"agents/po/handover/notes.jsonl": notes})
    target = TailRecordsUseCase(records, RestoreRead(states))
    request = TailRecordsRequest.from_params({"record": "handover", "n": 1}, PO)

    # Act
    target.execute(request, PO)

    # Assert
    assert states.state.phase is expected
