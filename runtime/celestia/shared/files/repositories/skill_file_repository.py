from pathlib import Path

from celestia.shared.domain.rules.skill_check import ProductSkills, named_skills

SKILLS_FOLDER = ".claude/skills"


class FileSkillRepository:
    """The Role skills of a product, and the skills named there at product or user level."""

    def __init__(self, user_home: Path | None = None) -> None:
        self._user_home = user_home

    def read(self, product: Path) -> ProductSkills:
        """Read every Role skill's `requires-skills` line; a product with none answers no Role."""
        folder = product / SKILLS_FOLDER
        paths = sorted(folder.glob("factory-*/SKILL.md"))
        roles = tuple(path.parent.name for path in paths)
        needs = tuple(
            need
            for path in paths
            for need in named_skills(path.parent.name, path.read_text(encoding="utf-8"))
        )
        return ProductSkills(roles, needs)

    def exists(self, product: Path, name: str) -> bool:
        """True when the product or the User holds a skill folder the Skill tool can load."""
        return any(
            _declares_skill(base / SKILLS_FOLDER / name / "SKILL.md")
            for base in (product, self._user_home or Path.home())
        )


def _declares_skill(path: Path) -> bool:
    """A skill file with `name:` in its frontmatter; an empty or half-copied file does not load."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    front = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        front.append(line)
    else:
        return False
    return any(line.strip().startswith("name:") for line in front)
