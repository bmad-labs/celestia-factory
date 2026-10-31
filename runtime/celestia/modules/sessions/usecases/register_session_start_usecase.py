from dataclasses import replace

from celestia.modules.sessions.models.presenters.session_start_presenter import SessionStartPresenter
from celestia.modules.sessions.models.requests.register_session_start_request import (
    SOURCE_CLEAR,
    RegisterSessionStartRequest,
)
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.session_marker import marker_allows
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class RegisterSessionStartUseCase:
    """`hook.session-start`: check the launch marker and the session the socket bound, save the socket.

    The hook's own pid is the socket peer, so the transport already found the registered `claude`
    ancestor; the report must name that session and carry that session's marker (AD-2, AD-12). A
    `/clear` starts a new session id in the same process, so that one report rebinds the caller's entry.
    """

    def __init__(self, registry: RegistryRepository) -> None:
        self._registry = registry

    def execute(self, request: RegisterSessionStartRequest) -> SessionStartPresenter:
        entry = self._entry(request.session_id)
        if request.caller_session_id == request.session_id:
            if not marker_allows(request.marker, entry):
                raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
            self._save(entry, request.messaging_socket, request.messaging_token)
            return SessionStartPresenter.allow()
        bound = self._entry(request.caller_session_id) if request.caller_session_id else None
        if request.source == SOURCE_CLEAR and bound is not None and marker_allows(request.marker, bound):
            self._registry.save(
                replace(
                    bound,
                    session_id=request.session_id,
                    messaging_socket=request.messaging_socket or bound.messaging_socket,
                    messaging_token=request.messaging_token or bound.messaging_token,
                )
            )
            return SessionStartPresenter.allow()
        raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)

    def _entry(self, session_id: str | None) -> Session | None:
        return next(
            (session for session in self._registry.sessions() if session.session_id == session_id),
            None,
        )

    def _save(self, entry: Session | None, messaging_socket: str | None, messaging_token: str | None) -> None:
        if entry is None or messaging_socket is None:
            return
        if entry.messaging_socket == messaging_socket and entry.messaging_token == messaging_token:
            return
        self._registry.save(
            replace(entry, messaging_socket=messaging_socket, messaging_token=messaging_token)
        )
