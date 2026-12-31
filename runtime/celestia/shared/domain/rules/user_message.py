"""The one layout of a text the User reads, and the check that keeps raw ids out of it (FR-20).

The User reads no source and no Factory document. Every part here is drawn from plain words, and the
facts only an Agent needs go in the collapsed `Technical details` block.
"""

import re
from collections.abc import Mapping, Sequence
from datetime import datetime

RECOMMENDED = "(recommended)"
YOU_ARE_HERE = "(we are here)"
QUOTE_LIMIT = 300
ELLIPSIS = "…"
_RECORD_ID = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b", re.IGNORECASE
)
_ANY_UUID = re.compile(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.IGNORECASE)
# A digit and a letter are both needed, so a plain word ("defaced") or a plain number is not a SHA.
_SHA = re.compile(r"\b(?=[a-f]*[0-9])(?=[0-9]*[a-f])[0-9a-f]{7,40}\b")
_UTC_TIME = re.compile(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|\+00:00)")
# An unclosed fence runs to the end of the text on GitHub, so it does here too.
_FENCED = re.compile(
    r"^[ \t>]*(?:(?:[-*+]|\d+[.)])[ \t]+)?(?P<fence>`{3,}|~{3,})[^`\n]*(?:\n.*?(?:^[ \t>]*(?P=fence)[`~]*[ \t]*$|\Z)|\Z)",
    re.MULTILINE | re.DOTALL,
)
# A fence at the left margin; one inside a list item or a quote ends with its container.
_FENCE_LINE = re.compile(r" {0,3}(?P<fence>`{3,}|~{3,})(?P<rest>.*)")
_DETAILS = re.compile(r"<details\b.*?</details>", re.DOTALL | re.IGNORECASE)
_CODE_SPAN = re.compile(r"(`[^`\\]+`)")
# As GitHub reads one: any run of backticks closes with the same run, and never in another paragraph.
_INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(?:(?!\n[ \t]*\n).)+?(?<!`)\1(?!`)", re.DOTALL)
_DETAILS_TAG = re.compile(r"<(?=/?details\b)", re.IGNORECASE)
_MENTION = re.compile(r"@(?=\w)")
# Mermaid ends, encodes or hides a description at one of these, so the description leaves them out.
_NOT_IN_DESCRIPTION = re.compile(r"[\"#&:;<>`{}|\\]")
# The number, then nothing, a separator with more words, or a courtesy word. "2 days" is not a reply.
_REPLY_NUMBER = re.compile(
    r"[\s*_#(\"'>]*(?:(?:reply|option|answer|number|no\.)[\s*_#:]+)?(\d+)"
    r"(?:\W*|[*_]*\s*[.,:;)!-]+[*_]*\s+(?!\d).*|[*_]*\s+(?:please|thanks|thank you)\b.*)",
    re.IGNORECASE | re.DOTALL,
)


def picture(steps: Sequence[str], current_step: int) -> str:
    """A Mermaid flowchart of the steps, the current one marked by words and by colour.

    `current_step` counts from 1. The marker is a word too, because a colour alone does not reach every
    reader.
    """
    lines = [
        "```mermaid",
        "flowchart LR",
        *_described("Where the work is now", _numbered(steps, current_step)),
    ]
    for number, step in enumerate(steps, start=1):
        marker = f"<br/>{YOU_ARE_HERE}" if number == current_step else ""
        lines.append(f'    s{number}["{_mermaid_label(step)}{marker}"]')
    lines.append("    " + " --> ".join(f"s{number}" for number in range(1, len(steps) + 1)))
    lines.append("    classDef current fill:#ffe08a,stroke:#8a6100,stroke-width:3px,color:#000000")
    lines.append(f"    class s{current_step} current")
    return "\n".join([*lines, "```"])


def before_after(before: Sequence[str], after: Sequence[str]) -> str:
    """A Mermaid picture of the steps before a change above the steps after it, each row with its own title."""
    description = f"Before this change. {_numbered(before)} After this change. {_numbered(after)}"
    lines = ["```mermaid", "flowchart TB", *_described("Before and after this change", description)]
    for row, title, steps in (("before", "Before", before), ("after", "After this change", after)):
        lines += [f'    subgraph {row}["{title}"]', "        direction LR"]
        lines += [f'        {row}{n}["{_mermaid_label(step)}"]' for n, step in enumerate(steps, start=1)]
        if len(steps) > 1:
            lines.append("        " + " --> ".join(f"{row}{n}" for n in range(1, len(steps) + 1)))
        lines.append("    end")
    lines.append("    before --> after")
    lines.append("    style before fill:#ffe3e0,stroke:#b42318,color:#000000")
    lines.append("    style after fill:#dcf5e3,stroke:#1a7f37,color:#000000")
    return "\n".join([*lines, "```"])


def reply_table(options: Sequence[str], effects: Sequence[str], recommended_option: int | None) -> str:
    """The replies the User can give by number, with what happens after each one."""
    rows = [
        (
            f"**{number}** {RECOMMENDED}" if number == recommended_option else f"**{number}**",
            option,
            effect,
        )
        for number, (option, effect) in enumerate(zip(options, effects, strict=True), start=1)
    ]
    return table(("Reply", "Your choice", "What happens"), rows)


def table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """A Markdown table; a cell's `|`, `<` and line breaks cannot end the cell or open a tag."""
    lines = [_row(header), _row(["---"] * len(header))]
    return "\n".join([*lines, *(_row([_cell(cell) for cell in row]) for row in rows)])


def one_line(text: str) -> str:
    """The text as one line that opens no HTML tag, so it cannot hide or break the parts after it."""
    return " ".join(text.split()).replace("<", "&lt;")


def technical_details(facts: Mapping[str, object], details: str | None = None) -> str:
    """The collapsed block for ids, SHAs and UTC times: the one place they may stand."""
    lines = [f"- {name}: `{value}`" for name, value in facts.items() if value is not None]
    if details:
        lines += ["", closed_fence(_DETAILS_TAG.sub("&lt;", details.strip()))]
    return "\n".join(["<details>", "<summary>Technical details</summary>", "", *lines, "", "</details>"])


def closed_fence(text: str) -> str:
    """The text with its last code fence closed, so an open one cannot swallow the parts after it."""
    fence = None
    for line in text.splitlines():
        match = _FENCE_LINE.match(line)
        if match is None:
            continue
        if fence is None:
            if match["fence"][0] == "~" or "`" not in match["rest"]:
                fence = match["fence"]
        elif match["fence"].startswith(fence) and not match["rest"].strip():
            fence = None
    return text if fence is None else f"{text}\n{fence}"


def local_time(moment: datetime) -> str:
    """A time as the User's Mac shows it, with the weekday, so no reader converts from UTC."""
    local = moment.astimezone()
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def reply_number(words: str, count: int) -> int | None:
    """The reply the User named by its number ("2", "Option 2.", "2 please"), or None for other words.

    A question ("2?") chooses nothing.
    """
    match = _REPLY_NUMBER.fullmatch(words)
    if match is None or "?" in words:
        return None
    number = int(match.group(1))
    return number if 1 <= number <= count else None


def raw_id_problem(text: str) -> str | None:
    """The record id a User text holds outside a fenced block or `<details>`, as a refusal; else None."""
    match = _RECORD_ID.search(_DETAILS.sub("", _FENCED.sub("", text)))
    if match is None:
        return None
    return (
        f"the text holds the record id {match.group(0)}, which means nothing to the User; describe the "
        "thing in words, or put the id in a `<details>` block or a fenced code block"
    )


def any_record_id_problem(text: str) -> str | None:
    """The record id anywhere in a text the runner draws, as a refusal; else None.

    A code fence or a `<details>` tag in such a text hides nothing on GitHub.
    """
    match = _RECORD_ID.search(text)
    if match is None:
        return None
    return (
        f"the text holds the record id {match.group(0)}, which means nothing to the User; describe the "
        "thing in words"
    )


def mention_problem(text: str, user_login: str) -> str | None:
    """A mention of the User outside code, as a refusal; else None. GitHub notifies nobody from code."""
    shown = _INLINE_CODE.sub(" ", _FENCED.sub("\n", text))
    # `_@login_` is a live mention in italics, while `@login_x` and `@login/x` name somebody else.
    mention = rf"(?<![A-Za-z0-9/-])@{re.escape(user_login)}(?![-_/]?[A-Za-z0-9])"
    if re.search(mention, shown, re.IGNORECASE) is None:
        return None
    return (
        "the text mentions the User, and GitHub sends the User a message for that; leave the mention out, "
        "and when only the User can decide, ask one question about it"
    )


def plain_quote(text: str, names: Mapping[str, str]) -> str:
    """Another Agent's words as one short line the User can read, with no id, SHA or UTC time.

    `names` maps each Agent id to the words that name the Agent. The whole message belongs in
    `Technical details`.
    """
    line = _ANY_UUID.sub("(an id)", " ".join(text.split()))
    line = _UTC_TIME.sub(_quoted_time, line)
    line = _SHA.sub("(a commit)", line)
    # The longest id first: `lab-1-dev` must not lose its tail to a shorter id.
    for agent_id in sorted(names, key=len, reverse=True):
        line = re.sub(
            rf"(?<![\w-]){re.escape(agent_id)}(?![\w-])", lambda _, name=names[agent_id]: name, line
        )
    if len(line) > QUOTE_LIMIT:
        line = line[: QUOTE_LIMIT - len(ELLIPSIS)].rstrip() + ELLIPSIS
    # A cut code span would swallow the text after it, and a tag or an image would act on the page.
    line = line.replace("`", "'").replace("<", "&lt;").replace("![", "!\\[")
    # GitHub notifies the owner of any `@name`; a zero-width space keeps the text and stops that.
    return _MENTION.sub("@\u200b", line)


def sentence_start(text: str) -> str:
    """The text with a capital first letter; the other letters keep their case."""
    return text[:1].upper() + text[1:]


def _quoted_time(match: re.Match[str]) -> str:
    """A UTC time in local words; an Agent can write one that no calendar holds."""
    try:
        return local_time(datetime.fromisoformat(match.group(0)))
    except ValueError, OverflowError:
        return "(a time)"


def _described(title: str, description: str) -> list[str]:
    """The lines that give the drawing a title and a description, for a reader who does not see it."""
    return [f"    accTitle: {title}", f"    accDescr: {description}"]


def _numbered(steps: Sequence[str], current_step: int | None = None) -> str:
    """The steps as plain sentences on one line: a description does not decode what `_mermaid_label` writes."""
    plain = (" ".join(_NOT_IN_DESCRIPTION.sub(" ", step).split()).rstrip(" .") for step in steps)
    return " ".join(
        f"Step {number} is {step}{f' {YOU_ARE_HERE}' if number == current_step else ''}."
        for number, step in enumerate(plain, start=1)
    )


def _mermaid_label(text: str) -> str:
    """A label with every character but letters, digits and spaces as a Mermaid entity code.

    Mermaid reads quotes, brackets, colons, list marks and Markdown inside a label. A code for each one
    is simpler and safer than a list of the ones that break a drawing today.
    """
    return re.sub(r"[^\w ]|_", lambda match: f"#{ord(match.group(0))};", " ".join(text.split()))


def _row(cells: Sequence[str]) -> str:
    return f"| {' | '.join(cells)} |"


def _cell(text: str) -> str:
    """One table cell: code spans keep their text, and plain text gets HTML codes."""
    parts = _CODE_SPAN.split(" ".join(text.split()))
    return "".join(
        part.replace("|", "\\|") if _CODE_SPAN.fullmatch(part) else _plain_cell(part) for part in parts
    )


def _plain_cell(text: str) -> str:
    return text.replace("<", "&lt;").replace("|", "&#124;")
