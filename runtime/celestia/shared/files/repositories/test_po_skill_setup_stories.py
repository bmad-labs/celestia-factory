"""The setup section of the PO skill is the procedure the PO follows when a repo is not ready (Story 3.4)."""

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.domain.rules.readiness_grade import CHECKS
from celestia.shared.files.repositories.po_skill_section import plan_example, section
from celestia.shared.files.repositories.yaml_plan_repository import PLAN_PATH, YamlPlanRepository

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
    "the feature Stories wait for the setup Stories",
    "Story 9.16",
    "Story 9.26",
]

PER_FAILED_CHECK = (
    "one `kind: setup` Story for each failed check of the Bronze and Silver tiers, "
    "at the front of the `stories` list, before any feature Story"
)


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


def test_should_state_one_setup_story_per_failed_check_when_the_po_reads_the_setup_section():
    # Arrange
    setup_section = section("### Setup Stories first")

    # Act
    stated = " ".join(setup_section.split())

    # Assert
    assert PER_FAILED_CHECK in stated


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
