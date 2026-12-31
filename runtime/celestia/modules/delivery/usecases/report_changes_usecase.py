import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.change_issue import (
    CHANGE_ISSUES,
    ChangeIssue,
    issues_document,
    issues_from,
)
from celestia.shared.domain.rules.github_watch import USER_REPLY, last_seen, new_comments, reply_item
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.github_objects import IssueComment, NewIssue
from celestia.utils.factory_error import FactoryError

DIRECTOR = Role.OPERATIONS_DIRECTOR.value
CLOSED = "CLOSED"

logger = logging.getLogger(__name__)


class ReportChangesUseCase:
    """`loop`: the issue `Blueprint Changed — <date>` shows every change merged without the User,
    and every Blueprint Change PR the User merged (D32).

    The rows live in `change-issues.json`, so a GitHub failure loses none: the next loop writes the whole
    body again. The User's comments go to the Operations Director. A closed issue takes no more rows; rows
    it never showed go to a new issue.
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

    def execute(self) -> None:
        issues = issues_from(self._snapshots.read(CHANGE_ISSUES))
        if not issues:
            return
        login = self._config.load().factory.user_github_login
        failure: FactoryError | None = None
        kept: list[ChangeIssue] = []
        for issue in issues:
            if issue.is_posted and issue.is_old(self._now()):
                continue
            try:
                current = self._watch(issue, login)
                kept += [self._post(current, login)] if current is not None else []
            except FactoryError as error:
                # One unreadable issue never hides the others; the timer hears it after the save.
                logger.warning("the changes of %s were not reported: %s", issue.date, error.message)
                failure = failure or error
                kept.append(issue)
        if tuple(kept) != issues:
            self._snapshots.replace(CHANGE_ISSUES, issues_document(kept))
        if failure is not None:
            raise failure

    def _watch(self, issue: ChangeIssue, login: str) -> ChangeIssue | None:
        """The issue after its new comments; what is left of it, or None, once the User closed it.

        The comments are read before the state, so a last word before the close still arrives.
        """
        if issue.issue is None:
            return issue
        fresh = new_comments(self._github.issue_comments(issue.issue), login, issue.seen_until)
        for comment in fresh:
            self._pass_on(issue.issue, comment)
        if self._github.issue_state(issue.issue).upper() == CLOSED:
            return issue.after_close()
        return replace(issue, seen_until=last_seen(fresh, issue.seen_until))

    def _post(self, issue: ChangeIssue, login: str) -> ChangeIssue:
        if issue.is_posted:
            return issue
        number = issue.issue
        if number is None:
            # An open call whose answer was lost left an issue behind; its key finds it.
            found = self._github.find_issue(issue.key)
            if found is None:
                opened = self._github.open_issue(NewIssue(issue.title, issue.body, assignee=login))
                return replace(issue, issue=opened.number, posted=len(issue.changes))
            number = found.number
        self._github.edit_issue(number, issue.body)
        return replace(issue, issue=number, posted=len(issue.changes))

    def _pass_on(self, issue: int, comment: IssueComment) -> None:
        item = reply_item(issue, comment, DIRECTOR, self._now())
        if self._records.find_by_request_id(inbox_log(DIRECTOR), item.request_id) is not None:
            return
        self._records.append(inbox_log(DIRECTOR), item)
        try:
            self._bus.execute(WakeAgentCommand(DIRECTOR, USER_REPLY))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the user-reply wake failed: %r", DIRECTOR, error)
