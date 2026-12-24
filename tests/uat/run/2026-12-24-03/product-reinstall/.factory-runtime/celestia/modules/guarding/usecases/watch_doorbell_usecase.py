from celestia.modules.guarding.models.requests.doorbell_request import DoorbellRequest
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.types.factory_home import FactoryHome


class WatchDoorbellUseCase:
    """`CwdChanged`: register the bell again, because a cwd change replaces the whole watch list (R66)."""

    def __init__(self, registry: RegistryRepository, home: FactoryHome) -> None:
        self._registry = registry
        self._home = home

    def execute(self, request: DoorbellRequest) -> HookDecisionResponse:
        entry = next(
            (session for session in self._registry.sessions() if session.session_id == request.session_id),
            None,
        )
        if entry is None:
            return HookDecisionResponse.allow()
        return HookDecisionResponse.watching("CwdChanged", str(self._home.doorbell(entry.agent_id)))
