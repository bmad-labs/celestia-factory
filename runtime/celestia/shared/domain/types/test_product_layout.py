import json

import pytest

from celestia.shared.domain.types.product_layout import (
    DEFAULT_LAYOUT,
    BlueprintGlobs,
    LayoutFiles,
    ProductLayout,
    literal_prefix,
)

RENAMED = ProductLayout(
    planning_artifacts=".ai-artifacts/planning-artifacts",
    implementation_artifacts=".ai-artifacts/implementation-artifacts",
    specs=".ai-artifacts/specs",
)


def test_should_keep_todays_layout_when_no_layout_table_is_given():
    # Arrange
    target = ProductLayout()

    # Act
    result = (target.holdouts_folder, target.protected_blueprint, target.plan_index, target.sprint_status)

    # Assert
    assert result == (
        ".ai-aftifacts/planning-artifacts/holdouts",
        (
            ".ai-aftifacts/planning-artifacts/intent/**",
            ".ai-aftifacts/planning-artifacts/prds/**",
            ".ai-aftifacts/planning-artifacts/architecture/**",
            ".ai-aftifacts/planning-artifacts/design/**",
            ".ai-aftifacts/planning-artifacts/architecture/**/designs/**",
            ".ai-aftifacts/planning-artifacts/holdouts/**",
        ),
        ".ai-aftifacts/implementation-artifacts/factory-plan.yaml",
        ".ai-aftifacts/implementation-artifacts/sprint-status.yaml",
    )


def test_should_name_every_default_part_glob_when_the_parts_are_listed():
    # Arrange
    target = DEFAULT_LAYOUT

    # Act
    parts = {part.key: (part.name, part.globs, part.required) for part in target.blueprint_parts()}

    # Assert
    planning = ".ai-aftifacts/planning-artifacts"
    assert parts == {
        "intent": ("intent", (f"{planning}/intent/**",), True),
        "prd": ("PRD", (f"{planning}/prds/**",), True),
        "architecture": ("architecture", (f"{planning}/architecture/**",), True),
        "design": (
            "technical design",
            (f"{planning}/design/**", f"{planning}/architecture/**/designs/**"),
            True,
        ),
        "spec": ("spec", (f"{planning}/**/SPEC.md",), False),
        "holdouts": ("Holdout Scenarios", (f"{planning}/holdouts/**",), False),
    }


def test_should_put_every_derived_path_under_the_renamed_root_when_the_planning_folder_moves():
    # Arrange
    target = RENAMED

    # Act
    result = (target.holdouts_folder, target.epics, target.protected_blueprint[0], target.plan_paths)

    # Assert
    assert result == (
        ".ai-artifacts/planning-artifacts/holdouts",
        ".ai-artifacts/planning-artifacts/epics.md",
        ".ai-artifacts/planning-artifacts/intent/**",
        (
            ".ai-artifacts/planning-artifacts/epics.md",
            ".ai-artifacts/specs/**",
            ".ai-artifacts/implementation-artifacts/sprint-status.yaml",
            ".ai-artifacts/implementation-artifacts/epic-*-context.md",
            ".ai-artifacts/implementation-artifacts/factory-plan.yaml",
        ),
    )


def test_should_protect_the_configured_design_globs_when_design_sits_outside_planning():
    # Arrange
    target = ProductLayout(blueprint=BlueprintGlobs(design=("docs/designs/**",)))

    # Act
    result = (target.design_globs, "docs/designs/**" in target.protected_blueprint)

    # Assert
    assert result == (
        (".ai-aftifacts/planning-artifacts/architecture/**", "docs/designs/**"),
        True,
    )


def test_should_replace_the_planning_base_in_default_globs_only_when_a_start_path_is_given():
    # Arrange
    target = ProductLayout(blueprint=BlueprintGlobs(intent=("docs/intent/**",)))

    # Act
    parts = {part.key: part.globs for part in target.blueprint_parts(".ai-artifacts/x")}

    # Assert
    assert parts["intent"] == ("docs/intent/**",)
    assert parts["prd"] == (".ai-artifacts/x/prds/**",)
    assert parts["holdouts"] == (".ai-aftifacts/planning-artifacts/holdouts/**",)
    assert target.protected_blueprint[1] == ".ai-aftifacts/planning-artifacts/prds/**"


def test_should_set_one_variable_per_folder_and_part_when_the_session_environment_is_built():
    # Arrange
    target = RENAMED

    # Act
    environment = target.environment()

    # Assert
    assert environment["CELESTIA_PLANNING_ARTIFACTS"] == ".ai-artifacts/planning-artifacts"
    assert environment["CELESTIA_IMPLEMENTATION_ARTIFACTS"] == ".ai-artifacts/implementation-artifacts"
    assert environment["CELESTIA_SPECS"] == ".ai-artifacts/specs"
    assert environment["CELESTIA_HOLDOUTS"] == ".ai-artifacts/planning-artifacts/holdouts"
    assert json.loads(environment["CELESTIA_BLUEPRINT_PRD"]) == [".ai-artifacts/planning-artifacts/prds/**"]
    assert environment["CELESTIA_FILE_EPICS"] == "epics.md"
    assert environment["CELESTIA_FILE_EPIC_CONTEXT"] == "epic-*-context.md"
    assert len([name for name in environment if name.startswith("CELESTIA_FILE_")]) == 11
    assert sorted(name for name in environment if name.startswith("CELESTIA_BLUEPRINT_")) == [
        "CELESTIA_BLUEPRINT_ARCHITECTURE",
        "CELESTIA_BLUEPRINT_DESIGN",
        "CELESTIA_BLUEPRINT_INTENT",
        "CELESTIA_BLUEPRINT_PRD",
        "CELESTIA_BLUEPRINT_SPEC",
    ]


def test_should_build_the_layout_when_a_layout_table_names_every_key():
    # Arrange
    document = {
        "planning_artifacts": ".ai-artifacts/planning-artifacts/",
        "implementation_artifacts": ".ai-artifacts/implementation-artifacts",
        "specs": ".ai-artifacts/specs",
        "holdouts": "qa/holdouts",
        "blueprint": {"design": ["docs/designs/**"]},
        "files": {"epics": "plan.md"},
    }

    # Act
    target = ProductLayout.from_document(document)

    # Assert
    assert target.planning_artifacts == ".ai-artifacts/planning-artifacts"
    assert target.holdouts_folder == "qa/holdouts"
    assert target.blueprint.design == ("docs/designs/**",)
    assert target.epics == ".ai-artifacts/planning-artifacts/plan.md"


@pytest.mark.parametrize(
    ("document", "key"),
    [
        ({"specs": "../x"}, "layout.specs"),
        ({"specs": "/abs"}, "layout.specs"),
        ({"specs": ".claude/x"}, "layout.specs"),
        ({"planning_artifacts": ".git/x"}, "layout.planning_artifacts"),
        ({"implementation_artifacts": "_bmad/out"}, "layout.implementation_artifacts"),
        ({"holdouts": ".factory-runtime/h"}, "layout.holdouts"),
        ({"holdouts": "."}, "layout.holdouts"),
        ({"planning_artifacts": ""}, "layout.planning_artifacts"),
        ({"blueprint": {"design": ["../designs/**"]}}, "layout.blueprint.design"),
        ({"blueprint": {"intent": [""]}}, "layout.blueprint.intent"),
        ({"files": {"epics": "a/b.md"}}, "layout.files.epics"),
        ({"files": {"epic_retro": "retro.md"}}, "layout.files.epic_retro"),
        ({"files": {"epic_context": "context.md"}}, "layout.files.epic_context"),
        ({"files": {"spec": ""}}, "layout.files.spec"),
        ({"foo": 1}, "layout.foo"),
        ({"blueprint": {"tests": []}}, "layout.blueprint.tests"),
        ({"files": {"readme": "README.md"}}, "layout.files.readme"),
        ({"specs": 5}, "layout.specs"),
        ({"blueprint": {"design": "docs/**"}}, "layout.blueprint.design"),
        ({"files": "x"}, "layout.files"),
        ({"specs": "."}, "layout.specs"),
        ({"planning_artifacts": "."}, "layout.planning_artifacts"),
        ({"implementation_artifacts": "./"}, "layout.implementation_artifacts"),
        ({"planning_artifacts": "docs/*"}, "layout.planning_artifacts"),
        ({"holdouts": "qa/[ab]"}, "layout.holdouts"),
        ({"files": {"epics": "epics-*.md"}}, "layout.files.epics"),
        ({"files": {"story_spec_prefix": "spec?"}}, "layout.files.story_spec_prefix"),
        ({"blueprint": {"design": ["**"]}}, "layout.blueprint.design"),
        ({"blueprint": {"spec": ["**/SPEC.md"]}}, "layout.blueprint.spec"),
        ({"specs": "docs/plan", "implementation_artifacts": "docs/plan"}, "layout.specs"),
        ({"specs": "docs/plan/specs", "implementation_artifacts": "docs/plan"}, "layout.specs"),
        ({"holdouts": "docs/plan/holdouts", "implementation_artifacts": "docs/plan"}, "layout.holdouts"),
        ({"holdouts": ".ai-aftifacts/specs/holdouts"}, "layout.holdouts"),
        (
            {"holdouts": "docs/designs/holdouts", "blueprint": {"design": ["docs/designs/**"]}},
            "layout.holdouts",
        ),
        ({"specs": "docs/specs", "blueprint": {"prd": ["docs/**"]}}, "layout.specs"),
        (
            {"implementation_artifacts": "docs/impl", "blueprint": {"intent": ["docs/**"]}},
            "layout.implementation_artifacts",
        ),
    ],
)
def test_should_refuse_naming_the_key_when_a_layout_value_is_wrong(document, key):
    # Arrange
    target = ProductLayout.from_document

    # Act
    act = lambda: target(document)

    # Assert
    with pytest.raises((ValueError, TypeError)) as raised:
        act()
    assert str(raised.value).startswith(f"{key}:")


@pytest.mark.parametrize(
    ("name", "path", "number"),
    [
        ("epic-*-retro-*.md", ".ai-aftifacts/implementation-artifacts/epic-12-retro-2026-11-08.md", "12"),
        ("retro-*-*.md", ".ai-aftifacts/implementation-artifacts/retro-3-final.md", "3"),
    ],
)
def test_should_read_the_epic_number_from_the_first_star_when_a_retro_path_is_matched(name, path, number):
    # Arrange
    target = ProductLayout(files=LayoutFiles(epic_retro=name))

    # Act
    match = target.epic_retro_pattern().fullmatch(path)

    # Assert
    assert match is not None and match.group(1) == number


@pytest.mark.parametrize(
    ("glob", "prefix"),
    [
        (".ai-aftifacts/planning-artifacts/intent/**", ".ai-aftifacts/planning-artifacts/intent"),
        (".ai-aftifacts/planning-artifacts/**/SPEC.md", ".ai-aftifacts/planning-artifacts"),
        ("docs/arch/**/designs/**", "docs/arch"),
        ("**/designs/**", "."),
        ("docs/prd.md", "docs"),
        ("docs/prd-?.md", "docs"),
    ],
)
def test_should_name_the_folder_before_the_first_wildcard_when_a_glob_is_read(glob, prefix):
    # Arrange
    target = literal_prefix

    # Act
    result = target(glob)

    # Assert
    assert result == prefix
