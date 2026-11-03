from datetime import UTC, datetime

import pytest

from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.observing.models.requests.record_alert_request import RecordAlertRequest
from celestia.modules.observing.usecases.fakes import FakeRecords, FakeRegistry, alert_params
from celestia.modules.observing.usecases.record_alert_usecase import RecordAlertUseCase
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"


def _target(records=None, ready=True, bus=None, registry=None):
    records = records or FakeRecords()
    bus = bus or FakeBus()
    registry = registry or FakeRegistry()
    return RecordAlertUseCase(records, lambda: ready, bus, registry, now=lambda: NOW), records, bus, registry


def test_should_append_one_guard_alert_when_a_hook_reports_it():
    # Arrange
    target, records, _, _ = _target()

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
    target, records, _, _ = _target()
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
    target, records, _, _ = _target(ready=False)

    # Act
    act = lambda: target.execute(RecordAlertRequest.from_params(alert_params()))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RUNNER_UNAVAILABLE
    assert records.appended == []


def test_should_flag_the_session_and_wake_the_delivery_manager_when_a_holdout_read_is_reported():
    # Arrange
    entry = make_session("lab-1-dev", Role.DEV, SESSION, 48211)
    target, records, bus, registry = _target(registry=FakeRegistry([entry]))

    # Act
    target.execute(
        RecordAlertRequest.from_params(alert_params(rule="holdout-read", tool="Bash", target="cat"))
    )

    # Assert
    [flagged] = registry.sessions()
    assert flagged.holdout_read is True
    assert bus.commands == [WakeAgentCommand("delivery-manager", "notice")]
    [alert, item] = [record for _, record in records.appended]
    assert (alert.kind, item.kind) == ("guard.alert", "inbox.item")
    assert item.fields == {
        "to": "delivery-manager",
        "item": "notice",
        "ref": alert.id,
        "summary": "holdout-read: Bash",
    }


HOLDOUT = ".ai-aftifacts/planning-artifacts/holdouts/HS-07.md"


def test_should_record_the_alert_and_wake_without_flagging_when_a_scan_only_reached_the_holdouts():
    # Arrange
    entry = make_session("review-lead", Role.REVIEW_LEAD, SESSION, 48211)
    target, records, bus, registry = _target(registry=FakeRegistry([entry]))

    # Act
    target.execute(RecordAlertRequest.from_params(alert_params(rule="holdout-read", tool="Grep", target=".")))

    # Assert
    assert registry.sessions()[0].holdout_read is False
    assert bus.commands == [WakeAgentCommand("delivery-manager", "notice")]
    [alert, item] = [record for _, record in records.appended]
    assert (alert.kind, item.kind) == ("guard.alert", "inbox.item")


def test_should_flag_the_session_when_a_read_names_the_holdout_folder():
    # Arrange
    entry = make_session("lab-1-dev", Role.DEV, SESSION, 48211)
    target, _, _, registry = _target(registry=FakeRegistry([entry]))

    # Act
    target.execute(
        RecordAlertRequest.from_params(alert_params(rule="holdout-read", tool="Read", target=HOLDOUT))
    )

    # Assert
    assert registry.sessions()[0].holdout_read is True


def test_should_name_the_rule_and_the_tool_when_the_target_looks_like_holdout_text():
    # Arrange
    entry = make_session("lab-1-dev", Role.DEV, SESSION, 48211)
    target, records, _, _ = _target(registry=FakeRegistry([entry]))

    # Act
    target.execute(
        RecordAlertRequest.from_params(
            alert_params(rule="holdout-read", tool="Grep", target="holdouts/HS-07.md")
        )
    )

    # Assert
    [_, item] = [record for _, record in records.appended]
    assert item.fields["summary"] == "holdout-read: Grep"


def test_should_flag_and_wake_nothing_when_another_rule_is_reported():
    # Arrange
    entry = make_session("lab-1-dev", Role.DEV, SESSION, 48211)
    target, _, bus, registry = _target(registry=FakeRegistry([entry]))

    # Act
    target.execute(RecordAlertRequest.from_params(alert_params()))

    # Assert
    assert (registry.sessions()[0].holdout_read, bus.commands) == (False, [])


def test_should_keep_the_record_and_the_flag_when_the_wake_is_refused():
    # Arrange
    entry = make_session("lab-1-dev", Role.DEV, SESSION, 48211)
    bus = FakeBus()
    bus.failures = [FactoryError(ErrorCode.SESSION_RUNNING, "no live session to wake")]
    target, records, _, registry = _target(bus=bus, registry=FakeRegistry([entry]))

    # Act
    presenter = target.execute(
        RecordAlertRequest.from_params(alert_params(rule="holdout-read", tool="Bash", target="cat"))
    )

    # Assert
    assert (presenter.kind, len(records.appended)) == ("guard.alert", 2)
    assert registry.sessions()[0].holdout_read is True


def test_should_keep_the_record_and_wake_anyway_when_the_session_is_not_registered():
    # Arrange
    target, records, bus, registry = _target()

    # Act
    target.execute(
        RecordAlertRequest.from_params(alert_params(rule="holdout-read", tool="Bash", target="cat"))
    )

    # Assert
    assert (len(records.appended), registry.sessions(), bus.commands) == (
        2,
        [],
        [WakeAgentCommand("delivery-manager", "notice")],
    )
