from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.types.health_problem import HealthProblem


@dataclass(frozen=True)
class FactoryStatusPresenter:
    """`data` of every `control.*` answer (03-ingress-api `control.status`)."""

    state: str
    summary: str
    budget_used: float = 0.0
    open_escalations: int = 0

    @classmethod
    def of(cls, state: str, headline: str, problems: list[HealthProblem]) -> FactoryStatusPresenter:
        """A Factory in `state`; the summary ends with the open health problems."""
        if problems:
            health = "Health problems: " + "; ".join(problem.message for problem in problems) + "."
        else:
            health = "No health problem."
        return cls(state, f"{headline} {health}")

    @classmethod
    def running(cls, headline: str, problems: list[HealthProblem]) -> FactoryStatusPresenter:
        """A running Factory with no Agent yet; the summary ends with the open health problems."""
        return cls.of("running", headline, problems)

    def to_data(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "summary": self.summary,
            "agents": [],
            "budget_used": self.budget_used,
            "open_escalations": self.open_escalations,
        }
