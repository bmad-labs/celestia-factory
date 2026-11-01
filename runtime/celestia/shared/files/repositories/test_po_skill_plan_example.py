"""The plan example in the PO skill is text the PO copies, so the reader must accept it (Story 3.2)."""

from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.files.repositories.yaml_plan_repository import PLAN_PATH, YamlPlanRepository

SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-po" / "SKILL.md"
STORY_SPEC = ".ai-aftifacts/specs/spec-password-reset/stories/1-reset-by-email-link.md"


def test_should_read_the_plan_when_the_example_of_the_po_skill_is_the_whole_plan(tmp_path):
    # Arrange
    plan = tmp_path / PLAN_PATH
    plan.parent.mkdir(parents=True)
    plan.write_text(_plan_example(), encoding="utf-8")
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


def _plan_example() -> str:
    """The one ```yaml block of the skill's `## Plan` that opens with `version: 1`."""
    blocks: list[str] = []
    block: list[str] = []
    in_plan = False
    fenced = False
    for line in SKILL.read_text(encoding="utf-8").splitlines():
        if line == "## Plan":
            in_plan = True
            continue
        if in_plan and line.startswith("## "):
            in_plan = False
        if in_plan and line == "```yaml":
            fenced, block = True, []
            continue
        if in_plan and fenced and line == "```":
            blocks.append("\n".join(block) + "\n")
            fenced = False
            continue
        if in_plan and fenced:
            block.append(line)
    examples = [text for text in blocks if text.startswith("version: 1")]
    assert len(examples) == 1, f"{SKILL} needs one plan example, found {len(examples)}"
    return examples[0]
