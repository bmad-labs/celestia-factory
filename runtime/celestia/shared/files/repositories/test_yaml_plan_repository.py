import pytest

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.domain.entities.story import BlueprintRef, Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintGlobs, ProductLayout
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PLAN_PATH = DEFAULT_LAYOUT.plan_index

SHA = "9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e"
PRD = ".ai-aftifacts/planning-artifacts/prds/prd.md"

PLAN = f"""\
version: 1
work_units:
  - id: epic-1
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: 0199a6f0-0310-7000-8000-000000000310
  - id: spec-reset
    flow: quick
    path: .ai-aftifacts/specs/spec-reset/SPEC.md
    reason: One small requirement.
stories:
  - id: 1-1
    unit: epic-1
    title: Login form
    kind: feature
    depends_on: []
    touches: ["src/auth/**"]
    blueprint_refs:
      - doc: {PRD}
        anchor: fr-12-login
        sha256: {SHA}
  - id: 1-2
    unit: epic-1
    title: Lock the account
    kind: fix
    depends_on: ["1-1"]
    dependencies: ["httpx"]
    touches: ["src/auth/**"]
    blueprint_refs:
      - doc: {PRD}
        anchor: fr-12-login
        sha256: {SHA}
  - id: reset.1
    unit: spec-reset
    title: Reset by email
    kind: setup
    depends_on: ["1-2"]
    touches: ["docs/**"]
    blueprint_refs:
      - doc: {PRD}
        anchor: fr-14-reset
        sha256: {SHA}
"""


def _unit(unit_id, flow):
    return f"""\
  - id: {unit_id}
    flow: {flow}
    path: .ai-aftifacts/{unit_id}.md
    reason: One reason.
"""


def _story(story_id, unit, depends_on="[]", refs=True):
    references = (
        f"""\
    blueprint_refs:
      - doc: {PRD}
        anchor: fr-12-login
        sha256: {SHA}
"""
        if refs
        else ""
    )
    return f"""\
  - id: {story_id}
    unit: {unit}
    title: A Story
    kind: feature
    depends_on: {depends_on}
    touches: ["src/**"]
{references}"""


def _plan(units, stories, version=1):
    return f"version: {version}\nwork_units:\n{''.join(units)}stories:\n{''.join(stories)}"


def _target(staging):
    return YamlPlanRepository(staging, PyYamlParser(), JsonschemaValidator())


def _write(staging, text):
    path = staging / PLAN_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _write_spec(staging, relative):
    path = staging / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# A Story\n", encoding="utf-8")
    return path


def _write_status(staging, relative, status):
    path = staging / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\ntitle: A Story\nstatus: {status}\n---\n\n# A Story\n", encoding="utf-8")
    return path


def _refusal(staging):
    target = _target(staging)

    # Act
    act = lambda: target.stories()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PLAN_INVALID
    return raised.value.message


def test_should_load_both_flows_in_one_order_when_the_plan_is_valid(tmp_path):
    # Arrange
    _write(tmp_path, PLAN)
    first = _write_spec(tmp_path, ".ai-aftifacts/implementation-artifacts/spec-1-1-login-form.md")
    second = _write_spec(tmp_path, ".ai-aftifacts/implementation-artifacts/spec-1-2-lock.md")
    quick = _write_spec(tmp_path, ".ai-aftifacts/specs/spec-reset/stories/1-reset-by-email.md")
    target = _target(tmp_path)

    # Act
    units = target.work_units()
    stories = target.stories()

    # Assert
    assert units == [
        WorkUnit(
            id="epic-1",
            flow="project",
            path=".ai-aftifacts/planning-artifacts/epics.md",
            reason="Several Stories share one design.",
            approved_by="0199a6f0-0310-7000-8000-000000000310",
        ),
        WorkUnit(
            id="spec-reset",
            flow="quick",
            path=".ai-aftifacts/specs/spec-reset/SPEC.md",
            reason="One small requirement.",
            approved_by=None,
        ),
    ]
    assert [story.id for story in stories] == ["1-1", "1-2", "reset.1"]
    assert [story.order for story in stories] == [1, 2, 3]
    assert [story.spec_file for story in stories] == [first, second, quick]
    assert stories[0] == Story(
        id="1-1",
        unit="epic-1",
        title="Login form",
        kind="feature",
        depends_on=(),
        touches=("src/auth/**",),
        blueprint_refs=(BlueprintRef(doc=PRD, anchor="fr-12-login", sha256=SHA),),
        order=1,
        spec_file=first,
    )
    assert stories[1].depends_on == ("1-1",)
    assert stories[1].dependencies == ("httpx",)
    assert stories[0].dependencies == ()
    assert stories[2].kind == "setup"
    assert stories[2].blueprint_refs == (BlueprintRef(doc=PRD, anchor="fr-14-reset", sha256=SHA),)


def test_should_answer_the_story_when_its_id_is_known(tmp_path):
    # Arrange
    _write(tmp_path, PLAN)
    quick = _write_spec(tmp_path, ".ai-aftifacts/specs/spec-reset/stories/1-reset-by-email.md")
    target = _target(tmp_path)

    # Act
    story = target.story("reset.1")

    # Assert
    assert story.title == "Reset by email"
    assert story.spec_file == quick


def test_should_load_the_story_without_a_spec_when_bmad_wrote_none(tmp_path):
    # Arrange
    _write(tmp_path, PLAN)
    target = _target(tmp_path)

    # Act
    stories = target.stories()

    # Assert
    assert [story.spec_file for story in stories] == [None, None, None]
    assert [story.status for story in stories] == [None, None, None]


def test_should_read_the_status_the_spec_frontmatter_names_when_the_spec_is_found(tmp_path):
    # Arrange
    _write(tmp_path, PLAN)
    _write_status(tmp_path, ".ai-aftifacts/implementation-artifacts/spec-1-1-login-form.md", "done")
    _write_status(tmp_path, ".ai-aftifacts/implementation-artifacts/spec-1-2-lock.md", "ready-for-dev")
    target = _target(tmp_path)

    # Act
    stories = target.stories()

    # Assert
    assert [story.status for story in stories] == ["done", "ready-for-dev", None]


def test_should_answer_the_units_and_every_story_when_the_index_is_read(tmp_path):
    # Arrange
    _write(tmp_path, PLAN)
    _write_status(tmp_path, ".ai-aftifacts/implementation-artifacts/spec-1-1-login-form.md", "done")
    target = _target(tmp_path)

    # Act
    units, stories = target.index()

    # Assert
    assert [unit.id for unit in units] == ["epic-1", "spec-reset"]
    assert [story.id for story in stories] == ["1-1", "1-2", "reset.1"]
    assert [story.status for story in stories] == ["done", None, None]


@pytest.mark.parametrize(
    ("line", "status"),
    [
        ("status: done", "done"),
        ("status: 'done'", "done"),
        ('status: "done"', "done"),
        ("status: 'ready-for-dev'", "ready-for-dev"),
        ("status: 'done'  # merged yesterday", "done"),
        ("status: done # merged yesterday", "done"),
    ],
)
def test_should_read_the_status_when_bmad_quotes_the_value_and_when_it_does_not(tmp_path, line, status):
    # Arrange
    _write(tmp_path, PLAN)
    path = tmp_path / ".ai-aftifacts/implementation-artifacts/spec-1-1-login-form.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\ntitle: A Story\n{line}\n---\n\n# A Story\n", encoding="utf-8")
    target = _target(tmp_path)

    # Act
    [story, _, _] = target.stories()

    # Assert
    assert story.status == status


@pytest.mark.parametrize(
    "text",
    [
        "# A Story\n\nNo frontmatter here.\n",
        "---\ntitle: A Story\n---\n\nstatus: done\n",
        "---\nstatus: done\n\nNo closing fence.\n",
        "---\nstatus:\n---\n",
    ],
)
def test_should_answer_no_status_when_the_spec_names_none_in_its_frontmatter(tmp_path, text):
    # Arrange
    _write(tmp_path, PLAN)
    path = tmp_path / ".ai-aftifacts/implementation-artifacts/spec-1-1-login-form.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    target = _target(tmp_path)

    # Act
    [story, _, _] = target.stories()

    # Assert
    assert story.status is None


def test_should_write_nothing_when_the_plan_is_read(tmp_path):
    # Arrange
    path = _write(tmp_path, PLAN)
    tree = sorted(tmp_path.rglob("*"))
    target = _target(tmp_path)

    # Act
    target.work_units()
    target.stories()
    target.story("1-1")

    # Assert
    assert sorted(tmp_path.rglob("*")) == tree
    assert path.read_text(encoding="utf-8") == PLAN


def test_should_read_the_plan_again_when_it_changed_since_the_last_call(tmp_path):
    # Arrange
    _write(tmp_path, _plan([_unit("epic-1", "project")], [_story("1-1", "epic-1")]))
    target = _target(tmp_path)
    first = target.stories()

    # Act
    _write(tmp_path, _plan([_unit("epic-1", "project")], [_story("1-9", "epic-1")]))
    second = target.stories()

    # Assert
    assert [story.id for story in first] == ["1-1"]
    assert [story.id for story in second] == ["1-9"]


def test_should_answer_empty_lists_when_the_plan_does_not_exist(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    units = target.work_units()
    stories = target.stories()
    act = lambda: target.story("1-1")

    # Assert
    assert units == []
    assert stories == []
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN_STORY


def test_should_refuse_an_unknown_story_when_the_plan_does_not_list_it(tmp_path):
    # Arrange
    _write(tmp_path, PLAN)
    target = _target(tmp_path)

    # Act
    act = lambda: target.story("1-9")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN_STORY
    assert "1-9" in raised.value.message


def test_should_name_the_story_when_its_id_is_listed_twice(tmp_path):
    # Arrange
    _write(
        tmp_path,
        _plan(
            [_unit("epic-1", "project")],
            [_story("1-1", "epic-1"), _story("1-1", "epic-1")],
        ),
    )

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert "1-1" in message


def test_should_name_both_stories_when_a_dependency_is_not_listed(tmp_path):
    # Arrange
    _write(
        tmp_path,
        _plan([_unit("epic-1", "project")], [_story("1-2", "epic-1", '["9-9"]')]),
    )

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert "1-2" in message
    assert "9-9" in message


def test_should_name_the_cycle_when_two_stories_depend_on_each_other(tmp_path):
    # Arrange
    _write(
        tmp_path,
        _plan(
            [_unit("epic-1", "project")],
            [_story("1-1", "epic-1", '["1-2"]'), _story("1-2", "epic-1", '["1-1"]')],
        ),
    )

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert "cycle" in message
    assert "1-1 -> 1-2 -> 1-1" in message


def test_should_name_the_json_path_when_the_version_is_wrong(tmp_path):
    # Arrange
    _write(
        tmp_path,
        _plan([_unit("epic-1", "project")], [_story("1-1", "epic-1")], version=2),
    )

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert "version" in message


def test_should_name_the_json_path_when_a_story_names_no_blueprint_section(tmp_path):
    # Arrange
    _write(
        tmp_path,
        _plan([_unit("epic-1", "project")], [_story("1-1", "epic-1", refs=False)]),
    )

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert "stories/0" in message


def test_should_name_both_files_when_two_specs_match_one_story(tmp_path):
    # Arrange
    _write(tmp_path, _plan([_unit("epic-1", "project")], [_story("1-1", "epic-1")]))
    _write_spec(tmp_path, ".ai-aftifacts/implementation-artifacts/spec-1-1-login.md")
    _write_spec(tmp_path, ".ai-aftifacts/implementation-artifacts/spec-1-1-lock.md")

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert ".ai-aftifacts/implementation-artifacts/spec-1-1-login.md" in message
    assert ".ai-aftifacts/implementation-artifacts/spec-1-1-lock.md" in message


@pytest.mark.parametrize(
    ("unit", "flow", "story_id"),
    [
        ("spec-reset", "quick", "1-1"),
        ("epic-1", "project", "reset.1"),
    ],
)
def test_should_refuse_the_story_when_its_id_form_does_not_match_the_flow(tmp_path, unit, flow, story_id):
    # Arrange
    _write(tmp_path, _plan([_unit(unit, flow)], [_story(story_id, unit)]))

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert story_id in message
    assert flow in message


def test_should_refuse_the_plan_when_the_file_is_not_yaml(tmp_path):
    # Arrange
    _write(tmp_path, "stories: [1-1\n")

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert PLAN_PATH in message


def test_should_refuse_the_plan_when_a_key_repeats(tmp_path):
    # Arrange
    _write(tmp_path, f"{_plan([_unit('epic-1', 'project')], [_story('1-1', 'epic-1')])}stories: []\n")

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert "repeated key" in message


def test_should_refuse_the_plan_when_the_path_cannot_be_read(tmp_path):
    # Arrange
    (tmp_path / PLAN_PATH).mkdir(parents=True)

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert PLAN_PATH in message


def test_should_name_the_empty_file_when_the_plan_holds_only_whitespace(tmp_path):
    # Arrange
    _write(tmp_path, "  \n\n")

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert PLAN_PATH in message
    assert "empty" in message


def test_should_name_the_plan_when_it_parses_to_a_list(tmp_path):
    # Arrange
    _write(tmp_path, "- one\n- two\n")

    # Act
    message = _refusal(tmp_path)

    # Assert
    assert PLAN_PATH in message


def test_should_answer_the_units_when_another_story_has_two_spec_files(tmp_path):
    # Arrange
    _write(
        tmp_path,
        _plan([_unit("epic-1", "project")], [_story("1-1", "epic-1"), _story("1-2", "epic-1")]),
    )
    _write_spec(tmp_path, ".ai-aftifacts/implementation-artifacts/spec-1-1-login.md")
    _write_spec(tmp_path, ".ai-aftifacts/implementation-artifacts/spec-1-1-lock.md")
    target = _target(tmp_path)

    # Act
    units = target.work_units()

    # Assert
    assert [unit.id for unit in units] == ["epic-1"]


def test_should_name_the_shipped_schema_and_answer_cf610_when_the_schema_is_missing(tmp_path, monkeypatch):
    # Arrange
    _write(tmp_path, _plan([_unit("epic-1", "project")], [_story("1-1", "epic-1")]))
    schemas = tmp_path / "schemas"
    monkeypatch.setattr("celestia.shared.files.repositories.schema_files.SCHEMAS", schemas)
    target = _target(tmp_path)

    # Act
    act = lambda: target.work_units()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PLAN_INVALID
    assert str(schemas / "06-data-modeling" / "factory-plan.schema.json") in raised.value.message


def test_should_name_the_shipped_schema_and_answer_cf610_when_the_schema_is_not_json(tmp_path, monkeypatch):
    # Arrange
    _write(tmp_path, _plan([_unit("epic-1", "project")], [_story("1-1", "epic-1")]))
    schemas = tmp_path / "schemas"
    folder = schemas / "06-data-modeling"
    folder.mkdir(parents=True)
    (folder / "factory-plan.schema.json").write_text("{not json", encoding="utf-8")
    monkeypatch.setattr("celestia.shared.files.repositories.schema_files.SCHEMAS", schemas)
    target = _target(tmp_path)

    # Act
    act = lambda: target.work_units()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PLAN_INVALID
    assert str(schemas / "06-data-modeling" / "factory-plan.schema.json") in raised.value.message


@pytest.mark.parametrize("document", ["null", "[]"])
def test_should_name_the_shipped_schema_and_answer_cf610_when_the_schema_is_not_an_object(
    tmp_path, monkeypatch, document
):
    # Arrange
    _write(tmp_path, _plan([_unit("epic-1", "project")], [_story("1-1", "epic-1")]))
    schemas = tmp_path / "schemas"
    folder = schemas / "06-data-modeling"
    folder.mkdir(parents=True)
    (folder / "factory-plan.schema.json").write_text(document, encoding="utf-8")
    monkeypatch.setattr("celestia.shared.files.repositories.schema_files.SCHEMAS", schemas)
    target = _target(tmp_path)

    # Act
    act = lambda: target.work_units()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PLAN_INVALID
    assert str(schemas / "06-data-modeling" / "factory-plan.schema.json") in raised.value.message


def test_should_refuse_cf610_naming_the_story_when_a_blueprint_ref_is_outside_the_blueprint_globs(tmp_path):
    # Arrange
    _write(tmp_path, PLAN.replace(f"doc: {PRD}", "doc: .ai-aftifacts/planning-artifacts/epics.md", 1))
    target = _target(tmp_path)

    # Act
    act = target.stories

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PLAN_INVALID
    assert (
        "Story 1-1 blueprint_refs doc .ai-aftifacts/planning-artifacts/epics.md is not a Blueprint file"
        in (raised.value.message)
    )


def test_should_accept_a_ref_to_the_configured_design_folder_when_the_layout_moves_it(tmp_path):
    # Arrange
    layout = ProductLayout(blueprint=BlueprintGlobs(design=("docs/designs/**",)))
    path = _write(tmp_path, PLAN.replace(f"doc: {PRD}", "doc: docs/designs/login.md", 1))
    target = YamlPlanRepository(tmp_path, PyYamlParser(), JsonschemaValidator(), layout)

    # Act
    stories = target.stories()

    # Assert
    assert stories[0].blueprint_refs[0].doc == "docs/designs/login.md"
    assert path == tmp_path / layout.plan_index


def test_should_read_the_plan_from_the_configured_folder_when_the_layout_moves_it(tmp_path):
    # Arrange
    layout = ProductLayout(implementation_artifacts=".ai-artifacts/implementation-artifacts")
    path = tmp_path / ".ai-artifacts/implementation-artifacts/factory-plan.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(PLAN, encoding="utf-8")
    target = YamlPlanRepository(tmp_path, PyYamlParser(), JsonschemaValidator(), layout)

    # Act
    units = target.work_units()

    # Assert
    assert [unit.id for unit in units] == ["epic-1", "spec-reset"]


@pytest.mark.parametrize(
    "doc",
    [
        ".ai-aftifacts/planning-artifacts/prds/../prds/prd.md",
        "src/../.ai-aftifacts/planning-artifacts/prds/prd.md",
    ],
)
def test_should_refuse_cf610_when_a_blueprint_ref_holds_a_parent_segment(tmp_path, doc):
    # Arrange
    _write(tmp_path, PLAN.replace(f"doc: {PRD}", f"doc: {doc}", 1))
    target = _target(tmp_path)

    # Act
    act = target.stories

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PLAN_INVALID


def test_should_accept_a_ref_in_another_letter_case_when_the_guard_folds_case(tmp_path):
    # Arrange
    _write(tmp_path, PLAN.replace(f"doc: {PRD}", "doc: .ai-aftifacts/planning-artifacts/PRDs/prd.md", 1))
    target = _target(tmp_path)

    # Act
    stories = target.stories()

    # Assert
    assert stories[0].blueprint_refs[0].doc == ".ai-aftifacts/planning-artifacts/PRDs/prd.md"
