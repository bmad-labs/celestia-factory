import pytest

from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.blueprint_review import CONFLICTS, FITS, BlueprintReview
from celestia.shared.domain.rules.open_pr_limit import plan_pr_units, shared_grade, waiting_shared_pulls
from celestia.shared.domain.types.github_objects import OpenPull
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT

PLANNING = DEFAULT_LAYOUT.planning_artifacts
RECORDS = DEFAULT_LAYOUT.implementation_artifacts
EPIC_1 = WorkUnit("epic-1", "project", DEFAULT_LAYOUT.epics, "The product.")
EPIC_2 = WorkUnit("epic-2", "project", DEFAULT_LAYOUT.epics, "The payments.")
QUICK = WorkUnit("spec-reset", "quick", f"{DEFAULT_LAYOUT.specs}/spec-reset/SPEC.md", "One requirement.")
EPICS = (
    "# Epics\n\n## Epic List\n\n### Epic 1: Login\nSign in.\n\n### Epic 2: Pay\nPay.\n\n"
    "## Epic 1: Login\n\n### Story 1.1: Form\nA form.\n\n## Epic 2: Pay\n\n### Story 2.1: Card\nA card.\n"
)


def _story(story_id, unit, order, title="A Story"):
    return Story(story_id, unit, title, "feature", (), (), (), order, None)


BASE = ([EPIC_1, EPIC_2], [_story("1-1", "epic-1", 1), _story("2-1", "epic-2", 2)])


def _units(head=BASE, changed=(), head_epics=EPICS, base=BASE):
    return plan_pr_units(base, head, changed, (EPICS, head_epics), DEFAULT_LAYOUT)


def test_should_name_no_unit_when_the_pr_changes_no_plan_entry():
    # Arrange
    changed = (DEFAULT_LAYOUT.sprint_status,)

    # Act
    result = _units(changed=changed)

    # Assert
    assert result == frozenset()


@pytest.mark.parametrize(
    "units",
    [[EPIC_1, EPIC_2, QUICK], [EPIC_1, WorkUnit("epic-2", "project", EPIC_2.path, "A new reason.")]],
)
def test_should_name_the_unit_when_the_pr_adds_or_changes_it(units):
    # Arrange
    head = (units, BASE[1])

    # Act
    result = _units(head)

    # Assert
    assert result == {units[-1].id}


@pytest.mark.parametrize(
    "stories",
    [
        [*BASE[1], _story("2-2", "epic-2", 3)],
        [BASE[1][0]],
        [BASE[1][0], _story("2-1", "epic-2", 2, "Another title")],
    ],
)
def test_should_name_the_unit_of_a_story_when_the_pr_adds_removes_or_changes_it(stories):
    # Arrange
    head = (BASE[0], stories)

    # Act
    result = _units(head)

    # Assert
    assert result == {"epic-2"}


def test_should_name_only_the_new_storys_unit_when_the_add_moves_the_order_of_later_stories():
    # Arrange
    stories = [BASE[1][0], _story("1-2", "epic-1", 2), _story("2-1", "epic-2", 3)]

    # Act
    result = _units((BASE[0], stories))

    # Assert
    assert result == {"epic-1"}


@pytest.mark.parametrize(
    ("path", "unit"),
    [
        (f"{RECORDS}/spec-2-1-card.md", "epic-2"),
        (f"{RECORDS}/epic-2-context.md", "epic-2"),
        (f"{DEFAULT_LAYOUT.specs}/spec-reset/SPEC.md", "spec-reset"),
        (f"{DEFAULT_LAYOUT.specs}/spec-reset/stories/1-mail.md", "spec-reset"),
        (f"{DEFAULT_LAYOUT.specs}/spec-reset/stories.yaml", "spec-reset"),
    ],
)
def test_should_name_the_unit_when_the_pr_changes_one_of_its_files(path, unit):
    # Arrange
    changed = (path,)

    # Act
    result = _units(changed=changed)

    # Assert
    assert result == {unit}


@pytest.mark.parametrize(
    "head_epics",
    [
        EPICS.replace("A card.", "A card and a wallet."),
        EPICS.replace("### Epic 2: Pay\nPay.", "### Epic 2: Pay\nPay twice."),
    ],
)
def test_should_name_the_epic_when_its_section_of_the_epics_file_changes(head_epics):
    # Arrange
    changed = (f"{PLANNING}/epics.md",)

    # Act
    result = _units(changed=changed, head_epics=head_epics)

    # Assert
    assert result == {"epic-2"}


def test_should_name_the_new_epic_alone_when_one_is_appended_to_the_epics_file():
    # Arrange
    head_epics = f"{EPICS}\n## Epic 3: Refunds\n\n### Story 3.1: Undo\nUndo.\n"

    # Act
    result = _units(head_epics=head_epics)

    # Assert
    assert result == {"epic-3"}


def _review(result):
    return BlueprintReview(result, "before", "after", "why", "flowchart LR\n a --> b")


DESIGN = (f"{PLANNING}/architecture/a/designs/api.md",)
PRD = (f"{PLANNING}/prds/p/prd.md",)


@pytest.mark.parametrize(
    ("new", "old", "review", "expected"),
    [
        (DESIGN, DESIGN, None, "gold"),
        (PRD, PRD, _review(FITS), "silver"),
        (DESIGN, PRD, None, None),
        (DESIGN, DESIGN, _review(CONFLICTS), None),
    ],
)
def test_should_answer_the_grade_when_both_blueprint_prs_have_it(new, old, review, expected):
    # Arrange
    layout = DEFAULT_LAYOUT

    # Act
    result = shared_grade(new, old, review, layout)

    # Assert
    assert result == expected


def test_should_list_the_shared_factory_prs_that_wait_when_the_open_prs_are_read():
    # Arrange
    pulls = (
        OpenPull(1, "plan/a", by_factory=True),
        OpenPull(2, "blueprint/b", by_factory=True),
        OpenPull(3, "proposal/2026-12-30", by_factory=True),
        OpenPull(4, "plan/draft", by_factory=True, is_draft=True),
        OpenPull(5, "proposal/user-x", by_factory=True, labels=("manual",)),
        OpenPull(6, "plan/fork", by_factory=False),
        OpenPull(7, "story/1-1-a", by_factory=True),
        OpenPull(8, "wiki/2026-12-30", by_factory=True),
    )

    # Act
    result = waiting_shared_pulls(pulls)

    # Assert
    assert [pull.number for pull in result] == [1, 2, 3]


@pytest.mark.parametrize("fence", ["```", "~~~"])
def test_should_name_the_epic_when_a_line_after_a_fenced_comment_changes(fence):
    # Arrange
    base_epics = f"## Epic 1: Login\n\n{fence}sh\n# install\n{fence}\n\nOne try.\n"

    # Act
    units = plan_pr_units(
        BASE, BASE, (), (base_epics, base_epics.replace("One try.", "Two tries.")), DEFAULT_LAYOUT
    )

    # Assert
    assert units == {"epic-1"}
