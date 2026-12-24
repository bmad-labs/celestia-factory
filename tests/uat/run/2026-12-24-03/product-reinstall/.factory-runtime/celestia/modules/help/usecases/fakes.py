"""Test fakes for the help use cases: the records, the clocks, and the outside calls an Escalation makes."""

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from celestia.modules.help.commands.handlers.open_escalation_handler import OpenEscalationHandler
from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.help.usecases.open_escalation_usecase import OpenEscalationUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.apis.fakes import FakeQuestionThread
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.types.awake_duration import AwakeDuration
from celestia.shared.domain.types.github_objects import Comment, Issue, NewIssue, PullRequestState
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

ISSUE = Issue(57, "https://github.com/acme/shop/issues/57")
COMMENT = Comment(1003, "https://github.com/acme/shop/issues/57#issuecomment-1003")


class FakeJournal:
    def note(self, path):
        pass


class FakeClock:
    """A clock the test moves: wall time and awake time are set apart, so a sleep needs no suspend.

    `awake_by_moment` answers the awake time since one named moment and falls back to `awake`, so a pass
    that asks twice (the health digest for the digest and for each run) sees two different answers.
    """

    def __init__(self, now: datetime = datetime(2026, 11, 2, 9, 0, tzinfo=UTC), awake_by_moment=None) -> None:
        self.wall = now
        self.awake = timedelta(0)
        self.awake_by_moment = dict(awake_by_moment or {})
        self.asked: list[datetime] = []

    def now(self) -> datetime:
        return self.wall

    def monotonic(self) -> float:
        return 0.0

    def awake_since(self, moment: datetime) -> AwakeDuration:
        self.asked.append(moment)
        return AwakeDuration(self.awake_by_moment.get(moment, self.awake).total_seconds())


@dataclass
class FakeGitHub(FakeQuestionThread):
    """The calls an Escalation makes on an issue or a PR, the lookup that finds the issue a retry already opened, and the
    comment a Decision Record copies itself into."""

    existing_issue: Issue | None = None
    existing_comment: Comment | None = None
    close_error: Exception | None = None
    lookups: list[str] = field(default_factory=list)
    opened: list[NewIssue] = field(default_factory=list)
    closed: list[int] = field(default_factory=list)
    comment_lookups: list[tuple] = field(default_factory=list)
    commented: list[tuple[int, str]] = field(default_factory=list)
    pr_state: str = "OPEN"

    def read_pr(self, number: int) -> PullRequestState:
        merged_at = "2026-11-02T08:55:00Z" if self.pr_state == "MERGED" else None
        url = f"https://github.com/acme/shop/pull/{number}"
        return PullRequestState(
            number, url, "a" * 40, "story/1-2-x", "staging", self.pr_state, merged_at, "a Story PR"
        )

    def find_issue(self, key: str) -> Issue | None:
        self.lookups.append(key)
        return self.existing_issue

    def open_issue(self, request: NewIssue) -> Issue:
        self.opened.append(request)
        return ISSUE

    def close_issue(self, number: int) -> None:
        if self.close_error is not None:
            raise self.close_error
        self.closed.append(number)

    def find_comment(self, number: int, key: str, review_thread: bool) -> Comment | None:
        self.comment_lookups.append((number, key, review_thread))
        return self.existing_comment

    def comment(self, number: int, body: str, in_reply_to: int | None = None) -> Comment:
        self.commented.append((number, body))
        self.write(number, body)
        return COMMENT


@dataclass
class FakeSessions:
    """The registry as the display-name lookup reads it."""

    entries: tuple = ()

    def sessions(self) -> list:
        return list(self.entries)


class FakeConfig:
    """`config.load().factory.user_github_login`: the one setting an Escalation reads."""

    def __init__(self, login: str = "phanes") -> None:
        self.login = login

    def load(self):
        return SimpleNamespace(factory=SimpleNamespace(user_github_login=self.login))


_HIDDEN_PARTS = re.compile(r"<!--.*?-->|<details>.*?</details>|```diff\n.*?\n```", re.DOTALL)
_MACHINE_WORDS = re.compile(
    r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b"
    r"|\b(?=[a-f]*[0-9])(?=[0-9]*[a-f])[0-9a-f]{7,40}\b"
    r"|\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}"
    r"|\blab-\d+(?:-dev|-validator)?\b"
    r"|\b(?:delivery-manager|review-lead|operations-director)\b"
)


def machine_words(body: str) -> list[str]:
    """Every id, SHA, UTC time and Agent id a reader sees: outside `Technical details` and quoted code."""
    return _MACHINE_WORDS.findall(_HIDDEN_PARTS.sub("", body))


def escalation_body(command: OpenEscalationCommand, now: datetime) -> str:
    """The question the runner's command leads to, through the real handler and use case."""
    github = FakeGitHub()
    records = SimpleNamespace(
        find_by_request_id=lambda path, request_id: None, append=lambda path, record: record
    )
    session = make_session(command.agent_id, command.role, "sid", 1, display_name="Nahida")
    usecase = OpenEscalationUseCase(
        github, records, FakeSessions((session,)), FakeConfig(), GitHubRepo("acme", "shop"), lambda: now
    )
    OpenEscalationHandler(usecase).execute(command)
    return github.opened[0].body if github.opened else github.commented[0][1]


def repository(factory_root, now: datetime) -> JsonlRecordRepository:
    return JsonlRecordRepository(factory_root, FakeJournal(), JsonschemaValidator(), lambda: now)
