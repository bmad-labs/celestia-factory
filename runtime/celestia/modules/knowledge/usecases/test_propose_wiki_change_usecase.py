import json

import pytest

from celestia.modules.knowledge.models.requests.propose_wiki_change_request import (
    ProposeWikiChangeRequest,
)
from celestia.modules.knowledge.usecases.fakes import NOW, FakeConfig, FakeGitHub, records, wiki
from celestia.modules.knowledge.usecases.lesson_evidence import LessonEvidence
from celestia.modules.knowledge.usecases.propose_wiki_change_usecase import ProposeWikiChangeUseCase
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.decision import DECISIONS_LOG
from celestia.shared.domain.rules.wiki import PROPOSAL_INDEX
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import CheckRun, PullRequestState
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REPO = GitHubRepo("acme", "shop")
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
DECISION_ID = "0199a6f0-0300-7000-8000-000000000300"
PR_URL = "https://github.com/acme/shop/pull/42"
PROPOSAL = {
    "request_id": "dev:wiki-propose:seed-user",
    "slug": "seed-user",
    "topic": "one seed user",
    "text": "Share the App Validator's seed user in every e2e test.",
}


def _target(tmp_path, github=None, login="phanes"):
    store = records(tmp_path, NOW)
    return (
        ProposeWikiChangeUseCase(
            store,
            wiki(tmp_path, NOW),
            LessonEvidence(store, github or FakeGitHub(), FakeConfig(login), REPO),
            lambda: NOW,
        ),
        store,
    )


def _request(caller=DEV, **changes):
    return ProposeWikiChangeRequest.from_params(PROPOSAL | changes, caller)


def _decision(store):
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


def test_should_write_the_proposal_file_and_one_record_when_an_agent_proposes(tmp_path):
    # Arrange
    target, store = _target(tmp_path)

    # Act
    result = target.execute(_request())

    # Assert
    [record] = store.records(PROPOSAL_INDEX)
    assert record.kind == "wiki.proposed"
    assert record.agent == "lab-1-dev"
    assert record.fields == {"proposal_path": "wiki-proposals/seed-user.md", "topic": "one seed user"}
    assert (tmp_path / "wiki-proposals/seed-user.md").read_text() == (
        "# one seed user\n\nShare the App Validator's seed user in every e2e test.\n"
    )
    assert result.to_data() == {"record_id": record.id, "proposal_path": "wiki-proposals/seed-user.md"}


def test_should_carry_the_evidence_the_call_names_when_a_proposal_has_a_ref(tmp_path):
    # Arrange
    target, store = _target(tmp_path)

    # Act
    target.execute(_request(evidence=[PR_URL]))

    # Assert
    [record] = store.records(PROPOSAL_INDEX)
    assert record.fields["evidence"] == [PR_URL]
    assert (
        "## Evidence\n\n- https://github.com/acme/shop/pull/42\n"
        in (tmp_path / "wiki-proposals/seed-user.md").read_text()
    )


def test_should_answer_the_first_record_and_write_it_once_when_the_same_call_is_retried(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    first = target.execute(_request())

    # Act
    again = target.execute(_request())

    # Assert
    assert again.to_data() == first.to_data()
    assert len(store.records(PROPOSAL_INDEX)) == 1


def test_should_refuse_a_request_id_reused_with_other_input_when_the_topic_changes(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)
    target.execute(_request())

    # Act
    act = lambda: target.execute(_request(topic="another topic"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert json.loads((tmp_path / "wiki-proposals/index.jsonl").read_text().splitlines()[0])["topic"] == (
        "one seed user"
    )


def test_should_refuse_a_proposal_that_names_a_holdout_path_when_the_text_carries_one(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)
    text = "Read planning-artifacts/holdouts/login.md before the test."

    # Act
    act = lambda: target.execute(_request(text=text))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.HOLDOUT_PATH_REFUSED
    assert not (tmp_path / "wiki-proposals").exists()


def test_should_refuse_a_proposal_whose_evidence_refs_a_holdout_path_when_it_does(tmp_path):
    # Arrange
    target, _ = _target(tmp_path)

    # Act
    act = lambda: target.execute(_request(evidence=["planning-artifacts/holdouts/login.md"]))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.HOLDOUT_PATH_REFUSED
    assert "evidence:" in raised.value.message


def test_should_refuse_a_lesson_with_no_evidence_and_write_nothing_when_the_proposal_has_one(
    tmp_path,
):
    # Arrange
    target, store = _target(tmp_path)
    text = "## Lesson\n\nShare one seed user.\n"

    # Act
    act = lambda: target.execute(_request(text=text))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert 'the lesson "Lesson" has no evidence' in raised.value.message
    assert store.records(PROPOSAL_INDEX) == []
    assert not (tmp_path / "wiki-proposals").exists()


def test_should_take_the_proposal_evidence_field_for_the_lesson_when_the_body_has_no_link(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    _decision(store)
    text = "## Lesson\n\nShare one seed user.\n"

    # Act
    result = target.execute(_request(text=text, evidence=[DECISION_ID]))

    # Assert
    assert result.to_data()["proposal_path"] == "wiki-proposals/seed-user.md"


def test_should_take_an_issue_the_user_filed_as_the_evidence_when_a_lesson_names_one(tmp_path):
    # Arrange
    github = FakeGitHub(authors={57: "phanes"})
    target, _ = _target(tmp_path, github)
    text = "## Lesson\n\nShare one seed user (https://github.com/acme/shop/issues/57).\n"

    # Act
    result = target.execute(_request(text=text))

    # Assert
    assert result.to_data()["proposal_path"] == "wiki-proposals/seed-user.md"
    assert github.asked == [("issue", 57)]


def test_should_refuse_an_issue_another_account_filed_when_a_lesson_names_one(tmp_path):
    # Arrange
    github = FakeGitHub(authors={57: "celestia-factory[bot]"})
    target, _ = _target(tmp_path, github)
    text = "## Lesson\n\nShare one seed user (https://github.com/acme/shop/issues/57).\n"

    # Act
    act = lambda: target.execute(_request(text=text))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "not an issue the User filed" in raised.value.message


def test_should_write_a_lesson_whose_merged_pull_request_passed_every_check_when_it_names_one(
    tmp_path,
):
    # Arrange
    github = FakeGitHub(
        pulls={
            42: PullRequestState(
                42,
                PR_URL,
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
    text = f"## Lesson\n\nShare one seed user ({PR_URL}).\n"

    # Act
    result = target.execute(_request(text=text))

    # Assert
    assert result.to_data()["proposal_path"] == "wiki-proposals/seed-user.md"


def test_should_refuse_a_lesson_whose_pull_request_failed_a_check_when_it_names_one(tmp_path):
    # Arrange
    github = FakeGitHub(
        pulls={
            42: PullRequestState(
                42,
                PR_URL,
                "abc123",
                "story/1-2-login",
                "staging",
                "MERGED",
                "2026-11-02T08:00:00Z",
                "1-2: add login (#42)",
            )
        },
        checks={"abc123": (CheckRun("factory-quality", "completed", "failure"),)},
    )
    target, _ = _target(tmp_path, github)
    text = f"## Lesson\n\nShare one seed user ({PR_URL}).\n"

    # Act
    act = lambda: target.execute(_request(text=text))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "not a merged PR that passed all checks" in raised.value.message


def test_should_write_a_proposal_with_no_lesson_and_ask_github_nothing_when_the_text_teaches_none(
    tmp_path,
):
    # Arrange
    github = FakeGitHub()
    target, _ = _target(tmp_path, github)

    # Act
    target.execute(_request())

    # Assert
    assert github.asked == []


def test_should_refuse_the_proposal_when_the_method_runs_outside_a_session():
    # Arrange
    params = PROPOSAL

    # Act
    act = lambda: ProposeWikiChangeRequest.from_params(params, Caller())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_refuse_a_pasted_body_as_an_evidence_ref_when_the_proposal_carries_one():
    # Arrange
    body = "line one\nline two"

    # Act
    act = lambda: ProposeWikiChangeRequest.from_params(PROPOSAL | {"evidence": [body]}, DEV)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "evidence:" in raised.value.message


def test_should_refuse_a_proposal_name_that_climbs_out_when_the_call_names_one():
    # Arrange
    body = PROPOSAL | {"slug": "../../etc/passwd"}

    # Act
    act = lambda: ProposeWikiChangeRequest.from_params(body, DEV)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "slug:" in raised.value.message
