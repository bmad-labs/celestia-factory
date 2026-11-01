"""The help ladder: its steps, its helpers, and the records one step writes (FR-34, D8).

Both `help` (the three commands) and `clocks` (the 5-minute step clock) move a request up, so the decision
and the record shapes live here, once. The rules stay pure: a caller appends the records and rings the helpers.
"""

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from typing import Any

from celestia.shared.domain.entities.help_request import HelpRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.help_step import HelpStep
from celestia.shared.domain.rules.record_files import lab_of

HELP_LOG = "help/requests.jsonl"
OPENED = "help.opened"
REPLIED = "help.replied"
MOVED_UP = "help.moved-up"
ITEM = "inbox.item"
HELP_ITEM = "help"
REPLY_ITEM = "help-reply"
DELIVERY_MANAGER = "delivery-manager"
RUNNER = "runner"
ANSWER = "answer"
WAIT = "wait"
TIMEOUT = "timeout"
WAIT_EXPIRED = "wait-expired"
CANNOT_HELP = "cannot-help"
SUMMARY_LIMIT = 200
# The four Agents the DM may route a `higher` step to (FR-34): scope, design, review meaning, how it works.
ROUTING_AGENTS = ("po", "architect", "review-lead", "operations-director")
# Who answers each step: the Delivery Manager holds its own step and the `higher` step, where it either
# decides or asks one of the routing Agents.
STEP_HELPERS = {HelpStep.DELIVERY_MANAGER: (DELIVERY_MANAGER,), HelpStep.HIGHER: (DELIVERY_MANAGER,)}
# A moved step opens the next one; `higher` falls back to the DM, which decides or raises an Escalation.
NEXT_STEP = {
    HelpStep.LAB: HelpStep.DELIVERY_MANAGER,
    HelpStep.DELIVERY_MANAGER: HelpStep.HIGHER,
    HelpStep.HIGHER: HelpStep.DELIVERY_MANAGER,
}
# The PO and the Architect start at the DM (FR-34); a Lab Agent starts at its Lab.
START_STEP = {
    "po": HelpStep.DELIVERY_MANAGER,
    "architect": HelpStep.DELIVERY_MANAGER,
}


def start_step(agent_id: str) -> HelpStep:
    """The step a caller's request opens at: `lab` for a Lab Agent, else the DM, else `higher`."""
    if lab_of(agent_id) is not None:
        return HelpStep.LAB
    return START_STEP.get(agent_id, HelpStep.HIGHER)


def next_step(step: HelpStep) -> HelpStep:
    return NEXT_STEP[step]


def helpers_for(step: HelpStep, requester: str, lab_members: Sequence[str] = ()) -> tuple[str, ...]:
    """The Agents asked at one step: the Lab's `general` Channel, or the Delivery Manager."""
    if step is HelpStep.LAB:
        return tuple(member for member in lab_members if member != requester)
    return STEP_HELPERS[step]


def may_answer(request: HelpRequest, agent_id: str) -> bool:
    """True when `agent_id` may answer this step: its helper, or a routing Agent at `higher`."""
    if agent_id in request.helpers:
        return True
    return request.step is HelpStep.HIGHER and agent_id in ROUTING_AGENTS


def requests_from(records: Sequence[Record]) -> tuple[HelpRequest, ...]:
    """Every Help Request the log holds, oldest first; other kinds are ignored.

    A step the runner opened carries `agent` `runner`; its requester is the one of the first request of
    the ladder, which `parent_id` names, so a moved request still belongs to the Agent that asked.
    """
    replies: dict[str, list[Record]] = {}
    moved: dict[str, Record] = {}
    for record in records:
        help_id = record.fields.get("help_id")
        if not isinstance(help_id, str):
            continue
        if record.kind == REPLIED:
            replies.setdefault(help_id, []).append(record)
        elif record.kind == MOVED_UP:
            moved[help_id] = record
    requests = [
        HelpRequest.of(record, replies.get(record.id, ()), moved.get(record.id))
        for record in records
        if record.kind == OPENED
    ]
    return tuple(replace(request, requester=_requester_of(request, requests)) for request in requests)


def _requester_of(request: HelpRequest, requests: Sequence[HelpRequest]) -> str:
    """The requester of the ladder's first request, found through `parent_id`; a broken link ends it."""
    by_id = {other.id: other for other in requests}
    seen = {request.id}
    current = request
    while current.parent_id is not None and current.parent_id in by_id and current.parent_id not in seen:
        current = by_id[current.parent_id]
        seen.add(current.id)
    return current.requester


def request_of(records: Sequence[Record], help_id: str) -> HelpRequest | None:
    return next((request for request in requests_from(records) if request.id == help_id), None)


def moved_up_record(
    request: HelpRequest,
    reason: str,
    writer: str,
    next_help_id: str | None,
    now: datetime,
    request_id: str,
) -> Record:
    """The line that closes one step; it names the new step, or nothing when an Escalation takes over."""
    fields: dict[str, Any] = {"help_id": request.id, "reason": reason}
    if next_help_id is not None:
        fields["next_help_id"] = next_help_id
    return Record.create(writer, MOVED_UP, request_id, fields, now)


def next_open_record(request: HelpRequest, step: HelpStep, helpers: Sequence[str], now: datetime) -> Record:
    """The next step's `help.opened`, written by the runner, linked to the first request of the ladder."""
    fields = {
        "step": str(step),
        "helpers": list(helpers),
        **request.ask_fields(),
        "parent_id": request.root_id,
    }
    return Record.create(RUNNER, OPENED, f"{RUNNER}:help-step:{request.id}", fields, now)


def open_record(
    writer: str,
    step: HelpStep,
    helpers: Sequence[str],
    fields: dict[str, Any],
    now: datetime,
    request_id: str,
) -> Record:
    """The first request of a ladder: the caller's own five fields, no `parent_id`."""
    carried = {"step": str(step), "helpers": list(helpers), **fields}
    return Record.create(writer, OPENED, request_id, carried, now)


def step_item(writer: str, helper: str, help_id: str, summary: str, now: datetime) -> Record:
    """The item that tells one helper a request waits at its step; it points at the request."""
    fields = {"to": helper, "item": HELP_ITEM, "ref": help_id, "summary": summary}
    return Record.create(writer, ITEM, f"{writer}:help-item:{help_id}:{helper}", fields, now)


def reply_item(
    helper: str, requester: str, help_id: str, reply_id: str, summary: str, now: datetime
) -> Record:
    """The item that tells the requester an answer or a wait waits; it points at the request."""
    fields = {"to": requester, "item": REPLY_ITEM, "ref": help_id, "summary": summary}
    return Record.create(helper, ITEM, f"{helper}:help-reply-item:{reply_id}", fields, now)


def summary(text: str) -> str:
    """One line for an inbox item: whitespace collapsed, cut to the schema's 200 characters."""
    return " ".join(text.split())[:SUMMARY_LIMIT]


def lab_general_channel(agent_id: str) -> str | None:
    """The `general` Channel of a Lab Agent's Lab (`lab-1-general`), or None for a shared Agent."""
    lab = lab_of(agent_id)
    return f"{lab}-general" if lab is not None else None


def lab_partner(agent_id: str) -> str | None:
    """The Lab's other Agent, for a Lab whose `general` Channel has no header yet."""
    lab = lab_of(agent_id)
    if lab is None:
        return None
    other = "validator" if agent_id.endswith("-dev") else "dev"
    return f"{lab}-{other}"
