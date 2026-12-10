import logging
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.inbox import NOTICE, inbox_log, notice, summary
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.release_report import ready_units
from celestia.utils.factory_error import FactoryError

RUNNER = "runner"
DM = "delivery-manager"
RUN_STATE = "run-state"
SHORT_SHA = 7

logger = logging.getLogger(__name__)


class AnnounceReleaseUseCase:
    """Tell the DM when every feature and fix Story of a work unit is done on `staging` (FR-13).

    The runner only detects the unit and rings the DM; the DM writes the Release report in plain
    words, because only it can say what the Feature does and how the User runs it. A setup Story never
    holds the report: the notice names each open setup Story and its PR, so the DM can say what is not
    yet on `main`. The summary names the tip's short SHA, so the claim stays true if `staging` moves
    before the User reads it. One `notice` per unit and Story count: a repeat loop finds the item by
    its request id and writes no second one, while a unit that gains a Story reports once more when
    that Story is done. A later setup merge keeps the same count, so it writes no second notice.
    """

    def __init__(
        self,
        records: RecordRepository,
        plan: PlanRepository,
        git: GitApi,
        tree: Path,
        bus: CommandBus | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._plan = plan
        self._git = git
        self._tree = tree
        self._bus = bus
        self._now = now

    def execute_loop(self) -> None:
        """Announce every ready unit at the fetched tip; a tree or plan it cannot read writes nothing."""
        if not self._git.is_repository(self._tree):
            logger.warning("release report: %s is not a repository; nothing announced", self._tree)
            return
        sha = self._git.ref_sha(self._tree, "HEAD")
        if sha is None:
            logger.warning("release report: %s has no HEAD; nothing announced", self._tree)
            return
        try:
            units, stories = self._plan.index()
        except FactoryError as error:
            logger.warning(
                "release report: the plan on staging cannot be read (%s); nothing announced",
                error.message,
            )
            return
        if not stories:
            logger.info("release report: the plan on staging names no Story; nothing announced")
            return
        counts = Counter(story.unit for story in stories)
        for ready in ready_units(units, stories):
            self._announce(ready.unit, counts[ready.unit.id], sha[:SHORT_SHA], ready.open_setup)

    def _announce(
        self, unit: WorkUnit, story_count: int, short_sha: str, open_setup: tuple[Story, ...]
    ) -> None:
        """One item and one wake per unit and Story count; a lost item or wake never hides the read."""
        request_id = f"{RUNNER}:release:{unit.id}:{story_count}"
        if self._records.find_by_request_id(inbox_log(DM), request_id) is not None:
            return
        text = self._text(unit, short_sha, open_setup)
        item = notice(DM, request_id, unit.path, summary(text), self._now())
        try:
            written = self._records.append(inbox_log(DM), item)
        except Exception as error:  # noqa: BLE001 -- the next loop rewrites the lost notice
            logger.warning("delivery-manager: the release notice %s was lost: %r", item.request_id, error)
            return
        if written.id != item.id or self._bus is None:
            return
        try:
            self._bus.execute(WakeAgentCommand(DM, NOTICE))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings it again
            logger.warning("delivery-manager: the release wake failed: %r", error)

    def _text(self, unit: WorkUnit, short_sha: str, open_setup: tuple[Story, ...]) -> str:
        """The notice, with the open-setup count before the names the inbox summary may cut.

        The summary is capped at 200 characters. The count and `and N more` sit in the first clause, so
        three or more setup Stories are still represented even when the long ids and PRs reach the cut.
        """
        first = f"Every feature and fix Story of {unit.id} is done on staging at {short_sha}"
        if not open_setup:
            return f"{first}; read {unit.path} and open the Release report."
        count = len(open_setup)
        named = ", ".join(self._setup_name(story) for story in open_setup[:2])
        more = f" (and {count - 2} more)" if count > 2 else ""
        return f"{first}. Still open: {count} setup Stories{more}: {named}. Read {unit.path} and open the Release report."

    def _setup_name(self, story: Story) -> str:
        """One open setup Story, with the PR its newest run record names when there is one."""
        run = Run.from_records(self._records.records(record_source(RUN_STATE, story_id=story.id)))
        return f"setup Story `{story.id}`" + (f" (PR #{run.pr})" if run.pr is not None else "")
