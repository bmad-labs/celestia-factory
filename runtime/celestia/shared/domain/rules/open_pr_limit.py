"""D34, FR-5, FR-26: work of the same kind shares one PR.

One work unit has at most one open Plan PR, and one author Role has at most one open Blueprint Change PR
of each grade. `pr open` reads both limits from this module, and the daily review lists the shared PRs that
still wait.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import replace
from pathlib import PurePosixPath

from celestia.shared.domain.constants.branches import PLAN_BRANCH_PREFIX
from celestia.shared.domain.constants.labels import MANUAL_LABEL
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.rules.blueprint_grade import blueprint_grade
from celestia.shared.domain.rules.blueprint_review import BlueprintReview
from celestia.shared.domain.rules.blueprint_section import unfenced_headings
from celestia.shared.domain.rules.plan_change import Entries
from celestia.shared.domain.rules.protected_path import BLUEPRINT_BRANCH, PROPOSAL_BRANCH
from celestia.shared.domain.rules.story_spec import quick_unit, story_of_spec
from celestia.shared.domain.types.github_objects import OpenPull
from celestia.shared.domain.types.product_layout import ProductLayout

# The branch kinds that collect several changes in one PR; a Story and a Setup branch hold one Story.
SHARED_PR_PREFIXES = (PLAN_BRANCH_PREFIX, BLUEPRINT_BRANCH, PROPOSAL_BRANCH)
# BMAD writes `### Epic 3:` under `## Epic List` and `## Epic 3:` for the Epic's own section.
_HEADING = re.compile(r"^(#{1,6}) +(?:Epic ([1-9]\d*)\b)?")


def plan_pr_units(
    base: Entries,
    head: Entries,
    changed: Iterable[str],
    epics: tuple[str | None, str | None],
    layout: ProductLayout,
) -> frozenset[str]:
    """The work units a Plan PR changes; empty when nothing names one.

    `base` and `head` are the plan where the branch parted and at its head, `changed` the paths between
    them, and `epics` the text of `epics.md` at both.
    """
    before, after = ({unit.id: unit for unit in entries[0]} for entries in (base, head))
    units = {unit for unit in before.keys() | after.keys() if before.get(unit) != after.get(unit)}
    units |= _differing(_stories_by_unit(base[1]), _stories_by_unit(head[1]))
    for number in _differing(_epic_sections(epics[0]), _epic_sections(epics[1])):
        units.add(f"epic-{number}")
    context = layout.epic_context_pattern()
    for path in changed:
        story_id = story_of_spec(path, layout)
        if story_id is not None:
            units.add(quick_unit(story_id) if "." in story_id else f"epic-{story_id.split('-', 1)[0]}")
        if match := context.fullmatch(path):
            units.add(f"epic-{match[1]}")
        candidate = PurePosixPath(path)
        if candidate.is_relative_to(layout.specs):
            folder, *below = candidate.relative_to(layout.specs).parts
            if below and folder.startswith("spec-"):
                units.add(folder)
    return frozenset(units)


def shared_grade(
    new_paths: Iterable[str],
    open_paths: Iterable[str],
    open_review: BlueprintReview | None,
    layout: ProductLayout,
) -> str | None:
    """The grade a new and an open Blueprint Change PR both have; None when two grades differ.

    A new PR has no review yet, so its files give its grade. An open one counts its review at the head, so
    a Gold change never joins a PR that is Bronze by a conflict.
    """
    grade = blueprint_grade(new_paths, layout, None)
    return grade if blueprint_grade(open_paths, layout, open_review) == grade else None


def waiting_shared_pulls(pulls: Iterable[OpenPull]) -> tuple[OpenPull, ...]:
    """The shared Factory PRs that wait to merge: not a draft, and not one only the User can merge."""
    manual = MANUAL_LABEL.casefold()
    return tuple(
        pull
        for pull in pulls
        if pull.by_factory
        and pull.branch.startswith(SHARED_PR_PREFIXES)
        and not pull.is_draft
        and manual not in (label.casefold() for label in pull.labels)
    )


def _differing[Key](before: dict[Key, object], after: dict[Key, object]) -> set[Key]:
    return {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)}


def _stories_by_unit(stories: Sequence[Story]) -> dict[str, list[Story]]:
    """Each unit's Stories in their order among themselves: a Story of another unit moves no one."""
    units: dict[str, list[Story]] = {}
    for story in stories:
        units.setdefault(story.unit, []).append(replace(story, order=0))
    return units


def _epic_sections(text: str | None) -> dict[str, list[str]]:
    """The text of every `Epic <n>` section, each up to the next heading of its level or above."""
    sections: dict[str, list[list[str]]] = {}
    open_sections: list[tuple[int, list[str]]] = []
    lines_of_text = (text or "").splitlines()
    heading_lines = {index for index, _, _ in unfenced_headings(lines_of_text)}
    for index, line in enumerate(lines_of_text):
        heading = _HEADING.match(line) if index in heading_lines else None
        if heading is not None:
            level = len(heading[1])
            open_sections = [(depth, lines) for depth, lines in open_sections if depth < level]
            if heading[2] is not None:
                lines: list[str] = []
                sections.setdefault(heading[2], []).append(lines)
                open_sections.append((level, lines))
        for _, lines in open_sections:
            lines.append(line)
    return {number: ["\n".join(lines).rstrip() for lines in found] for number, found in sections.items()}
