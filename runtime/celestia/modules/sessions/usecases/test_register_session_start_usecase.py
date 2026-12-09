from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.sessions.models.requests.register_session_start_request import (
    RegisterSessionStartRequest,
)
from celestia.modules.sessions.usecases.fakes import FakeCompactionStates, FakeRecords, FakeRegistry
from celestia.modules.sessions.usecases.register_session_start_usecase import (
    RegisterSessionStartUseCase,
)
from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.domain.entities.config import Profile, TimeoutSettings
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.obligations import open_obligations
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
CWD = "/Users/u/.celestia/acme-shop/work/po"
PROFILE = Profile(
    model="sonnet",
    effort="high",
    autocompact_window=200000,
    active_compact_at=0.8,
    active_compact_idle_min=5,
    active_compact_idle_min_tokens=50000,
    late_checkpoint_at=0.9,
    checkpoint_wait_min=5,
    max_compactions=3,
    max_rss_mb=4096,
)
SOCKET = "/private/tmp/claude-501/msg-48211.sock"
PARAMS = {
    "session_id": SESSION,
    "pid": 48221,
    "source": "startup",
    "marker": "n-1",
    "messaging_socket": SOCKET,
    "cwd": CWD,
}
CALLER = Caller("po", Role.PO, SESSION)
NOW = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)
CHECKPOINT = "0199a6f0-0800-7000-8000-000000000800"


def _checkpoint(record_id: str = CHECKPOINT, at: datetime = NOW, scope: str = "checkpoint") -> Record:
    return Record(
        record_id,
        at.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "po",
        "handover.written",
        f"po:handover:{record_id}",
        {"scope": scope, "text": "## Doing\n- merging 1-2"},
    )


def _case(marker="n-1", socket=None, sessions=None):
    target, registry, _ = _compaction_case(marker=marker, socket=socket, sessions=sessions)
    return target, registry


def _compaction_case(marker="n-1", socket=None, sessions=None, checkpoints=(), states=()):
    registered = [make_session("po", Role.PO, SESSION, 1001, marker=marker, messaging_socket=socket)]
    registry = FakeRegistry(registered if sessions is None else sessions)
    records = FakeRecords()
    for checkpoint in checkpoints:
        records.append(record_source("handover", agent_id="po"), checkpoint)
    compaction_states = FakeCompactionStates(states)
    return (
        RegisterSessionStartUseCase(
            registry,
            records,
            compaction_states,
            now=lambda: NOW,
            home=FactoryHome(Path("/factory")),
        ),
        registry,
        compaction_states,
    )


def test_should_save_the_messaging_socket_when_the_marker_and_the_session_match():
    # Arrange
    target, registry = _case()

    # Act
    presenter = target.execute(RegisterSessionStartRequest.from_params(PARAMS, CALLER))

    # Assert
    assert presenter.to_data() == {"decision": "allow"}
    [saved] = registry.saved
    assert (saved.agent_id, saved.messaging_socket) == ("po", SOCKET)


def test_should_save_nothing_when_the_socket_is_already_saved():
    # Arrange
    target, registry = _case(socket=SOCKET)

    # Act
    target.execute(RegisterSessionStartRequest.from_params(PARAMS, CALLER))

    # Assert
    assert registry.saved == []


def test_should_keep_the_socket_when_a_report_carries_none():
    # Arrange
    target, registry = _case(socket=SOCKET)
    params = {name: value for name, value in PARAMS.items() if name != "messaging_socket"}

    # Act
    target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert
    assert registry.saved == []


def test_should_rebind_the_bound_entry_when_a_clear_reports_a_new_session():
    # Arrange
    target, registry = _case()
    new_session = "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e"
    params = {
        **PARAMS,
        "session_id": new_session,
        "source": "clear",
        "messaging_socket": "/private/tmp/claude-501/msg-48211-clear.sock",
    }

    # Act
    presenter = target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert
    assert presenter.to_data() == {"decision": "allow"}
    [saved] = registry.saved
    assert (saved.agent_id, saved.session_id) == ("po", new_session)
    assert saved.messaging_socket == "/private/tmp/claude-501/msg-48211-clear.sock"


def test_should_clear_the_turn_blocks_when_a_clear_report_rebinds_the_session():
    # Arrange
    started = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    target, registry = _case(
        sessions=[
            make_session(
                "po",
                Role.PO,
                SESSION,
                1001,
                marker="n-1",
                turn_blocks=5,
                last_stop_at=started,
                last_outcome_at=started,
                profile=PROFILE,
            )
        ]
    )
    params = {
        **PARAMS,
        "session_id": "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e",
        "source": "clear",
    }

    # Act
    target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert
    [saved] = registry.saved
    assert (saved.turn_blocks, saved.last_stop_at, saved.last_outcome_at) == (0, NOW, None)


def test_should_write_a_session_started_record_for_the_clear_session_id():
    # Arrange: the clear rebinds the id; the sessions log must gain a start for the new id.
    bound = make_session("po", Role.PO, SESSION, 1001, marker="n-1", profile=PROFILE)
    registry = FakeRegistry([bound])
    records = FakeRecords()
    target = RegisterSessionStartUseCase(
        registry,
        records,
        FakeCompactionStates(),
        now=lambda: NOW,
        home=FactoryHome(Path("/factory")),
    )
    new = "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e"
    params = {**PARAMS, "session_id": new, "source": "clear"}

    # Act
    target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert
    [record] = records.records("agents/po/sessions.jsonl")
    assert (record.kind, record.fields["session_id"], record.fields["agent_id"]) == (
        "session.started",
        new,
        "po",
    )
    assert record.fields["resumed"] is False
    assert (record.fields["cwd"], record.fields["model"]) == (CWD, "sonnet")
    assert record.request_id == f"runner:session:{new}:clear"


def test_should_reset_the_turn_state_and_keep_the_outcome_mark_when_a_resumed_session_reports_its_start():
    # Arrange
    started = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    target, registry = _case(
        sessions=[
            make_session(
                "po",
                Role.PO,
                SESSION,
                1001,
                marker="n-1",
                turn_blocks=7,
                last_stop_at=started,
                last_outcome_at=started,
            )
        ]
    )
    params = {**PARAMS, "source": "resume"}

    # Act
    target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert
    [saved] = registry.saved
    assert (saved.turn_blocks, saved.last_stop_at, saved.last_outcome_at) == (0, NOW, started)


def test_should_keep_an_item_settled_when_a_resume_reports_its_start():
    # Arrange: the owner answered with a GitHub write before the resume, so its mark is after the ack.
    answered = datetime(2026, 11, 2, 9, 30, tzinfo=UTC)
    target, registry = _case(
        sessions=[make_session("po", Role.PO, SESSION, 1001, marker="n-1", last_outcome_at=answered)]
    )
    item = Record.create(
        "runner",
        "inbox.item",
        "item:1",
        {"to": "po", "item": "message", "ref": "pr:7", "summary": "Open the PR"},
        datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
    )
    ack = Record.create(
        "po", "inbox.acked", "ack:1", {"items": [item.id]}, datetime(2026, 11, 2, 9, 10, tzinfo=UTC)
    )
    params = {**PARAMS, "source": "resume"}

    # Act
    target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert: the resume kept the mark, so the acked item opens no row and rings nobody.
    [saved] = registry.saved
    rows = open_obligations({"agents/po/inbox.jsonl": [item, ack]}, (saved,), TimeoutSettings(), NOW)
    assert [row.key for row in rows if row.key.startswith("item:")] == []


def test_should_keep_the_turn_state_when_a_compaction_reports_the_session():
    # Arrange
    started = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    target, registry = _case(
        sessions=[
            make_session("po", Role.PO, SESSION, 1001, marker="n-1", turn_blocks=7, last_stop_at=started)
        ]
    )
    params = {**PARAMS, "source": "compact"}

    # Act
    target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert
    [saved] = registry.saved
    assert (saved.turn_blocks, saved.last_stop_at) == (7, started)


def test_should_refuse_with_cf207_when_a_clear_report_carries_another_marker():
    # Arrange
    target, registry = _case(marker="n-2")
    params = {**PARAMS, "session_id": "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e", "source": "clear"}

    # Act
    act = lambda: target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
    assert registry.saved == []


@pytest.mark.parametrize(
    ("marker", "caller"),
    [
        ("n-2", CALLER),
        ("n-1", Caller("po", Role.PO, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")),
        ("n-1", Caller()),
    ],
    ids=["wrong-marker", "another-session", "unbound-caller"],
)
def test_should_refuse_with_cf207_and_save_nothing_when_the_report_does_not_match(marker, caller):
    # Arrange
    target, registry = _case(marker=marker)

    # Act
    act = lambda: target.execute(RegisterSessionStartRequest.from_params(PARAMS, caller))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
    assert registry.saved == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"session_id": ""}, "missing session_id"),
        ({"source": "teleport"}, "unknown source"),
        ({"cwd": None}, "missing"),
        ({"marker": None}, "missing"),
        ({"pid": 0}, "pid is not a process id"),
        ({"pid": "48221"}, "pid is not a process id"),
    ],
    ids=["no-session", "unknown-source", "no-cwd", "no-marker", "pid-zero", "pid-text"],
)
def test_should_refuse_with_cf101_when_the_report_breaks_the_contract(change, message):
    # Arrange
    params = PARAMS | change

    # Act
    act = lambda: RegisterSessionStartRequest.from_params(params, CALLER)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert message in raised.value.message


def test_should_save_the_messaging_token_with_the_socket_when_the_report_carries_one():
    # Arrange
    target, registry = _case()

    # Act
    target.execute(RegisterSessionStartRequest.from_params({**PARAMS, "messaging_token": "tok-1"}, CALLER))

    # Assert
    [saved] = registry.saved
    assert (saved.messaging_socket, saved.messaging_token) == (SOCKET, "tok-1")


def test_should_move_to_the_restore_step_when_the_report_names_a_compaction():
    # Arrange
    target, _, states = _compaction_case(checkpoints=[_checkpoint()])
    params = {**PARAMS, "source": "compact"}

    # Act
    target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert
    [saved] = states.saves
    assert (saved.phase, saved.last_checkpoint_id) == (CompactionPhase.RESTORE_SENT, CHECKPOINT)
    assert saved.written_at == NOW


def test_should_name_the_latest_checkpoint_when_a_compaction_moved_the_step():
    # Arrange
    older = "0199a6f0-0700-7000-8000-000000000700"
    target, _, states = _compaction_case(
        checkpoints=[_checkpoint(older), _checkpoint()],
        states=[
            CompactionState(
                session_id=SESSION,
                phase=CompactionPhase.COMPACT_SENT,
                checkpoint_due=True,
                written_at=NOW,
                last_checkpoint_id=older,
            )
        ],
    )

    # Act
    target.execute(RegisterSessionStartRequest.from_params({**PARAMS, "source": "compact"}, CALLER))

    # Assert
    saved = states.states[SESSION]
    assert (saved.phase, saved.last_checkpoint_id, saved.checkpoint_due) == (
        CompactionPhase.RESTORE_SENT,
        CHECKPOINT,
        False,
    )


def test_should_move_no_step_when_another_source_starts_the_session():
    # Arrange
    target, _, states = _compaction_case(checkpoints=[_checkpoint()])

    # Act
    target.execute(RegisterSessionStartRequest.from_params(PARAMS, CALLER))

    # Assert
    assert states.saves == []


def test_should_restore_from_the_diary_when_the_compaction_saved_no_checkpoint():
    # Arrange
    target, _, states = _compaction_case()

    # Act
    target.execute(RegisterSessionStartRequest.from_params({**PARAMS, "source": "compact"}, CALLER))

    # Assert
    [saved] = states.saves
    assert (saved.phase, saved.last_checkpoint_id) == (CompactionPhase.RESTORE_SENT, None)
