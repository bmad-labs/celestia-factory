from pathlib import Path

from celestia.shared.domain.rules.skill_check import ProductSkills, named_skills

SKILLS_FOLDER = ".claude/skills"


class FileSkillRepository:
    """The Role skills of a product, and the skills they name at project level.

    The Agents run `--setting-sources project`, so only the product tree the Agents load counts; a
    skill in the User's own `~/.claude/skills` never satisfies the check.
    """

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
        """True when the product holds a skill folder the Skill tool loads."""
        return _declares_skill(product / SKILLS_FOLDER / name / "SKILL.md", name)


def _declares_skill(path: Path, name: str) -> bool:
    """A skill file with the matching `name:` and a `description:` in its frontmatter."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    fields = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, separator, value = line.partition(":")
        if separator:
            fields[key.strip()] = value.strip().strip("\"'")
    else:
        return False
    return fields.get("name") == name and bool(fields.get("description"))
