"""FR-33, FR-12: the one PR comment a Silver grade posts, so the User can judge it in 30 seconds.

A Silver grade asks the User; the ask names the grade, every risk flag with the path a reader opens, and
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

# A quote long enough to judge a flag and short enough to read on a phone. The character bounds keep one
# minified line from filling the Escalation context (`text` caps at 20 000) and the PR comment (65 536).
QUOTE_LINES = 12
QUOTE_LINE_CHARS = 200
QUOTE_CHARS = 1500
# `_common.schema.json#/$defs/text` caps one record's context at 20 000 characters.
CONTEXT_CHARS = 20_000
# GitHub caps a comment body at 65 536; a wide always-review PR must still post its ask.
COMMENT_CHARS = 65_000
SHA_CHARS = 12
ELLIPSIS = "…"
FENCE = "```diff"
HEADING = "**Silver** — PR #{pr} needs your review."
ACTION = (
    "**Approve** it and I merge it as it is. **Comment with the changes** you want and it goes back "
    "to the Lab."
)
# One next step per flag: FR-17's recommendation, tied to the code the User is looking at (J24).
RECOMMENDATIONS = {
    ALWAYS_REVIEW: "Read the area's logic before you approve: this path is one you always review.",
    MAJOR_UPGRADE: "Run the product's checks against the new major before you approve.",
    BREAKING_SCHEMA: "Check the migration and every caller of the changed schema.",
    BREAKING_API: "Check every caller of the changed API.",
    LOOSENED_QUALITY: "Read why the quality check was loosened before you approve.",
    WEAKENED_TEST: "Read the test that lost cases before you approve.",
}
ESCALATION_HEADING = "PR {pr} at `{sha}` is Silver. Every risk flag, its changed lines and the next step:"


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
    """The flags grouped by path in first-seen order; a flag with no path is a group of its own."""
    keys: list[object] = []
    grouped: dict[object, list[tuple[int, RiskFlag]]] = {}
    for number, flag in enumerate(flags, start=1):
        key: object = flag.path if flag.path else object()
        if key not in grouped:
            keys.append(key)
            grouped[key] = []
        grouped[key].append((number, flag))
    return [grouped[key] for key in keys]


def review_comment(pr: int, flags: Sequence[RiskFlag], quotes: Mapping[str, str]) -> str:
    """The ask: one line naming the grade and the PR, each path's numbered lines, its code, the answer."""
    lines = [HEADING.format(pr=pr), ""]
    for group in _groups(flags):
        lines.extend(_flag_line(number, flag) for number, flag in group)
        lines.extend(_quote_lines(group[0][1].path, quotes))
        lines.append("")
    lines.append(ACTION)
    body = "\n".join(lines)
    if len(body) <= COMMENT_CHARS:
        return body
    return body[: COMMENT_CHARS - len(ELLIPSIS)] + ELLIPSIS


def escalation_context(pr: int, sha: str, flags: Sequence[RiskFlag], quotes: Mapping[str, str]) -> str:
    """The Escalation's context: one block per path, one next step per distinct recommendation (FR-33, J24).

    The PR comment and the Escalation quote the same lines from one `quotes` map, so the User reads one
    fact in both places. A block holds its path's numbered flags, its code once, then each distinct
    recommendation under the numbers it covers. The recommendation sits after the code, because a generic
    sentence at the end is what J24 found unusable.
    """
    lines = [ESCALATION_HEADING.format(pr=pr, sha=sha[:SHA_CHARS])]
    kept: list[str] = []
    kept_flags = 0
    for index, group in enumerate(_groups(flags)):
        block = _group_block(group, quotes)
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


def _group_block(group: list[tuple[int, RiskFlag]], quotes: Mapping[str, str]) -> str:
    """One path's numbered flags, its fenced quote, then its distinct recommendations with their numbers."""
    lines = [_flag_line(number, flag) for number, flag in group]
    lines.extend(_quote_lines(group[0][1].path, quotes))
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
        candidate = _group_block(group[:size], quotes)
        if not _fits(lines, [], candidate, total - size):
            break
        block, count = candidate, size
    return block, count


def _quote_lines(path: str, quotes: Mapping[str, str]) -> list[str]:
    """One path's changed lines in a fenced block; no fence when the path has no code to show."""
    quote = quotes.get(path, "") if path else ""
    return [FENCE, quote, "```"] if quote else []


def _omitted(count: int) -> str:
    """The marker a capped context ends with: how many flags the User has to read elsewhere."""
    return f"{ELLIPSIS} and {count} more" if count else ""


def _kept(line: str) -> bool:
    """A line of the diff a reader needs: the hunk header, or an added or removed line, not the file heads."""
    return line.startswith(("@@", "+", "-")) and not line.startswith(("+++", "---"))


def _flag_line(number: int, flag: RiskFlag) -> str:
    """One numbered flag; a flag that names no path keeps its name alone, and a subject follows it."""
    line = f"{number}. `{flag.flag}` at `{flag.path}`" if flag.path else f"{number}. `{flag.flag}`"
    return f"{line}: {flag.subject}" if flag.subject else line
