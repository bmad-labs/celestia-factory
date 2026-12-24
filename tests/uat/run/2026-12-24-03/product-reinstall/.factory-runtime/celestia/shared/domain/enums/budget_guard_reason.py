from enum import StrEnum


class BudgetGuardReason(StrEnum):
    """`budget.json` `guard_reason`: the daily budget or a plan window (AD-13)."""

    BUDGET = "budget"
    PLAN = "plan"
