from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.reading.models.requests.show_record_request import ShowRecordRequest
from celestia.modules.reading.reading_controller import ReadingController
from celestia.modules.reading.usecases.fakes import FakeRecords, FakeTranscripts
from celestia.modules.reading.usecases.read_session_log_usecase import ReadSessionLogUseCase
from celestia.modules.reading.usecases.restore_read import RestoreRead
from celestia.modules.reading.usecases.search_records_usecase import SearchRecordsUseCase
from celestia.modules.reading.usecases.show_record_usecase import ShowRecordUseCase
from celestia.modules.reading.usecases.tail_records_usecase import TailRecordsUseCase
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.files.repositories.json_compaction_state_repository import (
    JsonCompactionStateRepository,
)
from celestia.utils.error_codes import ErrorCode, Status
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DIARY = "labs/lab-1/agents/lab-1-dev/diary/entries.jsonl"
CALLER = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def _entry(sequence: int) -> Record:
    return Record.create(
        "lab-1-dev",
        "diary.journal",
        f"lab-1-dev:diary:{sequence:04d}",
        {"text": f"step {sequence}"},
        NOW,
    )


def _controller(root: Path) -> ReadingController:
    records = FakeRecords({DIARY: [_entry(1), _entry(2)]})
    return ReadingController(
        TailRecordsUseCase(records, RestoreRead(JsonCompactionStateRepository(root / "meter"))),
        SearchRecordsUseCase(records),
        ShowRecordUseCase(records, root, RestoreRead(JsonCompactionStateRepository(root / "meter"))),
        ReadSessionLogUseCase(records, FakeTranscripts(), FactoryHome(root)),
    )


def test_should_answer_the_records_when_the_diary_is_tailed(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    response = target.records_tail(CALLER, {"record": "diary", "n": 1})

    # Assert
    assert response.status is Status.OK
    assert [record["text"] for record in response.data["records"]] == ["step 2"]


def test_should_answer_the_matches_when_the_diary_is_searched(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    response = target.records_search(CALLER, {"record": "diary", "query": "step"})

    # Assert
    assert (response.message, len(response.data["records"])) == ("Done", 2)


def test_should_answer_the_snapshot_when_one_is_shown(tmp_path):
    # Arrange
    (tmp_path / "contacts.json").write_text("{}")
    target = _controller(tmp_path)

    # Act
    response = target.records_show(CALLER, {"path": "contacts.json"})

    # Assert
    assert response.data == {"path": "contacts.json", "text": "{}"}


def test_should_refuse_cf101_when_a_show_has_neither_a_record_nor_a_path():
    # Arrange
    params = {}

    # Act
    act = lambda: ShowRecordRequest.from_params(params)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.INPUT_INVALID
