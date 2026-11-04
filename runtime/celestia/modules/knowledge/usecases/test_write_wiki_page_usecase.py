import pytest

from celestia.modules.knowledge.models.requests.write_wiki_page_request import WriteWikiPageRequest
from celestia.modules.knowledge.usecases.fakes import NOW, FakeConfig, FakeGitHub, records, wiki
from celestia.modules.knowledge.usecases.lesson_evidence import LessonEvidence
from celestia.modules.knowledge.usecases.write_wiki_page_usecase import WriteWikiPageUseCase
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.decision import DECISIONS_LOG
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
DECISION_ID = "0199a6f0-0300-7000-8000-000000000300"
PAGE = {
    "request_id": "lab-1-dev:wiki:seed-user",
    "wiki": "lab-1",
    "page": "testing/seed-user.md",
    "text": "# Seed user\n\nOne seed user serves every test.\n",
    "log_line": "testing/seed-user: why tests share one seed user",
}


def _target(tmp_path, github=None, login="phanes"):
    store = records(tmp_path, NOW)
    return (
        WriteWikiPageUseCase(
            wiki(tmp_path, NOW),
            LessonEvidence(store, github or FakeGitHub(), FakeConfig(login), REPO),
            lambda: NOW,
        ),
        store,
    )


def _request(caller=DEV, **changes):
    return WriteWikiPageRequest.from_params(PAGE | changes, caller)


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
