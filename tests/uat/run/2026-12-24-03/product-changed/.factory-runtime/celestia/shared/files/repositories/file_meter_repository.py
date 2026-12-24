import json
import logging
from pathlib import Path

from celestia.shared.domain.entities.meter import MeterReading
from celestia.shared.files.repositories.factory_files import replace_file

READING_SUFFIX = ".json"
# The runner's own compaction state for a session: a `.json` file beside the readings, never one.
STATE_SUFFIX = ".state.json"

logger = logging.getLogger(__name__)


class FileMeterRepository:
    """`meter/<session_id>.json`, written atomically and read one file at a time (AD-13)."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def readings(self) -> list[MeterReading]:
        try:
            paths = sorted(self._folder.glob(f"*{READING_SUFFIX}"))
        except OSError as error:
            logger.warning("the meter folder %s did not read: %r", self._folder, error)
            return []
        return [
            reading
            for path in paths
            if not path.name.endswith(STATE_SUFFIX)
            if (reading := _reading(path)) is not None
        ]

    def save(self, reading: MeterReading) -> None:
        """One small file replaced whole: the status line must never leave a half-written reading."""
        content = (json.dumps(reading.to_document(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        replace_file(self._folder / f"{reading.session_id}{READING_SUFFIX}", content, 0o600)


def _reading(path: Path) -> MeterReading | None:
    """The reading in one file; a file the status line is still writing, or a foreign one, is skipped."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        logger.warning("meter file %s did not read and is skipped: %r", path, error)
        return None
    reading = MeterReading.from_document(document)
    if reading is None:
        logger.warning("meter file %s is not a reading and is skipped", path)
        return None
    if reading.session_id != path.stem:
        # The file name is the key every other reader uses, so a mismatched document counts for neither.
        logger.warning("meter file %s names session %s and is skipped", path, reading.session_id)
        return None
    return reading
