"""FR-22, D24: the two Wikis, their pages, and the proposal files the Librarian reads.

A Wiki is a folder of Markdown pages with an `index.md` and a `log.md` the runner keeps. A page is a name
inside that folder, never a path outside it. A lesson is a section whose heading names one, and its
evidence is the links it carries. These are the pure rules; the module raises the error codes.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_files import lab_of

FACTORY_WIKI = "factory"
FACTORY_FOLDER = "wiki"
LABS_ROOT = "labs"
INDEX_PAGE = "index.md"
LOG_PAGE = "log.md"
ARCHIVE_FOLDER = "archive"
PROPOSAL_FOLDER = "wiki-proposals"
PROPOSAL_INDEX = "wiki-proposals/index.jsonl"
PROPOSED = "wiki.proposed"
CLOSED = "wiki.proposal-closed"
LAB_WIKI = re.compile(r"^lab-[1-9][0-9]*$")
# The `_api.json` proposal pattern: the file name of one proposal.
PROPOSAL_SLUG = re.compile(r"^[a-z0-9-]+$")
# The `_api.json` page pattern: a name inside the wiki, so an absolute path and `..` never match.
PAGE_NAME = re.compile(r"^[a-z0-9][a-z0-9/_-]*\.md$")
# A path or a link; a pasted file body is far longer. The design fixes no number for an evidence ref.
EVIDENCE_MAX_LENGTH = 2048
_HEADING = re.compile(r"^(?P<hashes>#{1,6})\s+(?P<title>.+?)\s*#*\s*$")
_LESSON = "lesson"


@dataclass(frozen=True)
class LessonSection:
    """A lesson of a page or a proposal: the heading that names it and the body under it."""

    heading: str
    body: str


def is_lab_wiki(wiki: str) -> bool:
    """True for a Lab id (`lab-1`), the other kind of Wiki the API takes."""
    return LAB_WIKI.fullmatch(wiki) is not None


def wiki_folder(wiki: str) -> str:
    """The wiki folder of the Factory Wiki or a Lab Wiki, relative to `.factory/` (D24)."""
    return FACTORY_FOLDER if wiki == FACTORY_WIKI else f"{LABS_ROOT}/{wiki}/{FACTORY_FOLDER}"


def page_problem(page: str) -> str | None:
    """Why `page` is not a page name inside the wiki folder, or None when it is."""
    if PAGE_NAME.fullmatch(page) is None:
        return f"page: {page} is not a page name inside the wiki; give a name like `testing/seed-user.md`"
    if page in (INDEX_PAGE, LOG_PAGE):
        return f"page: {page} is the wiki's own file; the runner writes it"
    if page.split("/")[0] == ARCHIVE_FOLDER:
        return f"page: {page} is inside archive/; nothing in archive/ is replaced"
    return None


def evidence_problem(evidence: Iterable[str]) -> str | None:
    """Why an evidence ref is not a path or a link, or None when every ref is one."""
    for ref in evidence:
        if "\n" in ref or "\r" in ref:
            return "evidence: a ref holds a line break; give the path or the link, never the file body"
        if len(ref) > EVIDENCE_MAX_LENGTH:
            return f"evidence: a ref is {len(ref)} characters; the limit is {EVIDENCE_MAX_LENGTH}"
    return None


def write_refusal(agent_id: str, role: Role, wiki: str) -> str | None:
    """Why this caller may not write this Wiki, or None when it may (FR-22).

    A Lab Wiki takes that Lab's Agents and the Delivery Manager. The Factory Wiki's one writer is the
    Librarian: the Operations Director. Every other Role is refused, and sends a Wiki Proposal instead.
    """
    if wiki == FACTORY_WIKI:
        if role is Role.OPERATIONS_DIRECTOR:
            return None
        return "The Factory Wiki is the Librarian's; send a Wiki Proposal with `celestia wiki propose`"
    if role is Role.DELIVERY_MANAGER:
        return None
    if lab_of(agent_id) == wiki:
        return None
    return f"{wiki} is not your Lab's Wiki; a Lab Wiki takes that Lab's Agents and the Delivery Manager"


def proposal_path(slug: str) -> str:
    """`wiki-proposals/<slug>.md`: where one proposal waits for the Librarian (FR-22)."""
    return f"{PROPOSAL_FOLDER}/{slug}.md"


def close_request_id(agent_id: str, proposal_id: str) -> str:
    """`<agent>:wiki-close:<proposal id>`: the key of the one record that closes a proposal (FR-22).

    The key is derived, so a retried write appends no second close: the store answers the first record.
    """
    return f"{agent_id}:wiki-close:{proposal_id}"


def close_problem(records: Sequence[Record], proposal_id: str) -> str | None:
    """Why this proposal cannot be closed now, or None when it is open.

    A proposal closes once. A close under any key refuses a second one; the caller that retries its own
    close is answered from the store's first record before this check runs.
    """
    if not any(record.kind == PROPOSED and record.id == proposal_id for record in records):
        return (
            f"proposal_id: {proposal_id} is not a Wiki Proposal; "
            "list them with `celestia records tail --record wiki-proposals`"
        )
    closing = next(
        (
            record
            for record in records
            if record.kind == CLOSED and record.fields.get("proposal_id") == proposal_id
        ),
        None,
    )
    if closing is None:
        return None
    return (
        f"proposal_id: {proposal_id} is closed already by `{closing.request_id}`; a Wiki Proposal closes once"
    )


def slug_problem(slug: str) -> str | None:
    """Why `slug` is not one proposal's file name, or None when it is."""
    if PROPOSAL_SLUG.fullmatch(slug) is None:
        return f"slug: {slug} is not a proposal name; give lower-case letters, digits and hyphens"
    return None


def index_text(pages: Sequence[str]) -> str:
    """`index.md`: every page, sorted, one link each, so the wiki is readable from one page."""
    links = [f"- [{page}]({page})" for page in sorted(pages)]
    return "\n".join(["# Index", "", *links]) + "\n" if links else "# Index\n"


def log_line(moment: datetime, line: str) -> str:
    """One `log.md` line: when the page changed, then the writer's own line."""
    stamp = moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    return f"- {stamp} {line}"


def lesson_sections(text: str) -> tuple[LessonSection, ...]:
    """Every lesson of `text`: a heading that names one, and its body until the next heading.

    A deeper heading stays in the body, so a lesson may carry its own subsections and their links.
    """
    sections: list[LessonSection] = []
    heading: str | None = None
    level = 0
    body: list[str] = []
    for line in text.splitlines():
        match = _HEADING.match(line)
        if match is not None:
            if heading is not None and len(match["hashes"]) <= level:
                sections.append(LessonSection(heading, "\n".join(body)))
                heading, level, body = None, 0, []
            if heading is None and _LESSON in match["title"].casefold():
                heading, level = match["title"], len(match["hashes"])
                continue
        if heading is not None:
            body.append(line)
    if heading is not None:
        sections.append(LessonSection(heading, "\n".join(body)))
    return tuple(sections)
