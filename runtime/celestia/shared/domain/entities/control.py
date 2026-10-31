from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ControlState:
    """`.factory/control.json`: the User's switches (AD-1, AD-12).

    A missing file means a running Factory with no Agent held, which is what a fresh product repo has
    until `control.*` writes it.
    """

    paused: bool = False
    holds: frozenset[str] = frozenset()

    @classmethod
    def from_document(cls, document: Any) -> ControlState:
        """The state of one `control.json`; a document that is not an object counts as running."""
        if not isinstance(document, Mapping):
            return cls()
        holds = document.get("holds")
        return cls(
            paused=document.get("paused") is True,
            holds=frozenset(hold for hold in holds if isinstance(hold, str))
            if isinstance(holds, list)
            else frozenset(),
        )

    def is_held(self, agent_id: str) -> bool:
        """True when the User holds this Agent: no `send-keys` wake reaches its pane."""
        return agent_id in self.holds
