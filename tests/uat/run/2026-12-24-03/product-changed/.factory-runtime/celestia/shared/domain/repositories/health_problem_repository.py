from datetime import datetime
from typing import Protocol

from celestia.shared.domain.types.health_problem import HealthProblem


class HealthProblemRepository(Protocol):
    """The runner's open health problems, `registry/health.json`. Any runner part adds to it; status reads it."""

    def problems(self) -> list[HealthProblem]: ...

    def add(self, key: str, message: str, now: datetime) -> None:
        """Open a problem, or update the message of an open one and keep its `since`."""
        ...

    def remove(self, key: str) -> None:
        """Close a problem; nothing happens when it is not open."""
        ...
