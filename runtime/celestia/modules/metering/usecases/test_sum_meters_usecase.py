from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.auth.usecases.fakes import FakeAuth
from celestia.modules.control.commands.pause_factory_command import PauseFactoryCommand
from celestia.modules.control.commands.resume_factory_command import ResumeFactoryCommand
from celestia.modules.control.usecases.fakes import (
    FakeBus,
    FakeConfig,
    FakeHealth,
    FakeRegistry,
    FakeSnapshots,
)
from celestia.modules.help.usecases.close_escalation_usecase import CloseEscalationUseCase
from celestia.modules.help.usecases.fakes import FakeGitHub
from celestia.modules.metering.models.requests.sum_meters_request import SumMetersRequest
from celestia.modules.metering.usecases.fakes import FakeBaselines, FakeMeters
from celestia.modules.metering.usecases.handle_rate_limit_usecase import REASON as RATE_LIMIT_REASON
from celestia.modules.metering.usecases.handle_rate_limit_usecase import (
    REASON_LOGIN,
    SCOPE_LOGIN,
)
from celestia.modules.metering.usecases.handle_rate_limit_usecase import (
    SCOPE as RATE_LIMIT_SCOPE,
)
from celestia.modules.metering.usecases.sum_meters_usecase import (
    BUDGET,
    CONTROL,
    SumMetersUseCase,
)
from celestia.modules.sessions.usecases.fakes import FakeRecords
from celestia.shared.domain.entities.control import (
    LOGIN_RESUMED,
    LOGIN_RUNNING,
    LOGIN_STAYS_PAUSED,
    LOGIN_STAYS_PAUSED_PLAN,
)
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.meter import MeterBaseline, MeterReading, MeterState, RateWindow
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.budget_guard import BudgetGuard
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import ESCALATION_LOG
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 12, 30, tzinfo=UTC)
REPO = GitHubRepo("acme", "shop")
OPENED_AT = "2026-11-02T09:12"
ESCALATION_FIELDS = {
    "issue": 57,
    "escalation_kind": "rescue",
    "question": "The Factory's Claude Code login is gone. Run `celestia login`.",
    "context": "A turn ended with `authentication_failed`.",
    "options": ["I ran `celestia login`", "Leave the Factory paused"],
    "recommendation": "Run `celestia login`.",
    "default": "The Factory stays paused.",
    "default_safe": True,
    "deadline": "2026-11-03T09:12:00Z",
}


def _control_commands(bus):
    """The pause and resume commands of the meter pass, apart from the notices it rings."""
    return [
        command
        for command in bus.commands
        if isinstance(command, (PauseFactoryCommand, ResumeFactoryCommand))
    ]


RESET = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)
DEV = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
VALIDATOR = "7a2b3c4d-5e6f-4a7b-9c8d-0e1f2a3b4c5d"
LINE = 100.0


def _reading(session_id=DEV, cost_usd=3.41, age=timedelta(0), five_pct=None, seven_pct=None):
    return MeterReading(
        session_id=session_id,
        cost_usd=cost_usd,
        written_at=NOW - age,
        five_hour=RateWindow(five_pct, RESET) if five_pct is not None else None,
        seven_day=RateWindow(seven_pct, RESET + timedelta(days=4)) if seven_pct is not None else None,
    )


def _session(agent_id, role, session_id, display_name="Name"):
    return make_session(
        agent_id=agent_id, role=role, session_id=session_id, pid=48211, display_name=display_name
    )


def _budget_document(**changes):
    """A valid `budget.json` as the schema requires it, with the fields a test overrides."""
    document = {
        "day": "2026-11-02",
        "budget_usd": LINE,
        "spent_usd": 0.0,
        "by_role": {},
        "guard": "normal",
        "updated_at": "2026-11-02T09:12:00Z",
    }
    document.update(changes)
    return document


def _config(line=LINE):
    class Factory:
        budget_usd_per_day = line
        claude_code_version = "2.1.308"

    class Config:
        factory = Factory()

    return FakeConfig(Config())


def _target(
    readings=(),
    baselines=None,
    snapshots=None,
    records=None,
    bus=None,
    config=None,
    now=NOW,
    auth=None,
    health=None,
    close_escalation=None,
):
    records = records or FakeRecords()
    return SumMetersUseCase(
        FakeMeters(readings),
        baselines or FakeBaselines(),
        snapshots or FakeSnapshots(),
        config or _config(),
        FakeRegistry(
            [_session("lab-1-dev", Role.DEV, DEV), _session("lab-1-validator", Role.VALIDATOR, VALIDATOR)]
        ),
        records,
        bus or FakeBus(),
        auth or FakeAuth(logged_in=True),
        health or FakeHealth(),
        close_escalation or CloseEscalationUseCase(FakeGitHub(), records, REPO),
        now=lambda: now,
    )


def test_should_count_the_whole_cost_when_a_new_session_starts_today():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading(cost_usd=3.41)], snapshots=snapshots)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.spent_usd == 3.41
    assert snapshots.documents[BUDGET]["day"] == "2026-11-02"
    assert snapshots.documents[BUDGET]["budget_usd"] == LINE
    assert snapshots.documents[BUDGET]["spent_usd"] == 3.41
    assert snapshots.documents[BUDGET]["by_role"] == {"dev": 3.41}


def test_should_sum_each_role_when_two_sessions_work():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target(
        [_reading(cost_usd=3.41), _reading(session_id=VALIDATOR, cost_usd=12.08)], snapshots=snapshots
    )

    # Act
    target.execute(SumMetersRequest())

    # Assert
    assert snapshots.documents[BUDGET]["spent_usd"] == 15.49
    assert snapshots.documents[BUDGET]["by_role"] == {"dev": 3.41, "validator": 12.08}


@pytest.mark.parametrize(("configured", "expected"), [(120.0, 120.0), (40.0, 80.0)])
def test_should_take_only_a_raise_when_the_config_line_changes_mid_day(configured, expected):
    # Arrange
    snapshots = FakeSnapshots({BUDGET: _budget_document(budget_usd=80.0)})
    target = _target([_reading()], snapshots=snapshots, config=_config(configured))

    # Act
    target.execute(SumMetersRequest())

    # Assert
    assert snapshots.documents[BUDGET]["budget_usd"] == expected


def test_should_copy_the_config_line_when_the_stored_budget_is_from_another_day():
    # Arrange
    snapshots = FakeSnapshots({BUDGET: _budget_document(day="2026-11-01", budget_usd=80.0, spent_usd=70.0)})
    target = _target([_reading()], snapshots=snapshots, config=_config(120.0))

    # Act
    target.execute(SumMetersRequest())

    # Assert
    assert snapshots.documents[BUDGET]["budget_usd"] == 120.0
    assert snapshots.documents[BUDGET]["day"] == "2026-11-02"
    assert snapshots.documents[BUDGET]["spent_usd"] == 3.41


def test_should_add_zero_to_today_when_a_first_seen_session_has_a_reading_from_an_earlier_day():
    # Arrange
    old_session = "8b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e"
    records = FakeRecords()
    records.append(
        "labs/lab-2/agents/lab-2-dev/sessions.jsonl",
        Record.create(
            "runner",
            "session.started",
            f"runner:session:{old_session}:start",
            {"agent_id": "lab-2-dev", "session_id": old_session, "display_name": "Albedo"},
            NOW - timedelta(days=1),
        ),
    )
    baselines = FakeBaselines()
    snapshots = FakeSnapshots()
    readings = [
        _reading(session_id=old_session, cost_usd=104.83, age=timedelta(days=1)),
        _reading(cost_usd=0.76),
    ]
    target = _target(readings, baselines=baselines, snapshots=snapshots, records=records)

    # Act
    result = target.execute(SumMetersRequest())
    target.execute(SumMetersRequest())

    # Assert
    assert result.spent_usd == 0.76
    assert snapshots.documents[BUDGET]["spent_usd"] == 0.76
    assert snapshots.documents[BUDGET]["by_role"] == {"dev": 0.76}
    assert baselines.state.sessions[old_session].role == "dev"


def test_should_count_the_whole_cost_and_read_the_role_when_a_new_session_starts_today_unregistered():
    # Arrange
    new_session = "9c3d4e5f-6a7b-4c8d-9e0f-1a2b3c4d5e6f"
    records = FakeRecords()
    records.append(
        "agents/review-lead/sessions.jsonl",
        Record.create(
            "runner",
            "session.started",
            f"runner:session:{new_session}:start",
            {"agent_id": "review-lead", "session_id": new_session, "display_name": "Neuvillette"},
            NOW,
        ),
    )
    snapshots = FakeSnapshots()
    target = _target([_reading(session_id=new_session, cost_usd=2.5)], records=records, snapshots=snapshots)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.spent_usd == 2.5
    assert snapshots.documents[BUDGET]["by_role"] == {"review-lead": 2.5}


def test_should_start_the_day_at_the_current_reading_when_the_baseline_is_older_than_today():
    # Arrange
    baselines = FakeBaselines(MeterState("2026-11-01", {DEV: MeterBaseline(2.0, 0.0, "2026-11-01", "dev")}))
    snapshots = FakeSnapshots()
    target = _target([_reading(cost_usd=30.0)], baselines=baselines, snapshots=snapshots)

    # Act
    target.execute(SumMetersRequest())

    # Assert
    assert snapshots.documents[BUDGET]["spent_usd"] == 0.0
    assert baselines.state.day == "2026-11-02"
    assert baselines.state.sessions[DEV].baseline_usd == 30.0


def test_should_start_a_new_baseline_when_a_reading_drops_for_the_same_session(caplog):
    # Arrange
    baselines = FakeBaselines(MeterState("2026-11-02", {DEV: MeterBaseline(9.0, 5.0, "2026-11-02", "dev")}))
    snapshots = FakeSnapshots()
    target = _target([_reading(cost_usd=1.0)], baselines=baselines, snapshots=snapshots)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.spent_usd == 0.0
    assert baselines.state.sessions[DEV].baseline_usd == 1.0
    assert "the meter reading dropped" in caplog.text


def test_should_count_only_the_difference_when_the_reading_grows_for_the_same_session():
    # Arrange
    baselines = FakeBaselines(MeterState("2026-11-02", {DEV: MeterBaseline(5.0, 2.0, "2026-11-02", "dev")}))
    snapshots = FakeSnapshots()
    target = _target([_reading(cost_usd=9.0)], baselines=baselines, snapshots=snapshots)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.spent_usd == 7.0


def test_should_stop_the_claims_when_the_day_reaches_ninety_percent():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading(cost_usd=90.0)], snapshots=snapshots)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.guard == str(BudgetGuard.CLAIMS_STOPPED)
    assert snapshots.documents[BUDGET]["guard"] == "claims-stopped"


def test_should_stop_the_claims_when_a_plan_window_reaches_ninety_percent():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading(five_pct=90.0)], snapshots=snapshots)

    # Act
    target.execute(SumMetersRequest())

    # Assert
    assert snapshots.documents[BUDGET]["guard"] == "claims-stopped"
    assert snapshots.documents[BUDGET]["five_hour"] == {"used_pct": 90.0, "resets_at": "2026-11-02T14:00:00Z"}


def test_should_name_the_budget_when_the_daily_guard_stops_the_claims():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading(cost_usd=90.0)], snapshots=snapshots)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.guard == str(BudgetGuard.CLAIMS_STOPPED)
    assert snapshots.documents[BUDGET]["guard_reason"] == "budget"


def test_should_name_the_plan_when_a_window_stops_the_claims():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading(five_pct=90.0)], snapshots=snapshots)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.guard == str(BudgetGuard.CLAIMS_STOPPED)
    assert snapshots.documents[BUDGET]["guard_reason"] == "plan"


def test_should_answer_no_guard_reason_when_the_day_is_normal():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading(cost_usd=10.0)], snapshots=snapshots)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.guard == str(BudgetGuard.NORMAL)
    assert snapshots.documents[BUDGET]["guard_reason"] is None


def test_should_notice_every_agent_once_when_the_day_reaches_one_hundred_percent():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    target = _target([_reading(cost_usd=100.0)], records=records, bus=bus)

    # Act
    first = target.execute(SumMetersRequest())
    second = target.execute(SumMetersRequest())

    # Assert
    assert first.guard == str(BudgetGuard.STEPS_STOPPED)
    assert first.noticed == ("lab-1-dev", "lab-1-validator")
    assert second.noticed == ()
    notices = [
        record
        for record in records.records("labs/lab-1/agents/lab-1-dev/inbox.jsonl")
        if record.kind == "inbox.item"
    ]
    assert len(notices) == 1
    assert notices[0].fields["ref"] == "budget.json"
    assert notices[0].fields["item"] == "notice"
    assert [command.agent_id for command in bus.commands] == [
        "lab-1-dev",
        "lab-1-validator",
        "delivery-manager",
    ]


def test_should_ignore_a_stale_reading_for_the_plan_window_when_the_guards_are_decided():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target(
        [_reading(cost_usd=10.0, age=timedelta(minutes=5, seconds=1), five_pct=99.0)], snapshots=snapshots
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.guard == str(BudgetGuard.NORMAL)
    assert result.spent_usd == 10.0
    assert "five_hour" not in snapshots.documents[BUDGET]


def test_should_drop_a_stored_window_whose_reset_has_passed_when_no_fresh_reading_reports_one():
    # Arrange
    snapshots = FakeSnapshots(
        {
            BUDGET: _budget_document(
                five_hour={"used_pct": 99.0, "resets_at": "2026-11-02T08:00:00Z"},
                seven_day={"used_pct": 20.0, "resets_at": "2026-11-06T00:00:00Z"},
            )
        }
    )
    target = _target([_reading(cost_usd=1.0, age=timedelta(minutes=6))], snapshots=snapshots)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.guard == str(BudgetGuard.NORMAL)
    assert "five_hour" not in snapshots.documents[BUDGET]
    assert snapshots.documents[BUDGET]["seven_day"]["used_pct"] == 20.0


def test_should_keep_the_last_window_when_the_status_line_reports_none_this_time():
    # Arrange
    snapshots = FakeSnapshots(
        {BUDGET: _budget_document(five_hour={"used_pct": 41.0, "resets_at": "2026-11-02T14:00:00Z"})}
    )
    target = _target([_reading(cost_usd=1.0)], snapshots=snapshots)

    # Act
    target.execute(SumMetersRequest())

    # Assert
    assert snapshots.documents[BUDGET]["five_hour"]["used_pct"] == 41.0


def test_should_keep_the_rate_limit_wait_when_the_reset_is_ahead():
    # Arrange
    snapshots = FakeSnapshots(
        {
            BUDGET: _budget_document(
                spent_usd=1.0, guard="rate-limited", rate_limited_until="2026-11-02T14:00:00Z"
            )
        }
    )
    bus = FakeBus()
    target = _target([_reading(cost_usd=1.0)], snapshots=snapshots, bus=bus)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.guard == str(BudgetGuard.RATE_LIMITED)
    assert snapshots.documents[BUDGET]["rate_limited_until"] == "2026-11-02T14:00:00Z"
    assert _control_commands(bus) == []


def test_should_resume_the_factory_when_the_rate_limit_reset_has_passed():
    # Arrange
    snapshots = FakeSnapshots(
        {
            BUDGET: _budget_document(
                spent_usd=1.0, guard="rate-limited", rate_limited_until="2026-11-02T09:00:00Z"
            ),
            CONTROL: {
                "paused": True,
                "holds": [],
                "paused_at": "2026-11-02T08:00:00Z",
                "pause_reason": "The plan rate limit was reached; the Factory waits for the reset.",
            },
        }
    )
    bus = FakeBus()
    target = _target([_reading(cost_usd=1.0)], snapshots=snapshots, bus=bus)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.resumed is True
    assert result.guard == str(BudgetGuard.NORMAL)
    assert bus.commands == [ResumeFactoryCommand()]
    assert "rate_limited_until" not in snapshots.documents[BUDGET]


def test_should_leave_a_user_pause_alone_when_the_rate_limit_reset_has_passed():
    # Arrange
    snapshots = FakeSnapshots(
        {
            BUDGET: _budget_document(
                spent_usd=1.0, guard="rate-limited", rate_limited_until="2026-11-02T09:00:00Z"
            ),
            CONTROL: {"paused": True, "holds": [], "pause_reason": "User asked"},
        }
    )
    bus = FakeBus()
    target = _target([_reading(cost_usd=1.0)], snapshots=snapshots, bus=bus)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.resumed is False
    assert _control_commands(bus) == []


def test_should_end_a_rate_limit_with_no_reset_when_the_windows_fall_below_the_claim_share():
    # Arrange
    snapshots = FakeSnapshots(
        {
            BUDGET: _budget_document(spent_usd=1.0, guard="rate-limited"),
            CONTROL: {
                "paused": True,
                "holds": [],
                "pause_reason": "The plan rate limit was reached; the Factory waits for the reset.",
            },
        }
    )
    bus = FakeBus()
    target = _target([_reading(cost_usd=1.0, five_pct=10.0)], snapshots=snapshots, bus=bus)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.guard == str(BudgetGuard.NORMAL)
    assert result.resumed is True
    assert bus.commands == [ResumeFactoryCommand()]


def test_should_write_nothing_when_the_document_did_not_change():
    # Arrange
    snapshots = FakeSnapshots()
    _target([_reading()], snapshots=snapshots).execute(SumMetersRequest())
    stored = dict(snapshots.documents[BUDGET])
    later = _target([_reading()], snapshots=snapshots, now=NOW + timedelta(seconds=5))

    # Act
    later.execute(SumMetersRequest())

    # Assert
    assert snapshots.documents[BUDGET] == stored


def test_should_write_no_budget_when_the_config_refuses_the_budget_line():
    # Arrange
    from celestia.utils.error_codes import ErrorCode
    from celestia.utils.factory_error import FactoryError

    snapshots = FakeSnapshots()
    target = _target(
        [_reading()], snapshots=snapshots, config=FakeConfig(error=FactoryError(ErrorCode.CONFIG_MISSING))
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.spent_usd == 0.0
    assert BUDGET not in snapshots.documents


def test_should_keep_the_budget_of_the_day_when_the_config_stops_loading():
    # Arrange
    snapshots = FakeSnapshots({BUDGET: _budget_document(budget_usd=80.0, spent_usd=0.0)})
    config = FakeConfig(error=FactoryError(ErrorCode.CONFIG_MISSING))
    target = _target([_reading()], snapshots=snapshots, config=config)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.spent_usd > 0
    assert snapshots.documents[BUDGET]["budget_usd"] == 80.0


def test_should_hold_a_rate_limit_with_no_reset_when_no_window_is_known():
    # Arrange
    snapshots = FakeSnapshots(
        {
            BUDGET: _budget_document(spent_usd=1.0, guard="rate-limited"),
            CONTROL: {
                "paused": True,
                "holds": [],
                "pause_reason": "The plan rate limit was reached; the Factory waits for the reset.",
            },
        }
    )
    bus = FakeBus()
    target = _target([_reading(cost_usd=1.0)], snapshots=snapshots, bus=bus)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.guard == str(BudgetGuard.RATE_LIMITED)
    assert result.resumed is False
    assert _control_commands(bus) == []


def test_should_give_the_dm_one_notice_when_a_guard_turns_on():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    target = _target([_reading(cost_usd=92.0)], records=records, bus=bus)

    # Act
    first = target.execute(SumMetersRequest())
    second = target.execute(SumMetersRequest())

    # Assert
    assert first.guard == str(BudgetGuard.CLAIMS_STOPPED)
    assert second.guard == str(BudgetGuard.CLAIMS_STOPPED)
    [item] = records.records("agents/delivery-manager/inbox.jsonl")
    assert (item.fields["item"], item.fields["ref"]) == ("notice", "budget.json")
    assert "raise the budget, or to wait (safe default)" in item.fields["summary"]
    assert [command.agent_id for command in bus.commands] == ["delivery-manager"]


def test_should_give_the_dm_no_notice_when_the_guard_is_off():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    target = _target([_reading(cost_usd=3.0)], records=records, bus=bus)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.guard == str(BudgetGuard.NORMAL)
    assert records.records("agents/delivery-manager/inbox.jsonl") == []
    assert bus.commands == []


def test_should_keep_the_day_total_when_the_meter_pass_runs_again():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading(cost_usd=3.41)], snapshots=snapshots)

    # Act
    target.execute(SumMetersRequest())
    target.execute(SumMetersRequest())

    # Assert
    assert snapshots.documents[BUDGET]["history"] == {"2026-11-02": {"dev": 3.41}}


def test_should_drop_a_day_older_than_the_retention_when_the_meter_pass_writes_history():
    # Arrange
    snapshots = FakeSnapshots(
        {
            BUDGET: _budget_document(
                day="2026-11-02",
                history={
                    "2026-09-30": {"dev": 1.0},
                    "2026-11-01": {"dev": 2.0},
                },
            )
        }
    )
    target = _target([_reading(cost_usd=3.41)], snapshots=snapshots)

    # Act
    target.execute(SumMetersRequest())

    # Assert
    assert snapshots.documents[BUDGET]["history"] == {
        "2026-11-01": {"dev": 2.0},
        "2026-11-02": {"dev": 3.41},
    }


def _login_health(since=NOW):
    health = FakeHealth()
    health.open["claude-login"] = HealthProblem("claude-login", REASON_LOGIN, since)
    return health


def _login_control(paused_at="2026-11-02T09:00:00Z", reason=REASON_LOGIN):
    return {
        CONTROL: {
            "paused": True,
            "holds": [],
            "paused_at": paused_at,
            "pause_reason": reason,
        }
    }


def _open_login_escalation(records, request_id=None):
    return records.append(
        ESCALATION_LOG,
        Record.create(
            "runner",
            "escalation.opened",
            request_id or f"runner:claude-login:{OPENED_AT}",
            ESCALATION_FIELDS,
            NOW,
        ),
    )


def test_should_resume_and_close_the_escalation_when_auth_status_is_logged_in_again():
    # Arrange
    records = FakeRecords()
    _open_login_escalation(records)
    snapshots = FakeSnapshots(_login_control())
    health = _login_health()
    github = FakeGitHub()
    bus = FakeBus()
    target = _target(
        [_reading(cost_usd=1.0)],
        snapshots=snapshots,
        records=records,
        bus=bus,
        auth=FakeAuth(logged_in=True),
        health=health,
        close_escalation=CloseEscalationUseCase(github, records, REPO, lambda: NOW),
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert bus.commands == [ResumeFactoryCommand()]
    assert result.resumed is True
    assert health.removed == ["claude-login"]
    assert github.closed == [57]
    assert [(number, LOGIN_RESUMED in body) for number, body in github.commented] == [(57, True)]
    [closed] = [record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.closed"]
    assert closed.fields["outcome"] == LOGIN_RESUMED


def test_should_not_read_auth_status_when_the_pause_is_the_users():
    # Arrange
    auth = FakeAuth(logged_in=True)
    bus = FakeBus()
    health = FakeHealth()
    target = _target(
        snapshots=FakeSnapshots(_login_control(reason="User asked")), bus=bus, auth=auth, health=health
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert auth.statuses == 0
    assert _control_commands(bus) == []
    assert health.removed == []
    assert result.resumed is False


def test_should_not_read_auth_status_when_the_factory_runs():
    # Arrange
    auth = FakeAuth(logged_in=True)
    target = _target(snapshots=FakeSnapshots(), auth=auth)

    # Act
    target.execute(SumMetersRequest())

    # Assert
    assert auth.statuses == 0


def test_should_keep_the_pause_when_auth_status_is_still_logged_out():
    # Arrange
    bus = FakeBus()
    health = _login_health()
    target = _target(
        snapshots=FakeSnapshots(_login_control()),
        bus=bus,
        auth=FakeAuth(logged_in=False),
        health=health,
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert _control_commands(bus) == []
    assert health.removed == []
    assert result.resumed is False


def test_should_keep_the_pause_when_the_auth_status_does_not_read():
    # Arrange
    bus = FakeBus()
    health = _login_health()
    target = _target(
        snapshots=FakeSnapshots(_login_control()),
        bus=bus,
        auth=FakeAuth(error=FactoryError(ErrorCode.UNKNOWN)),
        health=health,
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert _control_commands(bus) == []
    assert health.removed == []
    assert result.resumed is False


def test_should_read_the_auth_status_once_when_one_tick_runs_paused_for_the_login():
    # Arrange
    auth = FakeAuth(logged_in=False)
    target = _target(snapshots=FakeSnapshots(_login_control()), auth=auth, health=_login_health())

    # Act
    target.execute(SumMetersRequest())

    # Assert
    assert auth.statuses == 1


def test_should_resume_without_a_restart_command_when_the_login_is_back():
    # Arrange
    bus = FakeBus()
    target = _target(snapshots=FakeSnapshots(_login_control()), bus=bus, auth=FakeAuth(logged_in=True))

    # Act
    target.execute(SumMetersRequest())

    # Assert
    assert [type(command) for command in bus.commands] == [ResumeFactoryCommand]


def test_should_keep_the_user_pause_when_the_login_comes_back():
    # Arrange
    records = FakeRecords()
    _open_login_escalation(records)
    snapshots = FakeSnapshots(_login_control(reason="User asked"))
    health = _login_health()
    github = FakeGitHub()
    bus = FakeBus()
    target = _target(
        snapshots=snapshots,
        records=records,
        bus=bus,
        auth=FakeAuth(logged_in=True),
        health=health,
        close_escalation=CloseEscalationUseCase(github, records, REPO, lambda: NOW),
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert bus.commands == []
    assert result.resumed is False
    assert health.removed == ["claude-login"]
    assert github.closed == [57]
    assert [(number, LOGIN_STAYS_PAUSED in body) for number, body in github.commented] == [(57, True)]
    [closed] = [record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.closed"]
    assert closed.fields["outcome"] == LOGIN_STAYS_PAUSED


def test_should_remove_the_problem_and_close_the_escalation_when_the_pause_ended_another_way():
    # Arrange
    records = FakeRecords()
    _open_login_escalation(records)
    health = _login_health()
    github = FakeGitHub()
    bus = FakeBus()
    target = _target(
        snapshots=FakeSnapshots(),
        records=records,
        bus=bus,
        auth=FakeAuth(logged_in=True),
        health=health,
        close_escalation=CloseEscalationUseCase(github, records, REPO, lambda: NOW),
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert _control_commands(bus) == []
    assert result.resumed is False
    assert health.removed == ["claude-login"]
    assert github.closed == [57]
    [closed] = [record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.closed"]
    assert closed.fields["outcome"] == LOGIN_RUNNING


def test_should_say_the_factory_is_running_when_a_manual_resume_preceded_the_tick():
    # Arrange
    records = FakeRecords()
    _open_login_escalation(records)
    health = _login_health()
    target = _target(
        snapshots=FakeSnapshots(),
        records=records,
        auth=FakeAuth(logged_in=True),
        health=health,
        close_escalation=CloseEscalationUseCase(FakeGitHub(), records, REPO, lambda: NOW),
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.resumed is False
    [closed] = [record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.closed"]
    assert closed.fields["outcome"] == LOGIN_RUNNING


def test_should_hold_the_plan_pause_when_the_login_state_does_not_read_at_the_reset():
    # Arrange
    snapshots = FakeSnapshots(
        {
            **_login_control(reason=RATE_LIMIT_REASON),
            BUDGET: _budget_document(guard="rate-limited", rate_limited_until="2026-11-02T09:00:00Z"),
        }
    )
    health = _login_health()
    bus = FakeBus()
    target = _target(
        snapshots=snapshots,
        bus=bus,
        auth=FakeAuth(error=FactoryError(ErrorCode.UNKNOWN)),
        health=health,
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert _control_commands(bus) == []
    assert result.resumed is False


def test_should_read_the_auth_status_once_when_the_plan_reset_runs_logged_out():
    # Arrange
    snapshots = FakeSnapshots(
        {
            **_login_control(reason=RATE_LIMIT_REASON),
            BUDGET: _budget_document(guard="rate-limited", rate_limited_until="2026-11-02T09:00:00Z"),
        }
    )
    auth = FakeAuth(logged_in=False)
    target = _target(snapshots=snapshots, auth=auth, health=_login_health())

    # Act
    target.execute(SumMetersRequest())

    # Assert
    assert auth.statuses == 1


def test_should_pause_for_the_login_when_the_reset_arrives_logged_out_with_no_outage_record():
    # Arrange
    snapshots = FakeSnapshots(
        {
            **_login_control(reason=RATE_LIMIT_REASON),
            BUDGET: _budget_document(guard="rate-limited", rate_limited_until="2026-11-02T09:00:00Z"),
        }
    )
    bus = FakeBus()
    target = _target(snapshots=snapshots, bus=bus, auth=FakeAuth(logged_in=False), health=FakeHealth())

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    [pause] = [command for command in bus.commands if isinstance(command, PauseFactoryCommand)]
    assert (pause.scope, pause.reason, pause.replace_existing) == (
        SCOPE_LOGIN,
        REASON_LOGIN,
        True,
    )
    assert not any(isinstance(command, ResumeFactoryCommand) for command in bus.commands)
    assert result.resumed is False


def test_should_hand_the_plan_pause_to_the_lost_login_when_the_reset_arrives():
    # Arrange
    snapshots = FakeSnapshots(
        {
            **_login_control(reason=RATE_LIMIT_REASON),
            BUDGET: _budget_document(guard="rate-limited", rate_limited_until="2026-11-02T09:00:00Z"),
        }
    )
    health = _login_health()
    bus = FakeBus()
    target = _target(snapshots=snapshots, bus=bus, auth=FakeAuth(logged_in=False), health=health)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    [pause] = [command for command in bus.commands if isinstance(command, PauseFactoryCommand)]
    assert (pause.scope, pause.reason, pause.replace_existing) == (
        SCOPE_LOGIN,
        REASON_LOGIN,
        True,
    )
    assert not any(isinstance(command, ResumeFactoryCommand) for command in bus.commands)
    assert result.resumed is False


def test_should_keep_the_login_pause_when_the_budget_guard_still_holds():
    # Arrange
    snapshots = FakeSnapshots(
        {
            **_login_control(),
            BUDGET: _budget_document(guard="rate-limited", rate_limited_until="2026-11-02T14:00:00Z"),
        }
    )
    health = _login_health()
    github = FakeGitHub()
    records = FakeRecords()
    _open_login_escalation(records)
    bus = FakeBus()
    target = _target(
        snapshots=snapshots,
        records=records,
        bus=bus,
        auth=FakeAuth(logged_in=True),
        health=health,
        close_escalation=CloseEscalationUseCase(github, records, REPO, lambda: NOW),
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    [relabel] = [command for command in bus.commands if isinstance(command, PauseFactoryCommand)]
    assert (relabel.scope, relabel.reason, relabel.replace_existing) == (
        RATE_LIMIT_SCOPE,
        RATE_LIMIT_REASON,
        True,
    )
    assert not any(isinstance(command, ResumeFactoryCommand) for command in bus.commands)
    assert result.resumed is False
    assert health.removed == ["claude-login"]
    [closed] = [record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.closed"]
    assert closed.fields["outcome"] == LOGIN_STAYS_PAUSED_PLAN


def test_should_say_the_factory_resumed_when_an_earlier_release_resumed_this_tick():
    # Arrange
    snapshots = FakeSnapshots(
        {
            **_login_control(reason=RATE_LIMIT_REASON),
            BUDGET: _budget_document(guard="rate-limited", rate_limited_until="2026-11-02T09:00:00Z"),
        }
    )
    records = FakeRecords()
    _open_login_escalation(records)
    health = _login_health()
    target = _target(
        snapshots=snapshots,
        records=records,
        auth=FakeAuth(logged_in=True),
        health=health,
        close_escalation=CloseEscalationUseCase(FakeGitHub(), records, REPO, lambda: NOW),
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert result.resumed is True
    [closed] = [record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.closed"]
    assert closed.fields["outcome"] == LOGIN_RESUMED


def test_should_resume_anyway_when_the_escalation_does_not_close():
    # Arrange
    records = FakeRecords()
    _open_login_escalation(records)
    health = _login_health()
    bus = FakeBus()
    target = _target(
        snapshots=FakeSnapshots(_login_control()),
        records=records,
        bus=bus,
        auth=FakeAuth(logged_in=True),
        health=health,
        close_escalation=CloseEscalationUseCase(
            FakeGitHub(close_error=FactoryError(ErrorCode.UNKNOWN)), records, REPO, lambda: NOW
        ),
    )

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert bus.commands == [ResumeFactoryCommand()]
    assert result.resumed is True
    assert health.removed == ["claude-login"]


def test_should_resume_anyway_when_the_health_problem_does_not_remove():
    # Arrange
    snapshots = FakeSnapshots(_login_control())
    health = FakeHealth(remove_error=FactoryError(ErrorCode.UNKNOWN))
    health.open["claude-login"] = HealthProblem("claude-login", REASON_LOGIN, NOW)
    bus = FakeBus()
    target = _target(snapshots=snapshots, bus=bus, auth=FakeAuth(logged_in=True), health=health)

    # Act
    result = target.execute(SumMetersRequest())

    # Assert
    assert bus.commands == [ResumeFactoryCommand()]
    assert result.resumed is True


def test_should_close_the_escalation_by_its_recorded_key_when_the_first_close_failed():
    # Arrange
    records = FakeRecords()
    recorded = f"runner:claude-login:{OPENED_AT}:seed"
    _open_login_escalation(records, recorded)
    first_github = FakeGitHub(close_error=FactoryError(ErrorCode.UNKNOWN))
    first = _target(
        records=records,
        auth=FakeAuth(logged_in=True),
        health=FakeHealth(),
        close_escalation=CloseEscalationUseCase(first_github, records, REPO, lambda: NOW),
    )
    second_github = FakeGitHub()
    second = _target(
        records=records,
        auth=FakeAuth(logged_in=True),
        health=FakeHealth(),
        close_escalation=CloseEscalationUseCase(second_github, records, REPO, lambda: NOW),
    )

    # Act
    first.execute(SumMetersRequest())
    second.execute(SumMetersRequest())

    # Assert
    assert (first_github.closed, second_github.closed) == ([], [57])
    [closed] = [record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.closed"]
    assert closed.request_id == f"{recorded}:closed"
