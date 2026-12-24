from celestia.modules.guarding.models.requests.doorbell_request import DoorbellRequest
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.apis.doorbell_api import DoorbellApi
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.doorbell import is_line


class RingDoorbellUseCase:
    """`FileChanged`: exit 2 with the bell's last line, and nothing at all for any other text (AD-12)."""

    def __init__(self, registry: RegistryRepository, doorbell: DoorbellApi) -> None:
        self._registry = registry
        self._doorbell = doorbell

    def execute(self, request: DoorbellRequest) -> HookDecisionResponse:
        entry = next(
            (session for session in self._registry.sessions() if session.session_id == request.session_id),
            None,
        )
        last = self._doorbell.last_line(entry.agent_id) if entry is not None else None
        if last is None or not is_line(last):
            return HookDecisionResponse.allow()
        return HookDecisionResponse.bell(last)
