import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar

from celestia.modules.delivery.commands.announce_retro_command import AnnounceRetroCommand
from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.delivery.usecases.blueprint_drift_report import (
    read_drift,
    reconcile_drift,
    sections_digest,
)
from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.metering.commands.record_run_cost_command import RecordRunCostCommand
from celestia.modules.metering.commands.summarize_story_cost_command import SummarizeStoryCostCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import (
    MERGE_WORKTREE,
    REMOTE_STAGING_BRANCH,
    STAGING_BRANCH,
)
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import STATE_CHANGED, Run, RunMoveRefused
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules import done_commit
from celestia.shared.domain.rules.blueprint_drift import Drift
from celestia.shared.domain.rules.github_watch import main_cursor, watch_snapshot
from celestia.shared.domain.rules.inbox import NOTICE, RUNNER, inbox_log, notice, summary
from celestia.shared.domain.rules.protected_path import setup_pr_offenders
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.setup_worktree import (
    load_worktrees,
    mentions_story,
    setup_branches,
    setup_pulls,
)
from celestia.shared.domain.rules.story_spec import spec_paths, spec_status
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SYNC_PROBLEM = "sync:main-staging"
PO = "po"
DELIVERY_MANAGER = "delivery-manager"
SETUP = "setup"
DONE = "done"
HEAD = "HEAD"
RUN_STATE = "run-state"
PUSHES = "pushes"
BRANCH_PUSHED = "branch.pushed"

logger = logging.getLogger(__name__)


class SyncStagingHandler:
    """Merges `main` into `staging` in the gate clone's `merge/` worktree and pushes `staging`.

    The worktree stays on a detached HEAD reset to `origin/staging` before each merge, so no local
    branch can fall behind GitHub. With no `staging` on GitHub, the merge starts from `main`, which
    creates the branch. After a clean merge the PO gets one `notice` naming the old and the new `main`
    head, because the plan has to follow the Blueprint. Any refusal opens the health problem
    `sync:main-staging` with its code and message, and still refuses the command; the next clean sync
    removes it.
    """

    command_type: ClassVar[type[SyncStagingCommand]] = SyncStagingCommand

    def __init__(
        self,
        git: GitApi,
        app_token: AppTokenApi,
        origin_url: str,
        gate: Path,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        health: HealthProblemRepository,
        bus: CommandBus,
        plan: PlanRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        github: GitHubApi | None = None,
        *,
        main_branch: MainBranch,
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._layout = layout
        self._git = git
        self._app_token = app_token
        self._origin_url = origin_url
        self._gate = gate
        self._records = records
        self._snapshots = snapshots
        self._health = health
        self._bus = bus
        self._plan = plan
        self._now = now
        self._github = github
        self._main_branch = main_branch

    def execute(self, command: SyncStagingCommand) -> None:
        # The watch still holds the old head: it saves its cursor only after this command returns.
        previous = main_cursor(watch_snapshot(self._snapshots))
        try:
            self._clone()
            self._fetch()
            head = self._merge_staging()
        except FactoryError as error:
            # The DM sees every refusal in `celestia status`; the loop retries nothing (AD-7).
            self._health.add(SYNC_PROBLEM, f"{error.error_code.code} {error.message}", self._now())
            raise
        was_open = any(problem.key == SYNC_PROBLEM for problem in self._health.problems())
        self._health.remove(SYNC_PROBLEM)
        drift = read_drift(
            self._git,
            self._plan,
            self._health,
            self._gate / MERGE_WORKTREE,
            HEAD,
            self._now(),
            self._layout.plan_index,
        )
        if drift is not None:
            reconcile_drift(self._health, drift, self._now())
        self._notify(previous, head, was_open, drift or ())
        self._wake_dm(drift or ())

    def _wake_dm(self, drift: tuple[Drift, ...]) -> None:
        """One `notice` to the Delivery Manager for each affected Story whose spec is `done`.

        The key names the drifted sections, so a later `main` move that leaves them alone writes no
        second ask. One Story's spec that does not read loses that Story's item alone.
        """
        if not drift:
            return
        merge = self._gate / MERGE_WORKTREE
        try:
            tree = self._git.ls_tree(merge, HEAD)
        except (FactoryError, OSError) as error:
            logger.warning("the merged tree did not read: %r", error)
            return
        for entry in drift:
            try:
                paths = spec_paths(tree, entry.story_id, self._layout)
                if len(paths) > 1:
                    logger.warning(
                        "Story %s has more than one spec file: %s; its drift item is skipped",
                        entry.story_id,
                        ", ".join(paths),
                    )
                    continue
                status = spec_status(self._git.file_at(merge, HEAD, paths[0])) if paths else None
            except (FactoryError, OSError) as error:
                logger.warning("Story %s: its spec did not read: %r", entry.story_id, error)
                continue
            if status != "done":
                continue
            section = entry.sections[0]
            doc = section.split("#", 1)[0]
            text = (
                f"{entry.story_id}: {', '.join(entry.sections)} changed in the Blueprint. "
                "Ask the PO for a re-check Story."
            )
            item = notice(
                DELIVERY_MANAGER,
                f"runner:blueprint-drift:{entry.story_id}:{entry.digest}",
                doc,
                summary(text),
                self._now(),
            )
            written = self._records.append(inbox_log(DELIVERY_MANAGER), item)
            if written.id != item.id:
                continue
            try:
                self._bus.execute(WakeAgentCommand(DELIVERY_MANAGER, NOTICE))
            except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
                logger.warning("%s: the Blueprint drift wake failed: %r", DELIVERY_MANAGER, error)

    def _clone(self) -> None:
        if not self._git.is_repository(self._gate):
            with_token(self._app_token, lambda token: self._git.clone(self._origin_url, self._gate, token))

    def _head(self) -> str:
        """The fetched head of `main`; a repository without one cannot be synced."""
        head = self._git.ref_sha(self._gate, self._main_branch.remote_ref)
        if head is None:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                f"origin has no `{self._main_branch}` branch; push `{self._main_branch}` and start again",
            )
        return head

    def _fetch(self) -> None:
        with_token(self._app_token, lambda token: self._git.fetch(self._gate, token))

    def _merge_staging(self) -> str:
        """The `main` head this sync merges; the retry after a rejected push merges the head it re-fetched."""
        try:
            return self._merge_and_push()
        except FactoryError as error:
            if error.error_code is not ErrorCode.PUSH_REJECTED:
                raise
            # Someone pushed `staging` between the fetch and the push: merge their commits too, once.
            self._fetch()
            return self._merge_and_push()

    def _merge_and_push(self) -> str:
        merge = self._gate / MERGE_WORKTREE
        head = self._head()
        staging_sha = self._git.ref_sha(self._gate, f"refs/remotes/{REMOTE_STAGING_BRANCH}")
        base = self._main_branch.remote if staging_sha is None else REMOTE_STAGING_BRANCH
        if self._git.is_repository(merge):
            self._git.reset_hard(merge, base)
        else:
            # A `merge/` folder deleted by hand stays registered and blocks `worktree add`.
            self._git.worktree_prune(self._gate)
            self._git.worktree_add_detached(self._gate, merge, base)
        conflicts = self._git.merge(merge, self._main_branch.remote, self._app_token.identity())
        ticket = setup_pr_offenders(conflicts, self._layout)
        product = [path for path in conflicts if path not in ticket]
        if product:
            # A product-file conflict is never the runner's to resolve (git.md:42): one Escalation.
            # A Ticket Tree path in the same merge still stays `staging`'s, and the message says so,
            # because a plain hand merge would take `main`'s side for it.
            self._ask_to_merge(head, staging_sha, product, ticket)
            detail = f"a product file conflicts ({', '.join(product)})"
            if ticket:
                detail += f"; {', '.join(ticket)} stays staging's"
            raise FactoryError(
                ErrorCode.STAGING_CONFLICT,
                f"{self._main_branch} does not merge into staging: {detail}; merge {self._main_branch} into "
                "staging by hand, push staging, and start again",
            )
        if ticket:
            # A Ticket Tree conflict settles by keeping `staging`'s side, so the merge and the Setup
            # Story's `done` still reach `staging` in this one sync (AD-6, AD-7).
            left = self._git.merge_keeping_ours(
                merge, self._main_branch.remote, ticket, self._app_token.identity()
            )
            if left:
                self._refuse_unsettled(head, staging_sha, left)
        # AD-6, AD-7: a Setup Story merged to `main` gets its status-only `done` in this same sync, so
        # one push carries the merge and the `done`.
        merged = self._write_setup_done(merge, head, staging_sha)
        self._write_merged_done(merge)
        if self._git.ref_sha(merge, HEAD) != staging_sha:
            with_token(self._app_token, lambda token: self._git.push(merge, STAGING_BRANCH, token))
        self._write_merged_states(merged, self._git.ref_sha(merge, HEAD) or head)
        return head

    def _refuse_unsettled(self, head: str, staging_sha: str | None, paths: list[str]) -> None:
        """AD-7: one Escalation, then `CF609` naming the Ticket Tree paths the keep-ours merge left."""
        self._ask_to_merge(head, staging_sha, paths)
        raise FactoryError(
            ErrorCode.STAGING_CONFLICT,
            f"{self._main_branch} does not merge into staging: Ticket Tree paths could not be settled "
            f"({', '.join(paths)}); merge {self._main_branch} into staging by hand, push staging, and start "
            "again",
        )

    def _ask_to_merge(
        self, head: str, staging_sha: str | None, conflicts: list[str], kept: list[str] = ()
    ) -> None:
        """AD-7: one `decision` Escalation naming the paths a refused sync could not merge.

        Its request id names both heads, so a second refusal for the same heads finds the first issue.
        The health problem still opens in the caller, so `celestia status` shows the same fact.
        """
        main = f"`{self._main_branch}`"
        paths = "\n".join(f"- `{path}`" for path in conflicts)
        context = (
            f"Both branches changed the same files, so Git cannot join them by itself:\n\n{paths}\n\n"
            "The Factory stopped the copy, and `staging` did not change."
        )
        recommendation = (
            f"Only you can say which version of these files is right. Merge {main} into `staging` by hand, "
            "push `staging`, and then send reply 1."
        )
        if kept:
            kept_paths = "\n".join(f"- `{path}`" for path in kept)
            context += (
                "\n\nThese planning files conflict too, and for them the `staging` version is the right "
                f"one:\n\n{kept_paths}"
            )
            recommendation += " Keep the `staging` version of each planning file named above."
        try:
            self._bus.execute(
                OpenEscalationCommand(
                    agent_id=DELIVERY_MANAGER,
                    role=Role.DELIVERY_MANAGER,
                    request_id=f"runner:sync-staging:{head}:{staging_sha or 'none'}",
                    escalation_kind=EscalationKind.DECISION,
                    question=f"Can you merge {main} into `staging` by hand?",
                    context=context,
                    options=(
                        f"I merged {main} into `staging` by hand",
                        f"Leave `staging` behind {main}",
                    ),
                    recommendation=recommendation,
                    default=f"`staging` stays without the newest changes of {main}.",
                    default_safe=True,
                    work=(
                        f"The Factory works with two branches. {main} is your main branch. `staging` is the "
                        "shared branch where the Factory collects finished work, so that you can try it "
                        f"first. When {main} changes, the Factory copies the change into `staging`."
                    ),
                    steps=(
                        "Your main branch changed",
                        "Copy the change into staging",
                        "You settle the conflict",
                        "The copy is complete",
                    ),
                    current_step=3,
                    option_effects=(
                        "The Factory tries the copy again, and `staging` then holds both sets of changes.",
                        (
                            f"`staging` misses the newest changes of {main}. The Factory asks again when one of "
                            "the two branches changes and they still conflict."
                        ),
                    ),
                    recommended_option=1,
                    details=(
                        f"- `{self._main_branch}`: `{head}`\n- `staging`: `{staging_sha or 'no branch'}`\n"
                        "- Next command for the Delivery Manager after reply 1: `celestia request sync-staging`"
                    ),
                )
            )
        except Exception as error:  # noqa: BLE001 -- the refusal stands; the next loop reports it again
            logger.warning("the sync-conflict Escalation was not opened: %r", error)

    def _write_setup_done(
        self, merge: Path, head: str, staging_sha: str | None
    ) -> tuple[tuple[str, int | None], ...]:
        """Write each Setup Story merged to `main` its status-only `done` before the one push.

        Two facts prove one merge, never a coincidence. A squash subject in this sync's own commits
        (`staging_sha..head`) that starts with the Story id and a canonical separator names the Story,
        whether the title used a colon or a space (`github.md:74`). And the branch `worktrees.json`
        records for the Story must hold, in `main`, exactly the content it changed: that survives a
        retry after a refused sync and a squash merge, where this sync's commit range is empty. It does
        not prove a normal or hand merge, whose branch tip is already in `main`; the merged-PR proof
        decides there. A Story whose spec is already `done`, or that has no readable spec, writes no
        `done` commit but still answers its merge, so the run can leave `validating` or `parked` for
        `merged`.

        Each answer is `(story_id, pr)`: the PR number when the merged-PR probe found one, else None.
        """
        try:
            stories = self._plan.stories()
            if not any(story.kind == SETUP for story in stories):
                return ()
            subjects = self._git.commit_subjects(self._gate, staging_sha, head)
        except (FactoryError, OSError) as error:
            logger.warning("no Setup Story `done` is written; the plan or history did not read: %r", error)
            return ()
        document, readable, _ = load_worktrees(self._snapshots)
        branches = setup_branches(document)
        pulls = setup_pulls(document)
        pushed = self._pushed_refs() if readable else {}
        merged: list[tuple[str, int | None]] = []
        for story in stories:
            if story.kind != SETUP:
                continue
            found = any(mentions_story(subject, story.id) for subject in subjects)
            pushed_branch, pushed_shas = pushed.get(story.id, (None, frozenset()))
            branch = branches.get(story.id) or pushed_branch
            pr = None
            if not found and branch is not None:
                found = self._branch_content_merged(branch)
            if not found and branch is not None:
                pr = self._merged_pr(story.id, branch, pushed_shas, pulls.get(story.id), head)
                found = pr is not None
            if found:
                self._done_on(merge, story.id)
                merged.append((story.id, pr))
        return tuple(merged)

    def _write_merged_done(self, merge: Path) -> None:
        """Write the status-only `done` of each Story whose run is `merged` and whose spec does not say so.

        The runner's own merge puts the `done` on the PR head. A PR that the User merged by hand carries
        none, and a Story that depends on it could never be claimed.
        """
        try:
            stories = self._plan.stories()
        except (FactoryError, OSError) as error:
            logger.warning("no `done` of a merge by hand is written; the plan did not read: %r", error)
            return
        for story in stories:
            if story.kind == SETUP:
                continue
            try:
                run = Run.from_records(self._records.records(record_source(RUN_STATE, story_id=story.id)))
            except (FactoryError, OSError, KeyError, ValueError) as error:
                logger.warning("Story %s: its run did not read, no `done` is written: %r", story.id, error)
                continue
            if run.state is RunState.MERGED:
                self._done_on(merge, story.id)

    def _branch_content_merged(self, branch: str) -> bool:
        """True when `main` holds, at every path the branch changed, the branch tip's content.

        A squash merge keeps no branch commit in `main`'s history, so the content is the proof. A branch
        that is absent, or whose files differ, is not merged; a read fault answers False and the next
        sync or the request retry reads again. A branch whose tip is already in `main`'s history answers
        False too: that is also an untouched branch created at `main`, so the merged-PR proof decides.
        """
        try:
            tip = self._git.ref_sha(self._gate, f"refs/remotes/origin/{branch}")
            if tip is None:
                return False
            base = self._git.merge_base(self._gate, self._main_branch.remote, tip)
            if base is None:
                return False
            if base == tip:
                # True for a normal merge, but also for a branch created at `main` with no commit of its
                # own. The content cannot tell those apart, so only the merged-PR proof may close it.
                return False
            changed = self._git.changed_paths(self._gate, base, tip)
            if not changed:
                return False
            return all(
                self._git.file_at(self._gate, tip, path)
                == self._git.file_at(self._gate, self._main_branch.remote, path)
                for path in changed
            )
        except (FactoryError, OSError) as error:
            logger.warning("the setup branch %s did not read: %r", branch, error)
            return False

    def _pushed_refs(self) -> dict[str, tuple[str | None, frozenset[str]]]:
        """Each Story's newest `branch.pushed` branch and every SHA it pushed; a read fault answers none."""
        path = record_source(PUSHES)
        if path is None:
            return {}
        try:
            records = self._records.records(path)
        except (FactoryError, OSError) as error:
            logger.warning("pushes.jsonl did not read; no setup PR proof this sync: %r", error)
            return {}
        newest: dict[str, tuple[str, str]] = {}
        shas: dict[str, set[str]] = {}
        for record in records:
            if record.kind != BRANCH_PUSHED:
                continue
            story_id = record.fields.get("story_id")
            if not isinstance(story_id, str) or not story_id:
                continue
            sha = record.fields.get("sha")
            if isinstance(sha, str) and sha:
                shas.setdefault(story_id, set()).add(sha)
            branch = record.fields.get("branch")
            if not isinstance(branch, str) or not branch:
                continue
            if story_id not in newest or record.time > newest[story_id][0]:
                newest[story_id] = (record.time, branch)
        refs: dict[str, tuple[str | None, frozenset[str]]] = {}
        owners: dict[str, set[str]] = {}
        for story_id, story_shas in shas.items():
            for sha in story_shas:
                owners.setdefault(sha, set()).add(story_id)
        for story_id in set(newest) | set(shas):
            branch = newest[story_id][1] if story_id in newest else None
            unique = frozenset(sha for sha in shas.get(story_id, ()) if len(owners[sha]) == 1)
            refs[story_id] = (branch, unique)
        return refs

    def _merged_pr(
        self,
        story_id: str,
        branch: str,
        pushed_shas: frozenset[str],
        recorded_pr: int | None,
        head: str,
    ) -> int | None:
        """The merged PR into `main` that brought this Story's work, or None.

        A Setup PR targets `main`, never `staging`. The Story's own recorded PR number, written at
        `agent.pr.open`, is the proof a rename and an unrecorded force-push cannot erase. Otherwise the
        commit's merged PRs are checked: the branch comes from `worktrees.json`, or the newest
        `branch.pushed` for the Story when that file holds no entry, and a PR answers when its head is
        that branch, or when its head SHA is one only this Story pushed, so a shared SHA names none. The
        commit range starts at the run's last `sha`, the branch tip at `validating`. A Story already
        `merged` needs no probe.
        """
        if self._github is None:
            return None
        run = Run.from_records(self._records.records(record_source(RUN_STATE, story_id=story_id)))
        if run.state is RunState.MERGED:
            return None
        try:
            if recorded_pr is not None:
                state = self._github.read_pr(recorded_pr)
                if state.merged_at is not None and state.base_branch == self._main_branch.name:
                    return recorded_pr
            sha = run.sha
            if sha is None:
                return None
            seen: set[int] = set()
            for commit in self._git.commit_ids(self._gate, sha, head):
                for number in self._github.merged_pulls_for_commit(commit, base=self._main_branch.name):
                    if number in seen:
                        continue
                    seen.add(number)
                    state = self._github.read_pr(number)
                    if state.merged_at is None:
                        continue
                    if state.head_branch == branch or state.head_sha in pushed_shas:
                        return number
        except (FactoryError, OSError) as error:
            logger.warning("Story %s: the merged PR did not read: %r", story_id, error)
        return None

    def _write_merged_states(self, merged: tuple[tuple[str, int | None], ...], sha: str) -> None:
        """Move each merged Setup Story's run to `merged`, after the push that carries the `done` (AD-7).

        The record is written after the push, so the log never claims a merge that `staging` does not
        hold. Besides this sync's own proof, a Story whose status-only `done` is already on `staging`
        retries the write: an append that failed after an earlier push leaves the spec `done` and the run
        open, and the next sync closes it. A Story with no run, or one already `merged`, writes nothing;
        a refused move is logged and skipped, so one bad run never fails the sync. A replay finds the run
        already `merged` and writes no second record; the key also names the pushed SHA for a reader.
        """
        candidates = dict(merged)
        self._add_done_setup_stories(candidates)
        for story_id, pr in candidates.items():
            run = Run.from_records(self._records.records(record_source(RUN_STATE, story_id=story_id)))
            if run.state is None or run.state is RunState.MERGED:
                continue
            try:
                moved = run.move(RunState.MERGED, RUNNER)
            except RunMoveRefused as refused:
                logger.warning("Story %s: its run did not move to merged (%s)", story_id, refused.code)
                continue
            fields: dict[str, object] = {
                "story_id": story_id,
                "from": str(run.state),
                "to": str(moved.state),
                "lab_loop": moved.lab_loop,
                "review_cycle": moved.review_cycle,
                "sha": sha,
            }
            if moved.lab_id is not None:
                fields["lab_id"] = moved.lab_id
            if pr is not None:
                fields["pr"] = pr
            request_id = f"runner:setup-merged:{story_id}:{sha[:12]}"
            try:
                self._records.append(
                    record_source(RUN_STATE, story_id=story_id),
                    Record.create(RUNNER, STATE_CHANGED, request_id, fields, self._now()),
                )
            except (FactoryError, OSError) as error:
                # The push already landed; a lost record must not turn a successful sync into a refusal.
                # The next sync finds the spec `done` and writes the same key again.
                logger.warning("Story %s: the merged state did not write: %r", story_id, error)
                continue
            self._after_merged(story_id, request_id)

    def _after_merged(self, story_id: str, request_id: str) -> None:
        """Send what a merge through a request sends: the retrospective notice and the Story's cost.

        The User merges a Setup PR on GitHub, so most often this sync, and no request, ends that Story.
        The reading comes before the summary, which adds the readings up. The push already landed, so no
        error leaves this method: it would lose the states and the notices that the sync still owes.
        """
        state = str(RunState.MERGED)
        for command in (
            AnnounceRetroCommand(story_id, state),
            RecordRunCostCommand(story_id, state, request_id),
            SummarizeStoryCostCommand(story_id),
        ):
            try:
                self._bus.execute(command)
            except Exception as error:  # noqa: BLE001 -- the merge is a fact
                logger.warning(
                    "Story %s: %s after the merge failed: %r", story_id, type(command).__name__, error
                )

    def _add_done_setup_stories(self, candidates: dict[str, int | None]) -> None:
        """Add a setup Story whose `done` is on this sync's tree while its run is not `merged`.

        `done` is the status-only commit the sync writes after the User merged the Setup PR, so it is the
        merge fact a lost `merged` append leaves behind (R14). The scan reads the merged worktree, so it
        runs only after a successful sync; a Story with no single readable spec is skipped.
        """
        try:
            stories = [story for story in self._plan.stories() if story.kind == SETUP]
            if not stories:
                return
            merge = self._gate / MERGE_WORKTREE
            tree = self._git.ls_tree(merge, HEAD)
        except (FactoryError, OSError) as error:
            logger.warning("the merged setup states did not read: %r", error)
            return
        for story in stories:
            if story.id in candidates:
                continue
            paths = spec_paths(tree, story.id, self._layout)
            if len(paths) != 1:
                continue
            try:
                if spec_status(self._git.file_at(merge, HEAD, paths[0])) != DONE:
                    continue
            except (FactoryError, OSError) as error:
                logger.warning("Story %s: its spec did not read: %r", story.id, error)
                continue
            run = Run.from_records(self._records.records(record_source(RUN_STATE, story_id=story.id)))
            if run.state is None or run.state is RunState.MERGED:
                continue
            candidates[story.id] = run.pr

    def _done_on(self, merge: Path, story_id: str) -> None:
        """One status-only `done` commit for one Story on the merge worktree; a spec that cannot be
        read, or that already says `done`, writes nothing for that Story alone."""
        found = self._git.ls_tree(merge, HEAD)
        paths = spec_paths(found, story_id, self._layout)
        if len(paths) != 1:
            logger.warning(
                "Story %s holds %d specs in the merged tree; no `done` is written", story_id, len(paths)
            )
            return
        spec = paths[0]
        text = self._git.file_at(merge, HEAD, spec)
        after = None if text is None else done_commit.spec_status_done(text)
        sprint: tuple[str, tuple[str, ...]] | None = None
        sprint_text = self._git.file_at(merge, HEAD, self._layout.sprint_status)
        if sprint_text is not None and done_commit.sprint_has_story(sprint_text, story_id):
            sprint = done_commit.sprint_status_done(sprint_text, story_id)
        if after is None and sprint is None:
            return
        if text is not None and after is not None:
            (merge / spec).write_text(after, encoding="utf-8")
        if sprint is not None:
            sprint_after, _ = sprint
            (merge / self._layout.sprint_status).write_text(sprint_after, encoding="utf-8")
        before = self._git.ref_sha(merge, HEAD)
        if before is None:
            return
        head = self._git.commit_all(
            merge,
            done_commit.MESSAGE.format(story_id=story_id),
            self._app_token.identity(),
            done_commit.TRAILER,
        )
        diff = self._git.diff(merge, before, head, (spec, self._layout.sprint_status))
        changed = self._git.changed_paths(merge, before, head)
        if set(changed) - {spec, self._layout.sprint_status} or not done_commit.status_lines_only(
            diff, spec, self._layout.sprint_status
        ):
            raise FactoryError(
                ErrorCode.DONE_DIFF_INVALID,
                f"the `done` commit of Story {story_id} changes more than its status lines",
            )

    def _notify(self, previous: str | None, head: str, healed: bool, drift: tuple[Drift, ...] = ()) -> None:
        """One `notice` to the PO when `main` moved or a refused sync healed; a first start names nothing."""
        if previous is None:
            return
        if previous == head and not healed:
            return
        if previous == head:
            text = (
                f"{self._main_branch} and staging now agree at {head} after a refused sync. Re-check the "
                "planned Stories."
            )
        else:
            text = f"{self._main_branch} moved from {previous} to {head}. Re-check the planned Stories."
        if drift:
            affected = ", ".join(entry.story_id for entry in drift)
            text += f" Blueprint drift affects {affected}."
        request_id = f"{RUNNER}:notice:main:{previous}:{head}"
        if drift:
            digest = sections_digest(section for entry in drift for section in entry.sections)
            request_id = f"{request_id}:{digest}"
        item = notice(
            PO,
            request_id,
            head,
            summary(text),
            self._now(),
        )
        written = self._records.append(inbox_log(PO), item)
        if written.id != item.id:
            return
        try:
            self._bus.execute(WakeAgentCommand(PO, NOTICE))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("po: the main notice wake failed: %r", error)
