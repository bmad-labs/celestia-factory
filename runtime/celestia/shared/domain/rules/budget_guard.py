"""AD-13: when the budget or a plan window stops new claims, and when the steps stop.

The rule answers the refusing code as a string, because `shared/domain/` owns no error-code type
(`utils/` sits outside it); the caller that refuses a claim maps it to its `ErrorCode`.
"""

from celestia.shared.domain.constants.limits import CLAIM_STOP_SHARE, STEP_STOP_SHARE
from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.enums.budget_guard import BudgetGuard

# The refusing codes of a claim (AD-13, AD-20; 03-ingress-api `agent.run.set` errors).
PAUSED = "CF410"
BUDGET_LIMIT = "CF408"
PLAN_LIMIT = "CF409"


def claim_refusal(budget: Budget, paused: bool) -> str | None:
    """The code a claim is refused with, in the order the design fixes, or None when it may start.

    A paused Factory refuses first (`CF410`), then the daily budget (`CF408`), then the plan window
    (`CF409`). The Story, plan and overlap checks of `can_claim` stayed in Story 4.2.
    """
    if paused:
        return PAUSED
    if budget.spend_share() >= CLAIM_STOP_SHARE:
        return BUDGET_LIMIT
    if _window_share(budget.five_hour) >= CLAIM_STOP_SHARE:
        return PLAN_LIMIT
    if _window_share(budget.seven_day) >= CLAIM_STOP_SHARE:
        return PLAN_LIMIT
    return None


def spend_guard(budget: Budget) -> BudgetGuard:
    """The guard the spend and the plan windows put on: `steps-stopped`, `claims-stopped` or normal.

    `rate-limited` is not decided here: only the `StopFailure` report knows a session was cut off.
    """
    if budget.spend_share() >= STEP_STOP_SHARE:
        return BudgetGuard.STEPS_STOPPED
    if claim_refusal(budget, paused=False) is not None:
        return BudgetGuard.CLAIMS_STOPPED
    return BudgetGuard.NORMAL


def _window_share(window: object) -> float:
    """A window's used share, 0 when the status line has not reported one."""
    used_pct = getattr(window, "used_pct", None)
    return used_pct / 100 if isinstance(used_pct, int | float) else 0.0
