"""The shipped `bmad-custom/bmad-build-auto.toml`: AD-6's hand-off, R56's facts and AD-21's two lenses.

The file is a deliverable the model reads at run time, so these tests read it: the keys are asserted
statically, and two tests render the real file over the skill -- one with BMAD's
`resolve_customization.py`, one with `render_skill.py` -- so a BMAD upgrade that stops honouring the
override fails the suite (D5).
"""

import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from celestia.shared.domain.rules.story_spec import spec_status

PROJECT = Path(__file__).resolve().parents[5]
OVERRIDE = PROJECT / "bmad-custom" / "bmad-build-auto.toml"
SCRIPTS = PROJECT / "_bmad" / "scripts"
CONFIG = PROJECT / "_bmad" / "config.toml"
SKILL = PROJECT / ".claude" / "skills" / "bmad-build-auto"


def _workflow() -> dict:
    return tomllib.loads(OVERRIDE.read_text(encoding="utf-8"))["workflow"]


def _rendered(root: Path) -> Path:
    """The step-04 file `render_skill.py` published under the temporary project."""
    found = sorted(root.glob("_bmad/render/bmad-build-auto/*/*/step-04-review.md"))

    assert len(found) == 1, f"expected one rendered review step, found {found}"
    return found[0]


@pytest.mark.parametrize(
    "wording",
    [
        "`epic-<N>-context.md`",
        "# Epic <N> Context:",
        "the right epic number",
        "Do not compare file modification times",
        "The epic context is read, never compiled",
        "If it is missing or invalid, HALT `blocked` with `epic context missing`; never compile it",
    ],
)
def test_should_pin_the_committed_epic_context_when_the_first_fact_is_read(wording):
    # Arrange
    facts = _workflow()["persistent_facts"]

    # Act
    missing = [fact for fact in facts if wording in fact]

    # Assert
    assert len(missing) == 1


@pytest.mark.parametrize(
    "wording",
    [
        "`factory-plan.yaml`",
        "It is not intent: the Story text says what to build.",
        "Read only the entry of your own Story there",
        "Do not edit it.",
    ],
)
def test_should_let_the_dev_read_only_its_own_plan_entry_when_the_second_fact_is_read(wording):
    # Arrange
    facts = _workflow()["persistent_facts"]

    # Act
    missing = [fact for fact in facts if wording in fact]

    # Assert
    assert len(missing) == 1


@pytest.mark.parametrize(
    "wording",
    [
        "Do steps 1 to 4 only when the final status is `done`",
        "replace the value of the one `status:` line with `in-review`, keeping its quoting and any trailing comment",
        "`status: done` and `status: 'done'` both become `status: in-review`",
        "Change nothing else.",
        "Under `## Auto Run Result`",
        "`Status: done`, change it to `Status: in-review`",
        "`{spec_file}`",
        '--trailer "Factory-Agent: $FACTORY_AGENT_ID"',
        '--trailer "Factory-Role: dev"',
        "context compilation verification failed",
        "`{spec_file}` keeps `status: blocked`",
        "`Blocking condition: epic context missing`",
        "Verify the working tree is clean",
        "write `status: blocked`",
        "`FACTORY_RESULT status=<status now in {spec_file} frontmatter>",
    ],
)
def test_should_hand_off_at_in_review_when_the_completion_step_is_read(wording):
    # Arrange
    on_complete = _workflow()["on_complete"]

    # Act
    missing = wording not in on_complete

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "`git rev-parse --abbrev-ref HEAD`",
        "`setup/` branch is the exception",
        "commit nothing under `$CELESTIA_PLANNING_ARTIFACTS/`, `$CELESTIA_IMPLEMENTATION_ARTIFACTS/` or",
        "leave `## Implementation Notes` and the `in-review` flip in the worktree",
        "Story Handover Note",
        "`celestia handover write --scope story --story-id <story id> --request-id <new id> --text",
        '--text "$(awk \'/^## Implementation Notes/{f=1;next} f && /^## /{exit} f\' "{spec_file}")"',
        "the guard refuses one (`CF210`)",
        "unless it is the session scratchpad",
        "When the spec holds no `## Implementation Notes` heading",
        "write one short note from the build plan and say the spec had none",
        "Do not treat that dirty tree as `blocked`",
        "carries product files only (AD-23)",
        "the tree may be dirty for any reason and any dirty path stays dirty",
        "capped at 20000 characters",
    ],
)
def test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read(wording):
    # Arrange
    on_complete = _workflow()["on_complete"]

    # Act
    missing = wording not in on_complete

    # Assert
    assert missing is False


def test_should_read_the_notes_from_the_spec_and_never_from_a_heredoc_when_the_hand_off_is_read():
    # Arrange
    on_complete = _workflow()["on_complete"]

    # Act
    heredoc = "<<" in on_complete
    sed = "sed -n" in on_complete

    # Assert
    assert heredoc is False
    assert sed is False


def test_should_key_the_setup_exception_on_the_branch_or_an_untracked_spec_when_the_hand_off_is_read():
    # Arrange
    on_complete = _workflow()["on_complete"]

    # Act
    keys = [
        line
        for line in (
            "`git rev-parse --abbrev-ref HEAD` starts with `setup/`",
            "`git cat-file -e HEAD:{spec_file}` fails",
        )
        if line not in on_complete
    ]

    # Assert
    assert keys == []
    assert "3. Commit only `{spec_file}`, " in on_complete


def test_should_let_any_dirty_path_stay_when_the_setup_exception_holds():
    # Arrange
    on_complete = _workflow()["on_complete"]

    # Act
    restricts = "For any other dirty path" in on_complete

    # Assert
    assert restricts is False


def test_should_commit_the_spec_alone_and_never_push_when_the_hand_off_commit_is_read():
    # Arrange
    on_complete = _workflow()["on_complete"]

    # Act
    commit = [line for line in on_complete.splitlines() if line.startswith("3. ")]

    # Assert
    assert len(commit) == 1
    assert commit[0].startswith("3. Commit only `{spec_file}`, ")
    assert commit[0].endswith("Do not push.")


def test_should_name_every_result_field_when_the_result_line_is_read():
    # Arrange
    on_complete = _workflow()["on_complete"]

    # Act
    fields = [
        field for field in ("status=", " spec=", " head=<full HEAD commit id>") if field not in on_complete
    ]

    # Assert
    assert fields == []


@pytest.mark.parametrize(
    "line",
    [
        "status: done",
        "status: 'done'",
        'status: "done"',
        "status:   'done'",
        "status: 'done'  # the review pass",
    ],
)
def test_should_read_every_status_spelling_when_the_flip_keeps_the_quoting(line):
    # Arrange
    document = f"---\ntitle: x\n{line}\n---\n"

    # Act
    found = spec_status(document)

    # Assert
    assert found == "done"


def test_should_name_the_routes_own_condition_when_the_override_maps_it():
    # Arrange
    on_complete = _workflow()["on_complete"]
    facts = " ".join(_workflow()["persistent_facts"])
    route = (SKILL / "step-01-clarify-and-route.md").read_text(encoding="utf-8")

    # Act
    named = re.findall(r"blocking condition is `([^`]+)`", on_complete)

    # Assert
    assert named == ["context compilation verification failed"]
    assert f"blocking condition `{named[0]}`" in route
    assert "`Blocking condition: epic context missing`" in on_complete
    assert "HALT `blocked` with `epic context missing`" in facts


def test_should_blank_the_two_self_review_layers_when_the_shipped_layers_are_read():
    # Arrange
    layers = _workflow()["review_layers"]

    # Act
    blanked = [(layer["id"], layer["instruction"]) for layer in layers]

    # Assert
    assert blanked == [("blind-hunter", ""), ("intent-alignment", "")]


def _scratch_skill(root: Path) -> Path:
    """A temporary project holding only what the renderer reads: `_bmad/` and the skill."""
    scripts = root / "_bmad" / "scripts"
    shutil.copytree(SCRIPTS, scripts, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(CONFIG, root / "_bmad" / "config.toml")
    skill = root / ".claude" / "skills" / "bmad-build-auto"
    shutil.copytree(SKILL, skill)
    custom = root / "_bmad" / "custom"
    custom.mkdir()
    shutil.copy2(OVERRIDE, custom / "bmad-build-auto.toml")
    return skill


def test_should_blank_the_two_layers_and_keep_both_facts_when_the_renderer_merges_the_override(tmp_path):
    # Arrange
    root = tmp_path / "project"
    skill = _scratch_skill(root)
    scripts = root / "_bmad" / "scripts"

    # Act
    done = subprocess.run(
        [
            sys.executable,
            str(scripts / "resolve_customization.py"),
            "--project-root",
            str(root),
            "--skill",
            str(skill),
            "--key",
            "workflow.review_layers",
            "--key",
            "workflow.persistent_facts",
            "--key",
            "workflow.on_complete",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    merged = json.loads(done.stdout) if done.returncode == 0 else {}

    # Assert
    assert done.returncode == 0, done.stderr
    instructions = {layer["id"]: layer["instruction"] for layer in merged["workflow.review_layers"]}
    assert (instructions["blind-hunter"], instructions["intent-alignment"]) == ("", "")
    assert all(instructions[layer] for layer in ("edge-case-hunter", "verification-gap"))
    assert len(merged["workflow.persistent_facts"]) == 2
    assert "FACTORY_RESULT status=" in merged["workflow.on_complete"]
    assert " spec=" in merged["workflow.on_complete"]
    assert " head=<full HEAD commit id>" in merged["workflow.on_complete"]


def test_should_render_two_review_layers_named_when_the_skill_is_rendered(tmp_path):
    # Arrange
    root = tmp_path / "project"
    skill = _scratch_skill(root)
    scripts = root / "_bmad" / "scripts"

    # Act
    done = subprocess.run(
        [
            sys.executable,
            str(scripts / "render_skill.py"),
            "--project-root",
            str(root),
            "--skill",
            str(skill),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    headings = re.findall(r"^#### (.+)$", _rendered(root).read_text(encoding="utf-8"), re.MULTILINE)

    # Assert
    assert done.returncode == 0, done.stderr
    assert len(headings) == 2
    assert [name.split(" (`", 1)[0] for name in headings] == [
        "Edge Case Hunter",
        "Verification Gap Reviewer",
    ]
