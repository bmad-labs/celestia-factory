from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.knowledge.models.presenters.wiki_page_presenter import WikiPagePresenter
from celestia.modules.knowledge.models.requests.write_wiki_page_request import WriteWikiPageRequest
from celestia.modules.knowledge.usecases.lesson_evidence import LessonEvidence
from celestia.shared.domain.repositories.wiki_repository import WikiRepository
from celestia.shared.domain.rules.wiki import (
    FACTORY_WIKI,
    INDEX_PAGE,
    LOG_PAGE,
    index_text,
    is_lab_wiki,
    log_line,
    wiki_folder,
    write_refusal,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class WriteWikiPageUseCase:
    """`agent.wiki.write`: replace one page of a Lab Wiki, archive the old one, log it, list it (FR-22).

    The page is written first, then its one log line, then `index.md`: a crash between them leaves a
    readable page, and the next write lists it.
    """

    def __init__(
        self,
        wiki: WikiRepository,
        evidence: LessonEvidence,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._wiki = wiki
        self._evidence = evidence
        self._now = now

    def execute(self, request: WriteWikiPageRequest) -> WikiPagePresenter:
        folder = self._folder(request)
        if request.closes:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "closes: only the Factory Wiki closes Wiki Proposals; name none on a Lab Wiki",
            )
        refusal = self._evidence.refusal(request.text)
        if refusal is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"text: {refusal}")
        path = self._wiki.replace_page(folder, request.page, page_text(request.text))
        self._wiki.append_line(folder, LOG_PAGE, log_line(self._now(), request.log_line))
        self._wiki.write_file(f"{folder}/{INDEX_PAGE}", index_text(self._wiki.page_names(folder)))
        return WikiPagePresenter(path)

    def _folder(self, request: WriteWikiPageRequest) -> str:
        if request.wiki != FACTORY_WIKI and not is_lab_wiki(request.wiki):
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"wiki: {request.wiki} is not `factory` or a Lab id such as `lab-1`",
            )
        refusal = write_refusal(request.agent_id, request.role, request.wiki)
        if refusal is not None:
            raise FactoryError(ErrorCode.ROLE_NOT_ALLOWED, refusal)
        return wiki_folder(request.wiki)


def page_text(text: str) -> str:
    """The page as it lands on disk: the writer's text and exactly one closing newline."""
    return f"{text.rstrip()}\n"
