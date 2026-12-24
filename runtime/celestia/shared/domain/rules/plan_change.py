"""AD-16's two Plan PR paths: a change inside an approved unit, and everything else (Story 5.10).

FR-5 asks the User to approve the first split and each new work unit, not every Story edit. A Plan PR
that stays inside one work unit the User already approved merges on the Review Lead's verdict; a new
unit, a change to another unit, or a unit with no `approved_by:` still takes a Decision Record.

A spec change inside a running Story is the one case the Review Lead cannot settle: the Story's own
build and grade read that spec, so the Plan PR is Bronze until the Delivery Manager parks it.
"""

from dataclasses import dataclass, replace

from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.story_spec import story_of_spec
from celestia.shared.domain.types.product_layout import ProductLayout

Entries = tuple[list[WorkUnit], list[Story]]


@dataclass(frozen=True)
class DependencyChange:
    """One Story whose `depends_on` the head plan changes: its id and both lists.

    `is_new` marks a Story the base plan does not hold: its first `depends_on` is a plan fact, not a
    change, so the dependency report leaves it out (D13).
    """

    story_id: str
    before: tuple[str, ...]
    after: tuple[str, ...]
    is_new: bool = False


def stay_refusal(base: Entries, head: Entries, unit: str) -> str | None:
    """Why the head plan leaves one approved work unit, or None when every change stays inside it.

    `base` is the plan the PR branched from and `head` the plan it carries. A unit counts as approved
    only when both copies hold `approved_by:`, because a branch cut before the approval would otherwise
    merge the line away.
    """
    base_units = {entry.id: entry for entry in base[0]}
    head_units = {entry.id: entry for entry in head[0]}
    added = next((entry_id for entry_id in head_units if entry_id not in base_units), None)
    if added is not None:
        return f"it adds work unit {added}, which needs a Decision Record"
    before, after = base_units.get(unit), head_units.get(unit)
    if before is None:
        return f"work unit {unit} is not in the plan on `staging`"
    if after is None:
        return f"it removes work unit {unit}"
    if before.approved_by is None:
        return f"work unit {unit} has no `approved_by:`, so the User has not approved it"
    if after.approved_by is None:
        return f"the branch predates the `approved_by:` line of work unit {unit}; rebase on `staging`"
    if replace(before, approved_by=None) != replace(after, approved_by=None):
        return f"it changes work unit {unit} itself, not only its Stories"
    return _story_refusal(base[1], head[1], unit)


def _story_refusal(base: list[Story], head: list[Story], unit: str) -> str | None:
    """Why a Story the PR adds, removes, edits or reorders belongs to another unit; None when all are `unit`.

    `order` is the position in the whole list, so a Story added in front moves every later one. That is no
    change to them: another unit's Stories count as reordered only among themselves.
    """
    before = {story.id: story for story in base}
    after = {story.id: story for story in head}
    for story_id in sorted(before.keys() ^ after.keys()):
        story = before.get(story_id) or after[story_id]
        if story.unit != unit:
            return f"it changes Story {story_id} of work unit {story.unit}"
    for story_id in sorted(before.keys() & after.keys()):
        old, new = before[story_id], after[story_id]
        if replace(old, order=new.order) == new:
            continue
        other = old.unit if old.unit != unit else new.unit
        if other != unit:
            return f"it changes Story {story_id} of work unit {other}"
    others_before = [(story.unit, story.id) for story in base if story.unit != unit]
    others_after = [(story.unit, story.id) for story in head if story.unit != unit]
    if others_before != others_after:
        return "it changes the order of the Stories of other work units"
    return None


def running_specs(
    paths: tuple[str, ...], runs: list[Run], layout: ProductLayout
) -> tuple[tuple[str, str], ...]:
    """Each `(Story id, spec path)` pair whose Story is running while the PR changes its spec.

    A parked or merged Story holds nothing, so its spec may change (AD-20); a `merging` Story still owns
    the SHA its merge reads.
    """
    running = {run.story_id for run in runs if run.story_id and run.running()}
    found = []
    for path in paths:
        story_id = story_of_spec(path, layout)
        if story_id is not None and story_id in running:
            found.append((story_id, path))
    return tuple(found)


def removed_running(base: list[Story], head: list[Story], runs: list[Run]) -> tuple[str, ...]:
    """Each Story the head plan drops while its run still holds a Lab; parked and merged Stories may go."""
    running = {run.story_id for run in runs if run.story_id and run.running()}
    kept = {story.id for story in head}
    return tuple(story.id for story in base if story.id in running and story.id not in kept)


def changed_dependencies(base: list[Story], head: list[Story]) -> tuple[DependencyChange, ...]:
    """Each Story of `head` whose `depends_on` differs from `base`, in Story-id order.

    A Story `head` drops is not reported: its absence is the plan's own change, not a dependency it now
    has. A Story the head adds is marked `is_new`, because its first dependency is no change against the
    previous plan revision. `depends_on` is a set of requirements, so a reordering alone is not a change.
    """
    before = {story.id: story.depends_on for story in base}
    changes = []
    for story in head:
        earlier = before.get(story.id, ())
        if set(earlier) != set(story.depends_on):
            changes.append(DependencyChange(story.id, earlier, story.depends_on, story.id not in before))
    return tuple(sorted(changes, key=lambda change: change.story_id))
