from datetime import datetime

from celestia.modules.control.usecases.control_file import CONTROL
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.inbox import inbox_log

NOTICE = "notice"
RUNNER = "runner"


def send_notice(
    records: RecordRepository,
    bus: CommandBus,
    agent_id: str,
    request_id: str,
    summary: str,
    now: datetime,
    session_id: str | None = None,
) -> None:
    """Append one `notice` item for an Agent and ring it, so it reads the item (AD-12, D10).

    The item points at `control.json`, the switch it reports, and never copies it. A shutdown notice
    names the session it was written for; a pause names none (AD-1, RD-4).
    """
    fields = {"to": agent_id, "item": NOTICE, "ref": CONTROL, "summary": summary}
    if session_id is not None:
        fields["session_id"] = session_id
    record = Record.create(RUNNER, "inbox.item", request_id, fields, now)
    records.append(inbox_log(agent_id), record)
    bus.execute(WakeAgentCommand(agent_id, NOTICE))
