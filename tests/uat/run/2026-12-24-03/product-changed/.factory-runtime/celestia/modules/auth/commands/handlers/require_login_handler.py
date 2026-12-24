from typing import ClassVar

from celestia.modules.auth.commands.require_login_command import RequireLoginCommand
from celestia.modules.auth.usecases.login_coordinator import LoginCoordinator


class RequireLoginHandler:
    """The `start` gate: the auth module's one check, held by the module that owns the login.

    `start` answers the User, so its refusal names the sign-in URL (AD-25).
    """

    command_type: ClassVar[type[RequireLoginCommand]] = RequireLoginCommand

    def __init__(self, login: LoginCoordinator) -> None:
        self._login = login

    def execute(self, command: RequireLoginCommand) -> None:
        self._login.require_login(reveal_url=True)
