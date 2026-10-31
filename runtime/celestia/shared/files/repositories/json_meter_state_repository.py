import json
import logging
from pathlib import Path

from celestia.shared.domain.entities.meter import MeterState
from celestia.shared.files.repositories.factory_files import replace_file

logger = logging.getLogger(__name__)


class JsonMeterStateRepository:
    """`registry/meter.json`, replaced whole: runner-only state, outside the committed `.factory/`."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> MeterState | None:
        try:
            document = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as error:
            logger.warning("%s did not read, the day starts again: %r", self._path, error)
            return None
        state = MeterState.from_document(document)
        if state is None:
            logger.warning("%s is not meter state, the day starts again", self._path)
        return state

    def save(self, state: MeterState) -> None:
        content = (json.dumps(state.to_document(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        replace_file(self._path, content)
