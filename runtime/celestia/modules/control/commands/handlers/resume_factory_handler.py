from typing import ClassVar

from celestia.modules.control.commands.resume_factory_command import ResumeFactoryCommand
from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.resume_factory_request import ResumeFactoryRequest
from celestia.modules.control.usecases.resume_factory_usecase import ResumeFactoryUseCase


class ResumeFactoryHandler:
    """`ResumeFactoryCommand`: the same resume path as `control.resume` (AD-1)."""

    command_type: ClassVar[type[ResumeFactoryCommand]] = ResumeFactoryCommand

    def __init__(self, resume_factory: ResumeFactoryUseCase) -> None:
        self._resume_factory = resume_factory

    def execute(self, command: ResumeFactoryCommand) -> FactoryStatusPresenter:
        return self._resume_factory.execute(ResumeFactoryRequest(), command.reason)
