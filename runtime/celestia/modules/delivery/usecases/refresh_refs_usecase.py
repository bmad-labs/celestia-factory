from dataclasses import replace
from pathlib import Path

from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.usecases.gate_worktree import open_gate_worktree
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH, STAGING_BRANCH
from celestia.shared.domain.entities.story import BlueprintRef, Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.rules.blueprint_drift import section_hashes
from celestia.shared.domain.rules.blueprint_refs import same_but_hashes, with_new_hashes
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SHORT_SHA = 12


class RefreshRefsUseCase:
    """`refresh-refs`: write on `staging`, with no PR, the hashes of the sections the PO checked (AD-19).

    The hashes come from `sha`, the `staging` commit the PO read. A named section that differs at the tip
    is one the PO did not read, so nothing is written. Only the named Stories change.
    """

    def __init__(
        self,
        git: GitApi,
        app_token: AppTokenApi,
        plan: PlanRepository,
        gate: Path,
        worktree: Path,
        *,
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._git = git
        self._app_token = app_token
        self._plan = plan
        self._gate = gate
        self._worktree = worktree
        self._layout = layout

    def execute(self, request: ExecuteRequestRequest) -> tuple[str, str]:
        """The outcome text and the outside key of the commit."""
        sha = request.sha
        if not request.story_ids or sha is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "story_ids, sha: a refresh-refs names the Stories and the `staging` commit you checked",
            )
        story_ids = tuple(dict.fromkeys(request.story_ids))
        self._fetch()
        if self._git.merge_base(self._gate, sha, REMOTE_STAGING_BRANCH) != sha:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"sha: {sha[:SHORT_SHA]} is not on the history of `{STAGING_BRANCH}`; fetch, check the "
                f"sections at the `{STAGING_BRANCH}` commit and send that SHA",
            )
        try:
            written = self._write(story_ids, sha)
        except FactoryError as error:
            if error.error_code is not ErrorCode.PUSH_REJECTED:
                raise
            # Someone pushed `staging` between the fetch and the push: compare and write once more.
            self._fetch()
            written = self._write(story_ids, sha)
        if written is None:
            return (
                f"nothing to write: the plan already holds the hashes of {sha[:SHORT_SHA]}",
                f"refresh-refs:{sha}",
            )
        stories, commit = written
        outcome = (
            f"the hashes of {', '.join(stories)} on `{STAGING_BRANCH}` now match {sha[:SHORT_SHA]}; "
            f"commit {commit[:SHORT_SHA]}"
        )
        return outcome, f"refresh-refs:{commit}"

    def _fetch(self) -> None:
        self._git.fetch(self._gate, self._app_token.current())

    def _write(self, story_ids: tuple[str, ...], sha: str) -> tuple[list[str], str] | None:
        """The Stories written and the pushed commit; None when the plan already matches `sha`."""
        units, stories = self._tip_plan()
        known = {story.id: story for story in stories}
        unknown = [story_id for story_id in story_ids if story_id not in known]
        if unknown:
            raise FactoryError(
                ErrorCode.UNKNOWN_STORY,
                f"{', '.join(unknown)}: not in `{self._layout.plan_index}` on `{STAGING_BRANCH}`",
            )
        refs = [ref for story_id in story_ids for ref in known[story_id].blueprint_refs]
        checked = self._hashes(sha, refs)
        current = self._hashes(REMOTE_STAGING_BRANCH, refs)
        sections = sorted({_section(ref) for ref in refs})
        gone = [section for section in sections if section not in checked or section not in current]
        if gone:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"{', '.join(gone)}: not on `{STAGING_BRANCH}`; change these `blueprint_refs` by Plan PR",
            )
        stale = [
            known[story_id]
            for story_id in story_ids
            if any(ref.sha256 != checked[_section(ref)] for ref in known[story_id].blueprint_refs)
        ]
        if not stale:
            return None
        moved = [section for section in sections if current[section] != checked[section]]
        if moved:
            raise FactoryError(
                ErrorCode.STALE_BASE,
                f"{', '.join(moved)} changed on `{STAGING_BRANCH}` after {sha[:SHORT_SHA]}; check the "
                "sections again and send the new SHA with a new request id",
            )
        return [story.id for story in stale], self._push(units, stories, stale, checked)

    def _tip_plan(self) -> tuple[list[WorkUnit], list[Story]]:
        text = self._git.file_at(self._gate, REMOTE_STAGING_BRANCH, self._layout.plan_index)
        if text is None:
            raise FactoryError(
                ErrorCode.PLAN_INVALID, f"`{self._layout.plan_index}` is not on `{STAGING_BRANCH}`"
            )
        return self._plan.entries(text)

    def _hashes(self, ref: str, refs: list[BlueprintRef]) -> dict[str, str]:
        """The hash at `ref` of each referenced section; a section `ref` does not hold has no entry."""
        texts = {doc: self._git.file_at(self._gate, ref, doc) for doc in dict.fromkeys(r.doc for r in refs)}
        return section_hashes({doc: text for doc, text in texts.items() if text is not None}, refs)

    def _push(
        self,
        units: list[WorkUnit],
        stories: list[Story],
        stale: list[Story],
        checked: dict[str, str],
    ) -> str:
        """One commit on `staging` that holds the new hashes and nothing else."""
        open_gate_worktree(self._git, self._gate, self._worktree, REMOTE_STAGING_BRANCH)
        path = self._worktree / self._layout.plan_index
        # No newline translation: a plan with CRLF lines must come back byte for byte.
        before = path.read_text(encoding="utf-8", newline="")
        after: str | None = before
        for story in stale:
            hashes = {ref.sha256: checked[_section(ref)] for ref in story.blueprint_refs}
            after = with_new_hashes(after, story.id, hashes) if after is not None else None
        expected = [_renewed(story, checked) if story in stale else story for story in stories]
        if (
            after is None
            or not same_but_hashes(before, after)
            or self._plan.entries(after) != (units, expected)
        ):
            raise FactoryError(
                ErrorCode.PLAN_INVALID,
                f"The runner cannot change only the hashes in `{self._layout.plan_index}`; change them by "
                "Plan PR",
            )
        path.write_text(after, encoding="utf-8", newline="")
        commit = self._git.commit_all(
            self._worktree,
            f"chore(plan): renew the Blueprint hashes of {', '.join(story.id for story in stale)}",
            self._app_token.identity(),
        )
        self._git.push(self._worktree, STAGING_BRANCH, self._app_token.current())
        return commit


def _section(ref: BlueprintRef) -> str:
    return f"{ref.doc}#{ref.anchor}"


def _renewed(story: Story, checked: dict[str, str]) -> Story:
    refs = tuple(replace(ref, sha256=checked[_section(ref)]) for ref in story.blueprint_refs)
    return replace(story, blueprint_refs=refs)
