from dataclasses import dataclass


@dataclass(frozen=True)
class WorkUnit:
    """One `factory-plan.yaml` work unit: a project-flow Epic or a quick-flow spec folder (AD-6)."""

    id: str
    flow: str
    path: str
    reason: str
    approved_by: str | None = None
