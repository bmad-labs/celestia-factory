import os
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from celestia.shared.domain.repositories.write_journal import WriteJournal
from celestia.shared.domain.rules.wiki import FACTORY_FOLDER, LAB_WIKI, LABS_ROOT
from celestia.shared.files.repositories.factory_files import (
    ARCHIVE_STAMP_FORMAT,
    fsync_directory,
    relative_path,
    replace_file,
    write_all,
)

MARKDOWN_SUFFIX = ".md"
ARCHIVE = "archive"
INDEX_PAGE = "index.md"
LOG_PAGE = "log.md"
FILE_MODE = 0o644


class WikiFileRepository:
    """One Wiki folder on disk: the pages, the archive of the pages they replaced, `log.md`, `index.md`.

    A page is written through `replace_file`, so a reader sees the old page or the new one. The version
    it replaced goes to `<folder>/archive/<page>.<time>.md` first; nothing in `archive/` is replaced.
    """

    def __init__(
        self,
        factory_root: Path,
        journal: WriteJournal,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._factory_root = factory_root
        self._journal = journal
        self._now = now

    def page_names(self, folder: str) -> tuple[str, ...]:
        root = self._factory_root / folder
        if not root.is_dir():
            return ()
        return tuple(
            path.relative_to(root).as_posix()
            for path in sorted(root.rglob(f"*{MARKDOWN_SUFFIX}"))
            if _is_page(root, path)
        )

    def page_text(self, folder: str, name: str) -> str | None:
        """The text of one page of the folder; None when the folder or the page is not there."""
        if not (self._factory_root / folder).is_dir():
            return None
        relative = relative_path(f"{folder}/{name}", MARKDOWN_SUFFIX)
        try:
            return (self._factory_root / relative).read_text(encoding="utf-8")
        except FileNotFoundError:
            return None

    def folders(self) -> tuple[str, ...]:
        """Every Wiki folder that exists, sorted: `wiki`, then each `labs/<lab-id>/wiki`."""
        folders = [FACTORY_FOLDER] if (self._factory_root / FACTORY_FOLDER).is_dir() else []
        labs = self._factory_root / LABS_ROOT
        if labs.is_dir():
            folders += [
                f"{LABS_ROOT}/{lab.name}/{FACTORY_FOLDER}"
                for lab in sorted(labs.iterdir())
                if LAB_WIKI.fullmatch(lab.name) and (lab / FACTORY_FOLDER).is_dir()
            ]
        return tuple(folders)

    def replace_page(self, folder: str, page: str, text: str) -> str:
        relative = relative_path(f"{folder}/{page}", MARKDOWN_SUFFIX)
        path = self._factory_root / relative
        self._journal.note(str(relative))
        if path.exists():
            archived = self._archive_path(folder, page)
            self._journal.note(archived.relative_to(self._factory_root).as_posix())
            replace_file(archived, path.read_bytes(), FILE_MODE)
            fsync_directory(archived.parent)
        replace_file(path, text.encode("utf-8"), FILE_MODE)
        return str(relative)

    def append_line(self, folder: str, name: str, line: str) -> None:
        relative = relative_path(f"{folder}/{name}", MARKDOWN_SUFFIX)
        path = self._factory_root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        self._journal.note(str(relative))
        created = not path.exists()
        descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, FILE_MODE)
        try:
            write_all(descriptor, f"{line}\n".encode())
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        if created:
            fsync_directory(path.parent)

    def write_file(self, path: str, text: str) -> None:
        relative = relative_path(path, MARKDOWN_SUFFIX)
        self._journal.note(str(relative))
        replace_file(self._factory_root / relative, text.encode("utf-8"), FILE_MODE)

    def _archive_path(self, folder: str, page: str) -> Path:
        """`<folder>/archive/<page without .md>.<time>.md`, a name no earlier version took."""
        stems = self._factory_root / folder / ARCHIVE / page.removesuffix(MARKDOWN_SUFFIX)
        stems.parent.mkdir(parents=True, exist_ok=True)
        moment = self._now().astimezone(UTC)
        while True:
            candidate = stems.with_name(
                f"{stems.name}.{moment.strftime(ARCHIVE_STAMP_FORMAT)}{MARKDOWN_SUFFIX}"
            )
            if not candidate.exists():
                return candidate
            moment += timedelta(microseconds=1)


def _is_page(root: Path, path: Path) -> bool:
    """True for a page: not `index.md` or `log.md`, and not a version kept in `archive/`."""
    parts = path.relative_to(root).parts
    return (
        path.is_file()
        and parts[0] != ARCHIVE
        and not (len(parts) == 1 and parts[0] in (INDEX_PAGE, LOG_PAGE))
    )
