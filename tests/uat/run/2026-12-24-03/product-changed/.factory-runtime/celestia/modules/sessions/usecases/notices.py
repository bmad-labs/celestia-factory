"""The one notice and one wake every session end sends, when that end leaves time for both (AD-1, D10)."""

import logging
from dataclasses import replace
from types import MappingProxyType

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.inbox import inbox_log, summary
from celestia.utils.factory_error import FactoryError

NOTICE_ITEM = "notice"

logger = logging.getLogger(__name__)


def send_notice(
    records: RecordRepository,
    bus: CommandBus,
    entry: Session,
    item: Record,
    cause: str,
) -> None:
    """Write one Agent's item into its inbox, then ring it; a lost one never fails the step.

    The step still runs without it: the final-save timeout covers a notice that never arrived. `cause`
    names the end in the warning, so a log line says which notice was lost. The summary is cut to the
    inbox cap here, so no caller has to know the limit and no call is refused `CF101` for a long one.
    """
    try:
        records.append(inbox_log(entry.agent_id), _capped(item))
        bus.execute(WakeAgentCommand(entry.agent_id, NOTICE_ITEM))
    except (FactoryError, OSError) as error:
        logger.warning("%s: the %s notice did not reach the session: %s", entry.agent_id, cause, error)


def _capped(item: Record) -> Record:
    """The item with its `summary` passed through the inbox schema's one-line, 200-character rule."""
    text = item.fields.get("summary")
    if not isinstance(text, str):
        return item
    return replace(item, fields=MappingProxyType({**item.fields, "summary": summary(text)}))
