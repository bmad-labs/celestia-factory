"""Display names to fixed ids, the one map a `SendMessage` needs (AD-3, FR-37).

Records keep fixed ids. An Agent addresses another by the display name of the active Term Set, and a Lab's
member names are generated per Lab (D14), so `labs.jsonl` is their one source. Claude Code may instead
address a session by its inbox socket, `uds:…/<pid>.sock`; the pid names that session in the registry.
"""

import re
from collections.abc import Iterable

from celestia.shared.domain.entities.config import THEY_THEM, TermSet
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_files import LAB_AGENT

LAB_CREATED = "lab.created"
LAB_DESTROYED = "lab.destroyed"
LAB_MEMBERS = (("dev", "dev_name"), ("validator", "validator_name"))
LAB_MEMBER_PRONOUNS = (
    ("dev", "dev_name", "dev_pronouns"),
    ("validator", "validator_name", "validator_pronouns"),
)
USER = "user"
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
    names = {name: fixed_id for fixed_id, name in term_set.display_names.items() if _is_agent(fixed_id)}
    names.update(_lab_names(lab_records))
    return names


def _is_agent(fixed_id: str) -> bool:
    """The Term Set also names the User and the Factory; only an Agent can receive a message."""
    return fixed_id in {role.value for role in Role} or LAB_AGENT.fullmatch(fixed_id) is not None


def user_pronouns(term_set: TermSet) -> str:
    """The User's pronouns come only from the User's Term Set entry; no entry reads `they/them`."""
    return term_set.pronouns.get(USER, THEY_THEM)


def lab_pronouns(lab_records: Iterable[Record]) -> dict[str, str]:
    """The pronouns of each name an open Lab's Agents answer to, keyed by that display name.

    A member with no recorded pronouns reads `they/them`, never a guess from the name (FR-37).
    """
    pronouns: dict[str, str] = {}
    for record in _open_labs(lab_records).values():
        for _member, name_field, pronouns_field in LAB_MEMBER_PRONOUNS:
            name = record.fields.get(name_field)
            value = record.fields.get(pronouns_field)
            if isinstance(name, str) and name:
                pronouns[name] = value if isinstance(value, str) and value.strip() else THEY_THEM
    return pronouns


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
