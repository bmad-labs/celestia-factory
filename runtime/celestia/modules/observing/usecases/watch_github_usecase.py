import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celestia.modules.observing.models.presenters.observe_presenter import ObservePresenter
from celestia.modules.observing.models.requests.watch_github_request import WatchGitHubRequest
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.escalation import ESCALATION_LOG, escalations_from
from celestia.shared.domain.rules.github_watch import (
    USER_REPLY,
    WATCH,
    cursor,
    issues_since,
    last_seen,
    new_comments,
    reply_item,
    watch_document,
)
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.github_objects import IssueComment
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)


class WatchGitHubUseCase:
    """`loop`: each new comment by the User on an open Escalation becomes one `user-reply` item (D21).

    The opener gets the item and is rung, so it can record the answer. The cursor moves after the items are
    written: a loop that dies between its read and its write re-reads the same comments, and each item's
    request id returns the item it already wrote, so nothing is reported twice and nothing is skipped.
    """

    def __init__(
        self,
        github: GitHubApi,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        config: ConfigRepository,
        bus: CommandBus,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._github = github
        self._records = records
        self._snapshots = snapshots
        self._config = config
        self._bus = bus
        self._now = now

    def execute(self, request: WatchGitHubRequest) -> ObservePresenter:
        now = self._now()
        login = self._login()
        if login is None:
            return ObservePresenter(USER_REPLY)
        stored = self._snapshots.read(WATCH)
        seen = cursor(stored)
        moved: dict[int, datetime] = {}
        items: list[str] = []
        openers: dict[str, None] = {}
        read = 0
        failure: FactoryError | None = None
        for escalation in escalations_from(self._records.records(ESCALATION_LOG)):
            if not escalation.is_open:
                continue
            since = seen.get(escalation.issue)
            try:
                comments = self._github.issue_comments(escalation.issue)
            except FactoryError as error:
                # One unreadable issue never hides the others; if every issue fails, the runner hears it.
                logger.warning("the comments of issue %d did not read: %s", escalation.issue, error.message)
                failure = failure or error
                moved[escalation.issue] = since or escalation.opened_at
                continue
            read += 1
            fresh = new_comments(comments, login, since)
            for comment in fresh:
                item = self._append_item(escalation.issue, comment, escalation.opener, now)
                if item is None:
                    continue
                items.append(item.id)
                openers[escalation.opener] = None
            moved[escalation.issue] = last_seen(fresh, since or escalation.opened_at)
        if failure is not None and not read:
            raise failure
        self._save(stored, moved, now)
        for opener in openers:
            self._wake(opener)
        return ObservePresenter(USER_REPLY, tuple(items))

    def _login(self) -> str | None:
        """The User's GitHub login; a config that does not load reports it and watches nothing."""
        try:
            return self._config.load().factory.user_github_login
        except FactoryError as error:
            logger.warning("the GitHub watch did not run: %s", error.message)
            return None

    def _append_item(self, issue: int, comment: IssueComment, opener: str, now: datetime) -> Record | None:
        """Write the opener's item; None when this call wrote nothing new, so a retry rings nobody twice."""
        item = reply_item(issue, comment, opener, now)
        written = self._records.append(inbox_log(opener), item)
        return written if written.id == item.id else None

    def _save(self, stored: dict[str, Any] | None, seen: dict[int, datetime], now: datetime) -> None:
        """Replace the cursor when it moved; a new version every loop would fill `.factory/archive/`."""
        document = watch_document(seen, issues_since(stored, now), now)
        if stored is not None and _without_updated_at(stored) == _without_updated_at(document):
            return
        self._snapshots.replace(WATCH, document)

    def _wake(self, opener: str) -> None:
        """Ring one opener after its items are written; one failed wake never stops the others."""
        try:
            self._bus.execute(WakeAgentCommand(opener, USER_REPLY))
        except Exception as error:  # noqa: BLE001 -- the items are written; the tick rings again (D16)
            logger.warning("%s: the user-reply wake failed: %r", opener, error)


def _without_updated_at(document: dict[str, Any]) -> dict[str, Any]:
    return {name: value for name, value in document.items() if name != "updated_at"}
