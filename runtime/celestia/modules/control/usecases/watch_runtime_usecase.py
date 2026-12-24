import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.timings import RUNTIME_PROOF_LOOPS
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.runtime_repository import RuntimeRepository
from celestia.shared.domain.rules.inbox import NOTICE, RUNNER, inbox_log, notice, summary
from celestia.shared.domain.types.main_branch import MainBranch

RETURNED_PROBLEM = "runtime-returned"
DIRECTOR = Role.OPERATIONS_DIRECTOR.value

logger = logging.getLogger(__name__)


class WatchRuntimeUseCase:
    """`loop`, after every other entry but the reload: this runtime completed one loop and can read the
    runtime on `main`, so it is good (AD-1).

    A runtime that completes its loops but never reads `main` could not receive its own repair. After
    RUNTIME_PROOF_LOOPS loops the last good tree becomes the deploy again, as after three failed starts.

    When the launcher gave up on a newer tree, this runner is the last good one. It then opens one health
    problem and one Escalation, and tells the Operations Director once, because that Role repairs it.
    """

    def __init__(
        self,
        runtime: RuntimeRepository,
        git: GitApi,
        records: RecordRepository,
        health: HealthProblemRepository,
        bus: CommandBus,
        gate: Path,
        running_sha: str | None,
        reads_main: Callable[[], bool],
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        *,
        main_branch: MainBranch,
    ) -> None:
        self._runtime = runtime
        self._git = git
        self._records = records
        self._health = health
        self._bus = bus
        self._gate = gate
        self._running_sha = running_sha
        self._reads_main = reads_main
        self._loops_without_main = 0
        self._now = now
        self._main_branch = main_branch

    def execute(self) -> None:
        if self._running_sha is None:
            return
        if not self._reads_main():
            self._give_up_later(self._running_sha)
            return
        self._runtime.mark_good(self._running_sha)
        returned = self._runtime.returned()
        if returned is None:
            deployed = self._runtime.deployed()
            # A repair that is copied but does not run yet keeps the problem open.
            if deployed is None or deployed.sha == self._running_sha:
                self._health.remove(RETURNED_PROBLEM)
            return
        newest = self._newest_change()
        self._health.add(
            RETURNED_PROBLEM,
            f"The new Factory runtime {returned[:8]} did not run, so the last good one runs. The newest change "
            f"on {self._main_branch}: {newest}",
            self._now(),
        )
        self._tell(returned, newest)

    def _give_up_later(self, running: str) -> None:
        self._runtime.clear_starts(running)
        self._loops_without_main += 1
        good = self._runtime.good()
        if self._loops_without_main < RUNTIME_PROOF_LOOPS or good is None or good == running:
            return
        if self._runtime.returned() != running and self._runtime.use(good) is not None:
            self._runtime.give_up(running)

    def _newest_change(self) -> str:
        subjects = self._git.commit_subjects(self._gate, None, self._main_branch.remote_ref)
        return subjects[0] if subjects else "unknown"

    def _tell(self, returned: str, newest: str) -> None:
        """The Escalation, then the Director's item: the item is the proof that both were sent."""
        key = f"{RUNNER}:runtime-returned:{returned}"
        if self._records.find_by_request_id(inbox_log(DIRECTOR), key) is not None:
            return
        self._bus.execute(
            OpenEscalationCommand(
                agent_id=RUNNER,
                role=Role.OPERATIONS_DIRECTOR,
                request_id=key,
                escalation_kind=EscalationKind.RESCUE,
                question="Do you want to repair the Factory update yourself?",
                context=(
                    "The newest update of the Factory did not run. The Factory went back to "
                    f"the last version that worked, and it runs now. The newest change is: {newest}"
                ),
                options=("No, the Operations Director repairs it", "Yes, I repair it"),
                recommendation="Let the Operations Director repair it. The Factory runs in the meantime.",
                default="The Operations Director repairs the update.",
                default_safe=True,
                work="The Factory updates its own program when a change of it reaches your main branch.",
                steps=("A change was merged", "The new version did not start", "The change is repaired"),
                current_step=2,
                option_effects=(
                    "You do nothing. The Factory installs the repaired version when it is merged.",
                    "The Factory stays on the last good version until you merge a repair.",
                ),
                recommended_option=1,
                details=f"Runtime tree that did not run: {returned}",
            )
        )
        text = (
            f"The new Factory runtime did not run and the last good one is back. Newest change: {newest}. "
            "Find the fault, then open a Proposal that repairs or reverts it."
        )
        self._records.append(inbox_log(DIRECTOR), notice(DIRECTOR, key, returned, summary(text), self._now()))
        try:
            self._bus.execute(WakeAgentCommand(DIRECTOR, NOTICE))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the runtime-returned wake failed: %r", DIRECTOR, error)
