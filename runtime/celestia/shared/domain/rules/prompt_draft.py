"""R27: does the Claude Code prompt line hold the User's text, or only its grey hint?

A `capture-pane -e` keeps the terminal's SGR colour codes. Claude Code draws the empty prompt's hint
in a dim (grey) span, so a line whose only visible text sits inside such a span holds no draft.
"""

import re

PROMPT_MARKER = "❯"
BOX_RULE = re.compile(r"─+")
EARLIER_LINES_OMITTED = "earlier lines omitted"
# A box this tall shows only its tail; a couple of draft lines are never a cut.
BOX_TAIL_MIN_LINES = 20
# One SGR sequence: `ESC [ … m`, parameters digits and semicolons only.
SGR = re.compile(r"\x1b\[[0-9;]*m")
# An OSC sequence (`ESC ] … BEL` or `ESC ] … ESC \`) and other terminal controls must not reach a record.
OSC = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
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
    return bool(_visible_text(line))


def prompt_line_text(captured: str) -> str | None:
    """The User's draft, every line the pane shows, or None when no prompt line was read.

    The grey hint is not a draft, and a multi-line paste keeps every line so a destructive tail is not
    lost. SGR and other terminal controls are removed; the record edge cuts the text to 4000.
    """
    start = captured.rfind(PROMPT_MARKER)
    if start == -1:
        return None
    above = _visible_lines(captured[:start])
    lines = _visible_lines(captured[start + len(PROMPT_MARKER) :])
    closing = next(
        (index for index in range(len(lines) - 1, -1, -1) if BOX_RULE.fullmatch(lines[index])),
        None,
    )
    if closing is not None:
        lines = lines[:closing]
    while lines and not lines[-1]:
        lines.pop()
    text = "\n".join(lines)
    # A full box whose top rule sits directly above the marker shows a tail: its head is scrolled out.
    top = next((line for line in reversed(above) if line), "")
    if closing is not None and BOX_RULE.search(top) and len(lines) >= BOX_TAIL_MIN_LINES:
        return f"{EARLIER_LINES_OMITTED}\n{text}" if text else EARLIER_LINES_OMITTED
    return text


def _prompt_line(captured: str) -> str | None:
    """The text after the last prompt marker, if the capture shows one."""
    marker = captured.rfind(PROMPT_MARKER)
    return None if marker == -1 else captured[marker + len(PROMPT_MARKER) :].split("\n", 1)[0]


def _visible_lines(text: str) -> list[str]:
    """Every line's visible text with hint spans and non-SGR controls removed."""
    return [_visible_text(line) for line in text.split("\n")]


def _visible_text(line: str) -> str:
    """The line's text outside a hint span, stripped of colour and other terminal controls."""
    hint = False
    kept = []
    for token, is_escape in _tokens(OSC.sub("", line)):
        if is_escape:
            hint = _next_hint(token, hint)
        elif not hint:
            kept.append(token)
    return CONTROL.sub("", "".join(kept)).strip()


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
