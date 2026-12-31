"""AD-16, FR-33, D34: the PR Grade of a Blueprint Change PR, from the files it changes and its Blueprint review.

The watch shows it as a label and `merge-proposal` computes it again at the head it merges, so both read
this one rule. The lowest grade of all files counts. Bronze here says that the User's own words change, or that
the change goes against them, not that a check failed.
"""

from collections.abc import Iterable

from celestia.shared.domain.rules.blueprint_review import BlueprintReview
from celestia.shared.domain.rules.pr_grade import BRONZE, GOLD, SILVER
from celestia.shared.domain.rules.protected_path import repo_path_matches
from celestia.shared.domain.types.product_layout import ProductLayout

# The grade of each `ProductLayout.blueprint_parts` key; a file of no part is Bronze.
PART_GRADES = {
    "intent": BRONZE,
    "holdouts": BRONZE,
    "prd": SILVER,
    "architecture": SILVER,
    "spec": SILVER,
    "design": GOLD,
}
_LOWEST_FIRST = (BRONZE, SILVER, GOLD)


def blueprint_grade(paths: Iterable[str], layout: ProductLayout, review: BlueprintReview | None) -> str:
    """`gold`, `silver` or `bronze` for the changed paths, rename sources included.

    A PR with no changed file is Bronze, as `pr_grade` answers it: there is nothing to review. `review` is the
    one of the same head; with none yet, the files alone give the grade, and the merge asks for the review.
    """
    if review is not None and review.conflicts:
        return BRONZE
    grades = {_file_grade(path, layout) for path in paths}
    return next((grade for grade in _LOWEST_FIRST if grade in grades), BRONZE)


def _file_grade(path: str, layout: ProductLayout) -> str:
    # `bmad-correct-course` writes this file beside any Blueprint change, so it says nothing about the change.
    if repo_path_matches(path, (layout.change_proposal,)):
        return GOLD
    parts = {part.key for part in layout.blueprint_parts() if repo_path_matches(path, part.globs)}
    if "design" in parts:
        # By default the design folders sit inside the architecture folder.
        parts.discard("architecture")
    grades = {PART_GRADES[key] for key in parts}
    return next((grade for grade in _LOWEST_FIRST if grade in grades), BRONZE)
