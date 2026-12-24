import os
from pathlib import Path

from celestia.shared.files.repositories.factory_files import write_all


class FileWriteJournal:
    """The runner's write journal: one `.factory/`-relative path per line, outside `.factory/`.

    A path is synced to disk before the store writes it, so a crash between the two leaves the
    journal wider than the writes, never narrower. One process owns it, the runner, so it takes no lock.
    """

    def __init__(self, journal_path: Path) -> None:
        self._journal_path = journal_path
        self._paths: set[str] | None = None

    def note(self, path: str) -> None:
        paths = self._loaded()
        if path in paths:
            return
        self._journal_path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(self._journal_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            write_all(descriptor, (path + "\n").encode("utf-8"))
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        paths.add(path)

    def paths(self) -> frozenset[str]:
        return frozenset(self._loaded())

    def clear(self) -> None:
        if self._journal_path.exists():
            descriptor = os.open(self._journal_path, os.O_WRONLY | os.O_TRUNC)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        self._paths = set()

    def _loaded(self) -> set[str]:
        if self._paths is None:
            try:
                text = self._journal_path.read_text(encoding="utf-8")
            except FileNotFoundError:
                text = ""
            self._paths = {line for line in text.splitlines() if line}
        return self._paths
