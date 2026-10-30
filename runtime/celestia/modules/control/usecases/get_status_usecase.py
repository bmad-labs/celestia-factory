from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.get_status_request import GetStatusRequest
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository


class GetStatusUseCase:
    """`control.status`: the runner is up; Agents, budget and Escalations come with later Stories."""

    def __init__(self, health: HealthProblemRepository) -> None:
        self._health = health

    def execute(self, request: GetStatusRequest) -> FactoryStatusPresenter:
        return FactoryStatusPresenter.running("Running. No Agent runs yet.", self._health.problems())
