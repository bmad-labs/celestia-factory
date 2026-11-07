from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class WikiLintPresenter:
    """What one lint pass found and told: the findings, and the notices it wrote."""

    problems: int
    notices: int

    def to_data(self) -> dict[str, Any]:
        return {"problems": self.problems, "notices": self.notices}
