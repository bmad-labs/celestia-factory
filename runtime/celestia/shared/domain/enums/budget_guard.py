from enum import StrEnum


class BudgetGuard(StrEnum):
    """`budget.json` `guard` (06-data-modeling `budget.schema.json`, AD-13)."""

    NORMAL = "normal"
    CLAIMS_STOPPED = "claims-stopped"
    STEPS_STOPPED = "steps-stopped"
    RATE_LIMITED = "rate-limited"
