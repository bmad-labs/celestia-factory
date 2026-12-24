from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.knowledge.models.presenters.wiki_page_presenter import WikiPagePresenter
from celestia.modules.knowledge.models.requests.write_wiki_page_request import WriteWikiPageRequest
from celestia.modules.knowledge.usecases.lesson_evidence import LessonEvidence
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.wiki_repository import WikiRepository
from celestia.shared.domain.rules.wiki import (
    CLOSED,
    FACTORY_WIKI,
    INDEX_PAGE,
    LOG_PAGE,
    PROPOSAL_INDEX,
    close_problem,
    close_request_id,
    index_text,
    is_lab_wiki,
    log_line,
    wiki_folder,
    write_refusal,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

MERGED = "merged"


class WriteWikiPageUseCase:
    """`agent.wiki.write`: replace one page of a Wiki, close its proposals, archive, log, list (FR-22).

    Every refusal runs before the first write, so a refused call leaves the page, its log and its index
    unchanged. Then the page is written, its one log line follows, then the close records, then
    `index.md`: a crash between them leaves a readable page, and the next write lists it.

    A retry is recognised from what the first call left behind, because a page write has no record of its
    own: the close record of each proposal it names, or the page and the last line of `log.md` when it
    names none. The caller's `request_id` is not stored anywhere, so a differing retry of the same page
    rewrites it rather than answering `CF104`.
    """

    def __init__(
        self,
        records: RecordRepository,
        wiki: WikiRepository,
        evidence: LessonEvidence,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._wiki = wiki
        self._evidence = evidence
        self._now = now

    def execute(self, request: WriteWikiPageRequest) -> WikiPagePresenter:
        folder = self._folder(request)
        refusal = self._evidence.refusal(request.text)
        if refusal is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"text: {refusal}")
        if self._settle(folder, request):
            return WikiPagePresenter(f"{folder}/{request.page}")
        path = self._wiki.replace_page(folder, request.page, page_text(request.text))
        self._wiki.append_line(folder, LOG_PAGE, log_line(self._now(), request.log_line))
        self._close(request)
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
        if request.closes and request.wiki != FACTORY_WIKI:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "closes: only the Factory Wiki closes Wiki Proposals; name none on a Lab Wiki",
            )
        return wiki_folder(request.wiki)

    def _settle(self, folder: str, request: WriteWikiPageRequest) -> bool:
        """True when this write already landed; raises `CF101` when a proposal it names cannot close.

        It answers before any write, so a refused fold leaves the page, its log line and its index as
        they were. A proposal this write closed once counts as landed when its close carries the same
        result and page; a proposal declined, or folded into another page, refuses the call.
        """
        if not request.closes:
            return self._landed(folder, request)
        proposals = self._records.records(PROPOSAL_INDEX)
        landed = True
        for proposal_id in request.closes:
            closing = _closing(proposals, proposal_id)
            if closing is not None:
                if (
                    closing.request_id == close_request_id(request.agent_id, proposal_id)
                    and closing.fields.get("result") == MERGED
                    and closing.fields.get("page") == request.page
                ):
                    continue
                raise FactoryError(ErrorCode.INPUT_INVALID, _closed_problem(proposal_id, closing))
            problem = close_problem(proposals, proposal_id)
            if problem is not None:
                raise FactoryError(ErrorCode.INPUT_INVALID, problem)
            landed = False
        return landed

    def _landed(self, folder: str, request: WriteWikiPageRequest) -> bool:
        """True when the page already holds this write: its text, and its line last in `log.md`."""
        if self._wiki.page_text(folder, request.page) != page_text(request.text):
            return False
        lines = (self._wiki.page_text(folder, LOG_PAGE) or "").splitlines()
        return bool(lines) and lines[-1].endswith(f" {request.log_line}")

    def _close(self, request: WriteWikiPageRequest) -> None:
        """One `wiki.proposal-closed` per folded proposal, keyed `<agent>:wiki-close:<proposal id>`."""
        if not request.closes:
            return
        proposals = self._records.records(PROPOSAL_INDEX)
        now = self._now()
        for proposal_id in request.closes:
            key = close_request_id(request.agent_id, proposal_id)
            if _closing(proposals, proposal_id) is not None:
                continue
            record = Record.create(
                request.agent_id,
                CLOSED,
                key,
                {"proposal_id": proposal_id, "result": MERGED, "page": request.page},
                now,
            )
            self._records.append(PROPOSAL_INDEX, record)


def _closed_problem(proposal_id: str, closing: Record) -> str:
    """Why a proposal a close record already names cannot fold again: its answer and its page."""
    result = closing.fields.get("result")
    page = closing.fields.get("page")
    detail = f"closed as {result}" + (f" into {page}" if page else "")
    return (
        f"closes: proposal {proposal_id} is {detail} by `{closing.request_id}`; "
        "a declined or folded proposal does not fold a second time"
    )


def _closing(records: list[Record], proposal_id: str) -> Record | None:
    """The `wiki.proposal-closed` record that closed this proposal, or None when it is still open."""
    return next(
        (
            record
            for record in records
            if record.kind == CLOSED and record.fields.get("proposal_id") == proposal_id
        ),
        None,
    )


def page_text(text: str) -> str:
    """The page as it lands on disk: the writer's text and exactly one closing newline."""
    return f"{text.rstrip()}\n"
