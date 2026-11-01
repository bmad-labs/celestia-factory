from typing import Protocol

from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit


class PlanRepository(Protocol):
    """`factory-plan.yaml` on `staging`, read for units, Stories and their spec files.

    The Factory never writes the plan or a BMAD file; a read sees the file as it is now.
    """

    def work_units(self) -> list[WorkUnit]:
        """Every work unit in the plan's run order; empty when the plan does not exist."""
        ...

    def stories(self) -> list[Story]:
        """Every Story of both flows in the plan's one global build order."""
        ...

    def story(self, story_id: str) -> Story:
        """The Story with that Factory Story id; `CF411` when the plan has none."""
        ...
