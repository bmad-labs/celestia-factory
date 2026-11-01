"""Test fakes for the knowledge use cases: the two stores, the config, and the GitHub reads evidence uses."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import SimpleNamespace

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.types.github_objects import CheckRun, PullRequestState
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.files.repositories.wiki_file_repository import WikiFileRepository

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


class FakeJournal:
    def __init__(self) -> None:
        self.paths: list[str] = []

    def note(self, path: str) -> None:
        self.paths.append(path)


@dataclass
class FakeGitHub:
    """The three reads a lesson's evidence makes, each answered from what the test set."""

    authors: dict[int, str] = field(default_factory=dict)
    pulls: dict[int, PullRequestState] = field(default_factory=dict)
    checks: dict[str, tuple[CheckRun, ...]] = field(default_factory=dict)
    asked: list[tuple[str, int | str]] = field(default_factory=list)

    def issue_author(self, number: int) -> str:
        self.asked.append(("issue", number))
        return self.authors[number]

    def read_pr(self, number: int) -> PullRequestState:
        self.asked.append(("pull", number))
        return self.pulls[number]

    def check_runs(self, sha: str) -> tuple[CheckRun, ...]:
        self.asked.append(("checks", sha))
        return self.checks.get(sha, ())


class FakeConfig:
    """`config.load().factory.user_github_login`: the one setting a lesson's evidence reads."""

    def __init__(self, login: str = "phanes") -> None:
        self.login = login

    def load(self):
        return SimpleNamespace(factory=SimpleNamespace(user_github_login=self.login))


def records(factory_root, now: datetime) -> JsonlRecordRepository:
    return JsonlRecordRepository(factory_root, FakeJournal(), JsonschemaValidator(), lambda: now)


def wiki(factory_root, now: datetime) -> WikiFileRepository:
    return WikiFileRepository(factory_root, FakeJournal(), lambda: now)
