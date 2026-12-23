"""The plan example in the PO skill is text the PO copies, so the reader must accept it (Story 3.2)."""

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.po_skill_section import plan_example
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository

PLAN_PATH = DEFAULT_LAYOUT.plan_index

STORY_SPEC = ".ai-aftifacts/specs/spec-password-reset/stories/1-reset-by-email-link.md"


def test_should_read_the_plan_when_the_example_of_the_po_skill_is_the_whole_plan(tmp_path):
    # Arrange
    plan = tmp_path / PLAN_PATH
    plan.parent.mkdir(parents=True)
    plan.write_text(plan_example("### Quick flow"), encoding="utf-8")
    spec = tmp_path / STORY_SPEC
    spec.parent.mkdir(parents=True)
    spec.write_text("# Reset password by email link\n", encoding="utf-8")
    target = YamlPlanRepository(tmp_path, PyYamlParser(), JsonschemaValidator())

    # Act
    units = target.work_units()
    stories = target.stories()

    # Assert
    assert [(unit.id, unit.flow) for unit in units] == [("spec-password-reset", "quick")]
    assert [story.id for story in stories] == ["password-reset.1"]
    assert stories[0].spec_file == spec
