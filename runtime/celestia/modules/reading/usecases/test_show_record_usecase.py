from datetime import UTC, datetime

import pytest

from celestia.modules.reading.models.requests.show_record_request import ShowRecordRequest
from celestia.modules.reading.usecases.fakes import FakeRecords
from celestia.modules.reading.usecases.show_record_usecase import ShowRecordUseCase
from celestia.shared.domain.entities.record import Record
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
NOTE_ID = "0199a6f0-0001-7000-8000-000000000001"


def _note(agent_id: str = "lab-1-dev") -> Record:
    return Record.create(
        agent_id,
        "handover.written",
        f"{agent_id}:handover:0001",
        {"scope": "story", "text": "Story 1-2: the counter goes in the auth service."},
        NOW,
    )


def test_should_find_the_note_when_only_another_agents_folder_holds_it(tmp_path):
    # Arrange
    note = _note()
    folder = tmp_path / "labs/lab-1/agents/lab-1-dev/handover"
    folder.mkdir(parents=True)
    (folder / "notes.jsonl").touch()
    records = FakeRecords({"labs/lab-1/agents/lab-1-dev/handover/notes.jsonl": [note]})
    target = ShowRecordUseCase(records, tmp_path)
    request = ShowRecordRequest.from_params({"record": "handover", "id": note.id})

    # Act
    presenter = target.execute(request)

    # Assert
    assert presenter.to_data() == {"record": note.to_dict()}


def test_should_answer_the_file_when_a_snapshot_path_is_shown(tmp_path):
    # Arrange
    (tmp_path / "budget.json").write_text('{"day": "2026-11-02", "spent_usd": 31.4}')
    target = ShowRecordUseCase(FakeRecords(), tmp_path)
    request = ShowRecordRequest.from_params({"path": "budget.json"})

    # Act
    presenter = target.execute(request)

    # Assert
    assert presenter.to_data() == {
        "path": "budget.json",
        "text": '{"day": "2026-11-02", "spent_usd": 31.4}',
    }


def test_should_answer_the_page_when_a_wiki_page_is_shown(tmp_path):
    # Arrange
    (tmp_path / "wiki").mkdir()
    (tmp_path / "wiki/decisions.md").write_text("# Decisions\n")
    target = ShowRecordUseCase(FakeRecords(), tmp_path)

    # Act
    presenter = target.execute(ShowRecordRequest.from_params({"path": "wiki/decisions.md"}))

    # Assert
    assert presenter.to_data() == {"path": "wiki/decisions.md", "text": "# Decisions\n"}


def test_should_refuse_cf102_when_the_id_is_in_no_file_of_the_name(tmp_path):
    # Arrange
    (tmp_path / "agents").mkdir()
    target = ShowRecordUseCase(FakeRecords(), tmp_path)
    request = ShowRecordRequest.from_params({"record": "handover", "id": NOTE_ID})

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_refuse_cf102_when_the_snapshot_file_does_not_exist(tmp_path):
    # Arrange
    target = ShowRecordUseCase(FakeRecords(), tmp_path)

    # Act
    act = lambda: target.execute(ShowRecordRequest.from_params({"path": "control.json"}))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_refuse_cf101_when_the_snapshot_path_is_a_log(tmp_path):
    # Arrange
    target = ShowRecordUseCase(FakeRecords(), tmp_path)

    # Act
    act = lambda: target.execute(ShowRecordRequest.from_params({"path": "agents/po/diary/entries.jsonl"}))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.INPUT_INVALID


def test_should_refuse_cf102_when_a_record_name_is_not_in_the_catalog(tmp_path):
    # Arrange
    target = ShowRecordUseCase(FakeRecords(), tmp_path)

    # Act
    act = lambda: target.execute(ShowRecordRequest.from_params({"record": "nope", "id": NOTE_ID}))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_refuse_cf101_when_a_record_comes_without_its_id():
    # Arrange
    params = {"record": "handover"}

    # Act
    act = lambda: ShowRecordRequest.from_params(params)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.INPUT_INVALID


def test_should_refuse_cf101_when_a_path_comes_with_a_record():
    # Arrange
    params = {"record": "diary", "id": NOTE_ID, "path": "control.json"}

    # Act
    act = lambda: ShowRecordRequest.from_params(params)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.INPUT_INVALID
