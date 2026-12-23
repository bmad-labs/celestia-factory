"""Story 4.4: the note before code, the trailers on every build commit, and the Story Handover Note.

`epics.md:1304-1305` and NFR-6: the Dev Agent writes what it understood and what it will build in the
Story before it codes, commits with the Factory trailers, and leaves a Story Handover Note at the end of
the session. The text is the deliverable, so these tests read `skills/factory-dev/SKILL.md`.
"""

import re
import subprocess
from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

DEV_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-dev" / "SKILL.md"


@pytest.mark.parametrize(
    "wording",
    [
        "`## Implementation Notes`",
        "your understanding",
        "your build plan",
        "Before you change any code",
        "Commit that text on its own first",
    ],
)
def test_should_ask_for_the_understanding_and_the_plan_before_code_when_the_dev_reads_the_section(wording):
    # Arrange
    before = section("## Before you code", DEV_SKILL)

    # Act
    missing = wording not in before

    # Assert
    assert missing is False


def test_should_end_the_before_code_section_at_the_build_auto_run_when_the_dev_reads_it():
    # Arrange
    before = section("## Before you code", DEV_SKILL).strip()

    # Act
    ends = before.endswith(
        "Then run `bmad-build-auto`, or `bmad-build` when `celestia install-check` reports that\n"
        "fallback, for the build."
    )

    # Assert
    assert ends is True


@pytest.mark.parametrize(
    "wording",
    [
        "kind: setup",
        "`## Implementation Notes`",
        "uncommitted",
        "commit nothing under `$CELESTIA_PLANNING_ARTIFACTS/`, `$CELESTIA_IMPLEMENTATION_ARTIFACTS/` or",
        "Story Handover Note",
        "`celestia handover write --scope story --story-id <id> --request-id <new id> --text",
        '--text "$(awk \'/^## Implementation Notes/{f=1;next} f && /^## /{exit} f\' "<spec path>")"',
        "the guard refuses one (`CF210`)",
        "scratchpad",
        "capped at 20000 characters",
        "When the spec holds no `## Implementation Notes` heading",
        "write one short note from the build plan and say the spec had none",
        "carries product files only",
    ],
)
def test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read(wording):
    # Arrange
    before = section("## Before you code", DEV_SKILL)

    # Act
    missing = wording not in before

    # Assert
    assert missing is False


def test_should_name_the_in_review_flip_when_the_dev_reads_the_setup_rule():
    # Arrange
    before = section("## Before you code", DEV_SKILL)

    # Act
    missing = "`in-review` flip" not in before

    # Assert
    assert missing is False


def test_should_read_the_notes_from_the_spec_and_never_from_a_heredoc_when_the_dev_reads_the_setup_rule():
    # Arrange
    before = section("## Before you code", DEV_SKILL)

    # Act
    heredoc = "<<" in before
    inline = '--text "' in before and "$(awk" not in before

    # Assert
    assert heredoc is False
    assert inline is False


def test_should_read_the_notes_as_data_and_stop_at_the_next_heading_when_the_recorded_text_is_read(
    tmp_path,
):
    # Arrange
    spec = tmp_path / "spec-1-2.md"
    notes = "\nIt's a note with a `backtick`, $VAR and a line below.\nEOF\nlast line\n"
    tail = "\n## Verification\n\n" + "gate line\n" * 3000 + "\n## Review Findings\n\nrest\n"
    spec.write_text("---\ntitle: x\n---\n\n# Story\n\n## Implementation Notes\n" + notes + tail)
    before = section("## Before you code", DEV_SKILL)
    form = re.search(r'--text ("\$\(awk[^\n]+\)")', before).group(1).replace("<spec path>", f'"{spec}"')

    # Act
    recorded = subprocess.run(
        ["bash", "-c", f"printf %s {form}"], capture_output=True, text=True, check=False
    )

    # Assert
    assert recorded.returncode == 0, recorded.stderr
    # A command substitution always drops the trailing newline; the notes' text is otherwise exact.
    assert recorded.stdout == notes.rstrip("\n")
    assert "## Verification" not in recorded.stdout


@pytest.mark.parametrize(
    "wording",
    ["Factory-Agent:", "Factory-Role: dev", "`bmad-build-auto`", "`in-review` included"],
)
def test_should_name_both_trailers_for_every_build_commit_when_the_dev_reads_the_trailer_section(wording):
    # Arrange
    trailers = section("## Commit trailers", DEV_SKILL)

    # Act
    missing = wording not in trailers

    # Assert
    assert missing is False


def test_should_ask_for_a_story_note_when_a_session_ends():
    # Arrange
    handover = section("## Handover", DEV_SKILL)
    expected = ("Every Story session ends with a Story Handover Note", "`--scope story`")

    # Act
    missing = [line for line in expected if line not in handover]

    # Assert
    assert missing == []
