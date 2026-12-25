"""Display names to fixed ids, the one map a `SendMessage` needs (AD-3, FR-37).

Records keep fixed ids. An Agent addresses another by the display name of the active Term Set, and a Lab's
member names are generated per Lab (D14), so `labs.jsonl` is their one source. Claude Code may instead
address a session by its inbox socket, `uds:…/<pid>.sock`; the pid names that session in the registry.
"""

import re
from collections.abc import Iterable, Mapping

from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_files import LAB_AGENT

LAB_CREATED = "lab.created"
LAB_DESTROYED = "lab.destroyed"
LAB_MEMBERS = (("dev", "dev_name"), ("validator", "validator_name"))
# The one socket form the `SendMessage` tool uses: `uds:` then the path, whose file name is `<pid>.sock`.
SOCKET_ADDRESS = re.compile(r"uds:(?:.*/)?(\d+)\.sock")

# The id Claude Code gives a subagent. An Agent writes to its own helper with `SendMessage` and this id.
SUBAGENT_ID = re.compile(r"a[0-9a-f]{16}")


def pid_of_socket(address: str) -> int | None:
    """The pid of a `uds:…/<pid>.sock` address, or None when the address is a display name."""
    match = SOCKET_ADDRESS.fullmatch(address)
    return int(match.group(1)) if match is not None else None


def display_name_index(term_set: TermSet, lab_records: Iterable[Record]) -> dict[str, str]:
    """Every display name an Agent can address, mapped to that Agent's fixed id.

    D14 gives every Lab its own names and never reuses one, so a name maps to one id. A closed Lab's
    names leave the map: its Agents are gone (FR-7).
    """
    names = {name: fixed_id for fixed_id, name in term_set.display_names.items() if _is_agent(fixed_id)}
    names.update(_lab_names(lab_records))
    names.update(_lab_titles(term_set, lab_records))
    return names


def lab_member_names(lab_records: Iterable[Record]) -> dict[str, str]:
    """The fixed id of each open Lab's member, mapped to the name `lab.created` gave it."""
    return {fixed_id: name for name, fixed_id in _lab_names(lab_records).items()}


def message_recipient(address: str, names: Mapping[str, str], sessions: Iterable[Session]) -> str | None:
    """The fixed id a `SendMessage` addresses, in the design's order (AD-3, `shared-domain.md:67`).

    A display name is the documented form; an exact `agent_id`, an exact `session_id`, the inbox socket's
    pid and a unique id prefix are tolerated, so a message a Claude Code tool addresses another way still
    reaches its Agent. Zero matches, or a prefix two distinct `agent_id`s answer, gives None: the sender
    then gets one notice to use the display name. An unknown socket pid also answers None and never falls
    through to a prefix: the address named a session, and that session is gone. An address that is only
    dashes has no dashless form, so it matches nothing instead of every session.
    """
    named = names.get(address)
    if named is not None:
        return named
    registered = list(sessions)
    pid = pid_of_socket(address)
    if pid is not None:
        return next((session.agent_id for session in registered if session.pid == pid), None)
    found = {
        session.agent_id
        for session in registered
        if session.agent_id == address or session.session_id == address
    }
    if found:
        return found.pop() if len(found) == 1 else None
    plain = address.replace("-", "")
    prefix = {
        session.agent_id
        for session in registered
        if session.agent_id.startswith(address)
        or session.session_id.startswith(address)
        or (plain and session.session_id.replace("-", "").startswith(plain))
    }
    return prefix.pop() if len(prefix) == 1 else None


def _is_agent(fixed_id: str) -> bool:
    """The Term Set also names the User and the Factory; only an Agent can receive a message."""
    return fixed_id in {role.value for role in Role} or LAB_AGENT.fullmatch(fixed_id) is not None


def _open_labs(lab_records: Iterable[Record]) -> dict[str, Record]:
    """The Labs still open: `lab.created` gives them, `lab.destroyed` takes them away."""
    created: dict[str, Record] = {}
    for record in lab_records:
        lab_id = record.fields.get("lab_id")
        if not isinstance(lab_id, str):
            continue
        if record.kind == LAB_CREATED:
            created[lab_id] = record
        elif record.kind == LAB_DESTROYED:
            created.pop(lab_id, None)
    return created


def _lab_names(lab_records: Iterable[Record]) -> dict[str, str]:
    """The member names of the Labs still open, keyed by the display name each Agent answers to."""
    names: dict[str, str] = {}
    for lab_id, record in _open_labs(lab_records).items():
        for member, field in LAB_MEMBERS:
            name = record.fields.get(field)
            if isinstance(name, str) and name:
                names[name] = f"{lab_id}-{member}"
    return names


def _lab_titles(term_set: TermSet, lab_records: Iterable[Record]) -> dict[str, str]:
    """The Term Set's own title for each open Lab member (`Domain 1 App Validator`), keyed the same way.

    A restarted session can list under that title instead of the name `lab.created` holds, and a DM that
    addresses the title must still reach the fixed id (FR-37).
    """
    titles: dict[str, str] = {}
    for lab_id in _open_labs(lab_records):
        for member, _ in LAB_MEMBERS:
            fixed_id = f"{lab_id}-{member}"
            try:
                titles[term_set.display_name(fixed_id)] = fixed_id
            except ValueError:
                continue
    return titles
