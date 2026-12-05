from pathlib import Path

from celestia.shared.domain.rules.skill_check import ProductSkills, named_skills

SKILLS_FOLDER = ".claude/skills"


class FileSkillRepository:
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
        return (product / SKILLS_FOLDER / name / "SKILL.md").is_file()
