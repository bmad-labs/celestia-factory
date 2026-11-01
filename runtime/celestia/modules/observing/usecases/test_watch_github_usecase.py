import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from celestia.modules.observing.models.requests.watch_github_request import WatchGitHubRequest
from celestia.modules.observing.usecases.fakes import (
    FakeConfig,
    FakeGitHub,
    FakeJournal,
    FakeSnapshots,
)
from celestia.modules.observing.usecases.watch_github_usecase import WatchGitHubUseCase
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.escalation import ESCALATION_LOG
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.github_objects import IssueComment
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
OPENED = datetime(2026, 11, 2, 8, 0, tzinfo=UTC)
ANSWER = datetime(2026, 11, 2, 8, 30, tzinfo=UTC)
ISSUE = 57
OPENER = "delivery-manager"
DESIGNS = (
    Path(__file__).resolve().parents[5]
    / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    / "designs/06-data-modeling"
)


def _records(tmp_path) -> JsonlRecordRepository:
    return JsonlRecordRepository(tmp_path, FakeJournal(), JsonschemaValidator(), lambda: NOW)


def _seed_escalation(records, issue: int = ISSUE, request_id: str = "dm:escalation:1") -> None:
    fields = {
        "issue": issue,
        "escalation_kind": "decision",
        "question": "Should a locked account unlock by itself after 15 minutes?",
        "context": "The Lab built a timer.",
        "options": ["Unlock after 15 minutes", "Admin unlocks only"],
        "recommendation": "Unlock after 15 minutes",
        "default": "The Story waits",
        "default_safe": False,
        "deadline": "2026-11-03T08:00:00Z",
    }
    records.append(ESCALATION_LOG, Record.create(OPENER, "escalation.opened", request_id, fields, OPENED))


def _comment(number: int = 1003, author: str = "octocat", created_at: datetime = ANSWER) -> IssueComment:
    return IssueComment(
        number, author, created_at, f"https://github.com/acme/shop/issues/{ISSUE}#issuecomment-{number}"
    )


def _target(records, github=None, snapshots=None, config=None, woken=None):
    """The real record store and bus; each wake notes its command and the items its receiver holds."""
    bus = CommandBus()
    woken = woken if woken is not None else []

    def wake(command):
        woken.append((command, len(records.records(inbox_log(command.agent_id)))))

    bus.register(WakeAgentCommand, wake)
    return WatchGitHubUseCase(
        github or FakeGitHub(),
        records,
        snapshots or FakeSnapshots(),
        config or FakeConfig(),
        bus,
        lambda: NOW,
    )


def test_should_write_one_user_reply_item_and_wake_the_opener_when_the_user_comments(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    github = FakeGitHub(comments={ISSUE: (_comment(),)})
    woken = []
    target = _target(records, github, woken=woken)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    items = records.records(inbox_log(OPENER))
    assert [item.kind for item in items] == ["inbox.item"]
    assert items[0].fields["item"] == "user-reply"
    assert items[0].fields["ref"] == _comment().url
    assert result.to_data() == {"recorded": 1, "kind": "user-reply", "ids": [items[0].id]}
    assert woken == [(WakeAgentCommand(OPENER, "user-reply"), 1)]


def test_should_move_the_cursor_and_write_the_design_document_when_a_comment_is_reported(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    snapshots = FakeSnapshots()
    target = _target(records, FakeGitHub(comments={ISSUE: (_comment(),)}), snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    common = json.loads((DESIGNS / "_common.schema.json").read_text(encoding="utf-8"))
    schema = json.loads((DESIGNS / "github-watch.schema.json").read_text(encoding="utf-8"))
    registry = Registry().with_resources(
        [
            (common["$id"], Resource.from_contents(common)),
            (schema["$id"], Resource.from_contents(schema)),
        ]
    )
    Draft202012Validator(schema, registry=registry).validate(snapshots.document)
    assert snapshots.document["escalations"] == [{"issue": ISSUE, "seen_until": "2026-11-02T08:30:00Z"}]


def test_should_write_no_second_item_when_the_loop_was_lost_after_its_read(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    github = FakeGitHub(comments={ISSUE: (_comment(),)})
    target = _target(records, github, snapshots=FakeSnapshots())
    target.execute(WatchGitHubRequest())
    woken = []
    lost = _target(records, github, snapshots=FakeSnapshots(), woken=woken)

    # Act
    lost.execute(WatchGitHubRequest())

    # Assert
    assert len(records.records(inbox_log(OPENER))) == 1
    assert github.asked == [ISSUE, ISSUE]
    assert woken == []


def test_should_read_from_the_saved_cursor_when_the_next_loop_runs(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    snapshots = FakeSnapshots()
    target = _target(records, FakeGitHub(comments={ISSUE: (_comment(),)}), snapshots=snapshots)
    target.execute(WatchGitHubRequest())
    later = IssueComment(1004, "octocat", datetime(2026, 11, 2, 8, 45, tzinfo=UTC), _comment(1004).url)
    github = FakeGitHub(comments={ISSUE: (_comment(), later)})

    # Act
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert [item.fields["ref"] for item in records.records(inbox_log(OPENER))] == [
        _comment().url,
        later.url,
    ]
    assert snapshots.document["escalations"] == [{"issue": ISSUE, "seen_until": "2026-11-02T08:45:00Z"}]


def test_should_report_no_comment_when_the_factory_wrote_it(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    target = _target(records, FakeGitHub(comments={ISSUE: (_comment(author="celestia-factory[bot]"),)}))

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert records.records(inbox_log(OPENER)) == []


def test_should_report_nothing_when_the_escalation_was_answered(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    github = FakeGitHub(comments={ISSUE: (_comment(),)})
    target = _target(records, github)
    _answer(records)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.asked == []
    assert records.records(inbox_log(OPENER)) == []


def test_should_report_nothing_when_the_config_does_not_load(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    github = FakeGitHub(comments={ISSUE: (_comment(),)})
    config = FakeConfig(error=FactoryError(ErrorCode.CONFIG_INVALID))
    target = _target(records, github, config=config)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    assert github.asked == []
    assert result.to_data()["recorded"] == 0


def test_should_drop_the_entry_when_an_escalation_closed(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    snapshots = FakeSnapshots(
        document={
            "issues_since": "2026-11-02T08:00:00Z",
            "escalations": [
                {"issue": ISSUE, "seen_until": "2026-11-02T08:30:00Z"},
                {"issue": 42, "seen_until": "2026-11-02T08:30:00Z"},
            ],
            "silver_prs": [],
            "updated_at": "2026-11-02T08:30:00Z",
        }
    )
    target = _target(records, FakeGitHub(), snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert snapshots.document["escalations"] == [{"issue": ISSUE, "seen_until": "2026-11-02T08:30:00Z"}]


def test_should_write_no_snapshot_when_the_cursor_did_not_move(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    snapshots = FakeSnapshots(
        document={
            "issues_since": "2026-11-02T08:00:00Z",
            "escalations": [{"issue": ISSUE, "seen_until": "2026-11-02T08:30:00Z"}],
            "silver_prs": [],
            "updated_at": "2026-11-02T08:30:00Z",
        }
    )
    target = _target(records, FakeGitHub(comments={ISSUE: (_comment(),)}), snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert snapshots.writes == 0


def test_should_raise_the_github_error_when_no_issue_read(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    github = FakeGitHub(error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE))
    target = _target(records, github)

    # Act
    act = lambda: target.execute(WatchGitHubRequest())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_UNAVAILABLE


def test_should_read_the_other_issues_when_one_issue_does_not_read(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    _seed_escalation(records, issue=58, request_id="dm:escalation:2")
    github = FakeGitHub(comments={58: (_comment(),)}, failing=frozenset({ISSUE}))
    target = _target(records, github)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    assert result.to_data()["recorded"] == 1
    assert [item.fields["ref"] for item in records.records(inbox_log(OPENER))] == [_comment().url]


def _answer(records) -> None:
    """The Escalation already answered, so its clock no longer runs."""
    fields = {"escalation_id": _opened_id(records), "decision_id": "0199a6f0-0300-7000-8000-000000000300"}
    records.append(
        ESCALATION_LOG,
        Record.create(OPENER, "escalation.answered", "dm:escalation-answer:1", fields, ANSWER),
    )


def _opened_id(records) -> str:
    return next(record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.opened").id
