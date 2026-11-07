import pytest

from celestia.modules.knowledge.models.requests.decline_wiki_proposal_request import (
    DeclineWikiProposalRequest,
)
from celestia.modules.knowledge.models.requests.write_wiki_page_request import WriteWikiPageRequest
from celestia.modules.knowledge.usecases.decline_wiki_proposal_usecase import (
    DeclineWikiProposalUseCase,
)
from celestia.modules.knowledge.usecases.fakes import NOW, FakeConfig, FakeGitHub, records, wiki
from celestia.modules.knowledge.usecases.lesson_evidence import LessonEvidence
from celestia.modules.knowledge.usecases.write_wiki_page_usecase import WriteWikiPageUseCase
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.decision import DECISIONS_LOG
from celestia.shared.domain.rules.wiki import CLOSED, PROPOSAL_INDEX, PROPOSED
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import CheckRun, PullRequestState
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REPO = GitHubRepo("acme", "shop")
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
VALIDATOR = Caller("lab-1-validator", Role.VALIDATOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
OTHER_DEV = Caller("lab-2-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
OD = Caller("operations-director", Role.OPERATIONS_DIRECTOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
DECISION_ID = "0199a6f0-0300-7000-8000-000000000300"
PAGE = {
    "request_id": "lab-1-dev:wiki:seed-user",
    "wiki": "lab-1",
    "page": "testing/seed-user.md",
    "text": "# Seed user\n\nOne seed user serves every test.\n",
    "log_line": "testing/seed-user: why tests share one seed user",
}
FACTORY = {
    "request_id": "operations-director:wiki:testing-test-users",
    "wiki": "factory",
    "page": "testing/test-users.md",
    "text": "# Test users\n\nShare one seed user.\n",
    "log_line": "testing/test-users: new page from proposal seed-user",
}


def _target(tmp_path, github=None, login="phanes"):
    store = records(tmp_path, NOW)
    return (
        WriteWikiPageUseCase(
            store,
            wiki(tmp_path, NOW),
            LessonEvidence(store, github or FakeGitHub(), FakeConfig(login), REPO),
            lambda: NOW,
        ),
        store,
    )


def _request(caller=DEV, **changes):
    return WriteWikiPageRequest.from_params(PAGE | changes, caller)


def _proposal(store, agent_id="lab-1-dev"):
    """One `wiki.proposed` waiting for the Librarian."""
    return store.append(
        PROPOSAL_INDEX,
        Record.create(
            agent_id,
            PROPOSED,
            f"{agent_id}:wiki-propose:seed-user",
            {"proposal_path": "wiki-proposals/seed-user.md", "topic": "one seed user"},
            NOW,
        ),
    )


def _decision(store):
    """One `decision.recorded` whose id is the one the lesson names."""
    return store.append(
        DECISIONS_LOG,
        Record(
            DECISION_ID,
            "2026-11-02T08:00:00Z",
            "delivery-manager",
            "decision.recorded",
            "delivery-manager:decision:seed-user",
            {
                "subject": "escalation",
                "question": "One seed user?",
                "user_words": "yes",
                "where": "tab",
                "escalation_id": "0199a6f0-0200-7000-8000-000000000200",
                "copy_url": "https://github.com/acme/shop/issues/57#issuecomment-1",
            },
        ),
    )


def test_should_create_the_wiki_write_the_page_log_it_and_list_it_when_a_lab_agent_writes(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)

    # Act
    result = target.execute(_request())

    # Assert
    folder = tmp_path / "labs/lab-1/wiki"
    assert (folder / "testing/seed-user.md").read_text() == PAGE["text"]
    assert (folder / "log.md").read_text() == (
        "- 2026-11-02T09:00:00Z testing/seed-user: why tests share one seed user\n"
    )
    assert (folder / "index.md").read_text() == "# Index\n\n- [testing/seed-user.md](testing/seed-user.md)\n"
    assert result.to_data() == {"path": "labs/lab-1/wiki/testing/seed-user.md"}


def test_should_archive_the_old_page_and_list_both_when_a_page_is_replaced(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)
    target.execute(_request())
    second = {"request_id": "lab-1-dev:wiki:seed-user-2", "page": "notes.md", "text": "# Notes\n"}

    # Act
    target.execute(_request(**second))
    target.execute(_request(request_id="lab-1-dev:wiki:seed-user-3", text="# Seed user\n\nTwo.\n"))

    # Assert
    folder = tmp_path / "labs/lab-1/wiki"
    [archived] = list((folder / "archive/testing").glob("seed-user.*.md"))
    assert archived.read_text() == PAGE["text"]
    assert (folder / "testing/seed-user.md").read_text() == "# Seed user\n\nTwo.\n"
    assert (folder / "index.md").read_text() == (
        "# Index\n\n- [notes.md](notes.md)\n- [testing/seed-user.md](testing/seed-user.md)\n"
    )
    assert len((folder / "log.md").read_text().splitlines()) == 3


def test_should_let_the_validator_write_its_own_lab_wiki_when_it_reports_what_it_saw(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)

    # Act
    result = target.execute(_request(VALIDATOR))

    # Assert
    assert result.to_data() == {"path": "labs/lab-1/wiki/testing/seed-user.md"}


def test_should_let_the_delivery_manager_write_any_lab_wiki_when_it_promotes_a_handover(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)

    # Act
    result = target.execute(_request(DM, wiki="lab-2"))

    # Assert
    assert result.to_data() == {"path": "labs/lab-2/wiki/testing/seed-user.md"}


def test_should_refuse_another_labs_agent_and_write_nothing_when_it_tries_a_lab_wiki(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)

    # Act
    act = lambda: target.execute(_request(OTHER_DEV))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert "not your Lab's Wiki" in raised.value.message
    assert not (tmp_path / "labs/lab-1").exists()


def test_should_refuse_the_factory_wiki_when_the_delivery_manager_asks_for_it(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)

    # Act
    act = lambda: target.execute(_request(DM, wiki="factory"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert "Librarian" in raised.value.message
    assert not (tmp_path / "wiki").exists()


def test_should_refuse_a_wiki_that_is_neither_factory_nor_a_lab_when_the_call_names_one(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)

    # Act
    act = lambda: target.execute(_request(DM, wiki="lab-one"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "lab-one" in raised.value.message


@pytest.mark.parametrize("page", ["/etc/hosts.md", "../outside.md", "index.md", "archive/x.md"])
def test_should_refuse_a_page_that_is_not_a_name_inside_the_wiki_when_the_call_names_one(tmp_path, page):
    # Arrange
    target, _ = _target(tmp_path)

    # Act
    act = lambda: target.execute(_request(DM, page=page))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "page:" in raised.value.message


def test_should_refuse_a_page_that_names_a_holdout_path_when_the_text_carries_one(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)
    text = "# Notes\n\nSee planning-artifacts/holdouts/login.md.\n"

    # Act
    act = lambda: target.execute(_request(text=text))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.HOLDOUT_PATH_REFUSED
    assert not (tmp_path / "labs/lab-1/wiki").exists()


def test_should_refuse_a_closed_proposal_on_a_lab_wiki_when_the_call_names_one(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)

    # Act
    act = lambda: target.execute(_request(closes=[DECISION_ID]))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "closes:" in raised.value.message


def test_should_refuse_a_lesson_without_evidence_and_write_nothing_when_a_page_carries_one(
    tmp_path,
):
    # Arrange
    target, _ = _target(tmp_path)
    text = "# Testing\n\n## Lesson\n\nShare one seed user.\n"

    # Act
    act = lambda: target.execute(_request(text=text))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert 'the lesson "Lesson" has no evidence' in raised.value.message
    assert not (tmp_path / "labs/lab-1/wiki").exists()


def test_should_write_a_lesson_that_names_a_decision_record_when_the_record_exists(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    _decision(store)
    text = f"# Testing\n\n## Lesson\n\nShare one seed user (decision {DECISION_ID}).\n"

    # Act
    result = target.execute(_request(text=text))

    # Assert
    assert result.to_data()["path"] == "labs/lab-1/wiki/testing/seed-user.md"


def test_should_refuse_a_lesson_that_names_a_decision_record_nobody_wrote_when_it_carries_one(
    tmp_path,
):
    # Arrange
    target, _ = _target(tmp_path)
    text = f"# Testing\n\n## Lesson\n\nShare one seed user (decision {DECISION_ID}).\n"

    # Act
    act = lambda: target.execute(_request(text=text))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "which is not a Decision Record" in raised.value.message


def test_should_refuse_a_lesson_that_names_an_unmerged_pull_request_when_it_carries_one(tmp_path):
    # Arrange
    github = FakeGitHub(
        pulls={
            42: PullRequestState(
                42,
                "https://github.com/acme/shop/pull/42",
                "abc123",
                "story/1-2-login",
                "staging",
                "OPEN",
                None,
                "1-2: add login (#42)",
            )
        }
    )
    target, _ = _target(tmp_path, github)
    text = "# Testing\n\n## Lesson\n\nShare one seed user (https://github.com/acme/shop/pull/42).\n"

    # Act
    act = lambda: target.execute(_request(text=text))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "which is not a merged PR that passed all checks" in raised.value.message
    assert github.asked == [("pull", 42)]


def test_should_write_a_lesson_that_names_a_merged_pull_request_whose_checks_passed(tmp_path):
    # Arrange
    github = FakeGitHub(
        pulls={
            42: PullRequestState(
                42,
                "https://github.com/acme/shop/pull/42",
                "abc123",
                "story/1-2-login",
                "staging",
                "MERGED",
                "2026-11-02T08:00:00Z",
                "1-2: add login (#42)",
            )
        },
        checks={"abc123": (CheckRun("factory-quality", "completed", "success"),)},
    )
    target, _ = _target(tmp_path, github)
    text = "# Testing\n\n## Lesson\n\nShare one seed user (https://github.com/acme/shop/pull/42).\n"

    # Act
    result = target.execute(_request(text=text))

    # Assert
    assert result.to_data()["path"] == "labs/lab-1/wiki/testing/seed-user.md"
    assert github.asked == [("pull", 42), ("checks", "abc123")]


def test_should_write_a_page_with_no_lesson_and_ask_github_nothing_when_the_page_teaches_nothing(
    tmp_path,
):
    # Arrange
    github = FakeGitHub()
    target, _ = _target(tmp_path, github)

    # Act
    target.execute(_request())

    # Assert
    assert github.asked == []


def test_should_refuse_the_write_when_the_method_runs_outside_a_session():
    # Arrange
    params = PAGE

    # Act
    act = lambda: WriteWikiPageRequest.from_params(params, Caller())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_write_the_factory_page_and_close_the_proposal_when_the_librarian_folds_one(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    proposal = _proposal(store)
    request = _request(OD, **FACTORY | {"closes": [proposal.id]})

    # Act
    result = target.execute(request)

    # Assert
    folder = tmp_path / "wiki"
    assert (folder / "testing/test-users.md").read_text() == FACTORY["text"]
    assert (folder / "log.md").read_text() == (
        "- 2026-11-02T09:00:00Z testing/test-users: new page from proposal seed-user\n"
    )
    assert (folder / "index.md").read_text() == (
        "# Index\n\n- [testing/test-users.md](testing/test-users.md)\n"
    )
    [closed] = [record for record in store.records(PROPOSAL_INDEX) if record.kind == CLOSED]
    assert closed.request_id == f"operations-director:wiki-close:{proposal.id}"
    assert closed.fields == {
        "proposal_id": proposal.id,
        "result": "merged",
        "page": "testing/test-users.md",
    }
    assert result.to_data() == {"path": "wiki/testing/test-users.md"}


def test_should_write_one_close_record_when_the_same_write_is_retried(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    proposal = _proposal(store)
    request = _request(OD, **FACTORY | {"closes": [proposal.id]})

    # Act
    target.execute(request)
    target.execute(request)

    # Assert
    closes = [record for record in store.records(PROPOSAL_INDEX) if record.kind == CLOSED]
    assert len(closes) == 1


def test_should_refuse_a_fold_when_the_proposal_was_declined(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    proposal = _proposal(store)
    DeclineWikiProposalUseCase(store, lambda: NOW).execute(
        DeclineWikiProposalRequest.from_params(
            {
                "request_id": "operations-director:wiki-decline:seed-user",
                "proposal_id": proposal.id,
                "reason": "The lesson links no evidence",
            },
            OD,
        )
    )
    request = _request(
        OD,
        **FACTORY
        | {
            "request_id": "operations-director:wiki:testing-test-users:2",
            "page": "testing/other.md",
            "text": "# Other\n\nAnother page.\n",
            "log_line": "testing/other: second fold",
            "closes": [proposal.id],
        },
    )

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "closed as declined" in raised.value.message
    assert not (tmp_path / "wiki/testing/other.md").exists()
    assert not (tmp_path / "wiki/index.md").exists()


def test_should_write_no_page_and_no_log_line_when_a_fold_is_refused(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)
    request = _request(OD, **FACTORY | {"closes": ["0199a6f0-0600-7000-8000-0000000006ff"]})

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "is not a Wiki Proposal" in raised.value.message
    assert not (tmp_path / "wiki").exists()


def test_should_write_one_log_line_when_the_same_write_is_retried(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    proposal = _proposal(store)
    request = _request(OD, **FACTORY | {"closes": [proposal.id]})

    # Act
    target.execute(request)
    target.execute(request)

    # Assert
    assert (tmp_path / "wiki/log.md").read_text().splitlines() == [
        "- 2026-11-02T09:00:00Z testing/test-users: new page from proposal seed-user"
    ]
    assert not (tmp_path / "wiki/archive").exists()


@pytest.mark.parametrize("role", [role for role in Role if role is not Role.OPERATIONS_DIRECTOR], ids=str)
def test_should_refuse_every_role_but_the_operations_director_when_a_factory_wiki_write_is_asked(
    tmp_path, role
):
    # Arrange
    target, _ = _target(tmp_path)
    caller = Caller("lab-1-dev", role, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
    request = _request(caller, **FACTORY | {"closes": []})

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert "Librarian" in raised.value.message
    assert not (tmp_path / "wiki").exists()


def test_should_serve_agent_wiki_write_as_the_librarian_when_the_od_session_calls_it(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)
    request = _request(OD, **FACTORY | {"closes": []})

    # Act
    result = target.execute(request)

    # Assert
    assert result.to_data() == {"path": "wiki/testing/test-users.md"}
    assert (tmp_path / "wiki/testing/test-users.md").read_text() == FACTORY["text"]


def test_should_close_each_proposal_when_one_write_folds_two(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    first = _proposal(store, "lab-1-dev")
    second = _proposal(store, "lab-2-dev")
    request = _request(
        OD,
        **FACTORY
        | {"request_id": "operations-director:wiki:testing-test-users:two", "closes": [first.id, second.id]},
    )

    # Act
    target.execute(request)

    # Assert
    closes = [record for record in store.records(PROPOSAL_INDEX) if record.kind == CLOSED]
    assert [record.fields["proposal_id"] for record in closes] == [first.id, second.id]


def test_should_refuse_a_fold_when_the_proposal_was_folded_into_another_page(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    proposal = _proposal(store)
    target.execute(_request(OD, **FACTORY | {"closes": [proposal.id]}))
    second = _request(
        OD,
        **FACTORY
        | {
            "request_id": "operations-director:wiki:testing-other",
            "page": "testing/other.md",
            "text": "# Other\n\nAnother page.\n",
            "log_line": "testing/other: second fold",
            "closes": [proposal.id],
        },
    )

    # Act
    act = lambda: target.execute(second)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "closed as merged into testing/test-users.md" in raised.value.message
    assert not (tmp_path / "wiki/testing/other.md").exists()
    assert (tmp_path / "wiki/log.md").read_text().splitlines() == [
        "- 2026-11-02T09:00:00Z testing/test-users: new page from proposal seed-user"
    ]
