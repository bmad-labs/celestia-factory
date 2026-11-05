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

    def index(self) -> tuple[list[WorkUnit], list[Story]]:
        """Every unit and every Story with its BMAD status, from one read of the plan file.

        A caller that needs both must use this, not `work_units()` then `stories()`: two calls read
        two snapshots, and a loop that announces both can see a plan it never held at one moment.
        """
        ...

    def entries(self, text: str) -> tuple[list[WorkUnit], list[Story]]:
        """The units and Stories a plan text holds, read by the same rules as the file.

        A Plan PR is compared at two refs, so the merge path hands the text of each in; a text with no
        plan file behind it holds no unit and no Story.
        """
        ...

    def story(self, story_id: str) -> Story:
        """The Story with that Factory Story id; `CF411` when the plan has none."""
        ...
