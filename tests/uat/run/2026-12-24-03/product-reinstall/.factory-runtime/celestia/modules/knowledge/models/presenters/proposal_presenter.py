from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class ProposalPresenter:
    """`data` of `agent.wiki.propose`: the record the Librarian reads and the file it points at."""

    record_id: str
    proposal_path: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"record_id": self.record_id, "proposal_path": self.proposal_path}
