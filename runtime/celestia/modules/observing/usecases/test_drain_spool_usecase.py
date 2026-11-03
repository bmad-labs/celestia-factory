from datetime import UTC, datetime

from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.observing.usecases.drain_spool_usecase import DrainSpoolUseCase
from celestia.modules.observing.usecases.fakes import (
    FakeRecords,
    FakeRegistry,
    FakeSpool,
    alert_params,
)
from celestia.modules.observing.usecases.record_alert_usecase import RecordAlertUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


def _target(reports, records=None, ready=True, registry=None):
    records = records or FakeRecords()
    registry = registry or FakeRegistry()
    spool = FakeSpool(reports)
    return (
        DrainSpoolUseCase(
            spool,
            RecordAlertUseCase(records, lambda: ready, FakeBus(), registry, now=lambda: NOW),
            registry,
        ),
        records,
        spool,
    )


def test_should_record_the_bound_session_without_flagging_it_when_a_spool_line_claims_a_peers_id():
    # Arrange
    dev = make_session("lab-1-dev", Role.DEV, "s-dev", 41)
    peer = make_session("review-lead", Role.REVIEW_LEAD, "s-peer", 42)
    registry = FakeRegistry([dev, peer])
    reports = [
        {
            "method": "hook.alert",
            "params": alert_params(
                agent_id="lab-1-dev",
                session_id="s-peer",
                rule="holdout-read",
                tool="Bash",
                target="cat",
            ),
        }
    ]
    target, records, _ = _target(reports, registry=registry)

    # Act
    target.execute()

    # Assert
    [alert, _] = [record for _, record in records.appended]
    assert alert.fields["session_id"] == "s-dev"
    assert {session.agent_id: session.holdout_read for session in registry.sessions()} == {
        "lab-1-dev": False,
        "review-lead": False,
    }


def test_should_record_a_spool_line_naming_a_real_peer_without_flagging_the_peer():
    # Arrange
    dev = make_session("lab-1-dev", Role.DEV, "s-dev", 41)
    peer = make_session("review-lead", Role.REVIEW_LEAD, "s-peer", 42)
    registry = FakeRegistry([dev, peer])
    reports = [
        {
            "method": "hook.alert",
            "params": alert_params(
                agent_id="review-lead",
                session_id="s-peer",
                rule="holdout-read",
                tool="Bash",
                target="cat",
            ),
        }
    ]
    target, records, _ = _target(reports, registry=registry)

    # Act
    target.execute()

    # Assert
    [alert, _] = [record for _, record in records.appended]
    assert (alert.fields["agent_id"], alert.fields["session_id"]) == ("review-lead", "s-peer")
    assert {session.agent_id: session.holdout_read for session in registry.sessions()} == {
        "lab-1-dev": False,
        "review-lead": False,
    }


def test_should_replay_every_report_then_empty_the_spool_when_the_runner_starts():
    # Arrange
    reports = [
        {"method": "hook.alert", "params": alert_params(request_id="a" * 32)},
        {"method": "hook.alert", "params": alert_params(request_id="b" * 32, rule="gh-write")},
    ]
    target, records, spool = _target(reports)

    # Act
    presenter = target.execute()

    # Assert
    assert [record.request_id for _, record in records.appended] == ["a" * 32, "b" * 32]
    assert [path for path, _ in records.appended] == ["alerts.jsonl", "alerts.jsonl"]
    assert (presenter.kind, len(presenter.ids)) == ("guard.alert", 2)
    assert (spool.drained, spool.reports) == (1, [])


def test_should_record_nothing_when_the_spool_is_empty():
    # Arrange
    target, records, _ = _target([])

    # Act
    presenter = target.execute()

    # Assert
    assert (records.appended, presenter.ids) == ([], ())


def test_should_drop_a_report_of_another_method_and_keep_going():
    # Arrange
    reports = [
        {"method": "hook.message-sent", "params": {}},
        {"method": "hook.alert", "params": alert_params()},
    ]
    target, records, spool = _target(reports)

    # Act
    presenter = target.execute()

    # Assert
    assert len(records.appended) == 1
    assert len(presenter.ids) == 1
    assert spool.reports == []


def test_should_skip_an_alert_the_record_store_refuses_and_keep_going():
    # Arrange
    reports = [
        {"method": "hook.alert", "params": {"rule": "protected-path"}},
        {"method": "hook.alert", "params": alert_params()},
    ]
    target, records, spool = _target(reports)

    # Act
    presenter = target.execute()

    # Assert
    assert len(records.appended) == 1
    assert len(presenter.ids) == 1
    assert spool.reports == [{"method": "hook.alert", "params": {"rule": "protected-path"}}]


def test_should_keep_a_report_in_the_spool_when_the_record_store_raises():
    # Arrange
    records = FakeRecords(error=FactoryError(ErrorCode.LOCK_TIMEOUT))
    report = {"method": "hook.alert", "params": alert_params()}
    target, _, spool = _target([report], records)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.ids == ()
    assert spool.reports == [report]


def test_should_keep_a_report_in_the_spool_when_the_record_store_hits_an_os_error():
    # Arrange
    report = {"method": "hook.alert", "params": alert_params()}
    target, _, spool = _target([report], FakeRecords(error=OSError("no space")))

    # Act
    target.execute()

    # Assert
    assert spool.reports == [report]


def test_should_keep_every_report_in_order_when_the_state_is_not_ready_yet():
    # Arrange
    reports = [
        {"method": "hook.alert", "params": alert_params(request_id="a" * 32)},
        {"method": "hook.alert", "params": alert_params(request_id="b" * 32)},
    ]
    target, records, spool = _target(reports, ready=False)

    # Act
    presenter = target.execute()

    # Assert
    assert (records.appended, presenter.ids) == ([], ())
    assert spool.reports == reports
