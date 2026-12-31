import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.observing.models.requests.watch_github_request import WatchGitHubRequest
from celestia.modules.observing.usecases.fakes import (
    FakeConfig,
    FakeGitHub,
    FakeHealth,
    FakeJournal,
    FakeRecords,
    FakeSnapshots,
)
from celestia.modules.observing.usecases.watch_github_usecase import WatchGitHubUseCase
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.blueprint_review import review_path
from celestia.shared.domain.rules.change_issue import CHANGE_ISSUES, NO_REVIEW
from celestia.shared.domain.rules.escalation import ESCALATION_LOG
from celestia.shared.domain.rules.github_writes import outside_action_key
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.github_objects import (
    IssueComment,
    OpenPull,
    PullRequestState,
    PullReview,
    UserIssue,
)
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintGlobs, ProductLayout
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
OPENED = datetime(2026, 11, 2, 8, 0, tzinfo=UTC)
ANSWER = datetime(2026, 11, 2, 8, 30, tzinfo=UTC)
FOLLOW_UP = datetime(2026, 11, 2, 8, 31, tzinfo=UTC)
REPLY = datetime(2026, 11, 2, 8, 40, tzinfo=UTC)
# One second past the answer: the answered comment is read, the follow-up is the only fresh one.
ANSWERED_CURSOR = "2026-11-02T08:30:01Z"
ISSUE = 57
OPENER = "delivery-manager"
DESIGNS = (
    Path(__file__).resolve().parents[5]
    / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    / "designs/06-data-modeling"
)


def _records(tmp_path) -> JsonlRecordRepository:
    return JsonlRecordRepository(tmp_path, FakeJournal(), JsonschemaValidator(), lambda: NOW)


def _seed_escalation(
    records,
    issue: int = ISSUE,
    request_id: str = "dm:escalation:1",
    opener: str = OPENER,
    kind: str = "decision",
    links: dict | None = None,
    opened_at: datetime = OPENED,
) -> None:
    fields = {
        "issue": issue,
        "escalation_kind": kind,
        "question": "Should a locked account unlock by itself after 15 minutes?",
        "context": "The Lab built a timer.",
        "options": ["Unlock after 15 minutes", "Admin unlocks only"],
        "recommendation": "Unlock after 15 minutes",
        "default": "The Story waits",
        "default_safe": False,
        "deadline": "2026-11-03T08:00:00Z",
        **(links or {}),
    }
    records.append(ESCALATION_LOG, Record.create(opener, "escalation.opened", request_id, fields, opened_at))


def _comment(
    number: int = 1003,
    author: str = "octocat",
    created_at: datetime = ANSWER,
    body: str = "",
    issue: int = ISSUE,
) -> IssueComment:
    return IssueComment(
        number,
        author,
        created_at,
        f"https://github.com/acme/shop/issues/{issue}#issuecomment-{number}",
        body,
    )


def _pr(number: int, state: str = "OPEN", merged_at: str | None = None) -> PullRequestState:
    return PullRequestState(
        number,
        f"https://github.com/acme/shop/pull/{number}",
        "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
        "story/5-8-x",
        "staging",
        state,
        merged_at,
        "a Story PR",
    )


def _target(
    records,
    github=None,
    snapshots=None,
    config=None,
    woken=None,
    synced=None,
    sync_error=None,
    health=None,
    main_branch=None,
    layout=DEFAULT_LAYOUT,
):
    """The real record store and bus; each wake and sync notes its command, and an item count."""
    bus = CommandBus()
    woken = woken if woken is not None else []
    synced = synced if synced is not None else []

    def wake(command):
        woken.append((command, len(records.records(inbox_log(command.agent_id)))))

    def sync(command):
        synced.append(command)
        if sync_error is not None:
            raise sync_error

    bus.register(WakeAgentCommand, wake)
    bus.register(SyncStagingCommand, sync)
    return WatchGitHubUseCase(
        github or FakeGitHub(),
        records,
        snapshots or FakeSnapshots(),
        config or FakeConfig(),
        health or FakeHealth(),
        bus,
        lambda: NOW,
        main_branch=main_branch or MainBranch(),
        layout=layout,
    )


def test_should_read_the_head_of_the_configured_branch_when_main_branch_is_set(tmp_path):
    # Arrange
    records = _records(tmp_path)
    github = FakeGitHub()

    # Act
    _target(records, github, main_branch=MainBranch("idea/x")).execute(WatchGitHubRequest())

    # Assert
    assert github.head_branches == ["idea/x"]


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


def test_should_write_the_owner_item_when_the_user_answers_an_obligation_escalation(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(
        records,
        opener="runner",
        request_id="runner:obligation:owner:operations-director:item:asmoday-1:escalation",
    )
    github = FakeGitHub(comments={ISSUE: (_comment(),)})
    woken = []
    target = _target(records, github, woken=woken)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    items = records.records(inbox_log("operations-director"))
    assert [(item.fields["to"], item.fields["item"]) for item in items] == [
        ("operations-director", "user-reply")
    ]
    assert woken == [(WakeAgentCommand("operations-director", "user-reply"), 1)]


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


def test_should_write_a_user_reply_when_the_user_comments_again_on_an_answered_escalation(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(
        records, issue=86, request_id="od:escalation:86", opener="operations-director", kind="rescue"
    )
    _answer(records, opener="operations-director")
    follow_up = _comment(7450537902, author="celestia-factory[bot]", created_at=FOLLOW_UP, issue=86)
    reply = _comment(7450537903, created_at=REPLY, body="2", issue=86)
    github = FakeGitHub(comments={86: (follow_up, reply)})
    snapshots = FakeSnapshots(_seen(86, ANSWERED_CURSOR))
    woken = []
    target = _target(records, github, snapshots=snapshots, woken=woken)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    items = records.records(inbox_log("operations-director"))
    assert [item.fields["item"] for item in items] == ["user-reply"]
    assert items[0].fields["ref"] == reply.url
    assert result.to_data()["ids"] == [items[0].id]
    assert woken == [(WakeAgentCommand("operations-director", "user-reply"), 1)]


def test_should_stop_reading_an_escalation_when_it_is_closed(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    _closed(records)
    github = FakeGitHub(comments={ISSUE: (_comment(),)})
    snapshots = FakeSnapshots(_seen(ISSUE, ANSWERED_CURSOR))
    target = _target(records, github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.asked == []
    assert records.records(inbox_log(OPENER)) == []
    assert snapshots.document["escalations"] == []


def test_should_write_one_item_when_the_same_second_comment_is_read_twice(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    _answer(records)
    reply = _comment(1004, created_at=REPLY, body="2")
    github = FakeGitHub(comments={ISSUE: (reply,)})
    snapshots = FakeSnapshots()
    woken = []
    target = _target(records, github, snapshots=snapshots, woken=woken)
    target.execute(WatchGitHubRequest())

    # Act
    _target(records, github, snapshots=snapshots, woken=woken).execute(WatchGitHubRequest())

    # Assert
    assert len(records.records(inbox_log(OPENER))) == 1
    assert woken == [(WakeAgentCommand(OPENER, "user-reply"), 1)]


def test_should_send_the_second_answer_to_the_dm_when_the_runner_opened_the_silver_escalation(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(
        records,
        issue=61,
        request_id="runner:grade-escalation:51:3f9a1c2b7d4e",
        opener="runner",
        kind="silver-review",
        links={"pr": 51, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"},
    )
    _answer(records, opener="runner")
    reply = _comment(5006, created_at=REPLY, body="2", issue=61)
    github = FakeGitHub(comments={61: (reply,)})
    snapshots = FakeSnapshots(_seen(61, ANSWERED_CURSOR))
    woken = []
    target = _target(records, github, snapshots=snapshots, woken=woken)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    [item] = records.records(inbox_log(OPENER))
    assert (item.fields["to"], item.fields["ref"]) == ("delivery-manager", reply.url)
    assert woken == [(WakeAgentCommand(OPENER, "user-reply"), 1)]


def test_should_close_the_silver_escalation_when_its_pr_is_closed(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_silver(records)
    github = FakeGitHub(pr_states={51: _pr(51, state="CLOSED")})
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert [record.fields["outcome"] for record in _closed_records(records)] == ["PR 51 closed"]
    assert github.closed == [61]
    assert github.asked == []
    assert records.records(inbox_log(OPENER)) == []


def test_should_close_the_silver_escalation_when_its_pr_merged(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_silver(records)
    github = FakeGitHub(pr_states={51: _pr(51, state="MERGED", merged_at="2026-11-02T08:55:00Z")})
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    [closed] = _closed_records(records)
    assert closed.fields["outcome"] == "PR 51 merged at 3f9a1c2b7d4e"


HEAD = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"


def _approval_question(
    tmp_path, grade: str, *, decided=None, base: str = "staging", head: str = HEAD, run="parked", wrote=False
):
    """An open PR of one graded Story whose approval question waits on the PR itself."""
    records = _records(tmp_path)
    links = {"pr": 51, "sha": HEAD, "story_id": "5-8"}
    _seed_escalation(records, 51, "runner:grade-escalation:51:3f9a1c2b7d4e", "runner", "silver-review", links)
    fields = {"story_id": "5-8", "pr": 51, "sha": HEAD, "base_sha": "0" * 40, "grade": grade}
    fields |= {"failed_checks": [], "risk_flags": []}
    records.append(
        "runs/5-8/grades.jsonl", Record.create("runner", "grade.pr", "runner:grade:51", fields, OPENED)
    )
    moved = {"story_id": "5-8", "from": "grading", "to": run, "lab_id": "lab-1", "sha": HEAD}
    moved |= {"pr": 51, "lab_loop": 0, "review_cycle": 0}
    records.append(
        "runs/5-8/state.jsonl", Record.create("runner", "run.state-changed", "dm:run:5-8:park", moved, OPENED)
    )
    if decided is not None:
        answer = {"subject": "silver-pr", "pr": 51, "sha": HEAD, "approves": decided, "question": "Merge?"}
        answer |= {"user_words": "2", "where": "https://github.com/acme/shop/pull/51", "work_unit": "epic-5"}
        answer |= {"copy_url": "https://github.com/acme/shop/pull/51#issuecomment-2002"}
        records.append(
            "decisions.jsonl",
            Record.create("delivery-manager", "decision.recorded", "dm:decision:51", answer, ANSWER),
        )
    comments = {51: [_comment(1, body="Wait, I want to look at it.")]} if wrote else {}
    state = replace(_pr(51), base_branch=base, head_sha=head)
    return records, FakeGitHub(pr_states={51: state}, comments=comments)


@pytest.mark.parametrize(("grade", "key"), [("silver", "silver_approver"), ("gold", "gold_approver")])
def test_should_end_the_question_and_tell_the_dm_once_when_the_factory_approves_the_grade(
    tmp_path, grade, key
):
    # Arrange
    records, github = _approval_question(tmp_path, grade)
    woken = []
    target = _target(records, github, config=FakeConfig(**{key: "factory"}), woken=woken)

    # Act
    target.execute(WatchGitHubRequest())
    target.execute(WatchGitHubRequest())

    # Assert
    [closed] = _closed_records(records)
    [item] = records.records(inbox_log("delivery-manager"))
    assert closed.fields["outcome"] == "the settings need no approval of the User any more"
    assert (item.fields["item"], "ask for its merge" in item.fields["summary"]) == ("notice", True)
    assert [command for command, _ in woken] == [WakeAgentCommand("delivery-manager", "notice")]
    assert github.closed == []


@pytest.mark.parametrize(
    ("grade", "config", "changes"),
    [
        ("silver", {}, {}),
        ("gold", {"gold_approver": "user", "silver_approver": "factory"}, {}),
        ("silver", {"silver_approver": "factory"}, {"decided": True}),
        ("silver", {"silver_approver": "factory"}, {"decided": False}),
        ("silver", {"silver_approver": "factory"}, {"wrote": True}),
        ("silver", {"silver_approver": "factory"}, {"base": "main"}),
    ],
)
def test_should_keep_the_question_when_the_user_still_decides(tmp_path, grade, config, changes):
    # Arrange
    records, github = _approval_question(tmp_path, grade, **changes)
    target = _target(records, github, config=FakeConfig(**config))

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert _closed_records(records) == []


@pytest.mark.parametrize("changes", [{"head": "9" * 40}, {"run": "claimed"}])
def test_should_end_the_question_without_a_merge_notice_when_the_story_does_not_wait(tmp_path, changes):
    # Arrange
    records, github = _approval_question(tmp_path, "silver", **changes)
    target = _target(records, github, config=FakeConfig(silver_approver="factory"))

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert len(_closed_records(records)) == 1
    assert records.records(inbox_log("delivery-manager")) == []


def test_should_stop_watching_when_the_user_closes_the_issue(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    github = FakeGitHub(comments={ISSUE: (_comment(),)}, issue_states={ISSUE: "CLOSED"})
    snapshots = FakeSnapshots(_seen(ISSUE, ANSWERED_CURSOR))
    target = _target(records, github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    [closed] = _closed_records(records)
    assert (closed.agent, closed.fields["outcome"]) == (OPENER, "issue closed on GitHub")
    assert github.asked == [ISSUE]
    assert records.records(inbox_log(OPENER)) == []
    assert snapshots.document["escalations"] == []


def test_should_write_the_answer_then_close_when_the_user_comments_and_closes_the_issue(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    reply = _comment(1004, created_at=REPLY, body="2")
    github = FakeGitHub(comments={ISSUE: (reply,)}, issue_states={ISSUE: "CLOSED"})
    snapshots = FakeSnapshots(_seen(ISSUE, ANSWERED_CURSOR))
    woken = []
    target = _target(records, github, snapshots=snapshots, woken=woken)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    [item] = records.records(inbox_log(OPENER))
    assert (item.fields["item"], item.fields["ref"]) == ("user-reply", reply.url)
    [closed] = _closed_records(records)
    assert closed.fields["outcome"] == "issue closed on GitHub"
    assert woken == [(WakeAgentCommand(OPENER, "user-reply"), 1)]
    assert snapshots.document["escalations"] == []


def test_should_close_every_silver_issue_when_the_pr_merged_including_a_superseded_one(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_closed_silver(records, issue=62)
    _seed_silver(records, issue=61)
    github = FakeGitHub(pr_states={51: _pr(51, state="MERGED", merged_at="2026-11-02T08:55:00Z")})
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.closed == [62, 61]
    assert [record.fields["outcome"] for record in _closed_records(records)] == [
        "superseded by ea3d02b",
        "PR 51 merged at 3f9a1c2b7d4e",
    ]


def test_should_leave_the_silver_escalation_open_when_the_pr_read_fails(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_silver(records)
    github = FakeGitHub(pr_error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "cut"))
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.pr_reads == [51]
    assert _closed_records(records) == []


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
            "main_sha": "9d4e0f1a2b3c4d5e6f708192a3b4c5d6e7f80912",
            "escalations": [{"issue": ISSUE, "seen_until": "2026-11-02T08:30:00Z"}],
            "silver_prs": [],
            "plan_prs": [],
            "blueprint_prs": [],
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


def _answer(records, opener: str = OPENER) -> None:
    """The Escalation already answered, so its clock no longer runs."""
    fields = {"escalation_id": _opened_id(records), "decision_id": "0199a6f0-0300-7000-8000-000000000300"}
    records.append(
        ESCALATION_LOG,
        Record.create(opener, "escalation.answered", f"{opener}:escalation-answer:1", fields, ANSWER),
    )


def _closed(records) -> None:
    """The Escalation closed, so the watch stops reading its issue."""
    fields = {"escalation_id": _opened_id(records), "outcome": "Done"}
    records.append(
        ESCALATION_LOG,
        Record.create(OPENER, "escalation.closed", f"{OPENER}:escalation-closed:1", fields, ANSWER),
    )


def _closed_records(records) -> list:
    return [record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.closed"]


def _seen(issue: int, seen_until: str) -> dict:
    """`github-watch.json` with one Escalation cursor at `seen_until`, as the last loop stored it."""
    return {
        "issues_since": "2026-11-02T08:00:00Z",
        "main_sha": FakeGitHub().head,
        "escalations": [{"issue": issue, "seen_until": seen_until}],
        "silver_prs": [],
        "plan_prs": [],
        "updated_at": "2026-11-02T08:30:00Z",
    }


def _seed_silver(records, pr: int = 51, issue: int = 61) -> None:
    """One runner-opened `silver-review` Escalation of that PR."""
    _seed_escalation(
        records,
        issue=issue,
        request_id=f"runner:grade-escalation:{pr}:3f9a1c2b7d4e:{issue}",
        opener="runner",
        kind="silver-review",
        links={"pr": pr, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"},
    )


def _seed_closed_silver(records, pr: int = 51, issue: int = 62) -> None:
    """One earlier runner Silver record the next grade superseded: its issue is still open (R22)."""
    _seed_silver(records, pr, issue)
    opened = next(
        record
        for record in records.records(ESCALATION_LOG)
        if record.kind == "escalation.opened" and record.fields["issue"] == issue
    )
    records.append(
        ESCALATION_LOG,
        Record.create(
            "runner",
            "escalation.closed",
            f"runner:escalation-superseded:{opened.id}:legacy",
            {"escalation_id": opened.id, "outcome": "superseded by ea3d02b"},
            ANSWER,
        ),
    )


def _opened_id(records) -> str:
    return next(record for record in records.records(ESCALATION_LOG) if record.kind == "escalation.opened").id


PLAN_PR = 51
PLAN_COMMENT = 2002


def _plan_comment(number: int = PLAN_COMMENT, author: str = "octocat", created_at: datetime = ANSWER):
    return IssueComment(
        number, author, created_at, f"https://github.com/acme/shop/pull/{PLAN_PR}#issuecomment-{number}"
    )


def test_should_write_one_user_reply_item_for_the_po_when_the_user_comments_on_a_waiting_plan_pr(tmp_path):
    # Arrange
    records = _records(tmp_path)
    github = FakeGitHub(pulls=(OpenPull(PLAN_PR, "plan/epic-3"),), comments={PLAN_PR: (_plan_comment(),)})
    woken = []
    target = _target(records, github, woken=woken)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    items = records.records(inbox_log("po"))
    assert [item.fields for item in items] == [
        {
            "to": "po",
            "item": "user-reply",
            "ref": _plan_comment().url,
            "summary": "The User replied on Plan PR #51. Read the comment, then record the decision.",
        }
    ]
    assert result.to_data() == {"recorded": 1, "kind": "user-reply", "ids": [items[0].id]}
    assert woken == [(WakeAgentCommand("po", "user-reply"), 1)]


def test_should_move_the_plan_cursor_when_the_user_comments(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots()
    github = FakeGitHub(pulls=(OpenPull(PLAN_PR, "plan/epic-3"),), comments={PLAN_PR: (_plan_comment(),)})
    target = _target(records, github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert snapshots.document["plan_prs"] == [{"pr": PLAN_PR, "seen_until": "2026-11-02T09:00:00Z"}]


def test_should_write_no_second_plan_item_when_the_loop_runs_again(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots()
    github = FakeGitHub(pulls=(OpenPull(PLAN_PR, "plan/epic-3"),), comments={PLAN_PR: (_plan_comment(),)})
    target = _target(records, github, snapshots=snapshots)
    target.execute(WatchGitHubRequest())
    woken = []

    # Act
    _target(records, github, snapshots=snapshots, woken=woken).execute(WatchGitHubRequest())

    # Assert
    assert len(records.records(inbox_log("po"))) == 1
    assert github.asked == [PLAN_PR, PLAN_PR]
    assert woken == []


def test_should_drop_a_merged_plan_pr_when_the_open_list_no_longer_has_it(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots()
    first = FakeGitHub(pulls=(OpenPull(PLAN_PR, "plan/epic-3"),), comments={PLAN_PR: (_plan_comment(),)})
    _target(records, first, snapshots=snapshots).execute(WatchGitHubRequest())

    # Act
    _target(records, FakeGitHub(), snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert snapshots.document["plan_prs"] == []


def test_should_keep_the_plan_cursor_when_the_open_list_fails(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots(
        document={
            "issues_since": "2026-11-02T08:00:00Z",
            "escalations": [],
            "silver_prs": [],
            "plan_prs": [{"pr": PLAN_PR, "seen_until": "2026-11-02T08:30:00Z"}],
            "updated_at": "2026-11-02T08:30:00Z",
        }
    )
    broker = FakeGitHub(list_error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "gh pr list timed out"))

    # Act
    act = lambda: _target(records, broker, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert snapshots.document["plan_prs"] == [{"pr": PLAN_PR, "seen_until": "2026-11-02T08:30:00Z"}]


def test_should_report_no_plan_comment_when_another_account_wrote_it(tmp_path):
    # Arrange
    records = _records(tmp_path)
    github = FakeGitHub(
        pulls=(OpenPull(PLAN_PR, "plan/epic-3"),),
        comments={PLAN_PR: (_plan_comment(author="celestia-factory[bot]"),)},
    )
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert records.records(inbox_log("po")) == []


class RefusingPullComments(FakeGitHub):
    """A PR whose comment read answers a cut call: `CF501`."""

    def pull_comments(self, number: int):
        raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "gh pr view timed out")


def test_should_deliver_the_comment_when_the_first_sight_read_failed(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    snapshots = FakeSnapshots()
    pulls = (OpenPull(PLAN_PR, "plan/epic-3"),)
    broker = RefusingPullComments(pulls=pulls)

    # Act
    _target(records, broker, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert snapshots.document["plan_prs"] == []
    working = FakeGitHub(pulls=pulls, comments={PLAN_PR: (_plan_comment(),)})
    _target(records, working, snapshots=snapshots).execute(WatchGitHubRequest())
    assert len(records.records(inbox_log("po"))) == 1


def test_should_store_the_main_head_when_the_watch_writes_the_snapshot(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots()
    github = FakeGitHub()

    # Act
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert snapshots.document["main_sha"] == github.head


def test_should_read_the_main_head_once_when_the_snapshot_has_no_cursor(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    stored = {
        "issues_since": "2026-11-02T08:30:00Z",
        "escalations": [],
        "silver_prs": [],
        "plan_prs": [],
        "updated_at": "2026-11-02T08:30:00Z",
    }
    snapshots = FakeSnapshots(stored)
    github = FakeGitHub(comments={ISSUE: (_comment(),)})

    # Act
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert github.heads == 1
    assert snapshots.document["main_sha"] == github.head


def test_should_keep_the_stored_main_head_when_a_quiet_loop_cannot_read_it(tmp_path):
    # Arrange
    records = _records(tmp_path)
    stored = {
        "issues_since": "2026-11-02T08:30:00Z",
        "main_sha": "9d4e0f1a2b3c4d5e6f708192a3b4c5d6e7f80912",
        "escalations": [],
        "silver_prs": [],
        "plan_prs": [],
        "blueprint_prs": [],
        "updated_at": "2026-11-02T08:30:00Z",
    }
    snapshots = FakeSnapshots(stored)
    github = FakeGitHub(head_error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "gh api timed out"))

    # Act
    target = _target(records, github, snapshots=snapshots)
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.heads == 1
    assert snapshots.writes == 0
    assert snapshots.document["main_sha"] == stored["main_sha"]


def test_should_send_one_sync_and_store_the_head_when_the_stored_main_head_moved(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots()
    github = FakeGitHub()
    synced = []

    # Act
    _target(records, github, snapshots=snapshots, synced=synced).execute(WatchGitHubRequest())

    # Assert
    assert synced == [SyncStagingCommand()]
    assert snapshots.document["main_sha"] == github.head


def test_should_send_no_second_sync_when_the_next_loop_reads_the_same_head(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots()
    github = FakeGitHub()
    synced = []

    # Act
    _target(records, github, snapshots=snapshots, synced=synced).execute(WatchGitHubRequest())
    _target(records, github, snapshots=snapshots, synced=synced).execute(WatchGitHubRequest())

    # Assert
    assert synced == [SyncStagingCommand()]


def test_should_send_no_sync_when_the_stored_head_equals_the_head_just_read(tmp_path):
    # Arrange
    records = _records(tmp_path)
    github = FakeGitHub()
    snapshots = FakeSnapshots(
        {
            "issues_since": "2026-11-02T08:30:00Z",
            "main_sha": github.head,
            "escalations": [],
            "silver_prs": [],
            "plan_prs": [],
            "updated_at": "2026-11-02T08:30:00Z",
        }
    )
    synced = []

    # Act
    _target(records, github, snapshots=snapshots, synced=synced).execute(WatchGitHubRequest())

    # Assert
    assert synced == []


def test_should_store_the_head_and_raise_nothing_when_the_sync_is_refused_cf609(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots()
    github = FakeGitHub()
    synced = []
    refused = FactoryError(ErrorCode.STAGING_CONFLICT, "main does not merge into staging: README.md")

    # Act
    _target(records, github, snapshots=snapshots, synced=synced, sync_error=refused).execute(
        WatchGitHubRequest()
    )

    # Assert
    assert synced == [SyncStagingCommand()]
    assert snapshots.document["main_sha"] == github.head


def test_should_raise_a_sync_failure_other_than_cf609_out_of_the_loop(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots()
    github = FakeGitHub()
    refused = FactoryError(ErrorCode.CONFIG_MISSING, "origin has no `main` branch")
    target = _target(records, github, snapshots=snapshots, sync_error=refused)

    # Act
    act = lambda: target.execute(WatchGitHubRequest())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value is refused
    assert snapshots.document["main_sha"] == github.head


def test_should_wake_the_opener_when_the_sync_fails_after_the_item_is_written(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    github = FakeGitHub(comments={ISSUE: (_comment(),)})
    woken = []
    refused = FactoryError(ErrorCode.CONFIG_MISSING, "origin has no `main` branch")
    target = _target(records, github, woken=woken, sync_error=refused)

    # Act
    act = lambda: target.execute(WatchGitHubRequest())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert [item.fields["item"] for item in records.records(inbox_log(OPENER))] == ["user-reply"]
    assert woken == [(WakeAgentCommand(OPENER, "user-reply"), 1)]


def test_should_send_one_sync_when_the_stored_head_differs(tmp_path):
    # Arrange
    records = _records(tmp_path)
    github = FakeGitHub()
    snapshots = FakeSnapshots(
        {
            "issues_since": "2026-11-02T08:30:00Z",
            "main_sha": "a" * 40,
            "escalations": [],
            "silver_prs": [],
            "plan_prs": [],
            "updated_at": "2026-11-02T08:30:00Z",
        }
    )
    synced = []

    # Act
    _target(records, github, snapshots=snapshots, synced=synced).execute(WatchGitHubRequest())

    # Assert
    assert synced == [SyncStagingCommand()]
    assert snapshots.document["main_sha"] == github.head


def _watch_file(tmp_path, text: str) -> JsonSnapshotRepository:
    """A real snapshot store whose `github-watch.json` is `text`."""
    root = tmp_path / ".factory"
    root.mkdir()
    (root / "github-watch.json").write_text(text, encoding="utf-8")
    return JsonSnapshotRepository(root, FakeJournal())


class UnwritableSnapshots(FakeSnapshots):
    """A snapshot store whose replace fails, as a full disk would."""

    def replace(self, name: str, document) -> None:
        raise OSError("No space left on device")


def test_should_raise_the_sync_failure_when_the_cursor_cannot_save(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = UnwritableSnapshots()
    github = FakeGitHub()
    refused = FactoryError(ErrorCode.CONFIG_MISSING, "origin has no `main` branch")
    target = _target(records, github, snapshots=snapshots, sync_error=refused)

    # Act
    act = lambda: target.execute(WatchGitHubRequest())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value is refused


def test_should_send_no_second_sync_when_the_first_sync_failed(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots()
    github = FakeGitHub()
    synced = []
    refused = FactoryError(ErrorCode.CONFIG_MISSING, "origin has no `main` branch")
    failing = _target(records, github, snapshots=snapshots, synced=synced, sync_error=refused)
    with pytest.raises(FactoryError):
        failing.execute(WatchGitHubRequest())

    # Act
    _target(records, github, snapshots=snapshots, synced=synced).execute(WatchGitHubRequest())

    # Assert
    assert synced == [SyncStagingCommand()]


def test_should_store_a_fresh_document_when_the_watch_file_is_truncated(tmp_path):
    # Arrange
    records = _records(tmp_path)
    github = FakeGitHub()
    snapshots = _watch_file(tmp_path, '{"main_sha": "9d4e0f')

    # Act
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    stored = json.loads((tmp_path / ".factory" / "github-watch.json").read_text(encoding="utf-8"))
    assert stored["main_sha"] == github.head


def test_should_store_a_fresh_document_when_the_watch_file_is_a_json_array(tmp_path):
    # Arrange
    records = _records(tmp_path)
    github = FakeGitHub()
    snapshots = _watch_file(tmp_path, "[]")

    # Act
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    stored = json.loads((tmp_path / ".factory" / "github-watch.json").read_text(encoding="utf-8"))
    assert isinstance(stored, dict)
    assert stored["main_sha"] == github.head


def test_should_send_the_silver_review_answer_to_the_dm_when_the_runner_opened_the_escalation(
    tmp_path,
):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(
        records,
        issue=61,
        request_id="runner:grade-escalation:51:3f9a1c2b7d4e",
        opener="runner",
        kind="silver-review",
        links={"pr": 51, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"},
    )
    answer = IssueComment(5005, "octocat", ANSWER, "https://github.com/acme/shop/issues/61#issuecomment-5005")
    github = FakeGitHub(comments={61: (answer,)})
    woken = []
    target = _target(records, github, woken=woken)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    [item] = records.records(inbox_log(OPENER))
    assert (item.fields["to"], item.fields["item"], item.fields["ref"]) == (
        "delivery-manager",
        "user-reply",
        answer.url,
    )
    assert result.to_data()["ids"] == [item.id]
    assert woken == [(WakeAgentCommand(OPENER, "user-reply"), 1)]


SILVER_PR = 52
SILVER_STORY = "5-8"
SILVER_SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
SILVER_BASE = "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567"


def _seed_run(
    records, *, pr=SILVER_PR, story_id=SILVER_STORY, sha=SILVER_SHA, grade="silver", state="parked"
):
    """One Story's run at that state, and the `grade.pr` that says how its PR graded."""
    fields = {
        "story_id": story_id,
        "from": "grading",
        "to": state,
        "lab_id": "lab-1",
        "sha": sha,
        "pr": pr,
        "lab_loop": 0,
        "review_cycle": 0,
    }
    records.append(
        f"runs/{story_id}/state.jsonl",
        Record.create("delivery-manager", "run.state-changed", f"dm:run:{story_id}:{state}", fields, OPENED),
    )
    records.append(
        f"runs/{story_id}/grades.jsonl",
        Record.create(
            "runner",
            "grade.pr",
            f"runner:grade:{pr}:{sha[:12]}",
            {
                "story_id": story_id,
                "pr": pr,
                "sha": sha,
                "base_sha": SILVER_BASE,
                "grade": grade,
                "failed_checks": [],
                "risk_flags": [],
            },
            OPENED,
        ),
    )


def _pull_url(pr: int = SILVER_PR) -> str:
    return f"https://github.com/acme/shop/pull/{pr}"


def _review(
    review_id: str = "PRR_kwDOA",
    author: str = "octocat",
    submitted_at: datetime = ANSWER,
    pr: int = SILVER_PR,
    body: str = "",
) -> PullReview:
    return PullReview(review_id, author, "APPROVED", submitted_at, _pull_url(pr), body)


def _silver_comment(number: int = 3003, author: str = "octocat", created_at: datetime = ANSWER):
    return IssueComment(number, author, created_at, _pull_url() + f"#issuecomment-{number}")


def test_should_write_one_user_review_item_and_wake_the_dm_when_the_user_reviews_a_waiting_silver_pr(
    tmp_path,
):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    github = FakeGitHub(reviews={SILVER_PR: (_review(),)})
    woken = []
    target = _target(records, github, woken=woken)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    items = records.records(inbox_log(OPENER))
    assert [item.fields for item in items] == [
        {
            "to": "delivery-manager",
            "item": "user-review",
            "ref": _pull_url(),
            "summary": (
                "The User's review PRR_kwDOA on PR #52 is APPROVED. Read that review, then "
                "record the decision."
            ),
        }
    ]
    assert result.to_data()["ids"] == [items[0].id]
    assert woken == [(WakeAgentCommand("delivery-manager", "user-review"), 1)]


def test_should_write_one_user_review_item_when_the_user_comments_on_a_waiting_silver_pr(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    github = FakeGitHub(comments={SILVER_PR: (_silver_comment(),)})
    woken = []
    target = _target(records, github, woken=woken)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    [item] = records.records(inbox_log(OPENER))
    assert item.fields["ref"] == _silver_comment().url
    assert item.fields["summary"] == (
        "The User commented on PR #52. Read the comment, then record the decision."
    )
    assert woken == [(WakeAgentCommand("delivery-manager", "user-review"), 1)]


def test_should_write_no_second_item_when_the_silver_loop_runs_again(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    snapshots = FakeSnapshots()
    github = FakeGitHub(reviews={SILVER_PR: (_review(),)})
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())
    woken = []

    # Act
    _target(records, github, snapshots=snapshots, woken=woken).execute(WatchGitHubRequest())

    # Assert
    assert len(records.records(inbox_log(OPENER))) == 1
    assert github.reviewed == [SILVER_PR, SILVER_PR]
    assert woken == []


def test_should_report_a_review_at_the_cursor_second_when_github_times_are_whole_seconds(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    snapshots = FakeSnapshots()
    earlier = _review("PRR_kwDOA", submitted_at=datetime(2026, 11, 2, 8, 30, tzinfo=UTC))
    _target(records, FakeGitHub(reviews={SILVER_PR: (earlier,)}), snapshots=snapshots).execute(
        WatchGitHubRequest()
    )
    same_second = _review("PRR_kwDOB", submitted_at=NOW)

    # Act
    _target(records, FakeGitHub(reviews={SILVER_PR: (earlier, same_second)}), snapshots=snapshots).execute(
        WatchGitHubRequest()
    )

    # Assert
    assert [item.fields["item"] for item in records.records(inbox_log(OPENER))] == [
        "user-review",
        "user-review",
    ]


def test_should_ignore_the_review_of_another_account_when_the_silver_pr_waits(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    github = FakeGitHub(reviews={SILVER_PR: (_review(author="celestia-factory[bot]"),)})
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert records.records(inbox_log(OPENER)) == []


def test_should_watch_no_pr_when_its_grade_is_gold(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records, grade="gold")
    github = FakeGitHub(reviews={SILVER_PR: (_review(),)})
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert (github.reviewed, records.records(inbox_log(OPENER))) == ([], [])


def test_should_send_the_review_to_the_dm_when_a_gold_pr_waits_for_the_user(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records, grade="gold")
    links = {"pr": SILVER_PR, "sha": SILVER_SHA, "story_id": SILVER_STORY}
    key = f"runner:grade-escalation:{SILVER_PR}:{SILVER_SHA[:12]}"
    _seed_escalation(records, SILVER_PR, key, "runner", "silver-review", links)
    github = FakeGitHub(reviews={SILVER_PR: (_review(),)}, pr_states={SILVER_PR: _pr(SILVER_PR)})
    target = _target(records, github, config=FakeConfig(gold_approver="user"))

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert [item.fields["item"] for item in records.records(inbox_log("delivery-manager"))] == ["user-review"]


def test_should_watch_no_pr_when_the_run_is_claimed_again(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records, state="claimed")
    github = FakeGitHub(reviews={SILVER_PR: (_review(),)})
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert (github.reviewed, records.records(inbox_log(OPENER))) == ([], [])


def test_should_drop_the_cursor_when_the_run_left_parked(tmp_path):
    # Arrange
    records = _records(tmp_path)
    stored = FakeSnapshots(
        {
            "issues_since": "2026-11-02T08:00:00Z",
            "escalations": [],
            "silver_prs": [{"pr": SILVER_PR, "seen_until": "2026-11-02T08:30:00Z"}],
            "plan_prs": [],
            "updated_at": "2026-11-02T08:30:00Z",
        }
    )
    _seed_run(records, state="merged")
    github = FakeGitHub(reviews={SILVER_PR: (_review(),)})

    # Act
    _target(records, github, snapshots=stored).execute(WatchGitHubRequest())

    # Assert
    assert stored.document["silver_prs"] == []
    assert github.reviewed == []


def test_should_keep_polling_and_keep_the_silver_cursor_when_the_pr_answers_404(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    stored = FakeSnapshots(
        {
            "issues_since": "2026-11-02T08:00:00Z",
            "escalations": [],
            "silver_prs": [{"pr": SILVER_PR, "seen_until": "2026-11-02T08:30:00Z"}],
            "plan_prs": [],
            "updated_at": "2026-11-02T08:30:00Z",
        }
    )
    github = FakeGitHub(failing=frozenset({SILVER_PR}))

    # Act
    result = _target(records, github, snapshots=stored).execute(WatchGitHubRequest())

    # Assert
    assert result.to_data()["recorded"] == 0
    assert github.asked == [SILVER_PR]
    assert stored.document["silver_prs"] == [{"pr": SILVER_PR, "seen_until": "2026-11-02T08:30:00Z"}]


def test_should_report_the_next_silver_pr_when_the_first_does_not_read(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    _seed_run(records, pr=53, story_id="5-9", sha="8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d")
    github = FakeGitHub(reviews={53: (_review("PRR_kwDOB", pr=53),)}, failing=frozenset({SILVER_PR}))
    target = _target(records, github)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    assert result.to_data()["recorded"] == 1
    assert [item.fields["ref"] for item in records.records(inbox_log(OPENER))] == [_pull_url(53)]


def test_should_store_the_silver_cursor_when_a_review_is_reported(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    snapshots = FakeSnapshots()
    target = _target(records, FakeGitHub(reviews={SILVER_PR: (_review(),)}), snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert snapshots.document["silver_prs"] == [{"pr": SILVER_PR, "seen_until": "2026-11-02T09:00:00Z"}]


def _watch_document(issues_since: str = "2026-11-02T08:00:00Z") -> dict:
    return {
        "issues_since": issues_since,
        "main_sha": FakeGitHub().head,
        "escalations": [],
        "silver_prs": [],
        "plan_prs": [],
        "updated_at": "2026-11-02T08:00:00Z",
    }


def _issue(
    number: int = 63,
    created_at: datetime = ANSWER,
    excerpt: str = "The login page is blank.",
    factory: bool = False,
    title: str = "Login is blank",
    body: str = "",
):
    return UserIssue(
        number,
        f"https://github.com/acme/shop/issues/{number}",
        title,
        created_at,
        excerpt,
        factory,
        body,
    )


def test_should_write_one_user_issue_item_and_move_the_cursor_when_the_user_files_an_issue(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots(_watch_document())
    github = FakeGitHub(issues=(_issue(body="The login page is blank."),))
    woken = []
    target = _target(records, github, snapshots=snapshots, woken=woken)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    items = records.records(inbox_log(OPENER))
    assert [item.request_id for item in items] == ["runner:user-issue:63"]
    assert items[0].fields == {
        "to": "delivery-manager",
        "item": "user-issue",
        "ref": "https://github.com/acme/shop/issues/63",
        "summary": (
            "The User filed issue #63: Login is blank. Read it, then ask the PO for a fix Story. — "
            "The login page is blank."
        ),
        "text": "The login page is blank.",
    }
    assert result.to_data() == {"recorded": 1, "kind": "user-issue", "ids": [items[0].id]}
    assert snapshots.document["issues_since"] == "2026-11-02T08:30:00Z"
    assert github.issue_reads == ["octocat"]
    assert woken == [(WakeAgentCommand(OPENER, "user-issue"), 1)]


def test_should_write_no_second_issue_item_when_the_loop_runs_twice(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots(_watch_document())
    github = FakeGitHub(issues=(_issue(),))
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())
    woken = []

    # Act
    _target(records, github, snapshots=snapshots, woken=woken).execute(WatchGitHubRequest())

    # Assert
    assert len(records.records(inbox_log(OPENER))) == 1
    assert woken == []


def test_should_read_each_new_issue_when_the_user_files_two(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots(_watch_document())
    github = FakeGitHub(issues=(_issue(63, ANSWER), _issue(62, ANSWER)))
    woken = []
    target = _target(records, github, snapshots=snapshots, woken=woken)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert [item.request_id for item in records.records(inbox_log(OPENER))] == [
        "runner:user-issue:63",
        "runner:user-issue:62",
    ]
    assert woken == [(WakeAgentCommand(OPENER, "user-issue"), 2)]


def test_should_write_nothing_when_the_factory_opened_the_issue(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots(_watch_document())
    github = FakeGitHub(issues=(_issue(64, ANSWER, "Ready to try.", factory=True),))

    # Act
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert records.records(inbox_log(OPENER)) == []
    assert snapshots.document["issues_since"] == "2026-11-02T08:30:00Z"


def test_should_keep_the_issue_cursor_when_the_list_fails_and_another_read_worked(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    snapshots = FakeSnapshots(_watch_document())
    github = FakeGitHub(
        comments={ISSUE: (_comment(),)},
        issue_error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "gh issue list timed out"),
    )

    # Act
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert snapshots.document["issues_since"] == "2026-11-02T08:00:00Z"
    assert len(records.records(inbox_log(OPENER))) == 1


def test_should_raise_the_github_error_when_only_the_issue_list_failed(tmp_path):
    # Arrange
    records = _records(tmp_path)
    github = FakeGitHub(issue_error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "gh issue list timed out"))
    target = _target(records, github)

    # Act
    act = lambda: target.execute(WatchGitHubRequest())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_UNAVAILABLE


def test_should_raise_and_keep_the_cursor_when_the_inbox_append_fails(tmp_path):
    # Arrange
    records = FakeRecords(error=OSError("the disk is full"))
    snapshots = FakeSnapshots(_watch_document())
    target = _target(records, FakeGitHub(issues=(_issue(),)), snapshots=snapshots)

    # Act
    act = lambda: target.execute(WatchGitHubRequest())

    # Assert
    with pytest.raises(OSError):
        act()
    assert snapshots.document["issues_since"] == "2026-11-02T08:00:00Z"


def test_should_keep_the_issue_item_when_the_wake_fails(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots(_watch_document())
    bus = CommandBus()

    def wake(command):
        raise RuntimeError("no tmux server")

    bus.register(WakeAgentCommand, wake)
    target = WatchGitHubUseCase(
        FakeGitHub(issues=(_issue(),)),
        records,
        snapshots,
        FakeConfig(),
        FakeHealth(),
        bus,
        lambda: NOW,
        main_branch=MainBranch(),
        layout=DEFAULT_LAYOUT,
    )

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert [item.request_id for item in records.records(inbox_log(OPENER))] == ["runner:user-issue:63"]


def test_should_answer_the_item_kind_when_the_loop_wrote_one(tmp_path):
    # Arrange
    records = _records(tmp_path)
    target = _target(records, FakeGitHub(issues=(_issue(),)), snapshots=FakeSnapshots(_watch_document()))

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    assert result.to_data()["kind"] == "user-issue"


def test_should_answer_user_reply_when_the_loop_wrote_nothing(tmp_path):
    # Arrange
    records = _records(tmp_path)
    target = _target(records, FakeGitHub(), snapshots=FakeSnapshots(_watch_document()))

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    assert result.to_data() == {"recorded": 0, "kind": "user-reply", "ids": []}


def test_should_write_no_second_item_when_the_user_edited_the_issue(tmp_path):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots(_watch_document())
    github = FakeGitHub(issues=(_issue(),))
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())
    github.issues = (_issue(title="Login is blank on Safari"),)
    target = _target(records, github, snapshots=snapshots)

    # Act
    act = lambda: target.execute(WatchGitHubRequest())

    # Assert
    act()
    assert len(records.records(inbox_log(OPENER))) == 1
    assert [item.fields["summary"] for item in records.records(inbox_log(OPENER))] == [
        (
            "The User filed issue #63: Login is blank. Read it, then ask the PO for a fix Story. — "
            "The login page is blank."
        )
    ]
    assert snapshots.document["issues_since"] == "2026-11-02T08:30:00Z"


def test_should_keep_one_item_and_advance_the_cursor_when_the_user_edits_the_comment(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_escalation(records)
    snapshots = FakeSnapshots()
    first = _comment(created_at=NOW, body="yes, approve the merge")
    _target(records, FakeGitHub(comments={ISSUE: (first,)}), snapshots=snapshots).execute(
        WatchGitHubRequest()
    )
    edited = _comment(created_at=NOW, body="yes, approve the merge; keep the dependency bump")
    target = _target(records, FakeGitHub(comments={ISSUE: (edited,)}), snapshots=snapshots)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    [item] = records.records(inbox_log(OPENER))
    assert item.fields["text"] == "yes, approve the merge"
    assert (result.to_data()["recorded"], result.to_data()["ids"]) == (0, [])
    assert snapshots.document["escalations"] == [{"issue": ISSUE, "seen_until": "2026-11-02T09:00:00Z"}]


def test_should_keep_one_plan_item_and_advance_the_cursor_when_the_user_edits_the_comment(
    tmp_path,
):
    # Arrange
    records = _records(tmp_path)
    snapshots = FakeSnapshots()
    first = _comment(2003, created_at=NOW, body="Unit one is fine")
    pull = OpenPull(51, "plan/epic-3")
    _target(records, FakeGitHub(pulls=(pull,), comments={51: (first,)}), snapshots=snapshots).execute(
        WatchGitHubRequest()
    )
    edited = _comment(2003, created_at=NOW, body="Unit one is fine; drop unit two")
    target = _target(records, FakeGitHub(pulls=(pull,), comments={51: (edited,)}), snapshots=snapshots)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    [item] = records.records(inbox_log("po"))
    assert item.fields["text"] == "Unit one is fine"
    assert (result.to_data()["recorded"], result.to_data()["ids"]) == (0, [])
    assert snapshots.document["plan_prs"] == [{"pr": 51, "seen_until": "2026-11-02T09:00:00Z"}]


def test_should_keep_one_review_item_and_advance_the_cursor_when_the_user_edits_the_review(
    tmp_path,
):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    snapshots = FakeSnapshots()
    first = _review("1000", submitted_at=NOW, body="Approved.")
    _target(records, FakeGitHub(reviews={SILVER_PR: (first,)}), snapshots=snapshots).execute(
        WatchGitHubRequest()
    )
    edited = _review("1000", submitted_at=NOW, body="Approved, but rename the flag first.")
    target = _target(records, FakeGitHub(reviews={SILVER_PR: (edited,)}), snapshots=snapshots)

    # Act
    result = target.execute(WatchGitHubRequest())

    # Assert
    [item] = records.records(inbox_log(OPENER))
    assert item.fields["text"] == "Approved."
    assert (result.to_data()["recorded"], result.to_data()["ids"]) == (0, [])
    assert snapshots.document["silver_prs"] == [{"pr": SILVER_PR, "seen_until": "2026-11-02T09:00:00Z"}]


def _inline(number: int = 9001, created_at: datetime = NOW, body: str = "Rename this flag."):
    return IssueComment(number, "octocat", created_at, f"{_pull_url()}#discussion_r{number}", body)


def test_should_write_one_review_item_and_one_for_its_inline_comment(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    review = _review("1000", submitted_at=NOW, body="Approved with one note.")
    github = FakeGitHub(reviews={SILVER_PR: (review,)}, inline_comments=(_inline(),))
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    items = records.records(inbox_log(OPENER))
    assert [item.fields["text"] for item in items] == ["Approved with one note.", "Rename this flag."]
    assert items[1].request_id == "runner:user-review:review-comment:9001"
    assert items[1].fields["ref"] == f"{_pull_url()}#discussion_r9001"


def test_should_skip_the_review_when_the_inline_read_fails_and_retry_it_next_loop(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    snapshots = FakeSnapshots()
    review = _review("1000", submitted_at=NOW, body="Approved with one note.")
    github = FakeGitHub(
        reviews={SILVER_PR: (review,)},
        inline_comments=(_inline(),),
        inline_errors_left=1,
    )
    first = _target(records, github, snapshots=snapshots)

    # Act
    first.execute(WatchGitHubRequest())
    after_fault = records.records(inbox_log(OPENER))
    target = _target(records, github, snapshots=snapshots)
    target.execute(WatchGitHubRequest())

    # Assert
    assert after_fault == []
    assert [item.fields["text"] for item in records.records(inbox_log(OPENER))] == [
        "Approved with one note.",
        "Rename this flag.",
    ]


def test_should_write_one_item_for_an_inline_comment_added_after_its_review(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    snapshots = FakeSnapshots()
    review = _review("1000", submitted_at=NOW, body="Approved with one note.")
    _target(records, FakeGitHub(reviews={SILVER_PR: (review,)}), snapshots=snapshots).execute(
        WatchGitHubRequest()
    )
    github = FakeGitHub(reviews={SILVER_PR: (review,)}, inline_comments=(_inline(),))
    target = _target(records, github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    items = records.records(inbox_log(OPENER))
    assert [item.fields["text"] for item in items] == ["Approved with one note.", "Rename this flag."]
    assert items[1].request_id == "runner:user-review:review-comment:9001"


def test_should_report_no_historical_inline_comment_when_the_first_read_seeds_now(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    review = _review("1000", submitted_at=ANSWER, body="Approved.")
    history = _inline(created_at=ANSWER, body="An old note from before this build")
    github = FakeGitHub(reviews={SILVER_PR: (review,)}, inline_comments=(history,))
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    texts = [item.fields["text"] for item in records.records(inbox_log(OPENER))]
    assert texts == ["Approved."]


def test_should_open_one_health_row_and_stop_reading_when_the_inline_fault_repeats(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    snapshots = FakeSnapshots()
    health = FakeHealth()
    review = _review("1000", submitted_at=NOW, body="Approved with one note.")
    github = FakeGitHub(reviews={SILVER_PR: (review,)}, inline_errors_left=99)
    target = _target(records, github, snapshots=snapshots, health=health)

    # Act
    for _ in range(4):
        target.execute(WatchGitHubRequest())

    # Assert
    [problem] = health.problems()
    assert problem.key == f"github-inline:{SILVER_PR}"
    assert "3 tries" in problem.message
    assert github.inline_reads == 3
    assert [item.fields["text"] for item in records.records(inbox_log(OPENER))] == ["Approved with one note."]


def test_should_cap_an_inline_body_and_catch_a_value_error_when_the_page_is_bad(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    snapshots = FakeSnapshots()
    review = _review("1000", submitted_at=NOW, body="Approved.")
    long = _inline(body="x" * 4001)
    github = FakeGitHub(
        reviews={SILVER_PR: (review,)},
        inline_comments=(long,),
        inline_errors_left=1,
        inline_error=ValueError("Expecting value"),
    )
    target = _target(records, github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())
    target.execute(WatchGitHubRequest())

    # Assert
    items = records.records(inbox_log(OPENER))
    assert len(items[1].fields["text"]) == 4000
    assert items[1].fields["text"].endswith("…")
    assert items[1].fields["ref"] == f"{_pull_url()}#discussion_r9001"


def test_should_write_no_second_item_when_the_old_node_id_key_already_names_the_review(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    old = Record.create(
        "runner",
        "inbox.item",
        "runner:user-review:PRR_kwDOA",
        {
            "to": "delivery-manager",
            "item": "user-review",
            "ref": _pull_url(),
            "summary": "The User's review PRR_kwDOA on PR #52 is APPROVED.",
        },
        OPENED,
    )
    records.append(inbox_log(OPENER), old)
    github = FakeGitHub(reviews={SILVER_PR: (_review("PRR_kwDOA", submitted_at=NOW),)})
    woken = []
    target = _target(records, github, woken=woken)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert len(records.records(inbox_log(OPENER))) == 1
    assert woken == []


QUESTION_PR = 52


def _seed_question(
    records,
    opener: str = OPENER,
    kind: str = "rescue",
    request_id: str = "dm:escalation:pr",
    opened_at: datetime = OPENED,
):
    """One Escalation that is a comment on its PR."""
    links = {"pr": QUESTION_PR}
    if kind == "silver-review":
        links["sha"] = SILVER_SHA
    _seed_escalation(
        records,
        issue=QUESTION_PR,
        request_id=request_id,
        opener=opener,
        kind=kind,
        links=links,
        opened_at=opened_at,
    )


def test_should_report_the_answer_once_when_the_dm_asked_on_the_pr(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records)
    github = FakeGitHub(comments={QUESTION_PR: (_silver_comment(),)})
    snapshots = FakeSnapshots()
    woken = []
    _target(records, github, snapshots=snapshots, woken=woken).execute(WatchGitHubRequest())

    # Act
    _target(records, github, snapshots=snapshots, woken=woken).execute(WatchGitHubRequest())

    # Assert
    [item] = records.records(inbox_log(OPENER))
    assert (item.fields["item"], item.fields["ref"]) == ("user-reply", _silver_comment().url)
    assert item.fields["summary"].startswith("The User replied on PR #52.")
    assert woken == [(WakeAgentCommand(OPENER, "user-reply"), 1)]


def test_should_report_a_review_as_the_answer_when_the_question_is_on_the_pr(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records, opener="review-lead", request_id="rl:escalation:pr")
    github = FakeGitHub(reviews={QUESTION_PR: (_review(body="Take option 1."),)})
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    [item] = records.records(inbox_log("review-lead"))
    assert (item.fields["item"], item.fields["text"]) == ("user-reply", "Take option 1.")
    assert "APPROVED" in item.fields["summary"]


LINE_REVIEW = 7001
CODE_LINE = {LINE_REVIEW: ((8103, "src/lock.py", 4, "Take option 1."), (8104, "src/lock.py", 9, " "))}


def _line_review(submitted_at: datetime = ANSWER) -> PullReview:
    """A review of the User that holds its words on code lines only."""
    return replace(_review(pr=QUESTION_PR, submitted_at=submitted_at), numeric_id=LINE_REVIEW)


class CutLines(FakeGitHub):
    """GitHub answers everything but the first `cuts` reads of a review's code lines."""

    cuts = 0

    def review_comments(self, number, review_id):
        if self.cuts > 0:
            self.cuts -= 1
            raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "the read was cut")
        return super().review_comments(number, review_id)


def _line_items(records, agent: str = OPENER) -> list[str]:
    return [
        item.fields["text"]
        for item in records.records(inbox_log(agent))
        if "#discussion_r" in item.fields["ref"]
    ]


def test_should_report_an_answer_on_a_code_line_once_when_the_question_is_on_the_pr(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records)
    github = FakeGitHub(reviews={QUESTION_PR: (_line_review(),)}, review_lines=CODE_LINE)
    snapshots = FakeSnapshots()
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Act
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert _line_items(records) == ["Take option 1."]


def test_should_keep_an_old_answer_on_a_code_line_from_a_new_question_when_the_old_one_is_closed(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records)
    _closed(records)
    _seed_question(records, request_id="dm:escalation:pr:2", opened_at=REPLY)
    github = FakeGitHub(reviews={QUESTION_PR: (_line_review(ANSWER),)}, review_lines=CODE_LINE)
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert _line_items(records) == []


OLD_WORDS = "so no answer to it: the User's words on PR #52."


def _summaries(records, agent: str = OPENER) -> dict[str, str]:
    """The summary of each item by its link."""
    return {item.fields["ref"]: item.fields["summary"] for item in records.records(inbox_log(agent))}


def _two_questions(records) -> None:
    """A first question, and a newer one that asks to approve a version; the User wrote between the two."""
    _seed_question(records)
    _seed_question(records, kind="silver-review", request_id="dm:escalation:pr:2", opened_at=REPLY)


def test_should_name_the_newer_question_when_the_words_of_the_user_are_older(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _two_questions(records)
    new = _silver_comment(3004, created_at=NOW)
    github = FakeGitHub(
        comments={QUESTION_PR: (_silver_comment(), new)},
        reviews={QUESTION_PR: (_line_review(),)},
        review_lines=CODE_LINE,
    )
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    found = _summaries(records)
    old = found[_silver_comment().url]
    assert old.startswith("Older than the question")
    assert old.endswith("They can answer an earlier question. Read them.")
    assert f"for version {SILVER_SHA[:7]}" in old
    assert OLD_WORDS in old
    assert OLD_WORDS in found[f"{_pull_url()}#discussion_r8103"]
    assert found[_pull_url()].startswith("Older than the question")
    assert found[_pull_url()].endswith("on PR #52 is APPROVED.")
    assert OLD_WORDS not in found[new.url]


def test_should_take_the_time_of_the_question_comment_when_its_record_was_written_later(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records, request_id="dm:escalation:pr:2", opened_at=REPLY)
    key = outside_action_key("comment", f"pr-{QUESTION_PR}", "dm:escalation:pr:2")
    asked = replace(
        _silver_comment(3001, author="celestia-factory", created_at=OPENED), body=f"<!-- {key} -->"
    )
    answer = _silver_comment(3005, created_at=FOLLOW_UP)
    github = FakeGitHub(comments={QUESTION_PR: (asked, answer)})
    target = _target(records, github)

    # Act
    before = target._older_than_question(QUESTION_PR, OPENER, (asked, answer))

    # Assert
    assert before(answer.created_at) is None
    assert before(OPENED - timedelta(minutes=1)).request_id == "dm:escalation:pr:2"


def test_should_mark_no_words_as_old_when_the_agent_asked_nothing_on_the_pr(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records, opener="po")
    target = _target(records)

    # Act
    before = target._older_than_question(QUESTION_PR, OPENER, ())

    # Assert
    assert before(OPENED - timedelta(minutes=1)) is None


def test_should_mark_the_old_words_when_the_newer_question_on_a_silver_pr_is_answered(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    _seed_question(records, kind="silver-review", opened_at=REPLY)
    _answer(records)
    held = replace(_inline(9002, created_at=NOW), review_id=LINE_REVIEW)
    github = FakeGitHub(
        comments={SILVER_PR: (_silver_comment(),)},
        reviews={SILVER_PR: (_line_review(),)},
        inline_comments=(held,),
    )
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    found = _summaries(records)
    assert OLD_WORDS in found[_silver_comment().url]
    assert found[_pull_url()].startswith("Older than the question")
    assert OLD_WORDS in found[held.url]


def test_should_read_the_code_lines_again_when_the_first_read_was_cut(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records)
    github = CutLines(
        comments={QUESTION_PR: (_silver_comment(),)},
        reviews={QUESTION_PR: (_line_review(),)},
        review_lines=CODE_LINE,
    )
    github.cuts = 1
    target = _target(records, github)
    with pytest.raises(FactoryError, match="the read was cut"):
        target.execute(WatchGitHubRequest())
    first = [item.fields["ref"] for item in records.records(inbox_log(OPENER))]

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert _silver_comment().url in first
    assert _line_items(records) == ["Take option 1."]


def test_should_open_one_problem_when_the_code_lines_never_read(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records)
    github = CutLines(reviews={QUESTION_PR: (_line_review(),)}, review_lines=CODE_LINE)
    github.cuts = 99
    health = FakeHealth()
    target = _target(records, github, health=health)

    for _ in range(2):
        with pytest.raises(FactoryError, match="the read was cut"):
            target.execute(WatchGitHubRequest())

    # Act
    for _ in range(3):
        target.execute(WatchGitHubRequest())

    # Assert
    assert [problem.key for problem in health.problems()] == [f"github-inline:{QUESTION_PR}"]
    assert github.cuts == 99 - 3


def test_should_report_no_comment_from_before_the_question_when_the_pr_is_read_first(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records)
    old = _silver_comment(created_at=datetime(2026, 11, 2, 7, 0, tzinfo=UTC))
    target = _target(records, FakeGitHub(comments={QUESTION_PR: (old,)}))

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert records.records(inbox_log(OPENER)) == []


@pytest.mark.parametrize("parked_first", [True, False])
def test_should_report_one_answer_once_when_the_silver_pr_parks_between_two_loops(tmp_path, parked_first):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records, opener="runner", kind="silver-review", request_id="runner:grade-escalation:52:a")
    github = FakeGitHub(
        comments={QUESTION_PR: (_silver_comment(),)}, reviews={QUESTION_PR: (_review(submitted_at=REPLY),)}
    )
    snapshots = FakeSnapshots()
    woken = []
    _seed_run(records, state="parked" if parked_first else "grading")
    _target(records, github, snapshots=snapshots, woken=woken).execute(WatchGitHubRequest())
    _seed_run(records, state="claimed" if parked_first else "parked")

    # Act
    _target(records, github, snapshots=snapshots, woken=woken).execute(WatchGitHubRequest())

    # Assert
    items = records.records(inbox_log(OPENER))
    kind = "user-review" if parked_first else "user-reply"
    assert [item.fields["item"] for item in items] == [kind, kind]
    assert len(woken) == 1


def test_should_answer_the_agent_whose_question_waits_when_two_asked_on_one_pr(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records, opener="review-lead", request_id="rl:escalation:pr")
    _answer(records, opener="review-lead")
    _seed_question(records)
    target = _target(records, FakeGitHub(comments={QUESTION_PR: (_silver_comment(),)}))

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert len(records.records(inbox_log(OPENER))) == 1
    assert records.records(inbox_log("review-lead")) == []


@pytest.mark.parametrize("state", ["MERGED", "CLOSED"])
def test_should_deliver_the_answer_and_close_the_record_only_when_the_pr_ends(tmp_path, state):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records)
    github = FakeGitHub(comments={QUESTION_PR: (_silver_comment(),)}, issue_states={QUESTION_PR: state})
    snapshots = FakeSnapshots()
    target = _target(records, github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert len(records.records(inbox_log(OPENER))) == 1
    [closed] = _closed_records(records)
    assert closed.fields["outcome"] == f"PR 52 {state.lower()}"
    assert github.closed == []
    assert snapshots.document["escalations"] == []


def test_should_close_the_record_and_never_the_pr_when_a_silver_pr_merged(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_silver(records, pr=51, issue=51)
    github = FakeGitHub(pr_states={51: _pr(51, state="MERGED", merged_at="2026-11-02T08:55:00Z")})
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert [record.fields["outcome"] for record in _closed_records(records)] == [
        "PR 51 merged at 3f9a1c2b7d4e"
    ]
    assert github.closed == []


def test_should_keep_the_cursor_and_retry_when_the_pr_with_a_question_does_not_read(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records)
    snapshots = FakeSnapshots()
    comments = {QUESTION_PR: (_silver_comment(),)}
    cut = FakeGitHub(comments=comments, failing=frozenset({QUESTION_PR}))
    _seed_escalation(records)
    _target(records, cut, snapshots=snapshots).execute(WatchGitHubRequest())
    items_after_the_cut = records.records(inbox_log(OPENER))

    # Act
    _target(records, FakeGitHub(comments=comments), snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert items_after_the_cut == []
    assert _closed_records(records) == []
    assert len(records.records(inbox_log(OPENER))) == 1


def test_should_label_the_open_pull_manual_when_only_the_user_can_merge_it(tmp_path):
    # Arrange
    records = _records(tmp_path)
    pulls = (
        OpenPull(61, "setup/ci-workflow", "main", ("silver",), True),
        OpenPull(62, "story/1-2-x", "staging", (), True),
        OpenPull(63, "blueprint/fr-12", "main", ("Manual",), True),
        OpenPull(64, "setup/mine", "main", (), False),
    )
    github = FakeGitHub(pulls=pulls, paths={63: (INTENT_FILE,)})
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.manual_labels == [61]


def test_should_try_manual_again_and_read_the_other_pulls_when_the_label_is_refused(tmp_path):
    # Arrange
    records = _records(tmp_path)
    pulls = (OpenPull(61, "proposal/x", "main", (), True), OpenPull(PLAN_PR, "plan/epic-3", "staging"))
    github = FakeGitHub(
        pulls=pulls,
        comments={PLAN_PR: (_plan_comment(),)},
        label_error=FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 403"),
    )
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.manual_labels == [61, 61]
    assert len(records.records(inbox_log("po"))) == 1


def test_should_keep_an_old_answer_from_the_agent_that_asks_after_it(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records, opener="review-lead", request_id="rl:escalation:pr")
    github = FakeGitHub(
        comments={QUESTION_PR: (_silver_comment(),)}, reviews={QUESTION_PR: (_review(submitted_at=ANSWER),)}
    )
    snapshots = FakeSnapshots()
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())
    _answer(records, opener="review-lead")
    _seed_question(records, opened_at=REPLY)

    # Act
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert len(records.records(inbox_log("review-lead"))) == 2
    assert records.records(inbox_log(OPENER)) == []


def test_should_deliver_the_answer_when_a_new_grade_replaced_the_question_before_the_loop(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records, opener="runner", kind="silver-review", request_id="runner:grade-escalation:52:a")
    superseded = {"escalation_id": _opened_id(records), "outcome": "superseded by 0a1b2c3d4e5f"}
    records.append(
        ESCALATION_LOG,
        Record.create("runner", "escalation.closed", "runner:escalation-superseded:a", superseded, REPLY),
    )
    _seed_question(
        records,
        opener="runner",
        kind="silver-review",
        request_id="runner:grade-escalation:52:b",
        opened_at=REPLY,
    )
    target = _target(records, FakeGitHub(comments={QUESTION_PR: (_silver_comment(),)}))

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    [item] = records.records(inbox_log(OPENER))
    assert item.fields["ref"] == _silver_comment().url


def test_should_give_each_agent_one_item_when_a_rescue_and_a_silver_question_share_a_parked_pr(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_run(records)
    _seed_question(records, opener="review-lead", request_id="rl:escalation:pr")
    _seed_question(records, opener="runner", kind="silver-review", request_id="runner:grade-escalation:52:a")
    github = FakeGitHub(comments={QUESTION_PR: (_silver_comment(),)})
    snapshots = FakeSnapshots()
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Act
    _target(records, github, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert [item.fields["item"] for item in records.records(inbox_log("review-lead"))] == ["user-reply"]
    assert [item.fields["item"] for item in records.records(inbox_log(OPENER))] == ["user-review"]


PLANNING = DEFAULT_LAYOUT.planning_artifacts
DESIGN_FILE = f"{PLANNING}/architecture/shop/designs/api.md"
SPINE_FILE = f"{PLANNING}/architecture/ARCHITECTURE-SPINE.md"
INTENT_FILE = f"{PLANNING}/intent/intent.md"


@pytest.mark.parametrize(
    ("director_merges", "labelled", "reads"),
    [(True, [61, 63], [62, 63]), (False, [61, 62, 63], [])],
)
def test_should_leave_safe_proposals_unlabelled_only_when_the_director_may_merge_them(
    tmp_path, director_merges, labelled, reads
):
    # Arrange
    pulls = tuple(
        OpenPull(number, branch, "main", (), True)
        for number, branch in ((61, "setup/ci"), (62, "proposal/skill"), (63, "proposal/budget"))
    )
    github = FakeGitHub(
        pulls=pulls,
        paths={
            62: (".claude/skills/factory-dev/SKILL.md",),
            63: (".claude/skills/factory-dev/SKILL.md", ".factory-runtime/config/factory.toml"),
        },
    )
    target = _target(_records(tmp_path), github, config=FakeConfig(director_merges=director_merges))

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert (github.manual_labels, github.path_reads) == (labelled, reads)
    assert (github.grade_labels, github.assigned) == ([], [])


@pytest.mark.parametrize(
    ("keys", "waiting"),
    [
        ({}, [72, 73]),
        ({"director_merges": True}, [72, 73]),
        ({"silver_approver": "factory"}, [73]),
        ({"bronze_approver": "factory"}, [72]),
        ({"gold_approver": "user"}, [71, 72, 73]),
    ],
)
def test_should_give_a_blueprint_change_to_the_user_only_when_the_key_of_its_grade_says_so(
    tmp_path, keys, waiting
):
    # Arrange
    paths = {71: (DESIGN_FILE,), 72: (DESIGN_FILE, SPINE_FILE), 73: (DESIGN_FILE, INTENT_FILE)}
    pulls = tuple(OpenPull(number, f"blueprint/{number}", "main", (), True) for number in paths)
    github = FakeGitHub(pulls=pulls, paths=paths)
    target = _target(_records(tmp_path), github, config=FakeConfig(**keys))

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.grade_labels == [(71, "gold"), (72, "silver"), (73, "bronze")]
    assert github.manual_labels == waiting
    assert github.assigned == [(number, "octocat") for number in waiting]
    assert github.path_reads == [71, 72, 73]


def test_should_give_a_blueprint_change_to_the_user_when_it_changes_a_path_kept_for_them(tmp_path):
    # Arrange
    paths = {71: (INTENT_FILE,), 72: (INTENT_FILE, ".factory-runtime/config/factory.toml")}
    pulls = tuple(OpenPull(number, f"blueprint/{number}", "main", (), True) for number in paths)
    github = FakeGitHub(pulls=pulls, paths=paths)
    target = _target(_records(tmp_path), github, config=FakeConfig(bronze_approver="factory"))

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.grade_labels == [(71, "bronze"), (72, "bronze")]
    assert (github.manual_labels, github.assigned) == ([72], [(72, "octocat")])


@pytest.mark.parametrize(
    ("labels", "written"),
    [
        ((), [(71, "bronze")]),
        (("gold",), [(71, "bronze")]),
        (("Design", "gold", "bronze", "Manual"), [(71, "bronze")]),
        (("Design", "Bronze", "Manual"), []),
    ],
    ids=["none", "an older grade", "two grades", "the right one"],
)
def test_should_write_the_grade_label_only_when_the_pr_does_not_show_it(tmp_path, labels, written):
    # Arrange
    github = FakeGitHub(
        pulls=(OpenPull(71, "blueprint/scope", "main", labels, True),), paths={71: (INTENT_FILE,)}
    )
    target = _target(_records(tmp_path), github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.grade_labels == written
    assert github.manual_labels == ([] if "Manual" in labels else [71])


@pytest.mark.parametrize(
    "changes",
    [{"by_factory": False}, {"base": "staging"}, {"branch": "story/1-2-x"}, {"branch": "proposal/x"}],
)
def test_should_grade_no_other_pull_when_it_is_open(tmp_path, changes):
    # Arrange
    pull = {"branch": "blueprint/scope", "base": "main", "by_factory": True} | changes
    github = FakeGitHub(pulls=(OpenPull(71, **pull),), paths={71: (INTENT_FILE,)})
    snapshots = FakeSnapshots()
    target = _target(_records(tmp_path), github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert (github.grade_labels, github.path_reads) == ([], [])
    assert snapshots.document["blueprint_prs"] == []


def test_should_grade_again_on_the_next_loop_when_github_refuses_a_call(tmp_path):
    # Arrange
    github = FakeGitHub(
        pulls=(OpenPull(71, "blueprint/scope", "main", (), True),),
        paths={71: (INTENT_FILE,)},
        paths_error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "cut"),
        label_error=FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 403"),
    )
    target = _target(_records(tmp_path), github)
    target.execute(WatchGitHubRequest())
    unread = (list(github.grade_labels), list(github.manual_labels), list(github.assigned))
    github.paths_error = None
    target.execute(WatchGitHubRequest())
    github.label_error = None

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert unread == ([], [], [])
    assert (github.grade_labels, github.manual_labels) == ([(71, "bronze")] * 2, [71, 71])


def test_should_grade_with_the_layout_of_the_product_when_it_names_its_own_design_folder(tmp_path):
    # Arrange: the default layout makes this file Bronze.
    layout = ProductLayout(blueprint=BlueprintGlobs(design=("docs/designs/**",)))
    github = FakeGitHub(
        pulls=(OpenPull(71, "blueprint/api", "main", (), True),), paths={71: ("docs/designs/api.md",)}
    )
    target = _target(_records(tmp_path), github, layout=layout)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert (github.grade_labels, github.manual_labels) == ([(71, "gold")], [])


def test_should_write_manual_only_after_the_assignment_when_github_refuses_it_once(tmp_path):
    # Arrange
    github = FakeGitHub(
        pulls=(OpenPull(71, "blueprint/scope", "main", (), True),),
        paths={71: (INTENT_FILE,)},
        assign_error=FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 403"),
    )
    target = _target(_records(tmp_path), github)
    target.execute(WatchGitHubRequest())
    refused = (list(github.assigned), list(github.manual_labels))
    github.assign_error = None

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert refused == ([(71, "octocat")], [])
    assert (github.assigned, github.manual_labels) == ([(71, "octocat")] * 2, [71])


def test_should_grade_the_next_blueprint_pr_when_the_first_does_not_read(tmp_path):
    # Arrange
    paths = {71: (INTENT_FILE,), 72: (INTENT_FILE,)}
    github = FakeGitHub(
        pulls=tuple(OpenPull(number, f"blueprint/{number}", "main", (), True) for number in paths),
        paths=paths,
        unreadable=frozenset({71}),
    )
    target = _target(_records(tmp_path), github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.path_reads == [71, 72]
    assert (github.grade_labels, github.manual_labels) == ([(72, "bronze")], [72])
    assert github.assigned == [(72, "octocat")]


def test_should_wait_with_the_label_when_the_changed_paths_do_not_read(tmp_path):
    # Arrange
    github = FakeGitHub(
        pulls=(OpenPull(62, "proposal/skill", "main", (), True),),
        paths={62: (".mcp.json",)},
        paths_error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "cut"),
    )
    target = _target(_records(tmp_path), github, config=FakeConfig(director_merges=True))

    # Act
    target.execute(WatchGitHubRequest())
    before = list(github.manual_labels)
    github.paths_error = None
    target.execute(WatchGitHubRequest())

    # Assert
    assert (before, github.manual_labels) == ([], [62])


ASKED = "May the Factory merge it?\n\n<!-- factory-agent=runner; question=true; key={key} -->"


def _asked_pr(*later: IssueComment, key: str = "comment:pr-52:0a1b2c3d4e5f", **changes) -> FakeGitHub:
    """One Factory PR assigned to the User, with one question on it and then the comments of the test."""
    pull = {"branch": "story/4-2-login", "base": "staging", "by_factory": True, "assignees": ("Octocat",)}
    question = _comment(1, "celestia-factory", OPENED, ASKED.format(key=key), QUESTION_PR)
    return FakeGitHub(
        pulls=(OpenPull(QUESTION_PR, **(pull | changes)),), comments={QUESTION_PR: (question, *later)}
    )


@pytest.mark.parametrize(
    ("branch", "path", "kept"),
    [
        ("proposal/digest", ".claude/skills/factory-dev/SKILL.md", False),
        ("blueprint/design", DESIGN_FILE, False),
        ("blueprint/scope", INTENT_FILE, True),
    ],
)
def test_should_end_the_assignment_on_a_change_only_when_the_factory_merges_it(tmp_path, branch, path, kept):
    # Arrange
    github = _asked_pr(_comment(2, body="Yes.", issue=QUESTION_PR), branch=branch, base="main")
    github.paths = {QUESTION_PR: (path,)}
    target = _target(_records(tmp_path), github, config=FakeConfig(director_merges=True))

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.unassigned == ([] if kept else [(QUESTION_PR, "octocat")])


def test_should_end_the_assignment_when_the_user_answered_the_question(tmp_path):
    # Arrange
    github = _asked_pr(_comment(2, body="Yes.", issue=QUESTION_PR))
    target = _target(_records(tmp_path), github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.unassigned == [(QUESTION_PR, "octocat")]


def test_should_end_the_assignment_when_the_escalation_ended_without_a_word_of_the_user(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_question(records)
    _closed(records)
    github = _asked_pr(key=outside_action_key("comment", f"pr-{QUESTION_PR}", "dm:escalation:pr"))
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.unassigned == [(QUESTION_PR, "octocat")]


@pytest.mark.parametrize(
    ("answered", "changes"),
    [
        (False, {}),
        (True, {"labels": ("manual",)}),
        (True, {"is_draft": True}),
        (True, {"by_factory": False}),
        (True, {"assignees": ("someone-else",)}),
        (True, {"branch": "blueprint/scope", "base": "main"}),
    ],
)
def test_should_keep_the_assignment_when_the_pr_still_waits_for_the_user(tmp_path, answered, changes):
    # Arrange
    later = (_comment(2, body="Yes.", issue=QUESTION_PR),) if answered else ()
    github = _asked_pr(*later, **changes)
    github.paths_error = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "cut")
    target = _target(_records(tmp_path), github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.unassigned == []


def test_should_keep_the_assignment_when_nobody_asked_a_question_on_the_pr(tmp_path):
    # Arrange
    github = _asked_pr()
    github.comments = {}
    target = _target(_records(tmp_path), github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.unassigned == []


@pytest.mark.parametrize(
    ("path", "asked", "ended"),
    [(DESIGN_FILE, False, True), (DESIGN_FILE, True, False), (INTENT_FILE, False, False)],
    ids=["gold", "gold with a question that waits", "bronze"],
)
def test_should_end_the_assignment_on_a_blueprint_pr_when_neither_its_grade_nor_a_question_waits(
    tmp_path, path, asked, ended
):
    # Arrange
    github = _asked_pr(branch="blueprint/scope", base="main")
    github.paths = {QUESTION_PR: (path,)}
    if not asked:
        github.comments = {}
    target = _target(_records(tmp_path), github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.unassigned == ([(QUESTION_PR, "octocat")] if ended else [])


def test_should_try_again_and_finish_the_loop_when_the_end_of_the_assignment_is_refused(tmp_path):
    # Arrange
    github = _asked_pr(_comment(2, body="Yes.", issue=QUESTION_PR))
    github.unassign_error = FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 403")
    target = _target(_records(tmp_path), github)

    # Act
    target.execute(WatchGitHubRequest())
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.unassigned == [(QUESTION_PR, "octocat")] * 2


def test_should_add_the_missing_category_when_a_factory_pull_is_open(tmp_path):
    # Arrange
    pulls = (
        OpenPull(61, "story/1-2-x", "staging", ("silver",), True),
        OpenPull(62, "plan/epic-3", "staging", ("Plan",), True),
        OpenPull(63, "setup/mine", "main", (), False),
    )
    github = FakeGitHub(pulls=pulls)
    target = _target(_records(tmp_path), github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.categories == [(61, "Implement")]


def test_should_read_the_plan_answer_when_the_category_is_refused(tmp_path):
    # Arrange
    records = _records(tmp_path)
    github = FakeGitHub(
        pulls=(
            OpenPull(PLAN_PR, "plan/epic-3", "staging", (), True),
            OpenPull(61, "story/1-2-x", "staging", (), True),
        ),
        comments={PLAN_PR: (_plan_comment(),)},
        label_error=FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 403"),
    )
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.categories == [(PLAN_PR, "Plan")]
    assert len(records.records(inbox_log("po"))) == 1


def _late_question(records, opened_at: datetime = REPLY):
    """A question whose comment stands on the PR since `OPENED`, and whose record a retry wrote later."""
    _seed_question(records, request_id="dm:escalation:late", opened_at=opened_at)
    key = outside_action_key("comment", f"pr-{QUESTION_PR}", "dm:escalation:late")
    return replace(
        _silver_comment(3001, author="celestia-factory", created_at=OPENED), body=f"<!-- {key} -->"
    )


def test_should_report_the_answer_when_a_retry_recorded_the_question_after_it(tmp_path):
    # Arrange
    records = _records(tmp_path)
    asked = _late_question(records)
    answer = _silver_comment(3005, created_at=ANSWER)
    github = FakeGitHub(
        comments={QUESTION_PR: (asked, answer)},
        reviews={QUESTION_PR: (_line_review(),)},
        review_lines=CODE_LINE,
    )
    target = _target(records, github)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    found = _summaries(records)
    assert found[answer.url].startswith("The User replied on PR #52.")
    assert _line_items(records) == ["Take option 1."]


def test_should_read_the_pr_from_its_question_again_when_the_first_read_failed(tmp_path):
    # Arrange
    records = _records(tmp_path)
    asked = _late_question(records)
    answer = _silver_comment(3005, created_at=ANSWER)
    snapshots = FakeSnapshots()
    broken = FakeGitHub(comments={QUESTION_PR: (asked, answer)}, failing=frozenset({QUESTION_PR}))
    with pytest.raises(FactoryError):
        _target(records, broken, snapshots=snapshots).execute(WatchGitHubRequest())
    works = FakeGitHub(comments={QUESTION_PR: (asked, answer)})

    # Act
    _target(records, works, snapshots=snapshots).execute(WatchGitHubRequest())

    # Assert
    assert answer.url in _summaries(records)


REVIEW = {
    "result": "fits",
    "before": "A lock had no end.",
    "after": "A lock ends after 15 minutes.",
    "why": "You asked for it.",
    "diagram": "flowchart LR\n    A --> B",
}
BLUEPRINT_HEAD = "a" * 40
MERGE_TIME = "2026-11-01T10:00:00Z"
MERGE_DAY = datetime.fromisoformat(MERGE_TIME).astimezone().date().isoformat()


def _blueprint_pull(number: int = 71) -> OpenPull:
    return OpenPull(number, "blueprint/lock", "main", (), True, head_sha=BLUEPRINT_HEAD)


def _blueprint_state(state: str, number: int = 71, merged_at: str | None = None) -> PullRequestState:
    url = f"https://github.com/acme/shop/pull/{number}"
    return PullRequestState(
        number, url, BLUEPRINT_HEAD, "blueprint/lock", "main", state, merged_at, "The lock"
    )


def _rows(snapshots: FakeSnapshots) -> list[tuple]:
    issues = snapshots.others.get(CHANGE_ISSUES, {"issues": []})["issues"]
    return [
        (issue["date"], row["pr"], row["change"], row["reason"], row.get("review"))
        for issue in issues
        for row in issue["changes"]
    ]


@pytest.mark.parametrize(
    ("reviewed", "grade"),
    [(BLUEPRINT_HEAD, "bronze"), ("b" * 40, "gold")],
    ids=["this head", "an older head"],
)
def test_should_grade_bronze_only_when_the_review_of_the_same_head_names_a_conflict(
    tmp_path, reviewed, grade
):
    # Arrange
    conflict = REVIEW | {"result": "conflicts", "conflicts_with": "One sign-in page."}
    snapshots = FakeSnapshots(others={review_path(71, reviewed): conflict})
    github = FakeGitHub(pulls=(_blueprint_pull(),), paths={71: (DESIGN_FILE,)})
    target = _target(_records(tmp_path), github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.grade_labels == [(71, grade)]


@pytest.mark.parametrize(
    ("reviews", "row"),
    [
        ({review_path(71, BLUEPRINT_HEAD): REVIEW}, (REVIEW["after"], REVIEW["why"], REVIEW)),
        ({}, ("The lock", NO_REVIEW, None)),
    ],
    ids=["with a review", "with no review"],
)
def test_should_add_one_row_on_the_day_of_the_merge_when_the_user_merged_a_blueprint_pr(
    tmp_path, reviews, row
):
    # Arrange
    snapshots = FakeSnapshots(others=dict(reviews))
    github = FakeGitHub(pulls=(_blueprint_pull(),), paths={71: (DESIGN_FILE,)})
    target = _target(_records(tmp_path), github, snapshots=snapshots)
    target.execute(WatchGitHubRequest())
    tracked = snapshots.document["blueprint_prs"]
    github.pulls = ()
    github.pr_states = {71: _blueprint_state("MERGED", merged_at=MERGE_TIME)}

    # Act
    target.execute(WatchGitHubRequest())
    first = _rows(snapshots)
    snapshots.others[CHANGE_ISSUES] = {"issues": []}
    target.execute(WatchGitHubRequest())

    # Assert
    assert tracked == [71]
    assert first == [(MERGE_DAY, 71, *row)]
    assert (_rows(snapshots), snapshots.document["blueprint_prs"]) == ([], [])


def test_should_add_no_row_and_read_no_pr_when_the_factory_wrote_the_row_of_its_merge(tmp_path):
    # Arrange
    row = {"pr": 71, "change": "By the Factory.", "reason": "You asked.", "merged_at": MERGE_TIME}
    issues = {"issues": [{"date": MERGE_DAY, "seen_until": MERGE_TIME, "posted": 0, "changes": [row]}]}
    snapshots = FakeSnapshots(_watch_document() | {"blueprint_prs": [71]}, others={CHANGE_ISSUES: issues})
    github = FakeGitHub()
    target = _target(_records(tmp_path), github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert [entry[2] for entry in _rows(snapshots)] == ["By the Factory."]
    assert (github.pr_reads, snapshots.document["blueprint_prs"]) == ([], [])


@pytest.mark.parametrize(("state", "left"), [("CLOSED", []), ("OPEN", [71])])
def test_should_add_no_row_when_the_pr_left_the_list_with_no_merge(tmp_path, state, left):
    # Arrange
    snapshots = FakeSnapshots(_watch_document() | {"blueprint_prs": [71]})
    github = FakeGitHub(pr_states={71: _blueprint_state(state)})
    target = _target(_records(tmp_path), github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert (_rows(snapshots), snapshots.document["blueprint_prs"]) == ([], left)


def test_should_add_the_row_on_the_next_loop_when_the_merge_did_not_read(tmp_path):
    # Arrange
    snapshots = FakeSnapshots(_watch_document() | {"blueprint_prs": [71]})
    github = FakeGitHub(pr_states={71: _blueprint_state("MERGED", merged_at=MERGE_TIME)})
    github.pr_error = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "cut")
    target = _target(_records(tmp_path), github, snapshots=snapshots)
    target.execute(WatchGitHubRequest())
    unread = (_rows(snapshots), snapshots.document["blueprint_prs"])
    github.pr_error = None

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert unread == ([], [71])
    assert ([row[1] for row in _rows(snapshots)], snapshots.document["blueprint_prs"]) == ([71], [])


def test_should_keep_the_open_blueprint_prs_when_the_list_does_not_read(tmp_path):
    # Arrange
    snapshots = FakeSnapshots(_watch_document() | {"blueprint_prs": [71]})
    github = FakeGitHub(list_error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "cut"), issues=(_issue(),))
    target = _target(_records(tmp_path), github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert snapshots.document["blueprint_prs"] == [71]


def test_should_drop_the_reported_pr_when_every_other_read_of_the_loop_fails(tmp_path):
    # Arrange
    cut = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "cut")
    snapshots = FakeSnapshots(_watch_document() | {"blueprint_prs": [71]})
    github = FakeGitHub(pr_states={71: _blueprint_state("MERGED", merged_at=MERGE_TIME)}, issue_error=cut)
    target = _target(_records(tmp_path), github, snapshots=snapshots)

    # Act
    act = lambda: target.execute(WatchGitHubRequest())

    # Assert
    with pytest.raises(FactoryError, match="cut"):
        act()
    assert [row[1] for row in _rows(snapshots)] == [71]
    assert snapshots.document["blueprint_prs"] == []


class BrokenReviews(FakeSnapshots):
    """A store whose review file of PR 71 does not read."""

    def __init__(self, error: Exception, document=None) -> None:
        super().__init__(document)
        self.error = error

    def read(self, name):
        if name == review_path(71, BLUEPRINT_HEAD):
            raise self.error
        return super().read(name)


UNREADABLE = pytest.mark.parametrize(
    "error", [OSError("no access"), ValueError("no JSON")], ids=["no access", "no JSON"]
)


@UNREADABLE
def test_should_grade_the_next_blueprint_pr_when_a_review_file_does_not_read(tmp_path, error):
    # Arrange
    pulls = (_blueprint_pull(71), _blueprint_pull(72))
    github = FakeGitHub(pulls=pulls, paths={71: (DESIGN_FILE,), 72: (DESIGN_FILE,)})
    snapshots = BrokenReviews(error)
    target = _target(_records(tmp_path), github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert github.grade_labels == [(72, "gold")]
    assert snapshots.document["blueprint_prs"] == [71, 72]


@UNREADABLE
def test_should_report_the_next_merge_when_a_review_file_does_not_read(tmp_path, error):
    # Arrange
    merged = {number: _blueprint_state("MERGED", number, MERGE_TIME) for number in (71, 72)}
    github = FakeGitHub(pr_states=merged)
    snapshots = BrokenReviews(error, _watch_document() | {"blueprint_prs": [71, 72]})
    target = _target(_records(tmp_path), github, snapshots=snapshots)

    # Act
    target.execute(WatchGitHubRequest())

    # Assert
    assert [row[1] for row in _rows(snapshots)] == [72]
    assert snapshots.document["blueprint_prs"] == [71]
