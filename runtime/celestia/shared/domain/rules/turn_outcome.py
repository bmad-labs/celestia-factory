"""FR-34, AD-26: what counts as an outcome, and the words the Stop contract answers with.

The rules are pure: they read the generated command catalog and records the caller loaded, and they write
nothing. `open_obligations` (`obligations.py`) supplies the rows the block reason names.
"""

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime

from celestia.shared.domain.entities.obligation import Obligation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.agent_command_catalog import COMMANDS

# Every write that moves work, plus a `SendMessage` another Agent receives (RD-14). Reads, self-notes and
# channel housekeeping are left out on purpose: they change nothing another Agent waits on.
OUTCOME_METHODS: frozenset[str] = frozenset(
    {
        "agent.handover.write",
        "agent.turn.done",
        "agent.wiki.propose",
        "agent.wiki.write",
        "agent.wiki.decline",
        "agent.channel.post",
        "agent.help-request.open",
        "agent.help-request.reply",
        "agent.help-request.move-up",
        "agent.escalation.open",
        "agent.decision.record",
        "agent.run.set",
        "agent.holdout.result",
        "agent.review.verdict",
        "agent.request",
        "agent.board.status",
        "agent.push",
        "agent.pr.open",
        "agent.comment",
        "agent.issue.open",
        "hook.message-sent",
    }
)
TURN_DONE = "agent.turn.done"
ESCALATION_OPENED = "escalation.opened"
REASON_LIMIT = 2000
UNSETTLED_REASON_LIMIT = 600
OPEN_ROWS = 5
NO_OUTCOME_HEADLINE = "This turn recorded no outcome."
QUESTION_HEADLINE = "This turn asks the User a question."
QUESTION_REASON = (
    f"{QUESTION_HEADLINE} The User reads only GitHub. Ask the Agent that owns the answer "
    "with SendMessage, or open an Escalation with celestia escalation open."
)


def outcome_commands(role: Role | None) -> tuple[str, ...]:
    """The Role's `celestia` writes that count as an outcome, in catalog order, without `turn done`."""
    name = str(role) if role is not None else ""
    return tuple(
        str(entry["command"])
        for entry in COMMANDS
        if entry["method"] in OUTCOME_METHODS and entry["method"] != TURN_DONE and name in entry["roles"]
    )


def escalation_opened_since(records: Iterable[Record], agent_id: str, since: datetime) -> bool:
    """True when the Agent opened an Escalation in `records` after `since`, so a question was handed on."""
    return any(
        record.kind == ESCALATION_OPENED
        and record.agent == agent_id
        and (at := _moment(record.time)) is not None
        and at > since
        for record in records
    )


def no_outcome_reason(role: Role | None, rows: Sequence[Obligation]) -> str:
    """The block that names the open rows, the Role's outcome commands and `celestia turn done`."""
    lines = [NO_OUTCOME_HEADLINE]
    if rows:
        lines.append("Open:")
        lines.extend(_row_line(row) for row in rows[:OPEN_ROWS])
        if len(rows) > OPEN_ROWS:
            lines.append(f"and {len(rows) - OPEN_ROWS} more")
    commands = outcome_commands(role)
    options = "".join(f"{command}, " for command in commands)
    lines.append(
        "Decide the next step: a SendMessage to the Agent who should act, "
        f'{options}or celestia turn done --reason "…" if nothing comes next.'
    )
    return "\n".join(lines)[:REASON_LIMIT]


def question_reason() -> str:
    """The block for a turn that asks the User in its pane."""
    return QUESTION_REASON


def unsettled_reason(headline: str, rows: Sequence[Obligation]) -> str:
    """One line for the eighth block: the first block's headline and the rows still open (D-19-3)."""
    text = headline.rstrip(".")
    if rows:
        text += ", open: " + "; ".join(_row_line(row) for row in rows[:OPEN_ROWS])
    return text[:UNSETTLED_REASON_LIMIT]


def _row_line(row: Obligation) -> str:
    settled = " or ".join(row.settled_by) or "an outcome"
    line = f"{row.key}: {settled}"
    return f"{line} ({row.summary})" if row.summary.strip() else line


def _moment(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
