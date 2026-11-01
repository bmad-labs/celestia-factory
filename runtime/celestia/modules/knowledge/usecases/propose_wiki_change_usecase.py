from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celestia.modules.knowledge.models.presenters.proposal_presenter import ProposalPresenter
from celestia.modules.knowledge.models.requests.propose_wiki_change_request import (
    ProposeWikiChangeRequest,
)
from celestia.modules.knowledge.usecases.lesson_evidence import LessonEvidence
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.wiki_repository import WikiRepository
from celestia.shared.domain.rules.wiki import PROPOSAL_INDEX, proposal_path
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PROPOSED = "wiki.proposed"


class ProposeWikiChangeUseCase:
    """`agent.wiki.propose`: one `wiki.proposed` and the proposal file the Librarian reads (FR-22).

    The record goes first, so a refused call writes no file and a retry writes the file the first call
    could not finish; the store keys the retry by `request_id` and returns the first record.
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

    def execute(self, request: ProposeWikiChangeRequest) -> ProposalPresenter:
        refusal = self._evidence.refusal(request.text, request.evidence)
        if refusal is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"text: {refusal}")
        path = proposal_path(request.slug)
        fields: dict[str, Any] = {"proposal_path": path, "topic": request.topic}
        if request.evidence:
            fields["evidence"] = list(request.evidence)
        written = self._records.append(
            PROPOSAL_INDEX,
            Record.create(request.agent_id, PROPOSED, request.request_id, fields, self._now()),
        )
        self._wiki.write_file(path, proposal_text(request))
        return ProposalPresenter(written.id, path)


def proposal_text(request: ProposeWikiChangeRequest) -> str:
    """The file: the topic as its heading, the body, then the evidence the Librarian can follow."""
    lines = [f"# {request.topic}", "", request.text.strip("\n")]
    if request.evidence:
        lines += ["", "## Evidence", "", *(f"- {ref}" for ref in request.evidence)]
    return "\n".join(lines) + "\n"
