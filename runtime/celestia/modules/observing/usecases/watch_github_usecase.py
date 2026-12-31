import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any

from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.observing.models.presenters.observe_presenter import ObservePresenter
from celestia.modules.observing.models.requests.watch_github_request import WatchGitHubRequest
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import PLAN_BRANCH_PREFIX, SETUP_BRANCH_PREFIX, STAGING_BRANCH
from celestia.shared.domain.constants.labels import MANUAL_LABEL
from celestia.shared.domain.entities.config import FactorySettings
from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.blueprint_grade import blueprint_grade
from celestia.shared.domain.rules.blueprint_review import review_at
from celestia.shared.domain.rules.change_issue import CHANGE_ISSUES, add_changes, issues_from, merged_change
from celestia.shared.domain.rules.decision import DECISIONS_LOG, SILVER_SUBJECT
from celestia.shared.domain.rules.escalation import (
    ESCALATION_LOG,
    ISSUE_CLOSED,
    NO_APPROVAL_NEEDED,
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
    WATCH,
    blueprint_prs,
    cursor,
    inline_comment_item,
    issue_item,
    issues_since,
    last_issue_seen,
    last_seen,
    main_cursor,
    main_moved,
    message_request_ids,
    new_comments,
    new_issues,
    new_reviews,
    plan_cursor,
    plan_reply_item,
    pr_inline_reply_item,
    pr_reply_item,
    pr_review_reply_item,
    reply_item,
    review_item,
    silver_comment_item,
    silver_cursor,
    silver_last_seen,
    watch_document,
    watch_snapshot,
)
from celestia.shared.domain.rules.github_writes import (
    label_category,
    needs_category_label,
    needs_manual_label,
    outside_action_key,
    question_waits,
)
from celestia.shared.domain.rules.inbox import NOTICE, RUNNER, inbox_log, notice, summary
from celestia.shared.domain.rules.pr_grade import BRONZE, GOLD, SILVER, user_approves
from celestia.shared.domain.rules.protected_path import BLUEPRINT_BRANCH, user_only_path
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.types.github_objects import IssueComment, OpenPull, PullRequestState, PullReview
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

GRADES = "grades"
GRADE_PR = "grade.pr"
RUN_STATES = "runs/*/state.jsonl"
# A permanent inline read fault is retried this many times before one health row and a process-wide skip.
INLINE_RETRY_CAP = 3
SHA_CHARS = 12
# What `gh issue view <pr> --json state` answers for a PR that waits for no answer.
ENDED_STATES = ("CLOSED", "MERGED")


class WatchGitHubUseCase:
    """`loop`: each new message by the User becomes one `inbox.item` for the Agent that awaits it.

    An Escalation's answer goes to its opener, a Plan PR's to the PO, and a waiting Silver PR's review or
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
        layout: ProductLayout,
    ) -> None:
        self._github = github
        self._records = records
        self._snapshots = snapshots
        self._config = config
        self._health = health
        self._bus = bus
        self._now = now
        self._main_branch = main_branch
        self._layout = layout
        # In memory per process: the first inline read starts at "now", so an upgrade reports no history.
        self._inline_since: dict[int, datetime] = {}
        self._inline_failures: dict[int, int] = {}
        self._inline_given_up: set[int] = set()
        self._lines_failures: dict[str, int] = {}

    def execute(self, request: WatchGitHubRequest) -> ObservePresenter:
        now = self._now()
        login = self._login()
        if login is None:
            return ObservePresenter(USER_REPLY)
        stored = watch_snapshot(self._snapshots)
        moved: dict[int, datetime] = {}
        silver: dict[int, datetime] = {}
        plans: dict[int, datetime] = {}
        blueprints = self._unreported_blueprints(stored)
        items: list[Record] = []
        openers: dict[str, str] = {}
        # Before the read: a Silver Escalation whose PR merged or closed is answered already.
        self._close_merged_silver(login, now)
        read, failure = self._watch_escalations(stored, login, now, moved, items, openers)
        silver_prs = self._silver_prs()
        pr_read, pr_failure = self._watch_pr_questions(stored, login, now, moved, silver_prs, items, openers)
        silver_read = self._watch_silver(stored, login, now, silver_prs, silver, items, openers)
        plan_read, plan_failure = self._watch_plans(stored, login, now, plans, blueprints, items, openers)
        issue_read, issue_failure, issue_cursor = self._watch_issues(stored, login, now, items, openers)
        main = self._main_sha(stored)
        failure = failure or pr_failure or plan_failure or issue_failure
        if failure is not None and read + pr_read + silver_read + plan_read + issue_read == 0:
            self._save_blueprints(stored, blueprints)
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
                self._save(stored, moved, silver, plans, blueprints, issue_cursor, main, now)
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
        """The new User comments of every Escalation issue, then its state; the count of issues actually read.

        The comments are read before the state, so an answer the User posts and then closes the issue on
        still reaches the inbox (AC 1). A closed issue then writes `escalation.closed` for its opener and
        leaves the cursor, so the watch ends after the last answer.
        """
        seen = cursor(stored)
        read = 0
        failure: FactoryError | None = None
        for escalation in escalations_from(self._records.records(ESCALATION_LOG)):
            if not escalation.is_watched or escalation.on_pr:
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

    def _watch_pr_questions(
        self,
        stored: dict[str, Any] | None,
        login: str,
        now: datetime,
        moved: dict[int, datetime],
        silver_prs: tuple[int, ...],
        items: list[Record],
        openers: dict[str, str],
    ) -> tuple[int, FactoryError | None]:
        """The User's new comments and reviews on every PR that holds an Escalation, then the PR's state.

        Each Agent whose question waits gets a message once; with none waiting, the last one that asked does.
        A PR has a history, so an Agent hears nothing from before its own first question there. Its closed
        questions count for that time: the User may answer a Silver question just before a new grade
        replaces it. `_watch_silver` owns
        the Delivery Manager's half of a parked Silver PR. The messages are read before the state, so an
        answer reaches the inbox even when the User then merges the PR, which ends its questions.
        """
        questions: dict[int, list[Escalation]] = {}
        asked_by: dict[tuple[int, str], list[Escalation]] = {}
        for escalation in escalations_from(self._records.records(ESCALATION_LOG)):
            if not escalation.on_pr:
                continue
            asker = (escalation.issue, reply_target(escalation.opener, escalation.request_id))
            asked_by.setdefault(asker, []).append(escalation)
            if escalation.is_watched:
                questions.setdefault(escalation.issue, []).append(escalation)
        seen = cursor(stored)
        read = 0
        failure: FactoryError | None = None
        for pr, asked in questions.items():
            waiting = [escalation for escalation in asked if escalation.is_open] or asked[-1:]
            readers = {reply_target(escalation.opener, escalation.request_id) for escalation in waiting}
            # A PR that did not read yet stays out of the cursor, so the next loop reads it from the start.
            since = seen.get(pr)
            if since is not None:
                moved[pr] = since
            elsewhere = {DM} & readers if pr in silver_prs else set()
            try:
                if readers - elsewhere:
                    newest = self._report_pr_messages(
                        pr,
                        login,
                        since,
                        [question for (at, _), found in asked_by.items() if at == pr for question in found],
                        {reader: asked_by[pr, reader] for reader in readers - elsewhere},
                        {
                            reader: [
                                escalation
                                for escalation in waiting
                                if reply_target(escalation.opener, escalation.request_id) == reader
                            ]
                            for reader in readers - elsewhere
                        },
                        now,
                        items,
                        openers,
                    )
                    # The other half may still miss a message; the item's request id keeps a re-read quiet.
                    if not elsewhere:
                        moved[pr] = newest
                state = self._github.issue_state(pr).upper()
            except FactoryError as error:
                logger.warning("the question on PR %d did not read: %s", pr, error.message)
                failure = failure or error
                continue
            read += 1
            if state not in ENDED_STATES:
                continue
            for escalation in asked:
                self._records.append(
                    ESCALATION_LOG,
                    closed_record(
                        escalation,
                        escalation.opener,
                        f"PR {pr} {state.lower()}",
                        f"{escalation.opener}:escalation-closed:{escalation.id}:pr",
                        now,
                    ),
                )
            moved.pop(pr, None)
        return read, failure

    def _report_pr_messages(
        self,
        pr: int,
        login: str,
        since: datetime | None,
        asked: Sequence[Escalation],
        readers: dict[str, list[Escalation]],
        waiting: dict[str, list[Escalation]],
        now: datetime,
        items: list[Record],
        openers: dict[str, str],
    ) -> datetime:
        """Write each reader's `user-reply` for the new comments and reviews; the time of the newest one.

        `asked` holds the questions of every Agent on the PR. With no cursor the read starts at the first of
        them: the new cursor must not pass words for an Agent that this loop does not read, such as the
        Delivery Manager of a parked Story.
        `readers` maps each Agent to its questions on the PR, and `waiting` to those that wait now. Nothing
        from before the first of them counts. The summary of words from before the newest question of that
        Agent names this question, so an old answer does not look like the answer to a new approval question.
        A comment on a code line counts from the time its review was sent. It reaches only an Agent whose
        question waited then.
        When the lines of a review do not read, the error comes after all items, so the cursor stays and the
        next loop reads them again.
        """
        thread = self._github.pull_comments(pr)
        first = {reader: _first_asked(pr, questions, thread) for reader, questions in readers.items()}
        since = since or _first_asked(pr, asked, thread)
        comments = new_comments(thread, login, since)
        reviews = new_reviews(self._github.pull_reviews(pr), login, since)
        lines: dict[str, tuple[tuple[int, str], ...]] = {}
        failure: FactoryError | None = None
        for review in reviews:
            try:
                lines[review.id] = self._review_lines(pr, review, now)
            except FactoryError as error:
                failure = error
        for reader, asked_at in sorted(first.items()):
            waits_since = _first_asked(pr, waiting[reader], thread)
            before = self._older_than_question(pr, reader, thread)
            replies = [
                *(
                    pr_reply_item(pr, comment, reader, now, before(comment.created_at))
                    for comment in comments
                    if comment.created_at >= asked_at
                ),
                *(
                    pr_review_reply_item(pr, review, reader, now, before(review.submitted_at))
                    for review in reviews
                    if review.submitted_at >= asked_at
                ),
                *(
                    pr_inline_reply_item(
                        pr, review, comment_id, body, reader, now, before(review.submitted_at)
                    )
                    for review in reviews
                    if review.submitted_at >= waits_since
                    for comment_id, body in lines.get(review.id, ())
                ),
            ]
            for item in replies:
                self._report(reader, item, items, openers)
        if failure is not None:
            raise failure
        return silver_last_seen(comments, reviews, since)

    def _older_than_question(
        self, pr: int, reader: str, thread: Sequence[IssueComment]
    ) -> Callable[[datetime | None], Escalation | None]:
        """For a time of the User's words: the newest question of `reader` on the PR when it was asked later.

        An answered question counts too, because old words can be read after its answer. The question's own
        comment gives its time: a record that a retry wrote is younger than the question the User answered.
        Words with no known time are not older.
        """
        questions = [
            escalation
            for escalation in escalations_from(self._records.records(ESCALATION_LOG))
            if escalation.on_pr
            and escalation.pr == pr
            and escalation.is_watched
            and reply_target(escalation.opener, escalation.request_id) == reader
        ]
        if not questions:
            return lambda moment: None
        # Two questions in one edited comment share its time, so the record decides between them.
        newest = max(questions, key=lambda question: (_asked_at(pr, question, thread), question.opened_at))
        asked_at = _asked_at(pr, newest, thread)
        return lambda moment: newest if moment is not None and moment < asked_at else None

    def _review_lines(self, pr: int, review: PullReview, now: datetime) -> tuple[tuple[int, str], ...]:
        """The id and the words of each comment the review holds on a code line.

        A failed read raises until this review reaches `INLINE_RETRY_CAP`; after the cap one health row is
        opened and the read is skipped for the rest of the process, so a permanent fault cannot hold the
        questions of the PR forever.
        """
        if review.numeric_id is None or self._lines_failures.get(review.id, 0) >= INLINE_RETRY_CAP:
            return ()
        try:
            found = self._github.review_comments(pr, review.numeric_id)
        except (FactoryError, ValueError) as error:
            failures = self._lines_failures.get(review.id, 0) + 1
            self._lines_failures[review.id] = failures
            logger.warning("the inline comments of a review of PR %d did not read: %r", pr, error)
            if failures >= INLINE_RETRY_CAP:
                self._health.add(
                    f"github-inline:{pr}",
                    f"PR {pr}: the inline comments of a review could not be read after {failures} tries; "
                    "the watch continues without them",
                    now,
                )
                return ()
            if isinstance(error, FactoryError):
                raise
            raise FactoryError(
                ErrorCode.GITHUB_REJECTED, f"PR {pr}: the inline comments of a review did not read"
            ) from None
        self._lines_failures.pop(review.id, None)
        return tuple(
            (comment_id, body) for comment_id, _, _, body in found if comment_id is not None and body.strip()
        )

    def _close_merged_silver(self, login: str, now: datetime) -> None:
        """Close the Silver Escalations of a PR that merged or closed since the last loop (AC 2).

        The merge path closes them itself; this pass is the backstop for a crash between the merge and
        that write. A question on the PR closes its record only. Every issue of the PR's Silver records
        closes, an earlier superseded one included, so the legacy #84/#89 shape leaves no open issue. A read
        that fails logs and leaves the record open, so one unreadable PR stops nothing.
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
                self._end_needless_question(state, login, now)
                continue
            closed_issues: set[int] = set()
            for escalation in silver_escalations(self._records.records(ESCALATION_LOG), pr):
                if not escalation.on_pr and escalation.issue not in closed_issues:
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
        silver_prs: tuple[int, ...],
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
        for pr in silver_prs:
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
            before = self._older_than_question(pr, DM, comments)
            for comment in fresh_comments:
                item = silver_comment_item(pr, comment, now, before(comment.created_at))
                self._report(DM, item, items, openers)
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
                    item = review_item(pr, review, now, before(review.submitted_at))
                    self._report(DM, item, items, openers)
                sent = {review.numeric_id: review.submitted_at for review in reviews}
                for comment in inline:
                    # A review that is not in the list was sent after the list was read, at no known time.
                    held = comment.review_id is not None
                    moment = sent.get(comment.review_id) if held else comment.created_at
                    self._report_inline(pr, comment, now, items, openers, before(moment))
            silver_moved[pr] = (
                min(skipped) if skipped else silver_last_seen(fresh_comments, tuple(reported), since or now)
            )
        return read

    def _end_needless_question(self, state: PullRequestState, login: str, now: datetime) -> None:
        """Close the approval question of an open Story PR when a changed key lets the Factory approve it.

        The Delivery Manager hears it when the Story still waits at the graded head. A question stays when
        the User wrote on the PR after it, or a decision names its SHA: those words count.
        """
        if state.base_branch != STAGING_BRANCH:
            return
        settings = self._config.load().factory
        for escalation in silver_escalations(self._records.records(ESCALATION_LOG), state.number):
            if not escalation.is_watched or escalation.answer is not None or escalation.story_id is None:
                continue
            grade = next(
                (
                    str(record.fields.get("grade"))
                    for record in self._records.records(record_source(GRADES, story_id=escalation.story_id))
                    if record.kind == GRADE_PR
                    and (record.fields.get("pr"), record.fields.get("sha")) == (state.number, escalation.sha)
                ),
                None,
            )
            if grade not in (GOLD, SILVER) or user_approves(grade, settings):
                continue
            decided = any(
                record.fields.get("subject") == SILVER_SUBJECT
                and (record.fields.get("pr"), record.fields.get("sha")) == (state.number, escalation.sha)
                for record in self._records.records(DECISIONS_LOG)
            )
            if decided or self._user_wrote(state.number, login, escalation):
                continue
            run = Run.from_records(
                self._records.records(record_source("run-state", story_id=escalation.story_id))
            )
            waits = state.head_sha == escalation.sha and run.state in (RunState.GRADING, RunState.PARKED)
            if waits:
                # Before the close: a crash between the two repeats this pass, and the key keeps one notice.
                line = f"PR {state.number} needs no approval of the User any more; ask for its merge"
                self._records.append(
                    inbox_log(DM),
                    notice(DM, f"{RUNNER}:no-approval:{escalation.id}", escalation.id, summary(line), now),
                )
            self._records.append(
                ESCALATION_LOG,
                closed_record(
                    escalation,
                    RUNNER,
                    NO_APPROVAL_NEEDED,
                    f"{RUNNER}:silver-closed:{escalation.id}:needless",
                    now,
                ),
            )
            if waits:
                self._wake(DM, NOTICE)

    def _user_wrote(self, pr: int, login: str, question: Escalation) -> bool:
        """Whether the User wrote on the PR since the question; a read that fails answers yes, so it stays."""
        try:
            thread = self._github.pull_comments(pr)
            since = _first_asked(pr, (question,), thread)
            return bool(
                new_comments(thread, login, since) or new_reviews(self._github.pull_reviews(pr), login, since)
            )
        except FactoryError as error:
            logger.warning("the messages of PR %d did not read: %s", pr, error.message)
            return True

    def _silver_prs(self) -> tuple[int, ...]:
        """The PR of every run parked on a Silver grade, or on an approval question; no GitHub call decides it."""
        asked = {
            escalation.pr
            for escalation in escalations_from(self._records.records(ESCALATION_LOG))
            if escalation.escalation_kind == EscalationKind.SILVER_REVIEW and escalation.opener == RUNNER
        }
        prs = {
            run.pr
            for run in (
                Run.from_records(self._records.records(path)) for path in self._records.log_paths(RUN_STATES)
            )
            if run.state is RunState.PARKED
            and run.pr is not None
            and (run.pr in asked or self._is_silver(run))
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
        blueprints: set[int],
        items: list[Record],
        openers: dict[str, str],
    ) -> tuple[int, FactoryError | None]:
        """Every open Plan PR's new User comments, and the cursor of each PR still open.

        No event says a Plan PR opened, so the loop lists the open PRs each time: a PR it has never seen
        joins the cursor, and one that merged or closed leaves it. A failed list keeps every cursor, so a
        lost loop re-reads rather than forgets. `blueprints` holds the open Blueprint Change PRs the same way.
        """
        plans = plan_cursor(stored)
        try:
            open_pulls = self._github.open_pulls()
        except FactoryError as error:
            logger.warning("the open pull requests did not read: %s", error.message)
            plan_moved.update(plans)
            return 0, error
        for pull in open_pulls:
            # One refusal ends the round: a missing right would else cost one slow write per PR in each loop.
            if needs_category_label(pull) and not label_category(self._github, pull.number, pull.branch):
                break
        self._report_merged_blueprints(open_pulls, blueprints)
        blueprint_waits = self._grade_blueprint_changes(open_pulls)
        self._label_manual(open_pulls, blueprint_waits, login)
        self._release_user(open_pulls, blueprint_waits, login)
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

    def _report_merged_blueprints(self, pulls: tuple[OpenPull, ...], blueprints: set[int]) -> None:
        """One row in the issue of its day for each Blueprint Change PR that merged since the last loop.

        The merge of the Factory writes its own row, and then this pass has nothing to add. `blueprints`
        changes in place: a PR leaves it once it closed or got its row. One that did not read stays, and so
        does one that is still open, because the open list has a limit.
        """
        open_now = {pull.number for pull in pulls if self._is_blueprint_change(pull)}
        gone = sorted(blueprints - open_now)
        blueprints |= open_now
        for number in gone:
            try:
                state = self._github.read_pr(number)
                if state.state.upper() == "OPEN":
                    continue
                if state.merged_at is not None:
                    review = review_at(self._snapshots, number, state.head_sha)
                    change = merged_change(number, state.title, state.merged_at, review)
                    add_changes(self._snapshots, (change,), datetime.fromisoformat(state.merged_at))
            except (FactoryError, OSError, ValueError) as error:
                logger.warning("the merge of PR %d is not reported yet: %s", number, error)
                continue
            blueprints.discard(number)

    def _unreported_blueprints(self, stored: dict[str, Any] | None) -> set[int]:
        """The Blueprint Change PRs of the last loop that have no row yet.

        This stands before every GitHub read: a row leaves the file when the User closes its issue, and a PR
        that is still in the watch then would get a second one.
        """
        blueprints = blueprint_prs(stored)
        if not blueprints:
            return blueprints
        issues = issues_from(self._snapshots.read(CHANGE_ISSUES))
        return blueprints - {change.pr for issue in issues for change in issue.changes}

    def _is_blueprint_change(self, pull: OpenPull) -> bool:
        return (
            pull.by_factory
            and pull.branch.startswith(BLUEPRINT_BRANCH)
            and pull.base == self._main_branch.name
        )

    def _grade_blueprint_changes(self, pulls: tuple[OpenPull, ...]) -> dict[int, bool]:
        """Show the grade of each open Blueprint Change PR as its one grade label.

        The answer says by PR number whether the User merges it: the key of its grade says so, or it changes
        a path AD-9 keeps for the User.

        The files are read in every loop, because a new commit can change the grade. A PR whose files or
        review did not read has no entry; that read and a refused label are tried again on the next loop.
        """
        waits: dict[int, bool] = {}
        for pull in pulls:
            if not self._is_blueprint_change(pull):
                continue
            try:
                paths = self._github.pull_paths(pull.number)
                review = review_at(self._snapshots, pull.number, pull.head_sha)
                grade = blueprint_grade(paths, self._layout, review)
                kept = user_only_path(pull.branch, paths) is not None
                waits[pull.number] = kept or user_approves(grade, self._config.load().factory)
                if {label.casefold() for label in pull.labels} & {GOLD, SILVER, BRONZE} != {grade}:
                    self._github.set_grade_label(pull.number, grade)
            except (FactoryError, OSError, ValueError) as error:
                logger.warning("PR %d did not get its grade label: %s", pull.number, error)
        return waits

    def _label_manual(
        self, pulls: tuple[OpenPull, ...], blueprint_waits: dict[int, bool], login: str
    ) -> None:
        """Mark each PR that only the User can merge; a refused call is tried again on the next loop."""
        waiting = [pull for pull in pulls if needs_manual_label(pull, self._main_branch)]
        if not waiting:
            return
        settings = self._config.load().factory
        for pull in waiting:
            try:
                if not self._waits_for_user(pull, blueprint_waits, settings):
                    continue
                if pull.branch.startswith(BLUEPRINT_BRANCH):
                    # It opened with no assignee, because the grade was not known. The label comes last: a
                    # PR that has it is not visited here again.
                    self._github.assign(pull.number, login)
                self._github.add_manual_label(pull.number)
            except FactoryError as error:
                logger.warning("PR %d did not get the label %s: %s", pull.number, MANUAL_LABEL, error.message)

    def _release_user(
        self, pulls: tuple[OpenPull, ...], blueprint_waits: dict[int, bool], login: str
    ) -> None:
        """End the User's assignment on each PR whose question has its answer; a refused call is tried again.

        A PR that waits for the User in another way keeps it: `Manual`, a draft, or a PR with no question. A
        Blueprint Change PR that does not wait needs no question to end it: the watch assigns the User
        there itself, and a new commit or a changed key can end the wait.
        """
        user = login.casefold()
        assigned = [
            pull
            for pull in pulls
            if pull.by_factory
            and not pull.is_draft
            and user in (assignee.casefold() for assignee in pull.assignees)
            and MANUAL_LABEL.casefold() not in (label.casefold() for label in pull.labels)
        ]
        if not assigned:
            return
        settings = self._config.load().factory
        escalations = escalations_from(self._records.records(ESCALATION_LOG))
        for pull in assigned:
            try:
                if (
                    needs_manual_label(pull, self._main_branch)
                    and self._waits_for_user(pull, blueprint_waits, settings) is not False
                ):
                    continue
                asked = question_waits(self._github, pull.number, login, escalations)
                if asked is False or (asked is None and pull.number in blueprint_waits):
                    self._github.unassign(pull.number, login)
            except FactoryError as error:
                logger.warning("PR %d stays assigned to the User: %s", pull.number, error.message)

    def _waits_for_user(
        self, pull: OpenPull, blueprint_waits: dict[int, bool], settings: FactorySettings
    ) -> bool | None:
        """Whether the User merges this PR into the main branch; None for a Blueprint Change not graded yet.

        The switch and AD-9's paths decide for a Proposal.
        """
        if pull.branch.startswith(SETUP_BRANCH_PREFIX):
            return True
        if pull.branch.startswith(BLUEPRINT_BRANCH):
            return blueprint_waits.get(pull.number)
        if not settings.director_merges_proposals:
            return True
        return user_only_path(pull.branch, self._github.pull_paths(pull.number)) is not None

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

    def _report(self, reader: str, item: Record, items: list[Record], openers: dict[str, str]) -> None:
        """Write the item of one message on a PR; a message the reader already has rings nobody again.

        The guard is `_append_item`'s: an edited body is no second answer, and the first item stands. It
        also knows the message under its other kind, because a run that parks or leaves `parked` moves the
        PR between `_watch_pr_questions` and `_watch_silver`.
        """
        log = inbox_log(reader)
        for request_id in message_request_ids(item.request_id):
            if self._records.find_by_request_id(log, request_id) is not None:
                return
        written = self._records.append(log, item)
        if written.id != item.id:
            return
        items.append(written)
        openers[reader] = str(item.fields["item"])

    def _report_inline(
        self,
        pr: int,
        comment: IssueComment,
        now: datetime,
        items: list[Record],
        openers: dict[str, str],
        before: Escalation | None,
    ) -> None:
        """Write one item for an inline comment the DM has not seen; the comment id keeps a re-read quiet."""
        if not comment.body.strip():
            return
        item = inline_comment_item(pr, comment.id, comment.body, comment.url, now, before)
        self._report(DM, item, items, openers)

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
        blueprints: set[int],
        issue_cursor: datetime,
        main: str,
        now: datetime,
    ) -> None:
        """Replace the cursor when it moved; a new version every loop would fill `.factory/archive/`."""
        document = watch_document(seen, silver, plans, blueprints, issue_cursor, main, now)
        if stored is not None and _without_updated_at(stored) == _without_updated_at(document):
            return
        self._snapshots.replace(WATCH, document)

    def _save_blueprints(self, stored: dict[str, Any] | None, blueprints: set[int]) -> None:
        """Keep the open Blueprint Change PRs of a loop that keeps no cursor, because its other reads failed.

        A merged PR that stays in the file gets a second row once the User closed the issue of the first.
        """
        if stored is None or blueprint_prs(stored) == blueprints:
            return
        try:
            self._snapshots.replace(WATCH, {**stored, "blueprint_prs": sorted(blueprints)})
        except OSError as error:
            logger.warning("the open Blueprint Change PRs did not save: %r", error)

    def _wake(self, opener: str, kind: str) -> None:
        """Ring one opener after its items are written; one failed wake never stops the others."""
        try:
            self._bus.execute(WakeAgentCommand(opener, kind))
        except Exception as error:  # noqa: BLE001 -- the items are written; the tick rings again (D16)
            logger.warning("%s: the %s wake failed: %r", opener, kind, error)


def _asked_at(pr: int, question: Escalation, thread: Sequence[IssueComment]) -> datetime:
    """When `question` came to stand on the PR: the time of its own comment, else of its record."""
    key = outside_action_key("comment", f"pr-{pr}", question.request_id)
    return min((comment.created_at for comment in thread if key in comment.body), default=question.opened_at)


def _first_asked(pr: int, questions: Sequence[Escalation], thread: Sequence[IssueComment]) -> datetime:
    """The first moment one of `questions` stood in its record or on the PR.

    A retry writes a record that is younger than the comment the User answered, so the older time counts.
    """
    return min(min(question.opened_at, _asked_at(pr, question, thread)) for question in questions)


def _without_updated_at(document: dict[str, Any]) -> dict[str, Any]:
    return {name: value for name, value in document.items() if name != "updated_at"}
