import json
import logging
from pathlib import Path

from celestia.shared.files.repositories.factory_files import replace_file

logger = logging.getLogger(__name__)


class JsonWikiLintDayRepository:
    """`registry/wiki-lint.json`, runner-only and never committed: the local day of the last Wiki lint."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def day(self) -> str | None:
        """The day of the last lint; None when the file was never written or does not read."""
        try:
            document = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as error:
            logger.warning("%s did not read, the Wikis are linted again: %r", self._path, error)
            return None
        day = document.get("day") if isinstance(document, dict) else None
        return day if isinstance(day, str) else None

    def save(self, day: str) -> None:
        content = json.dumps({"day": day}, indent=2) + "\n"
        replace_file(self._path, content.encode("utf-8"))
