"""What the board sync writes and when it is behind: the field text, the issue body, the cache name (AD-11, FR-6).

The board mirrors the Ticket Tree, so the titles and the Story's own words come from the BMAD files the
plan points at. Nothing here writes a plan or a BMAD file, and nothing here sets a Story status.
"""

import re
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Any

from celestia.shared.domain.constants.requests import DONE, MERGE
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit

# `.factory/` and `registry/` names, as `06-data-modeling/` and `github.md` write them.
BOARD = "board.json"
BOARD_PROBLEM = "board:sync"
EPIC_FIELD = "Epic"
ORDER_FIELD = "Order"
STATUS_FIELD = "Status"
STORIES = "stories.yaml"
UNIT_SEPARATOR = " · "
_PROJECT_FLOW = "project"
_MISSING_BOARD = re.compile(
    r"could not resolve to a projectv2\b|^gh project: http 404\b",
    re.IGNORECASE,
)
# BMAD writes the Epic as `### Epic 3:` under `## Epic List`, and may write `## Epic 3:` elsewhere.
_EPIC_HEADING = re.compile(r"^#{1,6} Epic ([1-9]\d*): (.+?)\s*$")
_STORY_HEADING = re.compile(r"^#{1,6} Story ([1-9]\d*)\.([1-9]\d*): (.+?)\s*$")
_HEADING = re.compile(r"^# (?!#)(.+?)\s*$")


def board_is_missing(message: str) -> bool:
    """True when GitHub's answer says the configured ProjectV2 does not exist (D13).

    Only an absent board is an onboarding ask; a refused token or a rate limit keeps its health problem
    and writes no item.
    """
    return _MISSING_BOARD.search(message) is not None


def story_key(story_id: str) -> str:
    """The outside-action key of a Story's issue; the marker carries it, so a lost cache finds the issue."""
    return f"board:story:{story_id}"


def last_plan_merge(records: Iterable[Record]) -> datetime | None:
    """The newest `request.done` of a `merge`: the plan change the board has to catch up with."""
    moments = [
        moment
        for record in records
        if record.kind == DONE and record.fields.get("action") == MERGE
        for moment in (_moment(record.time),)
        if moment is not None
    ]
    return max(moments, default=None)


def board_is_behind(synced_at: str | None, last_plan_merge_time: datetime | None) -> bool:
    """True when the cache is older than the last Plan merge, or names no usable time.

    A missing cache is behind as soon as one Plan PR has merged, which is how a failed sync retries on
    the next loop. Before the first merge there is nothing to catch up with.
    """
    if last_plan_merge_time is None:
        return False
    synced = _moment(synced_at)
    return synced is None or synced < last_plan_merge_time


def board_owner_of(owner: str | None, login: str) -> str:
    """The board's owner: `board_owner` when it names one, else the User's login (RD-7)."""
    return owner or login


def belongs_to_board(document: Mapping[str, Any] | None, owner: str, project_number: int) -> bool:
    """True when the cache names this board: its owner and project number are the configured ones.

    A cache of another board holds item ids of another project, so a write from it would land on the
    wrong project's item. The number is compared as text: a cache that wrote `"3"` and a config that
    holds `3` name one board, and a strict compare would hand every Story a second card.
    """
    if not isinstance(document, Mapping):
        return False
    return _text(document.get("owner")) == _text(owner) and _text(document.get("project_number")) == _text(
        project_number
    )


def story_issue(
    document: Mapping[str, Any] | None, owner: str, project_number: int, story_id: str
) -> int | None:
    """The issue the cache names for one Story, or None: another board's cache names no issue here.

    `board.json` is the only Story → issue map (`06-data-modeling/board.jsonc`), so a Story PR's link
    comes from it. A cache with no item for the Story answers None, and the PR opens without the line:
    the link is a convenience, never a gate on opening a PR (D6).
    """
    if not belongs_to_board(document, owner, project_number):
        return None
    items = document.get("items")
    if not isinstance(items, list):
        return None
    for item in items:
        if not isinstance(item, Mapping) or item.get("story_id") != story_id:
            continue
        issue = item.get("issue")
        if isinstance(issue, int) and not isinstance(issue, bool):
            return issue
    return None


def _text(value: object) -> str:
    return "" if value is None else str(value)


def cache_synced_at(document: Mapping[str, Any] | None, owner: str, project_number: int) -> str | None:
    """The cache's own time for this board; None when it is absent, or names another owner or project."""
    if not belongs_to_board(document, owner, project_number):
        return None
    synced = document.get("synced_at")
    return synced if isinstance(synced, str) else None


def unit_title(unit: WorkUnit, document: str | None) -> str:
    """`<unit id> · <unit title>`, or the unit id alone when the document names no title for it."""
    title = _epic_title(unit, document) if unit.flow == _PROJECT_FLOW else _spec_title(document)
    return f"{unit.id}{UNIT_SEPARATOR}{title}" if title else unit.id


def project_story_text(story: Story, document: str | None) -> str:
    """The Story's own paragraph under its `### Story` heading in `epics.md`; "" when it has none.

    BMAD writes the heading as `### Story 3.6:` and the plan writes the Story's id as `3-6`.
    """
    lines = _lines(document)
    for index, line in enumerate(lines):
        heading = _STORY_HEADING.match(line)
        if heading is not None and f"{heading.group(1)}-{heading.group(2)}" == story.id:
            return _paragraph(lines[index + 1 :])
    return ""


def quick_story_text(story: Story, document: object) -> str:
    """The Story's `description` in `stories.yaml`; "" when the file is not a list or names no entry."""
    if not isinstance(document, list):
        return ""
    identifier = story.id.rsplit(".", 1)[-1]
    for entry in document:
        if isinstance(entry, dict) and entry.get("id") == identifier:
            description = entry.get("description")
            return description.strip() if isinstance(description, str) else ""
    return ""


def issue_body(epic_label: str, story: Story, text: str) -> str:
    """The issue body: the plan's facts, then the Story's own words when the sync read some."""
    lines = [f"{EPIC_FIELD}: {epic_label}", f"{ORDER_FIELD}: {story.order}", f"Kind: {story.kind}"]
    body = "\n".join(lines)
    return f"{body}\n\n{text}" if text else body


def _epic_title(unit: WorkUnit, document: str | None) -> str:
    """The title of the `Epic <n>:` heading with the unit's own number, never another Epic's."""
    number = unit.id.removeprefix("epic-")
    for line in _lines(document):
        heading = _EPIC_HEADING.match(line)
        if heading is not None and heading.group(1) == number:
            return heading.group(2)
    return ""


def _spec_title(document: str | None) -> str:
    """The H1 of a quick unit's `SPEC.md`: the spec folder's own name for the requirement."""
    for line in _lines(document):
        heading = _HEADING.match(line)
        if heading is not None:
            return heading.group(1)
    return ""


def _paragraph(lines: list[str]) -> str:
    """The first block of text after a heading: its blank lines skipped, then lines to the next blank."""
    text: list[str] = []
    for line in lines:
        if not line.strip():
            if text:
                break
            continue
        text.append(line.strip())
    return " ".join(text)


def _lines(document: str | None) -> list[str]:
    return [] if document is None else document.splitlines()


def _moment(text: object) -> datetime | None:
    """A record or cache time in UTC; None when the text names no readable time."""
    if not isinstance(text, str) or not text:
        return None
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    return moment.replace(tzinfo=moment.tzinfo or UTC).astimezone(UTC)
