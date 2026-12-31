import logging
import shutil
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar

from celestia.modules.publishing.commands.publish_wiki_command import PublishWikiCommand
from celestia.modules.publishing.usecases.wiki_pages import factory_wiki_pages
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import (
    REMOTE_STAGING_BRANCH,
    STAGING_BRANCH,
    WIKI_WORKTREE,
)
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.wiki_publish_repository import WikiPublishRepository
from celestia.shared.domain.repositories.wiki_repository import WikiRepository
from celestia.shared.domain.rules.github_writes import agent_marker, label_category
from celestia.shared.domain.rules.inbox import RUNNER
from celestia.shared.domain.rules.wiki_publish import (
    wiki_branch,
    wiki_digest,
    wiki_key,
    wiki_publish_only,
)
from celestia.shared.domain.types.github_objects import NewPullRequest, PullRequest
from celestia.shared.domain.types.wiki_publish import (
    WikiPublishPending,
    WikiPublishState,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# The one check run that lets the merge gate accept a Wiki publish PR (AD-16, `github.md`).
CHECK_RUN = "factory/graded"
TITLE = "wiki: publish {day}"
logger = logging.getLogger(__name__)


class PublishWikiHandler:
    """`PublishWikiCommand`: copy `.factory/wiki/` to `factory_wiki_path` and merge it to `staging` (D17).

    The copy is committed on `wiki/<date>` in the gate's own `wiki/` worktree, checked path by path
    with `wiki_publish_only`, pushed, opened as one PR to `staging`, given the `factory/graded` check
    and squash-merged. The tree the plan is read from is not touched: a refused publish leaves the
    Story specs where the last board sync put them, so no claim reads a stale `done`. The outside key
    is `wiki:<date>:<head sha>`: a publish a crash cut in half is finished by the next trigger from
    the open PR, not closed a second time. A Lab Wiki is a different folder and is never read here.
    """

    command_type: ClassVar[type[PublishWikiCommand]] = PublishWikiCommand

    def __init__(
        self,
        git: GitApi,
        app_token: AppTokenApi,
        github: GitHubApi,
        config: ConfigRepository,
        wiki: WikiRepository,
        states: WikiPublishRepository,
        origin_url: str,
        gate: Path,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._git = git
        self._app_token = app_token
        self._github = github
        self._config = config
        self._wiki = wiki
        self._states = states
        self._origin_url = origin_url
        self._gate = gate
        self._now = now

    def execute(self, command: PublishWikiCommand) -> None:
        logger.info("publishing the Factory Wiki (%s)", command.reason)
        prefix = self._config.load().factory.factory_wiki_path
        if not prefix.strip("/"):
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                "`factory_wiki_path` is empty; name the folder the Factory Wiki is published to",
            )
        state = self._states.read()
        if state.pending is not None:
            self._finish(state.pending, state, prefix)
            return
        self._cut(state, prefix)

    def _cut(self, state: WikiPublishState, prefix: str) -> None:
        """One publish from the Wiki as it reads now; nothing is written when the digest is unchanged."""
        pages = factory_wiki_pages(self._wiki)
        digest = wiki_digest(pages)
        if digest == state.digest:
            return
        if not pages:
            # A Wiki nobody wrote yet: record the empty digest so the gate stops asking (AD-4).
            self._states.save(replace(state, digest=digest))
            return
        self._publish(_local_day(self._now()), pages, state, prefix)

    def _publish(self, day: str, pages: Mapping[str, str], state: WikiPublishState, prefix: str) -> None:
        """Commit the pages on the day's branch, push it, and merge its PR."""
        digest = wiki_digest(pages)
        worktree = self._worktree(day)
        self._copy(worktree, prefix, pages)
        head = self._commit(worktree, day)
        self._check_paths(head, prefix)
        pending = WikiPublishPending(day, digest, wiki_key(day, head))
        # Written before the push: a crash after it leaves the key the next trigger finds the PR by.
        self._states.save(replace(state, pending=pending))
        with_token(self._app_token, lambda token: self._git.push(worktree, wiki_branch(day), token))
        pr = self._github.find_pr(wiki_branch(day)) or self._open(pending, prefix)
        # The day has its one PR now, whether or not the merge below lands or is saved.
        self._states.save(replace(state, pending=pending, day=_local_day(self._now())))
        # A PR that a cut publish left open can lack it, and the merge comes before the next watch.
        label_category(self._github, pr.number, wiki_branch(day))
        self._merge(pr.number, head, pending, prefix)
        self._states.save(WikiPublishState(digest=digest, day=_local_day(self._now())))

    def _finish(self, pending: WikiPublishPending, state: WikiPublishState, prefix: str) -> None:
        """Finish a cut publish through its open PR, or clear the state when the cut never landed.

        The publish runs again on the pending day's branch, because `staging` can move after the cut and
        leave the open PR in conflict: a merge at the old head would then fail on every loop.
        """
        found = self._github.find_pr(wiki_branch(pending.day))
        if found is None:
            logger.warning(
                "the %s Wiki publish left no open PR; the next trigger cuts a fresh one", pending.day
            )
            self._states.save(replace(state, pending=None))
            return
        pr = self._github.read_pr(found.number)
        if pr.merged_at is not None:
            merged = _local_day(datetime.fromisoformat(pr.merged_at))
            self._states.save(WikiPublishState(digest=pending.digest, day=merged))
            return
        if pr.is_draft:
            self._github.ready_pr(pr.number)
        self._publish(pending.day, factory_wiki_pages(self._wiki), state, prefix)

    def _commit(self, worktree: Path, day: str) -> str:
        """The publish commit, or HEAD when the branch already holds these pages."""
        if self._git.status(worktree):
            return self._git.commit_all(worktree, TITLE.format(day=day), self._app_token.identity())
        head = self._git.ref_sha(worktree, "HEAD")
        if head is None:
            raise FactoryError(ErrorCode.UNKNOWN, f"the Wiki worktree {worktree} has no commit")
        return head

    def _open(self, pending: WikiPublishPending, prefix: str) -> PullRequest:
        """The one PR to `staging`, its body carrying the marker with the outside key (AD-16)."""
        body = (
            f"Publish the Factory Wiki to `{prefix}` from `.factory/wiki/`.\n\n"
            f"{agent_marker(RUNNER, pending.key)}"
        )
        pr = self._github.open_pr(
            NewPullRequest(
                branch=wiki_branch(pending.day),
                base=STAGING_BRANCH,
                title=TITLE.format(day=pending.day),
                body=body,
            )
        )
        logger.info("Wiki publish PR %s opened", pr.number)
        return pr

    def _merge(self, pr: int, head: str, pending: WikiPublishPending, prefix: str) -> None:
        """Check every path of the PR, post `factory/graded` on its head, then squash-merge at that head."""
        base = self._git.merge_base(self._gate, REMOTE_STAGING_BRANCH, head)
        if base is None:
            raise FactoryError(
                ErrorCode.STALE_BASE,
                f"Wiki publish PR {pr} shares no history with `{STAGING_BRANCH}`; rebase "
                f"`{wiki_branch(pending.day)}` on `{STAGING_BRANCH}` and start again",
            )
        changed = self._git.changed_paths(self._gate, base, head)
        offender = wiki_publish_only(changed, prefix)
        if offender is not None:
            raise FactoryError(
                ErrorCode.PLAN_PATH_REFUSED,
                f"Wiki publish PR {pr} changes {offender}, which is outside `{prefix}`; a Wiki publish "
                "carries the Factory Wiki and nothing else. Keep that change out of the publish",
            )
        self._github.post_check_run(
            CHECK_RUN, head, pending.key, TITLE.format(day=pending.day), f"every path is under `{prefix}`"
        )
        try:
            self._github.merge_pr(pr, head, TITLE.format(day=pending.day))
        except FactoryError as error:
            state = self._github.read_pr(pr)
            if state.merged_at is not None:
                return
            raise FactoryError(
                ErrorCode.GRADE_BLOCKS_MERGE,
                f"GitHub did not merge Wiki publish PR {pr}: {error.message}",
            ) from error

    def _check_paths(self, head: str, prefix: str) -> None:
        """The commit's own paths, before the push: a page name outside the prefix refuses the publish."""
        changed = self._git.changed_paths(self._gate, REMOTE_STAGING_BRANCH, head)
        offender = wiki_publish_only(changed, prefix)
        if offender is not None:
            raise FactoryError(
                ErrorCode.PLAN_PATH_REFUSED,
                f"the Wiki publish changes {offender}, which is outside `{prefix}`; nothing was pushed",
            )

    def _copy(self, worktree: Path, prefix: str, pages: Mapping[str, str]) -> None:
        """Replace the published folder with the Wiki pages, so a removed page leaves the repo too."""
        root = prefix.strip("/")
        target = worktree / root
        if target.exists():
            shutil.rmtree(target)
        for name, text in pages.items():
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def _worktree(self, day: str) -> Path:
        """The gate's `wiki/` worktree, detached at the publish base (D17, `git.md:33`).

        A day branch that origin holds already, such as that of a cut publish, is the start, so the push is
        a fast-forward and the PR shows only what changed since (AD-7). That branch first merges
        `origin/staging`: a squash-merge leaves the branch's commit out of `staging`, so both sides added
        the same pages and the PR would conflict. The worktree is the publish's own: `merge/` stays on `origin/staging`, where the board
        sync leaves the plan and the Story specs the claim path reads.
        """
        if not self._git.is_repository(self._gate):
            with_token(self._app_token, lambda token: self._git.clone(self._origin_url, self._gate, token))
        with_token(self._app_token, lambda token: self._git.fetch(self._gate, token))
        if self._git.ref_sha(self._gate, f"refs/remotes/{REMOTE_STAGING_BRANCH}") is None:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                "origin has no `staging` branch; push `staging` and start again",
            )
        published = self._git.ref_sha(self._gate, f"refs/remotes/origin/{wiki_branch(day)}")
        base = REMOTE_STAGING_BRANCH if published is None else f"origin/{wiki_branch(day)}"
        worktree = self._gate / WIKI_WORKTREE
        if self._git.is_repository(worktree):
            self._git.worktree_detach(worktree)
            self._git.reset_hard(worktree, base)
        else:
            self._git.worktree_prune(self._gate)
            self._git.worktree_add_detached(self._gate, worktree, base)
        if published is not None:
            self._merge_staging(worktree, day)
        return worktree

    def _merge_staging(self, worktree: Path, day: str) -> None:
        """Bring the day's branch up to `staging`; `_copy` then replaces every page a conflict kept."""
        author = self._app_token.identity()
        conflicts = self._git.merge(worktree, REMOTE_STAGING_BRANCH, author)
        if not conflicts:
            return
        left = self._git.merge_keeping_ours(worktree, REMOTE_STAGING_BRANCH, tuple(conflicts), author)
        if left:
            raise FactoryError(
                ErrorCode.STALE_BASE,
                f"`{wiki_branch(day)}` conflicts with `{STAGING_BRANCH}` in {', '.join(left)}",
            )


def _local_day(moment: datetime) -> str:
    return moment.astimezone().date().isoformat()
