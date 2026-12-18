import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.observing.models.presenters.observe_presenter import ObservePresenter
from celestia.modules.observing.models.requests.watch_github_request import WatchGitHubRequest
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import PLAN_BRANCH_PREFIX
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.escalation import (
    ESCALATION_LOG,
    ISSUE_CLOSED,
    closed_record,
    escalations_from,
    reply_target,
    silver_escalations,
)
from celestia.shared.domain.rules.github_watch import (
    DM,
    PO,
    USER_ISSUE,
    USER_REPLY,
    USER_REVIEW,
    WATCH,
    cursor,
    inline_comment_item,
    issue_item,
    issues_since,
    last_issue_seen,
    last_seen,
    main_cursor,
    main_moved,
    new_comments,
    new_issues,
    new_reviews,
    plan_cursor,
    plan_reply_item,
    reply_item,
    review_item,
    silver_comment_item,
    silver_cursor,
    silver_last_seen,
    watch_document,
    watch_snapshot,
)
from celestia.shared.domain.rules.inbox import RUNNER, inbox_log
from celestia.shared.domain.rules.pr_grade import SILVER
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.types.github_objects import IssueComment, OpenPull, PullReview
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

GRADES = "grades"
GRADE_PR = "grade.pr"
RUN_STATES = "runs/*/state.jsonl"
# A permanent inline read fault is retried this many times before one health row and a process-wide skip.
INLINE_RETRY_CAP = 3
SHA_CHARS = 12


class WatchGitHubUseCase:
    """`loop`: each new message by the User becomes one `inbox.item` for the Agent that awaits it.

    An Escalation's comment goes to its opener, a Plan PR's to the PO, and a waiting Silver PR's review or
    comment to the DM. The cursor moves after the items are written: a loop that dies between its read and
    its write re-reads the same messages, and each item's request id returns the item it already wrote, so
    nothing is reported twice and nothing is skipped.

    The `main` head moves the same way: a head other than `main_sha` sends one `SyncStagingCommand`, and
    the head is stored in the same step, so a lost loop never sends the same head twice.
    """

    def __init__(
        self,
        github: GitHubApi,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        config: ConfigRepository,
        health: HealthProblemRepository,
        bus: CommandBus,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        *,
        main_branch: MainBranch,
    ) -> None:
        self._github = github
        self._records = records
        self._snapshots = snapshots
        self._config = config
        self._health = health
        self._bus = bus
        self._now = now
        self._main_branch = main_branch
        # In memory per process: the first inline read starts at "now", so an upgrade reports no history.
        self._inline_since: dict[int, datetime] = {}
        self._inline_failures: dict[int, int] = {}
        self._inline_given_up: set[int] = set()

    def execute(self, request: WatchGitHubRequest) -> ObservePresenter:
        now = self._now()
        login = self._login()
        if login is None:
            return ObservePresenter(USER_REPLY)
        stored = watch_snapshot(self._snapshots)
        moved: dict[int, datetime] = {}
        silver: dict[int, datetime] = {}
        plans: dict[int, datetime] = {}
        items: list[Record] = []
        openers: dict[str, str] = {}
        # Before the read: a Silver Escalation whose PR merged or closed is answered already.
        self._close_merged_silver(now)
        read, failure = self._watch_escalations(stored, login, now, moved, items, openers)
        silver_read = self._watch_silver(stored, login, now, silver, items, openers)
        plan_read, plan_failure = self._watch_plans(stored, login, now, plans, items, openers)
        issue_read, issue_failure, issue_cursor = self._watch_issues(stored, login, now, items, openers)
        main = self._main_sha(stored)
        failure = failure or plan_failure or issue_failure
        if failure is not None and read + silver_read + plan_read + issue_read == 0:
            raise failure
        for opener, kind in openers.items():
            self._wake(opener, kind)
        try:
            if main_moved(stored, main):
                self._sync_staging()
        finally:
            # The head is stored whatever the sync answered, so one head gets one sync (AD-7). A store
            # that fails must not replace the error the sync raised.
            try:
                self._save(stored, moved, silver, plans, issue_cursor, main, now)
            except OSError as error:
                logger.warning("the watch cursor did not save: %r", error)
        kind = items[0].fields["item"] if items else USER_REPLY
        return ObservePresenter(kind, tuple(item.id for item in items))

    def _watch_escalations(
        self,
        stored: dict[str, Any] | None,
        login: str,
        now: datetime,
        moved: dict[int, datetime],
        items: list[Record],
        openers: dict[str, str],
    ) -> tuple[int, FactoryError | None]:
        """Every watched Escalation's new User comments, then its state; the count of issues actually read.

        The comments are read before the state, so an answer the User posts and then closes the issue on
        still reaches the inbox (AC 1). A closed issue then writes `escalation.closed` for its opener and
        leaves the cursor, so the watch ends after the last answer.
        """
        seen = cursor(stored)
        read = 0
        failure: FactoryError | None = None
        for escalation in escalations_from(self._records.records(ESCALATION_LOG)):
            if not escalation.is_watched:
                continue
            since = seen.get(escalation.issue)
            try:
                comments = self._github.issue_comments(escalation.issue)
            except FactoryError as error:
                # One unreadable issue never hides the others; if every issue fails, the runner hears it.
                logger.warning("the comments of issue %d did not read: %s", escalation.issue, error.message)
                moved[escalation.issue] = since or escalation.opened_at
                failure = failure or error
                continue
            fresh = new_comments(comments, login, since)
            # An obligation Escalation's answer belongs to its owner; any other runner question to the DM.
            reader = reply_target(escalation.opener, escalation.request_id)
            for comment in fresh:
                item = self._append_item(escalation.issue, comment, reader, now, escalation.request_id)
                if item is None:
                    continue
                items.append(item)
                openers[reader] = USER_REPLY
            moved[escalation.issue] = last_seen(fresh, since or escalation.opened_at)
            try:
                state = self._github.issue_state(escalation.issue)
            except FactoryError as error:
                logger.warning("the state of issue %d did not read: %s", escalation.issue, error.message)
                failure = failure or error
                continue
            read += 1
            if state.upper() == "CLOSED":
                # The User may close the issue by hand: the question is answered nowhere, so the watch ends.
                self._records.append(
                    ESCALATION_LOG,
                    closed_record(
                        escalation,
                        escalation.opener,
                        ISSUE_CLOSED,
                        f"{escalation.opener}:escalation-closed:{escalation.id}:issue",
                        now,
                    ),
                )
                moved.pop(escalation.issue, None)
        return read, failure

    def _close_merged_silver(self, now: datetime) -> None:
        """Close the Silver Escalations of a PR that merged or closed since the last loop (AC 2).

        The merge path closes them itself; this pass is the backstop for a crash between the merge and
        that write. Every issue of the PR's Silver records closes, an earlier superseded one included, so
        the legacy #84/#89 shape leaves no open issue. A read that fails logs and leaves the record open,
        so one unreadable PR stops nothing.
        """
        prs = {
            escalation.pr
            for escalation in escalations_from(self._records.records(ESCALATION_LOG))
            if escalation.escalation_kind == EscalationKind.SILVER_REVIEW
            and escalation.opener == RUNNER
            and escalation.is_watched
            and escalation.pr is not None
        }
        for pr in sorted(prs):
            try:
                state = self._github.read_pr(pr)
            except FactoryError as error:
                logger.warning("the state of PR %d did not read: %s", pr, error.message)
                continue
            if state.merged_at is not None:
                outcome = f"PR {pr} merged at {state.head_sha[:SHA_CHARS]}"
                token = state.head_sha[:SHA_CHARS]
            elif state.state.upper() == "CLOSED":
                outcome, token = f"PR {pr} closed", "closed"
            else:
                continue
            closed_issues: set[int] = set()
            for escalation in silver_escalations(self._records.records(ESCALATION_LOG), pr):
                if escalation.issue not in closed_issues:
                    try:
                        self._github.close_issue(escalation.issue)
                    except FactoryError as error:
                        logger.warning(
                            "issue %d of PR %d did not close: %s", escalation.issue, pr, error.message
                        )
                        continue
                    closed_issues.add(escalation.issue)
                if not escalation.is_watched:
                    continue
                self._records.append(
                    ESCALATION_LOG,
                    closed_record(
                        escalation,
                        RUNNER,
                        outcome,
                        f"runner:silver-closed:{escalation.id}:{token}",
                        now,
                    ),
                )

    def _watch_silver(
        self,
        stored: dict[str, Any] | None,
        login: str,
        now: datetime,
        silver_moved: dict[int, datetime],
        items: list[Record],
        openers: dict[str, str],
    ) -> int:
        """Every parked Silver PR's new User reviews and comments; the count of PRs actually read.

        A waiting Silver PR is a run the DM parked after a Silver grade (`designs/README.md:174`), so the
        run names the PR and no GitHub call finds it: a Story that merged, was claimed or graded again
        leaves the cursor. A PR GitHub will not answer, a closed one or a `404`, keeps its cursor and is
        skipped: one unreadable PR never stops the poll, and the next loop reads it whole.
        """
        waiting = silver_cursor(stored)
        read = 0
        for pr in self._silver_prs():
            since = waiting.get(pr)
            try:
                comments = self._github.pull_comments(pr)
                reviews = self._github.pull_reviews(pr)
            except FactoryError as error:
                logger.warning("the messages of PR %d did not read: %s", pr, error.message)
                # A PR seen for the first time stays out of the cursor, so the next loop reads it whole.
                if since is not None:
                    silver_moved[pr] = since
                continue
            read += 1
            fresh_comments = new_comments(comments, login, since)
            fresh_reviews = new_reviews(reviews, login, since)
            for comment in fresh_comments:
                self._report_silver(silver_comment_item(pr, comment, now), items, openers)
            inline = self._inline(pr, login, now)
            if inline is None:
                # The inline read failed below its retry cap: write no review this pass and hold the
                # cursor at the oldest one, so the next loop retries the words instead of losing them.
                reported: list[PullReview] = []
                skipped = [review.submitted_at for review in fresh_reviews]
            else:
                reported = list(fresh_reviews)
                skipped = []
                for review in fresh_reviews:
                    self._report_silver(review_item(pr, review, now), items, openers)
                for comment in inline:
                    self._report_inline(pr, comment, now, items, openers)
            silver_moved[pr] = (
                min(skipped) if skipped else silver_last_seen(fresh_comments, tuple(reported), since or now)
            )
        return read

    def _silver_prs(self) -> tuple[int, ...]:
        """The PR of every run parked on a Silver grade of that PR; no GitHub call decides it."""
        prs = {
            run.pr
            for run in (
                Run.from_records(self._records.records(path)) for path in self._records.log_paths(RUN_STATES)
            )
            if run.state is RunState.PARKED and run.pr is not None and self._is_silver(run)
        }
        return tuple(sorted(prs))

    def _is_silver(self, run: Run) -> bool:
        """True when the Story's `grades.jsonl` holds a Silver `grade.pr` for the PR the run names."""
        return any(
            record.kind == GRADE_PR
            and record.fields.get("pr") == run.pr
            and record.fields.get("grade") == SILVER
            for record in self._records.records(record_source(GRADES, story_id=run.story_id))
        )

    def _watch_issues(
        self,
        stored: dict[str, Any] | None,
        login: str,
        now: datetime,
        items: list[Record],
        openers: dict[str, str],
    ) -> tuple[int, FactoryError | None, datetime]:
        """Every issue the User filed since the cursor; the count read, a failure, and the next cursor.

        The issues the User filed are the ones the Factory turns into Stories (FR-14). The cursor moves
        to the newest issue the read returned, an issue the watch then ignores included: re-reading it
        every loop would only repeat the same filter. A failed list keeps the cursor, so the next loop
        reads the same window whole.
        """
        since = issues_since(stored, now)
        try:
            issues = self._github.user_issues(login)
        except FactoryError as error:
            logger.warning("the issues of the User did not read: %s", error.message)
            return 0, error, since
        for issue in new_issues(issues, since):
            item = issue_item(issue, now)
            # A cursor at the issue's whole second lists it again; the item's request id finds the
            # first write, so an edited title or body is no conflict (CF104) and no second item.
            if self._records.find_by_request_id(inbox_log(DM), item.request_id) is not None:
                continue
            written = self._records.append(inbox_log(DM), item)
            if written.id != item.id:
                continue
            items.append(written)
            openers[DM] = USER_ISSUE
        return len(issues), None, last_issue_seen(issues, since)

    def _watch_plans(
        self,
        stored: dict[str, Any] | None,
        login: str,
        now: datetime,
        plan_moved: dict[int, datetime],
        items: list[Record],
        openers: dict[str, str],
    ) -> tuple[int, FactoryError | None]:
        """Every open Plan PR's new User comments, and the cursor of each PR still open.

        No event says a Plan PR opened, so the loop lists the open PRs each time: a PR it has never seen
        joins the cursor, and one that merged or closed leaves it. A failed list keeps every cursor, so a
        lost loop re-reads rather than forgets.
        """
        plans = plan_cursor(stored)
        try:
            open_pulls = self._github.open_pulls()
        except FactoryError as error:
            logger.warning("the open pull requests did not read: %s", error.message)
            plan_moved.update(plans)
            return 0, error
        read = 0
        failure: FactoryError | None = None
        for pull in open_pulls:
            if not pull.branch.startswith(PLAN_BRANCH_PREFIX):
                continue
            since = plans.get(pull.number)
            try:
                comments = self._github.pull_comments(pull.number)
            except FactoryError as error:
                logger.warning("the comments of PR %d did not read: %s", pull.number, error.message)
                # A PR seen for the first time stays out of the cursor, so the next loop reads it from the start.
                if since is not None:
                    plan_moved[pull.number] = since
                failure = failure or error
                continue
            read += 1
            fresh = new_comments(comments, login, since)
            for comment in fresh:
                item = self._append_plan_item(pull, comment, now)
                if item is None:
                    continue
                items.append(item)
                openers[PO] = USER_REPLY
            plan_moved[pull.number] = last_seen(fresh, since or now)
        return read, failure

    def _sync_staging(self) -> None:
        """Send the one sync this head gets; a `CF609` is the DM's health problem, never this loop's retry."""
        try:
            self._bus.execute(SyncStagingCommand())
        except FactoryError as error:
            if error.error_code is not ErrorCode.STAGING_CONFLICT:
                raise
            logger.warning("%s does not merge into staging: %s", self._main_branch, error.message)

    def _login(self) -> str | None:
        """The User's GitHub login; a config that does not load reports it and watches nothing."""
        try:
            return self._config.load().factory.user_github_login
        except FactoryError as error:
            logger.warning("the GitHub watch did not run: %s", error.message)
            return None

    def _main_sha(self, stored: dict[str, Any] | None) -> str:
        """The head of `main`, read every loop; a refused read keeps the head the document already holds.

        A document without a cursor is valid on the first run: the loop reads the head and stores it.
        """
        try:
            return self._github.main_sha(self._main_branch)
        except FactoryError as error:
            logger.warning("the head of %s did not read: %s", self._main_branch, error.message)
            kept = main_cursor(stored)
            if kept is None:
                raise
            return kept

    def _append_item(
        self,
        issue: int,
        comment: IssueComment,
        opener: str,
        now: datetime,
        request_id: str = "",
    ) -> Record | None:
        """Write the opener's item; None when this call wrote nothing new, so a retry rings nobody twice.

        The first item for a comment wins, even when the User edited the body since: the item is the
        pointer plus the words at first read, and `ref` opens the current text. Without this guard the
        cursor at the comment's whole second re-lists it, the changed `text` answers `CF104`, and the
        raise stops the whole watch before the cursor moves.
        """
        item = reply_item(issue, comment, opener, now, request_id)
        if self._records.find_by_request_id(inbox_log(opener), item.request_id) is not None:
            return None
        written = self._records.append(inbox_log(opener), item)
        return written if written.id == item.id else None

    def _append_plan_item(self, pull: OpenPull, comment: IssueComment, now: datetime) -> Record | None:
        """Write the PO's item for one Plan PR comment; None when it was already written.

        The guard is `_append_item`'s: an edited body is no second question, and the first item stands.
        """
        item = plan_reply_item(pull.number, comment, now)
        if self._records.find_by_request_id(inbox_log(PO), item.request_id) is not None:
            return None
        written = self._records.append(inbox_log(PO), item)
        return written if written.id == item.id else None

    def _report_silver(self, item: Record, items: list[Record], openers: dict[str, str]) -> None:
        """Write the DM's `user-review` item; a retry that wrote nothing new rings nobody a second time.

        The guard is `_append_item`'s: an edited review body is no second answer, and the first item
        stands.
        """
        if self._records.find_by_request_id(inbox_log(DM), item.request_id) is not None:
            return
        written = self._records.append(inbox_log(DM), item)
        if written.id != item.id:
            return
        items.append(written)
        openers[DM] = USER_REVIEW

    def _report_inline(
        self, pr: int, comment: IssueComment, now: datetime, items: list[Record], openers: dict[str, str]
    ) -> None:
        """Write one item for an inline comment the DM has not seen; the comment id keeps a re-read quiet."""
        if not comment.body.strip():
            return
        item = inline_comment_item(pr, comment.id, comment.body, comment.url, now)
        self._report_silver(item, items, openers)

    def _inline(self, pr: int, login: str, now: datetime) -> tuple[IssueComment, ...] | None:
        """The PR's inline comments the User wrote since this watch first read the PR, or None on a fault.

        The cursor starts at "now" on the first read, so an upgrade reports no historical comment. One
        read covers the whole PR, and a failed read answers None until `INLINE_RETRY_CAP`; after the cap
        one health row is opened and the read is skipped for the rest of the process, so a permanent
        fault cannot cost a GitHub call every loop.
        """
        if pr in self._inline_given_up:
            return ()
        since = self._inline_since.setdefault(pr, now)
        try:
            found = self._github.pull_inline_comments(pr)
        except (FactoryError, ValueError) as error:
            failures = self._inline_failures.get(pr, 0) + 1
            self._inline_failures[pr] = failures
            logger.warning("the inline comments of PR %d did not read: %r", pr, error)
            if failures < INLINE_RETRY_CAP:
                return None
            self._inline_given_up.add(pr)
            self._health.add(
                f"github-inline:{pr}",
                f"PR {pr}: the inline review comments could not be read after {failures} tries; "
                "the watch continues without them",
                now,
            )
            return ()
        self._inline_failures.pop(pr, None)
        wanted = login.casefold()
        fresh = tuple(
            comment
            for comment in found
            if comment.author.casefold() == wanted and comment.created_at >= since
        )
        if fresh:
            self._inline_since[pr] = max(comment.created_at for comment in fresh)
        return fresh

    def _save(
        self,
        stored: dict[str, Any] | None,
        seen: dict[int, datetime],
        silver: dict[int, datetime],
        plans: dict[int, datetime],
        issue_cursor: datetime,
        main: str,
        now: datetime,
    ) -> None:
        """Replace the cursor when it moved; a new version every loop would fill `.factory/archive/`."""
        document = watch_document(seen, silver, plans, issue_cursor, main, now)
        if stored is not None and _without_updated_at(stored) == _without_updated_at(document):
            return
        self._snapshots.replace(WATCH, document)

    def _wake(self, opener: str, kind: str) -> None:
        """Ring one opener after its items are written; one failed wake never stops the others."""
        try:
            self._bus.execute(WakeAgentCommand(opener, kind))
        except Exception as error:  # noqa: BLE001 -- the items are written; the tick rings again (D16)
            logger.warning("%s: the %s wake failed: %r", opener, kind, error)


def _without_updated_at(document: dict[str, Any]) -> dict[str, Any]:
    return {name: value for name, value in document.items() if name != "updated_at"}
