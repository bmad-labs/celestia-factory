from typing import ClassVar

from celestia.modules.delivery.commands.grade_readiness_command import GradeReadinessCommand
from celestia.modules.delivery.models.presenters.grade_presenter import GradePresenter
from celestia.modules.delivery.models.requests.grade_readiness_request import GradeReadinessRequest
from celestia.modules.delivery.usecases.grade_readiness_usecase import GradeReadinessUseCase


class GradeReadinessHandler:
    """`GradeReadinessCommand`: the same grade path `control` and `delivery` reach through the bus."""

    command_type: ClassVar[type[GradeReadinessCommand]] = GradeReadinessCommand

    def __init__(self, grade_readiness: GradeReadinessUseCase) -> None:
        self._grade_readiness = grade_readiness

    def execute(self, command: GradeReadinessCommand) -> GradePresenter:
        request = GradeReadinessRequest(
            command.trigger, command.blueprint, command.previous, command.merge_pr
        )
        return self._grade_readiness.execute(request)
