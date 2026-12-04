"""Display names to fixed ids, the one map a `SendMessage` needs (AD-3, FR-37).

Records keep fixed ids. An Agent addresses another by the display name of the active Term Set, and a Lab's
member names are generated per Lab (D14), so `labs.jsonl` is their one source. Claude Code may instead
address a session by its inbox socket, `uds:…/<pid>.sock`; the pid names that session in the registry.
"""

import re
from collections.abc import Iterable, Mapping

from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_files import LAB_AGENT

LAB_CREATED = "lab.created"
LAB_DESTROYED = "lab.destroyed"
LAB_MEMBERS = (("dev", "dev_name"), ("validator", "validator_name"))
# The one socket form the `SendMessage` tool uses: `uds:` then the path, whose file name is `<pid>.sock`.
SOCKET_ADDRESS = re.compile(r"uds:(?:.*/)?(\d+)\.sock")


def pid_of_socket(address: str) -> int | None:
    """The pid of a `uds:…/<pid>.sock` address, or None when the address is a display name."""
    match = SOCKET_ADDRESS.fullmatch(address)
    return int(match.group(1)) if match is not None else None


def display_name_index(term_set: TermSet, lab_records: Iterable[Record]) -> dict[str, str]:
    """Every display name an Agent can address, mapped to that Agent's fixed id.

    D14 gives every Lab its own names and never reuses one, so a name maps to one id. A closed Lab's
    names leave the map: its Agents are gone (FR-7).
    """
    names = {_name_of(name): fixed_id for fixed_id, name in term_set.names.items() if _is_agent(fixed_id)}
    names.update(_lab_names(lab_records))
    return names


def _name_of(name: str | Mapping[str, str]) -> str:
    """The display name: the schema also allows an object that will carry pronouns from Story 9.10."""
    return name["name"] if isinstance(name, Mapping) else name


def _is_agent(fixed_id: str) -> bool:
    """The Term Set also names the User and the Factory; only an Agent can receive a message."""
    return fixed_id in {role.value for role in Role} or LAB_AGENT.fullmatch(fixed_id) is not None


def _lab_names(lab_records: Iterable[Record]) -> dict[str, str]:
    """The member names of the Labs still open: `lab.created` gives them, `lab.destroyed` takes them away."""
    created: dict[str, Record] = {}
    for record in lab_records:
        lab_id = record.fields.get("lab_id")
        if not isinstance(lab_id, str):
            continue
        if record.kind == LAB_CREATED:
            created[lab_id] = record
        elif record.kind == LAB_DESTROYED:
            created.pop(lab_id, None)
    names: dict[str, str] = {}
    for lab_id, record in created.items():
        for member, field in LAB_MEMBERS:
            name = record.fields.get(field)
            if isinstance(name, str) and name:
                names[name] = f"{lab_id}-{member}"
    return names
