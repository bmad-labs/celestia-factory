from typing import Protocol

from celestia.shared.domain.entities.session import Session


class RegistryRepository(Protocol):
    """`registry/sessions.json`: runner-only, never committed."""

    def sessions(self) -> list[Session]: ...

    def save(self, session: Session) -> None:
        """Add the session, or replace the entry of its Agent."""
        ...
