from datetime import UTC, datetime

import pytest

from celestia.modules.memory.models.requests.add_diary_entry_request import AddDiaryEntryRequest
from celestia.modules.memory.usecases.add_diary_entry_usecase import AddDiaryEntryUseCase
from celestia.modules.memory.usecases.fakes import FakeRecords
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
PO_DIARY = "agents/po/diary/entries.jsonl"
CALLER = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def _request(**changes) -> AddDiaryEntryRequest:
    params = {
        "request_id": "po:diary:0001",
        "entry": "journal",
        "text": "Read the Story and planned the login form.",
        **changes,
    }
    return AddDiaryEntryRequest.from_params(params, CALLER)


def _target(records: FakeRecords | None = None) -> AddDiaryEntryUseCase:
    return AddDiaryEntryUseCase(records or FakeRecords(), lambda: NOW)


def test_should_append_one_diary_record_to_the_callers_own_file_when_a_journal_entry_is_added():
    # Arrange
    records = FakeRecords()
    target = _target(records)

    # Act
    presenter = target.execute(_request())

    # Assert
    [(path, record)] = records.appended
    assert path == PO_DIARY
    assert (record.kind, record.fields["text"]) == (
        "diary.journal",
        "Read the Story and planned the login form.",
    )
    assert presenter.to_data() == {"record_id": record.id}


def test_should_stamp_the_bound_id_when_a_record_is_written():
    # Arrange
    records = FakeRecords()
    target = _target(records)

    # Act
    target.execute(_request())

    # Assert
    [(_, record)] = records.appended
    assert (record.agent, record.request_id) == ("po", "po:diary:0001")


@pytest.mark.parametrize(
    ("entry", "kind"),
    [("journal", "diary.journal"), ("decision", "diary.decision"), ("lesson", "diary.lesson")],
)
def test_should_write_the_kind_of_the_entry_when_the_entry_names_one(entry, kind):
    # Arrange
    records = FakeRecords()
    target = _target(records)

    # Act
    target.execute(_request(entry=entry, reason="because"))

    # Assert
    [(_, record)] = records.appended
    assert record.kind == kind


def test_should_keep_the_reason_story_and_refs_when_a_decision_is_added():
    # Arrange
    records = FakeRecords()
    target = _target(records)

    # Act
    target.execute(
        _request(
            entry="decision",
            reason="Review finding 2 cites architecture 4.3.",
            story_id="1-2",
            refs=("https://github.com/tannt/shop/pull/42",),
        )
    )

    # Assert
    [(_, record)] = records.appended
    assert record.fields == {
        "text": "Read the Story and planned the login form.",
        "reason": "Review finding 2 cites architecture 4.3.",
        "story_id": "1-2",
        "refs": ["https://github.com/tannt/shop/pull/42"],
    }


def test_should_leave_the_reason_out_when_the_entry_is_no_decision():
    # Arrange
    records = FakeRecords()
    target = _target(records)

    # Act
    target.execute(_request(entry="lesson"))

    # Assert
    [(_, record)] = records.appended
    assert "reason" not in record.fields


def test_should_write_a_lab_agents_diary_in_its_lab_folder_when_it_is_a_lab_agent():
    # Arrange
    records = FakeRecords()
    target = _target(records)
    caller = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

    # Act
    target.execute(
        AddDiaryEntryRequest.from_params(
            {"request_id": "lab-1-dev:diary:0001", "entry": "journal", "text": "a step"}, caller
        )
    )

    # Assert
    [(path, _)] = records.appended
    assert path == "labs/lab-1/agents/lab-1-dev/diary/entries.jsonl"


def test_should_refuse_cf207_when_the_caller_is_not_a_factory_session():
    # Arrange
    user = Caller()

    # Act
    act = lambda: AddDiaryEntryRequest.from_params(
        {"request_id": "po:diary:0001", "entry": "journal", "text": "a step"}, user
    )

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.SESSION_NOT_FACTORY
