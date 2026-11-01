from celestia.modules.memory.memory_controller import MemoryController
from celestia.modules.memory.memory_module import rpc_methods
from celestia.modules.memory.usecases.add_diary_entry_usecase import AddDiaryEntryUseCase
from celestia.modules.memory.usecases.add_memory_usecase import AddMemoryUseCase
from celestia.modules.memory.usecases.fakes import FakeRecords
from celestia.modules.memory.usecases.list_memory_usecase import ListMemoryUseCase
from celestia.modules.memory.usecases.retire_memory_usecase import RetireMemoryUseCase
from celestia.modules.memory.usecases.write_handover_usecase import WriteHandoverUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.agent_commands import METHODS
from celestia.shared.domain.types.caller import Caller


def _controller(tmp_path) -> MemoryController:
    records = FakeRecords()
    return MemoryController(
        AddDiaryEntryUseCase(records),
        AddMemoryUseCase(records),
        ListMemoryUseCase(records),
        RetireMemoryUseCase(records, tmp_path),
        WriteHandoverUseCase(records),
    )


def test_should_hold_the_five_memory_methods_when_the_module_is_read(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    methods = rpc_methods(target)

    # Assert
    assert list(methods) == [
        "agent.diary.add",
        "agent.memory.add",
        "agent.memory.list",
        "agent.memory.retire",
        "agent.handover.write",
    ]


def test_should_answer_an_empty_memory_when_the_list_runs(tmp_path):
    # Arrange
    controller = _controller(tmp_path)
    [_, _, list_memory, _, _] = rpc_methods(controller).values()
    caller = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

    # Act
    response = list_memory(caller, {})

    # Assert
    assert response.data == {"entries": []}


def test_should_refuse_cf101_naming_reason_when_a_decision_carries_no_reason():
    # Arrange
    params = {"request_id": "po:diary:0043", "entry": "decision", "text": "Skip the audit table."}

    # Act
    violation = JsonschemaValidator().first_violation(params, METHODS["agent.diary.add"].schema)

    # Assert
    assert "reason" in violation.reason
