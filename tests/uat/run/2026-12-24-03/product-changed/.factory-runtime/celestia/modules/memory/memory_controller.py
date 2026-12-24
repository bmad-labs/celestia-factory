from typing import Any

from celestia.modules.memory.models.requests.add_diary_entry_request import AddDiaryEntryRequest
from celestia.modules.memory.models.requests.add_memory_request import AddMemoryRequest
from celestia.modules.memory.models.requests.list_memory_request import ListMemoryRequest
from celestia.modules.memory.models.requests.retire_memory_request import RetireMemoryRequest
from celestia.modules.memory.models.requests.write_handover_request import WriteHandoverRequest
from celestia.modules.memory.usecases.add_diary_entry_usecase import AddDiaryEntryUseCase
from celestia.modules.memory.usecases.add_memory_usecase import AddMemoryUseCase
from celestia.modules.memory.usecases.list_memory_usecase import ListMemoryUseCase
from celestia.modules.memory.usecases.retire_memory_usecase import RetireMemoryUseCase
from celestia.modules.memory.usecases.write_handover_usecase import WriteHandoverUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class MemoryController:
    """JSON-RPC `agent.diary.add`, `agent.memory.add`, `agent.memory.list`, `agent.memory.retire` and
    `agent.handover.write`."""

    def __init__(
        self,
        add_diary_entry: AddDiaryEntryUseCase,
        add_memory: AddMemoryUseCase,
        list_memory: ListMemoryUseCase,
        retire_memory: RetireMemoryUseCase,
        write_handover: WriteHandoverUseCase,
    ) -> None:
        self._add_diary_entry = add_diary_entry
        self._add_memory = add_memory
        self._list_memory = list_memory
        self._retire_memory = retire_memory
        self._write_handover = write_handover

    def diary_add(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._add_diary_entry.execute(AddDiaryEntryRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def memory_add(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._add_memory.execute(AddMemoryRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def memory_list(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._list_memory.execute(ListMemoryRequest.of(caller))
        return Response.ok(presenter.message, presenter.to_data())

    def memory_retire(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._retire_memory.execute(RetireMemoryRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def handover_write(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._write_handover.execute(WriteHandoverRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())
