"""The setup section of the PO skill is the procedure the PO follows when a repo is not ready (Story 3.4)."""

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.domain.rules.plan_check import plan_problem
from celestia.shared.domain.rules.readiness_grade import CHECKS
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.po_skill_section import plan_example, section
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository

PLAN_PATH = DEFAULT_LAYOUT.plan_index

STEPS = [
    "celestia records tail --record readiness --n 1",
    "failed_checks",
    "Bronze and Silver tiers",
    "before any feature Story",
    "`other` preset",
    "`app_start_command`",
    "`checks.<name>.command`",
    "kind: setup",
    "story_id",
    "`main`",
    "`main` → `staging` sync",
    "`kind: feature` or `kind: fix`",
    "Story 9.16",
    "Story 9.26",
]

PER_FAILED_CHECK = (
    "all the setup work that you know for a work unit into one `kind: setup` Story, at the front of the "
    "`stories` list, before any feature Story: each failed check of the Bronze and Silver tiers"
)

FIX_STORY = """  - id: checkout.fix
    unit: spec-checkout
    title: Restore the CI workflow
    kind: fix
    depends_on: ["checkout.setup"]
    touches: [".github/workflows/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md
        anchor: fr-3-ci
        sha256: 5e7f9b1d3f5b7d9f1b3d5f7b9d1f3b5d7f9b1d3f5b7d9f1b3d5f7b9d1f3b5d7f
"""


def _stated(heading):
    """The section's text with every run of whitespace collapsed to one space."""
    return " ".join(section(heading).split())


def test_should_name_every_setup_rule_when_the_po_reads_the_setup_section():
    # Arrange
    setup_section = section("### Setup Stories first")

    # Act
    missing = [step for step in STEPS if step not in setup_section]

    # Assert
    assert missing == []


def test_should_name_every_readiness_check_when_the_po_reads_the_setup_section():
    # Arrange
    setup_section = section("### Setup Stories first")

    # Act
    missing = [check for check in CHECKS if check not in setup_section]

    # Assert
    assert missing == []


def test_should_plan_the_setup_story_before_the_feature_story_when_the_example_is_the_plan(tmp_path):
    # Arrange
    plan = tmp_path / PLAN_PATH
    plan.parent.mkdir(parents=True)
    plan.write_text(plan_example("### Setup Stories first"), encoding="utf-8")
    target = YamlPlanRepository(tmp_path, PyYamlParser(), JsonschemaValidator())

    # Act
    stories = target.stories()

    # Assert
    assert [(story.id, story.kind) for story in stories] == [
        ("checkout.setup", "setup"),
        ("checkout.1", "feature"),
    ]
    assert stories[1].depends_on == ("checkout.setup",)


def test_should_state_one_setup_story_for_all_failed_checks_when_the_po_reads_the_setup_section():
    # Arrange
    setup_section = section("### Setup Stories first")

    # Act
    stated = " ".join(setup_section.split())

    # Assert
    assert PER_FAILED_CHECK in stated


def test_should_plan_no_second_setup_story_when_the_po_knows_the_work():
    # Arrange
    setup_section = _stated("### Setup Stories first")

    # Act
    stated = "never plan a second one for work you already know" in setup_section

    # Assert
    assert stated


def test_should_name_the_quality_contract_keys_when_the_example_setup_story_is_read(tmp_path):
    # Arrange
    plan = tmp_path / PLAN_PATH
    plan.parent.mkdir(parents=True)
    plan.write_text(plan_example("### Setup Stories first"), encoding="utf-8")
    target = YamlPlanRepository(tmp_path, PyYamlParser(), JsonschemaValidator())

    # Act
    setup_story = target.stories()[0]

    # Assert
    assert setup_story.kind == "setup"
    assert "checks.<name>.command" in setup_story.title


def test_should_state_the_setup_dependency_rule_when_the_po_reads_the_setup_section():
    # Arrange
    stated = _stated("### Setup Stories first")

    # Assert
    assert "Every `kind: feature` or `kind: fix` Story" in stated, "the rule must hold for every Story"
    assert "of a work unit" in stated, "the rule must name the work unit"
    assert "lists every `kind: setup` Story" in stated, (
        "the rule must say the Story lists its unit's setup Stories"
    )
    assert "of the same unit" in stated, "the rule must scope the dependency to one work unit"
    assert "in `depends_on`" in stated, "the rule must name the field that holds the dependency"


def test_should_state_the_sync_writes_done_when_the_po_reads_the_setup_section():
    # Arrange
    stated = _stated("### Setup Stories first")

    # Assert
    assert "`main` → `staging` sync writes a merged setup Story's status-only `done`" in stated
    assert "does not write a merged setup Story's" not in stated


def test_should_state_that_a_dependency_is_listed_after_the_story_that_needs_it():
    # Arrange
    stated = _stated("### Setup Stories first")

    # Assert
    assert "A Story that depends on another is listed after it" in stated
    assert "after the Stories it depends on (setup or feature)" in stated


def test_should_place_a_fix_story_after_the_stories_it_depends_on_when_the_po_reads_the_fix_section():
    # Arrange
    stated = _stated("### Fix Stories first")

    # Assert
    assert stated.count("after the Stories it depends on (setup or feature)") == 2
    assert stated.count("naming that unit's Setup Stories") == 2
    assert "and before its other feature Stories" in stated
    assert "`depends_on: []`" not in stated


def test_should_name_the_setup_wait_in_the_plan_pr_body_when_the_plan_holds_setup_stories():
    # Arrange
    plan_pr = _stated("### The Plan PR")
    setup_section = _stated("### Setup Stories first")

    # Assert
    assert "the feature Stories wait for the setup Stories" in plan_pr
    assert "never that the setup Stories do not block them" in plan_pr
    assert plan_pr.count("the setup Stories do not block") == 1
    assert "the feature Stories wait for the setup Stories" not in setup_section


def test_should_read_the_plan_when_the_example_gains_a_fix_story_after_its_setup_story(tmp_path):
    # Arrange
    example = plan_example("### Setup Stories first")
    before, feature = example.split("  - id: checkout.1\n", 1)
    plan = tmp_path / PLAN_PATH
    plan.parent.mkdir(parents=True)
    plan.write_text(before + FIX_STORY + "  - id: checkout.1\n" + feature, encoding="utf-8")
    target = YamlPlanRepository(tmp_path, PyYamlParser(), JsonschemaValidator())

    # Act
    problem = plan_problem(target.work_units(), target.stories())

    # Assert
    assert problem is None
