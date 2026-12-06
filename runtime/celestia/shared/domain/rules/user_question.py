"""FR-17: does the turn's last assistant text ask the User a question?

A question reaches the User only through a GitHub issue or an Escalation. The text the Agent writes in its
pane is judged here by shape alone: no model call, and a question inside a quote or a fenced block does
not count.
"""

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


def asks_the_user(text: str) -> bool:
    """True when the last paragraph, quotes and fences removed, asks the User a question."""
    paragraph = _last_paragraph(text)
    if not paragraph:
        return False
    folded = paragraph.casefold()
    if any(phrase in folded for phrase in QUESTION_PHRASES):
        return True
    return paragraph.rstrip(_TRAILING).endswith("?")


def _last_paragraph(text: str) -> str:
    """The last non-empty paragraph after dropping fenced blocks and `>` lines."""
    kept: list[str] = []
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced or line.lstrip().startswith(">"):
            continue
        kept.append(line)
    for block in reversed("\n".join(kept).split("\n\n")):
        paragraph = " ".join(block.split())
        if paragraph:
            return paragraph
    return ""
