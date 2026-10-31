from collections.abc import Callable

from celestia.modules.sessions.models.requests.refresh_sessions_request import RefreshSessionsRequest
from celestia.modules.sessions.usecases.refresh_session_status_usecase import (
    RefreshSessionStatusUseCase,
)


def timer_entries(
    refresh_status: RefreshSessionStatusUseCase,
) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`."""
    return {"tick": {"sessions.refresh-status": lambda: refresh_status.execute(RefreshSessionsRequest())}}
