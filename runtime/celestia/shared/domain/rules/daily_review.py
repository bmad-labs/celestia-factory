"""FR-23: the one `daily-review` item the Operations Director gets each local day.

The item points at the day's report page and never carries the report: the Operations Director reads the
day's records and writes the page. The request id names the day, so the store answers the first write and
a second loop of the same day writes nothing.
"""

from collections.abc import Sequence
from datetime import datetime

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.inbox import ITEM, RUNNER, summary
from celestia.shared.domain.rules.wiki import FACTORY_FOLDER
from celestia.shared.domain.types.github_objects import OpenPull

DAILY_REVIEW = "daily-review"
REPORT_FOLDER = "reports"
# `inbox.item` `detail` holds at most 4000 characters.
DETAIL_LIMIT = 4000
OPERATIONS_DIRECTOR = str(Role.OPERATIONS_DIRECTOR)


def daily_request_id(day: str) -> str:
    """`runner:daily-review:<day>`: one key per local day, so the first write of the day is the only one."""
    return f"{RUNNER}:{DAILY_REVIEW}:{day}"


def report_page(day: str) -> str:
    """`reports/<day>.md`: the Factory Wiki page the day's report lands on (FR-23)."""
    return f"{REPORT_FOLDER}/{day}.md"


def daily_review_item(day: str, now: datetime, waiting: Sequence[OpenPull]) -> Record:
    """The day's one `daily-review` item: the day, the page to write, and the Wiki folder to read.

    `waiting` are the shared PRs that wait to merge; with none, the item carries no list.
    """
    text = f"Daily review for {day}: write {report_page(day)} from the day's records."
    fields = {
        "to": OPERATIONS_DIRECTOR,
        "item": DAILY_REVIEW,
        "ref": FACTORY_FOLDER,
        "summary": summary(text),
    }
    if waiting:
        listed = "\n".join(f"- PR #{pull.number} on `{pull.branch}`" for pull in waiting)
        fields["detail"] = f"Open shared PRs that wait to merge:\n{listed}"[:DETAIL_LIMIT]
    return Record.create(RUNNER, ITEM, daily_request_id(day), fields, now)
