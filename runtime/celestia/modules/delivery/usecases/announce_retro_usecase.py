import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.delivery.commands.announce_retro_command import AnnounceRetroCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.inbox import NOTICE, inbox_log, notice, summary
from celestia.shared.domain.rules.plan_lookahead import last_story_of_unit
from celestia.shared.domain.rules.plan_retro import (
    previous_unit,
    retro_file,
    retro_request_id,
    retro_target,
)
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.utils.factory_error import FactoryError

DM = "delivery-manager"

logger = logging.getLogger(__name__)


class AnnounceRetroUseCase:
    """Ring the DM when a Story ends its work unit, so BMAD's retrospective runs (Story 6.3, FR-31).

    The runner only detects the end of a unit and names the target; the DM runs `bmad-retrospective` and
    writes the document, because only it can read the evidence in plain words. One `notice` per unit,
    Story and ending: a park and a later merge each ring once, a repeated ending or a replayed merge writes
    nothing, a re-planned unit whose end moved to another Story rings for that Story, and the two edges
    share this path.
    """

    def __init__(
        self,
        records: RecordRepository,
        plan: PlanRepository,
        gate: Path,
        git: GitApi,
        bus: CommandBus | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._layout = layout
        self._records = records
        self._plan = plan
        self._gate = gate
        self._git = git
        self._bus = bus
        self._now = now

    def execute(self, command: AnnounceRetroCommand) -> None:
        """One item and one wake when the Story ends its unit; every read failure writes nothing."""
        try:
            units, stories = self._plan.index()
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("%s: the plan cannot be read for the retrospective: %s", command.story_id, error)
            return
        story = next((entry for entry in stories if entry.id == command.story_id), None)
        if story is None:
            logger.warning(
                "%s: the plan holds no such Story, so no retrospective notice was written",
                command.story_id,
            )
            return
        if not last_story_of_unit(command.story_id, stories):
            return
        unit = next((entry for entry in units if entry.id == story.unit), None)
        if unit is None:
            logger.warning(
                "%s: work unit %s is not in the plan read; no retrospective notice",
                command.story_id,
                story.unit,
            )
            return
        self._announce(unit, units, command.story_id, command.ending)

    def _announce(self, unit: WorkUnit, units: Sequence[WorkUnit], story_id: str, ending: str) -> None:
        """One item and one wake per unit, Story and ending; a lost item or wake never fails the move."""
        request_id = retro_request_id(unit, story_id, ending)
        log = inbox_log(DM)
        if self._records.find_by_request_id(log, request_id) is not None:
            return
        before, document = self._previous(unit, units)
        text = (
            f"The last Story of {unit.id} is {ending}; run `bmad-retrospective {retro_target(unit)}`"
            + self._tail(before, document)
        )
        item = notice(
            DM, request_id, document or (before.path if before else unit.path), summary(text), self._now()
        )
        try:
            written = self._records.append(log, item)
        except Exception as error:  # noqa: BLE001 -- the move is a fact; its next edge writes the item
            logger.warning("delivery-manager: the retrospective notice %s was lost: %r", request_id, error)
            return
        if written.id != item.id or self._bus is None:
            return
        try:
            self._bus.execute(WakeAgentCommand(DM, NOTICE))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings it again
            logger.warning("delivery-manager: the retrospective wake failed: %r", error)

    def _previous(self, unit: WorkUnit, units: Sequence[WorkUnit]) -> tuple[WorkUnit | None, str | None]:
        """The unit before this one and the concrete file `staging` holds for it, or None for either."""
        before = previous_unit(unit, units)
        if before is None:
            return None, None
        return before, self._document(before)

    def _document(self, unit: WorkUnit) -> str | None:
        """The newest retrospective file that unit has on `origin/staging`; None when the read fails."""
        try:
            return retro_file(unit, self._git.ls_tree(self._gate, REMOTE_STAGING_BRANCH), self._layout)
        except (FactoryError, OSError) as error:
            logger.warning(
                "%s: staging's tree did not read for the previous retrospective: %r", unit.id, error
            )
            return None

    def _tail(self, before: WorkUnit | None, document: str | None) -> str:
        """The clause that names the previous document, or says why there is none."""
        if before is None:
            return ", with no previous retrospective."
        if document is None:
            return f", and the previous unit, {before.id}, has no retrospective."
        return " and pass the previous retrospective."
