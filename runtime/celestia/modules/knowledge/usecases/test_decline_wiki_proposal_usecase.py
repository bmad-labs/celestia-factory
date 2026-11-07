import pytest

from celestia.modules.knowledge.models.requests.decline_wiki_proposal_request import (
    DeclineWikiProposalRequest,
)
from celestia.modules.knowledge.usecases.decline_wiki_proposal_usecase import (
    DeclineWikiProposalUseCase,
)
from celestia.modules.knowledge.usecases.fakes import NOW, records
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.wiki import CLOSED, PROPOSAL_INDEX, PROPOSED, close_request_id
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

OD = Caller("operations-director", Role.OPERATIONS_DIRECTOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PROPOSAL_ID = "0199a6f0-0600-7000-8000-000000000600"
REASON = "The lesson links no Decision Record, issue or merged PR"


def _target(tmp_path):
    store = records(tmp_path, NOW)
    return DeclineWikiProposalUseCase(store, lambda: NOW), store


def _proposal(store, record_id=PROPOSAL_ID):
    return store.append(
        PROPOSAL_INDEX,
        Record(
            record_id,
            "2026-11-02T09:00:00Z",
            "lab-1-dev",
            PROPOSED,
            "lab-1-dev:wiki-propose:seed-user",
            {"proposal_path": "wiki-proposals/seed-user.md", "topic": "one seed user"},
        ),
    )


def _request(**changes):
    params = {
        "request_id": "operations-director:wiki-decline:seed-user",
        "proposal_id": PROPOSAL_ID,
        "reason": REASON,
    }
    return DeclineWikiProposalRequest.from_params(params | changes, OD)


def test_should_record_the_reason_when_the_librarian_declines_a_lesson_without_evidence(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    _proposal(store)

    # Act
    result = target.execute(_request())

    # Assert
    [closed] = [record for record in store.records(PROPOSAL_INDEX) if record.kind == CLOSED]
    assert closed.fields == {
        "proposal_id": PROPOSAL_ID,
        "result": "declined",
        "reason": REASON,
    }
    assert closed.request_id == close_request_id("operations-director", PROPOSAL_ID)
    assert result.to_data() == {"record_id": closed.id}


def test_should_return_the_first_close_when_the_decline_retries(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    _proposal(store)
    first = target.execute(_request())

    # Act
    again = target.execute(_request(request_id="operations-director:wiki-decline:seed-user:2"))

    # Assert
    assert again.to_data() == first.to_data()
    assert len([record for record in store.records(PROPOSAL_INDEX) if record.kind == CLOSED]) == 1


def test_should_refuse_cf104_when_the_decline_retries_with_another_reason(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    _proposal(store)
    target.execute(_request())

    # Act
    act = lambda: target.execute(_request(reason="A different reason"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert "another reason" in raised.value.message


def test_should_refuse_an_unknown_proposal_when_the_librarian_declines_one(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    _proposal(store)

    # Act
    act = lambda: target.execute(_request(proposal_id="0199a6f0-0600-7000-8000-0000000006ff"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "is not a Wiki Proposal" in raised.value.message


def test_should_refuse_a_decline_when_the_proposal_was_merged(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    proposal = _proposal(store)
    store.append(
        PROPOSAL_INDEX,
        Record.create(
            "operations-director",
            CLOSED,
            close_request_id("operations-director", proposal.id),
            {"proposal_id": proposal.id, "result": "merged", "page": "testing/test-users.md"},
            NOW,
        ),
    )

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "closed already" in raised.value.message
    assert close_request_id("operations-director", proposal.id) in raised.value.message


def test_should_refuse_a_decline_when_another_key_closed_the_proposal(tmp_path):
    # Arrange
    target, store = _target(tmp_path)
    proposal = _proposal(store)
    store.append(
        PROPOSAL_INDEX,
        Record.create(
            "operations-director",
            CLOSED,
            "operations-director:wiki-close:earlier",
            {"proposal_id": proposal.id, "result": "declined", "reason": "no evidence"},
            NOW,
        ),
    )

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "closed already" in raised.value.message
