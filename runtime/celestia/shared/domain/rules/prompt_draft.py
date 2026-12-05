"""R27: does the Claude Code prompt line hold the User's text, or only its grey hint?

A `capture-pane -e` keeps the terminal's SGR colour codes. Claude Code draws the empty prompt's hint
in a dim (grey) span, so a line whose only visible text sits inside such a span holds no draft.
"""

import re

PROMPT_MARKER = "❯"
# One SGR sequence: `ESC [ … m`, parameters digits and semicolons only.
SGR = re.compile(r"\x1b\[[0-9;]*m")
# SGR codes that start a hint span (dim, or bright black = grey) and that end it.
HINT_ON = frozenset({2, 90})
HINT_OFF = frozenset({0, 22, 39})


def prompt_has_draft(captured: str) -> bool:
    """True when a key press could clash with the User, so the keys rung stays shut.

    No prompt line in `captured` means the pane could not be read: True, because the story promises a
    draft is never overwritten. An empty prompt with only its hint is False.
    """
    line = _prompt_line(captured)
    if line is None:
        return True
    hint = False
    for token, is_escape in _tokens(line):
        if is_escape:
            hint = _next_hint(token, hint)
        elif not hint and not token.isspace():
            return True
    return False


def prompt_line_text(captured: str) -> str:
    """The visible text of the prompt line, colour codes removed; "" when no prompt line was read.

    The User's stuck draft is kept exactly as shown, so `hold.draft-cleared` can carry it (RD-2).
    """
    line = _prompt_line(captured)
    if line is None:
        return ""
    return "".join(token for token, is_escape in _tokens(line) if not is_escape).strip()


def _prompt_line(captured: str) -> str | None:
    """The text after the last prompt marker, if the capture shows one."""
    marker = captured.rfind(PROMPT_MARKER)
    return None if marker == -1 else captured[marker + len(PROMPT_MARKER) :].split("\n", 1)[0]


def _tokens(text: str) -> list[tuple[str, bool]]:
    """The text split into visible runs and SGR sequences (`is_escape`)."""
    tokens = []
    plain = 0
    for match in SGR.finditer(text):
        if match.start() > plain:
            tokens.append((text[plain : match.start()], False))
        tokens.append((match.group(), True))
        plain = match.end()
    if plain < len(text):
        tokens.append((text[plain:], False))
    return tokens


def _next_hint(sequence: str, hint: bool) -> bool:
    """The kind of span an SGR sequence opens: a hint span, or a normal one."""
    parameters = sequence[2:-1].split(";")
    for parameter in parameters:
        code = int(parameter) if parameter.isdigit() else 0
        if code in HINT_ON:
            return True
        if code in HINT_OFF or 30 <= code <= 37 or 40 <= code <= 47 or 91 <= code <= 97:
            return False
    return hint
