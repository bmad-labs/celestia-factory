from typing import ClassVar

from celestia.modules.control.commands.pause_factory_command import PauseFactoryCommand
from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.pause_factory_request import PauseFactoryRequest
from celestia.modules.control.usecases.pause_factory_usecase import PauseFactoryUseCase, PauseTerms


class PauseFactoryHandler:
    """`PauseFactoryCommand`: the same pause path as `control.pause`, with the sender's words."""

    command_type: ClassVar[type[PauseFactoryCommand]] = PauseFactoryCommand

    def __init__(self, pause_factory: PauseFactoryUseCase) -> None:
        self._pause_factory = pause_factory

    def execute(self, command: PauseFactoryCommand) -> FactoryStatusPresenter:
        terms = PauseTerms(command.scope, command.reason, command.notice, command.replace_existing)
        return self._pause_factory.execute(PauseFactoryRequest(), terms)
