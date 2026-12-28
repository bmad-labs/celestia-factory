from celestia.modules.reading.reading_controller import ReadingController
from celestia.modules.reading.reading_module import rpc_methods
from celestia.modules.reading.usecases.fakes import FakeRecords, FakeTranscripts
from celestia.modules.reading.usecases.read_session_log_usecase import ReadSessionLogUseCase
from celestia.modules.reading.usecases.restore_read import RestoreRead
from celestia.modules.reading.usecases.search_records_usecase import SearchRecordsUseCase
from celestia.modules.reading.usecases.show_record_usecase import ShowRecordUseCase
from celestia.modules.reading.usecases.tail_records_usecase import TailRecordsUseCase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.files.repositories.json_compaction_state_repository import (
    JsonCompactionStateRepository,
)


def test_should_hold_the_four_read_methods_when_the_module_is_read(tmp_path):
    # Arrange
    records = FakeRecords()
    target = ReadingController(
        TailRecordsUseCase(records, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))),
        SearchRecordsUseCase(records),
        ShowRecordUseCase(records, tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))),
        ReadSessionLogUseCase(records, FakeTranscripts(), FactoryHome(tmp_path)),
    )

    # Act
    methods = rpc_methods(target)

    # Assert
    assert list(methods) == [
        "agent.records.tail",
        "agent.records.search",
        "agent.records.show",
        "agent.session-log",
    ]


def test_should_answer_an_empty_tail_when_the_method_runs(tmp_path):
    # Arrange
    records = FakeRecords()
    controller = ReadingController(
        TailRecordsUseCase(records, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))),
        SearchRecordsUseCase(records),
        ShowRecordUseCase(records, tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))),
        ReadSessionLogUseCase(records, FakeTranscripts(), FactoryHome(tmp_path)),
    )
    [tail, *_] = rpc_methods(controller).values()
    caller = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

    # Act
    response = tail(caller, {"record": "help", "n": 1})

    # Assert
    assert response.data == {"records": []}
