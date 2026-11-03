"""Story 4.5: the Dev Agent pushes its branch and opens one Story PR linked to the Story (FR-20, AD-23).

`epics.md:1322-1323`: an `in-review` result becomes a Story PR to `staging` whose title starts with the
Factory Story id, whose body says what was built and what was decided, plain summary first, and whose run
evidence is never committed. The text is the deliverable, so these tests read `skills/factory-dev/SKILL.md`.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

DEV_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-dev" / "SKILL.md"


@pytest.mark.parametrize(
    "wording",
    [
        "`in-review`",
        "`celestia push`",
        "`story/<id>-<slug>`",
        "`celestia pr open`",
        "`kind: story`",
        "starts with that id",
        "`summary`",
        "`## Built`",
        "`## Decided`",
    ],
)
def test_should_name_the_push_and_the_story_pr_when_the_dev_reads_the_section(wording):
    # Arrange
    story_pr = section("## Open the Story PR", DEV_SKILL)

    # Act
    missing = wording not in story_pr

    # Assert
    assert missing is False


def test_should_keep_the_run_evidence_out_of_the_pr_when_the_dev_reads_the_section():
    # Arrange
    story_pr = section("## Open the Story PR", DEV_SKILL)
    expected = ("bmad-build-auto-result-*.md", "`.factory/runs/<story-id>/`", "never enter it")

    # Act
    missing = [wording for wording in expected if wording not in story_pr]

    # Assert
    assert missing == []


def test_should_open_no_pr_for_a_blocked_build_when_the_dev_reads_the_section():
    # Arrange
    story_pr = section("## Open the Story PR", DEV_SKILL)

    # Act
    answer = "`blocked` build opens no PR" in story_pr

    # Assert
    assert answer is True


def test_should_place_the_story_pr_section_after_the_before_you_code_section():
    # Arrange
    headings = [line for line in DEV_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index("## Before you code"), headings.index("## Open the Story PR"))

    # Assert
    assert order == (headings.index("## Before you code"), headings.index("## Before you code") + 1)
