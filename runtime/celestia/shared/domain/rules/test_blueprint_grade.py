from dataclasses import replace

import pytest

from celestia.shared.domain.rules.blueprint_grade import PART_GRADES, blueprint_grade
from celestia.shared.domain.rules.blueprint_review import BlueprintReview
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintGlobs, ProductLayout

P = DEFAULT_LAYOUT.planning_artifacts
DESIGN = f"{P}/architecture/shop-2026-12-01/designs/api.md"
SPINE = f"{P}/architecture/ARCHITECTURE-SPINE.md"
PRD = f"{P}/prds/prd.md"
INTENT = f"{P}/intent/intent.md"
HOLDOUT = f"{P}/holdouts/HS-01.md"
CHANGE_PROPOSAL = f"{P}/sprint-change-proposal-2026-12-30-cache.md"
FITS = BlueprintReview("fits", "It was so.", "It is so.", "You asked for it.", "flowchart LR\n    A --> B")
CONFLICT = replace(FITS, result="conflicts", conflicts_with="The User keeps one sign-in page.")
IN_DESIGN = ProductLayout(
    planning_artifacts="docs/plan",
    blueprint=BlueprintGlobs(
        intent=("docs/designs/intent.md",), prd=("docs/designs/prd.md",), design=("docs/designs/**",)
    ),
)


@pytest.mark.parametrize(
    ("paths", "grade"),
    [
        ((DESIGN,), "gold"),
        ((f"{P}/design/screens.md",), "gold"),
        ((DESIGN.upper(),), "gold"),
        ((CHANGE_PROPOSAL,), "gold"),
        ((DESIGN, CHANGE_PROPOSAL), "gold"),
        ((SPINE,), "silver"),
        ((PRD,), "silver"),
        ((f"{P}/reset/SPEC.md",), "silver"),
        ((DESIGN, SPINE), "silver"),
        ((PRD, CHANGE_PROPOSAL), "silver"),
        ((INTENT,), "bronze"),
        ((HOLDOUT,), "bronze"),
        ((DESIGN, SPINE, INTENT), "bronze"),
        ((DESIGN, HOLDOUT), "bronze"),
        (("src/app.py",), "bronze"),
        ((DESIGN, "src/app.py"), "bronze"),
        ((f"{P}/epics.md",), "bronze"),
        ((f"{P}/design/../../../src/app.py",), "bronze"),
        ((f"../{DESIGN}",), "bronze"),
        ((), "bronze"),
    ],
)
def test_should_answer_the_lowest_grade_when_the_files_change(paths, grade):
    # Arrange
    target = blueprint_grade

    # Act
    answer = target(paths, DEFAULT_LAYOUT, FITS)

    # Assert
    assert answer == grade


@pytest.mark.parametrize(
    ("path", "grade"),
    [
        ("docs/designs/api.md", "gold"),
        ("docs/designs/prd.md", "silver"),
        ("docs/designs/intent.md", "bronze"),
    ],
)
def test_should_keep_the_grade_of_the_scope_when_the_design_folder_holds_it(path, grade):
    # Arrange
    target = blueprint_grade

    # Act
    answer = target((path,), IN_DESIGN, None)

    # Assert
    assert answer == grade


@pytest.mark.parametrize("paths", [(DESIGN,), (PRD,), (INTENT,)], ids=["gold", "silver", "bronze"])
def test_should_answer_bronze_when_the_review_names_a_conflict(paths):
    # Arrange
    target = blueprint_grade

    # Act
    answer = target(paths, DEFAULT_LAYOUT, CONFLICT)

    # Assert
    assert answer == "bronze"


def test_should_grade_every_part_when_the_layout_names_its_parts():
    # Arrange
    parts = {part.key for part in DEFAULT_LAYOUT.blueprint_parts()}

    # Act
    graded = set(PART_GRADES)

    # Assert
    assert graded == parts
