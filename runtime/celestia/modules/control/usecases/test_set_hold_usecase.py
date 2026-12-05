from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from celestia.modules.control.models.requests.set_hold_request import SetHoldRequest
from celestia.modules.control.usecases.fakes import (
    FakeConfig,
    FakeHealth,
    FakeRecords,
    FakeRegistry,
    FakeSnapshots,
)
from celestia.modules.control.usecases.set_hold_usecase import SetHoldUseCase
from celestia.modules.sessions.usecases.fakes import FakeStops, FakeTmux
from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.shutdown import Shutdown
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = make_session("review-lead", Role.REVIEW_LEAD, "s-review", 48211, display_name="Neuvillette")
IDLE = make_session(
    "lab-1-dev",
    Role.DEV,
    "s-dev",
    48212,
    display_name="Albedo",
    status=SessionStatus.IDLE,
)


def _target(config, snapshots=None, registry=None, tmux=None, records=None, stop=None):
    return SetHoldUseCase(
        snapshots or FakeSnapshots(),
        registry or FakeRegistry([SESSION]),
        FakeConfig(config),
        FakeHealth(),
        tmux or FakeTmux(),
        records or FakeRecords(),
        stop or FakeStops(),
        now=lambda: NOW,
    )


def test_should_hold_the_fixed_id_when_the_user_names_it(config):
    # Arrange
    snapshots = FakeSnapshots()
    target = _target(config, snapshots)

    # Act
    result = target.execute(SetHoldRequest("review-lead", True))

    # Assert
    assert snapshots.documents["control.json"]["holds"] == ["review-lead"]
    assert result.to_data()["summary"].startswith("Neuvillette is on hold.")


def test_should_hold_the_same_agent_when_the_user_names_its_display_name(config):
    # Arrange
    snapshots = FakeSnapshots()
    target = _target(config, snapshots)

    # Act
    target.execute(SetHoldRequest("Neuvillette", True))

    # Assert
    assert snapshots.documents["control.json"]["holds"] == ["review-lead"]


def test_should_resolve_a_shared_agent_with_no_session_from_the_term_set(config):
    # Arrange
    snapshots = FakeSnapshots()
    target = _target(config, snapshots, FakeRegistry())

    # Act
    target.execute(SetHoldRequest("Nahida", True))

    # Assert
    assert snapshots.documents["control.json"]["holds"] == ["po"]


def test_should_resolve_the_name_when_the_term_set_entry_is_an_object():
    # Arrange
    term_set = TermSet(
        name="teyvat",
        lab_naming_prompt="Name this Domain.",
        names={"po": {"name": "Nahida", "pronouns": "she/her"}},
    )
    snapshots = FakeSnapshots()
    target = _target(SimpleNamespace(term_set=term_set), snapshots, FakeRegistry())

    # Act
    result = target.execute(SetHoldRequest("Nahida", True))

    # Assert
    assert snapshots.documents["control.json"]["holds"] == ["po"]
    assert result.to_data()["summary"].startswith("Nahida is on hold.")


def test_should_clear_the_hold_and_keep_the_others_when_off_is_asked(config):
    # Arrange
    snapshots = FakeSnapshots({"control.json": {"paused": False, "holds": ["review-lead", "po"]}})
    target = _target(config, snapshots)

    # Act
    result = target.execute(SetHoldRequest("Neuvillette", False))

    # Assert
    assert snapshots.documents["control.json"]["holds"] == ["po"]
    assert result.to_data()["summary"].startswith("Neuvillette is released.")


def test_should_keep_the_pause_when_a_hold_is_set_on_a_paused_factory(config):
    # Arrange
    snapshots = FakeSnapshots({"control.json": {"paused": True, "holds": []}})
    target = _target(config, snapshots)

    # Act
    result = target.execute(SetHoldRequest("po", True))

    # Assert
    assert snapshots.documents["control.json"]["paused"] is True
    assert result.to_data()["state"] == "paused"


def test_should_keep_cf608_when_the_term_set_does_not_load():
    # Arrange
    message = "term-sets/teyvat.toml: names.po: the display name must be a string"
    target = SetHoldUseCase(
        FakeSnapshots(),
        FakeRegistry(),
        FakeConfig(error=FactoryError(ErrorCode.CONFIG_INVALID, message)),
        FakeHealth(),
        FakeTmux(),
        FakeRecords(),
        FakeStops(),
        now=lambda: NOW,
    )

    # Act
    act = lambda: target.execute(SetHoldRequest("Nahida", True))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert (raised.value.error_code, raised.value.message) == (ErrorCode.CONFIG_INVALID, message)


def test_should_raise_cf102_when_no_agent_has_that_id_or_name(config):
    # Arrange
    target = _target(config)

    # Act
    act = lambda: target.execute(SetHoldRequest("nobody", True))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_clear_the_draft_and_record_the_text_when_the_agent_is_idle(config):
    # Arrange
    records = FakeRecords()
    tmux = FakeTmux(prompt="❯ delete the old plan branches and push --force")
    target = _target(config, registry=FakeRegistry([IDLE]), tmux=tmux, records=records)

    # Act
    result = target.execute(SetHoldRequest("lab-1-dev", None, clear_draft=True))

    # Assert
    assert tmux.keys_pressed == [("@1", "Escape")]
    assert tmux.clears == 1
    [(path, record)] = records.appended
    assert path == inbox_log("lab-1-dev")
    assert record.kind == "hold.draft-cleared"
    assert record.request_id == "runner:hold:draft-cleared:lab-1-dev:2026-11-02T09:00:00"
    assert record.fields == {
        "agent_id": "lab-1-dev",
        "session_id": "s-dev",
        "text": "delete the old plan branches and push --force",
    }
    assert result.to_data()["summary"].startswith("Albedo's draft was cleared")


def test_should_refuse_cf302_when_the_agent_is_not_idle(config):
    # Arrange
    busy = make_session("lab-1-dev", Role.DEV, "s-dev", 48212, status=SessionStatus.BUSY)
    tmux = FakeTmux(prompt="❯ delete everything")
    target = _target(config, registry=FakeRegistry([busy]), tmux=tmux)

    # Act
    act = lambda: target.execute(SetHoldRequest("lab-1-dev", None, clear_draft=True))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID
    assert tmux.keys_pressed == []


def test_should_refuse_cf302_when_a_stop_is_in_flight(config):
    # Arrange
    records = FakeRecords()
    tmux = FakeTmux(prompt="❯ delete everything")
    target = _target(
        config,
        registry=FakeRegistry([IDLE]),
        tmux=tmux,
        records=records,
        stop=FakeStops(Shutdown(stopping=True, started_at=NOW)),
    )

    # Act
    act = lambda: target.execute(SetHoldRequest("lab-1-dev", None, clear_draft=True))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID
    assert tmux.keys_pressed == []
    assert records.appended == []


def test_should_refuse_cf302_and_send_no_key_when_the_pane_is_in_copy_mode(config):
    # Arrange
    records = FakeRecords()
    tmux = FakeTmux(prompt="❯ delete everything", mode=True)
    target = _target(config, registry=FakeRegistry([IDLE]), tmux=tmux, records=records)

    # Act
    act = lambda: target.execute(SetHoldRequest("lab-1-dev", None, clear_draft=True))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID
    assert tmux.keys_pressed == []
    assert records.appended == []


def test_should_refuse_cf302_and_send_no_key_when_no_prompt_line_is_read(config):
    # Arrange
    records = FakeRecords()
    tmux = FakeTmux(prompt="the prompt scrolled away")
    target = _target(config, registry=FakeRegistry([IDLE]), tmux=tmux, records=records)

    # Act
    act = lambda: target.execute(SetHoldRequest("lab-1-dev", None, clear_draft=True))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID
    assert tmux.keys_pressed == []
    assert records.appended == []


def test_should_send_no_key_when_the_record_cannot_be_written(config):
    # Arrange
    tmux = FakeTmux(prompt="❯ delete everything")
    records = FakeRecords(error=FactoryError(ErrorCode.STATE_MOVE_INVALID, "the log is locked"))
    target = _target(config, registry=FakeRegistry([IDLE]), tmux=tmux, records=records)

    # Act
    act = lambda: target.execute(SetHoldRequest("lab-1-dev", None, clear_draft=True))

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert tmux.keys_pressed == []
    assert tmux.clears == 0


def test_should_write_one_record_when_the_same_clear_is_asked_twice(config):
    # Arrange
    records = FakeRecords()
    tmux = FakeTmux(prompt="❯ delete everything")
    target = _target(config, registry=FakeRegistry([IDLE]), tmux=tmux, records=records)

    # Act
    target.execute(SetHoldRequest("lab-1-dev", None, clear_draft=True))
    target.execute(SetHoldRequest("lab-1-dev", None, clear_draft=True))

    # Assert
    assert len(records.appended) == 1
    assert len(records.records(inbox_log("lab-1-dev"))) == 1
    assert tmux.keys_pressed == [("@1", "Escape")]
    assert tmux.clears == 1


def test_should_keep_the_hold_flag_when_clear_draft_is_asked_alone(config):
    # Arrange
    snapshots = FakeSnapshots({"control.json": {"paused": False, "holds": ["lab-1-dev"]}})
    target = _target(
        config,
        snapshots=snapshots,
        registry=FakeRegistry([IDLE]),
        tmux=FakeTmux(prompt="❯ delete everything"),
    )

    # Act
    target.execute(SetHoldRequest("lab-1-dev", None, clear_draft=True))

    # Assert
    assert snapshots.documents["control.json"]["holds"] == ["lab-1-dev"]


def test_should_refuse_cf302_when_neither_hold_nor_clear_draft_is_given():
    # Arrange
    params = {"agent_id": "lab-1-dev"}

    # Act
    act = lambda: SetHoldRequest.from_params(params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID


def test_should_refuse_cf101_when_hold_is_null():
    # Arrange
    params = {"agent_id": "lab-1-dev", "hold": None}

    # Act
    act = lambda: SetHoldRequest.from_params(params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID


def test_should_refuse_cf102_when_clear_draft_names_an_agent_with_no_session(config):
    # Arrange
    tmux = FakeTmux(prompt="❯ delete everything")
    target = _target(config, registry=FakeRegistry(), tmux=tmux)

    # Act
    act = lambda: target.execute(SetHoldRequest("lab-7-dev", None, clear_draft=True))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RECORD_UNKNOWN
    assert tmux.keys_pressed == []
