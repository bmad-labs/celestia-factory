"""FR-33, FR-12: the one PR comment a Silver grade posts, so the User can judge it in 30 seconds.

A Silver grade asks the User; the ask names the grade, every risk flag with the path a reader opens, and
the changed lines at that path quoted from the graded diff. The body is one deterministic text: the same
grade at the same SHA always writes the same comment, so `comment_once` finds it instead of posting again.
"""

from collections.abc import Mapping, Sequence

from celestia.shared.domain.rules.risk_flags import RiskFlag

# A quote long enough to judge a flag and short enough to read on a phone.
QUOTE_LINES = 12
ELLIPSIS = "…"
FENCE = "```diff"
HEADING = "**Silver** — PR #{pr} needs your review."
ACTION = (
    "**Approve** it and I merge it as it is. **Comment with the changes** you want and it goes back "
    "to the Lab."
)


def quoted(diff_text: str) -> str:
    """The `+`/`-` lines and their `@@` headers of one file's diff, cut at `QUOTE_LINES`.

    A cut quote ends with `…`, so the reader knows the file holds more. A diff with no added or removed
    line answers empty text, which the caller leaves out rather than showing an empty fence.
    """
    kept = [line for line in diff_text.splitlines() if _kept(line)]
    if len(kept) <= QUOTE_LINES:
        return "\n".join(kept)
    return "\n".join([*kept[:QUOTE_LINES], ELLIPSIS])


def quoted_paths(flags: Sequence[RiskFlag], changed: Sequence[str]) -> tuple[str, ...]:
    """Each distinct path a flag names that the PR changed, in flag order.

    A flag whose path left the diff has no code to quote: the grade names it, and the ask leaves the
    fence out rather than showing an empty one.
    """
    changes = frozenset(changed)
    return tuple(dict.fromkeys(flag.path for flag in flags if flag.path and flag.path in changes))


def review_comment(pr: int, flags: Sequence[RiskFlag], quotes: Mapping[str, str]) -> str:
    """The ask: one line naming the grade and the PR, one numbered line per flag, its code, the answer."""
    lines = [HEADING.format(pr=pr), ""]
    for number, flag in enumerate(flags, start=1):
        lines.append(_flag_line(number, flag))
        quote = quotes.get(flag.path, "") if flag.path else ""
        if quote:
            lines.extend([FENCE, quote, "```"])
        lines.append("")
    lines.append(ACTION)
    return "\n".join(lines)


def _kept(line: str) -> bool:
    """A line of the diff a reader needs: the hunk header, or an added or removed line, not the file heads."""
    return line.startswith(("@@", "+", "-")) and not line.startswith(("+++", "---"))


def _flag_line(number: int, flag: RiskFlag) -> str:
    """One numbered flag; a flag that names no path keeps its name alone."""
    return f"{number}. `{flag.flag}` at `{flag.path}`" if flag.path else f"{number}. `{flag.flag}`"
