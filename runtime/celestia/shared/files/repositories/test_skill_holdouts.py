"""Every Role's skill states the git-history leak and the ban on reading it (AD-10)."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
SKILLS = sorted((ROOT / "skills").glob("factory-*/SKILL.md"))
README = ROOT / "README.md"
LEAK = "the git history still shows them"
BAN = "is forbidden"


@pytest.mark.parametrize(
    "document", [*SKILLS, README], ids=lambda path: path.parent.name if path.name == "SKILL.md" else "README"
)
def test_should_name_the_history_leak_and_the_ban_when_a_role_reads_its_skill(document):
    # Arrange
    text = document.read_text()

    # Act
    missing = [phrase for phrase in (LEAK, BAN) if phrase not in text]

    # Assert
    assert missing == []


def test_should_cover_every_factory_role_skill():
    # Arrange
    names = [skill.parent.name for skill in SKILLS]

    # Act
    count = len(names)

    # Assert
    assert count == 7
