"""One Escalation to the User: who may open it, what the question says, and the records around it (FR-17, FR-20).

`help` writes it and `clocks` uses its safe default, so the decision and the record shapes live here,
once. The rules stay pure: a caller asks on GitHub, appends the records and rings the opener.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from celestia.shared.domain.constants.timings import ESCALATION_DEFAULT_DEADLINE
from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_files import LAB_AGENT
from celestia.shared.domain.rules.user_message import (
    closed_fence,
    local_time,
    picture,
    reply_table,
    technical_details,
)
from celestia.shared.domain.types.github_repo import GitHubRepo

ESCALATION_LOG = "escalations.jsonl"
OPENED = "escalation.opened"
ANSWERED = "escalation.answered"
DEFAULT_USED = "escalation.default-used"
CLOSED = "escalation.closed"
ESCALATION_LABEL = "factory:escalation"
RUNNER = "runner"
DELIVERY_MANAGER = "delivery-manager"
# The runner's login Escalation offers this choice: the User keeps the Factory paused until they resume.
KEEP_PAUSED_OPTION = "Leave the Factory paused"
# An obligation Escalation names its owner in its request id, so the answer can reach that owner (D31).
OWNER_ESCALATION_KEY = "runner:obligation:owner:"
# The outcome the watch writes when the User closed the issue by hand: the question ended unanswered.
ISSUE_CLOSED = "issue closed on GitHub"
# Where the User answers, in the words the question uses.
ON_ISSUE = "issue"
ON_PR = "pull request"
# The title of the context: what is wrong, or for an approval what the User approves.
PROBLEM = "The problem"
CHANGE = "What this change does"
# A GitHub issue title is read in the list, so the question is cut to one line the User sees whole.
QUESTION_TITLE_LIMIT = 120
ELLIPSIS = "…"
# FR-16: only these Roles ask the User directly.
ESCALATION_ROLES = frozenset({Role.DELIVERY_MANAGER, Role.REVIEW_LEAD, Role.OPERATIONS_DIRECTOR})


@dataclass(frozen=True)
class EscalationAsk:
    """The one question an Escalation asks, with the deadline the issue and the record show.

    `context` is the problem and `recommendation` the reason for the recommended reply. The fields after
    `deadline` are absent only for a record written before the shared layout.
    """

    question: str
    context: str
    options: tuple[str, ...]
    recommendation: str
    default: str
    default_safe: bool
    deadline: datetime
    work: str | None = None
    steps: tuple[str, ...] = ()
    current_step: int | None = None
    option_effects: tuple[str, ...] = ()
    recommended_option: int | None = None
    details: str | None = None

    def title(self) -> str:
        """The issue title: the question on one line, cut to `QUESTION_TITLE_LIMIT` characters."""
        line = " ".join(self.question.split())
        if len(line) <= QUESTION_TITLE_LIMIT:
            return line
        return line[: QUESTION_TITLE_LIMIT - len(ELLIPSIS)].rstrip() + ELLIPSIS

    def body(
        self, facts: Mapping[str, object] | None = None, place: str = ON_ISSUE, about: str = PROBLEM
    ) -> str:
        """The question and the replies first, then the reasons and the background.

        `facts` are the ids that go in `Technical details`.

        `place` names what the question stands on, so the User knows where to answer. `about` is the title of
        the context.
        """
        parts = ["**The question**", closed_fence(self.question), "**Your reply**", *self._replies(place)]
        parts += [self._recommendation_title(), closed_fence(self.recommendation)]
        parts += ["**If you do not answer**", self._default_text()]
        if self.steps and self.current_step:
            parts += ["**Where the work is now**", picture(self.steps, self.current_step)]
        if self.work:
            parts += ["**What the Factory was doing**", closed_fence(self.work.strip())]
        parts += [f"**{about}**", closed_fence(self.context.strip())]
        parts.append(
            technical_details({**(facts or {}), "Deadline": deadline_text(self.deadline)}, self.details)
        )
        return "\n\n".join(parts)

    def _replies(self, place: str) -> list[str]:
        if not self.option_effects:
            return ["\n".join(f"{number}. {option}" for number, option in enumerate(self.options, start=1))]
        return [
            (
                f"Answer with a comment on this {place}. The number is enough, unless the table asks you for "
                "more words."
            ),
            reply_table(self.options, self.option_effects, self.recommended_option),
        ]

    def _recommendation_title(self) -> str:
        if self.recommended_option is None:
            return "**Recommendation**"
        return f"**Why we recommend reply {self.recommended_option}**"

    def _default_text(self) -> str:
        """The default with its deadline in local time, and whether the Factory may act on it alone."""
        if self.default_safe:
            after = "This is safe, so the Factory does it without you."
        else:
            after = "The Factory does not decide this without you, so the work waits for your answer."
        until = f"You have until {local_time(self.deadline)} (the time on your Mac)."
        # With the words in front of it, because a fence mark counts only at the start of a line.
        default = closed_fence(f"{until} After that: {self.default}")
        return f"{default}\n\n{after}"


def may_escalate(role: Role) -> bool:
    """True for the Delivery Manager, the Review Lead and the Operations Director (FR-16)."""
    return role in ESCALATION_ROLES


def answered_by(opener: str) -> str:
    """The Agent that hears the User's answer: the opener, or the DM when the runner asked the question.

    The runner opens the Escalations whose question is its own fact (a Silver grade, AD-16), and no Agent
    holds the id `runner`: an item for that id lands in a log nobody reads. The DM acts on the answer.
    """
    return DELIVERY_MANAGER if opener == RUNNER else opener


def reply_target(opener: str, request_id: str) -> str:
    """The Agent the User's answer reaches: the owner an obligation Escalation names, else `answered_by`.

    The sweep keys an owner's question `runner:obligation:owner:<owner>:<episode>:escalation`, so the
    owner is the first segment after the prefix and holds no colon. A question whose id is not that shape
    keeps the old route, because the owner cannot be read from it. A Lab Agent asks the User nothing and
    its session ends with the Story, so the Operations Director, who closes that question, hears it.
    """
    if request_id.startswith(OWNER_ESCALATION_KEY):
        owner = request_id.removeprefix(OWNER_ESCALATION_KEY).split(":", 1)[0]
        if LAB_AGENT.fullmatch(owner):
            return Role.OPERATIONS_DIRECTOR.value
        if owner:
            return owner
    return answered_by(opener)


def deadline_after(now: datetime, hours: int | None) -> datetime:
    """The deadline `hours` after `now`; the design's 24 h when the call states none (FR-17)."""
    length = ESCALATION_DEFAULT_DEADLINE if hours is None else timedelta(hours=hours)
    return now + length


def escalations_from(records: Sequence[Record]) -> tuple[Escalation, ...]:
    """Every Escalation the log holds, oldest first; other kinds and unreadable lines are ignored.

    A line that does not carry the fields an Escalation needs is skipped, not raised: one damaged record
    must not stop the caller that reads the whole log.
    """
    answers: dict[str, Record] = {}
    defaults: dict[str, Record] = {}
    closed: dict[str, Record] = {}
    for record in records:
        escalation_id = record.fields.get("escalation_id")
        if not isinstance(escalation_id, str):
            continue
        if record.kind == ANSWERED:
            answers[escalation_id] = record
        elif record.kind == DEFAULT_USED:
            defaults[escalation_id] = record
        elif record.kind == CLOSED:
            closed[escalation_id] = record
    found: list[Escalation] = []
    for record in records:
        if record.kind != OPENED:
            continue
        try:
            found.append(
                Escalation.of(record, answers.get(record.id), defaults.get(record.id), closed.get(record.id))
            )
        except KeyError, TypeError, ValueError:
            continue
    return tuple(found)


# Why the runner closed a question the User never answered: `gold_approver` or `silver_approver` changed.
NO_APPROVAL_NEEDED = "the settings need no approval of the User any more"


def silver_escalations(records: Sequence[Record], pr: int) -> tuple[Escalation, ...]:
    """Every approval question the runner opened for this PR, closed or not, oldest first.

    A Gold PR that waits for the User asks with the same `silver-review` kind.

    The runner closes what it opened: an Agent's Silver Escalation stays with its opener (`answered_by`).
    """
    return tuple(
        escalation
        for escalation in escalations_from(records)
        if escalation.escalation_kind == EscalationKind.SILVER_REVIEW
        and escalation.pr == pr
        and escalation.opener == RUNNER
    )


def deadline_text(moment: datetime) -> str:
    """A deadline as every record holds it: ISO-8601 UTC."""
    return moment.isoformat(timespec="seconds").replace("+00:00", "Z")


def issue_url(repo: GitHubRepo, number: int) -> str:
    """The issue's page, for the answer of a call that read the number from a record."""
    return f"https://github.com/{repo.owner}/{repo.name}/issues/{number}"


def pull_url(repo: GitHubRepo, number: int) -> str:
    """The pull request's page, for an Escalation that is a comment on it."""
    return f"https://github.com/{repo.owner}/{repo.name}/pull/{number}"


def place_url(repo: GitHubRepo, escalation: Escalation) -> str:
    """The page the User answers on: the PR the question is about, else its issue."""
    return (pull_url if escalation.on_pr else issue_url)(repo, escalation.issue)


def ask_fields(ask: EscalationAsk, escalation_kind: str, links: Mapping[str, Any]) -> dict[str, Any]:
    """The `escalation.opened` fields the ask and its links carry, the issue aside."""
    fields: dict[str, Any] = {
        "escalation_kind": escalation_kind,
        "question": ask.question,
        "context": ask.context,
        "options": list(ask.options),
        "recommendation": ask.recommendation,
        "default": ask.default,
        "default_safe": ask.default_safe,
        "deadline": deadline_text(ask.deadline),
    }
    layout = {
        "work": ask.work,
        "steps": list(ask.steps) or None,
        "current_step": ask.current_step,
        "option_effects": list(ask.option_effects) or None,
        "recommended_option": ask.recommended_option,
        "details": ask.details,
    }
    fields.update({name: value for name, value in {**layout, **links}.items() if value is not None})
    return fields


def opened_record(
    ask: EscalationAsk,
    agent_id: str,
    request_id: str,
    issue: int,
    now: datetime,
    escalation_kind: str,
    links: Mapping[str, Any],
) -> Record:
    """`escalation.opened`, written after the issue or the PR comment exists (FR-17)."""
    fields = {"issue": issue, **ask_fields(ask, escalation_kind, links)}
    return Record.create(agent_id, OPENED, request_id, fields, now)


def default_used_record(escalation: Escalation, awake_hours: float, request_id: str, now: datetime) -> Record:
    """`escalation.default-used`: the deadline passed and the default was safe, so the runner used it."""
    fields = {
        "escalation_id": escalation.id,
        "default": escalation.default,
        "awake_hours": round(awake_hours, 3),
    }
    return Record.create(RUNNER, DEFAULT_USED, request_id, fields, now)


def answered_record(escalation: Escalation, decision_id: str, agent_id: str, now: datetime) -> Record:
    """`escalation.answered`: the User answered, and the Decision Record holds the words (FR-18).

    The request id names the decision, not the issue: the User may answer again and correct the first
    record, and that second answer must be a new record rather than a reused request id.
    """
    fields = {"escalation_id": escalation.id, "decision_id": decision_id}
    return Record.create(agent_id, ANSWERED, f"{agent_id}:escalation-answer:{decision_id}", fields, now)


def closed_record(
    escalation: Escalation, opener: str, outcome: str, request_id: str, now: datetime
) -> Record:
    """`escalation.closed`: the question ended, and `outcome` says how."""
    fields = {"escalation_id": escalation.id, "outcome": outcome}
    return Record.create(opener, CLOSED, request_id, fields, now)


def same_ask(
    record: Record,
    ask: EscalationAsk,
    agent_id: str,
    escalation_kind: str,
    links: Mapping[str, Any],
) -> bool:
    """True when a record with this request id already holds this same ask (a retry, not a reuse).

    The issue and the deadline are left out: the issue is minted outside the store, and the deadline is
    computed from the retry's own time.
    """
    fields = {name: value for name, value in record.fields.items() if name != "issue"}
    expected = ask_fields(ask, escalation_kind, links)
    expected.pop("deadline")
    fields.pop("deadline", None)
    return record.kind == OPENED and record.agent == agent_id and fields == expected
