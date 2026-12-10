"""FR-17: does the turn's last assistant text ask the User a question?

A question reaches the User only through a GitHub issue or an Escalation. The text the Agent writes in its
pane is judged here by shape alone: no model call. Code blocks (fenced or four-space indented), block
quotes, tables and footnote definitions are removed, so only the turn's own prose is read.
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
# GFM allows a closing sequence on an ATX heading, but only after whitespace: `## Ready? ##`.
_HEADING_CLOSE = re.compile(r"\s+#+\s*$")
# A list item is prose at any indent; only an indented line that is not one is code.
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d{1,9}[.)])\s+")
_INDENTED = re.compile(r"^(?: {4,}|\t)")
# A thematic break, with optional spaces between its three marks.
_RULE = re.compile(r"^([-*_])(\s*\1){2,}$")
_FOOTNOTE = re.compile(r"^\[\^[^\]]+\]:")
# A span the Agent quotes from someone else, not a question of its own.
_QUOTED_SPAN = re.compile(r"\"[^\"]*\"|“[^”]*”")
# A table cell that only delimits columns: `---`, `:--:`, `--`.
_TABLE_CELL = re.compile(r"^:?-+:?$")


def asks_the_user(text: str) -> bool:
    """True when any paragraph of the turn's own prose asks the User a question."""
    return any(_asks(paragraph) for paragraph in _paragraphs(text))


def _asks(paragraph: str) -> bool:
    folded = paragraph.casefold()
    if any(phrase in folded for phrase in QUESTION_PHRASES):
        return True
    return paragraph.rstrip(_TRAILING).endswith("?")


def cut_for_turn(text: str, limit: int) -> str:
    """The last `limit` characters, moved past a fence the cut would split.

    The hook sends a tail, so a cut inside a fenced block would make the next closing fence read as an
    opening one and hide everything after it. The dropped prefix names the fence type and state, and the
    tail then starts after the next marker of that type. An unterminated fence at the cut cannot be
    repaired, because no marker follows; the parser then reads the tail from outside it.
    """
    if len(text) <= limit:
        return text
    start = len(text) - limit
    fence = _open_fence(text[:start])
    if fence is not None:
        start = _after_next_fence(text, start, fence)
    return text[start:]


def _open_fence(text: str) -> str | None:
    """The fence marker left open at the end of `text`, read the way `_blocks` reads it."""
    fence: str | None = None
    for line in text.splitlines():
        marker = _FENCE.match(line.strip())
        if marker is None:
            continue
        if fence is None:
            fence = marker.group(1)
        elif marker.group(1) == fence:
            fence = None
    return fence


def _after_next_fence(text: str, start: int, fence: str) -> int:
    pattern = re.compile(rf"(?m)^[ \t]*{re.escape(fence)}.*$")
    for match in pattern.finditer(text[start:]):
        return min(start + match.end() + 1, len(text))
    return start


def _paragraphs(text: str) -> list[str]:
    """Every paragraph of prose after quotes, code, tables and footnotes are removed."""
    paragraphs: list[str] = []
    for lines in _blocks(text):
        paragraph = " ".join(" ".join(_prose(lines)).split())
        if paragraph:
            paragraphs.append(_unquoted(paragraph))
    return paragraphs


def _blocks(text: str) -> list[list[str]]:
    """The text as blocks of lines; a blank line, a fence, a quote or a rule ends a block."""
    blocks: list[list[str]] = []
    current: list[str] = []
    fence: str | None = None

    def flush() -> None:
        if current:
            blocks.append(list(current))
            current.clear()

    for raw in text.splitlines():
        stripped = raw.strip()
        if fence is not None:
            marker = _FENCE.match(stripped)
            if marker is not None and marker.group(1) == fence:
                fence = None
            continue
        marker = _FENCE.match(stripped)
        if marker is not None:
            flush()
            fence = marker.group(1)
            continue
        if _QUOTE.match(stripped) or _RULE.match(stripped):
            flush()
            continue
        if not stripped:
            flush()
            continue
        current.append(raw)
    flush()
    return blocks


def _prose(lines: list[str]) -> list[str]:
    """The prose lines of one block; a footnote block without a question and a table are dropped."""
    if any(_FOOTNOTE.match(line.strip()) for line in lines):
        return lines if "?" in "\n".join(lines) else []
    if any(_is_table_separator(line) for line in lines):
        lines = [line for line in lines if "|" not in line.strip()]
    kept: list[str] = []
    for raw in lines:
        stripped = raw.strip()
        if _INDENTED.match(raw) and not _LIST_ITEM.match(raw):
            continue
        if _HEADING.match(stripped):
            stripped = _HEADING_CLOSE.sub("", _HEADING.sub("", stripped)).strip()
        kept.append(stripped)
    return kept


def _is_table_separator(line: str) -> bool:
    """True for a GFM delimiter row: `| --- | :--: |`, or the same without outer pipes."""
    if "|" not in line:
        return False
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    return bool(cells) and all(_TABLE_CELL.match(cell) for cell in cells)


def _unquoted(paragraph: str) -> str:
    """Remove a span the Agent quotes; a `?` at the end of the span ends the sentence too."""

    def replace(match: re.Match[str]) -> str:
        span = match.group(0).rstrip('”"')
        return "?" if span.endswith("?") else ""

    return " ".join(_QUOTED_SPAN.sub(replace, paragraph).split())
