import re
from collections.abc import Mapping
from dataclasses import dataclass

from celestia.shared.domain.enums.role import Role

_LAB_MEMBER_ID = re.compile(r"lab-([1-9]\d*)-(dev|validator)")
_LAB_MEMBER_TITLES = {"dev": "Dev Agent", "validator": "App Validator"}


@dataclass(frozen=True)
class FactorySettings:
    """`factory.toml`. A stack setting that is `""` in the file is None here: not set (D28)."""

    budget_usd_per_day: float
    user_priorities_path: str
    user_github_login: str
    github_app_id: int
    github_installation_id: int
    board_project_number: int
    claude_code_version: str
    max_labs: int = 5
    active_term_set: str = "teyvat"
    always_review: tuple[str, ...] = ()
    open_iterm_on_start: bool = True
    factory_wiki_path: str = "docs/wiki/"
    app_start_command: str | None = None
    app_env_keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class Profile:
    """`profiles/<role>.toml`. max_age_hours None means restart only at the Epic boundary."""

    model: str
    effort: str
    autocompact_window: int
    active_compact_at: float
    active_compact_idle_min: int
    active_compact_idle_min_tokens: int
    late_checkpoint_at: float
    checkpoint_wait_min: int
    max_compactions: int
    max_rss_mb: int
    max_age_hours: int | None = None


@dataclass(frozen=True)
class TermSet:
    name: str
    lab_naming_prompt: str
    names: Mapping[str, str]

    def display_name(self, fixed_id: str, lab_names: Mapping[str, str] | None = None) -> str:
        """Display name of a fixed id; stored data keeps the fixed id (FR-37).

        Lab member names are generated per Lab, so the caller passes them in lab_names, keyed by fixed id.
        """
        if fixed_id in self.names:
            return self.names[fixed_id]
        match = _LAB_MEMBER_ID.fullmatch(fixed_id)
        if match is None:
            raise ValueError(f"{fixed_id!r} is not a fixed id")
        if lab_names and fixed_id in lab_names:
            return lab_names[fixed_id]
        lab_number, member = match.groups()
        return f"{self.names['lab']} {lab_number} {_LAB_MEMBER_TITLES[member]}"


@dataclass(frozen=True)
class QualityCheck:
    """One `quality.toml` check. command None means not set (D28)."""

    name: str
    command: str | None
    rule: str
    threshold: float | None = None


@dataclass(frozen=True)
class Config:
    """Every Factory setting, validated and read-only."""

    factory: FactorySettings
    profiles: Mapping[Role, Profile]
    term_set: TermSet
    quality_checks: tuple[QualityCheck, ...]
