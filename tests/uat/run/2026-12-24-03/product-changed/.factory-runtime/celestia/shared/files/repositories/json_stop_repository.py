import json
import logging
from pathlib import Path

from celestia.shared.domain.entities.shutdown import Shutdown
from celestia.shared.files.repositories.factory_files import replace_file

logger = logging.getLogger(__name__)


class JsonStopRepository:
    """`registry/stop.json`, runner-only and never committed: the stop the ticks advance (AD-1)."""

    def __init__(self, stop_file: Path) -> None:
        self._stop_file = stop_file

    def read(self) -> Shutdown | None:
        try:
            document = json.loads(self._stop_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as error:
            logger.warning("skipped %s, it does not read: %r", self._stop_file, error)
            return None
        return Shutdown.from_document(document)

    def save(self, shutdown: Shutdown) -> None:
        content = json.dumps(shutdown.to_document(), indent=2) + "\n"
        replace_file(self._stop_file, content.encode("utf-8"))

    def clear(self) -> None:
        self._stop_file.unlink(missing_ok=True)
