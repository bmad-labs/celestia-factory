import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.delivery.usecases.report_changes_usecase import ReportChangesUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.rules.change_issue import (
    CHANGE_ISSUES,
    Change,
    issues_document,
    issues_from,
    with_change,
)
from celestia.shared.domain.types.github_objects import Issue, IssueComment
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 12, 24, 9, 0, tzinfo=UTC)
DAY = NOW.astimezone().date().isoformat()
INBOX = "agents/operations-director/inbox.jsonl"
CUT = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "the call was cut")


class FakeGitHub:
    """The issues by number; `lost` makes the next open call go through and lose its answer."""

    def __init__(self):
        self.bodies = {}
        self.requests = []
        self.edits = 0
        self.closed = set()
        self.comments = {}
        self.lost = False
        self.broken = set()

    def find_issue(self, key):
        found = [number for number, body in self.bodies.items() if f"key={key} -->" in body]
        return Issue(found[0], "") if found else None

    def open_issue(self, request):
        number = 143 + len(self.bodies)
        self.bodies[number] = request.body
        self.requests.append(request)
        if self.lost:
            self.lost = False
            raise CUT
        return Issue(number, "")

    def edit_issue(self, number, body):
        self.edits += 1
        self.bodies[number] = body

    def issue_comments(self, number):
        if number in self.broken:
            raise CUT
        return self.comments.get(number, ())

    def issue_state(self, number):
        return "CLOSED" if number in self.closed else "OPEN"


class World:
    def __init__(self):
        self.github = FakeGitHub()
        self.records = FakeRecords()
        self.documents = {}
        self.woken = []
        self.now = NOW
        settings = SimpleNamespace(factory=SimpleNamespace(user_github_login="octocat"))
        self.target = ReportChangesUseCase(
            self.github,
            self.records,
            SimpleNamespace(read=self.documents.get, replace=self.documents.__setitem__),
            SimpleNamespace(load=lambda: settings),
            SimpleNamespace(execute=self.woken.append),
            lambda: self.now,
        )

    def merge(self, pr, now=NOW):
        change = Change(pr, f"change {pr}", f"reason {pr}", "2026-12-24T09:00:00Z")
        issues = with_change(issues_from(self.documents.get(CHANGE_ISSUES)), change, now)
        self.documents[CHANGE_ISSUES] = issues_document(issues)

    @property
    def issues(self):
        return self.documents[CHANGE_ISSUES]["issues"]


def _comment(number, body, author="octocat", at=NOW + timedelta(minutes=5)):
    return IssueComment(number, author, at, f"https://github.com/acme/shop/issues/143#{number}", body)


def test_should_open_one_issue_for_the_user_when_the_day_has_its_first_merge():
    # Arrange
    world = World()
    world.merge(141)

    # Act
    world.target.execute()
    world.target.execute()

    # Assert
    [request] = world.github.requests
    assert (request.title, request.assignee) == (f"Blueprint Changed — {DAY}", "octocat")
    assert "| change 141 | reason 141 | #141 |" in request.body
    assert "undo #141" in request.body
    assert world.github.edits == 0


def test_should_add_a_row_to_the_same_issue_when_the_day_has_a_second_merge():
    # Arrange
    world = World()
    world.merge(141)
    world.target.execute()
    world.merge(142)

    # Act
    world.target.execute()

    # Assert
    assert list(world.github.bodies) == [143]
    assert "| change 141 | reason 141 | #141 |" in world.github.bodies[143]
    assert "| change 142 | reason 142 | #142 |" in world.github.bodies[143]


def test_should_open_no_second_issue_when_the_answer_of_the_first_open_was_lost():
    # Arrange
    world = World()
    world.merge(141)
    world.github.lost = True

    # Act
    act = world.target.execute

    # Assert
    with pytest.raises(FactoryError):
        act()
    act()
    assert list(world.github.bodies) == [143]
    assert (world.issues[0]["issue"], world.issues[0]["posted"]) == (143, 1)


def test_should_pass_each_user_comment_to_the_director_once():
    # Arrange
    world = World()
    world.merge(141)
    world.target.execute()
    world.github.comments[143] = (_comment(1, "undo #141"), _comment(2, "me too", author="stranger"))

    # Act
    world.target.execute()
    world.target.execute()

    # Assert
    [item] = world.records.records(INBOX)
    assert (item.fields["item"], item.fields["text"]) == ("user-reply", "undo #141")
    assert [command.agent_id for command in world.woken] == ["operations-director"]


def test_should_read_the_last_comment_and_drop_the_issue_when_the_user_closed_it():
    # Arrange
    world = World()
    world.merge(141)
    world.target.execute()
    world.github.comments[143] = (_comment(1, "All good."),)
    world.github.closed.add(143)

    # Act
    world.target.execute()

    # Assert
    assert len(world.records.records(INBOX)) == 1
    assert world.issues == []


def test_should_open_a_new_issue_for_the_new_row_when_the_user_closed_the_first():
    # Arrange
    world = World()
    world.merge(141)
    world.target.execute()
    world.github.closed.add(143)
    world.merge(142)

    # Act
    world.target.execute()

    # Assert
    assert "change 142" not in world.github.bodies[143]
    assert "change 142" in world.github.bodies[144]
    assert "change 141" not in world.github.bodies[144]


def test_should_report_the_other_days_when_one_issue_does_not_read():
    # Arrange
    world = World()
    world.merge(141, NOW - timedelta(days=1))
    world.target.execute()
    world.github.broken.add(143)
    world.merge(142)

    # Act
    act = world.target.execute

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert "change 142" in world.github.bodies[144]
    assert [issue["issue"] for issue in world.issues] == [143, 144]


@pytest.mark.parametrize(("days", "left"), [(7, 1), (8, 0)])
def test_should_stop_the_watch_when_nobody_closed_the_issue_for_a_week(days, left):
    # Arrange
    world = World()
    world.merge(141)
    world.target.execute()
    world.now = NOW + timedelta(days=days)

    # Act
    world.target.execute()

    # Assert
    assert len(world.issues) == left


def test_should_write_a_document_the_design_schema_accepts():
    # Arrange
    world = World()
    world.merge(141)
    world.target.execute()
    designs = (
        Path(__file__).resolve().parents[5]
        / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
        / "designs/06-data-modeling"
    )
    schema = json.loads((designs / "change-issues.schema.json").read_text())
    common = json.loads((designs / "_common.schema.json").read_text())
    schema["$defs"] = common["$defs"]
    text = json.dumps(schema).replace("_common.schema.json#", "#")

    # Act
    violation = JsonschemaValidator().first_violation(world.documents[CHANGE_ISSUES], json.loads(text))

    # Assert
    assert violation is None
