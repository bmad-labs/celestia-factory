from datetime import UTC, datetime

import pytest

from celestia.modules.sessions.models.requests.count_compaction_request import CountCompactionRequest
from celestia.modules.sessions.usecases.count_compaction_usecase import CountCompactionUseCase
from celestia.modules.sessions.usecases.fakes import FakeCompactionStates, FakeRegistry
from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.domain.entities.fakes import SHA, make_session
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
CHECKPOINT = "0199a6f0-0800-7000-8000-000000000800"
NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
CALLER = Caller("po", Role.PO, SESSION)


def _state(phase=CompactionPhase.COMPACT_SENT, checkpoint_id=CHECKPOINT):
    return CompactionState(
        session_id=SESSION,
        phase=phase,
        checkpoint_due=False,
        written_at=NOW,
        last_checkpoint_id=checkpoint_id,
    )


def _target(compactions=0, unplanned=0, states=None):
    entry = make_session(
        "po", Role.PO, SESSION, 4321, compactions=compactions, compactions_unplanned=unplanned
    )
    return CountCompactionUseCase(FakeRegistry([entry]), FakeCompactionStates(states or []))


@pytest.mark.parametrize(
    ("trigger", "state", "expected"),
    [
        ("manual", _state(), (1, 0)),
        ("manual", _state(phase=CompactionPhase.NORMAL), (1, 1)),
        ("manual", _state(checkpoint_id=None), (1, 1)),
        ("manual", None, (1, 1)),
        ("auto", _state(), (1, 1)),
    ],
    ids=["planned", "no-step", "no-checkpoint", "no-state", "auto"],
)
def test_should_count_the_compaction_and_whether_it_was_planned_when_a_report_arrives(
    trigger, state, expected
):
    # Arrange
    target = _target(states=[state] if state is not None else [])

    # Act
    presenter = target.execute(CountCompactionRequest.from_params({"trigger": trigger}, CALLER))

    # Assert
    assert (presenter.compactions, presenter.compactions_unplanned) == expected
    [saved] = target._registry.saved
    assert (saved.compactions, saved.compactions_unplanned) == expected


def test_should_add_to_the_counts_the_session_already_had_when_a_second_report_arrives():
    # Arrange
    target = _target(compactions=2, unplanned=1, states=[_state()])

    # Act
    target.execute(CountCompactionRequest.from_params({"trigger": "auto"}, CALLER))

    # Assert
    assert target._registry.sessions()[0].compactions == 3
    assert target._registry.sessions()[0].compactions_unplanned == 2


def test_should_keep_the_entry_when_the_report_counts_a_compaction():
    # Arrange
    target = _target(states=[_state()])

    # Act
    target.execute(CountCompactionRequest.from_params({"trigger": "manual"}, CALLER))

    # Assert
    [entry] = target._registry.sessions()
    assert (entry.agent_id, entry.session_id, entry.runtime_sha) == ("po", SESSION, SHA)


@pytest.mark.parametrize(
    ("params", "caller", "code"),
    [
        ({}, CALLER, ErrorCode.INPUT_INVALID),
        ({"trigger": "idle"}, CALLER, ErrorCode.INPUT_INVALID),
        ({"trigger": "manual"}, Caller(), ErrorCode.SESSION_NOT_FACTORY),
    ],
    ids=["no-trigger", "unknown-trigger", "user-caller"],
)
def test_should_refuse_the_report_when_the_input_or_the_caller_is_wrong(params, caller, code):
    # Arrange
    act = lambda: CountCompactionRequest.from_params(params, caller)

    # Act

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is code


def test_should_refuse_when_the_caller_runs_no_session():
    # Arrange
    target = CountCompactionUseCase(FakeRegistry([]), FakeCompactionStates())

    # Act
    act = lambda: target.execute(CountCompactionRequest.from_params({"trigger": "auto"}, CALLER))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
    assert target._registry.saved == []
