"""AD-23: the fact that a setup Story's validation ended and passed.

Nothing records the end of a validation. The App Validator writes one `holdout.result` per Scenario or
criterion, so "every result at the head passes" is true after the first pass and may turn false with the
next one. A validation has ended when the run holds a `validated_sha`, every result at that SHA passes,
and the Validator's registry entry is `idle`: its turn ended, so it wrote its last result. The run's
current state is not part of the test: the Delivery Manager may have parked or sent the Story on before
the next loop tick, and the fact the announce needs stays true after that move (R1-15-1). The announce
loop reads this rule; the rule reads records and domain types only (D18).

Accepted limit: no record names how many results a validation owes, so a Validator that wrote some of its
results and then went idle reads as passed. Closing that needs an expected count or a validation-end
record, not a local patch.
"""

from collections.abc import Sequence

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.review_packet import PASS, holdout_results


def validation_passed(run: Run, holdouts: Sequence[Record], validator: Session | None) -> bool:
    """True when every result at the run's validated SHA passes and its App Validator is idle.

    `run.validated_sha` is only the SHA a `validating` move itself recorded, so a stale claim SHA can
    never stand in for a validation, and a later move that names no SHA keeps it. The results are keyed
    as the review gate keys them, so a Scenario and a criterion that share an id stay apart instead of
    masking each other.
    """
    sha = run.validated_sha
    if sha is None:
        return False
    results = holdout_results(holdouts, sha)
    if not results:
        return False
    if any(outcome.result != PASS for outcome in results.values()):
        return False
    return validator is not None and validator.status is SessionStatus.IDLE
