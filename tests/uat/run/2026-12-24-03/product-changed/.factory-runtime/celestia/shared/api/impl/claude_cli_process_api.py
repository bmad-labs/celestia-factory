import json
import os
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

from celestia.shared.domain.constants.timings import CLAUDE_AGENTS_TIMEOUT, CLAUDE_VERSION_TIMEOUT
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.session_launch import SessionLaunch
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

type Run = Callable[..., subprocess.CompletedProcess[str]]


class ClaudeCliProcessApi:
    """The Factory-owned `claude`, one install folder per version under `tools`; never the User's `claude`.

    `config_folder` is the Factory's `CLAUDE_CONFIG_DIR`, so `claude agents` lists the Agents' sessions.
    """

    def __init__(
        self,
        tools: Path,
        config_folder: Path,
        run: Run = subprocess.run,
        own_environment: Mapping[str, str] = os.environ,
    ) -> None:
        self._tools = tools
        self._config_folder = config_folder
        self._run = run
        self._own_environment = own_environment

    def binary(self, pin: str) -> str:
        return str(self._tools / pin / "claude")

    def version(self, pin: str) -> str | None:
        """The first word of `claude --version`, which prints `2.1.308 (Claude Code)`."""
        try:
            completed = self._run(
                [self.binary(pin), "--version"],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=CLAUDE_VERSION_TIMEOUT.total_seconds(),
                check=False,
            )
        except OSError, subprocess.TimeoutExpired:
            return None
        words = completed.stdout.split()
        return words[0] if completed.returncode == 0 and words else None

    def agents(self, pin: str) -> list[AgentStatus]:
        """`claude agents --json`: a JSON array, one object per session (04-egress-api/claude-cli.md)."""
        try:
            completed = self._run(
                [self.binary(pin), "agents", "--json"],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=CLAUDE_AGENTS_TIMEOUT.total_seconds(),
                check=False,
                env={**self._own_environment, "CLAUDE_CONFIG_DIR": str(self._config_folder)},
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise FactoryError(ErrorCode.UNKNOWN, f"claude agents --json did not answer: {error}") from None
        if completed.returncode != 0:
            raise FactoryError(
                ErrorCode.UNKNOWN,
                f"claude agents --json failed: {completed.stderr.strip() or completed.returncode}",
            )
        try:
            entries = json.loads(completed.stdout)
        except ValueError:
            raise FactoryError(ErrorCode.UNKNOWN, "claude agents --json printed no JSON") from None
        if not isinstance(entries, list):
            raise FactoryError(ErrorCode.UNKNOWN, "claude agents --json printed no list")
        return [_agent_status(entry) for entry in entries if isinstance(entry, dict)]

    def launch_argv(self, pin: str, launch: SessionLaunch) -> list[str]:
        session_flag = "--resume" if launch.resumed else "--session-id"
        profile = launch.profile
        return [
            self.binary(pin),
            session_flag,
            launch.session_id,
            "--name",
            launch.display_name,
            "--settings",
            str(launch.settings),
            "--setting-sources",
            "project",
            "--strict-mcp-config",
            "--disallowedTools",
            "AskUserQuestion",
            "--permission-mode",
            launch.permission_mode,
            "--model",
            profile.model,
            "--effort",
            profile.effort,
            "--autocompact",
            str(profile.autocompact_window),
            launch.first_prompt,
        ]


def _agent_status(entry: dict) -> AgentStatus:
    pid = entry.get("pid")
    return AgentStatus(
        session_id=_text(entry.get("sessionId")),
        name=_text(entry.get("name")),
        pid=pid if isinstance(pid, int) and not isinstance(pid, bool) else None,
        status=_text(entry.get("status")),
    )


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None
