"""Story 4.11: the five checks of the health digest, and the records it writes (FR-27).

`epics.md:1450-1460`, AD-12 `:365` and `02-factory-records/health.digest.md` decide every case below: a
stall is 30 awake minutes of no new record, a check that answers nothing reports nothing, and only a
problem the previous digest did not name writes an item.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.help_request import HelpRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.help_step import HelpStep
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.health_digest import (
    BLOCKED_SESSION,
    CLAUDE_LOGIN,
    DEAF_SESSION,
    DELIVERY_MANAGER,
    DEPENDENCY_CHANGED,
    DEPENDENCY_KEY,
    HEALTH_PROBLEM,
    HUNG_SESSION,
    OBLIGATION_OVERDUE,
    STAGING_FAILING,
    STALE_CLAIM,
    STUCK_LAB,
    ChildProcess,
    Problem,
    already_told,
    blocked_sessions,
    dedupe,
    dependency_changed,
    digest_due,
    digest_item,
    digest_record,
    failing_checks,
    hung_sessions,
    last_digest,
    may_stay_quiet,
    new_problems,
    recorded_problems,
    request_key,
    stale_claims,
    still_open,
    stuck_labs,
    unanswered_help_requests,
    unread_input,
)
from celestia.shared.domain.rules.session_health import verdict_for
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.awake_duration import AwakeDuration
from celestia.shared.domain.types.github_objects import CheckRun
from celestia.shared.domain.types.health_problem import HealthProblem

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
STORY = "4-11"
LAB = "lab-1"
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
PID = 48211


class FakeClock:
    """A clock the test moves: `awake` is the awake time it answers since any moment."""

    def __init__(self, now, awake=timedelta(0), awake_by_moment=None):
        self.wall = now
        self.awake = awake
        self.awake_by_moment = dict(awake_by_moment or {})
        self.asked = []

    def now(self):
        return self.wall

    def awake_since(self, moment):
        self.asked.append(moment)
        return AwakeDuration(self.awake_by_moment.get(moment, self.awake).total_seconds())


class FakeLocks:
    """The `factory-exec` locks in memory: a session id in `held` is live."""

    def __init__(self, held=()):
        self.held = set(held)

    def is_held(self, session_id):
        return session_id in self.held


class FakeProcess:
    """A pid's command line in memory; a pid outside it reads as gone."""

    def __init__(self, commands=None):
        self.commands = dict(commands or {})

    def command_of(self, pid):
        return self.commands.get(pid)


def _run(state, minutes_ago, story_id=STORY, lab_id=LAB):
    """One Story's state log ending on `state`, its newest record `minutes_ago` minutes old."""
    return [
        Record.create(
            "delivery-manager",
            "run.state-changed",
            f"seed:{story_id}:{state}",
            {"story_id": story_id, "from": None, "to": state, "lab_id": lab_id},
            NOW - timedelta(minutes=minutes_ago),
        )
    ]


def _live_dev(story_id=STORY):
    return make_session(f"{LAB}-dev", Role.DEV, SESSION, PID, story_id=story_id)


def _result(status, minutes_ago=1):
    return Record.create(
        "runner",
        "run.build-result",
        f"seed:result:{status}",
        {"story_id": STORY, "status": status, "head": "3" * 40},
        NOW - timedelta(minutes=minutes_ago),
    )


def _digest(problems, minutes_ago=20):
    return Record.create(
        "runner",
        "health.digest",
        f"runner:health:{minutes_ago}",
        {"ok": not problems, "problems": problems},
        NOW - timedelta(minutes=minutes_ago),
    )


def _checks(**conclusions):
    return tuple(
        CheckRun(name, "completed" if conclusion is not None else "in_progress", conclusion)
        for name, conclusion in conclusions.items()
    )


@pytest.mark.parametrize(
    ("minutes_ago", "expected"),
    [(29, ()), (30, (Problem(STUCK_LAB, STORY, f"building in {LAB} with no record for 30 minutes"),))],
)
def test_should_report_a_building_lab_when_the_stall_window_passes(minutes_ago, expected):
    # Arrange
    logs = [_run("building", minutes_ago)]
    sessions = [_live_dev()]
    clock = FakeClock(NOW, awake=timedelta(minutes=minutes_ago))

    # Act
    found = stuck_labs(logs, sessions, FakeLocks(held={SESSION}), FakeProcess(), clock)

    # Assert
    assert found == expected


def test_should_report_nothing_when_the_building_run_is_old_in_wall_time_but_young_awake():
    # Arrange
    logs = [_run("building", 40)]
    clock = FakeClock(NOW, awake=timedelta(minutes=20))

    # Act
    found = stuck_labs(logs, [_live_dev()], FakeLocks(held={SESSION}), FakeProcess(), clock)

    # Assert
    assert found == ()


def test_should_report_nothing_when_the_building_run_has_no_live_dev():
    # Arrange
    logs = [_run("building", 40)]

    # Act
    found = stuck_labs(
        logs, [_live_dev()], FakeLocks(), FakeProcess(), FakeClock(NOW, awake=timedelta(minutes=40))
    )

    # Assert
    assert found == ()


def test_should_skip_a_parked_run_when_its_dev_still_lives():
    # Arrange
    logs = [_run("parked", 40)]

    # Act
    found = stuck_labs(
        logs,
        [_live_dev()],
        FakeLocks(held={SESSION}),
        FakeProcess(),
        FakeClock(NOW, awake=timedelta(minutes=40)),
    )

    # Assert
    assert found == ()


def test_should_report_one_problem_naming_the_story_and_the_lab_when_a_building_run_has_an_in_review_result_and_no_live_validator():
    # Arrange
    logs = [_run("claimed", 6) + _run("building", 5) + [_result("in-review")]]
    expected = Problem(
        STUCK_LAB,
        STORY,
        f"Story {STORY} at building in {LAB} with an in-review result; no live {LAB}-validator",
    )

    # Act
    found = blocked_sessions(logs, [], FakeLocks(), FakeProcess(), ())
    repeated = dedupe((*blocked_sessions(logs, [], FakeLocks(), FakeProcess(), ()), *found))

    # Assert
    assert found == (expected,)
    assert repeated == (expected,)


def test_should_report_nothing_when_the_story_at_building_has_a_live_validator():
    # Arrange
    logs = [_run("claimed", 6) + _run("building", 5) + [_result("in-review")]]
    validator = make_session(f"{LAB}-validator", Role.VALIDATOR, SESSION, PID)

    # Act
    found = blocked_sessions(logs, [validator], FakeLocks(held={SESSION}), FakeProcess(), ())

    # Assert
    assert found == ()


def test_should_name_the_agent_and_the_request_when_a_help_request_has_no_live_session():
    # Arrange
    request = HelpRequest(
        id="help-1",
        step=HelpStep.LAB,
        helpers=("lab-1-validator",),
        requester="lab-1-dev",
        opened_at=NOW,
    )

    # Act
    found = unanswered_help_requests((request,), [], FakeLocks(), FakeProcess())

    # Assert
    assert found == (
        Problem(
            HEALTH_PROBLEM,
            "lab-1-validator:help-1",
            "lab-1-validator: help request help-1 has no live session",
        ),
    )


def test_should_keep_two_help_requests_to_one_gone_helper_as_two_problems():
    # Arrange
    first = HelpRequest(
        id="help-1",
        step=HelpStep.LAB,
        helpers=("lab-1-validator",),
        requester="lab-1-dev",
        opened_at=NOW - timedelta(minutes=2),
    )
    second = HelpRequest(
        id="help-2",
        step=HelpStep.LAB,
        helpers=("lab-1-validator",),
        requester="lab-1-dev",
        opened_at=NOW - timedelta(minutes=1),
    )

    # Act
    found = unanswered_help_requests((first, second), [], FakeLocks(), FakeProcess())

    # Assert
    assert [problem.subject for problem in found] == [
        "lab-1-validator:help-1",
        "lab-1-validator:help-2",
    ]
    assert len(dedupe(found)) == 2


def test_should_report_one_problem_and_one_user_notice_when_an_agent_is_waiting():
    # Arrange
    waiting = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.WAITING, story_id=None)

    # Act
    found = blocked_sessions((), [waiting], FakeLocks(held={SESSION}), FakeProcess(), ())

    # Assert
    assert found == (Problem(BLOCKED_SESSION, "po", "waiting for the User"),)


def test_should_report_a_waiting_agent_when_the_refresh_maps_it_to_blocked():
    # Arrange
    base = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.IDLE, story_id=None)
    verdict = verdict_for(base, [AgentStatus(SESSION, "po", PID, "waiting")], [], 0)
    blocked = make_session("po", Role.PO, SESSION, PID, status=verdict.status, story_id=None)

    # Act
    found = blocked_sessions((), [blocked], FakeLocks(held={SESSION}), FakeProcess(), ())

    # Assert
    assert verdict.status is SessionStatus.BLOCKED
    assert found == (Problem(BLOCKED_SESSION, "po", "waiting for the User"),)


def test_should_name_the_oldest_item_and_its_child_command_when_a_busy_agent_makes_no_progress():
    # Arrange
    busy = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BUSY)
    first = Record.create("po", "inbox.item", "item-1", {"to": "po"}, NOW - timedelta(minutes=22))
    second = Record.create("po", "inbox.item", "item-2", {"to": "po"}, NOW - timedelta(minutes=2))
    clock = FakeClock(NOW, awake=timedelta(minutes=22))

    # Act
    found = hung_sessions(
        [busy],
        {"po": [first, second]},
        {"po": NOW - timedelta(minutes=22)},
        {"po": ChildProcess("claude -p build", None)},
        clock,
        5,
    )

    # Assert
    assert found == (
        Problem(
            HUNG_SESSION,
            "po",
            f"busy with no progress for 22 minutes; oldest item {first.id}; "
            "oldest child command: claude -p build",
        ),
    )


def test_should_report_nothing_when_a_busy_agent_transcript_grew_within_the_window():
    # Arrange
    busy = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BUSY)
    first = Record.create("po", "inbox.item", "item-1", {"to": "po"}, NOW - timedelta(minutes=12))
    clock = FakeClock(NOW, awake=timedelta(minutes=1))

    # Act
    found = hung_sessions(
        [busy],
        {"po": [first]},
        {"po": NOW - timedelta(minutes=1)},
        {"po": ChildProcess("claude -p build", None)},
        clock,
        5,
    )

    # Assert
    assert found == ()


def test_should_count_awake_time_when_the_mac_slept_through_the_progress_window():
    # Arrange
    busy = make_session(
        "po", Role.PO, SESSION, PID, status=SessionStatus.BUSY, started_at=NOW - timedelta(minutes=490)
    )
    first = Record.create("po", "inbox.item", "item-1", {"to": "po"}, NOW - timedelta(minutes=490))
    clock = FakeClock(NOW, awake=timedelta(minutes=1))

    # Act
    found = hung_sessions(
        [busy],
        {"po": [first]},
        {"po": NOW - timedelta(minutes=490)},
        {"po": ChildProcess("claude -p build", None)},
        clock,
        5,
    )

    # Assert
    assert found == ()


def test_should_start_the_progress_window_at_the_session_start_when_it_was_just_relaunched():
    # Arrange
    busy = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BUSY, started_at=NOW)
    first = Record.create("po", "inbox.item", "item-1", {"to": "po"}, NOW - timedelta(minutes=12))
    clock = FakeClock(NOW, awake=timedelta(minutes=12), awake_by_moment={NOW: timedelta(0)})

    # Act
    found = hung_sessions(
        [busy],
        {"po": [first]},
        {"po": NOW - timedelta(minutes=12)},
        {"po": ChildProcess("claude -p build", None)},
        clock,
        5,
    )

    # Assert
    assert found == ()


def test_should_report_a_busy_agent_with_no_unacked_item_when_its_oldest_child_outlasts_the_window():
    # Arrange: the DM shape — busy on a child shell after a direct SendMessage wrote only the dm Channel.
    busy = make_session("delivery-manager", Role.DELIVERY_MANAGER, SESSION, PID, status=SessionStatus.BUSY)
    clock = FakeClock(NOW, awake=timedelta(minutes=22))

    # Act
    found = hung_sessions(
        [busy],
        {},
        {"delivery-manager": NOW - timedelta(minutes=22)},
        {"delivery-manager": ChildProcess("claude -p grade", 21 * 60)},
        clock,
        5,
    )

    # Assert
    assert found == (
        Problem(
            HUNG_SESSION,
            "delivery-manager",
            "busy with no progress for 22 minutes; oldest item none; "
            "oldest child command, running 21 minutes: claude -p grade",
        ),
    )


def test_should_report_nothing_when_the_busy_agents_oldest_child_is_younger_than_the_window():
    # Arrange
    busy = make_session("delivery-manager", Role.DELIVERY_MANAGER, SESSION, PID, status=SessionStatus.BUSY)
    clock = FakeClock(NOW, awake=timedelta(minutes=8))

    # Act
    found = hung_sessions(
        [busy],
        {},
        {"delivery-manager": NOW - timedelta(minutes=8)},
        {"delivery-manager": ChildProcess("claude -p grade", 3 * 60)},
        clock,
        5,
    )

    # Assert
    assert found == ()


@pytest.mark.parametrize(
    ("minutes_ago", "expected"),
    [(29, ()), (35, (Problem(STALE_CLAIM, STORY, "claimed 35 minutes ago with no live Dev Agent session"),))],
)
def test_should_report_a_claim_when_no_dev_lives_and_the_window_passes(minutes_ago, expected):
    # Arrange
    logs = [_run("claimed", minutes_ago)]
    clock = FakeClock(NOW, awake=timedelta(minutes=minutes_ago))

    # Act
    found = stale_claims(logs, [_live_dev()], FakeLocks(), FakeProcess(), clock)

    # Assert
    assert found == expected


def test_should_report_nothing_when_a_claimed_run_has_a_live_dev():
    # Arrange
    logs = [_run("claimed", 40)]

    # Act
    found = stale_claims(
        logs,
        [_live_dev()],
        FakeLocks(held={SESSION}),
        FakeProcess(),
        FakeClock(NOW, awake=timedelta(minutes=40)),
    )

    # Assert
    assert found == ()


def test_should_report_a_parked_run_when_its_dev_still_lives():
    # Arrange
    logs = [_run("parked", 40)]

    # Act
    found = stale_claims(
        logs,
        [_live_dev()],
        FakeLocks(held={SESSION}),
        FakeProcess(),
        FakeClock(NOW, awake=timedelta(minutes=40)),
    )

    # Assert
    assert found == (
        Problem(STALE_CLAIM, STORY, "parked, but its Dev Agent still runs; no record for 40 minutes"),
    )


def test_should_report_nothing_when_a_parked_run_has_no_dev():
    # Arrange
    logs = [_run("parked", 40)]

    # Act
    found = stale_claims(
        logs, [_live_dev()], FakeLocks(), FakeProcess(), FakeClock(NOW, awake=timedelta(minutes=40))
    )

    # Assert
    assert found == ()


def test_should_report_a_failed_staging_check_only_when_it_finished_and_did_not_pass():
    # Arrange
    checks = _checks(quality="failure", lint=None, tests="success")

    # Act
    found = failing_checks(checks)

    # Assert
    assert found == (Problem(STAGING_FAILING, "quality", "quality ended failure"),)


def test_should_report_every_health_problem_with_its_key_as_the_subject():
    # Arrange
    open_problems = [HealthProblem("sync:main-staging", "main does not merge into staging", NOW)]

    # Act
    found = recorded_problems(open_problems)

    # Assert
    assert found == (Problem(HEALTH_PROBLEM, "sync:main-staging", "main does not merge into staging"),)


def test_should_report_check_claude_login_when_the_claude_login_key_is_open():
    # Arrange
    open_problems = [HealthProblem("claude-login", "Claude Code is not logged in", NOW)]

    # Act
    found = recorded_problems(open_problems)

    # Assert
    assert found == (Problem(CLAUDE_LOGIN, "claude-login", "Claude Code is not logged in"),)


def test_should_not_report_the_claude_login_key_as_a_health_problem():
    # Arrange
    open_problems = [
        HealthProblem("claude-login", "Claude Code is not logged in", NOW),
        HealthProblem("sync:main-staging", "main does not merge into staging", NOW),
    ]

    # Act
    found = recorded_problems(open_problems)

    # Assert
    assert found == (
        Problem(CLAUDE_LOGIN, "claude-login", "Claude Code is not logged in"),
        Problem(HEALTH_PROBLEM, "sync:main-staging", "main does not merge into staging"),
    )


def test_should_report_a_deaf_session_problem_as_the_deaf_session_check():
    # Arrange
    open_problems = [
        HealthProblem(
            "deaf-session:delivery-manager",
            "delivery-manager is idle; its wake w-4 is still unproven after 10 minutes",
            NOW,
        )
    ]

    # Act
    found = recorded_problems(open_problems)

    # Assert
    assert found == (
        Problem(
            DEAF_SESSION,
            "delivery-manager",
            "delivery-manager is idle; its wake w-4 is still unproven after 10 minutes",
        ),
    )


def test_should_report_dependency_changed_when_a_plan_dependency_problem_is_open():
    # Arrange
    open_problems = [HealthProblem(f"{DEPENDENCY_KEY}6-6:aaaaaaaaaaaa", "Story 6-6 depends_on changed", NOW)]

    # Act
    found = dependency_changed(open_problems)

    # Assert
    assert found == (Problem(DEPENDENCY_CHANGED, "6-6", "Story 6-6 depends_on changed"),)


def test_should_not_report_a_plan_dependency_problem_as_a_health_problem():
    # Arrange
    open_problems = [
        HealthProblem(f"{DEPENDENCY_KEY}6-6:aaaaaaaaaaaa", "Story 6-6 depends_on changed", NOW),
        HealthProblem("sync:main-staging", "main does not merge into staging", NOW),
    ]

    # Act
    found = recorded_problems(open_problems)

    # Assert
    assert found == (Problem(HEALTH_PROBLEM, "sync:main-staging", "main does not merge into staging"),)


def test_should_report_a_story_id_that_contains_a_colon():
    # Arrange
    open_problems = [
        HealthProblem(f"{DEPENDENCY_KEY}spec:login:aaaaaaaaaaaa", "Story spec:login changed", NOW)
    ]

    # Act
    found = dependency_changed(open_problems)

    # Assert
    assert found == (Problem(DEPENDENCY_CHANGED, "spec:login", "Story spec:login changed"),)


def test_should_not_report_the_unreadable_key_as_a_dependency_change():
    # Arrange
    open_problems = [
        HealthProblem("plan:depends-on-unreadable:6-6", "the report did not write", NOW),
    ]

    # Act
    found = recorded_problems(open_problems)
    changes = dependency_changed(open_problems)

    # Assert
    assert (found, changes) == ((), ())


def test_should_keep_one_problem_per_check_and_subject_when_two_checks_name_it():
    # Arrange
    first = Problem(STALE_CLAIM, STORY, "claimed 35 minutes ago with no live Dev Agent session")
    second = Problem(STALE_CLAIM, STORY, "claimed 40 minutes ago with no live Dev Agent session")

    # Act
    found = dedupe([first, second])

    # Assert
    assert found == (first,)


def test_should_name_only_a_problem_the_previous_digest_did_not_have_when_both_are_compared():
    # Arrange
    persisting = Problem(HEALTH_PROBLEM, "sync:main-staging", "main does not merge into staging")
    fresh = Problem(STALE_CLAIM, STORY, "claimed 35 minutes ago with no live Dev Agent session")
    previous = _digest([{"check": HEALTH_PROBLEM, "subject": "sync:main-staging", "detail": "old"}])

    # Act
    found = new_problems(previous, [persisting, fresh], held=[previous])

    # Assert
    assert found == (fresh,)


def test_should_name_every_problem_when_no_previous_digest_exists():
    # Arrange
    fresh = Problem(STUCK_LAB, STORY, "building in lab-1 with no record for 30 minutes")

    # Act
    found = new_problems(None, [fresh])

    # Assert
    assert found == (fresh,)


def test_should_name_no_problem_when_the_previous_digest_had_it_and_it_cleared():
    # Arrange
    previous = _digest([{"check": STALE_CLAIM, "subject": STORY, "detail": "claimed 35 minutes ago"}])

    # Act
    found = new_problems(previous, [])

    # Assert
    assert found == ()


def test_should_name_a_persisting_problem_again_when_its_item_was_acked():
    # Arrange
    persisting = Problem(HEALTH_PROBLEM, "sync:main-staging", "main does not merge into staging")
    previous = _digest([{"check": HEALTH_PROBLEM, "subject": "sync:main-staging", "detail": "old"}])

    # Act
    found = new_problems(previous, [persisting], held=())

    # Assert
    assert found == (persisting,)


def test_should_name_no_persisting_problem_when_its_item_is_still_unacked():
    # Arrange
    persisting = Problem(HEALTH_PROBLEM, "sync:main-staging", "main does not merge into staging")
    previous = _digest([{"check": HEALTH_PROBLEM, "subject": "sync:main-staging", "detail": "old"}])

    # Act
    found = new_problems(previous, [persisting], held=[previous])

    # Assert
    assert found == ()


def test_should_not_re_item_a_problem_an_older_digest_still_holds_when_the_newest_dropped_it():
    # Arrange
    returning = Problem(STALE_CLAIM, STORY, "claimed 35 minutes ago with no live Dev Agent session")
    previous = _digest([])
    older = _digest([{"check": STALE_CLAIM, "subject": STORY, "detail": "older item still unacked"}])

    # Act
    found = new_problems(previous, [returning], held=[older])

    # Assert
    assert found == ()


def test_should_name_no_persisting_problem_when_the_inbox_did_not_read():
    # Arrange
    persisting = Problem(HEALTH_PROBLEM, "sync:main-staging", "main does not merge into staging")
    previous = _digest([{"check": HEALTH_PROBLEM, "subject": "sync:main-staging", "detail": "old"}])

    # Act
    found = new_problems(previous, [persisting], held=None)

    # Assert
    assert found == ()


def test_should_answer_ok_true_when_the_problem_list_is_empty():
    # Arrange
    target = digest_record

    # Act
    record = target((), NOW)

    # Assert
    assert record.fields == {"ok": True, "problems": []}
    assert record.kind == "health.digest"
    assert record.agent == "runner"
    assert record.request_id == "runner:health:2026-11-02T09:00:00.000000"


def test_should_name_an_early_pass_so_it_never_becomes_the_fifteen_minute_clock():
    # Arrange
    target = digest_record

    # Act
    record = target((), NOW, scheduled=False)

    # Assert
    assert record.request_id == "runner:health-early:2026-11-02T09:00:00.000000"


def test_should_give_two_passes_in_one_minute_different_request_ids():
    # Arrange
    target = digest_record

    # Act
    first = target((), NOW)
    second = target((), NOW + timedelta(seconds=40))

    # Assert
    assert first.request_id != second.request_id


def test_should_answer_ok_false_and_name_every_field_when_a_problem_exists():
    # Arrange
    problem = Problem(STALE_CLAIM, STORY, "claimed 35 minutes ago with no live Dev Agent session")

    # Act
    record = digest_record((problem,), NOW)

    # Assert
    assert record.fields == {
        "ok": False,
        "problems": [
            {
                "check": "stale-claim",
                "subject": STORY,
                "detail": "claimed 35 minutes ago with no live Dev Agent session",
            }
        ],
    }


def test_should_name_the_digest_and_the_new_problems_when_the_item_is_written():
    # Arrange
    digest = digest_record((), NOW)
    problem = Problem(STALE_CLAIM, STORY, "claimed 35 minutes ago with no live Dev Agent session")

    # Act
    item = digest_item((problem,), digest, NOW)

    # Assert
    assert item.kind == "inbox.item"
    assert item.fields["to"] == DELIVERY_MANAGER
    assert item.fields["item"] == "health"
    assert item.fields["ref"] == digest.id
    assert item.fields["summary"] == "Health digest found stale-claim 4-11"


def test_should_answer_the_newest_digest_when_the_log_holds_older_ones():
    # Arrange
    older = _digest([], 40)
    newer = _digest([], 20)

    # Act
    found = last_digest([older, newer])

    # Assert
    assert found.id == newer.id


def test_should_answer_none_when_the_health_log_holds_no_digest():
    # Arrange
    target = last_digest

    # Act
    found = target([])

    # Assert
    assert found is None


@pytest.mark.parametrize(("minutes", "expected"), [(14, False), (15, True)])
def test_should_be_due_only_after_one_digest_period_of_awake_time(minutes, expected):
    # Arrange
    clock = FakeClock(NOW, awake=timedelta(minutes=minutes))

    # Act
    due = digest_due(_digest([], 60), clock)

    # Assert
    assert due is expected


def test_should_be_due_when_no_digest_was_written_yet():
    # Arrange
    clock = FakeClock(NOW)

    # Act
    due = digest_due(None, clock)

    # Assert
    assert due is True
    assert clock.asked == []


def test_should_report_nothing_when_a_failed_staging_check_has_a_newer_green_attempt():
    # Arrange
    checks = (
        CheckRun("quality", "completed", "failure", 41),
        CheckRun("quality", "completed", "success", 42),
    )

    # Act
    found = failing_checks(checks)

    # Assert
    assert found == ()


def test_should_keep_the_request_key_within_128_characters_for_a_long_suffix():
    # Arrange
    key = f"run:{'s' * 200}:building:rec-1"
    suffix = f"health-item:{'d' * 200}"

    # Act
    result = request_key(key, suffix)

    # Assert
    assert len(result) <= 128


@pytest.mark.parametrize(
    ("check", "subject", "quiet"),
    [
        (HEALTH_PROBLEM, "battery", True),
        (HEALTH_PROBLEM, "blueprint:drift", True),
        (HEALTH_PROBLEM, "dm-recipient", True),
        (HEALTH_PROBLEM, "origin/staging", True),
        (HEALTH_PROBLEM, "timer:publishing.loop", True),
        (HEALTH_PROBLEM, "worktree-stale:dev", True),
        (HEALTH_PROBLEM, "sync:main-staging", False),
        (HEALTH_PROBLEM, "battery-low", False),
        (STAGING_FAILING, "origin/staging", False),
        (HUNG_SESSION, "dm-recipient", False),
    ],
)
def test_should_let_only_a_recorded_problem_of_a_quiet_kind_stay_quiet_when_it_was_read(
    check, subject, quiet
):
    # Arrange
    problem = Problem(check, subject, "It stands.")

    # Act
    answer = may_stay_quiet(problem)

    # Assert
    assert answer is quiet


QUIET = Problem(HEALTH_PROBLEM, "timer:publishing.loop", "failed 3 times in a row")
TOLD_AT = NOW - timedelta(minutes=45)
LATER = NOW - timedelta(minutes=15)


@pytest.mark.parametrize(
    ("told", "later", "awake", "expected"),
    [
        ((QUIET,), (QUIET,), timedelta(minutes=45), True),
        ((QUIET,), (replace(QUIET, detail="failed 9 times in a row"),), timedelta(minutes=45), True),
        (
            (QUIET,),
            (replace(QUIET, detail="failed 3 times in a row: no login"),),
            timedelta(minutes=45),
            False,
        ),
        ((QUIET,), (), timedelta(minutes=45), False),
        ((QUIET,), (QUIET,), timedelta(minutes=119), True),
        ((QUIET,), (QUIET,), timedelta(hours=2), False),
        ((replace(QUIET, subject="battery"),), (QUIET,), timedelta(minutes=45), False),
    ],
    ids=["same", "growing-count", "new-detail", "was-gone", "before-reminder", "reminder", "other-name"],
)
def test_should_count_a_problem_as_told_only_while_it_stands_unchanged_when_an_item_named_it(
    told, later, awake, expected
):
    # Arrange
    first = digest_record(told, TOLD_AT)
    digests = [first, digest_record(later, LATER)]
    items = [digest_item(told, first, TOLD_AT)]

    # Act
    answer = already_told(QUIET, digests, items, FakeClock(NOW, awake=awake))

    # Assert
    assert answer is expected


def test_should_not_count_a_problem_as_told_when_the_length_limit_cut_its_name():
    # Arrange
    many = tuple(Problem(HEALTH_PROBLEM, f"timer:entry-number-{n}", "failed") for n in range(40))
    digest = digest_record(many, TOLD_AT)
    items = [digest_item(many, digest, TOLD_AT)]
    clock = FakeClock(NOW, awake=timedelta(minutes=45))

    # Act
    first, last = (already_told(problem, [digest], items, clock) for problem in (many[0], many[-1]))

    # Assert
    assert (first, last) == (True, False)


@pytest.mark.parametrize(
    ("silent", "child", "named"),
    [(12, ChildProcess("pytest", 12 * 60), False), (12, None, True), (4, None, False)],
    ids=["long-check-runs", "no-command", "short-silence"],
)
def test_should_wait_longer_for_a_busy_agent_when_a_command_runs(silent, child, named):
    # Arrange
    busy = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BUSY)
    since = NOW - timedelta(minutes=silent)
    item = Record.create("po", "inbox.item", "item-1", {"to": "po"}, since)
    clock = FakeClock(NOW, awake=timedelta(minutes=silent))

    # Act
    found = hung_sessions([busy], {"po": [item]}, {"po": since}, {"po": child}, clock, 5)

    # Assert
    assert bool(found) is named


@pytest.mark.parametrize(
    ("current", "kept"),
    [
        ((), [STAGING_FAILING]),
        ((Problem(OBLIGATION_OVERDUE, "item:1", "late"),), [OBLIGATION_OVERDUE, STAGING_FAILING]),
        ((unread_input("obligations.jsonl", OSError("no file")),), [OBLIGATION_OVERDUE, STAGING_FAILING]),
    ],
    ids=["solved", "still-stands", "input-did-not-read"],
)
def test_should_repeat_only_an_open_problem_when_an_early_digest_is_written(current, kept):
    # Arrange
    problems = [
        {"check": OBLIGATION_OVERDUE, "subject": "item:1", "detail": "late"},
        {"check": STAGING_FAILING, "subject": "tests", "detail": "red"},
    ]
    previous = Record.create("runner", "health.digest", "runner:health:1", {"problems": problems}, NOW)

    # Act
    carried = still_open(previous, current)

    # Assert
    assert [problem.check for problem in carried] == kept
