from dataclasses import dataclass
from typing import Any

from celestia.modules.memory.models.requests.agent_call import bound_agent
from celestia.shared.domain.types.caller import Caller

KIND_OF_ENTRY = {"journal": "diary.journal", "decision": "diary.decision", "lesson": "diary.lesson"}


@dataclass(frozen=True)
class AddDiaryEntryRequest:
    """`agent.diary.add`: one entry of the caller's own Diary (AD-2, FR-21)."""

    agent_id: str
    request_id: str
    entry: str
    text: str
    reason: str | None = None
    story_id: str | None = None
    refs: tuple[str, ...] = ()

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> AddDiaryEntryRequest:
        return cls(
            agent_id=bound_agent(caller),
            request_id=str(params["request_id"]),
            entry=str(params["entry"]),
            text=str(params["text"]),
            reason=params.get("reason"),
            story_id=params.get("story_id"),
            refs=tuple(params.get("refs") or ()),
        )

    @property
    def kind(self) -> str:
        """The record kind of the entry: `diary.journal`, `diary.decision` or `diary.lesson`."""
        return KIND_OF_ENTRY[self.entry]
