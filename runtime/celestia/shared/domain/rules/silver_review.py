"""FR-33, FR-12: the words of an approval question, so the User can judge the pull request in 30 seconds.

A Silver grade asks the User unless `silver_approver` is `factory`, and a Gold grade when `gold_approver` is
`user`. The User has not read this code, so the ask first shows what the PR changes and why, in the words of the
Review Lead, then why the Factory asks. The risks with their paths and the changed lines, quoted once each from
the graded diff, stand in a closed block. It does not name the grade, which the PR shows as a label.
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
from celestia.shared.domain.rules.user_message import before_after, one_line, sentence_start, table
from celestia.shared.domain.types.change_explanation import ChangeExplanation

# A quote long enough to judge a flag and short enough to read on a phone. The character bounds keep one
# minified line from filling the Escalation context (`text` caps at 20 000).
QUOTE_LINES = 12
QUOTE_LINE_CHARS = 200
QUOTE_CHARS = 1500
# `_common.schema.json#/$defs/text` caps one record's context at 20 000 characters.
CONTEXT_CHARS = 20_000
# One quote may take a tenth of the Escalation context: an oversized lock hunk would starve every later
# path, while a quote from `quoted()` stays under 1 500 characters.
CONTEXT_QUOTE_CHARS = CONTEXT_CHARS // 10
ELLIPSIS = "…"
FENCE = "```diff"
STEPS = ("Write the code", "Test it", "Review the code", "You approve it", "Merge into staging")
CURRENT_STEP = 4
OPTIONS = ("Approve the merge", "Send it back with changes")
EFFECTS = (
    "The Factory merges the pull request into `staging`, the shared branch where you can try finished work.",
    "Write what to change after the number. The Factory changes the code, tests it and asks for a new review.",
)
# Only the User merges a Setup PR, so its words never promise a merge by the Factory.
SETUP_STEPS = ("Write the setup", "Test it", "Review it", "You approve it", "You merge it")
SETUP_OPTIONS = ("Approve it", "Send it back with changes")
SETUP_EFFECTS = (
    "Then you press **Merge** on this pull request. It goes into your main branch, and only you can merge there.",
    EFFECTS[1],
)
# What each flag means, in words that need no Factory document. The two breaking flags come only from a
# finding the reviewer marked as breaking (`finding_flags`), so their words name the reviewer.
FLAG_WORDS = {
    ALWAYS_REVIEW: "you asked to see every change of this file",
    MAJOR_UPGRADE: "a package moves to a new major version, which can break the product",
    BREAKING_SCHEMA: "the reviewer says that this change can break stored data",
    BREAKING_API: "the reviewer says that this change can break other code",
    LOOSENED_QUALITY: "an automatic quality check is less strict than before",
    WEAKENED_TEST: "a test checks less than before",
    UNPLANNED_DEPENDENCY: "a new package that the plan does not name",
}
# The same for the open part of the question, which names no file.
ASK_WORDS = {
    ALWAYS_REVIEW: "You asked to see every change of some files, and this pull request changes such files",
    BREAKING_SCHEMA: "The reviewer says that this change can break data that is already stored",
    BREAKING_API: "The reviewer says that this change can break other code that uses this part",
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
NO_EXPLANATION = (
    "The reviewer wrote no summary of this change. The top of this pull request says what it does."
)
ASK_REASONS = (
    "**Why the Factory asks you**\n\nAll automatic checks passed and the reviewer approved the code. "
    "But the change touches something that only you can approve:"
)
CODE_OPEN = "<details>\n<summary>The code: the files and the changed lines</summary>"
CODE_CLOSE = "</details>"
# A lock file can name dozens of packages; the closed block lists each one.
NAMED_PACKAGES = 10

NO_RISK_CONTEXT = (
    "All automatic checks passed, the reviewer approved the code, and nothing in it needs a special look. Your "
    "settings say that you approve such a change before the merge."
)
RECOMMENDATION = (
    "The automatic checks passed and the reviewer approved the code. Send reply 1 if you want this change, "
    "and reply 2 if something in it is wrong."
)
NO_RISK_RECOMMENDATION = (
    "The automatic checks passed and the reviewer approved the code. Send reply 1 if you want this change, "
    "and reply 2 if you want it to be different."
)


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
    way, so one 300 KB minified line never overflows the Escalation's text cap. A diff with no added or
    removed line answers empty text, which the caller leaves out rather than showing an empty fence.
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


def explained(explanation: ChangeExplanation | None) -> str:
    """What the PR changes and why, as one sentence, a picture and a table; no file name and no code."""
    if explanation is None:
        return NO_EXPLANATION
    return f"**{one_line(explanation.headline)}**\n\n{drawn_change(explanation)}"


def drawn_change(explanation: ChangeExplanation) -> str:
    """The picture of the change, the table of its reasons, and what no test proved."""
    parts = [
        before_after(explanation.before, explanation.after),
        table(("What changes", "Why"), explanation.changes),
    ]
    if explanation.watch_out:
        parts.append(f"**Watch out:** {one_line(explanation.watch_out)}")
    return "\n\n".join(parts)


def ask_reasons(flags: Sequence[RiskFlag]) -> str:
    """Why the PR waits for the User: one line per kind of risk, however many files it touches."""
    kinds: dict[str, list[RiskFlag]] = {}
    for flag in flags:
        kinds.setdefault(flag.flag, []).append(flag)
    return "\n".join([ASK_REASONS, "", *(_reason(kind, found) for kind, found in kinds.items())])


def _reason(kind: str, flags: Sequence[RiskFlag]) -> str:
    files = len({flag.path for flag in flags if flag.path})
    counted = f"{files} file" if files == 1 else f"{files} files"
    packages = list(
        dict.fromkeys(
            f"`{flag.subject}` (licence: {flag.licence})" if flag.licence else f"`{flag.subject}`"
            for flag in flags
            if flag.subject
        )
    )
    named = ", ".join(packages[:NAMED_PACKAGES])
    more = f" and {len(packages) - NAMED_PACKAGES} more" if len(packages) > NAMED_PACKAGES else ""
    if kind == MAJOR_UPGRADE and packages:
        return f"- A package moves to a new major version, which can break the product: {named}{more}."
    if kind == UNPLANNED_DEPENDENCY and packages:
        return (
            f"- It adds packages that the plan does not name: {named}{more}. Approve only if you want them."
        )
    words = ASK_WORDS.get(kind) or sentence_start(FLAG_WORDS.get(kind, "the change needs a human look"))
    return f"- {words} ({counted})." if files else f"- {words}."


def escalation_context(
    flags: Sequence[RiskFlag], quotes: Mapping[str, str], explanation: ChangeExplanation | None = None
) -> str:
    """The Escalation's context: what changes, why the User is asked, then the code in a closed block (FR-33).

    The closed block holds one part per path: its numbered flags, its code once, then each distinct
    recommendation under the numbers it covers. A Gold grade has no flag, so its context says that nothing
    needs a special look.
    """
    if not flags:
        return f"{explained(explanation)}\n\n{NO_RISK_CONTEXT}"
    lines = [explained(explanation), ask_reasons(flags), CODE_OPEN]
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
    return _joined(lines, kept, len(flags) - kept_flags)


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
    return len(_joined(lines, [*kept, block], omitted)) <= CONTEXT_CHARS


def _joined(lines: Sequence[str], kept: Sequence[str], omitted: int) -> str:
    """The whole context: the parts, the count of the flags left out, and the end of the closed block."""
    return "\n\n".join(part for part in (*lines, *kept, _omitted(omitted), CODE_CLOSE) if part)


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
