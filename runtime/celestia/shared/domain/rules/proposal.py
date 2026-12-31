"""What makes a Proposal good enough for the User to read (FR-25).

A Proposal is one small change to the Factory. The User merges it, or the runner does after the Review
Lead's approve (AD-9, AD-16). The body opens with a plain summary, then holds the evidence the change
stands on, the metric it should move, and the result of running it over past finished Stories. A change
to what a Story costs adds the expected cost and its quality effect. These are the pure
rules; the use case raises `CF101` with the named problem.
"""

import re
from collections.abc import Iterable
from pathlib import PurePosixPath

PROPOSAL_SECTIONS = ("## Evidence", "## Metric", "## Past cases")
COST_SECTION = "## Cost"
# FR-25: a cost Proposal may not expect a drop in these four.
COST_METRICS = ("SM-2", "SM-3", "SM-5", "SM-8")
PROFILE_FOLDER = "profiles"
CONFIG_FILE = "factory.toml"
SKILL_OR_SCRIPT_FOLDERS = ("skills", "scripts")
SCRIPT_SUFFIXES = (".sh",)
# The body says the work no longer takes a turn; a skill edit that keeps every turn is not a cost change.
TURN_WORDS = ("llm turn", "llm-turn")
DIRECTIONS = ("raise", "lower", "keep")
DROP_WORDS = ("drop", "lower", "fall")
COST_PER_STORY = "per finished story"
HEADING = re.compile(r"^#{1,6}\s")
METRIC_ID = re.compile(r"\bSM-[1-9][0-9]*\b")
# A link, a URL, or a path with a folder and a known suffix; a bare file name is not evidence.
LINK_OR_PATH = re.compile(r"\[[^\]]+\]\([^)]+\)|https?://\S+|(?:[\w.-]+/)+[\w.-]+\.(?:md|py|toml|sh)\b")


def proposal_problem(body: str, cost: bool = False) -> str | None:
    """Why `body` is not a Proposal the User can judge, or None when it is (FR-25)."""
    if not _summary(body):
        return "body: open with a plain summary before the first heading, so the User reads the point first"
    sections = _sections(body)
    required = (*PROPOSAL_SECTIONS, *((COST_SECTION,) if cost else ()))
    for heading in required:
        if not sections.get(heading):
            return f"body: add `{heading}` with at least one line under it; every Proposal carries it"
    if LINK_OR_PATH.search(sections["## Evidence"]) is None:
        return "body: `## Evidence` names no link or path; give the report, record, issue or PR it stands on"
    metric = sections["## Metric"]
    if METRIC_ID.search(metric) is None:
        return "body: `## Metric` names no metric id; say which `SM-<n>` the change should move"
    if not _states_direction(metric):
        return "body: `## Metric` states no direction; say raise, lower, keep, or a percentage"
    if not _states_amount(metric):
        return "body: `## Metric` states no amount; give a percentage, a number, or `keep`"
    if cost:
        return _cost_problem(sections[COST_SECTION])
    return None


def cost_proposal(files: Iterable[str], body: str) -> bool:
    """True when the change moves what one finished Story costs (FR-25).

    A file under `profiles/` sets a Role's model, effort or compaction window, and `factory.toml` sets the
    windows and limits. A skill or a script counts only when the body says it removes an LLM turn: the same
    edit that keeps every turn is a quality change, so the paths alone cannot decide it.
    """
    replaces_turns = any(word in body.casefold() for word in TURN_WORDS)
    for file in files:
        path = PurePosixPath(file.replace("\\", "/").casefold())
        if PROFILE_FOLDER in path.parts or path.name == CONFIG_FILE:
            return True
        if replaces_turns and (
            any(folder in path.parts for folder in SKILL_OR_SCRIPT_FOLDERS) or path.suffix in SCRIPT_SUFFIXES
        ):
            return True
    return False


def _summary(body: str) -> str:
    """The text before the first heading: the plain words the User reads first."""
    lines = []
    for line in body.splitlines():
        if HEADING.match(line):
            break
        lines.append(line)
    return "\n".join(lines).strip()


def _sections(body: str) -> dict[str, str]:
    """Each heading the body carries, with the text under it until the next heading."""
    found: dict[str, str] = {}
    heading: str | None = None
    lines: list[str] = []
    for line in body.splitlines():
        if HEADING.match(line):
            if heading is not None and heading not in found:
                found[heading] = "\n".join(lines).strip()
            heading, lines = line.strip(), []
            continue
        lines.append(line)
    if heading is not None and heading not in found:
        found[heading] = "\n".join(lines).strip()
    return found


def _states_direction(metric: str) -> bool:
    """True when the metric names a movement: one of the three words, or a percentage."""
    folded = metric.casefold()
    return "%" in metric or any(word in folded for word in DIRECTIONS)


def _states_amount(metric: str) -> bool:
    """True when the metric says how much: a percentage, a number, or `keep`.

    The metric id itself carries a digit, so it is cut before the digits are counted.
    """
    without_id = METRIC_ID.sub("", metric)
    return "%" in metric or re.search(r"\d", without_id) is not None or "keep" in metric.casefold()


def _cost_problem(cost: str) -> str | None:
    """Why the cost section does not state the cost and its quality effect, or None when it does."""
    dropped = _expects_drop(cost)
    if dropped is not None:
        return (
            f"body: `## Cost` expects {dropped} to drop; a cost Proposal may not lower SM-2, SM-3, SM-5 "
            "or SM-8"
        )
    folded = cost.casefold()
    if COST_PER_STORY not in folded:
        return (
            "body: `## Cost` names no expected cost per finished Story; give the figure and the Stories "
            "it comes from"
        )
    missing = [metric for metric in COST_METRICS if re.search(rf"\b{metric}\b", cost) is None]
    if missing:
        named = ", ".join(missing)
        return f"body: `## Cost` must state that it keeps {named}; a cost Proposal may not lower them"
    if "keep" not in folded:
        return "body: `## Cost` states no quality effect; say that it keeps SM-2, SM-3, SM-5 and SM-8"
    return None


def _expects_drop(cost: str) -> str | None:
    """The protected metric a line expects to drop, or None when every line keeps them.

    A line that also says `keep` states the quality effect, so its other words are not read as a drop.
    """
    for line in cost.splitlines():
        folded = line.casefold()
        if "keep" in folded:
            continue
        named = [metric for metric in COST_METRICS if re.search(rf"\b{metric}\b", line)]
        if named and any(word in folded for word in DROP_WORDS):
            return named[0]
    return None
