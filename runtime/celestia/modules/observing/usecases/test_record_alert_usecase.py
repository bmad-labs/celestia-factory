from datetime import UTC, datetime

import pytest

from celestia.modules.observing.models.requests.record_alert_request import RecordAlertRequest
from celestia.modules.observing.usecases.fakes import FakeRecords, alert_params
from celestia.modules.observing.usecases.record_alert_usecase import RecordAlertUseCase
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


def _target(records=None, ready=True):
    records = records or FakeRecords()
    return RecordAlertUseCase(records, lambda: ready, lambda: NOW), records


def test_should_append_one_guard_alert_when_a_hook_reports_it():
    # Arrange
    target, records = _target()

    # Act
    presenter = target.execute(RecordAlertRequest.from_params(alert_params()))

    # Assert
    [(path, record)] = records.appended
    assert (path, record.kind, record.agent) == ("alerts.jsonl", "guard.alert", "review-lead")
    assert record.request_id == "a" * 32
    assert record.fields == {
        "rule": "protected-path",
        "agent_id": "review-lead",
        "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
        "tool": "Write",
        "target": ".github/workflows/ci.yml",
    }
    assert (record.time, presenter.kind, presenter.ids) == (
        "2026-11-02T09:00:00.000Z",
        "guard.alert",
        (record.id,),
    )


def test_should_write_the_callers_ids_when_the_input_claims_others():
    # Arrange
    target, records = _target()
    request = RecordAlertRequest.from_params(
        alert_params(agent_id="po", session_id="1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")
    )

    # Act
    target.execute(request.under("review-lead", "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"))

    # Assert
    [(_, record)] = records.appended
    assert (record.fields["agent_id"], record.fields["session_id"]) == (
        "review-lead",
        "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    )


def test_should_name_the_missing_field_when_the_alert_is_incomplete():
    # Arrange
    params = alert_params()
    del params["target"]

    # Act
    act = lambda: RecordAlertRequest.from_params(params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert "missing target" in raised.value.message


def test_should_refuse_a_rule_that_alert_schema_does_not_list():
    # Arrange
    params = alert_params(rule="gh-writes")

    # Act
    act = lambda: RecordAlertRequest.from_params(params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message == "hook.alert: unknown rule 'gh-writes'"


def test_should_raise_cf601_and_write_nothing_when_the_state_worktree_is_not_ready():
    # Arrange
    target, records = _target(ready=False)

    # Act
    act = lambda: target.execute(RecordAlertRequest.from_params(alert_params()))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RUNNER_UNAVAILABLE
    assert records.appended == []
