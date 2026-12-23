import pytest

from celestia.shared.domain.rules.blueprint_parts import (
    BlueprintCheck,
    check_blueprint,
    listing_roots,
    repo_files,
)
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintGlobs, ProductLayout

# The default parts with the repo root as their base and `holdouts/` as the holdouts folder, so the paths
# below read as Blueprint paths.
PARTS = ProductLayout(holdouts="holdouts").blueprint_parts(".")

FULL = [
    "intent/ai-software-factory/intent.md",
    "prds/prd-shop/prd.md",
    "architecture/arch-shop/ARCHITECTURE-SPINE.md",
    "design/api.md",
    "specs/spec-shop/SPEC.md",
    "holdouts/checkout.md",
]


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (FULL, BlueprintCheck((), ())),
        (
            [],
            BlueprintCheck(
                ("intent", "PRD", "architecture", "technical design"), ("spec", "Holdout Scenarios")
            ),
        ),
        (FULL[:3] + FULL[4:], BlueprintCheck(("technical design",), ())),
        (
            [*FULL[:3], "architecture/arch-shop/designs/01/README.md", *FULL[4:]],
            BlueprintCheck((), ()),
        ),
        (FULL[:4], BlueprintCheck((), ("spec", "Holdout Scenarios"))),
        (["intent", *FULL[1:]], BlueprintCheck(("intent",), ())),
        (["notes/intent/x.md", *FULL[1:]], BlueprintCheck(("intent",), ())),
        ([*FULL[:4], "SPEC.md", "holdouts/a/b.md"], BlueprintCheck((), ())),
        ([*FULL[:4], "specs/spec.md"], BlueprintCheck((), ("spec", "Holdout Scenarios"))),
    ],
    ids=[
        "full",
        "empty",
        "no-technical-design",
        "technical-design-in-architecture-designs",
        "no-optional-parts",
        "intent-is-a-file-not-a-folder",
        "intent-folder-not-at-the-top",
        "spec-at-the-top-and-nested-holdouts",
        "spec-needs-the-name-SPEC.md",
    ],
)
def test_should_name_absent_parts_when_the_blueprint_files_are_checked(files, expected):
    # Arrange
    target = check_blueprint

    # Act
    result = target(files, PARTS)

    # Assert
    assert result == expected


DESIGN_OUTSIDE = ProductLayout(blueprint=BlueprintGlobs(design=("docs/designs/**",)))
PLANNING = DEFAULT_LAYOUT.planning_artifacts


def test_should_find_the_design_part_when_design_sits_outside_the_planning_folder():
    # Arrange
    files = [f"{PLANNING}/intent/i.md", f"{PLANNING}/prds/p.md", f"{PLANNING}/architecture/a.md"]
    parts = DESIGN_OUTSIDE.blueprint_parts()

    # Act
    result = check_blueprint([*files, "docs/designs/board.md"], parts)

    # Assert
    assert result == BlueprintCheck((), ("spec", "Holdout Scenarios"))


@pytest.mark.parametrize(
    ("parts", "roots"),
    [
        (DEFAULT_LAYOUT.blueprint_parts(), (PLANNING,)),
        (DESIGN_OUTSIDE.blueprint_parts(), (PLANNING, "docs/designs")),
        (DEFAULT_LAYOUT.blueprint_parts("."), (".",)),
    ],
    ids=["default-lists-the-planning-folder", "a-part-outside-adds-its-folder", "a-root-base-lists-the-repo"],
)
def test_should_list_each_part_folder_once_when_the_listing_roots_are_read(parts, roots):
    # Arrange
    target = listing_roots

    # Act
    result = target(parts)

    # Assert
    assert result == roots


def test_should_join_each_root_to_its_files_when_the_listings_are_combined():
    # Arrange
    listings = {"docs": ["a.md", "b/c.md"], ".": ["README.md"], "gone": None}

    # Act
    result = repo_files(listings)

    # Assert
    assert result == ["docs/a.md", "docs/b/c.md", "README.md"]
