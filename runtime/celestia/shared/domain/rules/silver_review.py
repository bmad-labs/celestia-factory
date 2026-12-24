"""FR-33, FR-12: the words of a Silver grade, so the User can judge the pull request in 30 seconds.

A Silver grade asks the User; the ask explains the grade, names every risk with the path a reader opens, and
each path's changed lines quoted once from the graded diff. The body is one deterministic text: the same
grade at the same SHA always writes the same comment, so `comment_once` finds it instead of posting again.
"""

from collections.abc import Mapping, Sequence

from celestia.shared.domain.rules.risk_flags import (
    ALWAYS_REVIEW,
    BREAKING_API,
    BREAKING_SCHEMA,
    LOOSENED_QUALITY,
    MAJOR_UPGRADE,
    UNPLANNED_DEPENDENCY,
    WEAKENED_TEST,
    RiskFlag,
)
from celestia.shared.domain.rules.user_message import picture, reply_table, sentence_start

# A quote long enough to judge a flag and short enough to read on a phone. The character bounds keep one
# minified line from filling the Escalation context (`text` caps at 20 000) and the PR comment (65 536).
QUOTE_LINES = 12
QUOTE_LINE_CHARS = 200
QUOTE_CHARS = 1500
# `_common.schema.json#/$defs/text` caps one record's context at 20 000 characters.
CONTEXT_CHARS = 20_000
# One quote may take a tenth of the Escalation context: an oversized lock hunk would starve every later
# path, while a quote from `quoted()` stays under 1 500 characters.
CONTEXT_QUOTE_CHARS = CONTEXT_CHARS // 10
# GitHub caps a comment body at 65 536; a wide always-review PR must still post its ask.
COMMENT_CHARS = 65_000
ELLIPSIS = "…"
FENCE = "```diff"
STEPS = ("Write the code", "Test it", "Review the code", "You approve it", "Merge into staging")
CURRENT_STEP = 4
OPTIONS = ("Approve the merge", "Send it back with changes")
EFFECTS = (
    "The Factory merges the pull request into `staging`, the shared branch where you can try finished work.",
    "Write what to change after the number. The Factory changes the code, tests it and asks for a new review.",
)
SILVER = (
    "The Factory graded this pull request **Silver**. Silver means: all automatic checks passed and the "
    "reviewer approved the code, but the change touches something that only you can approve."
)
HEADING = "\n\n".join(
    [
        "**Pull request #{pr} needs your approval**",
        SILVER,
        picture(STEPS, CURRENT_STEP),
        "**What to look at**",
    ]
)
ACTION = "\n\n".join(
    [
        "**Your reply**",
        "Answer with a comment on this pull request. The number alone is enough for reply 1.",
        reply_table(OPTIONS, EFFECTS, 1),
        (
            "We recommend reply 1 if you want each change above. If you do not answer, the pull request waits "
            "and nothing is merged."
        ),
    ]
)
# What each flag means, in words that need no Factory document. The two breaking flags come only from a
# finding the approving review left open (`finding_flags`), so their words name the reviewer's remark.
FLAG_WORDS = {
    ALWAYS_REVIEW: "you asked to see every change of this file",
    MAJOR_UPGRADE: "a package moves to a new major version, which can break the product",
    BREAKING_SCHEMA: "the reviewer left an open remark about this change of the stored data",
    BREAKING_API: "the reviewer left an open remark about this file",
    LOOSENED_QUALITY: "an automatic quality check is less strict than before",
    WEAKENED_TEST: "a test checks less than before",
    UNPLANNED_DEPENDENCY: "a new package that the plan does not name",
}
# One next step per flag: FR-17's recommendation, tied to the code the User is looking at (J24).
RECOMMENDATIONS = {
    ALWAYS_REVIEW: "Read the changed lines before you approve.",
    MAJOR_UPGRADE: "Run the product's checks against the new major before you approve.",
    BREAKING_SCHEMA: "Check the migration and every caller of the changed schema.",
    BREAKING_API: "Read the reviewer's remark on this file, and check the code that calls it.",
    LOOSENED_QUALITY: "Read why the quality check was loosened before you approve.",
    WEAKENED_TEST: "Read the test that lost cases before you approve.",
}
ESCALATION_HEADING = f"{SILVER}\n\nThese are the changes to look at, with the code and what to check:"


def recommendation(flag: RiskFlag) -> str:
    """The next step for one flag; a flag with no entry keeps a sentence that still asks for a read.

    An unplanned dependency names its package and the licence the lock file holds: the User decides on
    a package, never on "a package" (AC 3). It may be a runtime or a dev package, so the sentence does not
    call it a dev tool. No manifest here holds a licence for a `pyproject.toml`, a `uv.lock` or a
    `go.mod`, so that flag says the lock file names none rather than guessing.
    """
    if flag.flag == UNPLANNED_DEPENDENCY and flag.subject:
        licence = flag.licence or "the lock file names no licence"
        return (
            f"Approve if {flag.subject} is a package you want in this product (licence: {licence}); "
            "otherwise send it back and say which to drop."
        )
    return RECOMMENDATIONS.get(flag.flag, "Read this flag's changed lines before you approve.")


def quoted(diff_text: str) -> str:
    """The `+`/`-` lines and their `@@` headers of one file's diff, cut by characters and by lines.

    A line past `QUOTE_LINE_CHARS` is cut with `ELLIPSIS`, and a quote past `QUOTE_CHARS` is cut the same
    way, so one 300 KB minified line never overflows the Escalation's or the comment's text cap. A diff
    with no added or removed line answers empty text, which the caller leaves out rather than showing an
    empty fence.
    """
    kept = [_cut_line(line) for line in diff_text.splitlines() if _kept(line)]
    if len(kept) > QUOTE_LINES:
        kept = [*kept[:QUOTE_LINES], ELLIPSIS]
    text = "\n".join(kept)
    if len(text) <= QUOTE_CHARS:
        return text
    return text[: QUOTE_CHARS - len(ELLIPSIS)] + ELLIPSIS


def _cut_line(line: str) -> str:
    """One diff line at the per-line character bound, marked when it lost text."""
    if len(line) <= QUOTE_LINE_CHARS:
        return line
    return line[: QUOTE_LINE_CHARS - len(ELLIPSIS)] + ELLIPSIS


def quoted_paths(flags: Sequence[RiskFlag], changed: Sequence[str]) -> tuple[str, ...]:
    """Each distinct path a flag names that the PR changed, in flag order.

    A flag whose path left the diff has no code to quote: the grade names it, and the ask leaves the
    fence out rather than showing an empty one.
    """
    changes = frozenset(changed)
    return tuple(dict.fromkeys(flag.path for flag in flags if flag.path and flag.path in changes))


def _groups(flags: Sequence[RiskFlag]) -> list[list[tuple[int, RiskFlag]]]:
    """The flags grouped by path in first-seen order, numbered in the order the groups print.

    A flag with no path is a group of its own. Markdown renumbers an ordered list from its first item, so
    the printed number is the one the next-step lines name.
    """
    keys: list[object] = []
    grouped: dict[object, list[RiskFlag]] = {}
    for flag in flags:
        key: object = flag.path if flag.path else object()
        if key not in grouped:
            keys.append(key)
            grouped[key] = []
        grouped[key].append(flag)
    numbered: list[list[tuple[int, RiskFlag]]] = []
    number = 1
    for key in keys:
        group: list[tuple[int, RiskFlag]] = []
        for flag in grouped[key]:
            group.append((number, flag))
            number += 1
        numbered.append(group)
    return numbered


def review_comment(pr: int, flags: Sequence[RiskFlag], quotes: Mapping[str, str]) -> str:
    """The ask: the grade in plain words, each path's numbered lines, its code, then the replies.

    The body is cut at `COMMENT_CHARS` on a line boundary: a kept fence stays closed, the marker names the
    flags left out, and the replies stay last.
    """
    groups = _groups(flags)
    lines = [HEADING.format(pr=pr), ""]
    for group in groups:
        lines.extend(_flag_line(number, flag) for number, flag in group)
        lines.extend(_quote_lines(group[0][1].path, quotes))
        lines.append("")
    body = "\n".join([*lines, ACTION])
    if len(body) <= COMMENT_CHARS:
        return body
    return "\n".join([*_comment_within_cap(pr, groups, quotes, len(flags)), ACTION])


def _comment_within_cap(
    pr: int, groups: list[list[tuple[int, RiskFlag]]], quotes: Mapping[str, str], total: int
) -> list[str]:
    """The comment's lines cut at `COMMENT_CHARS`: whole groups first, then whole flag lines and the marker.

    The marker goes before the quote of the path it cuts, so the reader sees a closed fence and the answer.
    A quote that leaves no room for one flag line is left out.
    """
    lines = [HEADING.format(pr=pr), ""]
    room = COMMENT_CHARS - len(ACTION) - 1
    kept_flags = 0
    for group in groups:
        flag_lines = [_flag_line(number, flag) for number, flag in group]
        quote_lines = _quote_lines(group[0][1].path, quotes)
        if _room(lines, [*flag_lines, *quote_lines, ""], room):
            lines.extend([*flag_lines, *quote_lines, ""])
            kept_flags += len(group)
            continue
        worst = _omitted(total)
        if not _room([*lines, flag_lines[0]], [worst, *quote_lines, ""], room):
            quote_lines = []
        kept_here = 0
        for line in flag_lines:
            if not _room([*lines, line], [worst, *quote_lines, ""], room):
                break
            lines.append(line)
            kept_here += 1
        kept_flags += kept_here
        marker = _omitted(total - kept_flags)
        tail = [*([marker] if marker else []), *quote_lines, ""]
        if _room(lines, tail, room):
            lines.extend(tail)
        break
    return lines


def _room(lines: list[str], extra: list[str], room: int) -> bool:
    """Whether `extra` appended to `lines` stays inside the room the answer leaves in the comment."""
    return len("\n".join([*lines, *extra])) <= room


def escalation_context(flags: Sequence[RiskFlag], quotes: Mapping[str, str]) -> str:
    """The Escalation's context: one block per path, one next step per distinct recommendation (FR-33, J24).

    The PR comment and the Escalation quote the same lines from one `quotes` map, so the User reads one
    fact in both places. A block holds its path's numbered flags, its code once, then each distinct
    recommendation under the numbers it covers. The recommendation sits after the code, because a generic
    sentence at the end is what J24 found unusable.
    """
    lines = [ESCALATION_HEADING]
    kept: list[str] = []
    kept_flags = 0
    for index, group in enumerate(_groups(flags)):
        block = _group_block(group, quotes, CONTEXT_QUOTE_CHARS)
        if _fits(lines, kept, block, len(flags) - kept_flags - len(group)):
            kept.append(block)
            kept_flags += len(group)
            continue
        if index == 0:
            block, kept_flags = _prefix_that_fits(lines, group, quotes, len(flags))
            if kept_flags:
                kept.append(block)
            break
    return "\n\n".join([*lines, *kept, _omitted(len(flags) - kept_flags)]).rstrip()


def _group_block(
    group: list[tuple[int, RiskFlag]], quotes: Mapping[str, str], limit: int | None = None
) -> str:
    """One path's numbered flags, its fenced quote, then its distinct recommendations with their numbers."""
    lines = [_flag_line(number, flag) for number, flag in group]
    lines.extend(_quote_lines(group[0][1].path, quotes, limit))
    covered: dict[str, list[str]] = {}
    for number, flag in group:
        covered.setdefault(recommendation(flag), []).append(str(number))
    lines.extend(f"**{', '.join(numbers)}**: {text}" for text, numbers in covered.items())
    return "\n".join(lines)


def _fits(lines: list[str], kept: list[str], block: str, omitted: int) -> bool:
    """Whether one more block, the blocks already kept and the marker stay inside `CONTEXT_CHARS`."""
    candidate = "\n\n".join([*lines, *kept, block, _omitted(omitted)]).rstrip()
    return len(candidate) <= CONTEXT_CHARS


def _prefix_that_fits(
    lines: list[str], group: list[tuple[int, RiskFlag]], quotes: Mapping[str, str], total: int
) -> tuple[str, int]:
    """One group's longest flag prefix that fits with its quote and next steps; empty when none fits."""
    block, count = "", 0
    for size in range(1, len(group) + 1):
        candidate = _group_block(group[:size], quotes, CONTEXT_QUOTE_CHARS)
        if not _fits(lines, [], candidate, total - size):
            break
        block, count = candidate, size
    return block, count


def _quote_lines(path: str, quotes: Mapping[str, str], limit: int | None = None) -> list[str]:
    """One path's changed lines in a fenced block; no fence when the path has no code to show.

    A quote past `limit` keeps whole lines up to it and ends with `ELLIPSIS`, so the quote never passes
    `limit` and one oversized hunk cannot fill the context on its own.
    """
    quote = quotes.get(path, "") if path else ""
    if not quote:
        return []
    if limit is not None and len(quote) > limit:
        head = quote[: limit - len(ELLIPSIS) - 1]
        if "\n" in head:
            head = head.rsplit("\n", 1)[0]
        quote = f"{head}\n{ELLIPSIS}"
    return [FENCE, quote, "```"]


def _omitted(count: int) -> str:
    """The marker a capped context ends with: how many flags the User has to read elsewhere."""
    return f"{ELLIPSIS} and {count} more" if count else ""


def _kept(line: str) -> bool:
    """A line of the diff a reader needs: the hunk header, or an added or removed line, not the file heads."""
    return line.startswith(("@@", "+", "-")) and not line.startswith(("+++", "---"))


def _flag_line(number: int, flag: RiskFlag) -> str:
    """One numbered risk in plain words: the path a reader opens, what changed, and the package it names."""
    words = FLAG_WORDS.get(flag.flag, "the change needs a human look")
    line = f"{number}. `{flag.path}`: {words}" if flag.path else f"{number}. {sentence_start(words)}"
    return f"{line}: {flag.subject}" if flag.subject else line
