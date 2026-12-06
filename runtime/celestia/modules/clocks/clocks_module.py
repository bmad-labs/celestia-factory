from collections.abc import Callable

from celestia.modules.clocks.models.requests.advance_help_clocks_request import (
    AdvanceHelpClocksRequest,
)
from celestia.modules.clocks.models.requests.apply_escalation_deadlines_request import (
    ApplyEscalationDeadlinesRequest,
)
from celestia.modules.clocks.models.requests.archive_stale_health_request import (
    ArchiveStaleHealthRequest,
)
from celestia.modules.clocks.models.requests.rewake_inboxes_request import RewakeInboxesRequest
from celestia.modules.clocks.models.requests.run_health_digest_request import RunHealthDigestRequest
from celestia.modules.clocks.models.requests.sweep_obligations_request import SweepObligationsRequest
from celestia.modules.clocks.usecases.advance_help_clocks_usecase import AdvanceHelpClocksUseCase
from celestia.modules.clocks.usecases.apply_escalation_deadlines_usecase import (
    ApplyEscalationDeadlinesUseCase,
)
from celestia.modules.clocks.usecases.archive_stale_health_usecase import (
    ArchiveStaleHealthUseCase,
)
from celestia.modules.clocks.usecases.rewake_inboxes_usecase import RewakeInboxesUseCase
from celestia.modules.clocks.usecases.run_health_digest_usecase import RunHealthDigestUseCase
from celestia.modules.clocks.usecases.sweep_obligations_usecase import SweepObligationsUseCase


def timer_entries(
    rewake_inboxes: RewakeInboxesUseCase,
    advance_help: AdvanceHelpClocksUseCase,
    apply_deadlines: ApplyEscalationDeadlinesUseCase,
    sweep_obligations: SweepObligationsUseCase,
    run_health_digest: RunHealthDigestUseCase,
    archive_stale_health: ArchiveStaleHealthUseCase,
) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`."""
    return {
        "tick": {"clocks.rewake-inboxes": lambda: rewake_inboxes.execute(RewakeInboxesRequest())},
        "loop": {
            "clocks.advance-help": lambda: advance_help.execute(AdvanceHelpClocksRequest()),
            "clocks.apply-escalation-deadlines": lambda: apply_deadlines.execute(
                ApplyEscalationDeadlinesRequest()
            ),
            "clocks.sweep-obligations": lambda: sweep_obligations.execute(SweepObligationsRequest()),
            "clocks.health-digest": lambda: run_health_digest.execute(RunHealthDigestRequest()),
            "clocks.archive-stale-health": lambda: archive_stale_health.execute(ArchiveStaleHealthRequest()),
        },
    }
