import json
import logging
from pathlib import Path

from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.files.repositories.factory_files import replace_file

STATE_SUFFIX = ".state.json"

logger = logging.getLogger(__name__)


class JsonCompactionStateRepository:
    """`meter/<session_id>.state.json`, replaced whole: the hooks only read it, never call the socket."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def read(self, session_id: str) -> CompactionState | None:
        path = self._folder / f"{session_id}{STATE_SUFFIX}"
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as error:
            logger.warning("compaction state %s did not read, its step starts again: %r", path, error)
            return None
        state = CompactionState.from_document(document)
        if state is None or state.session_id != session_id:
            logger.warning("compaction state %s is not this session's state and is skipped", path)
            return None
        return state

    def save(self, state: CompactionState) -> None:
        content = (json.dumps(state.to_document(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        replace_file(self._folder / f"{state.session_id}{STATE_SUFFIX}", content)
