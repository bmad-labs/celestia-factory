"""The Plan PR and approval sections are the procedure the PO follows before the plan merges (Story 3.5)."""

from celestia.shared.domain.rules.github_writes import PR_BASES
from celestia.shared.domain.rules.plan_pr_only import plan_pr_only
from celestia.shared.files.repositories.po_skill_section import section

PLAN_STEPS = [
    "`summary`",
    "`body`",
    "`factory.toml` (`always_review`)",
    "always-review areas",
    "`CF412`",
    "Story PR",
]

APPROVAL_STEPS = [
    "`user-reply`",
    "`celestia decision record`",
    "`subject: split`",
    "`new-epic`",
    "`pr`",
    "`sha`",
    "`work_unit`",
    "`celestia request merge`",
    "`request.refused`",
    "`CF401`",
    "`CF402`",
    "Record the answer again at",
]


def test_should_name_the_three_body_parts_and_the_path_check_when_the_po_reads_the_plan_pr_section():
    # Arrange
    plan_section = section("### The Plan PR")

    # Act
    missing = [step for step in PLAN_STEPS if step not in plan_section]

    # Assert
    assert missing == []


def test_should_name_every_approval_step_when_the_po_reads_the_approval_section():
    # Arrange
    approval_section = section("### The User's approval of the plan")

    # Act
    missing = [step for step in APPROVAL_STEPS if step not in approval_section]

    # Assert
    assert missing == []


def test_should_list_the_same_paths_as_the_rule_when_the_po_reads_the_plan_pr_section():
    # Arrange
    plan_section = section("### The Plan PR")
    documented = [
        line.removeprefix("- ").strip("`")
        for line in plan_section.splitlines()
        if line.startswith("- `.ai-aftifacts/")
    ]

    # Act
    refused = [path for path in documented if plan_pr_only((path.replace("**", "x"),)) is not None]

    # Assert
    assert refused == []
    assert documented


def test_should_take_the_plan_base_from_the_rule_when_the_skill_names_it():
    # Arrange
    plan_section = section("### The Plan PR")

    # Act
    names_staging = f"base to `{PR_BASES['plan']}`" in plan_section

    # Assert
    assert names_staging
