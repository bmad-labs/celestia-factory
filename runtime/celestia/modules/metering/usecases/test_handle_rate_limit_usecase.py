from datetime import UTC, datetime, timedelta

from celestia.modules.auth.usecases.fakes import FakeAuth
from celestia.modules.control.commands.pause_factory_command import PauseFactoryCommand
from celestia.modules.control.usecases.fakes import FakeBus, FakeConfig, FakeHealth, FakeSnapshots
from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.help.usecases.fakes import escalation_body, machine_words
from celestia.modules.metering.models.requests.handle_rate_limit_request import HandleRateLimitRequest
from celestia.modules.metering.usecases.fakes import FakeMeters
from celestia.modules.metering.usecases.handle_rate_limit_usecase import (
    BUDGET,
    LOGIN_DEFAULT,
    LOGIN_KEEP,
    LOGIN_OPTION,
    LOGIN_QUESTION,
    LOGIN_RECOMMENDATION,
    OUTAGE_KEY,
    REASON,
    REASON_LOGIN,
    SCOPE,
    SCOPE_LOGIN,
    HandleRateLimitUseCase,
)
from celestia.shared.domain.entities.meter import MeterReading, RateWindow
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 12, 30, tzinfo=UTC)
RESET = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)
LATER = datetime(2026, 11, 6, tzinfo=UTC)
PIN = "2.1.308"


def _reading(five_reset=RESET, seven_reset=LATER):
    return MeterReading(
        session_id="6f1c2d3e",
        cost_usd=1.0,
        written_at=NOW,
        five_hour=RateWindow(100.0, five_reset),
        seven_day=RateWindow(20.0, seven_reset),
    )


def _config(line=80.0):
    class Factory:
        budget_usd_per_day = line
        claude_code_version = PIN

    class Config:
        factory = Factory()

    return FakeConfig(Config())


def _target(readings=(), snapshots=None, bus=None, auth=None, health=None, now=NOW):
    return HandleRateLimitUseCase(
        bus or FakeBus(),
        FakeMeters(readings),
        snapshots or FakeSnapshots(),
        _config(),
        auth or FakeAuth(logged_in=False),
        health or FakeHealth(),
        now=lambda: now,
    )


def _request(**changes):
    params = {"session_id": "6f1c2d3e", "error": "rate_limit"}
    params.update(changes)
    return HandleRateLimitRequest.from_params(params)


def test_should_pause_with_the_rate_limit_words_when_the_failure_is_a_rate_limit():
    # Arrange
    bus = FakeBus()
    target = _target([_reading()], bus=bus)

    # Act
    result = target.execute(_request())

    # Assert
    assert [command.scope for command in bus.commands] == [SCOPE]
    assert bus.commands[0].reason == REASON
    assert result.guard == "rate-limited"


def test_should_record_the_earliest_reset_of_the_meter_readings_when_the_hook_names_none():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading()], snapshots=snapshots)

    # Act
    target.execute(_request())

    # Assert
    assert snapshots.documents[BUDGET]["guard"] == "rate-limited"
    assert snapshots.documents[BUDGET]["rate_limited_until"] == "2026-11-02T14:00:00Z"


def test_should_take_the_reset_the_hook_names_when_it_names_one():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading()], snapshots=snapshots)

    # Act
    target.execute(_request(resets_at="2026-11-02T12:00:00Z"))

    # Assert
    assert snapshots.documents[BUDGET]["rate_limited_until"] == "2026-11-02T12:00:00Z"


def test_should_record_no_wait_end_when_no_reset_is_known():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([], snapshots=snapshots)

    # Act
    target.execute(_request())

    # Assert
    assert snapshots.documents[BUDGET]["guard"] == "rate-limited"
    assert "rate_limited_until" not in snapshots.documents[BUDGET]


def test_should_ignore_a_window_whose_reset_is_already_past_when_the_wait_ends():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading(five_reset=NOW - timedelta(minutes=1))], snapshots=snapshots)

    # Act
    target.execute(_request())

    # Assert
    assert snapshots.documents[BUDGET]["rate_limited_until"] == "2026-11-06T00:00:00Z"


def test_should_pause_nothing_when_the_turn_failed_for_another_reason():
    # Arrange
    bus = FakeBus()
    snapshots = FakeSnapshots()
    target = _target([_reading()], snapshots=snapshots, bus=bus)

    # Act
    result = target.execute(_request(error="overloaded"))

    # Assert
    assert bus.commands == []
    assert snapshots.documents == {}
    assert result.guard == "normal"


def test_should_pause_without_a_recorded_end_when_the_budget_cannot_be_read():
    # Arrange
    from celestia.utils.error_codes import ErrorCode
    from celestia.utils.factory_error import FactoryError

    bus = FakeBus()
    snapshots = FakeSnapshots()
    target = HandleRateLimitUseCase(
        bus,
        FakeMeters([_reading()]),
        snapshots,
        FakeConfig(error=FactoryError(ErrorCode.CONFIG_MISSING)),
        FakeAuth(logged_in=False),
        FakeHealth(),
        now=lambda: NOW,
    )

    # Act
    target.execute(_request())

    # Assert
    assert [command.scope for command in bus.commands] == [SCOPE]
    assert snapshots.documents == {}


def _login_problem(since=NOW):
    return HealthProblem("claude-login", REASON_LOGIN, since)


def _paused_document(reason=REASON_LOGIN, paused_at="2026-11-02T09:12:00Z"):
    return {
        "paused": True,
        "holds": [],
        "paused_at": paused_at,
        "pause_reason": reason,
    }


def test_should_pause_and_escalate_when_session_626137ce_fails_authentication_and_auth_status_is_logged_out():
    # Arrange
    bus = FakeBus()
    health = FakeHealth()
    target = _target(bus=bus, auth=FakeAuth(logged_in=False), health=health)

    # Act
    result = target.execute(_request(error="authentication_failed"))

    # Assert
    pauses = [command for command in bus.commands if isinstance(command, PauseFactoryCommand)]
    assert [(command.scope, command.reason) for command in pauses] == [(SCOPE_LOGIN, REASON_LOGIN)]
    [escalation] = [command for command in bus.commands if isinstance(command, OpenEscalationCommand)]
    assert escalation.agent_id == "runner"
    assert escalation.role is Role.OPERATIONS_DIRECTOR
    assert escalation.escalation_kind is EscalationKind.RESCUE
    assert escalation.request_id == f"{OUTAGE_KEY}2026-11-02T09:12"
    assert escalation.question == LOGIN_QUESTION
    assert escalation.options == (LOGIN_OPTION, LOGIN_KEEP)
    assert escalation.recommendation == LOGIN_RECOMMENDATION
    assert escalation.default == LOGIN_DEFAULT
    body = escalation_body(escalation, datetime(2026, 11, 2, 9, 0, tzinfo=UTC))
    assert machine_words(body) == []
    assert "authentication_failed" not in body.partition("<details>")[0]
    assert escalation.default_safe is True
    assert health.added == ["claude-login"]
    assert result.guard == "normal"


def test_should_only_log_when_authentication_failed_but_auth_status_is_logged_in():
    # Arrange
    bus = FakeBus()
    health = FakeHealth()
    auth = FakeAuth(logged_in=True)
    target = _target(bus=bus, auth=auth, health=health)

    # Act
    target.execute(_request(error="authentication_failed"))

    # Assert
    assert bus.commands == []
    assert health.added == []
    assert auth.pins == [PIN]


def test_should_pause_nothing_when_the_auth_status_does_not_read():
    # Arrange
    bus = FakeBus()
    health = FakeHealth()
    target = _target(bus=bus, auth=FakeAuth(error=FactoryError(ErrorCode.UNKNOWN)), health=health)

    # Act
    target.execute(_request(error="authentication_failed"))

    # Assert
    assert bus.commands == []
    assert health.added == []


def test_should_open_one_escalation_when_the_same_outage_fails_twenty_times():
    # Arrange
    bus = FakeBus()
    health = FakeHealth()
    since = NOW - timedelta(minutes=5)
    health.open["claude-login"] = _login_problem(since)
    snapshots = FakeSnapshots(
        {"control.json": _paused_document()},
    )
    target = _target(bus=bus, snapshots=snapshots, auth=FakeAuth(logged_in=False), health=health)

    # Act
    for _ in range(20):
        target.execute(_request(error="authentication_failed"))

    # Assert
    assert [command for command in bus.commands if isinstance(command, PauseFactoryCommand)] == []
    keys = {command.request_id for command in bus.commands if isinstance(command, OpenEscalationCommand)}
    assert keys == {f"{OUTAGE_KEY}2026-11-02T09:07"}
    assert set(health.added) == {"claude-login"}


def test_should_take_the_outage_start_from_the_health_problem_over_the_pause_time():
    # Arrange
    bus = FakeBus()
    health = FakeHealth()
    health.open["claude-login"] = _login_problem(NOW - timedelta(minutes=9))
    snapshots = FakeSnapshots({"control.json": _paused_document()})
    target = _target(bus=bus, snapshots=snapshots, auth=FakeAuth(logged_in=False), health=health)

    # Act
    target.execute(_request(error="authentication_failed"))

    # Assert
    [escalation] = [command for command in bus.commands if isinstance(command, OpenEscalationCommand)]
    assert escalation.request_id == f"{OUTAGE_KEY}2026-11-02T09:03"


def test_should_take_the_outage_start_from_the_pause_when_no_problem_is_open():
    # Arrange
    bus = FakeBus()
    health = FakeHealth()
    snapshots = FakeSnapshots({"control.json": _paused_document(paused_at="2026-11-02T09:05:00Z")})
    target = _target(bus=bus, snapshots=snapshots, auth=FakeAuth(logged_in=False), health=health)
    later = _target(
        bus=bus,
        snapshots=snapshots,
        auth=FakeAuth(logged_in=False),
        health=health,
        now=datetime(2026, 11, 2, 9, 40, tzinfo=UTC),
    )

    # Act
    target.execute(_request(error="authentication_failed"))
    later.execute(_request(error="authentication_failed"))

    # Assert
    keys = {command.request_id for command in bus.commands if isinstance(command, OpenEscalationCommand)}
    assert keys == {f"{OUTAGE_KEY}2026-11-02T09:05"}
    assert health.open["claude-login"].since == datetime(2026, 11, 2, 9, 5, tzinfo=UTC)


def test_should_relabel_a_plan_pause_to_the_login_when_the_login_is_lost():
    # Arrange
    bus = FakeBus()
    snapshots = FakeSnapshots({"control.json": _paused_document(reason=REASON)})
    target = _target(bus=bus, snapshots=snapshots, auth=FakeAuth(logged_in=False), health=FakeHealth())

    # Act
    target.execute(_request(error="authentication_failed"))

    # Assert
    [pause] = [command for command in bus.commands if isinstance(command, PauseFactoryCommand)]
    assert (pause.scope, pause.reason, pause.replace_existing) == (
        SCOPE_LOGIN,
        REASON_LOGIN,
        True,
    )


def test_should_write_one_claude_login_health_problem_when_the_login_is_lost():
    # Arrange
    health = FakeHealth()
    target = _target(auth=FakeAuth(logged_in=False), health=health)

    # Act
    target.execute(_request(error="authentication_failed"))

    # Assert
    assert health.added == ["claude-login"]
    assert health.open["claude-login"].message == REASON_LOGIN


def test_should_change_nothing_when_the_factory_is_paused_for_another_reason():
    # Arrange
    bus = FakeBus()
    health = FakeHealth()
    snapshots = FakeSnapshots({"control.json": _paused_document(reason="User asked")})
    target = _target(bus=bus, snapshots=snapshots, auth=FakeAuth(logged_in=False), health=health)

    # Act
    target.execute(_request(error="authentication_failed"))

    # Assert
    assert [command for command in bus.commands if isinstance(command, PauseFactoryCommand)] == []
    assert health.added == ["claude-login"]
    assert any(isinstance(command, OpenEscalationCommand) for command in bus.commands)


def test_should_send_no_pause_again_when_the_login_outage_already_paused():
    # Arrange
    bus = FakeBus()
    health = FakeHealth()
    health.open["claude-login"] = _login_problem()
    snapshots = FakeSnapshots({"control.json": _paused_document()})
    target = _target(bus=bus, snapshots=snapshots, auth=FakeAuth(logged_in=False), health=health)

    # Act
    target.execute(_request(error="authentication_failed"))

    # Assert
    assert [command for command in bus.commands if isinstance(command, PauseFactoryCommand)] == []


def test_should_pause_when_the_factory_runs_and_the_login_is_lost():
    # Arrange
    bus = FakeBus()
    snapshots = FakeSnapshots({"control.json": {"paused": False, "holds": []}})
    target = _target(bus=bus, snapshots=snapshots, auth=FakeAuth(logged_in=False), health=FakeHealth())

    # Act
    target.execute(_request(error="authentication_failed"))

    # Assert
    [pause] = [command for command in bus.commands if isinstance(command, PauseFactoryCommand)]
    assert (pause.scope, pause.reason) == (SCOPE_LOGIN, REASON_LOGIN)


def test_should_name_the_login_scope_and_reason_when_the_login_is_lost():
    # Arrange
    target = (SCOPE_LOGIN, REASON_LOGIN)

    # Act
    scope, reason = target

    # Assert
    assert (scope, reason) == (
        "claude-login",
        "Claude Code is not logged in; run `celestia login`.",
    )
