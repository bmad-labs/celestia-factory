import logging
import shutil
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.models.dispatch_held import DispatchHeld
from celestia.modules.delivery.models.presenters.dispatch_presenter import DispatchPresenter
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.constants.branches import (
    REMOTE_STAGING_BRANCH,
    setup_branch,
)
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.dispatch_prompt import dispatch_prompt
from celestia.shared.domain.rules.live_session import live_dev_session, live_lab_dev
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.setup_worktree import (
    load_worktrees,
    setup_branches,
    worktree_entries,
)
from celestia.shared.domain.rules.story_spec import spec_paths, spec_problem, spec_slug
from celestia.shared.domain.rules.story_worktree import (
    branch_is_ours,
    slug_of,
    story_branch,
    story_worktree,
)
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.shared.files.repositories.story_spec_files import read_spec_status, spec_matches
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

WORKTREES = "worktrees.json"
LABS_LOG = "labs.jsonl"
LAB_CREATED = "lab.created"
RUN_STATE = "run-state"
TRASH = ".trash"
TRASH_BRANCH = "trash"
DONE = "done"
SETUP = "setup"
DEV_AGENT = "dev"
HEAD = "HEAD"

logger = logging.getLogger(__name__)


class DispatchStoryUseCase:
    """AD-8's Story worktree and AD-1's fresh Dev Agent session for one claimed Story.

    The claim's recorded `sha` is the start commit (Gap G22), so a second run of the same Story never
    inherits another Story's or another run's tree. A worktree already on a `story/<id>-*` branch is reused
    whatever its slug; one on any other branch, or a folder with no `.git` a crash left, moves to
    `work/.trash/<time>/` and is never deleted. A `done` spec on the reused worktree is never dispatched
    again (AD-6); a leftover's spec moves to the trash first, so its `done` or its two-spec answer cannot
    block the dispatch. A live Dev Agent on this Story blocks the dispatch instead: its worktree may be
    mid-rebase, and moving it would take the work out from under the session.
    """

    def __init__(
        self,
        plan: PlanRepository,
        git: GitApi,
        app_token: AppTokenApi,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        registry: RegistryRepository,
        locks: SessionLockApi,
        process: ProcessApi,
        bus: CommandBus,
        home: FactoryHome,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        *,
        main_branch: MainBranch,
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._layout = layout
        self._plan = plan
        self._git = git
        self._app_token = app_token
        self._records = records
        self._snapshots = snapshots
        self._registry = registry
        self._locks = locks
        self._process = process
        self._bus = bus
        self._home = home
        self._now = now
        self._main_branch = main_branch

    def execute(self, command: DispatchStoryCommand) -> DispatchPresenter:
        story = self._plan.story(command.story_id)
        self._refuse_while_live(command)
        if story.status == DONE:
            return DispatchPresenter(command.story_id, False)
        unit = self._unit(story.unit)
        worktree = story_worktree(self._home.work, command.lab_id, command.story_id)
        branch = self._git.current_branch(worktree)
        slug = slug_of(story.title)
        setup = story.kind == SETUP
        document, readable, replaceable = load_worktrees(self._snapshots)
        recorded = None
        intended: str | None = None
        if setup:
            branches = setup_branches(document)
            recorded = branches.get(story.id)
            intended = recorded or setup_branch(slug)
            self._check_setup_branch(story, intended, branches, recorded)
        # The record names the one branch this Story owns; a title edit after the claim never moves a
        # live worktree, and a branch without the record is nobody's.
        reuse = (
            branch is not None and branch == recorded if setup else branch_is_ours(command.story_id, branch)
        )
        # A leftover's spec is about to move to the trash, so neither its `done` nor its two-spec answer
        # may keep the Story from dispatching: only a worktree this Story's branch holds is read.
        specs = (
            self._specs(worktree, unit, story)
            if reuse
            else spec_matches(worktree, unit, story.id, story.unit, self._layout)
        )
        if reuse and any(read_spec_status(spec) == DONE for spec in specs):
            return DispatchPresenter(command.story_id, False)
        if not reuse and specs:
            slug = spec_slug(specs[0], unit.flow, story.id, self._layout)
        created = None
        new_branch = False
        owned = False
        if not reuse:
            candidate = intended if setup else story_branch(command.story_id, slug)
            new_branch = self._branch_missing(candidate)
            owned = candidate == recorded if setup else branch_is_ours(command.story_id, candidate)
        keep_record = reuse or (not setup and owned and not new_branch)
        try:
            if not reuse:
                branch = self._worktree(command, story, worktree, slug, intended)
                created = branch
            else:
                self._fetch_claim(command.story_id)
            if setup:
                self._copy_setup_spec(worktree, unit, story)
            self._touch_context(worktree)
            self._launch(command, story, unit, worktree)
        except FactoryError, OSError:
            # Any entry from an earlier attempt may name a path this dispatch has just trashed.
            if created is not None:
                delete_branch = (
                    not self._other_story_owns(story.id, created, document)
                    if setup
                    else new_branch or not owned
                )
                if not self._remove_created(worktree, created, delete_branch):
                    keep_record = True
            if not keep_record:
                self._forget_worktree(command, worktree, _worktree_kind(story.kind), document)
            raise
        self._record_worktree(command, story, worktree, branch, document, readable, replaceable)
        return DispatchPresenter(command.story_id, True, str(worktree), branch)

    def _refuse_while_live(self, command: DispatchStoryCommand) -> None:
        """`CF602` while a live Dev Agent holds this Story: its worktree is in use (AD-1).

        A registry that cannot be read counts as a live session: no unknown answer moves a worktree.
        """
        try:
            sessions = self._registry.sessions()
        except (FactoryError, OSError) as error:
            raise FactoryError(
                ErrorCode.SESSION_RUNNING,
                f"the registry did not read ({error}); Story {command.story_id} is not dispatched",
            ) from None
        session = live_dev_session(
            sessions, command.story_id, f"{command.lab_id}-{DEV_AGENT}", self._locks, self._process
        )
        if session is not None:
            raise FactoryError(
                ErrorCode.SESSION_RUNNING,
                f"a live Dev Agent session {session.session_id} holds Story {command.story_id}",
            )
        held = live_lab_dev(sessions, f"{command.lab_id}-{DEV_AGENT}", self._locks, self._process)
        if held is not None:
            holder = f"Story {held.story_id}" if held.story_id is not None else "no Story"
            raise DispatchHeld(
                ErrorCode.SESSION_RUNNING,
                f"Lab {command.lab_id} holds a live Dev Agent session {held.session_id} on {holder}; "
                f"wait for it to end before dispatching {command.story_id}",
            )

    def _check_setup_branch(
        self, story: Story, branch: str, branches: dict[str, str], recorded: str | None
    ) -> None:
        """`CF610` when another Setup Story holds the branch this dispatch would take.

        The record is the fact, not the current title: a Story whose title changed keeps its branch. A
        branch already in the work clone with no record for this Story is refused too, because a leftover
        or another Story's branch is never taken silently.
        """
        for other_id, other_branch in branches.items():
            if other_id == story.id or other_branch != branch:
                continue
            raise FactoryError(
                ErrorCode.PLAN_INVALID,
                f"Stories {story.id} and {other_id} share the setup branch `{branch}`; change one title "
                "so each Setup Story has its own `setup/<slug>` branch",
            )
        if recorded == branch:
            return
        exists = self._git.ref_sha(self._home.work, f"refs/heads/{branch}") is not None or (
            self._git.ref_sha(self._home.work, f"refs/remotes/origin/{branch}") is not None
        )
        if exists:
            raise FactoryError(
                ErrorCode.PLAN_INVALID,
                f"the setup branch `{branch}` already exists and no record gives it to Story "
                f"{story.id}; change the title or delete the stale branch, then dispatch again",
            )

    def _unit(self, unit_id: str) -> WorkUnit:
        return next(unit for unit in self._plan.work_units() if unit.id == unit_id)

    def _specs(self, worktree: Path, unit: WorkUnit, story: Story) -> tuple[Path, ...]:
        """Every spec this Story's branch holds; more than one is the plan read's CF610."""
        matches = spec_matches(worktree, unit.flow, story.id, story.unit, self._layout)
        problem = spec_problem(matches, worktree, story.id)
        if problem is not None:
            raise FactoryError(ErrorCode.PLAN_INVALID, f"{worktree}: {problem}")
        return matches

    def _worktree(
        self,
        command: DispatchStoryCommand,
        story: Story,
        worktree: Path,
        slug: str,
        branch: str | None = None,
    ) -> str:
        """Move a leftover aside, then create this Story's worktree at the claim's `sha`."""
        if worktree.exists():
            self._trash(worktree, command.story_id)
        return self._create(command, story, worktree, slug, branch)

    def _trash(self, worktree: Path, story_id: str) -> None:
        """Move a leftover worktree aside: its work and its git history stay on disk (AD-8, D3).

        The leftover's HEAD goes to a `trash/<timestamp>-<folder>` branch first, so its commits survive
        the move. The moved folder is detached and its `.git` link dropped, then the clone forgets the
        admin entry: the Story's branch is free for the fresh `worktree add`, and the trash is a plain
        folder whose files and commits are still readable.
        """
        target = self._trash_target(story_id)
        head = self._git.ref_sha(worktree, HEAD)
        if head is not None:
            branch = f"{TRASH_BRANCH}/{target.parent.name}-{target.name}"
            self._git.branch_create(self._home.work, branch, head)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if (worktree / ".git").exists():
                self._git.worktree_move(self._home.work, worktree, target)
            else:
                shutil.move(str(worktree), str(target))
        except (FactoryError, OSError) as error:
            if not (worktree / ".git").exists():
                raise self._refused(worktree, target, error) from None
            # Git may refuse a target on another filesystem: the files still move, as a plain folder.
            self._copy_as_plain(worktree, target)
        self._detach_trash(target)
        self._git.worktree_prune(self._home.work)

    def _trash_target(self, story_id: str) -> Path:
        """A folder no other trash holds: a second move in the same second never nests inside the first."""
        folder = self._home.work / TRASH / f"{self._now():%Y%m%dT%H%M%SZ}"
        target = folder / f"story-{story_id}"
        suffix = 1
        while target.exists():
            suffix += 1
            target = folder / f"story-{story_id}-{suffix}"
        return target

    def _detach_trash(self, target: Path) -> None:
        """Free the branch the leftover held, then drop its link so `prune` forgets the admin entry."""
        if not (target / ".git").is_file():
            return
        try:
            self._git.worktree_detach(target)
        except FactoryError, OSError:
            # The `.git` link removal below frees the branch even when git refuses the detach.
            pass
        (target / ".git").unlink(missing_ok=True)

    def _copy_as_plain(self, worktree: Path, target: Path) -> None:
        """Keep every file when git cannot move the worktree; its commits sit on the trash branch."""
        try:
            shutil.copytree(worktree, target, symlinks=True, dirs_exist_ok=True)
            shutil.rmtree(worktree)
        except OSError as error:
            raise self._refused(worktree, target, error) from None

    def _refused(self, worktree: Path, target: Path, error: Exception) -> FactoryError:
        return FactoryError(
            ErrorCode.UNKNOWN,
            f"{worktree} cannot move to {target} ({error}); free the folder, then let the loop retry",
        )

    def _create(
        self,
        command: DispatchStoryCommand,
        story: Story,
        worktree: Path,
        slug: str,
        recorded: str | None = None,
    ) -> str:
        """A new worktree on the Story's branch from the claim's `sha`; a branch that exists keeps its work.

        A `kind: setup` Story branches from the fetched `origin/<main_branch>` on `setup/<slug>` (AD-23);
        every other Story branches from its claim's SHA on `story/<id>-<slug>`.
        """
        setup = story.kind == SETUP
        branch = recorded or (setup_branch(slug) if setup else story_branch(command.story_id, slug))
        self._git.fetch(self._home.work, self._app_token.current())
        # A `story-<id>/` folder deleted by hand stays registered and blocks `worktree add`.
        self._git.worktree_prune(self._home.work)
        start = None
        if self._branch_missing(branch):
            start = self._main_start() if setup else self._start(command.story_id)
        try:
            self._git.worktree_add(self._home.work, worktree, branch, start)
        except FactoryError, OSError:
            # `worktree add -b` may create the ref and then fail. The outer cleanup never saw a branch
            # it could name, so remove any worktree git registered, then drop the branch this call made.
            if start is not None:
                try:
                    self._git.worktree_remove(worktree)
                except (FactoryError, OSError) as error:
                    logger.warning("%s: the partial worktree was not removed: %r", worktree, error)
                else:
                    try:
                        self._git.branch_delete(self._home.work, branch)
                    except (FactoryError, OSError) as error:
                        logger.warning("%s: the partial branch was not deleted: %r", branch, error)
            raise
        return branch

    def _fetch_claim(self, story_id: str) -> None:
        """Bring the claim's commit into the work clone, so a Dev in a kept worktree can merge it.

        The Dev Agent has no GitHub token, so nothing else fetches for it. Only a Story whose `staging`
        moved needs the commit, so a failed fetch is logged and the Story still dispatches.
        """
        try:
            self._git.fetch(self._home.work, self._app_token.current())
        except (FactoryError, OSError) as error:
            logger.warning("%s: the work clone was not fetched before the dispatch: %r", story_id, error)

    def _branch_missing(self, branch: str) -> bool:
        return self._git.ref_sha(self._home.work, f"refs/heads/{branch}") is None

    def _remove_created(self, worktree: Path, branch: str, delete_branch: bool) -> bool:
        """Drop the worktree this attempt made, then its branch when no other Story owns it (R11).

        True when the worktree is gone. A removal that fails keeps the branch and its record: git cannot
        delete a branch a worktree still holds, and an unrecorded branch would answer `CF610` forever.
        The call is best effort; a failure is logged and never hides the launch error.
        """
        try:
            self._git.worktree_remove(worktree)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the refused worktree was not removed: %r", worktree, error)
            return False
        if delete_branch:
            try:
                self._git.branch_delete(self._home.work, branch)
            except (FactoryError, OSError) as error:
                logger.warning("%s: the refused branch was not deleted: %r", branch, error)
        return True

    def _other_story_owns(self, story_id: str, branch: str, document: dict | None) -> bool:
        """True when another Story's `worktrees.json` entry records this exact setup branch."""
        return any(
            other_id != story_id and other_branch == branch
            for other_id, other_branch in setup_branches(document).items()
        )

    def _start(self, story_id: str) -> str:
        """The claim's start commit; a Story with no claim record has nothing to branch from."""
        sha = Run.from_records(self._records.records(record_source(RUN_STATE, story_id=story_id))).sha
        if sha is None:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                f"Story {story_id} has no claimed SHA; claim it again, then let the loop retry",
            )
        return sha

    def _main_start(self) -> str:
        """The fetched `origin/<main_branch>` head a Setup Story branches from; a clone without it refuses."""
        sha = self._git.ref_sha(self._home.work, self._main_branch.remote_ref)
        if sha is None:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                f"the work clone has no `{self._main_branch.remote}`; fetch it, then let the loop retry",
            )
        return sha

    def _copy_setup_spec(self, worktree: Path, unit: WorkUnit, story: Story) -> None:
        """Copy the plan tree's Story and unit specs into a setup worktree as untracked files (AD-23, J13).

        A setup Story branches from `main`, where its spec does not exist; the plan tree (`staging`) holds
        it. The Dev reads and flips it there, and the setup PR carries product files only, so no commit of
        this dispatch ever adds the file. The unit's own spec (a quick unit's `SPEC.md`, or the Epic file a
        project-flow unit names) is copied the same way, so the Dev never starts without its design.
        """
        found = spec_paths(self._git.ls_tree(self._home.work, REMOTE_STAGING_BRANCH), story.id, self._layout)
        self._copy_staging_file(worktree, unit.path)
        if len(found) == 1:
            self._copy_staging_file(worktree, found[0])

    def _copy_staging_file(self, worktree: Path, path: str) -> None:
        """Write one `staging` file into the worktree untracked; an existing file keeps the Dev's edit."""
        target = worktree / path
        if target.exists():
            return
        text = self._git.file_at(self._home.work, REMOTE_STAGING_BRANCH, path)
        if text is None:
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def _touch_context(self, worktree: Path) -> None:
        """AD-8: every committed epic context reads as current, so BMAD's file-time check passes (R56)."""
        folder = worktree / self._layout.implementation_artifacts
        if folder.is_dir():
            for path in sorted(folder.glob(self._layout.files.epic_context)):
                path.touch()

    def _record_worktree(
        self,
        command: DispatchStoryCommand,
        story: Story,
        worktree: Path,
        branch: str,
        document: dict | None,
        readable: bool = True,
        replaceable: bool = True,
    ) -> None:
        """This Story's entry in `.factory/worktrees.json`, which the shared Agents read (AD-8)."""
        entry = {
            "path": str(worktree),
            "kind": _worktree_kind(story.kind),
            "owner": f"{command.lab_id}-{DEV_AGENT}",
            "lab_id": command.lab_id,
            "story_id": story.id,
            "branch": branch,
            "head": self._git.ref_sha(worktree, HEAD),
            "dirty": bool(self._git.status(worktree)),
        }
        if not readable and not replaceable:
            # An IO fault must not replace entries this dispatch never saw; a malformed body may.
            document, readable, replaceable = load_worktrees(self._snapshots)
            if not readable and not replaceable:
                return
        kept = [
            other
            for other in worktree_entries(document)
            if other.get("path") != entry["path"] and not _same_story(other, entry)
        ]
        self._snapshots.replace(
            WORKTREES,
            {
                "updated_at": self._now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "worktrees": [*kept, entry],
            },
        )

    def _forget_worktree(
        self, command: DispatchStoryCommand, worktree: Path, kind: str, document: dict | None
    ) -> None:
        """Drop this Story's entry after a refused launch: its path may now be in the trash."""
        if document is None:
            return
        entry = {"kind": kind, "story_id": command.story_id}
        entries = worktree_entries(document)
        kept = [
            other for other in entries if other.get("path") != str(worktree) and not _same_story(other, entry)
        ]
        if len(kept) == len(entries):
            return
        self._snapshots.replace(
            WORKTREES,
            {
                "updated_at": self._now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "worktrees": kept,
            },
        )

    def _launch(self, command: DispatchStoryCommand, story: Story, unit: WorkUnit, worktree: Path) -> None:
        """One `lab-<n>-dev` session in the Story's folder, on the plan or on the spec that exists."""
        prompt = dispatch_prompt(unit.flow, story.id, self._spec_path(unit, story, worktree), unit.path)
        self._bus.execute(
            LaunchSessionCommand(
                agent_id=f"{command.lab_id}-{DEV_AGENT}",
                role=Role.DEV,
                cwd=worktree,
                first_prompt=prompt,
                display_name=self._dev_name(command.lab_id),
                story_id=command.story_id,
            )
        )

    def _spec_path(self, unit: WorkUnit, story: Story, worktree: Path) -> str | None:
        """The story spec the worktree holds, as the Dev Agent reads it; None on a first run."""
        found = self._specs(worktree, unit, story)
        return found[0].relative_to(worktree).as_posix() if found else None

    def _dev_name(self, lab_id: str) -> str | None:
        """The Dev Agent's display name the DM chose, from the Lab's own record."""
        for record in self._records.records(LABS_LOG):
            if record.kind == LAB_CREATED and record.fields.get("lab_id") == lab_id:
                return str(record.fields.get("dev_name") or "") or None
        return None


def _same_story(other: dict, entry: dict) -> bool:
    """True for another entry of this Story: a Story has one worktree at a time (AD-8)."""
    return (other.get("kind"), other.get("story_id")) == (entry["kind"], entry["story_id"])


def _worktree_kind(kind: str) -> str:
    """The `worktrees.json` kind for a plan Story kind: a setup Story says `setup`, every other `story`."""
    return SETUP if kind == SETUP else "story"
