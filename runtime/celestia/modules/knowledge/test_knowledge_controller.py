from celestia.modules.knowledge.knowledge_controller import KnowledgeController
from celestia.modules.knowledge.usecases.decline_wiki_proposal_usecase import (
    DeclineWikiProposalUseCase,
)
from celestia.modules.knowledge.usecases.fakes import NOW, FakeConfig, FakeGitHub, records, wiki
from celestia.modules.knowledge.usecases.lesson_evidence import LessonEvidence
from celestia.modules.knowledge.usecases.propose_wiki_change_usecase import ProposeWikiChangeUseCase
from celestia.modules.knowledge.usecases.write_wiki_page_usecase import WriteWikiPageUseCase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_repo import GitHubRepo

REPO = GitHubRepo("acme", "shop")
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PROPOSAL = {
    "request_id": "lab-1-dev:wiki-propose:seed-user",
    "slug": "seed-user",
    "topic": "one seed user",
    "text": "Share the seed user in every e2e test.",
}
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
        WriteWikiPageUseCase(store, files, evidence, lambda: NOW),
        DeclineWikiProposalUseCase(store, lambda: NOW),
    )


def test_should_answer_the_record_and_the_path_when_the_propose_method_runs(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    response = target.agent_wiki_propose(DEV, PROPOSAL)

    # Assert
    assert response.to_dict()["status"] == "ok"
    assert response.data["proposal_path"] == "wiki-proposals/seed-user.md"
    assert response.data["record_id"]


def test_should_answer_the_page_path_when_the_write_method_runs(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    response = target.agent_wiki_write(DEV, PAGE)

    # Assert
    assert response.to_dict()["status"] == "ok"
    assert response.data == {"path": "labs/lab-1/wiki/testing/seed-user.md"}


def test_should_answer_the_close_record_when_the_decline_method_runs(tmp_path):
    # Arrange
    target = _controller(tmp_path)
    proposed = target.agent_wiki_propose(DEV, PROPOSAL).data["record_id"]
    decline = {
        "request_id": "operations-director:wiki-decline:seed-user",
        "proposal_id": proposed,
        "reason": "The lesson links no evidence",
    }

    # Act
    response = target.agent_wiki_decline(Caller("operations-director", Role.OPERATIONS_DIRECTOR), decline)

    # Assert
    assert response.to_dict()["status"] == "ok"
    assert response.data["record_id"]
