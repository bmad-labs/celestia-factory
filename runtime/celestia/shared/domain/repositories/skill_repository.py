from pathlib import Path
from typing import Protocol

from celestia.shared.domain.rules.skill_check import ProductSkills


class SkillRepository(Protocol):
    """The Role skills a product holds, and the skills they name."""

    def read(self, product: Path) -> ProductSkills:
        """Every `factory-*` Role skill under `<product>/.claude/skills`, with its named skills."""
        ...

    def exists(self, product: Path, name: str) -> bool:
        """True when `<product>/.claude/skills/<name>/SKILL.md` exists, the path the Skill tool reads."""
        ...
