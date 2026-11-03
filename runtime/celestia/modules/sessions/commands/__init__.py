from celestia.modules.sessions.commands.handlers.launch_session_handler import LaunchSessionHandler
from celestia.modules.sessions.commands.handlers.stop_session_handler import StopSessionHandler
from celestia.modules.sessions.commands.handlers.wake_agent_handler import WakeAgentHandler

COMMAND_HANDLERS = [LaunchSessionHandler, StopSessionHandler, WakeAgentHandler]
