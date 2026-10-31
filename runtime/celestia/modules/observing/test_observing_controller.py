from datetime import UTC, datetime

import pytest

from celestia.modules.observing.observing_controller import ObservingController
from celestia.modules.observing.usecases.drain_spool_usecase import DrainSpoolUseCase
from celestia.modules.observing.usecases.fakes import FakeRecords, FakeSpool, alert_params
from celestia.modules.observing.usecases.record_alert_usecase import RecordAlertUseCase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
CALLER = Caller("review-lead", Role.REVIEW_LEAD, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")


def _target(records=None):
    records = records or FakeRecords()
    record_alert = RecordAlertUseCase(records, lambda: True, lambda: NOW)
    return ObservingController(record_alert, DrainSpoolUseCase(FakeSpool(), record_alert)), records


def test_should_write_one_guard_alert_when_a_session_calls_hook_alert():
    # Arrange
    target, records = _target()

    # Act
    response = target.hook_alert(CALLER, alert_params())

    # Assert
    assert response.status is ErrorCode.OK.status
    assert response.data == {"recorded": 1, "kind": "guard.alert", "ids": [records.appended[0][1].id]}


def test_should_attribute_the_alert_to_the_bound_caller_when_the_params_name_other_ids():
    # Arrange
    target, records = _target()

    # Act
    target.hook_alert(CALLER, alert_params(agent_id="po", session_id="6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"))

    # Assert
    assert records.appended[0][1].fields["agent_id"] == "review-lead"
    assert records.appended[0][1].fields["session_id"] == CALLER.session_id


def test_should_replay_the_spool_when_the_runner_starts():
    # Arrange
    records = FakeRecords()
    record_alert = RecordAlertUseCase(records, lambda: True, lambda: NOW)
    spool = FakeSpool([{"method": "hook.alert", "params": alert_params()}])
    target = ObservingController(record_alert, DrainSpoolUseCase(spool, record_alert))

    # Act
    presenter = target.drain_spool()

    # Assert
    assert (len(records.appended), len(presenter.ids)) == (1, 1)


def test_should_refuse_a_guard_alert_from_the_user():
    # Arrange
    target, records = _target()

    # Act
    act = lambda: target.hook_alert(Caller(), alert_params())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
    assert records.appended == []
