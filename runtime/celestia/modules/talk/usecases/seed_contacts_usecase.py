from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from celestia.modules.talk.models.presenters.contacts_presenter import ContactsPresenter
from celestia.shared.domain.enums.role import SHARED_ROLES
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.contacts_seed import seed_lists

CONTACTS = "contacts.json"
RUNNER = "runner"


class SeedContactsUseCase:
    """`control.start`: `contacts.json` holds a list for every started Role before the first Agent turn.

    AD-3 gives the runner one write, at `start`, and only for a Role that has no list: a Delivery Manager
    list is the DM's and is never replaced. The whole document goes through the snapshot store, so AD-5's
    archive and the `factory/state` commit hold. None answers a start that found nothing missing.
    """

    def __init__(
        self,
        snapshots: SnapshotRepository,
        config: ConfigRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._snapshots = snapshots
        self._config = config
        self._now = now

    def execute(self) -> ContactsPresenter | None:
        current = self._snapshots.read(CONTACTS) or {}
        existing = current.get("may_message")
        if not isinstance(existing, dict):
            # A body with no `may_message` map reads as no lists at all; a body that is not an object
            # already refused in the store, before this branch.
            existing = {}
        seeded = seed_lists(self._config.load().term_set, SHARED_ROLES)
        # A value for a Role is kept only when it is a list of ids some writer chose. Any other value is
        # no list at all, so that Role is seeded and the start goes on instead of dying on a hand edit.
        kept = {role: members for role, members in existing.items() if _is_id_list(members)}
        missing = {role: members for role, members in seeded.items() if role not in kept}
        if not missing:
            return None
        self._snapshots.replace(CONTACTS, _document(kept | missing, self._now()))
        return ContactsPresenter(CONTACTS)


def _is_id_list(value: Any) -> bool:
    """A `may_message` value the seed keeps: a list or tuple of fixed ids."""
    if not isinstance(value, list | tuple):
        return False
    return all(isinstance(member, str) for member in value)


def _document(may_message: Mapping[str, Sequence[str]], now: datetime) -> dict[str, Any]:
    """`contacts.schema.json`: when, by whom, and the whole `may_message` map."""
    return {
        "updated_at": now.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "updated_by": RUNNER,
        "may_message": {agent: list(members) for agent, members in sorted(may_message.items())},
    }
