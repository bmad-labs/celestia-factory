from typing import Protocol


class WikiRepository(Protocol):
    """One Wiki folder of Markdown pages, relative to `.factory/` (`wiki`, `labs/lab-1/wiki`, …).

    Paths are relative to `.factory/`, as in every store. A page is a name inside the folder; a refusal
    raises `FactoryError` `CF101` for a path outside it.
    """

    def page_names(self, folder: str) -> tuple[str, ...]:
        """Every page of the folder, sorted, without `index.md`, `log.md` and anything under `archive/`."""
        ...

    def page_text(self, folder: str, name: str) -> str | None:
        """The text of one page of the folder; None when the folder or the page is not there."""
        ...

    def folders(self) -> tuple[str, ...]:
        """Every Wiki folder that exists, sorted: `wiki`, then each `labs/<lab-id>/wiki`."""
        ...

    def replace_page(self, folder: str, page: str, text: str) -> str:
        """Archive the page that is there, then write the new text whole; answer the page's path."""
        ...

    def append_line(self, folder: str, name: str, line: str) -> None:
        """Append one line to a wiki file, such as `log.md`, and create it when it does not exist."""
        ...

    def write_file(self, path: str, text: str) -> None:
        """Replace one wiki file whole, such as `index.md` or a proposal; a reader sees old or new."""
        ...
