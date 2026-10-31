from dataclasses import dataclass
from typing import Any

from celestia.modules.reading.models.requests.record_call import caller_agent
from celestia.shared.domain.rules.record_read import DEFAULT_PAGE_SIZE
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class SearchRecordsRequest:
    """`agent.records.search`: one record name, the text to find, and the page size."""

    record: str
    query: str
    limit: int = DEFAULT_PAGE_SIZE
    agent_id: str | None = None
    channel: str | None = None
    story_id: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> SearchRecordsRequest:
        return cls(
            record=str(params["record"]),
            query=str(params["query"]),
            limit=int(params.get("limit", DEFAULT_PAGE_SIZE)),
            agent_id=params.get("agent_id") or caller_agent(caller),
            channel=params.get("channel"),
            story_id=params.get("story_id"),
        )
