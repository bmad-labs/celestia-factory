"""The words of the runner's question about an Agent that is late or stuck (FR-17, FR-20, AD-26).

The User knows no row, no record and no Agent id. Each late step is told with names, jobs, the Story's
title and the message itself; the keys and ids go in `details`.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from celestia.shared.domain.entities.obligation import Obligation
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import deadline_text
from celestia.shared.domain.rules.health_digest import BLOCKED_SESSION, CLAUDE_LOGIN, DEAF_SESSION
from celestia.shared.domain.rules.role_title import ROLE_JOBS, ROLE_TITLES
from celestia.shared.domain.rules.user_message import local_time, plain_quote, sentence_start

MESSAGE = "message"
# The User reads the first late steps; `details` names every one.
STEPS_SHOWN = 10
ORIGINAL_CHARS = 800
# `_common.schema.json#/$defs/text` caps `details` at 20 000 characters.
DETAILS_CHARS = 20_000
PARK = "Park this work"
PARK_EFFECT = (
    "Parked means that this piece of work stops and keeps what is done. The Factory goes on with other work."
)
DEFAULT = "The work stays as it is, and the Factory keeps checking it."
CAUSES = {
    DEAF_SESSION: "The Factory knows why: the Agent's session does not hear new messages any more.",
    BLOCKED_SESSION: "The Factory knows why: the Agent's session waits at a prompt that nobody answers.",
    CLAUDE_LOGIN: "The Factory knows why: it is logged out of Claude Code, the program that runs each Agent.",
}
# What waits in an Agent's inbox, for an item that is not a message from another Agent.
ITEM_WORDS = {
    "help": "a request for help",
    "help-reply": "the answer to its request for help",
    "escalation-answer": "your answer to a question",
    "user-reply": "your comment on GitHub",
    "user-review": "your review on GitHub",
    "user-issue": "a problem that you reported",
    "request-outcome": "the result of a step that it asked for",
    "build-result": "the result of a build",
    "story-dispatch": "a new piece of work",
    "verdict": "the result of a code review",
    "review-reply": "a reply in a code review",
    "daily-review": "the task to write the daily review",
    "interview": "a question about its work",
}
RUN_STEPS = ("Start the work", "Write the code", "Test it", "Review the code", "Merge it")
# The step of `RUN_STEPS` each run state stands at, and what its owner still has to do.
RUN_STATES = {
    "claimed": (1, "start the work"),
    "building": (2, "report the result of the build"),
    "validating": (3, "report the test results"),
    "reviewing": (4, "give the result of the code review"),
    "grading": (5, "merge the change or send it back"),
}
PARKED_STEPS = ("The work started", "The work was parked", "Decide how it goes on", "The work goes on")
PLAN_STEPS = ("Write the plan", "You approve the plan", "Build the plan")
ITEM_STEPS = ("The task arrived", "The Agent handles it", "The work goes on")
MESSAGE_STEPS = ("A message was sent", "The Agent answers it", "The work goes on")
RESTART_STEPS = (
    "The Agent worked",
    "It got stuck",
    "The Factory restarted it",
    "You decide",
    "The work goes on",
)
_LAB_AGENT = re.compile(r"\blab-\d+-(dev|validator)\b")


@dataclass(frozen=True)
class LateStep:
    """One overdue row with the facts the User can read; a fact nobody found is None."""

    row: Obligation
    story_title: str | None = None
    sender: str | None = None
    message: str | None = None


@dataclass(frozen=True)
class OwnerQuestion:
    """The User-facing fields of the one Escalation about an owner."""

    work: str
    context: str
    steps: tuple[str, ...]
    current_step: int
    question: str
    options: tuple[str, str]
    option_effects: tuple[str, str]
    recommendation: str
    details: str
    recommended_option: int = 1
    default: str = DEFAULT


class People:
    """Agent ids as the User reads them: the display name with the job, never the id."""

    def __init__(self, sessions: Iterable[Session]) -> None:
        self._sessions = {session.agent_id: session for session in sessions}

    def name(self, agent_id: str) -> str:
        """The display name, or the job title when the registry holds no name."""
        session = self._sessions.get(agent_id)
        if session is not None and session.display_name and session.display_name != agent_id:
            return session.display_name
        role = self._role(agent_id)
        return f"the {ROLE_TITLES[role]}" if role is not None else "an Agent"

    def introduction(self, agent_id: str) -> str:
        """The first mention: the name, the job title, and what that job does."""
        name, role = self.name(agent_id), self._role(agent_id)
        if role is None:
            return name
        title = f"the {ROLE_TITLES[role]}"
        job = f"({ROLE_JOBS[role]})"
        return f"{name} {job}" if name == title else f"{name}, {title} {job},"

    def quote(self, text: str) -> str:
        """Another Agent's words with every Agent id replaced by a name."""
        ids = {*self._sessions, *(match.group(0) for match in _LAB_AGENT.finditer(text))}
        ids.update(role.value for role in Role)
        # "architect" and "po" are ids and also ordinary words, so only an id with a hyphen is replaced.
        return plain_quote(text, {agent_id: self.name(agent_id) for agent_id in ids if "-" in agent_id})

    def _role(self, agent_id: str) -> Role | None:
        session = self._sessions.get(agent_id)
        if session is not None:
            return session.role
        lab_agent = _LAB_AGENT.fullmatch(agent_id)
        value = lab_agent.group(1) if lab_agent is not None else agent_id
        return Role(value) if value in set(Role) else None


def owner_question(
    owner: str,
    late: Sequence[LateStep],
    people: People,
    cause: str | None,
    restart_limit: str | None,
    reminders: int,
    minutes_late: int,
) -> OwnerQuestion:
    """The question about one owner; `restart_limit` is the marker's own text when the cap was reached."""
    options, effects, reason = _choices(people.name(owner), cause, restart_limit)
    steps, current_step = _steps(late)
    return OwnerQuestion(
        work=_work(owner, late, people),
        context=_problem(owner, late, people, cause, restart_limit, reminders, minutes_late),
        steps=steps,
        current_step=current_step,
        question=_question(people.name(owner), late),
        options=options,
        option_effects=effects,
        recommendation=reason,
        details=_details(owner, late, cause, restart_limit),
    )


def _work(owner: str, late: Sequence[LateStep], people: People) -> str:
    title = next((step.story_title for step in late if step.story_title), None)
    piece = f" One piece of the work is “{title}”." if title else ""
    return (
        "The Factory builds your product with a team of AI Agents. Each Agent is a Claude Code session with "
        f"one job.{piece} {sentence_start(people.introduction(owner))} has the next step."
    )


def _question(name: str, late: Sequence[LateStep]) -> str:
    if not late:
        fact = "gets stuck again and again"
    elif len(late) > 1:
        fact = f"is late with {len(late)} steps"
    elif late[0].row.item_kind == MESSAGE:
        fact = "has not answered a message"
    else:
        fact = "is late with one step"
    return f"{sentence_start(name)} {fact}. What should the Factory do?"


def _problem(
    owner: str,
    late: Sequence[LateStep],
    people: People,
    cause: str | None,
    restart_limit: str | None,
    reminders: int,
    minutes_late: int,
) -> str:
    name = people.name(owner)
    lines = [f"- {_late_line(step, name, people)}" for step in late[:STEPS_SHOWN]]
    if len(late) > STEPS_SHOWN:
        lines.append(f"- {len(late) - STEPS_SHOWN} more late steps.")
    facts = []
    if reminders:
        times = "once" if reminders == 1 else f"{reminders} times"
        facts.append(f"The Factory reminded {name} {times}. The work is {minutes_late} minutes late.")
    if cause in CAUSES:
        facts.append(CAUSES[cause])
    if restart_limit is not None:
        facts.append(
            f"The Factory restarted {name} as often as its limit allows, and that did not help. It does not "
            "try again by itself."
        )
    return "\n\n".join(part for part in ("\n".join(lines), " ".join(facts)) if part)


def _late_line(step: LateStep, name: str, people: People) -> str:
    row = step.row
    about = f" It is about “{step.story_title}”." if step.story_title else ""
    if row.item_kind == MESSAGE:
        sender = sentence_start(people.introduction(step.sender)) if step.sender else "Another Agent"
        sent = f"{sender} sent {name} a message on {local_time(row.opened_at)}. It has no answer yet.{about}"
        return f"{sent} The message:\n  > {people.quote(step.message)}" if step.message else sent
    if row.item_kind:
        thing = ITEM_WORDS.get(row.item_kind, "a notice")
        return f"{sentence_start(name)} got {thing} on {local_time(row.opened_at)} and has not handled it yet.{about}"
    return f"{sentence_start(name)} had until {local_time(row.deadline)} to {_task(row)}.{about}"


def _task(row: Obligation) -> str:
    state = _state(row)
    if state == "validating" and row.owner == Role.DELIVERY_MANAGER:
        return "choose the next step after the tests"
    if state in RUN_STATES:
        return RUN_STATES[state][1]
    if state == "parked":
        return "decide how the parked work goes on (parked means stopped, with everything kept)"
    return "write the plan for the next part of the product"


def _steps(late: Sequence[LateStep]) -> tuple[tuple[str, ...], int]:
    if not late:
        return RESTART_STEPS, 4
    row = late[0].row
    if row.item_kind is not None:
        return (MESSAGE_STEPS if row.item_kind == MESSAGE else ITEM_STEPS), 2
    state = _state(row)
    if state in RUN_STATES:
        return RUN_STEPS, RUN_STATES[state][0]
    return (PARKED_STEPS, 3) if state == "parked" else (PLAN_STEPS, 1)


def _choices(
    name: str, cause: str | None, restart_limit: str | None
) -> tuple[tuple[str, str], tuple[str, str], str]:
    """The two replies, what each one does, and why the first one is recommended."""
    if restart_limit is not None:
        return (
            ("I restarted the Factory with `celestia stop` and `celestia start`", PARK),
            ("Every Agent starts again from its saved notes, and the work goes on.", PARK_EFFECT),
            (
                "A full restart gives every Agent a new session. Saved work stays. Run `celestia stop`, then "
                "`celestia start`, in a terminal in your product folder."
            ),
        )
    if cause == CLAUDE_LOGIN:
        return (
            ("I ran `celestia login`", PARK),
            ("The Factory sees the login, and the work goes on.", PARK_EFFECT),
            "No Agent can work without the login. Run `celestia login` in a terminal in your product folder.",
        )
    if cause is not None:
        return (
            ("Wait for the automatic restart", PARK),
            (f"The Factory restarts {name} by itself, and the work goes on.", PARK_EFFECT),
            f"The Factory restarts {name} for this fault. You do not need to do anything.",
        )
    return (
        (f"Remind {name} again", PARK),
        (f"Your answer goes to {name}, who then goes on with the work.", PARK_EFFECT),
        "A reminder loses no work. Park the work only if you want the Factory to stop it.",
    )


def _details(owner: str, late: Sequence[LateStep], cause: str | None, restart_limit: str | None) -> str:
    lines = [f"- Late Agent: `{owner}`"]
    if cause is not None:
        lines.append(f"- Cause: `{cause}`")
    if restart_limit is not None:
        lines.append(f"- Restart limit: `{_literal(restart_limit)}`")
    for step in late:
        row = step.row
        lines.append(
            f"- Late step: `{row.key}`, opened by `{row.opened_by}` at `{deadline_text(row.opened_at)}`, due "
            f"`{deadline_text(row.deadline)}`"
        )
        if step.sender is not None:
            lines.append(f"  - From: `{step.sender}`")
        if step.message:
            lines.append(f"  - Message: `{_literal(step.message)}`")
    return "\n".join(lines)[:DETAILS_CHARS]


def _literal(text: str) -> str:
    """Text for one code span: one line, no backtick, cut to `ORIGINAL_CHARS`."""
    return " ".join(text.split()).replace("`", "'")[:ORIGINAL_CHARS]


def _state(row: Obligation) -> str:
    """The run state inside `run:<story>:<state>:<record id>`; empty for a plan row."""
    parts = row.key.split(":")
    return parts[2] if len(parts) >= 4 else ""
