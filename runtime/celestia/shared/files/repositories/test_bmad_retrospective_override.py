"""The shipped `bmad-custom/bmad-retrospective.toml`: the Story-id fact a Factory retrospective reads.

The file is a deliverable the model reads at run time, so these tests read it: one asserts the fact's
wording, one renders the real file over the skill with BMAD's `resolve_customization.py`, so a BMAD upgrade
that stops honouring the override fails the suite, and one asserts the installer copies the file into a
product.
"""

import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[5]
OVERRIDE = PROJECT / "bmad-custom" / "bmad-retrospective.toml"
INSTALLER = PROJECT / "installer" / "install.mjs"
SCRIPTS = PROJECT / "_bmad" / "scripts"
CONFIG = PROJECT / "_bmad" / "config.toml"
SKILL = PROJECT / ".claude" / "skills" / "bmad-retrospective"


def _fact() -> str:
    facts = tomllib.loads(OVERRIDE.read_text(encoding="utf-8"))["workflow"]["persistent_facts"]

    assert len(facts) == 1, f"expected one persistent fact, found {facts}"
    return facts[0]


def _scratch_skill(root: Path) -> Path:
    """A temporary project holding only what the renderer reads: `_bmad/` and the skill."""
    scripts = root / "_bmad" / "scripts"
    shutil.copytree(SCRIPTS, scripts, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(CONFIG, root / "_bmad" / "config.toml")
    skill = root / ".claude" / "skills" / "bmad-retrospective"
    shutil.copytree(SKILL, skill)
    custom = root / "_bmad" / "custom"
    custom.mkdir()
    shutil.copy2(OVERRIDE, custom / "bmad-retrospective.toml")
    return skill


def test_should_tell_the_retro_to_match_commits_by_story_id_when_the_override_is_read():
    # Arrange
    fact = _fact()

    # Act
    names = [
        wording
        for wording in (
            "Match each commit to the Story that produced it by the Factory Story id",
            "never by the commit's prose title",
            "`6-3: retrospectives run at the end of each work unit (#412)`",
            "`3.2: add the reset form (#87)`",
        )
        if wording not in fact
    ]

    # Assert
    assert names == []


def test_should_merge_the_fact_into_the_workflow_block_when_the_skill_resolves_its_customization(
    tmp_path,
):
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
            "workflow",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    merged = json.loads(done.stdout) if done.returncode == 0 else {}

    # Assert
    assert done.returncode == 0, done.stderr
    assert merged["workflow"]["persistent_facts"] == [_fact()]


def test_should_install_the_retrospective_override_when_a_product_is_installed():
    # Arrange
    installer = INSTALLER.read_text(encoding="utf-8")

    # Act
    ships = (
        '["bmad-custom", "_bmad/custom"]' in installer,
        OVERRIDE.is_file(),
        OVERRIDE.name.startswith(("test_", "conftest")),
    )

    # Assert
    assert ships == (True, True, False)
