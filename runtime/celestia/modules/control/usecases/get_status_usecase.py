from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.get_status_request import GetStatusRequest
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository


class GetStatusUseCase:
    """`control.status`: the runner is up. Agents, budget and Escalations come with later Stories.

    The state it answers is what `celestia stop` polls: `stopped` only once every session of the stop
    has ended, so the CLI boots the launchd job out after the shutdown, not during it.
    """

    def __init__(self, health: HealthProblemRepository, stop: StopRepository) -> None:
        self._health = health
        self._stop = stop

    def execute(self, request: GetStatusRequest) -> FactoryStatusPresenter:
        shutdown = self._stop.read()
        if shutdown is not None and shutdown.stopping:
            return FactoryStatusPresenter.of(
                "running", "Stopping. Each Agent saves its work first.", self._health.problems()
            )
        if shutdown is not None:
            return FactoryStatusPresenter.of("stopped", "Stopped. No Agent runs.", self._health.problems())
        return FactoryStatusPresenter.of("running", "Running. No Agent runs yet.", self._health.problems())
