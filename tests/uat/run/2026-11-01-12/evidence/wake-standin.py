"""Ring one stand-in session through the product's real WakeAgentHandler.

Two outside calls are faked because this machine has no live Factory-launched Claude Code session: the config
that holds the Claude Code pin, and `claude agents --json`. Everything else is the runner's own: the registry,
the record store, the doorbell file, the wake policy and the rungs.
"""

import sys
from pathlib import Path

from celestia.modules.sessions.commands.handlers.wake_agent_handler import WakeAgentHandler
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.api.impl.unix_socket_messaging_api import UnixSocketMessagingApi
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.files.repositories.file_doorbell import FileDoorbell
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

home = FactoryHome(Path(sys.argv[1]))
target_agent = sys.argv[2]


class PinnedConfig:
    class Factory:
        claude_code_version = "2.1.308"

    factory = Factory()

    def load(self):
        return self


class IdleStandIn:
    """`claude agents --json` for the one registered stand-in: it is live and idle, and runs no Claude turn."""

    def __init__(self, session):
        self._session = session

    def agents(self, pin):
        return [AgentStatus(self._session.session_id, self._session.display_name, self._session.pid, "idle")]


registry = JsonRegistryRepository(home.sessions_file)
session = next(entry for entry in registry.sessions() if entry.agent_id == target_agent)
journal = FileWriteJournal(home.write_journal)
records = JsonlRecordRepository(home.factory_root, journal, JsonschemaValidator())
handler = WakeAgentHandler(
    PinnedConfig(),
    IdleStandIn(session),
    TmuxCliApi(lambda: ""),
    registry,
    records,
    JsonSnapshotRepository(home.factory_root, journal),
    UnixSocketMessagingApi(),
    FileDoorbell(home.doorbells),
)
presenter = handler.execute(WakeAgentCommand(target_agent, "message"))
print(presenter)
