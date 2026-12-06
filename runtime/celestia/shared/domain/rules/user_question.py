"""FR-17: does the turn's last assistant text ask the User a question?

A question reaches the User only through a GitHub issue or an Escalation. The text the Agent writes in its
pane is judged here by shape alone: no model call. Code blocks (``` and ~~~, or four-space indented), block
quotes, tables and footnote definitions are removed, and an inline quoted span does not count, so only the
turn's own prose is read.
"""

import re

# The phrases an Agent uses to hand a choice to the User without a question mark.
QUESTION_PHRASES: tuple[str, ...] = (
    "should i",
    "shall i",
    "do you want",
    "would you like",
    "let me know",
    "please confirm",
    "can you confirm",
    "your call",
    "which do you prefer",
)
# Markdown that can close a question mark: `**Ask?**` and `"Ask?"` end with the mark, then a wrapper.
_TRAILING = "*_~`\"')]} \t"
_FENCE = re.compile(r"^(```|~~~)")
_QUOTE = re.compile(r"^>\s?")
_HEADING = re.compile(r"^#{1,6}\s*")
_INDENTED = re.compile(r"^(?: {4,}|\t)")
# A thematic break, with optional spaces between its three marks.
_RULE = re.compile(r"^([-*_])(\s*\1){2,}$")
_FOOTNOTE = re.compile(r"^\[\^[^\]]+\]:")
# A span the Agent quotes from someone else, not a question of its own.
_QUOTED_SPAN = re.compile(r"\"[^\"]*\"|“[^”]*”")


def asks_the_user(text: str) -> bool:
    """True when the last paragraph of the turn's own prose asks the User a question."""
    paragraph = _last_paragraph(text)
    if not paragraph:
        return False
    folded = paragraph.casefold()
    if any(phrase in folded for phrase in QUESTION_PHRASES):
        return True
    return paragraph.rstrip(_TRAILING).endswith("?")


def cut_for_turn(text: str, limit: int) -> str:
    """The last `limit` characters, moved past a fence the cut would split.

    The hook sends a tail, so a cut inside a fenced block would make the next closing fence read as an
    opening one and hide everything after it. The dropped prefix names the fence state: an odd count of
    markers means the cut is inside a fence, and the tail then starts after the next marker.
    """
    if len(text) <= limit:
        return text
    start = len(text) - limit
    if _inside_fence(text[:start]):
        start = _after_next_fence(text, start)
    return text[start:]


def _inside_fence(prefix: str) -> bool:
    """True when the dropped prefix leaves an unclosed fence, read from its complete lines only."""
    complete = prefix[: prefix.rfind("\n")] if "\n" in prefix else ""
    return sum(1 for line in complete.splitlines() if _FENCE.match(line.strip())) % 2 == 1


def _after_next_fence(text: str, start: int) -> int:
    for match in re.finditer(r"(?m)^[ \t]*(?:```|~~~).*$", text[start:]):
        return min(start + match.end() + 1, len(text))
    return start


def _last_paragraph(text: str) -> str:
    """The last non-empty paragraph of prose after quotes, code, tables and trailing Markdown are removed."""
    kept: list[str] = []
    fence: str | None = None
    for raw in text.splitlines():
        stripped = raw.strip()
        if fence is not None:
            if stripped.startswith(fence):
                fence = None
            continue
        marker = _FENCE.match(stripped)
        if marker is not None:
            fence = marker.group(1)
            continue
        if _QUOTE.match(stripped) or _INDENTED.match(raw):
            continue
        if _RULE.match(stripped) or _FOOTNOTE.match(stripped) or "|" in stripped:
            continue
        kept.append(_HEADING.sub("", stripped).strip())
    for block in reversed("\n".join(kept).split("\n\n")):
        paragraph = " ".join(block.split())
        if paragraph:
            return " ".join(_QUOTED_SPAN.sub("", paragraph).split())
    return ""
