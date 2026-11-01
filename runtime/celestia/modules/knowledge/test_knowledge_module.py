import pytest

from celestia.modules.knowledge.knowledge_controller import KnowledgeController
from celestia.modules.knowledge.knowledge_module import rpc_methods
from celestia.modules.knowledge.usecases.fakes import NOW, FakeConfig, FakeGitHub, records, wiki
from celestia.modules.knowledge.usecases.lesson_evidence import LessonEvidence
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


def _controller(tmp_path):
    store = records(tmp_path, NOW)
    files = wiki(tmp_path, NOW)
    evidence = LessonEvidence(store, FakeGitHub(), FakeConfig(), REPO)
    return KnowledgeController(
        ProposeWikiChangeUseCase(store, files, evidence, lambda: NOW),
        WriteWikiPageUseCase(files, evidence, lambda: NOW),
    )


def test_should_hold_the_two_wiki_methods_when_the_module_is_read(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    methods = rpc_methods(target)

    # Assert
    assert list(methods) == ["agent.wiki.propose", "agent.wiki.write"]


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
