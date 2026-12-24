from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.rules.plan_change import (
    DependencyChange,
    changed_dependencies,
    removed_running,
    running_specs,
    stay_refusal,
)
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, LayoutFiles, ProductLayout

DECISION = "0199a6f0-0530-7000-8000-000000000053"


def _unit(unit_id="epic-3", approved_by=DECISION):
    return WorkUnit(
        id=unit_id,
        flow="project",
        path=".ai-aftifacts/planning-artifacts/epics.md",
        reason="Several Stories share one design.",
        approved_by=approved_by,
    )


def _story(story_id="3-1", unit="epic-3", title="The first Story", depends_on=(), order=1):
    return Story(
        id=story_id,
        unit=unit,
        title=title,
        kind="feature",
        depends_on=tuple(depends_on),
        touches=("src/**",),
        blueprint_refs=(),
        order=order,
        spec_file=None,
    )


def _entries(units=(), stories=()):
    return list(units), list(stories)


def test_should_accept_a_story_change_inside_the_approved_unit_when_one_unit_is_approved():
    # Arrange
    base = _entries([_unit()], [_story()])
    head = _entries([_unit()], [_story(title="The first Story, revised")])

    # Act
    refusal = stay_refusal(base, head, "epic-3")

    # Assert
    assert refusal is None


def test_should_refuse_a_new_unit_when_the_plan_adds_one():
    # Arrange
    base = _entries([_unit()], [_story()])
    head = _entries([_unit(), _unit("epic-4")], [_story()])

    # Act
    refusal = stay_refusal(base, head, "epic-4")

    # Assert
    assert refusal is not None
    assert "epic-4" in refusal
    assert "Decision Record" in refusal


def test_should_refuse_a_unit_that_is_not_on_staging_when_the_request_names_it():
    # Arrange
    base = _entries([_unit()], [_story()])
    head = _entries([_unit()], [_story()])

    # Act
    refusal = stay_refusal(base, head, "epic-9")

    # Assert
    assert refusal == "work unit epic-9 is not in the plan on `staging`"


def test_should_refuse_an_unapproved_unit_when_the_first_split_has_no_decision_record():
    # Arrange
    base = _entries([_unit(approved_by=None)], [_story()])
    head = _entries([_unit(approved_by=None)], [_story(title="Revised")])

    # Act
    refusal = stay_refusal(base, head, "epic-3")

    # Assert
    assert refusal is not None
    assert "approved_by" in refusal


def test_should_refuse_the_dropped_line_when_the_branch_predates_the_approval():
    # Arrange
    base = _entries([_unit()], [_story()])
    head = _entries([_unit(approved_by=None)], [_story()])

    # Act
    refusal = stay_refusal(base, head, "epic-3")

    # Assert
    assert refusal is not None
    assert "rebase" in refusal


def test_should_refuse_the_unit_itself_when_only_its_path_changed():
    # Arrange
    base = _entries([_unit()], [_story()])
    moved = WorkUnit(
        id="epic-3",
        flow="project",
        path=".ai-aftifacts/planning-artifacts/other.md",
        reason="Several Stories share one design.",
        approved_by=DECISION,
    )
    head = _entries([moved], [_story()])

    # Act
    refusal = stay_refusal(base, head, "epic-3")

    # Assert
    assert refusal is not None
    assert "not only its Stories" in refusal


def test_should_refuse_another_units_story_when_the_plan_adds_it():
    # Arrange
    base = _entries([_unit(), _unit("epic-4")], [_story()])
    head = _entries(
        [_unit(), _unit("epic-4")],
        [_story(), _story("4-1", unit="epic-4")],
    )

    # Act
    refusal = stay_refusal(base, head, "epic-3")

    # Assert
    assert refusal is not None
    assert "4-1" in refusal
    assert "epic-4" in refusal


def test_should_refuse_a_story_moved_into_the_unit_when_it_belongs_to_another():
    # Arrange
    base = _entries([_unit(), _unit("epic-4")], [_story(), _story("4-1", unit="epic-4")])
    head = _entries([_unit(), _unit("epic-4")], [_story(), _story("4-1", unit="epic-3")])

    # Act
    refusal = stay_refusal(base, head, "epic-3")

    # Assert
    assert refusal is not None
    assert "4-1" in refusal


def test_should_refuse_a_removed_unit_when_the_plan_drops_it():
    # Arrange
    base = _entries([_unit(), _unit("epic-4")], [_story()])
    head = _entries([_unit()], [_story()])

    # Act
    refusal = stay_refusal(base, head, "epic-4")

    # Assert
    assert refusal is not None
    assert "removes work unit epic-4" in refusal


def test_should_name_the_running_spec_when_a_running_story_owns_it():
    # Arrange
    paths = (".ai-aftifacts/specs/spec-billing/stories/3-export.md", "src/billing.py")
    runs = [Run("billing.3", state=RunState.BUILDING)]

    # Act
    found = running_specs(paths, runs, DEFAULT_LAYOUT)

    # Assert
    assert found == (("billing.3", paths[0]),)


def test_should_ignore_the_spec_when_its_story_is_parked_or_merged():
    # Arrange
    paths = (".ai-aftifacts/specs/spec-billing/stories/3-export.md",)
    runs = [Run("billing.3", state=RunState.PARKED), Run("billing.4", state=RunState.MERGED)]

    # Act
    found = running_specs(paths, runs, DEFAULT_LAYOUT)

    # Assert
    assert found == ()


def test_should_ignore_a_changed_file_when_it_is_not_a_spec():
    # Arrange
    paths = (".ai-aftifacts/planning-artifacts/epics.md",)
    runs = [Run("billing.3", state=RunState.BUILDING)]

    # Act
    found = running_specs(paths, runs, DEFAULT_LAYOUT)

    # Assert
    assert found == ()


def test_should_name_the_removed_story_when_its_run_is_running():
    # Arrange
    base = [_story()]
    head = []
    runs = [Run("3-1", state=RunState.BUILDING)]

    # Act
    removed = removed_running(base, head, runs)

    # Assert
    assert removed == ("3-1",)


def test_should_ignore_a_removed_story_when_it_is_parked_or_merged():
    # Arrange
    base = [_story()]
    head = []
    runs = [Run("3-1", state=RunState.PARKED), Run("3-2", state=RunState.MERGED)]

    # Act
    removed = removed_running(base, head, runs)

    # Assert
    assert removed == ()


def test_should_ignore_a_story_when_the_plan_keeps_it():
    # Arrange
    base = [_story()]
    head = [_story(title="Revised")]
    runs = [Run("3-1", state=RunState.BUILDING)]

    # Act
    removed = removed_running(base, head, runs)

    # Assert
    assert removed == ()


def test_should_report_a_dependency_change_when_the_head_plan_adds_one():
    # Arrange
    base = [_story("3-1")]
    head = [_story("3-2", order=1), _story("3-1", depends_on=("3-2",), order=2)]

    # Act
    found = changed_dependencies(base, head)

    # Assert
    assert found == (DependencyChange("3-1", (), ("3-2",)),)


def test_should_mark_a_new_story_when_the_plan_count_does_not_change():
    # Arrange
    base = [_story("3-1"), _story("3-2")]
    head = [_story("3-2"), _story("3-3", depends_on=("3-2",))]

    # Act
    found = changed_dependencies(base, head)

    # Assert
    assert found == (DependencyChange("3-3", (), ("3-2",), is_new=True),)


def test_should_mark_a_story_the_base_plan_lacks_as_new_when_it_lists_a_depends_on():
    # Arrange
    base = [_story("3-1")]
    head = [_story("3-1"), _story("3-2", depends_on=("3-1",))]

    # Act
    found = changed_dependencies(base, head)

    # Assert
    assert found == (DependencyChange("3-2", (), ("3-1",), is_new=True),)


def test_should_report_a_dependency_change_when_the_head_plan_removes_one():
    # Arrange
    base = [_story("3-2", order=1), _story("3-1", depends_on=("3-2",), order=2)]
    head = [_story("3-2", order=1), _story("3-1", order=2)]

    # Act
    found = changed_dependencies(base, head)

    # Assert
    assert found == (DependencyChange("3-1", ("3-2",), ()),)


def test_should_not_report_a_change_when_only_the_order_moves():
    # Arrange
    base = [_story("3-2", order=1), _story("3-1", depends_on=("3-2",), order=2)]
    head = [_story("3-2", order=2), _story("3-1", depends_on=("3-2",), order=1)]

    # Act
    found = changed_dependencies(base, head)

    # Assert
    assert found == ()


def test_should_not_report_a_story_the_head_plan_leaves_out():
    # Arrange
    base = [_story("3-2", order=1), _story("3-1", depends_on=("3-2",), order=2)]
    head = [_story("3-2", order=1)]

    # Act
    found = changed_dependencies(base, head)

    # Assert
    assert found == ()


def test_should_name_each_changed_story_once_in_story_id_order():
    # Arrange
    base = [_story("3-1", order=1), _story("3-2", order=2)]
    head = [_story("3-2", depends_on=("3-1",), order=1), _story("3-1", depends_on=("3-2",), order=2)]

    # Act
    found = changed_dependencies(base, head)

    # Assert
    assert [change.story_id for change in found] == ["3-1", "3-2"]


def test_should_not_report_a_change_when_the_same_dependencies_move_order():
    # Arrange
    base = [
        _story("3-1", order=1),
        _story("3-2", order=2),
        _story("3-3", depends_on=("3-2", "3-1"), order=3),
    ]
    head = [
        _story("3-1", order=1),
        _story("3-2", order=2),
        _story("3-3", depends_on=("3-1", "3-2"), order=3),
    ]

    # Act
    found = changed_dependencies(base, head)

    # Assert
    assert found == ()


# A product that keeps its implementation records in `plan`, its quick specs three folders deep, and other BMAD
# file names.
RENAMED = ProductLayout(
    implementation_artifacts="plan",
    specs="docs/work/specs",
    files=LayoutFiles(story_spec_prefix="story-", stories_folder="tasks"),
)


def test_should_name_the_running_spec_when_the_layout_renames_the_folders_and_names():
    # Arrange
    paths = ("docs/work/specs/spec-billing/tasks/3-export.md", "plan/story-4-2-pay.md", "plan/spec-4-3-x.md")
    runs = [Run("billing.3", state=RunState.BUILDING), Run("4-2", state=RunState.BUILDING)]

    # Act
    found = running_specs(paths, runs, RENAMED)

    # Assert
    assert found == (("billing.3", paths[0]), ("4-2", paths[1]))


def test_should_accept_a_story_added_in_front_when_the_other_units_keep_their_order():
    # Arrange
    units = [_unit(), _unit("epic-4")]
    base = _entries(units, [_story("4-1", unit="epic-4", order=1), _story("4-2", unit="epic-4", order=2)])
    head = _entries(
        units,
        [
            _story("3-1", order=1),
            _story("4-1", unit="epic-4", order=2),
            _story("4-2", unit="epic-4", order=3),
        ],
    )

    # Act
    refusal = stay_refusal(base, head, "epic-3")

    # Assert
    assert refusal is None


def test_should_refuse_the_reorder_when_the_stories_of_another_unit_change_places():
    # Arrange
    units = [_unit(), _unit("epic-4")]
    base = _entries(units, [_story("4-1", unit="epic-4", order=1), _story("4-2", unit="epic-4", order=2)])
    head = _entries(units, [_story("4-2", unit="epic-4", order=1), _story("4-1", unit="epic-4", order=2)])

    # Act
    refusal = stay_refusal(base, head, "epic-3")

    # Assert
    assert refusal == "it changes the order of the Stories of other work units"
