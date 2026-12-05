from datetime import UTC, datetime

import pytest

from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.observing.observing_controller import ObservingController
from celestia.modules.observing.usecases.drain_spool_usecase import DrainSpoolUseCase
from celestia.modules.observing.usecases.fakes import (
    FakeConfig,
    FakeHealth,
    FakeRecords,
    FakeRegistry,
    FakeSpool,
    alert_params,
)
from celestia.modules.observing.usecases.record_alert_usecase import RecordAlertUseCase
from celestia.modules.observing.usecases.record_sent_message_usecase import RecordSentMessageUseCase
from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
CALLER = Caller("review-lead", Role.REVIEW_LEAD, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")
TERM_SET = TermSet("teyvat", "Name this Domain.", {"delivery-manager": "Domain Keeper"})
MESSAGE = {
    "session_id": CALLER.session_id,
    "to": "Domain Keeper",
    "text": "PR 42 is ready",
}


def _target(records=None):
    records = records or FakeRecords()
    record_alert = RecordAlertUseCase(records, lambda: True, FakeBus(), FakeRegistry(), now=lambda: NOW)
    record_sent_message = RecordSentMessageUseCase(
        records,
        FakeConfig(TERM_SET),
        FakeHealth(),
        FakeRegistry(),
        FakeBus(),
        now=lambda: NOW,
        new_request_id=lambda: "abc",
    )
    return (
        ObservingController(
            record_alert,
            record_sent_message,
            DrainSpoolUseCase(FakeSpool(), record_alert, FakeRegistry()),
        ),
        records,
    )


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


def test_should_write_the_dm_message_from_the_bound_sender_when_the_session_reports_a_send():
    # Arrange
    target, records = _target()

    # Act
    response = target.hook_message_sent(CALLER, MESSAGE)

    # Assert
    [(path, record)] = [(p, r) for p, r in records.appended if p.startswith("channels/")]
    assert path == "channels/dm-delivery-manager-review-lead.jsonl"
    assert (record.fields["from"], record.fields["to"]) == ("review-lead", ["delivery-manager"])
    assert response.data == {"recorded": 1, "kind": "channel.message", "ids": [record.id]}
    [item] = [r for p, r in records.appended if p == "agents/delivery-manager/inbox.jsonl"]
    assert (item.fields["item"], item.fields["ref"]) == ("message", record.id)


def test_should_refuse_a_report_that_names_another_session_when_the_caller_is_bound():
    # Arrange
    target, records = _target()

    # Act
    act = lambda: target.hook_message_sent(
        CALLER, MESSAGE | {"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"}
    )

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
    assert records.appended == []


def test_should_refuse_a_message_report_from_the_user():
    # Arrange
    target, records = _target()

    # Act
    act = lambda: target.hook_message_sent(Caller(), MESSAGE)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
    assert records.appended == []


def test_should_replay_the_spool_when_the_runner_starts():
    # Arrange
    records = FakeRecords()
    record_alert = RecordAlertUseCase(records, lambda: True, FakeBus(), FakeRegistry(), now=lambda: NOW)
    spool = FakeSpool([{"method": "hook.alert", "params": alert_params()}])
    target = ObservingController(
        record_alert,
        RecordSentMessageUseCase(
            records, FakeConfig(TERM_SET), FakeHealth(), FakeRegistry(), FakeBus(), now=lambda: NOW
        ),
        DrainSpoolUseCase(spool, record_alert, FakeRegistry()),
    )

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
