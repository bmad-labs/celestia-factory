"""AD-5, D3: which `.factory/` file a record name reads, and where one Agent's own files live.

`record_catalog` is generated from the design package; these are the pure rules that turn a record name
and the call's fields into a path. A rule answers `None` when the call names no file; the module raises
`CF102` for it, because the domain holds no error code.
"""

import re
from collections.abc import Mapping

from celestia.shared.domain.rules.record_catalog import RECORDS

AGENT_ROOT = "agent"
CHANNEL_ROOT = "channel"
STORY_ROOT = "story"
FIELD_OF_ROOT = {AGENT_ROOT: "agent_id", CHANNEL_ROOT: "channel", STORY_ROOT: "story_id"}
# D25: a Lab Agent's folder is inside its Lab's folder, and its fixed id says which Lab it is.
LAB_AGENT = re.compile(r"^lab-(\d+)-(dev|validator)$")
# D24: a Channel whose name starts with a Lab id belongs to that Lab, and its file drops the prefix.
LAB_CHANNEL = re.compile(r"^lab-(\d+)-(.+)$")
SNAPSHOT_SUFFIXES = (".json", ".md")

RECORD_BY_NAME: Mapping[str, dict[str, object]] = {str(entry["name"]): entry for entry in RECORDS}


def record_source(
    name: str,
    *,
    agent_id: str | None = None,
    channel: str | None = None,
    story_id: str | None = None,
) -> str | None:
    """The one log a name reads, relative to `.factory/`, across its archives (AD-5).

    None when a name's file needs a field the call left out; a name the catalog does not hold is not
    this function's refusal but `record_field`'s answer.
    """
    entry = RECORD_BY_NAME.get(name)
    if entry is None:
        return None
    root = entry["root"]
    path = str(entry["path"])
    if root == AGENT_ROOT:
        return None if agent_id is None else f"{agent_dir(agent_id)}/{path}"
    if root == CHANNEL_ROOT:
        return None if channel is None else channel_file(channel)
    if root == STORY_ROOT:
        return None if story_id is None else path.format(story_id=story_id)
    return path


def record_field(name: str) -> str | None:
    """The call field a name's file needs; None for a fixed file, or a name the catalog does not hold."""
    entry = RECORD_BY_NAME.get(name)
    return None if entry is None else FIELD_OF_ROOT.get(str(entry["root"]))


def record_globs(name: str) -> tuple[str, ...]:
    """Every file a record of this name can be in, relative to `.factory/`: what `records show` scans."""
    entry = RECORD_BY_NAME.get(name)
    if entry is None:
        return ()
    root = entry["root"]
    path = str(entry["path"])
    if root == AGENT_ROOT:
        return (f"agents/*/{path}", f"labs/lab-*/agents/*/{path}")
    if root == CHANNEL_ROOT:
        return ("channels/*.jsonl", "labs/lab-*/channels/*.jsonl")
    if root == STORY_ROOT:
        return (path.replace("{story_id}", "*"),)
    return (path,)


def agent_dir(agent_id: str) -> str:
    """`<agent-dir>` (D25): `.factory/agents/<id>/`, or the Lab folder of a Lab Agent."""
    lab = LAB_AGENT.match(agent_id)
    return f"labs/lab-{lab.group(1)}/agents/{agent_id}" if lab else f"agents/{agent_id}"


def lab_of(agent_id: str) -> str | None:
    """The Lab id of a Lab Agent (`lab-1`), or None for a shared Agent (D25)."""
    lab = LAB_AGENT.fullmatch(agent_id)
    return f"lab-{lab.group(1)}" if lab else None


def channel_file(channel: str) -> str:
    """A Channel's file (D24): `.factory/channels/<name>.jsonl`, or its Lab's folder without the prefix."""
    lab = LAB_CHANNEL.match(channel)
    return f"labs/lab-{lab.group(1)}/channels/{lab.group(2)}.jsonl" if lab else f"channels/{channel}.jsonl"


def is_snapshot_path(path: str) -> bool:
    """True for a `.json` or `.md` file inside `.factory/`, outside `archive/`: what `show --path` serves."""
    parts = path.replace("\\", "/").split("/")
    return not (
        path.startswith(("/", "\\"))
        or ".." in parts
        or parts[0].casefold() == "archive"
        or not path.endswith(SNAPSHOT_SUFFIXES)
    )
