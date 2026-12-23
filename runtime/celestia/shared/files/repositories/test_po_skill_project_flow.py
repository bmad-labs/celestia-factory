"""The project-flow section of the PO skill is the procedure the PO follows (Story 3.3)."""

import json
import re
import subprocess
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.po_skill_section import plan_example, section
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository

PLAN_PATH = DEFAULT_LAYOUT.plan_index

REPO_ROOT = Path(__file__).resolve().parents[5]
SCRIPT = ".claude/skills/bmad-sprint-planning/scripts/sprint_plan.py"
EPICS = ".ai-aftifacts/planning-artifacts/epics.md"
STATUS = "sprint-status.yaml"
QUICK_SPEC = ".ai-aftifacts/specs/spec-password-reset/stories/1-reset-by-email-link.md"

# The number words the section's warning sentence may use.
COUNT_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}

STEPS = [
    "$CELESTIA_PLANNING_ARTIFACTS/$CELESTIA_FILE_EPICS",
    "bmad-create-epics-and-stories",
    ".claude/skills/bmad-create-epics-and-stories/templates/epics-template.md",
    "## Epic <N>: <title>",
    "### Story <N>.<M>: <title>",
    ".claude/skills/bmad-sprint-planning/scripts/sprint_plan.py generate",
    "--epic-file",
    "--status-file",
    "--stories-dir",
    "--project",
    "--date",
    "$CELESTIA_IMPLEMENTATION_ARTIFACTS/$CELESTIA_FILE_SPRINT_STATUS",
    ".claude/skills/bmad-build/compile-epic-context.md",
    "$CELESTIA_IMPLEMENTATION_ARTIFACTS/$CELESTIA_FILE_EPIC_CONTEXT`, with the Epic number for its first `*`",
    "flow: project",
    "reason:",
    "$CELESTIA_FILE_STORY_SPEC_PREFIX<epic>-<story>-<slug>.md",
    "A Lab never compiles epic context",
    "in the order its `### Story <N>.<M>` heading has in `$CELESTIA_FILE_EPICS`",
]

# The headings of the installed template, plus one Epic and two Stories the PO writes.
TEMPLATE_EPICS = """\
---
status: draft
stepsCompleted: []
inputDocuments: []
---

# Acme - Epic Breakdown

## Overview

This document provides the complete epic and story breakdown for Acme.

## Requirements Inventory

### Functional Requirements

- FR-1: Notify the User when a build fails.

### NonFunctional Requirements

- NFR-1: Notify within one minute.

### Additional Requirements

None.

### UX Design Requirements

None.

### FR Coverage Map

| FR | Epic |
| --- | --- |
| FR-1 | Epic 4 |

## Epic List

- Epic 4: Notifications

## Epic 4: Notifications

### Story 4.1: Send an email when a build fails

### Story 4.2: Send a daily digest
"""


def test_should_name_every_project_flow_step_when_the_po_reads_the_project_section():
    # Arrange
    project_section = section("### Project flow")

    # Act
    missing = [step for step in STEPS if step not in project_section]

    # Assert
    assert missing == []


def test_should_read_both_flows_when_the_project_example_is_the_whole_plan(tmp_path):
    # Arrange
    plan = tmp_path / PLAN_PATH
    plan.parent.mkdir(parents=True)
    plan.write_text(plan_example("### Project flow"), encoding="utf-8")
    spec = tmp_path / QUICK_SPEC
    spec.parent.mkdir(parents=True)
    spec.write_text("# Reset password by email link\n", encoding="utf-8")
    target = YamlPlanRepository(tmp_path, PyYamlParser(), JsonschemaValidator())

    # Act
    units = target.work_units()
    stories = target.stories()

    # Assert
    assert [(unit.id, unit.flow) for unit in units] == [
        ("epic-4", "project"),
        ("spec-password-reset", "quick"),
    ]
    assert [story.id for story in stories] == ["4-1", "4-2", "password-reset.1"]
    assert [story.spec_file for story in stories] == [None, None, spec]


def test_should_keep_the_epic_order_when_the_plan_lists_the_project_stories(tmp_path):
    # Arrange
    headings = re.findall(r"^### Story (\d+)\.(\d+):", section("### Project flow"), re.MULTILINE)
    bmad_order = [f"{epic}-{story}" for epic, story in headings]
    plan = tmp_path / PLAN_PATH
    plan.parent.mkdir(parents=True)
    plan.write_text(plan_example("### Project flow"), encoding="utf-8")
    target = YamlPlanRepository(tmp_path, PyYamlParser(), JsonschemaValidator())

    # Act
    planned = [story.id for story in target.stories() if story.unit == "epic-4"]

    # Assert
    assert bmad_order == ["4-1", "4-2"]
    assert planned == bmad_order


def test_should_warn_only_about_the_title_and_epic_list_when_the_section_command_runs_on_the_template(
    tmp_path,
):
    # Arrange
    epics = _write_epics(tmp_path, TEMPLATE_EPICS)

    # Act
    report = _run(tmp_path, epics)

    # Assert
    lines = TEMPLATE_EPICS.splitlines()
    assert _warnings(report) == [
        (lines.index("# Acme - Epic Breakdown") + 1, "# Acme - Epic Breakdown"),
        (lines.index("## Epic List") + 1, "## Epic List"),
    ]
    assert report["dropped_orphans"] == []


def test_should_warn_when_the_po_writes_a_story_heading_the_script_cannot_parse(tmp_path):
    # Arrange
    heading = "## User Story 4.3: Send a weekly digest"
    epics = _write_epics(tmp_path, f"{TEMPLATE_EPICS}\n{heading}\n")

    # Act
    report = _run(tmp_path, epics)

    # Assert
    lines = epics.read_text(encoding="utf-8").splitlines()
    assert _warnings(report)[-1] == (lines.index(heading) + 1, heading)


def test_should_report_the_stated_warning_count_when_the_section_command_runs_on_the_template(
    tmp_path,
):
    # Arrange
    epics = _write_epics(tmp_path, TEMPLATE_EPICS)
    stated = _stated_warning_count()

    # Act
    report = _run(tmp_path, epics)

    # Assert
    assert len(report["warnings"]) == stated


def test_should_write_a_stamp_validate_accepts_when_the_section_command_runs_in_a_shell(tmp_path):
    # Arrange
    epics = _write_epics(tmp_path, TEMPLATE_EPICS)

    # Act
    _run(tmp_path, epics)
    validate = subprocess.run(
        ["uv", "run", SCRIPT, "validate", "--status-file", str(tmp_path / STATUS)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    # Assert
    assert validate.returncode == 0, validate.stderr
    result = json.loads(validate.stdout)
    assert (result["valid"], result["problems"]) == (True, [])


def _write_epics(tmp_path: Path, text: str) -> Path:
    epics = tmp_path / EPICS
    epics.parent.mkdir(parents=True)
    epics.write_text(text, encoding="utf-8")
    return epics


def _run(tmp_path: Path, epics: Path) -> dict:
    """Run the section's own command, with its argument values pointed at `tmp_path`."""
    completed = subprocess.run(
        ["bash", "-c", _command(tmp_path, epics)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    return json.loads(completed.stdout)


def _command(tmp_path: Path, epics: Path) -> str:
    """The section's bash block, with only its argument values replaced, `--date` kept as written."""
    block = re.search(r"```bash\n(.*?)```", section("### Project flow"), re.DOTALL)
    assert block is not None, "### Project flow needs one bash block: the sprint_plan.py command"
    text = block.group(1)
    # The status path starts with the stories dir, so it is replaced first.
    for value, replacement in {
        '"$CELESTIA_IMPLEMENTATION_ARTIFACTS/$CELESTIA_FILE_SPRINT_STATUS"': str(tmp_path / STATUS),
        '"$CELESTIA_IMPLEMENTATION_ARTIFACTS"': str(tmp_path),
        '"$CELESTIA_PLANNING_ARTIFACTS/$CELESTIA_FILE_EPICS"': str(epics),
        '"<project name from _bmad/config.toml>"': "Acme",
    }.items():
        assert value in text, f"the section's command lost {value}"
        text = text.replace(value, replacement)
    return text


def _warnings(report: dict) -> list[tuple[int, str]]:
    pattern = re.compile(r"^unparsed Epic/Story-like heading at .+?:(\d+): (.+)$")
    matches = [pattern.match(warning) for warning in report["warnings"]]
    assert None not in matches, report["warnings"]
    return [(int(match[1]), match[2]) for match in matches]


def _stated_warning_count() -> int:
    """The number the section's own sentence promises, read from the skill text."""
    text = " ".join(section("### Project flow").split())
    match = re.search(r"\b(\w+) `warnings` are expected\b", text)
    assert match is not None, "### Project flow needs the sentence '<count> `warnings` are expected'"
    word = match[1].lower()
    assert word in COUNT_WORDS, f"unknown count word in the warning sentence: {word}"
    return COUNT_WORDS[word]
