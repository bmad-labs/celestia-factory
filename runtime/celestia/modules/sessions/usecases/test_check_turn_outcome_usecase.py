"""Story 9.19: the turn-end contract, checked by the runner (FR-34, FR-17, AD-26)."""

import logging
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from celestia.modules.sessions.models.requests.check_turn_outcome_request import (
    CheckTurnOutcomeRequest,
)
from celestia.modules.sessions.models.requests.end_turn_request import EndTurnRequest
from celestia.modules.sessions.usecases.check_turn_outcome_usecase import CheckTurnOutcomeUseCase
from celestia.modules.sessions.usecases.end_turn_usecase import EndTurnUseCase
from celestia.modules.sessions.usecases.fakes import FakeRecords, FakeRegistry
from celestia.modules.sessions.usecases.note_turn_outcome_usecase import NoteTurnOutcomeUseCase
from celestia.shared.domain.entities.config import TimeoutSettings
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.turn_outcome import question_reason
from celestia.shared.domain.types.caller import Caller
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

DM = "delivery-manager"
SESSION = "7a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d"
NOW = datetime(2026, 12, 6, 2, 41, 2, tzinfo=UTC)
STARTED_AT = datetime(2026, 12, 6, 2, 30, tzinfo=UTC)
LAST_STOP = datetime(2026, 12, 6, 2, 39, tzinfo=UTC)
LAST_OUTCOME = datetime(2026, 12, 6, 2, 34, tzinfo=UTC)
NEWER_OUTCOME = datetime(2026, 12, 6, 2, 40, tzinfo=UTC)
# The run log names the 02:40:48 claim but no stop time; 02:40:50 is the synthetic boundary after it.
CLAIM_AT = datetime(2026, 12, 6, 2, 40, 48, tzinfo=UTC)
BOUNDARY = datetime(2026, 12, 6, 2, 40, 50, tzinfo=UTC)
INBOX = f"agents/{DM}/inbox.jsonl"
TURNS = f"agents/{DM}/turns.jsonl"
STATE = "runs/todo-cli.setup-readme/state.jsonl"
ESCALATIONS = "escalations.jsonl"
WAITING = "I'm waiting on the Review Lead's `verdict` for `todo-cli.setup-readme` and `todo-cli.1`."
QUESTION = "Should I park todo-cli.1 until the Review Lead answers?"


class FakeConfig:
    def __init__(self, settings: TimeoutSettings | None = None, error: Exception | None = None) -> None:
        self.settings = settings or TimeoutSettings()
        self.error = error

    def load(self):
        if self.error is not None:
            raise self.error
        return SimpleNamespace(factory=SimpleNamespace(timeouts=self.settings))


class BrokenEscalations(FakeRecords):
    """The Escalation log raises `error`, as the real reader does on a broken line."""

    def __init__(self, error: Exception) -> None:
        super().__init__()
        self.error = error

    def records(self, path):
        if path == ESCALATIONS:
            raise self.error
        return super().records(path)


class CountingConfig(FakeConfig):
    """Counts every load, so the eighth block's single projection is assertable."""

    def __init__(self, settings: TimeoutSettings | None = None) -> None:
        super().__init__(settings)
        self.loads = 0

    def load(self):
        self.loads += 1
        return super().load()


class CountingRegistry(FakeRegistry):
    """Counts every read, so the one-snapshot check is assertable."""

    def __init__(self, sessions=()):
        super().__init__(sessions)
        self.reads = 0

    def sessions(self):
        self.reads += 1
        return super().sessions()


class ReadingRecords(FakeRecords):
    """Counts every read, so the allow path's silence is assertable."""

    def __init__(self) -> None:
        super().__init__()
        self.reads = 0

    def records(self, path):
        self.reads += 1
        return super().records(path)

    def log_paths(self, pattern):
        self.reads += 1
        return super().log_paths(pattern)


def _dm_session(**changes):
    values = {
        "started_at": STARTED_AT,
        "last_stop_at": LAST_STOP,
        "last_outcome_at": LAST_OUTCOME,
    } | changes
    return make_session(DM, Role.DELIVERY_MANAGER, SESSION, 501, **values)


def _item(at: datetime, **fields) -> Record:
    values = {
        "from": "lab-1-validator",
        "to": DM,
        "item": "message",
        "summary": "todo-cli.1 passed validation at d049ace",
    } | fields
    return Record.create(
        "lab-1-validator", "inbox.item", f"lab-1-validator:item:{at.isoformat()}", values, at
    )


def _claim(at: datetime) -> Record:
    return Record.create(
        DM,
        "run.state-changed",
        f"delivery-manager:claim:{at.isoformat()}",
        {"story_id": "todo-cli.setup-readme", "to": "claimed", "lab_id": "lab-1"},
        at,
    )


def _escalation(at: datetime) -> Record:
    return Record.create(
        DM, "escalation.opened", "delivery-manager:escalation:0001", {"story_id": "todo-cli.1"}, at
    )


def _unsettled(at: datetime, number: int = 1) -> Record:
    return Record.create(
        "runner",
        "turn.ended",
        f"runner:turn:unsettled:{DM}:{SESSION}:{number}",
        {"agent_id": DM, "session_id": SESSION, "next": "unsettled", "blocks": 8},
        at,
    )


def _request(message: str = WAITING, background: int = 0, caller: Caller | None = None):
    caller = caller or Caller(DM, Role.DELIVERY_MANAGER, SESSION)
    return CheckTurnOutcomeRequest.from_params(
        {
            "session_id": SESSION,
            "stop_hook_active": False,
            "last_assistant_message": message,
            "background_tasks": background,
        },
        caller,
    )


def _target(records=None, registry=None, sessions=None):
    return CheckTurnOutcomeUseCase(
        records or FakeRecords(),
        registry or FakeRegistry(sessions or [_dm_session()]),
        FakeConfig(),
        now=lambda: NOW,
    )


def test_should_block_the_dm_turn_when_it_ended_waiting_on_a_review_lead_it_never_asked():
    # Arrange
    records = FakeRecords()
    records.append(STATE, _claim(CLAIM_AT))
    item = _item(datetime(2026, 12, 6, 2, 40, 45, tzinfo=UTC))
    records.append(INBOX, item)
    registry = FakeRegistry([_dm_session(last_stop_at=BOUNDARY, last_outcome_at=CLAIM_AT)])
    target = CheckTurnOutcomeUseCase(records, registry, FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request())

    # Assert
    data = result.to_data()
    assert data["decision"] == "block"
    reason = data["reason"]
    assert reason.startswith("This turn recorded no outcome.")
    assert f"item:{item.id}" in reason
    assert "celestia turn done" in reason
    assert "--reason" in reason
    assert "celestia request" in reason
    assert "Review Lead" not in reason
    assert len(reason) <= 2000
    [saved] = registry.saved
    assert (saved.turn_blocks, saved.last_stop_at) == (1, BOUNDARY)


def test_should_allow_the_stop_when_an_outcome_is_newer_than_the_last_stop():
    # Arrange
    registry = FakeRegistry([_dm_session(last_outcome_at=NEWER_OUTCOME)])
    target = CheckTurnOutcomeUseCase(FakeRecords(), registry, FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request("I moved todo-cli.1 to reviewing."))

    # Assert
    assert result.to_data() == {}
    [saved] = registry.saved
    assert (saved.last_stop_at, saved.turn_blocks) == (NOW, 0)


def test_should_allow_without_moving_the_last_stop_when_background_tasks_run():
    # Arrange
    registry = FakeRegistry([_dm_session()])
    target = CheckTurnOutcomeUseCase(FakeRecords(), registry, FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request(background=1))

    # Assert
    assert (result.to_data(), registry.saved) == ({}, [])


def test_should_read_no_log_when_the_outcome_allows_the_stop():
    # Arrange
    records = ReadingRecords()
    target = _target(records, FakeRegistry([_dm_session(last_outcome_at=NEWER_OUTCOME)]))

    # Act
    result = target.execute(_request("I moved todo-cli.1 to reviewing."))

    # Assert
    assert (result.to_data(), records.reads) == ({}, 0)


def test_should_name_the_open_items_and_turn_done_in_the_reason_when_blocking():
    # Arrange
    records = FakeRecords()
    item = _item(datetime(2026, 12, 6, 2, 40, 45, tzinfo=UTC))
    records.append(INBOX, item)
    other = _item(datetime(2026, 12, 6, 2, 40, 50, tzinfo=UTC), summary="the release waits", item="request")
    records.append(INBOX, other)
    foreign = _item(datetime(2026, 12, 6, 2, 40, 55, tzinfo=UTC), to="po")
    records.append("agents/po/inbox.jsonl", foreign)
    target = CheckTurnOutcomeUseCase(records, FakeRegistry([_dm_session()]), FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request())

    # Assert
    reason = result.to_data()["reason"]
    assert f"item:{item.id}" in reason
    assert f"item:{other.id}" in reason
    assert f"item:{foreign.id}" not in reason
    assert "the release waits" in reason
    assert "the owner's outcome after its ack" in reason
    assert "celestia turn done" in reason


def test_should_refuse_cf207_when_the_caller_is_another_session():
    # Arrange
    registry = FakeRegistry([_dm_session()])
    target = CheckTurnOutcomeUseCase(FakeRecords(), registry, FakeConfig(), now=lambda: NOW)
    request = _request(caller=Caller(DM, Role.DELIVERY_MANAGER, "another-session"))

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
    assert registry.saved == []


def test_should_block_a_user_question_when_no_escalation_opened_in_the_turn():
    # Arrange
    registry = FakeRegistry([_dm_session(last_outcome_at=NEWER_OUTCOME)])
    target = CheckTurnOutcomeUseCase(FakeRecords(), registry, FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request(QUESTION))

    # Assert
    assert result.to_data() == {"decision": "block", "reason": question_reason(Role.DELIVERY_MANAGER)}


def test_should_block_the_question_at_the_tail_when_the_message_is_long():
    # Arrange
    message = "x" * 26000 + "\n\nShould I park todo-cli.1?"
    registry = FakeRegistry([_dm_session(last_outcome_at=NEWER_OUTCOME)])
    target = CheckTurnOutcomeUseCase(FakeRecords(), registry, FakeConfig(), now=lambda: NOW)
    request = _request(message)

    # Act
    result = target.execute(request)

    # Assert
    assert len(request.last_assistant_message) == 20000
    assert result.to_data()["reason"] == question_reason(Role.DELIVERY_MANAGER)


def test_should_allow_a_user_question_when_the_session_opened_an_escalation_in_the_turn():
    # Arrange
    records = FakeRecords()
    records.append(ESCALATIONS, _escalation(datetime(2026, 12, 6, 2, 40, 30, tzinfo=UTC)))
    registry = FakeRegistry([_dm_session(last_outcome_at=NEWER_OUTCOME)])
    target = CheckTurnOutcomeUseCase(records, registry, FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request(QUESTION))

    # Assert
    assert result.to_data() == {}
    [saved] = registry.saved
    assert (saved.last_stop_at, saved.turn_blocks) == (NOW, 0)


def test_should_write_turn_ended_unsettled_and_allow_when_the_eighth_block_comes():
    # Arrange
    records = FakeRecords()
    registry = FakeRegistry([_dm_session(turn_blocks=7)])
    config = CountingConfig()
    target = CheckTurnOutcomeUseCase(records, registry, config, now=lambda: NOW)

    # Act
    result = target.execute(_request())

    # Assert
    assert result.to_data() == {}
    [(path, record)] = records.appended
    assert path == TURNS
    assert (record.agent, record.kind) == ("runner", "turn.ended")
    assert record.request_id == f"runner:turn:unsettled:{DM}:{SESSION}:1"
    assert record.fields["next"] == "unsettled"
    assert record.fields["blocks"] == 8
    assert record.fields["reason"].startswith("This turn recorded no outcome")
    assert config.loads == 1
    [saved] = registry.saved
    assert (saved.last_stop_at, saved.turn_blocks) == (NOW, 0)


def test_should_write_one_unsettled_record_when_the_question_is_the_eighth_block():
    # Arrange
    records = FakeRecords()
    registry = FakeRegistry([_dm_session(turn_blocks=7, last_outcome_at=NEWER_OUTCOME)])
    config = CountingConfig()
    target = CheckTurnOutcomeUseCase(records, registry, config, now=lambda: NOW)

    # Act
    result = target.execute(_request(QUESTION))

    # Assert
    assert result.to_data() == {}
    [(path, record)] = records.appended
    assert (path, record.fields["next"]) == (TURNS, "unsettled")
    assert record.fields["reason"].startswith("This turn asks the User a question")
    assert config.loads == 1


def test_should_count_the_next_unsettled_number_when_an_earlier_row_exists():
    # Arrange
    records = FakeRecords()
    records.append(TURNS, _unsettled(datetime(2026, 12, 6, 2, 35, tzinfo=UTC)))
    registry = FakeRegistry([_dm_session(turn_blocks=7)])
    target = CheckTurnOutcomeUseCase(records, registry, FakeConfig(), now=lambda: NOW)

    # Act
    target.execute(_request())

    # Assert
    [(path, record)] = records.appended[-1:]
    assert (path, record.request_id) == (TURNS, f"runner:turn:unsettled:{DM}:{SESSION}:2")


def test_should_keep_counting_across_tool_calls_when_no_outcome_comes():
    # Arrange
    registry = FakeRegistry([_dm_session(turn_blocks=3)])
    target = CheckTurnOutcomeUseCase(FakeRecords(), registry, FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request())

    # Assert
    assert result.to_data()["decision"] == "block"
    [saved] = registry.saved
    assert saved.turn_blocks == 4


def test_should_restart_the_count_when_an_outcome_is_marked():
    # Arrange
    registry = FakeRegistry([_dm_session(turn_blocks=5, last_outcome_at=NEWER_OUTCOME)])
    target = CheckTurnOutcomeUseCase(FakeRecords(), registry, FakeConfig(), now=lambda: NOW)

    # Act
    target.execute(_request("I moved todo-cli.1 to reviewing."))

    # Assert
    [saved] = registry.saved
    assert saved.turn_blocks == 0


def test_should_write_one_unsettled_record_when_the_eighth_check_is_replayed():
    # Arrange
    records = FakeRecords()
    registry = FakeRegistry([_dm_session(turn_blocks=7)])
    target = CheckTurnOutcomeUseCase(records, registry, FakeConfig(), now=lambda: NOW)

    # Act
    first = target.execute(_request())
    second = target.execute(_request())

    # Assert
    assert (first.to_data(), second.to_data()["decision"]) == ({}, "block")
    assert [path for path, _ in records.appended].count(TURNS) == 1


def test_should_allow_the_stop_when_turn_done_was_the_outcome():
    # Arrange
    records = FakeRecords()
    registry = FakeRegistry([_dm_session()])
    caller = Caller(DM, Role.DELIVERY_MANAGER, SESSION)
    end = EndTurnRequest.from_params({"request_id": "delivery-manager:turn:1", "reason": "Nothing."}, caller)
    marker = NoteTurnOutcomeUseCase(registry, now=lambda: NEWER_OUTCOME)

    # Act
    EndTurnUseCase(records, now=lambda: NEWER_OUTCOME).execute(end)
    marker.execute(caller, "agent.turn.done")
    result = _target(records, registry).execute(_request("Nothing comes next."))

    # Assert
    assert result.to_data() == {}


def test_should_allow_when_the_outcome_is_later_in_the_same_second(tmp_path):
    # Arrange
    stopped = datetime(2026, 12, 6, 2, 41, 1, 100000, tzinfo=UTC)
    answered = datetime(2026, 12, 6, 2, 41, 1, 900000, tzinfo=UTC)
    registry = JsonRegistryRepository(tmp_path / "sessions.json", lambda: NOW)
    registry.save(_dm_session(last_stop_at=stopped, last_outcome_at=answered))
    target = CheckTurnOutcomeUseCase(FakeRecords(), registry, FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request("I moved todo-cli.1 to reviewing."))

    # Assert
    assert result.to_data() == {}


def test_should_block_a_question_when_the_escalation_opened_before_the_stop(tmp_path):
    # Arrange
    stopped = datetime(2026, 12, 6, 2, 39, 0, 900000, tzinfo=UTC)
    records = FakeRecords()
    records.append(ESCALATIONS, _escalation(datetime(2026, 12, 6, 2, 39, 0, 100000, tzinfo=UTC)))
    registry = JsonRegistryRepository(tmp_path / "sessions.json", lambda: NOW)
    registry.save(_dm_session(last_stop_at=stopped, last_outcome_at=NEWER_OUTCOME))
    target = CheckTurnOutcomeUseCase(records, registry, FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request(QUESTION))

    # Assert
    assert result.to_data()["reason"] == question_reason(Role.DELIVERY_MANAGER)


def test_should_block_a_post_clear_question_when_the_escalation_predates_the_clear():
    # Arrange
    cleared = datetime(2026, 12, 6, 2, 40, tzinfo=UTC)
    records = FakeRecords()
    records.append(ESCALATIONS, _escalation(datetime(2026, 12, 6, 2, 35, tzinfo=UTC)))
    registry = FakeRegistry([_dm_session(last_stop_at=cleared, last_outcome_at=NOW)])
    target = CheckTurnOutcomeUseCase(records, registry, FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request(QUESTION))

    # Assert
    assert result.to_data()["reason"] == question_reason(Role.DELIVERY_MANAGER)


def test_should_allow_a_post_clear_question_when_the_escalation_follows_the_clear():
    # Arrange
    cleared = datetime(2026, 12, 6, 2, 40, tzinfo=UTC)
    records = FakeRecords()
    records.append(ESCALATIONS, _escalation(datetime(2026, 12, 6, 2, 40, 30, tzinfo=UTC)))
    registry = FakeRegistry([_dm_session(last_stop_at=cleared, last_outcome_at=NOW)])
    target = CheckTurnOutcomeUseCase(records, registry, FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request(QUESTION))

    # Assert
    assert result.to_data() == {}


@pytest.mark.parametrize(
    "error",
    [
        KeyError("agent"),
        TypeError("a line that is not an object"),
        ValueError("a line that is not JSON"),
        OSError("the log did not read"),
    ],
    ids=["missing-envelope", "non-object", "not-json", "unreadable"],
)
def test_should_block_a_question_when_the_escalation_log_does_not_read(error, caplog):
    # Arrange
    records = BrokenEscalations(error)
    registry = FakeRegistry([_dm_session(last_outcome_at=NEWER_OUTCOME)])
    target = CheckTurnOutcomeUseCase(records, registry, FakeConfig(), now=lambda: NOW)

    # Act
    with caplog.at_level(logging.WARNING):
        result = target.execute(_request(QUESTION))

    # Assert
    assert result.to_data()["reason"] == question_reason(Role.DELIVERY_MANAGER)
    assert "counts as unanswered" in caplog.text


def test_should_read_the_registry_once_when_the_turn_blocks():
    # Arrange
    registry = CountingRegistry([_dm_session()])
    target = CheckTurnOutcomeUseCase(FakeRecords(), registry, FakeConfig(), now=lambda: NOW)

    # Act
    target.execute(_request())

    # Assert
    assert registry.reads == 1


def test_should_block_the_question_after_the_cut_when_it_splits_a_fence():
    # Arrange
    message = "x" * 1000 + "\n```\n" + "y" * 25000 + "\n```\n\nShould I park todo-cli.1?"
    registry = FakeRegistry([_dm_session(last_outcome_at=NEWER_OUTCOME)])
    target = CheckTurnOutcomeUseCase(FakeRecords(), registry, FakeConfig(), now=lambda: NOW)

    # Act
    result = target.execute(_request(message))

    # Assert
    assert result.to_data()["reason"] == question_reason(Role.DELIVERY_MANAGER)
