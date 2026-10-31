from collections.abc import Callable

from celestia.modules.clocks.models.requests.rewake_inboxes_request import RewakeInboxesRequest
from celestia.modules.clocks.usecases.rewake_inboxes_usecase import RewakeInboxesUseCase


def timer_entries(
    rewake_inboxes: RewakeInboxesUseCase,
) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`."""
    return {"tick": {"clocks.rewake-inboxes": lambda: rewake_inboxes.execute(RewakeInboxesRequest())}}
