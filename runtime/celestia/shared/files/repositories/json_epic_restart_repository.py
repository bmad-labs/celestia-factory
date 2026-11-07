import json
from pathlib import Path

from celestia.shared.domain.entities.epic_restart_ask import EpicRestartAsk
from celestia.shared.files.repositories.factory_files import replace_file


class JsonEpicRestartRepository:
    """`registry/epic-restart.json`, runner-only and never committed: the asks a `loop` entry retries."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> tuple[EpicRestartAsk, ...]:
        """The asks; a file that exists and does not parse raises, so its content is never overwritten."""
        try:
            text = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return ()
        document = json.loads(text)
        if not isinstance(document, list):
            raise TypeError(f"{self._path} is not a list of asks")
        return tuple(ask for entry in document if (ask := EpicRestartAsk.from_document(entry)) is not None)

    def save(self, asks: tuple[EpicRestartAsk, ...]) -> None:
        if not asks:
            self._path.unlink(missing_ok=True)
            return
        content = json.dumps([ask.to_document() for ask in asks], indent=2) + "\n"
        replace_file(self._path, content.encode("utf-8"))
