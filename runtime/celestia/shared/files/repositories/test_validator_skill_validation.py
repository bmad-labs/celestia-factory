"""Story 4.7: the App Validator starts the app from a clean SHA and checks it like a user (FR-8, FR-9).

`epics.md:1359-1378` and `04-egress-api/app-under-test.md` put every app step in the Validator's own
`Bash`, so the text is the deliverable and these tests read `skills/factory-validator/SKILL.md`.
"""

import re
from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

VALIDATOR_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-validator" / "SKILL.md"
SECTION = "## Validate a Story"


def _prose(validation: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(validation.split())


def _block(validation: str) -> list[str]:
    """The one ```bash block of the start step, line by line, indentation stripped."""
    lines = [line.strip() for line in validation.splitlines()]
    start = lines.index("```bash")
    end = lines.index("```", start + 1)
    return lines[start + 1 : end]


@pytest.mark.parametrize(
    "wording",
    [
        "`celestia run set`",
        "`to: validating`",
        "`lab_id`",
        "`$FACTORY_LAB_PROJECT`",
        "the result's `head`",
        "`git show <sha>:<spec_path>`",
        "`git worktree add --detach .app <sha>`",
        "cd .app",
        "`app_start_command`",
        'sh -c "$APP_START"',
        "`.app/.factory-runtime/config/factory.toml`",
        'set -a; . "$FACTORY_HOME/secrets/app.env"; set +a',
        "`lsof -ti tcp:$FACTORY_LAB_PORT_BASE-$((FACTORY_LAB_PORT_BASE+99)) | xargs -r kill`",
        "A port outside the Lab's range is never killed",
        "app-start-<sha12>.log",
        "mkdir -p .runs/<sha12>",
        "retry once",
        "`celestia help-request open`",
        "step `lab`",
        "Playwright",
        "`pexpect`",
        "`curl`",
        "each acceptance criterion",
        "each Holdout Scenario",
        "`celestia holdout result`",
        "`target: story`",
        "`target: staging`",
        "no `story_id`",
        "`SendMessage`",
        "no Scenario text",
        '`docker compose -p "$FACTORY_LAB_PROJECT" down`',
        "`git worktree remove --force .app`",
        "`rm -rf .runs/<sha12>`",
        "`git worktree prune`",
    ],
)
def test_should_name_the_step_when_the_validator_reads_the_validation_section(wording):
    # Arrange
    validation = _prose(section(SECTION, VALIDATOR_SKILL))

    # Act
    missing = wording not in validation

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "Each `Bash` call is a new shell",
        "source, start and `unset` in the same call",
        "Never echo the environment",
        "can reach a transcript, a Channel or a PR",
    ],
)
def test_should_keep_the_secrets_in_the_start_call_when_the_validator_reads_the_section(wording):
    # Arrange
    validation = _prose(section(SECTION, VALIDATOR_SKILL))

    # Act
    missing = wording not in validation

    # Assert
    assert missing is False


def test_should_name_one_run_folder_when_the_section_makes_and_removes_it():
    # Arrange
    validation = _prose(section(SECTION, VALIDATOR_SKILL))

    # Act
    paths = set(re.findall(r"\.runs/[A-Za-z0-9_<>]+", validation))

    # Assert
    assert paths == {".runs/<sha12>"}


def test_should_start_inside_the_app_and_return_to_the_root_when_the_validator_reads_the_block():
    # Arrange
    block = _block(section(SECTION, VALIDATOR_SKILL))

    # Act
    start = next(index for index, line in enumerate(block) if line.startswith('sh -c "$APP_START"'))
    order = (block.index("cd .app"), start, block.index("cd .."))
    unsets = [line for line in block if line.startswith("unset $(sed -n ")]

    # Assert
    assert order[0] < order[1] < order[2]
    assert len(unsets) == 1
    assert unsets[0].endswith('"$FACTORY_HOME/secrets/app.env")')
    assert "../app-start-<sha12>.log" in block[start]


def test_should_name_every_app_and_run_path_from_the_worktree_root_when_the_validator_reads_the_section():
    # Arrange
    validation = section(SECTION, VALIDATOR_SKILL)
    prose = _prose(validation)
    block = _block(validation)

    # Act
    app_paths = set(re.findall(r"(?<![\w.-])\.app(?:/[\w.<>*-]+)*", prose))
    run_paths = set(re.findall(r"\.runs/[A-Za-z0-9_<>]+", prose))
    makes_the_run_folder = block.index("mkdir -p .runs/<sha12>") < block.index("cd .app")

    # Assert
    assert app_paths == {".app", ".app/.factory-runtime/config/factory.toml"}
    assert run_paths == {".runs/<sha12>"}
    assert makes_the_run_folder is True
    assert block[-1] == "cd .."
    assert "`rm -rf .runs/<sha12>`" in prose


def test_should_clean_up_whatever_happened_when_the_validator_reads_the_section():
    # Arrange
    validation = _prose(section(SECTION, VALIDATOR_SKILL))
    expected = ("Whatever happened", "A run that recorded `fail` cleans up the same way")

    # Act
    missing = [wording for wording in expected if wording not in validation]

    # Assert
    assert missing == []


def test_should_place_the_validation_section_after_the_holdout_section():
    # Arrange
    headings = [
        line for line in VALIDATOR_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")
    ]
    holdouts = headings.index("## Holdout Scenarios")

    # Act
    order = (holdouts, headings.index("## Your Lab only"), headings.index(SECTION))

    # Assert
    assert order == (holdouts, holdouts + 1, holdouts + 2)
