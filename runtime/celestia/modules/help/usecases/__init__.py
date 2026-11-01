from celestia.modules.help.usecases.close_escalation_usecase import CloseEscalationUseCase
from celestia.modules.help.usecases.move_up_help_usecase import MoveHelpUpUseCase
from celestia.modules.help.usecases.open_escalation_usecase import OpenEscalationUseCase
from celestia.modules.help.usecases.open_help_usecase import OpenHelpUseCase
from celestia.modules.help.usecases.reply_help_usecase import ReplyHelpUseCase

USE_CASES = [
    OpenHelpUseCase,
    ReplyHelpUseCase,
    MoveHelpUpUseCase,
    OpenEscalationUseCase,
    CloseEscalationUseCase,
]
