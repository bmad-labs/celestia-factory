from dataclasses import dataclass
from typing import Any

from celestia.modules.reading.models.requests.record_call import caller_agent
from celestia.shared.domain.rules.record_read import DEFAULT_PAGE_SIZE
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class TailRecordsRequest:
    """`agent.records.tail`: one record name, the fields its file needs, and the page size."""

    record: str
    n: int = DEFAULT_PAGE_SIZE
    agent_id: str | None = None
    channel: str | None = None
    story_id: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> TailRecordsRequest:
        """The call's fields; `agent_id` defaults to the caller, whose own files it reads."""
        return cls(
            record=str(params["record"]),
            n=int(params.get("n", DEFAULT_PAGE_SIZE)),
            agent_id=params.get("agent_id") or caller_agent(caller),
            channel=params.get("channel"),
            story_id=params.get("story_id"),
        )
