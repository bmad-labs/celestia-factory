from celestia.modules.memory.usecases.add_diary_entry_usecase import AddDiaryEntryUseCase
from celestia.modules.memory.usecases.add_memory_usecase import AddMemoryUseCase
from celestia.modules.memory.usecases.list_memory_usecase import ListMemoryUseCase
from celestia.modules.memory.usecases.retire_memory_usecase import RetireMemoryUseCase
from celestia.modules.memory.usecases.write_handover_usecase import WriteHandoverUseCase

USE_CASES = [
    AddDiaryEntryUseCase,
    AddMemoryUseCase,
    ListMemoryUseCase,
    RetireMemoryUseCase,
    WriteHandoverUseCase,
]
