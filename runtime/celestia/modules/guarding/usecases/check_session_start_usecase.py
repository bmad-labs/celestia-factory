from celestia.modules.guarding.models.requests.check_session_start_request import (
    CheckSessionStartRequest,
)
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.session_marker import marker_allows
from celestia.utils.error_codes import ErrorCode


class CheckSessionStartUseCase:
    """`SessionStart`: a session whose launch marker does not match the registry ends (CF207, AD-2)."""

    def __init__(self, registry: RegistryRepository) -> None:
        self._registry = registry

    def execute(self, request: CheckSessionStartRequest) -> HookDecisionResponse:
        entry = next(
            (session for session in self._registry.sessions() if session.session_id == request.session_id),
            None,
        )
        if marker_allows(request.env_marker, entry):
            return HookDecisionResponse.allow()
        return HookDecisionResponse.stopped(ErrorCode.SESSION_NOT_FACTORY)
