from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from celestia.modules.control.models.requests.set_hold_request import SetHoldRequest
from celestia.modules.control.usecases.fakes import FakeConfig, FakeHealth, FakeRegistry, FakeSnapshots
from celestia.modules.control.usecases.set_hold_usecase import SetHoldUseCase
from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = make_session("review-lead", Role.REVIEW_LEAD, "s-review", 48211, display_name="Neuvillette")


def _target(config, snapshots=None, registry=None):
    return SetHoldUseCase(
        snapshots or FakeSnapshots(),
        registry or FakeRegistry([SESSION]),
        FakeConfig(config),
        FakeHealth(),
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
