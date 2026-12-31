"""AD-19: the hash of one Blueprint section, so a plan can name the sections it implements.

The section runs from its heading to the next heading of the same or a higher level, so a nested
`###` stays inside a `##` section. Heading detection follows GitHub: at most three leading spaces,
an optional closing `#` run, and no headings inside a fenced code block. Only `\n` ends a line, so
the hash matches the LF normalization rule.
"""

import hashlib
import re

HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
CLOSING = re.compile(r"[ \t]+#+$")
# GitHub keeps letters, numbers, marks, `_`, `-` and spaces; a space becomes `-`.
DROPPED = re.compile(r"[^\w\- ]", re.UNICODE)


def slug(heading: str) -> str:
    """GitHub's anchor for a heading's text: lower case, punctuation dropped, spaces turned to `-`."""
    text = CLOSING.sub("", heading.strip()).strip()
    return DROPPED.sub("", text.lower()).replace(" ", "-")


def section_hash(document: str, anchor: str) -> str:
    """The SHA-256 of the section `anchor` names, whitespace normalized, as 64 lowercase hex characters.

    Raises ValueError when no heading has that anchor.
    """
    lines = document.split("\n")
    headings = unfenced_headings(lines)
    start = next(
        (place for place, (_, _, text) in enumerate(headings) if slug(text) == anchor),
        None,
    )
    if start is None:
        raise ValueError(f"no heading with anchor {anchor}")
    line_index, level, _ = headings[start]
    end = next(
        (index for index, other, _ in headings[start + 1 :] if other <= level),
        len(lines),
    )
    return hashlib.sha256(_normalized(lines[line_index:end]).encode("utf-8")).hexdigest()


def unfenced_headings(lines: list[str]) -> list[tuple[int, int, str]]:
    """`(line index, level, text)` for every heading outside a fenced code block."""
    headings: list[tuple[int, int, str]] = []
    fence: tuple[str, int] | None = None
    for index, line in enumerate(lines):
        if fence is not None:
            if _closes(fence, line):
                fence = None
            continue
        opening = FENCE.match(line)
        if opening is not None:
            run = opening.group(1)
            fence = (run[0], len(run))
            continue
        heading = HEADING.match(line)
        if heading is not None:
            headings.append((index, len(heading.group(1)), heading.group(2) or ""))
    return headings


def _closes(fence: tuple[str, int], line: str) -> bool:
    """A closing fence: the same character, at least as long, and nothing else on the line."""
    closing = FENCE.match(line)
    if closing is None:
        return False
    run = closing.group(1)
    return run[0] == fence[0] and len(run) >= fence[1] and not line[closing.end() :].strip()


def _normalized(lines: list[str]) -> str:
    """The slice with trailing spaces dropped per line and runs of blank lines collapsed to one."""
    kept: list[str] = []
    for line in lines:
        stripped = line.rstrip()
        if not stripped and kept and kept[-1] == "":
            continue
        kept.append(stripped)
    while kept and kept[-1] == "":
        kept.pop()
    return "\n".join(kept)
