from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celestia.modules.delivery.commands.park_story_command import ParkStoryCommand
from celestia.modules.sessions.commands.stop_session_command import StopSessionCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository

WORKTREES = "worktrees.json"
STORY = "story"
DEV_AGENT = "dev"
STORY_END = "story-end"


class ParkStoryUseCase:
    """AD-8's park mark on a Story's worktree and AD-1's end of its Dev Agent session.

    `delivery` owns `worktrees.json` (AD-11), so the mark lands here and not in `story` (D2). The entry
    keeps every field it held, because a resume reuses the worktree and its branch. A Story with no entry
    marks nothing: its worktree was never recorded. The stop names the registry session that holds this
    Story, so a park never ends the Dev Agent of another Story in the same Lab; no such session sends no
    stop. The mark follows an accepted stop, so a refused stop leaves a live build unmarked.
    """

    def __init__(
        self,
        snapshots: SnapshotRepository,
        registry: RegistryRepository,
        bus: CommandBus,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._snapshots = snapshots
        self._registry = registry
        self._bus = bus
        self._now = now

    def execute(self, command: ParkStoryCommand) -> None:
        session = self._session(command)
        if session is not None:
            self._bus.execute(StopSessionCommand(session.agent_id, STORY_END))
        self._mark(command.story_id)

    def _session(self, command: ParkStoryCommand) -> Session | None:
        """The Lab's Dev Agent session that builds this Story, or None when it has none."""
        agent_id = f"{command.lab_id}-{DEV_AGENT}"
        return next(
            (
                session
                for session in self._registry.sessions()
                if session.agent_id == agent_id and session.story_id == command.story_id
            ),
            None,
        )

    def _mark(self, story_id: str) -> None:
        """Set `parked: true` on this Story's entry, keeping the branch, head and dirty it holds."""
        document = self._snapshots.read(WORKTREES)
        if document is None:
            return
        entries = document.get("worktrees", [])
        marked = [_parked(entry, story_id) for entry in entries]
        if marked == entries:
            return
        self._snapshots.replace(
            WORKTREES,
            {
                "updated_at": self._now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "worktrees": marked,
            },
        )


def _parked(entry: dict[str, Any], story_id: str) -> dict[str, Any]:
    """This Story's entry with the park mark; another entry, or one already marked, is left as it is."""
    if entry.get("kind") != STORY or entry.get("story_id") != story_id or entry.get("parked") is True:
        return entry
    return {**entry, "parked": True}
