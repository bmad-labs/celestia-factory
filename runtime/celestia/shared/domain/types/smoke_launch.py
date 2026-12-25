from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path


@dataclass(frozen=True)
class SmokeLaunch:
    """One scratch Claude Code session of a smoke run, with the argv shape a real Agent launch uses (AD-1).

    `settings` is the rendered `--settings` file, and `environment` is laid over the whole process env.
    `factory-exec` keeps only the terminal names of its window, so a smoke run cannot show a missing name.
    """

    binary: str
    session_id: str
    cwd: Path
    settings: Path
    config_folder: Path
    permission_mode: str
    model: str | None
    first_prompt: str
    environment: Mapping[str, str]

    def with_settings(self, settings: Path) -> SmokeLaunch:
        """The same session with another `--settings` file, which is how one turn fails on purpose."""
        return replace(self, settings=settings)

    def argv(self) -> list[str]:
        argv = [
            self.binary,
            "--session-id",
            self.session_id,
            "--settings",
            str(self.settings),
            "--setting-sources",
            "project",
            "--strict-mcp-config",
            "--disallowedTools",
            "AskUserQuestion",
            "--permission-mode",
            self.permission_mode,
        ]
        if self.model is not None:
            argv.extend(["--model", self.model])
        return argv
