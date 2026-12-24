from typing import ClassVar

from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.help.models.requests.open_escalation_request import OpenEscalationRequest
from celestia.modules.help.usecases.open_escalation_usecase import OpenEscalationUseCase


class OpenEscalationHandler:
    """The runner's own Escalation: the same issue, record and retry rules as the CLI call."""

    command_type: ClassVar[type[OpenEscalationCommand]] = OpenEscalationCommand

    def __init__(self, open_escalation: OpenEscalationUseCase) -> None:
        self._open_escalation = open_escalation

    def execute(self, command: OpenEscalationCommand) -> None:
        self._open_escalation.execute(
            OpenEscalationRequest(
                agent_id=command.agent_id,
                role=command.role,
                request_id=command.request_id,
                escalation_kind=command.escalation_kind,
                question=command.question,
                context=command.context,
                options=command.options,
                recommendation=command.recommendation,
                default=command.default,
                default_safe=command.default_safe,
                deadline_hours=command.deadline_hours,
                story_id=command.story_id,
                pr=command.pr,
                sha=command.sha,
                help_id=command.help_id,
                issue=command.issue,
                work=command.work,
                steps=command.steps,
                current_step=command.current_step,
                option_effects=command.option_effects,
                recommended_option=command.recommended_option,
                details=command.details,
            )
        )
