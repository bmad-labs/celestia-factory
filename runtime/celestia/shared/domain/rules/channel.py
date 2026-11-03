"""Channel membership and naming (D24, FR-19).

A Channel file's first line is its header; later lines add members or carry messages. These rules read those
lines and decide the two pure questions the use cases ask: which Lab the file belongs to, and whether a ref is
a path or a link rather than pasted content.
"""

from collections.abc import Iterable, Sequence

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_files import channel_file, lab_of

CREATED = "channel.created"
MEMBER_ADDED = "channel.member-added"
MESSAGE = "channel.message"
# D24: the one shared Agent a Lab Channel may carry beside that Lab's own members.
EXTRA_MEMBER = Role.DELIVERY_MANAGER.value
# A path or a link; a pasted file body is far longer. The design fixes no number (Story 2.8 deferred item).
REF_MAX_LENGTH = 2048


def header_of(records: Sequence[Record]) -> Record | None:
    """The `channel.created` line, or None when the file is absent or holds no header."""
    return next((record for record in records if record.kind == CREATED), None)


def members_of(records: Sequence[Record]) -> tuple[str, ...]:
    """Every member: the header's list, then each join line, first occurrence kept."""
    header = header_of(records)
    declared = header.fields.get("members", ()) if header is not None else ()
    joined = [record.fields.get("member") for record in records if record.kind == MEMBER_ADDED]
    members: dict[str, None] = {}
    for member in [*declared, *joined]:
        if isinstance(member, str):
            members[member] = None
    return tuple(members)


def owner_of(records: Sequence[Record]) -> str | None:
    """The Agent that closes or summarizes old entries, as the header names it."""
    header = header_of(records)
    owner = header.fields.get("owner") if header is not None else None
    return owner if isinstance(owner, str) else None


def visibility_of(records: Sequence[Record]) -> str | None:
    header = header_of(records)
    visibility = header.fields.get("visibility") if header is not None else None
    return visibility if isinstance(visibility, str) else None


def dm_channel(first: str, second: str) -> str:
    """The one Channel two Agents share (AD-3): both fixed ids, sorted, so each pair names one file."""
    return f"dm-{'-'.join(sorted((first, second)))}"


def common_lab(members: Iterable[str]) -> str | None:
    """The one Lab every member belongs to (`lab-1`), or None when the Labs differ.

    D24 lets a Lab Channel carry the Delivery Manager beside two or more of that Lab's Agents, so its
    shared fixed id does not make the Labs differ there. A direct Channel between the DM and one Lab
    Agent is a `dm-*` Channel, not a Lab Channel.
    """
    agents = tuple(dict.fromkeys(members))
    labs = {lab_of(agent) for agent in agents if lab_of(agent) is not None}
    shared = [agent for agent in agents if lab_of(agent) is None]
    in_lab = len(agents) - len(shared)
    if len(labs) == 1 and set(shared) == {EXTRA_MEMBER} and in_lab >= 2:
        return labs.pop()
    return labs.pop() if len(labs) == 1 and not shared else None


def name_problem(name: str, members: Iterable[str]) -> str | None:
    """Why the name and the members' Labs disagree, or None when the file lands in the right folder.

    D24 drops a `lab-<n>-` prefix from the file name, and `channel_file` is the one mapping from name to
    path. A Lab Channel therefore needs the prefix, and a prefix needs every member in that Lab.
    """
    lab = common_lab(members)
    path = channel_file(name)
    if lab is not None and not path.startswith(f"labs/{lab}/"):
        return (
            f"channel: every member is in {lab}; name the Channel {lab}-<name> "
            "so its file stays in that Lab's folder"
        )
    if lab is None and path.startswith("labs/"):
        folder = path.split("/")[1]
        return f"channel: the name puts the file in {folder}, but not every member is in {folder}; drop the prefix"
    return None


def ref_problem(refs: Iterable[str]) -> str | None:
    """Why a ref is not a path or a link, or None when every ref is one."""
    for ref in refs:
        if "\n" in ref or "\r" in ref:
            return "refs: a ref holds a line break; give the path or the link, never the file body"
        if len(ref) > REF_MAX_LENGTH:
            return f"refs: a ref is {len(ref)} characters; the limit is {REF_MAX_LENGTH}"
    return None
