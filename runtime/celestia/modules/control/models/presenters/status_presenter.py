from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.enums.agent_state import AgentState
from celestia.shared.domain.enums.budget_guard import BudgetGuard


@dataclass(frozen=True)
class AgentStatusView:
    """One entry of `control.status` `agents`; `state` is its plain word for the summary."""

    agent_id: str
    display_name: str
    status: str
    hold: bool
    state: AgentState

    def to_data(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "display_name": self.display_name,
            "status": self.status,
            "hold": self.hold,
            "state": str(self.state),
        }


@dataclass(frozen=True)
class StatusPresenter:
    """`data` of `control.status`: the plain words and the same facts as fields.

    Beside the five fields the design names, it carries `guard` and `health_problems`, so `--json` answers
    what the summary says without a second call; the command answers keep `FactoryStatusPresenter`.
    """

    state: str
    summary: str
    agents: tuple[AgentStatusView, ...]
    budget_used: float
    open_escalations: int
    guard: BudgetGuard
    health_problems: tuple[str, ...]

    def to_data(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "summary": self.summary,
            "agents": [agent.to_data() for agent in self.agents],
            "budget_used": self.budget_used,
            "open_escalations": self.open_escalations,
            "guard": str(self.guard),
            "health_problems": list(self.health_problems),
        }
