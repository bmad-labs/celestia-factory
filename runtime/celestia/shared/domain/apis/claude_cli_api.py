from typing import Protocol

from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.session_launch import SessionLaunch


class ClaudeCliApi(Protocol):
    """The Factory-owned Claude Code install, `~/.celestia/tools/claude/<version>/claude` (AD-22)."""

    def binary(self, pin: str) -> str:
        """The path of the install for version `pin`."""
        ...

    def version(self, pin: str) -> str | None:
        """The version the install for `pin` reports; None when it is missing, fails or does not answer."""
        ...

    def agents(self, pin: str) -> list[AgentStatus]:
        """The sessions of the Factory config that `claude agents --json` lists.

        Raises `FactoryError` `CF999` when the command fails or does not answer in time.
        """
        ...

    def launch_argv(self, pin: str, launch: SessionLaunch) -> list[str]:
        """The `claude` argv of one start or resume (AD-1, AD-17)."""
        ...
