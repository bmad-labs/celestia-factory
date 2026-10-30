from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.start_factory_request import StartFactoryRequest
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository


class StartFactoryUseCase:
    """`control.start`. The start checks and the Agent launch come with Stories 1.7 and 1.8.

    It changes no state yet, so it returns the status presenter.
    """

    def __init__(self, health: HealthProblemRepository) -> None:
        self._health = health

    def execute(self, request: StartFactoryRequest) -> FactoryStatusPresenter:
        return FactoryStatusPresenter.running(
            f"Started on {request.blueprint_path}. No Agent runs yet.", self._health.problems()
        )
