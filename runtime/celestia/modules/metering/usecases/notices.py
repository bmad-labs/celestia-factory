from datetime import datetime

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.inbox import inbox_log

NOTICE = "notice"
RUNNER = "runner"
BUDGET = "budget.json"


def send_finish_step_notice(
    records: RecordRepository,
    bus: CommandBus,
    agent_id: str,
    request_id: str,
    summary: str,
    now: datetime,
) -> bool:
    """Append one `notice` that points at `budget.json` and ring the Agent; True when it is new.

    The same request id comes back on every tick of the day, so one notice per Agent per day is
    enough and only the first one rings the Agent.
    """
    fields = {"to": agent_id, "item": NOTICE, "ref": BUDGET, "summary": summary}
    record = Record.create(RUNNER, "inbox.item", request_id, fields, now)
    written = records.append(inbox_log(agent_id), record)
    if written.id != record.id:
        return False
    bus.execute(WakeAgentCommand(agent_id, NOTICE))
    return True
