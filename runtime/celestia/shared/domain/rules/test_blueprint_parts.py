import pytest

from celestia.shared.domain.rules.blueprint_parts import BlueprintCheck, check_blueprint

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
    result = target(files)

    # Assert
    assert result == expected
