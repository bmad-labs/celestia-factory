import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import ProductLayout

_LAB_MEMBER_ID = re.compile(r"lab-([1-9]\d*)-(dev|validator)")
_LAB_MEMBER_TITLES = {"dev": "Dev Agent", "validator": "App Validator"}
THEY_THEM = "they/them"
# What a registry entry's Profile may hold; a value of another type is not read (06-data-modeling).
_FIELD_KINDS: Mapping[str, tuple[type, ...]] = {
    "model": (str,),
    "effort": (str,),
    "autocompact_window": (int,),
    "active_compact_at": (int, float),
    "active_compact_idle_min": (int,),
    "active_compact_idle_min_tokens": (int,),
    "late_checkpoint_at": (int, float),
    "checkpoint_wait_min": (int,),
    "max_compactions": (int,),
    "max_rss_mb": (int,),
    "max_age_hours": (int,),
}


def _is_kind(value: object, kinds: tuple[type, ...]) -> bool:
    """`bool` is an `int` in Python and never a counted number here."""
    return isinstance(value, kinds) and not isinstance(value, bool)


@dataclass(frozen=True)
class TimeoutSettings:
    """The waits the runner reports, in minutes; a `[timeouts]` key the file omits keeps its default."""

    busy_no_progress_min: int = 5
    build_pr_wait_min: int = 15
    metric_reading_stale_min: int = 5
    item_outcome_wait_min: int = 10
    review_wait_min: int = 10
    build_result_wait_min: int = 10
    # Nothing reads this after the time deadline replaced the count, but the shipped schema still names it,
    # and `TimeoutSettings(**timeouts)` refuses a `[timeouts]` key it does not hold (D31, correct-course).
    dispatch_refusal_loops: int = 3
    review_verdict_wait_min: int = 30
    grade_wait_min: int = 10
    parked_wait_min: int = 30
    rering_cap: int = 2
    escalate_after_min: int = 30
    claim_wait_min: int = 10
    plan_wait_min: int = 15
    deaf_wake_min: int = 10
    blocked_session_restart_min: int = 10
    session_restart_cap: int = 2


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
    board_owner: str | None = None
    active_term_set: str = "teyvat"
    always_review: tuple[str, ...] = ()
    open_iterm_on_start: bool = True
    factory_wiki_path: str = "docs/wiki/"
    app_start_command: str | None = None
    test_command: str | None = None
    app_env_keys: tuple[str, ...] = ()
    login_timeout_min: int = 10
    open_browser: bool = True
    warn_on_battery: bool = True
    director_merges_proposals: bool = True
    gold_approver: str = "factory"
    silver_approver: str = "user"
    bronze_approver: str = "user"
    main_branch: MainBranch = field(default_factory=MainBranch)
    layout: ProductLayout = field(default_factory=ProductLayout)
    timeouts: TimeoutSettings = field(default_factory=TimeoutSettings)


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

    def to_document(self) -> dict[str, Any]:
        """The launch Profile a registry entry keeps, which the next launch replaces (AD-1)."""
        document = asdict(self)
        if self.max_age_hours is None:
            del document["max_age_hours"]
        return document

    @classmethod
    def from_document(cls, document: Any) -> Profile | None:
        """The Profile a registry entry holds; None when the document misses a field or mistypes one.

        Unknown fields are ignored, as every record reader ignores them; a value of the wrong type is not
        read, because the restart limits compare numbers.
        """
        if not isinstance(document, Mapping):
            return None
        fields = cls.__dataclass_fields__
        values = {field: document[field] for field in fields if field in document}
        if not set(fields) - {"max_age_hours"} <= set(values):
            return None
        if not all(_is_kind(values[field], kind) for field, kind in _FIELD_KINDS.items() if field in values):
            return None
        try:
            return cls(**values)
        except TypeError:
            return None


def name_of(value: object) -> str:
    """The display name a Term Set entry holds: a bare string, or the `{name, pronouns}` object form.

    The schema accepts both forms, so every reader normalizes here. A value with no string `name`
    answers `""`; the loader refuses it as `CF608` instead of a later `TypeError` or `KeyError`.
    """
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, Mapping):
        name = value.get("name")
        if isinstance(name, str):
            return name.strip()
    return ""


def pronouns_of(value: object) -> str:
    """The pronouns a Term Set entry carries, or `they/them` when it carries none.

    A bare name has no pronoun, and neither has an object without one, so both read `they/them` (FR-37).
    The loader refuses a `pronouns` value outside the schemas' 1-to-40-character string as `CF608`.
    """
    if isinstance(value, Mapping):
        pronouns = value.get("pronouns")
        if isinstance(pronouns, str) and pronouns.strip():
            return pronouns.strip()
    return THEY_THEM


def pronouns_are_valid(value: object) -> bool:
    """True for the 1-to-40-character string the request and Term Set schemas accept, once space is gone."""
    if not isinstance(value, str):
        return False
    return 0 < len(value.strip()) <= 40


@dataclass(frozen=True)
class TermSet:
    name: str
    lab_naming_prompt: str
    names: Mapping[str, object]

    @property
    def display_names(self) -> Mapping[str, str]:
        """Fixed id to display name, whichever form the Term Set holds for an entry."""
        return {fixed_id: name_of(value) for fixed_id, value in self.names.items()}

    def display_name(self, fixed_id: str, lab_names: Mapping[str, str] | None = None) -> str:
        """Display name of a fixed id; stored data keeps the fixed id (FR-37).

        Lab member names are generated per Lab, so the caller passes them in lab_names, keyed by fixed id.
        """
        names = self.display_names
        if fixed_id in names:
            return names[fixed_id]
        match = _LAB_MEMBER_ID.fullmatch(fixed_id)
        if match is None:
            raise ValueError(f"{fixed_id!r} is not a fixed id")
        if lab_names and fixed_id in lab_names:
            return lab_names[fixed_id]
        lab_number, member = match.groups()
        lab_name = names.get("lab")
        if not lab_name:
            raise ValueError("the Term Set holds no lab name")
        return f"{lab_name} {lab_number} {_LAB_MEMBER_TITLES[member]}"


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
