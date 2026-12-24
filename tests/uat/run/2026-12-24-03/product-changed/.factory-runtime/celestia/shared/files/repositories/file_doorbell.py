from pathlib import Path

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

BELL_SUFFIX = ".bell"


class FileDoorbell:
    """`registry/doorbell/`: one append-only bell file per Agent, read by its `FileChanged` hook.

    The runner appends the doorbell line; the hook reads the last one on a change of the file (AD-12).
    """

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def ring(self, agent_id: str, line: str) -> None:
        path = self._path(agent_id)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as bell:
                bell.write(line + "\n")
        except OSError as error:
            raise FactoryError(ErrorCode.UNKNOWN, f"the bell {path} was not rung: {error}") from None

    def last_line(self, agent_id: str) -> str | None:
        """The last non-empty line of the bell; None when it cannot be read or holds nothing."""
        try:
            lines = self._path(agent_id).read_text(encoding="utf-8").splitlines()
        except OSError, UnicodeDecodeError:
            # A hook never blocks on a bell it cannot read (05-claude-code-integration/hooks.md).
            return None
        return next((line for line in reversed(lines) if line.strip()), None)

    def _path(self, agent_id: str) -> Path:
        if not agent_id or "/" in agent_id or agent_id.startswith("."):
            raise FactoryError(ErrorCode.INPUT_INVALID, f"{agent_id!r} is not an Agent id")
        return self._folder / f"{agent_id}{BELL_SUFFIX}"
