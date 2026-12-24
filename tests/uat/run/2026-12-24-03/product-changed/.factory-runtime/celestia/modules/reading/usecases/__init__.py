from celestia.modules.reading.usecases.read_session_log_usecase import ReadSessionLogUseCase
from celestia.modules.reading.usecases.search_records_usecase import SearchRecordsUseCase
from celestia.modules.reading.usecases.show_record_usecase import ShowRecordUseCase
from celestia.modules.reading.usecases.tail_records_usecase import TailRecordsUseCase

USE_CASES = [
    TailRecordsUseCase,
    SearchRecordsUseCase,
    ShowRecordUseCase,
    ReadSessionLogUseCase,
]
