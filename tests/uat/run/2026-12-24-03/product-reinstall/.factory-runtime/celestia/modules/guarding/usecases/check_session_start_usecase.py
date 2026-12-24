import logging

from celestia.modules.guarding.models.requests.check_session_start_request import (
    CheckSessionStartRequest,
)
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.session_marker import marker_allows
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SESSION_START = "hook.session-start"

logger = logging.getLogger(__name__)


class CheckSessionStartUseCase:
    """`SessionStart`: a session whose launch marker does not match the registry ends (CF207, AD-2).

    An allowed session reports its messaging socket to the runner, so a wake can reach its inbox, and
    registers its bell as the watched path (AD-12). A runner that is down keeps the report unspooled:
    a stale socket path is worth nothing, so the hook answers locally.
    """

    def __init__(self, registry: RegistryRepository, runner: RunnerApi, home: FactoryHome) -> None:
        self._registry = registry
        self._runner = runner
        self._home = home

    def execute(self, request: CheckSessionStartRequest) -> HookDecisionResponse:
        entry = self._entry(request.session_id)
        if not marker_allows(request.env_marker, entry):
            return HookDecisionResponse.stopped(ErrorCode.SESSION_NOT_FACTORY)
        if not self._report(request):
            return HookDecisionResponse.stopped(ErrorCode.SESSION_NOT_FACTORY)
        agent_id = entry.agent_id if entry is not None else request.agent_id
        if agent_id is None:
            return HookDecisionResponse.allow()
        return HookDecisionResponse.watching("SessionStart", str(self._home.doorbell(agent_id)))

    def _report(self, request: CheckSessionStartRequest) -> bool:
        """Report the start to the runner; True unless the runner refuses the session (CF207).

        A runner that is down, or that fails the call (a lock timeout, `CF999`), keeps the local answer:
        the session is healthy, and a lost report is not a reason to end it.
        """
        params = {
            "session_id": request.session_id,
            "pid": request.pid,
            "source": request.source,
            "marker": request.env_marker or "",
            "cwd": request.cwd,
        }
        if request.messaging_socket is not None:
            params["messaging_socket"] = request.messaging_socket
        if request.messaging_token is not None:
            params["messaging_token"] = request.messaging_token
        try:
            answer = self._runner.call(SESSION_START, params)
        except FactoryError as error:
            logger.warning("the session start report was not delivered: %s", error.message)
            return True
        if answer.get("status") != "ok" and answer.get("code") == ErrorCode.SESSION_NOT_FACTORY.code:
            return False
        if answer.get("status") != "ok":
            logger.warning("the session start report failed: %s", answer.get("message"))
        return True

    def _entry(self, session_id: str) -> Session | None:
        return next(
            (session for session in self._registry.sessions() if session.session_id == session_id), None
        )
