from collections.abc import Callable

from celestia.modules.clocks.models.requests.advance_help_clocks_request import (
    AdvanceHelpClocksRequest,
)
from celestia.modules.clocks.models.requests.apply_escalation_deadlines_request import (
    ApplyEscalationDeadlinesRequest,
)
from celestia.modules.clocks.models.requests.rewake_inboxes_request import RewakeInboxesRequest
from celestia.modules.clocks.usecases.advance_help_clocks_usecase import AdvanceHelpClocksUseCase
from celestia.modules.clocks.usecases.apply_escalation_deadlines_usecase import (
    ApplyEscalationDeadlinesUseCase,
)
from celestia.modules.clocks.usecases.rewake_inboxes_usecase import RewakeInboxesUseCase


def timer_entries(
    rewake_inboxes: RewakeInboxesUseCase,
    advance_help: AdvanceHelpClocksUseCase,
    apply_deadlines: ApplyEscalationDeadlinesUseCase,
) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`."""
    return {
        "tick": {"clocks.rewake-inboxes": lambda: rewake_inboxes.execute(RewakeInboxesRequest())},
        "loop": {
            "clocks.advance-help": lambda: advance_help.execute(AdvanceHelpClocksRequest()),
            "clocks.apply-escalation-deadlines": lambda: apply_deadlines.execute(
                ApplyEscalationDeadlinesRequest()
            ),
        },
    }
