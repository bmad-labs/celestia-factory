import pytest

from celestia.modules.knowledge.knowledge_controller import KnowledgeController
from celestia.modules.knowledge.knowledge_module import rpc_methods, timer_entries
from celestia.modules.knowledge.models.requests.lint_wikis_request import LintWikisRequest
from celestia.modules.knowledge.usecases.announce_daily_review_usecase import (
    AnnounceDailyReviewUseCase,
)
from celestia.modules.knowledge.usecases.decline_wiki_proposal_usecase import (
    DeclineWikiProposalUseCase,
)
from celestia.modules.knowledge.usecases.fakes import NOW, FakeConfig, FakeGitHub, records, wiki
from celestia.modules.knowledge.usecases.lesson_evidence import LessonEvidence
from celestia.modules.knowledge.usecases.lint_wikis_usecase import LintWikisUseCase
from celestia.modules.knowledge.usecases.propose_wiki_change_usecase import ProposeWikiChangeUseCase
from celestia.modules.knowledge.usecases.write_wiki_page_usecase import WriteWikiPageUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REPO = GitHubRepo("acme", "shop")
PAGE = {
    "request_id": "lab-1-dev:wiki:seed-user",
    "wiki": "lab-1",
    "page": "testing/seed-user.md",
    "text": "# Seed user\n\nShare one.\n",
    "log_line": "testing/seed-user: first page",
}


class FakeDays:
    def __init__(self, day=None):
        self._day = day

    def day(self):
        return self._day

    def save(self, day):
        self._day = day


class FakeBus:
    def __init__(self):
        self.commands = []

    def execute(self, command):
        self.commands.append(command)


def _controller(tmp_path):
    store = records(tmp_path, NOW)
    files = wiki(tmp_path, NOW)
    evidence = LessonEvidence(store, FakeGitHub(), FakeConfig(), REPO)
    return KnowledgeController(
        ProposeWikiChangeUseCase(store, files, evidence, lambda: NOW),
        WriteWikiPageUseCase(store, files, evidence, lambda: NOW),
        DeclineWikiProposalUseCase(store, lambda: NOW),
    )


def _lint(tmp_path):
    store = records(tmp_path, NOW)
    files = wiki(tmp_path, NOW)
    return LintWikisUseCase(store, files, FakeDays(), FakeBus(), lambda: NOW)


def _daily_review(tmp_path):
    store = records(tmp_path, NOW)
    return AnnounceDailyReviewUseCase(store, FakeBus(), None, lambda: NOW)


def test_should_hold_the_three_wiki_methods_when_the_module_is_read(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    methods = rpc_methods(target)

    # Assert
    assert list(methods) == ["agent.wiki.propose", "agent.wiki.write", "agent.wiki.decline"]


def test_should_run_the_wiki_lint_and_the_daily_review_on_the_loop_when_the_timers_are_read(tmp_path):
    # Arrange
    lint = _lint(tmp_path)
    daily_review = _daily_review(tmp_path)

    # Act
    entries = timer_entries(lint, daily_review)

    # Assert
    assert list(entries) == ["loop"]
    assert list(entries["loop"]) == ["knowledge.wiki-lint", "knowledge.daily-review"]


def test_should_lint_the_wikis_when_the_loop_entry_runs(tmp_path, monkeypatch):
    # Arrange
    lint = _lint(tmp_path)
    daily_review = _daily_review(tmp_path)
    seen = []
    monkeypatch.setattr(LintWikisUseCase, "execute", lambda self, request: seen.append(request) or 0)

    # Act
    timer_entries(lint, daily_review)["loop"]["knowledge.wiki-lint"]()

    # Assert
    assert seen == [LintWikisRequest()]


def test_should_refuse_the_user_when_the_write_method_runs_outside_a_session(tmp_path):
    # Arrange
    controller = _controller(tmp_path)
    run = rpc_methods(controller)["agent.wiki.write"]

    # Act
    act = lambda: run(Caller(), PAGE)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
