from dataclasses import dataclass
from datetime import UTC, datetime

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.escalation_status import EscalationStatus
from celestia.shared.domain.types.awake_duration import AwakeDuration


@dataclass(frozen=True)
class Escalation:
    """One Escalation rebuilt from the `escalation.*` records about it (FR-17).

    The opening record is the question; an answered, default-used or closed record stops its clock.
    """

    id: str
    opener: str
    issue: int
    escalation_kind: str
    question: str
    context: str
    options: tuple[str, ...]
    recommendation: str
    default: str
    default_safe: bool
    deadline: datetime | None
    opened_at: datetime
    story_id: str | None = None
    pr: int | None = None
    sha: str | None = None
    help_id: str | None = None
    # The record's idempotency key; an obligation Escalation names its owner inside it (D31).
    request_id: str = ""
    answer: Record | None = None
    default_used: Record | None = None
    closed: Record | None = None
    # Absent in a record written before the shared layout of a User text.
    work: str | None = None
    steps: tuple[str, ...] = ()
    current_step: int | None = None
    option_effects: tuple[str, ...] = ()
    recommended_option: int | None = None
    details: str | None = None

    @classmethod
    def of(
        cls,
        opened: Record,
        answer: Record | None = None,
        default_used: Record | None = None,
        closed: Record | None = None,
    ) -> Escalation:
        """The Escalation whose opening record is `opened`, with the records that changed its state."""
        fields = opened.fields
        return cls(
            id=opened.id,
            opener=opened.agent,
            issue=int(fields["issue"]),
            escalation_kind=str(fields["escalation_kind"]),
            question=str(fields["question"]),
            context=str(fields["context"]),
            options=_strings(fields.get("options")),
            recommendation=str(fields["recommendation"]),
            default=str(fields["default"]),
            default_safe=bool(fields.get("default_safe", False)),
            deadline=_moment(fields.get("deadline")),
            opened_at=_moment(opened.time),
            story_id=_text(fields.get("story_id")),
            pr=_number(fields.get("pr")),
            sha=_text(fields.get("sha")),
            help_id=_text(fields.get("help_id")),
            request_id=opened.request_id,
            answer=answer,
            default_used=default_used,
            closed=closed,
            work=_text(fields.get("work")),
            steps=_strings(fields.get("steps")),
            current_step=_number(fields.get("current_step")),
            option_effects=_strings(fields.get("option_effects")),
            recommended_option=_number(fields.get("recommended_option")),
            details=_text(fields.get("details")),
        )

    @property
    def status(self) -> EscalationStatus:
        if self.closed is not None:
            return EscalationStatus.CLOSED
        if self.answer is not None:
            return EscalationStatus.ANSWERED
        if self.default_used is not None:
            return EscalationStatus.DEFAULT_USED
        return EscalationStatus.OPEN

    @property
    def is_open(self) -> bool:
        """True while the deadline clock runs: no answer, no default and no close came."""
        return self.status is EscalationStatus.OPEN

    @property
    def is_watched(self) -> bool:
        """True while the watch reads the issue or the PR: every Escalation the User can still answer."""
        return self.status is not EscalationStatus.CLOSED

    @property
    def on_pr(self) -> bool:
        """True when the question is a comment on its own PR, so no path may close `issue` on GitHub."""
        return self.pr is not None and self.issue == self.pr

    def deadline_expired(self, awake: AwakeDuration) -> bool:
        """True when the deadline passed in awake time: a sleep of the Mac moves no deadline."""
        if self.deadline is None:
            return False
        return awake.total_seconds >= (self.deadline - self.opened_at).total_seconds()


def _strings(value: object) -> tuple[str, ...]:
    """A record field's list of strings; anything else is empty."""
    if not isinstance(value, list | tuple):
        return ()
    return tuple(item for item in value if isinstance(item, str))


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _number(value: object) -> int | None:
    return value if isinstance(value, int) else None


def _moment(value: object) -> datetime | None:
    """A record's ISO-8601 time in UTC; None when the line does not read."""
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
