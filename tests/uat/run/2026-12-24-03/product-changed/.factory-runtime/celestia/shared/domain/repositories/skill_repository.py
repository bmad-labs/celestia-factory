from pathlib import Path
from typing import Protocol

from celestia.shared.domain.rules.skill_check import ProductSkills


class SkillRepository(Protocol):
    """The Role skills a product holds, and the skills they name."""

    def read(self, product: Path) -> ProductSkills:
        """Every `factory-*` Role skill under `<product>/.claude/skills`, with its named skills."""
        ...

    def exists(self, product: Path, name: str) -> bool:
        """True when the project tree at `<product>/.claude/skills/<name>/SKILL.md` loads; no user tree."""
        ...
