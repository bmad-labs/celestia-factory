"""The body of a Plan PR: what the PO understood, the gaps, and the areas the User always reviews (FR-5).

The Agent writes the first two parts; the third comes from `factory.toml` (`always_review`, AD-22), so a
plan always says whether the User has named such areas, even when the PO forgot to mention them.
"""

from collections.abc import Sequence

UNDERSTOOD = "**What I understood**"
GAPS = "**Gaps**"
ALWAYS_REVIEW = "**Always review**"
NONE_NAMED = (
    "The Blueprint names no always-review areas. You can add some in `factory.toml` (`always_review`)."
)


def read_back(summary: str, gaps: str, always_review: Sequence[str]) -> str:
    """The three sections in the order the User reads them: understood, gaps, always review."""
    areas = "\n".join(f"- `{area}`" for area in always_review)
    return "\n\n".join([UNDERSTOOD, summary.strip(), GAPS, gaps.strip(), ALWAYS_REVIEW, areas or NONE_NAMED])
