"""Story 4.11: `RunHealthDigestUseCase` on the `loop` timer (FR-27, AD-12 `:365`).

The record is the clock, so every case here seeds the newest `health.digest` and moves `FakeClock`'s awake
time. A read that fails reports nothing; the digest still lands, so the 15-minute clock moves.
"""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from celestia.modules.clocks.models.requests.run_health_digest_request import (
    RunHealthDigestRequest,
)
from celestia.modules.clocks.usecases.run_health_digest_usecase import RunHealthDigestUseCase
from celestia.modules.control.usecases.fakes import FakeBus, FakeLocks
from celestia.modules.help.usecases.fakes import FakeClock, repository
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.usecases.fakes import FakeProcess, FakeRegistry
from celestia.shared.api.impl.system_clock_api import SystemClockApi
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.obligation import OBLIGATION_RECORD
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.health_digest import (
    DELIVERY_MANAGER,
    DEPENDENCY_KEY,
    OBLIGATION_KEY,
)
from celestia.shared.domain.rules.help_ladder import HELP_LOG
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.rules.sleep_gap import SLEEP_LOG
from celestia.shared.domain.types.github_objects import CheckRun
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.shared.files.repositories.json_health_problem_repository import (
    JsonHealthProblemRepository,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
STORY = "4-11"
LAB = "lab-1"
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
PID = 48211
STAGING_SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
RUN_LOG = f"runs/{STORY}/state.jsonl"


class WindowRecords:
    """The record store with the run logs and the Lab log a test seeds; appends land in their own log.

    `errors` makes one path raise on read, as a torn or unreadable file does.
    """

    def __init__(self, seeded=None, errors=None, append_errors=None) -> None:
        self.seeded = {path: list(records) for path, records in (seeded or {}).items()}
        self.errors = dict(errors or {})
        self.append_errors = dict(append_errors or {})
        self.appended: list[tuple[str, Record]] = []

    def append(self, path, record):
        if path in self.append_errors:
            raise self.append_errors[path]
        self.appended.append((path, record))
        return record

    def records(self, path):
        if path in self.errors:
            raise self.errors[path]
        return list(self.seeded.get(path, ())) + [
            record for saved_path, record in self.appended if saved_path == path
        ]

    def log_paths(self, pattern):
        return [path for path in self.seeded if path.startswith("runs/")]

    def tail(self, path, count):
        return self.records(path)[-count:]

    def find_by_request_id(self, path, request_id):
        return next((record for _, record in self.appended if record.request_id == request_id), None)


class FakeConfig:
    """A `ConfigRepository` whose only read here is `busy_no_progress_min`."""

    def __init__(self, busy_no_progress_min=5) -> None:
        self.busy_no_progress_min = busy_no_progress_min

    def load(self):
        timeouts = SimpleNamespace(busy_no_progress_min=self.busy_no_progress_min)
        return SimpleNamespace(factory=SimpleNamespace(timeouts=timeouts))


class FakeTranscripts:
    """`TranscriptRepository.find` over files a test wrote; a missing id answers None."""

    def __init__(self, paths=None) -> None:
        self.paths = dict(paths or {})

    def find(self, session_id):
        return self.paths.get(session_id)

    def last_written(self, session_id):
        path = self.paths.get(session_id)
        return datetime.fromtimestamp(path.stat().st_mtime, UTC) if path is not None else None

    def slice(self, session_id, windows):
        return ()


class FakeHealthProblems:
    """`registry/health.json` in memory; `error` is raised instead while it is set."""

    def __init__(self, problems=(), error=None, fail_after=None) -> None:
        self.open = list(problems)
        self.error = error
        self.fail_after = fail_after
        self.reads = 0

    def problems(self):
        self.reads += 1
        if self.error is not None or (self.fail_after is not None and self.reads > self.fail_after):
            raise FactoryError(ErrorCode.UNKNOWN, "the health file did not read again")
        return list(self.open)

    def remove(self, key):
        self.open = [problem for problem in self.open if problem.key != key]


class FakeChecks:
    """`GitHubApi.check_runs`: the checks of the one SHA, or `error` instead."""

    def __init__(self, checks=(), error=None) -> None:
        self.checks = tuple(checks)
        self.error = error
        self.asked: list[str] = []

    def check_runs(self, sha):
        self.asked.append(sha)
        if self.error is not None:
            raise self.error
        return self.checks


class FakeGitRefRaises(FakeGit):
    """The gate clone whose `ref_sha` raises, as one that cannot read the ref does."""

    def __init__(self, error) -> None:
        super().__init__(refs={})
        self.error = error

    def ref_sha(self, path, ref):
        raise self.error


def _move(state, minutes_ago, request_id):
    return Record.create(
        "delivery-manager",
        "run.state-changed",
        request_id,
        {"story_id": STORY, "from": None, "to": state, "lab_id": LAB, "sha": STAGING_SHA},
        NOW - timedelta(minutes=minutes_ago),
    )


def _result(status="in-review", minutes_ago=1):
    return Record.create(
        "runner",
        "run.build-result",
        f"seed:result:{status}",
        {"story_id": STORY, "status": status, "head": "3" * 40},
        NOW - timedelta(minutes=minutes_ago),
    )


def _lab():
    return Record.create(
        "delivery-manager",
        "lab.created",
        "seed:lab.created",
        {
            "lab_id": LAB,
            "work_unit": "epic-4",
            "term_set": "default",
            "lab_name": "Sumeru",
            "dev_name": "Alhaitham",
            "validator_name": "Kaveh",
            "port_base": 4100,
        },
        NOW - timedelta(hours=2),
    )


def _digest(problems=(), minutes_ago=20, request_id="seed:digest"):
    return Record.create(
        "runner",
        "health.digest",
        request_id,
        {"ok": not problems, "problems": list(problems)},
        NOW - timedelta(minutes=minutes_ago),
    )


def _dm_obligation(key: str) -> Record:
    """The sweep's health record for one DM-owned row, so the digest routes it to the OD."""
    return Record.create(
        "runner",
        OBLIGATION_RECORD,
        f"{OBLIGATION_KEY}{key}:health",
        {
            "obligation": key,
            "owner": DELIVERY_MANAGER,
            "opened_by": "rec-1",
            "deadline": (NOW - timedelta(minutes=1)).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "action": "health",
            "attempt": 2,
            "story_id": "1-2",
        },
        NOW - timedelta(minutes=1),
    )


def _subject_of(item: Record) -> str:
    """The obligation key an OD health item carries, read from its request id."""
    rest = item.request_id.removeprefix(OBLIGATION_KEY)
    return rest.rsplit(":health-item:", 1)[0]


def _case(
    seeded=None,
    awake=timedelta(minutes=20),
    awake_by_moment=None,
    sessions=(),
    locks=None,
    process=None,
    git=None,
    app_token=None,
    checks=None,
    health=None,
    registry_error=None,
    errors=None,
    append_errors=None,
    transcripts=None,
    config=None,
):
    records = WindowRecords(
        {
            "labs.jsonl": [_lab()],
            "health.jsonl": [],
            RUN_LOG: [_move("claimed", 35, "seed:claimed")],
            **(seeded or {}),
        },
        errors=errors,
        append_errors=append_errors,
    )
    registry = FakeRegistry(sessions)
    if registry_error is not None:
        registry.sessions = lambda: (_ for _ in ()).throw(registry_error)
    clock = FakeClock(
        NOW,
        awake_by_moment=awake_by_moment or {NOW - timedelta(minutes=35): timedelta(minutes=35)},
    )
    clock.awake = awake
    git = git or FakeGit(refs={"origin/staging": STAGING_SHA})
    checks = checks or FakeChecks()
    bus = FakeBus()
    target = RunHealthDigestUseCase(
        records,
        registry,
        health or FakeHealthProblems(),
        git,
        app_token or FakeAppToken(),
        checks,
        locks or FakeLocks(),
        process or FakeProcess(),
        bus,
        clock,
        Path("/factory/gate"),
        config or FakeConfig(),
        transcripts or FakeTranscripts(),
    )
    return records, checks, bus, target


def _items(records):
    return records.records(inbox_log(DELIVERY_MANAGER))


def test_should_write_nothing_and_call_no_github_when_fourteen_awake_minutes_passed():
    # Arrange
    records, checks, bus, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]}, awake=timedelta(minutes=14)
    )

    # Act
    answer = target.execute(RunHealthDigestRequest())

    # Assert
    assert records.appended == []
    assert checks.asked == []
    assert bus.commands == []
    assert answer.to_data() == {"woken": []}


def test_should_write_one_digest_and_run_the_five_checks_when_fifteen_awake_minutes_passed():
    # Arrange
    records, checks, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        awake=timedelta(minutes=15),
        health=FakeHealthProblems([HealthProblem("sync:main-staging", "main conflicts", NOW)]),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert saved.kind == "health.digest"
    assert saved.fields["ok"] is False
    assert [problem["check"] for problem in saved.fields["problems"]] == [
        "stale-claim",
        "health-problem",
    ]
    assert checks.asked == [STAGING_SHA]


def test_should_name_dependency_changed_when_the_digest_finds_a_plan_dependency_problem():
    # Arrange
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        awake=timedelta(minutes=15),
        health=FakeHealthProblems(
            [HealthProblem(f"{DEPENDENCY_KEY}6-6:aaaaaaaaaaaa", "Story 6-6 changed", NOW)]
        ),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    problems = [(problem["check"], problem["subject"]) for problem in saved.fields["problems"]]
    assert ("dependency-changed", "6-6") in problems
    assert ("health-problem", f"{DEPENDENCY_KEY}6-6:aaaaaaaaaaaa") not in problems


def test_should_read_a_real_dependency_problem_and_name_it_in_the_digest_and_the_item(tmp_path):
    # Arrange
    health = JsonHealthProblemRepository(tmp_path / "health.json", lambda: NOW)
    health.add(f"{DEPENDENCY_KEY}6-6:aaaaaaaaaaaa", "Story 6-6 depends_on changed", NOW)
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        awake=timedelta(minutes=15),
        health=health,
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [digest] = [record for path, record in records.appended if path == "health.jsonl"]
    [item] = _items(records)
    assert ("dependency-changed", "6-6") in [
        (problem["check"], problem["subject"]) for problem in digest.fields["problems"]
    ]
    assert "dependency-changed 6-6" in item.fields["summary"]


def test_should_report_a_dependency_change_once_then_consume_the_key(tmp_path):
    # Arrange
    health = JsonHealthProblemRepository(tmp_path / "health.json", lambda: NOW)
    health.add(f"{DEPENDENCY_KEY}6-6:aaaaaaaaaaaa", "Story 6-6 depends_on changed", NOW)
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        awake=timedelta(minutes=15),
        health=health,
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [digest] = [record for path, record in records.appended if path == "health.jsonl"]
    assert ("dependency-changed", "6-6") in [
        (problem["check"], problem["subject"]) for problem in digest.fields["problems"]
    ]
    assert health.problems() == []


def test_should_keep_the_dependency_keys_and_still_return_the_wake_when_health_json_cannot_be_reread():
    # Arrange
    health = FakeHealthProblems(
        [HealthProblem(f"{DEPENDENCY_KEY}6-6:aaaaaaaaaaaa", "Story 6-6 changed", NOW)],
        fail_after=1,
    )
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        awake=timedelta(minutes=15),
        health=health,
    )

    # Act
    answer = target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert ("dependency-changed", "6-6") in [
        (problem["check"], problem["subject"]) for problem in saved.fields["problems"]
    ]
    assert [problem.key for problem in health.open] == [f"{DEPENDENCY_KEY}6-6:aaaaaaaaaaaa"]
    assert answer.to_data()["woken"] == ["delivery-manager"]


def test_should_drop_a_dependency_key_with_no_story_id():
    # Arrange
    health = FakeHealthProblems([HealthProblem(f"{DEPENDENCY_KEY}", "no Story", NOW)])
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        awake=timedelta(minutes=15),
        health=health,
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    assert health.open == []
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert "dependency-changed" not in [problem["check"] for problem in saved.fields["problems"]]


def test_should_still_write_the_digest_record_when_a_dependency_key_has_no_story_id():
    # Arrange
    health = FakeHealthProblems([HealthProblem(f"{DEPENDENCY_KEY}", "no Story", NOW)])
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        awake=timedelta(minutes=15),
        health=health,
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    assert [record.kind for path, record in records.appended if path == "health.jsonl"] == ["health.digest"]


def test_should_write_one_digest_when_no_digest_record_exists_yet():
    # Arrange
    records, _, _, target = _case(seeded={"labs.jsonl": [_lab()]})
    records.seeded["health.jsonl"] = []

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    assert [record.kind for path, record in records.appended if path == "health.jsonl"] == ["health.digest"]


def test_should_write_ok_true_with_no_item_and_no_wake_when_every_check_is_empty():
    # Arrange
    clean = [
        Record.create(
            "dev",
            "run.state-changed",
            "seed:building",
            {"story_id": STORY, "from": "claimed", "to": "building", "lab_id": LAB},
            NOW - timedelta(minutes=2),
        )
    ]
    records, _, bus, target = _case(
        seeded={RUN_LOG: clean, "health.jsonl": [_digest(minutes_ago=20)]},
        sessions=[make_session(f"{LAB}-dev", Role.DEV, SESSION, PID, story_id=STORY)],
        locks=FakeLocks(held={SESSION}),
        checks=FakeChecks([CheckRun("quality", "completed", "success")]),
    )

    # Act
    answer = target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert saved.fields == {"ok": True, "problems": []}
    assert _items(records) == []
    assert bus.commands == []
    assert answer.to_data() == {"woken": []}


def test_should_write_one_health_item_and_one_wake_when_a_problem_is_new():
    # Arrange
    records, _, bus, target = _case(seeded={"health.jsonl": [_digest(minutes_ago=20)]})

    # Act
    answer = target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    [item] = _items(records)
    assert item.fields["item"] == "health"
    assert item.fields["to"] == DELIVERY_MANAGER
    assert item.fields["ref"] == saved.id
    assert "stale-claim 4-11" in item.fields["summary"]
    assert bus.commands == [WakeAgentCommand(DELIVERY_MANAGER, "health")]
    assert answer.to_data() == {"woken": [DELIVERY_MANAGER]}


def test_should_write_the_record_without_a_second_item_when_the_previous_problem_is_still_unacked():
    # Arrange
    previous = _digest(
        problems=[{"check": "stale-claim", "subject": STORY, "detail": "claimed 30 minutes ago"}],
        minutes_ago=20,
    )
    item = Record.create(
        "runner",
        "inbox.item",
        "runner:health-item:earlier",
        {"to": DELIVERY_MANAGER, "item": "health", "ref": previous.id, "summary": "Health digest found"},
        NOW - timedelta(minutes=20),
    )
    records, _, bus, target = _case(
        seeded={
            "health.jsonl": [previous],
            inbox_log(DELIVERY_MANAGER): [item],
        }
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert saved.fields["ok"] is False
    assert [problem["check"] for problem in saved.fields["problems"]] == ["stale-claim"]
    assert _items(records) == [item]
    assert bus.commands == []


def test_should_keep_the_new_key_when_the_story_already_has_an_unacked_item():
    # Arrange
    key = f"{DEPENDENCY_KEY}6-6:bbbbbbbbbbbb"
    previous = _digest(
        problems=[{"check": "dependency-changed", "subject": "6-6", "detail": "the earlier change"}],
        minutes_ago=20,
    )
    item = Record.create(
        "runner",
        "inbox.item",
        "runner:health-item:earlier",
        {"to": DELIVERY_MANAGER, "item": "health", "ref": previous.id, "summary": "Health digest found"},
        NOW - timedelta(minutes=20),
    )
    health = FakeHealthProblems([HealthProblem(key, "Story 6-6 changed again", NOW)])
    _, _, _, target = _case(
        seeded={
            "health.jsonl": [previous],
            inbox_log(DELIVERY_MANAGER): [item],
        },
        health=health,
    )

    # Act
    answer = target.execute(RunHealthDigestRequest())

    # Assert
    assert [problem.key for problem in health.open] == [key]
    assert (DELIVERY_MANAGER in answer.to_data()["woken"]) is True


def test_should_write_a_second_item_when_the_previous_problem_was_acked():
    # Arrange
    previous = _digest(
        problems=[{"check": "stale-claim", "subject": STORY, "detail": "claimed 30 minutes ago"}],
        minutes_ago=20,
    )
    item = Record.create(
        "runner",
        "inbox.item",
        "runner:health-item:earlier",
        {"to": DELIVERY_MANAGER, "item": "health", "ref": previous.id, "summary": "Health digest found"},
        NOW - timedelta(minutes=20),
    )
    acked = Record.create(
        DELIVERY_MANAGER,
        "inbox.acked",
        "delivery-manager:ack:earlier",
        {"items": [item.id]},
        NOW - timedelta(minutes=10),
    )
    records, _, bus, target = _case(
        seeded={
            "health.jsonl": [previous],
            inbox_log(DELIVERY_MANAGER): [item, acked],
        }
    )

    # Act
    answer = target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    [written] = [record for path, record in records.appended if path == inbox_log(DELIVERY_MANAGER)]
    assert [problem["check"] for problem in saved.fields["problems"]] == ["stale-claim"]
    assert written.fields["ref"] == saved.id
    assert bus.commands == [WakeAgentCommand(DELIVERY_MANAGER, "health")]
    assert answer.to_data() == {"woken": [DELIVERY_MANAGER]}


def test_should_leave_the_item_for_the_tick_when_the_wake_fails():
    # Arrange
    records, _, bus, target = _case(seeded={"health.jsonl": [_digest(minutes_ago=20)]})
    bus.failures = [FactoryError(ErrorCode.UNKNOWN)]

    # Act
    answer = target.execute(RunHealthDigestRequest())

    # Assert
    assert len(_items(records)) == 1
    assert answer.to_data() == {"woken": []}


@pytest.mark.parametrize(
    ("case", "expected", "asked"),
    [
        ("registry", [("health-problem", "registry/sessions.json")], [STAGING_SHA]),
        ("labs", [("health-problem", "labs.jsonl")], [STAGING_SHA]),
        ("staging", [("stale-claim", STORY)], []),
        ("ref", [("stale-claim", STORY), ("health-problem", "origin/staging")], []),
        ("fetch", [("stale-claim", STORY), ("health-problem", "origin/staging")], []),
        ("github", [("stale-claim", STORY), ("health-problem", "origin/staging")], [STAGING_SHA]),
        ("health", [("stale-claim", STORY), ("health-problem", "registry/health.json")], [STAGING_SHA]),
        ("health_log", [("health-problem", "health.jsonl"), ("stale-claim", STORY)], [STAGING_SHA]),
    ],
)
def test_should_still_write_the_digest_and_name_the_file_when_one_read_fails(case, expected, asked):
    # Arrange
    failure = FactoryError(ErrorCode.GITHUB_UNAVAILABLE)
    seeded = {"health.jsonl": [_digest(minutes_ago=20)]}
    failed_fetch = FakeGit(refs={})
    failed_fetch.failures = {"fetch": [failure]}
    changes = {
        "registry": {"registry_error": failure},
        "labs": {"errors": {"labs.jsonl": failure}},
        "staging": {"git": FakeGit(refs={})},
        "ref": {"git": FakeGitRefRaises(failure)},
        "fetch": {"git": failed_fetch},
        "github": {"checks": FakeChecks(error=failure)},
        "health": {"health": FakeHealthProblems(error=failure)},
        "health_log": {"errors": {"health.jsonl": KeyError("id")}},
    }[case]
    records, checks, _, target = _case(seeded=seeded, **changes)

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert saved.kind == "health.digest"
    assert checks.asked == asked
    assert [(problem["check"], problem["subject"]) for problem in saved.fields["problems"]] == expected


def test_should_write_a_digest_that_matches_the_health_schema_when_a_problem_exists(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    records.append("labs.jsonl", _lab())
    records.append(RUN_LOG, _move("claimed", 35, "seed:claimed"))
    target = RunHealthDigestUseCase(
        records,
        FakeRegistry(),
        FakeHealthProblems(),
        FakeGit(refs={}),
        FakeAppToken(),
        FakeChecks(),
        FakeLocks(),
        FakeProcess(),
        FakeBus(),
        FakeClock(NOW, awake_by_moment={NOW - timedelta(minutes=35): timedelta(minutes=35)}),
        tmp_path / "gate",
        FakeConfig(),
        FakeTranscripts(),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = records.records("health.jsonl")
    assert saved.fields["ok"] is False
    assert saved.fields["problems"] == [
        {
            "check": "stale-claim",
            "subject": STORY,
            "detail": "claimed 35 minutes ago with no live Dev Agent session",
        }
    ]


def test_should_not_be_due_when_a_logged_sleep_covers_the_window(tmp_path):
    # Arrange
    now = datetime.now(UTC)
    records = repository(tmp_path, now)
    previous = Record.create(
        "runner",
        "health.digest",
        "seed:digest",
        {"ok": True, "problems": []},
        now - timedelta(minutes=40),
    )
    records.append("health.jsonl", previous)
    records.append(
        SLEEP_LOG,
        Record.create(
            "runner",
            "runner.sleep",
            "seed:sleep",
            {
                "from": (now - timedelta(minutes=35)).isoformat(timespec="milliseconds"),
                "to": (now - timedelta(minutes=5)).isoformat(timespec="milliseconds"),
                "seconds": 1800,
            },
            now - timedelta(minutes=5),
        ),
    )
    target = RunHealthDigestUseCase(
        records,
        FakeRegistry(),
        FakeHealthProblems(),
        FakeGit(refs={}),
        FakeAppToken(),
        FakeChecks(),
        FakeLocks(),
        FakeProcess(),
        FakeBus(),
        SystemClockApi(records),
        tmp_path / "gate",
        FakeConfig(),
        FakeTranscripts(),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    assert records.records("health.jsonl") == [previous]


def test_should_write_stuck_lab_when_a_building_run_is_past_the_window_with_a_live_dev():
    # Arrange
    building = [
        Record.create(
            "dev",
            "run.state-changed",
            "seed:building",
            {"story_id": STORY, "from": "claimed", "to": "building", "lab_id": LAB},
            NOW - timedelta(minutes=40),
        )
    ]
    records, _, _, target = _case(
        seeded={RUN_LOG: building, "health.jsonl": [_digest(minutes_ago=20)]},
        awake_by_moment={NOW - timedelta(minutes=40): timedelta(minutes=40)},
        sessions=[make_session(f"{LAB}-dev", Role.DEV, SESSION, PID, story_id=STORY)],
        locks=FakeLocks(held={SESSION}),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert [(problem["check"], problem["subject"]) for problem in saved.fields["problems"]] == [
        ("stuck-lab", STORY)
    ]


def test_should_write_staging_failing_when_a_staging_check_failed():
    # Arrange
    records, checks, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        checks=FakeChecks([CheckRun("quality", "completed", "failure")]),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert checks.asked == [STAGING_SHA]
    assert [(problem["check"], problem["subject"]) for problem in saved.fields["problems"]] == [
        ("stale-claim", STORY),
        ("staging-failing", "quality"),
    ]


def test_should_skip_a_run_whose_newest_record_has_no_time_and_still_write_the_digest():
    # Arrange
    broken = Record(
        "0199a6f0-04ff-7000-8000-0000000004ff",
        "not-a-time",
        "dev",
        "run.state-changed",
        "seed:broken",
        {"story_id": STORY, "from": "claimed", "to": "building", "lab_id": LAB},
    )
    records, _, _, target = _case(
        seeded={RUN_LOG: [broken], "health.jsonl": [_digest(minutes_ago=20)]},
        sessions=[make_session(f"{LAB}-dev", Role.DEV, SESSION, PID, story_id=STORY)],
        locks=FakeLocks(held={SESSION}),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert saved.fields == {"ok": True, "problems": []}


def test_should_write_no_record_when_the_item_write_fails():
    # Arrange
    records, _, bus, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        append_errors={inbox_log(DELIVERY_MANAGER): FactoryError(ErrorCode.LOCK_TIMEOUT)},
    )

    # Act
    answer = target.execute(RunHealthDigestRequest())

    # Assert
    assert records.appended == []
    assert bus.commands == []
    assert answer.to_data() == {"woken": []}


def test_should_write_no_second_item_or_wake_when_a_second_runner_runs_in_the_same_minute(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    records.append("labs.jsonl", _lab())
    records.append(RUN_LOG, _move("claimed", 35, "seed:claimed"))
    records.append("health.jsonl", _digest(minutes_ago=20))
    clock = FakeClock(
        NOW,
        awake_by_moment={
            NOW - timedelta(minutes=35): timedelta(minutes=35),
            NOW: timedelta(seconds=40),
        },
    )
    clock.awake = timedelta(minutes=20)
    bus = FakeBus()
    target = RunHealthDigestUseCase(
        records,
        FakeRegistry(),
        FakeHealthProblems(),
        FakeGit(refs={}),
        FakeAppToken(),
        FakeChecks(),
        FakeLocks(),
        FakeProcess(),
        bus,
        clock,
        tmp_path / "gate",
        FakeConfig(),
        FakeTranscripts(),
    )

    # Act
    target.execute(RunHealthDigestRequest())
    clock.wall = NOW + timedelta(seconds=40)
    target.execute(RunHealthDigestRequest())

    # Assert
    assert len(records.records("health.jsonl")) == 2
    assert len(records.records(inbox_log(DELIVERY_MANAGER))) == 1
    assert bus.commands == [WakeAgentCommand(DELIVERY_MANAGER, "health")]


def test_should_write_a_digest_in_one_loop_when_a_building_run_has_no_live_validator():
    # Arrange
    records, _, bus, target = _case(
        seeded={
            "labs.jsonl": [_lab()],
            "health.jsonl": [_digest(minutes_ago=1)],
            RUN_LOG: [
                _move("claimed", 6, "seed:claimed"),
                _move("building", 5, "seed:building"),
                _result(),
            ],
        },
        awake=timedelta(minutes=1),
    )

    # Act
    answer = target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert [(problem["check"], problem["subject"]) for problem in saved.fields["problems"]] == [
        ("stuck-lab", STORY)
    ]
    [item] = _items(records)
    assert "stuck-lab 4-11" in item.fields["summary"]
    assert bus.commands == [WakeAgentCommand(DELIVERY_MANAGER, "health")]
    assert answer.to_data() == {"woken": [DELIVERY_MANAGER]}


def test_should_name_the_oldest_item_and_child_command_without_killing_when_a_busy_agent_stalls(tmp_path):
    # Arrange
    transcript = tmp_path / "session.jsonl"
    transcript.touch()
    moment = (NOW - timedelta(minutes=25)).timestamp()
    os.utime(transcript, (moment, moment))
    item = Record.create("po", "inbox.item", "item-1", {"to": "po"}, NOW - timedelta(minutes=25))
    busy = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BUSY, story_id=None)
    process = FakeProcess(children_of={PID: [9001]}, commands={9001: "claude -p slow build"})
    records, _, _, target = _case(
        seeded={
            "health.jsonl": [_digest(minutes_ago=20)],
            inbox_log("po"): [item],
        },
        sessions=[busy],
        locks=FakeLocks(held={SESSION}),
        process=process,
        transcripts=FakeTranscripts({SESSION: transcript}),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    [problem] = [entry for entry in saved.fields["problems"] if entry["check"] == "hung-session"]
    assert problem["subject"] == "po"
    assert item.id in problem["detail"]
    assert "claude -p slow build" in problem["detail"]
    assert process.terminated == []
    assert process.killed == []


def test_should_use_busy_no_progress_min_when_the_config_sets_two_minutes(tmp_path):
    # Arrange
    transcript = tmp_path / "session.jsonl"
    transcript.touch()
    moment = (NOW - timedelta(minutes=3)).timestamp()
    os.utime(transcript, (moment, moment))
    item = Record.create("po", "inbox.item", "item-1", {"to": "po"}, NOW - timedelta(minutes=3))
    busy = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BUSY, story_id=None)
    records, _, _, target = _case(
        seeded={
            "health.jsonl": [_digest(minutes_ago=20)],
            inbox_log("po"): [item],
        },
        sessions=[busy],
        locks=FakeLocks(held={SESSION}),
        process=FakeProcess(),
        transcripts=FakeTranscripts({SESSION: transcript}),
        config=FakeConfig(busy_no_progress_min=2),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert "hung-session" in [problem["check"] for problem in saved.fields["problems"]]


def test_should_name_a_busy_agent_with_no_unacked_item_when_its_child_outlasts_the_window():
    # Arrange: the wedged DM shape — busy on a child shell, no inbox item, the direct message only in
    # the dm Channel.
    busy = make_session(
        "delivery-manager", Role.DELIVERY_MANAGER, SESSION, PID, status=SessionStatus.BUSY, story_id=None
    )
    process = FakeProcess(children_of={PID: [9001]}, commands={9001: "claude -p grade"}, ages={9001: 22 * 60})
    records, _, bus, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        sessions=[busy],
        locks=FakeLocks(held={SESSION}),
        process=process,
        config=FakeConfig(busy_no_progress_min=5),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    [problem] = [entry for entry in saved.fields["problems"] if entry["check"] == "hung-session"]
    assert problem["subject"] == "delivery-manager"
    assert "claude -p grade" in problem["detail"]
    assert "22 minutes" in problem["detail"]
    [item] = [record for path, record in records.appended if path == inbox_log("delivery-manager")]
    assert item.fields["item"] == "health"
    assert [type(command).__name__ for command in bus.commands] == ["WakeAgentCommand"]
    assert (process.terminated, process.killed) == ([], [])


def test_should_keep_the_fifteen_minute_clock_on_the_last_scheduled_digest_after_an_early_write():
    # Arrange
    scheduled = _digest(minutes_ago=20)
    early = _digest(minutes_ago=1, request_id="runner:health-early:2026-11-02T08:59")
    records, checks, _, target = _case(
        seeded={"health.jsonl": [scheduled, early]},
        awake_by_moment={
            NOW - timedelta(minutes=20): timedelta(minutes=20),
            NOW - timedelta(minutes=1): timedelta(minutes=1),
        },
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    assert checks.asked == [STAGING_SHA]
    assert [record.kind for path, record in records.appended if path == "health.jsonl"] == ["health.digest"]


def test_should_not_re_item_a_healed_acked_agent_row_on_a_non_due_pass():
    # Arrange
    scheduled = _digest(minutes_ago=14)
    early = _digest(
        problems=[{"check": "blocked-session", "subject": "po", "detail": "waiting for the User"}],
        minutes_ago=1,
        request_id="runner:health-early:2026-11-02T08:59",
    )
    item = Record.create(
        "runner",
        "inbox.item",
        "runner:health-item:early",
        {"to": DELIVERY_MANAGER, "item": "health", "ref": early.id, "summary": "Health digest found"},
        NOW - timedelta(minutes=1),
    )
    acked = Record.create(
        DELIVERY_MANAGER,
        "inbox.acked",
        "delivery-manager:ack:early",
        {"items": [item.id]},
        NOW - timedelta(seconds=30),
    )
    records, _, bus, target = _case(
        seeded={
            "health.jsonl": [scheduled, early],
            inbox_log(DELIVERY_MANAGER): [item, acked],
        },
        awake_by_moment={
            NOW - timedelta(minutes=14): timedelta(minutes=14),
            NOW - timedelta(minutes=1): timedelta(minutes=1),
        },
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    assert records.appended == []
    assert bus.commands == []


def test_should_write_one_blocked_session_row_and_one_dm_item_when_an_agent_is_blocked():
    # Arrange
    blocked = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BLOCKED, story_id=None)
    records, _, bus, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        sessions=[blocked],
        locks=FakeLocks(held={SESSION}),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert ("blocked-session", "po") in [
        (problem["check"], problem["subject"]) for problem in saved.fields["problems"]
    ]
    [item] = _items(records)
    assert item.fields["ref"] == saved.id
    assert "blocked-session po" in item.fields["summary"]
    assert bus.commands == [WakeAgentCommand(DELIVERY_MANAGER, "health")]


def test_should_report_a_help_request_to_an_absent_helper_when_the_loop_runs():
    # Arrange
    request = Record.create(
        "lab-1-dev",
        "help.opened",
        "seed:help:1",
        {"step": "lab", "helpers": ["po"]},
        NOW - timedelta(minutes=1),
    )
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)], HELP_LOG: [request]},
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    [problem] = [entry for entry in saved.fields["problems"] if entry["check"] == "health-problem"]
    assert problem["subject"] == f"po:{request.id}"
    assert f"help request {request.id} has no live session" in problem["detail"]


def test_should_name_the_oldest_of_two_child_commands_when_a_busy_agent_stalls(tmp_path):
    # Arrange
    transcript = tmp_path / "session.jsonl"
    transcript.touch()
    moment = (NOW - timedelta(minutes=25)).timestamp()
    os.utime(transcript, (moment, moment))
    item = Record.create("po", "inbox.item", "item-1", {"to": "po"}, NOW - timedelta(minutes=25))
    busy = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BUSY, story_id=None)
    process = FakeProcess(
        children_of={PID: [9000, 9001, 9002]},
        commands={9000: "caffeinate -i -t 300", 9001: "claude -p oldest", 9002: "claude -p newer"},
    )
    records, _, _, target = _case(
        seeded={
            "health.jsonl": [_digest(minutes_ago=20)],
            inbox_log("po"): [item],
        },
        sessions=[busy],
        locks=FakeLocks(held={SESSION}),
        process=process,
        transcripts=FakeTranscripts({SESSION: transcript}),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    [problem] = [entry for entry in saved.fields["problems"] if entry["check"] == "hung-session"]
    assert "claude -p oldest" in problem["detail"]
    assert "claude -p newer" not in problem["detail"]
    assert "caffeinate" not in problem["detail"]


def test_should_item_only_the_new_agent_row_when_an_acked_scheduled_row_still_rides_the_digest():
    # Arrange
    scheduled = _digest(
        problems=[{"check": "stale-claim", "subject": STORY, "detail": "claimed 35 minutes ago"}],
        minutes_ago=14,
    )
    item = Record.create(
        "runner",
        "inbox.item",
        "runner:health-item:earlier",
        {"to": DELIVERY_MANAGER, "item": "health", "ref": scheduled.id, "summary": "Health digest found"},
        NOW - timedelta(minutes=14),
    )
    acked = Record.create(
        DELIVERY_MANAGER,
        "inbox.acked",
        "delivery-manager:ack:earlier",
        {"items": [item.id]},
        NOW - timedelta(minutes=13),
    )
    blocked = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BLOCKED, story_id=None)
    records, _, _, target = _case(
        seeded={
            "health.jsonl": [scheduled],
            f"runs/{STORY}/state.jsonl": [_move("claimed", 35, "dm:claimed")],
            inbox_log(DELIVERY_MANAGER): [item, acked],
        },
        sessions=[blocked],
        locks=FakeLocks(held={SESSION}),
        awake_by_moment={
            NOW - timedelta(minutes=14): timedelta(minutes=14),
            NOW - timedelta(minutes=35): timedelta(minutes=35),
        },
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert [problem["check"] for problem in saved.fields["problems"]] == ["blocked-session", "stale-claim"]
    [written] = [
        record
        for record in records.records(inbox_log(DELIVERY_MANAGER))
        if record.kind == "inbox.item" and record.id != item.id
    ]
    assert "blocked-session po" in written.fields["summary"]
    assert "stale-claim 4-11" not in written.fields["summary"]


def test_should_not_re_item_a_standing_acked_agent_row_when_no_digest_is_due():
    # Arrange: the Delivery Manager acked the item, and the PO still waits at its prompt.
    blocked = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BLOCKED, story_id=None)
    early = _digest(
        problems=[{"check": "blocked-session", "subject": "po", "detail": "waiting for the User"}],
        minutes_ago=1,
        request_id="runner:health-early:2026-11-02T08:59",
    )
    item = Record.create(
        "runner",
        "inbox.item",
        "runner:health-item:early",
        {"to": DELIVERY_MANAGER, "item": "health", "ref": early.id, "summary": "Health digest found"},
        NOW - timedelta(minutes=1),
    )
    acked = Record.create(
        DELIVERY_MANAGER,
        "inbox.acked",
        "delivery-manager:ack:early",
        {"items": [item.id]},
        NOW - timedelta(seconds=30),
    )
    records, _, bus, target = _case(
        seeded={
            "health.jsonl": [_digest(minutes_ago=14), early],
            inbox_log(DELIVERY_MANAGER): [item, acked],
        },
        sessions=[blocked],
        locks=FakeLocks(held={SESSION}),
        awake_by_moment={
            NOW - timedelta(minutes=14): timedelta(minutes=14),
            NOW - timedelta(minutes=1): timedelta(minutes=1),
        },
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    assert records.appended == []
    assert bus.commands == []


def test_should_write_the_blocked_session_row_on_a_non_due_pass():
    # Arrange
    blocked = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BLOCKED, story_id=None)
    records, checks, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=14)]},
        sessions=[blocked],
        locks=FakeLocks(held={SESSION}),
        awake_by_moment={NOW - timedelta(minutes=14): timedelta(minutes=14)},
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert saved.request_id.startswith("runner:health-early:")
    assert checks.asked == []
    assert ("blocked-session", "po") in [
        (problem["check"], problem["subject"]) for problem in saved.fields["problems"]
    ]


def test_should_write_the_help_request_row_on_a_non_due_pass():
    # Arrange
    request = Record.create(
        "lab-1-dev",
        "help.opened",
        "seed:help:1",
        {"step": "lab", "helpers": ["po"]},
        NOW - timedelta(minutes=1),
    )
    records, checks, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=14)], HELP_LOG: [request]},
        awake_by_moment={NOW - timedelta(minutes=14): timedelta(minutes=14)},
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert saved.request_id.startswith("runner:health-early:")
    assert checks.asked == []
    assert ("health-problem", f"po:{request.id}") in [
        (problem["check"], problem["subject"]) for problem in saved.fields["problems"]
    ]


def test_should_skip_a_blocked_entry_whose_session_is_no_longer_live():
    # Arrange
    drowned = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BLOCKED, story_id=None)
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
        sessions=[drowned],
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert "blocked-session" not in [problem["check"] for problem in saved.fields["problems"]]


def test_should_skip_a_busy_entry_whose_session_is_no_longer_live():
    # Arrange
    drowned = make_session(
        "po",
        Role.PO,
        SESSION,
        PID,
        status=SessionStatus.BUSY,
        story_id=None,
        started_at=NOW - timedelta(minutes=30),
    )
    item = Record.create("po", "inbox.item", "item-1", {"to": "po"}, NOW - timedelta(minutes=30))
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)], inbox_log("po"): [item]},
        sessions=[drowned],
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    assert "hung-session" not in [problem["check"] for problem in saved.fields["problems"]]


def test_should_report_a_message_item_when_its_agent_has_no_live_session():
    # Arrange
    review_lead = make_session(
        "review-lead", Role.REVIEW_LEAD, SESSION, PID, status=SessionStatus.IDLE, story_id=None
    )
    item = Record.create(
        "po",
        "inbox.item",
        "po:channel-item:message-1:review-lead",
        {"to": "review-lead", "item": "message", "ref": "message-1", "summary": "Review the Plan PR"},
        NOW - timedelta(minutes=2),
    )
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)], inbox_log("review-lead"): [item]},
        sessions=[review_lead],
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    [problem] = [entry for entry in saved.fields["problems"] if entry["check"] == "health-problem"]
    assert problem["subject"] == f"review-lead:{item.id}"
    assert "no live session" in problem["detail"]


def test_should_name_a_duplicate_agent_once_when_a_non_due_pass_items_it():
    # Arrange
    first = make_session("po", Role.PO, SESSION, PID, status=SessionStatus.BLOCKED, story_id=None)
    second = make_session("po", Role.PO, "second-session", 48212, status=SessionStatus.BLOCKED, story_id=None)
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=14)]},
        sessions=[first, second],
        locks=FakeLocks(held={SESSION, "second-session"}),
        awake_by_moment={NOW - timedelta(minutes=14): timedelta(minutes=14)},
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [written] = [
        record for record in records.records(inbox_log(DELIVERY_MANAGER)) if record.kind == "inbox.item"
    ]
    assert written.fields["summary"].count("blocked-session po") == 1


def test_should_send_a_health_item_to_the_operations_director_for_an_obligation_problem():
    # Arrange
    key = "run:1-2:validating:rec-1"
    overdue = Record.create(
        "runner",
        OBLIGATION_RECORD,
        f"{OBLIGATION_KEY}{key}:health",
        {
            "obligation": key,
            "owner": DELIVERY_MANAGER,
            "opened_by": "rec-1",
            "deadline": (NOW - timedelta(minutes=1)).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "action": "health",
            "attempt": 2,
            "story_id": "1-2",
        },
        NOW - timedelta(minutes=1),
    )
    health = FakeHealthProblems([HealthProblem(f"{OBLIGATION_KEY}{key}", "the row is overdue", NOW)])
    records, _, bus, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)], "obligations.jsonl": [overdue]},
        awake=timedelta(minutes=20),
        health=health,
    )

    # Act
    answer = target.execute(RunHealthDigestRequest())

    # Assert
    [item] = records.records(inbox_log("operations-director"))
    [dm_item] = [
        record for record in records.records(inbox_log(DELIVERY_MANAGER)) if record.kind == "inbox.item"
    ]
    [digest] = [record for path, record in records.appended if path == "health.jsonl"]
    assert (item.fields["to"], item.fields["item"], item.fields["ref"]) == (
        "operations-director",
        "health",
        digest.id,
    )
    assert dm_item.fields["ref"] == digest.id
    assert "stale-claim" in dm_item.fields["summary"]
    assert key not in dm_item.fields["summary"]
    assert key in item.fields["summary"]
    assert "stale-claim" not in item.fields["summary"]
    assert WakeAgentCommand("operations-director", "health") in bus.commands
    assert "operations-director" in answer.to_data()["woken"]


def test_should_keep_the_health_item_request_id_within_128_characters_for_a_long_obligation_key():
    # Arrange
    story = "s" * 70
    key = f"run:{story}:validating:rec-1"
    overdue = Record.create(
        "runner",
        OBLIGATION_RECORD,
        f"{OBLIGATION_KEY}{key}:health",
        {
            "obligation": key,
            "owner": DELIVERY_MANAGER,
            "opened_by": "rec-1",
            "deadline": (NOW - timedelta(minutes=1)).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "action": "health",
            "attempt": 2,
            "story_id": story,
        },
        NOW - timedelta(minutes=1),
    )
    health = FakeHealthProblems([HealthProblem(f"{OBLIGATION_KEY}{key}", "the row is overdue", NOW)])
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)], "obligations.jsonl": [overdue]},
        awake=timedelta(minutes=20),
        health=health,
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [item] = records.records(inbox_log("operations-director"))
    [digest] = [record for path, record in records.appended if path == "health.jsonl"]
    assert len(item.request_id) <= 128
    assert item.fields["ref"] == digest.id


def test_should_write_no_second_operations_director_item_when_the_previous_one_is_unacked():
    # Arrange
    key = "run:1-2:validating:rec-1"
    previous = _digest(
        problems=[{"check": "obligation-overdue", "subject": key, "detail": "the row is overdue"}],
        minutes_ago=20,
    )
    od_item = Record.create(
        "runner",
        "inbox.item",
        f"{OBLIGATION_KEY}{key}:health-item:{previous.id}",
        {
            "to": "operations-director",
            "item": "health",
            "ref": previous.id,
            "summary": "Health digest found obligation-overdue",
        },
        NOW - timedelta(minutes=19),
    )
    overdue = Record.create(
        "runner",
        OBLIGATION_RECORD,
        f"{OBLIGATION_KEY}{key}:health",
        {
            "obligation": key,
            "owner": DELIVERY_MANAGER,
            "opened_by": "rec-1",
            "deadline": (NOW - timedelta(minutes=1)).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "action": "health",
            "attempt": 2,
            "story_id": "1-2",
        },
        NOW - timedelta(minutes=1),
    )
    health = FakeHealthProblems([HealthProblem(f"{OBLIGATION_KEY}{key}", "the row is overdue", NOW)])
    records, _, _, target = _case(
        seeded={
            "health.jsonl": [previous],
            "obligations.jsonl": [overdue],
            inbox_log("operations-director"): [od_item],
        },
        awake=timedelta(minutes=20),
        health=health,
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    assert records.records(inbox_log("operations-director")) == [od_item]


def test_should_write_the_dm_item_when_the_operations_director_inbox_is_unreadable():
    # Arrange
    previous = _digest(
        problems=[{"check": "stale-claim", "subject": STORY, "detail": "claimed with no live Dev"}],
        minutes_ago=20,
    )
    records, _, bus, target = _case(
        seeded={"health.jsonl": [previous]},
        awake=timedelta(minutes=20),
        errors={inbox_log("operations-director"): OSError("the file is broken")},
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [item] = [
        record for record in records.records(inbox_log(DELIVERY_MANAGER)) if record.kind == "inbox.item"
    ]
    assert item.fields["item"] == "health"
    assert WakeAgentCommand(DELIVERY_MANAGER, "health") in bus.commands


def test_should_write_the_operations_director_item_when_the_delivery_manager_inbox_is_unreadable():
    # Arrange
    key = "run:1-2:validating:rec-1"
    overdue = Record.create(
        "runner",
        OBLIGATION_RECORD,
        f"{OBLIGATION_KEY}{key}:health",
        {
            "obligation": key,
            "owner": DELIVERY_MANAGER,
            "opened_by": "rec-1",
            "deadline": (NOW - timedelta(minutes=1)).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "action": "health",
            "attempt": 2,
            "story_id": "1-2",
        },
        NOW - timedelta(minutes=1),
    )
    health = FakeHealthProblems([HealthProblem(f"{OBLIGATION_KEY}{key}", "the row is overdue", NOW)])
    records, _, bus, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)], "obligations.jsonl": [overdue]},
        awake=timedelta(minutes=20),
        health=health,
        errors={inbox_log(DELIVERY_MANAGER): OSError("the file is broken")},
        append_errors={inbox_log(DELIVERY_MANAGER): OSError("the file is broken")},
    )

    # Act
    answer = target.execute(RunHealthDigestRequest())

    # Assert
    [item] = records.records(inbox_log("operations-director"))
    [digest] = [record for path, record in records.appended if path == "health.jsonl"]
    assert (item.fields["to"], item.fields["item"], item.fields["ref"]) == (
        "operations-director",
        "health",
        digest.id,
    )
    assert key in item.fields["summary"]
    assert [record for path, record in records.appended if path == inbox_log(DELIVERY_MANAGER)] == []
    assert WakeAgentCommand("operations-director", "health") in bus.commands
    assert "operations-director" in answer.to_data()["woken"]


def test_should_keep_a_dependency_key_when_the_delivery_manager_item_is_refused():
    # Arrange
    dependency = f"{DEPENDENCY_KEY}6-6:aaaaaaaaaaaa"
    key = "run:1-2:validating:rec-1"
    health = FakeHealthProblems(
        [
            HealthProblem(dependency, "Story 6-6 changed", NOW),
            HealthProblem(f"{OBLIGATION_KEY}{key}", "the row is overdue", NOW),
        ]
    )
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)], "obligations.jsonl": [_dm_obligation(key)]},
        awake=timedelta(minutes=20),
        health=health,
        errors={inbox_log(DELIVERY_MANAGER): OSError("the file is broken")},
        append_errors={inbox_log(DELIVERY_MANAGER): OSError("the file is broken")},
    )
    clock = target._clock

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    assert dependency in [problem.key for problem in health.open]
    assert [record for path, record in records.appended if path == inbox_log(DELIVERY_MANAGER)] == []
    [od_item] = records.records(inbox_log("operations-director"))

    # Arrange the next good pass: the fault clears and the gate is due again.
    records.errors.clear()
    records.append_errors.clear()
    clock.awake = timedelta(minutes=40)

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [dm_item] = [
        record for record in records.records(inbox_log(DELIVERY_MANAGER)) if record.kind == "inbox.item"
    ]
    assert "dependency-changed 6-6" in dm_item.fields["summary"]
    assert dependency not in [problem.key for problem in health.open]
    assert records.records(inbox_log("operations-director")) == [od_item]


def test_should_write_no_item_or_digest_when_the_operations_director_item_is_refused():
    # Arrange
    dependency = f"{DEPENDENCY_KEY}6-6:aaaaaaaaaaaa"
    key = "run:1-2:validating:rec-1"
    health = FakeHealthProblems(
        [
            HealthProblem(dependency, "Story 6-6 changed", NOW),
            HealthProblem(f"{OBLIGATION_KEY}{key}", "the row is overdue", NOW),
        ]
    )
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)], "obligations.jsonl": [_dm_obligation(key)]},
        awake=timedelta(minutes=20),
        health=health,
        append_errors={inbox_log("operations-director"): OSError("the disk is full")},
    )
    clock = target._clock

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    assert [record for path, record in records.appended if path == inbox_log(DELIVERY_MANAGER)] == []
    assert [record for path, record in records.appended if path == "health.jsonl"] == []
    assert dependency in [problem.key for problem in health.open]

    # Arrange the next good pass: the disk is free and the gate is due again.
    records.append_errors.clear()
    clock.awake = timedelta(minutes=40)

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [dm_item] = [
        record for record in records.records(inbox_log(DELIVERY_MANAGER)) if record.kind == "inbox.item"
    ]
    [od_item] = records.records(inbox_log("operations-director"))
    assert "dependency-changed 6-6" in dm_item.fields["summary"]
    assert _subject_of(od_item) == key
    assert dependency not in [problem.key for problem in health.open]


def test_should_write_the_dm_item_without_a_second_od_item_when_the_dm_item_is_refused():
    # Arrange
    dependency = f"{DEPENDENCY_KEY}6-6:aaaaaaaaaaaa"
    key = "run:1-2:validating:rec-1"
    health = FakeHealthProblems(
        [
            HealthProblem(dependency, "Story 6-6 changed", NOW),
            HealthProblem(f"{OBLIGATION_KEY}{key}", "the row is overdue", NOW),
        ]
    )
    records, _, _, target = _case(
        seeded={"health.jsonl": [_digest(minutes_ago=20)], "obligations.jsonl": [_dm_obligation(key)]},
        awake=timedelta(minutes=20),
        health=health,
        append_errors={inbox_log(DELIVERY_MANAGER): OSError("the disk is full")},
    )
    clock = target._clock

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [od_item] = records.records(inbox_log("operations-director"))
    assert _subject_of(od_item) == key
    assert [record for path, record in records.appended if path == inbox_log(DELIVERY_MANAGER)] == []
    assert dependency in [problem.key for problem in health.open]

    # Arrange the next good pass: the disk is free and the gate is due again.
    records.append_errors.clear()
    clock.awake = timedelta(minutes=40)

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [dm_item] = [
        record for record in records.records(inbox_log(DELIVERY_MANAGER)) if record.kind == "inbox.item"
    ]
    assert "dependency-changed 6-6" in dm_item.fields["summary"]
    assert dependency not in [problem.key for problem in health.open]
    assert records.records(inbox_log("operations-director")) == [od_item]


def test_should_skip_the_operations_director_item_on_a_read_fault_and_resume_it():
    # Arrange
    key = "run:1-2:validating:rec-1"
    previous = _digest(
        problems=[{"check": "obligation-overdue", "subject": key, "detail": "the row is overdue"}],
        minutes_ago=20,
    )
    overdue = Record.create(
        "runner",
        OBLIGATION_RECORD,
        f"{OBLIGATION_KEY}{key}:health",
        {
            "obligation": key,
            "owner": DELIVERY_MANAGER,
            "opened_by": "rec-1",
            "deadline": (NOW - timedelta(minutes=1)).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "action": "health",
            "attempt": 2,
            "story_id": "1-2",
        },
        NOW - timedelta(minutes=1),
    )
    health = FakeHealthProblems([HealthProblem(f"{OBLIGATION_KEY}{key}", "the row is overdue", NOW)])
    records, _, _, target = _case(
        seeded={"health.jsonl": [previous], "obligations.jsonl": [overdue]},
        awake=timedelta(minutes=20),
        health=health,
        errors={inbox_log("operations-director"): OSError("the file is broken")},
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [dm_item] = [
        record for record in records.records(inbox_log(DELIVERY_MANAGER)) if record.kind == "inbox.item"
    ]
    assert key in dm_item.fields["summary"]
    assert [record for path, record in records.appended if path == inbox_log("operations-director")] == []

    # Arrange the next pass: the fault is gone and the DM item is acked.
    records.errors.pop(inbox_log("operations-director"))
    records.append(
        inbox_log(DELIVERY_MANAGER),
        Record.create(
            DELIVERY_MANAGER,
            "inbox.acked",
            "dm:ack:obligation",
            {"items": [dm_item.id]},
            NOW,
        ),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [od_item] = records.records(inbox_log("operations-director"))
    assert key in od_item.fields["summary"]


@pytest.mark.parametrize(
    ("subject", "awake_minutes", "rings"),
    [("battery", 20, False), ("battery", 121, True), ("sync:main-staging", 20, True)],
    ids=["quiet", "reminder", "other-kind"],
)
def test_should_ring_an_acked_problem_again_only_when_it_is_not_quiet_or_a_reminder_is_due(
    subject, awake_minutes, rings
):
    # Arrange
    entry = {"check": "health-problem", "subject": subject, "detail": "It stands."}
    previous = _digest(problems=[entry])
    item = Record.create(
        "runner",
        "inbox.item",
        "runner:health-item:earlier",
        {
            "to": DELIVERY_MANAGER,
            "item": "health",
            "ref": previous.id,
            "summary": f"Health digest found health-problem {subject}",
        },
        NOW - timedelta(minutes=20),
    )
    acked = Record.create(
        DELIVERY_MANAGER,
        "inbox.acked",
        "delivery-manager:ack:earlier",
        {"items": [item.id]},
        NOW - timedelta(minutes=10),
    )
    records, _, bus, target = _case(
        seeded={
            "health.jsonl": [previous],
            inbox_log(DELIVERY_MANAGER): [item, acked],
            RUN_LOG: [],
        },
        awake=timedelta(minutes=awake_minutes),
        health=FakeHealthProblems([HealthProblem(subject, "It stands.", NOW - timedelta(hours=3))]),
    )

    # Act
    target.execute(RunHealthDigestRequest())

    # Assert
    [saved] = [record for path, record in records.appended if path == "health.jsonl"]
    written = [record for path, record in records.appended if path == inbox_log(DELIVERY_MANAGER)]
    assert [problem["subject"] for problem in saved.fields["problems"]] == [subject]
    assert (len(written), len(bus.commands)) == ((1, 1) if rings else (0, 0))
