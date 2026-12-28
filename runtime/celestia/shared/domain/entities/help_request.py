from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from celestia.shared.domain.constants.timings import HELP_STEP_TIME_LIMIT
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.help_status import HelpStatus
from celestia.shared.domain.enums.help_step import HelpStep
from celestia.shared.domain.types.awake_duration import AwakeDuration

ANSWER = "answer"
WAIT = "wait"
CANNOT_HELP = "cannot-help"


@dataclass(frozen=True)
class HelpRequest:
    """One Help Request at one ladder step, rebuilt from the `help.*` records about it (FR-34, D8).

    The records are the state: an `open` step is closed by an `answer` reply or by a `help.moved-up` line.
    A `wait` reply does not close it; it sets the step clock to the minutes the helper asked for. A
    `cannot-help` reply ends the clock, so the request moves up.
    """

    id: str
    step: HelpStep
    helpers: tuple[str, ...]
    requester: str
    opened_at: datetime
    parent_id: str | None = None
    story_id: str | None = None
    blocked: str = ""
    tried: str = ""
    looked: tuple[str, ...] = ()
    options: tuple[str, ...] = ()
    recommendation: str = ""
    replies: tuple[Record, ...] = ()
    moved_up: Record | None = None

    @classmethod
    def of(
        cls, opened: Record, replies: Sequence[Record] = (), moved_up: Record | None = None
    ) -> HelpRequest:
        """The request whose opening record is `opened`, with its replies and its move-up line."""
        fields = opened.fields
        return cls(
            id=opened.id,
            step=HelpStep(str(fields["step"])),
            helpers=_strings(fields.get("helpers")),
            requester=opened.agent,
            opened_at=_moment(opened.time),
            parent_id=_text(fields.get("parent_id")),
            story_id=_text(fields.get("story_id")),
            blocked=str(fields.get("blocked", "")),
            tried=str(fields.get("tried", "")),
            looked=_strings(fields.get("looked")),
            options=_strings(fields.get("options")),
            recommendation=str(fields.get("recommendation", "")),
            replies=tuple(replies),
            moved_up=moved_up,
        )

    @property
    def status(self) -> HelpStatus:
        if self.moved_up is not None:
            return HelpStatus.MOVED_UP
        if any(reply.fields.get("reply") == ANSWER for reply in self.replies):
            return HelpStatus.ANSWERED
        return HelpStatus.OPEN

    @property
    def is_open(self) -> bool:
        return self.status is HelpStatus.OPEN

    def answered_by(self, agent_id: str) -> bool:
        """True when this helper already wrote its step's answer, so a second call is no new handoff."""
        return any(reply.agent == agent_id and reply.fields.get("reply") == ANSWER for reply in self.replies)

    @property
    def wait_reply(self) -> Record | None:
        """The latest `wait` reply of this step, which sets its clock; None when no wait came."""
        waits = [reply for reply in self.replies if reply.fields.get("reply") == WAIT]
        return waits[-1] if waits else None

    @property
    def cannot_help(self) -> bool:
        """True when a helper of this step said that it cannot help."""
        return any(reply.fields.get("reply") == CANNOT_HELP for reply in self.replies)

    @property
    def deadline_base(self) -> datetime:
        """When this step's clock last started: the newest `wait` reply, else the request's own time."""
        wait = self.wait_reply
        return _moment(wait.time) if wait is not None else self.opened_at

    @property
    def deadline_length(self) -> timedelta:
        """5 minutes, or the minutes of the newest `wait` reply."""
        wait = self.wait_reply
        minutes = wait.fields.get("wait_minutes") if wait is not None else None
        return timedelta(minutes=int(minutes)) if isinstance(minutes, int) else HELP_STEP_TIME_LIMIT

    def step_expired(self, awake: AwakeDuration) -> bool:
        """True when the step ran out in awake time: a sleep of the Mac moves no request up."""
        return awake.total_seconds >= self.deadline_length.total_seconds()

    @property
    def root_id(self) -> str:
        """The first request of the ladder, which every later step names as its `parent_id`."""
        return self.parent_id or self.id

    def ask_fields(self) -> dict[str, Any]:
        """The five required fields, as the next step's `help.opened` carries them again."""
        fields: dict[str, Any] = {
            "blocked": self.blocked,
            "tried": self.tried,
            "looked": list(self.looked),
            "options": list(self.options),
            "recommendation": self.recommendation,
        }
        if self.story_id is not None:
            fields["story_id"] = self.story_id
        return fields


def _strings(value: object) -> tuple[str, ...]:
    """A record field's list of strings; anything else is empty."""
    if not isinstance(value, list | tuple):
        return ()
    return tuple(item for item in value if isinstance(item, str))


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _moment(value: str) -> datetime:
    """A record's ISO-8601 time in UTC; a line that does not read counts as the far past."""
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return datetime.min.replace(tzinfo=UTC)
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
