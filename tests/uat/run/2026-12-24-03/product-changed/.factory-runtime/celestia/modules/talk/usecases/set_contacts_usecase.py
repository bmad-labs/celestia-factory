from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celestia.modules.talk.models.presenters.contacts_presenter import ContactsPresenter
from celestia.modules.talk.models.requests.set_contacts_request import SetContactsRequest
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

CONTACTS = "contacts.json"


class SetContactsUseCase:
    """`agent.contacts.set`: the Delivery Manager replaces `contacts.json` whole (AD-3).

    The file is the one place that says whom an Agent may message, so a write never merges: the new
    `may_message` map is the whole truth. The MVP has no hook block, so the file guides the Agents and
    Story post-MVP reads it (`contacts.schema.json`). The request ids live in memory, as the record store's
    do (D20): a retry with the same id and the same lists answers again, a changed one is `CF104`.
    """

    def __init__(
        self,
        snapshots: SnapshotRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._snapshots = snapshots
        self._now = now
        self._written: dict[str, dict[str, tuple[str, ...]]] = {}

    def execute(self, request: SetContactsRequest) -> ContactsPresenter:
        if request.agent_id != Role.DELIVERY_MANAGER:
            raise FactoryError(ErrorCode.ROLE_NOT_ALLOWED, "Only the Delivery Manager sets the contacts")
        written = self._written.get(request.request_id)
        if written is not None:
            if written != request.contacts:
                raise FactoryError(
                    ErrorCode.REQUEST_ID_REUSED,
                    f"request id {request.request_id} was used with other contacts; use a new request id",
                )
            return ContactsPresenter(CONTACTS)
        self._snapshots.replace(CONTACTS, _document(request, self._now()))
        self._written[request.request_id] = request.contacts
        return ContactsPresenter(CONTACTS)


def _document(request: SetContactsRequest, now: datetime) -> dict[str, Any]:
    """`contacts.schema.json`: when, by whom, and the whole `may_message` map."""
    return {
        "updated_at": now.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "updated_by": request.agent_id,
        "may_message": {agent: list(members) for agent, members in sorted(request.contacts.items())},
    }
