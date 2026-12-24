"""The `request.done` record of a PR merge: one place writes its key and reads it back (AD-16)."""

from celestia.shared.domain.constants.requests import DONE
from celestia.shared.domain.entities.record import Record

_KEY_PREFIX = "merge:"
_ALREADY_MERGED = "PR {pr} was already merged"


def merge_key(pr: int, sha: str) -> str:
    """The outside key of a merge: the PR and the head SHA the request named."""
    return f"{_KEY_PREFIX}{pr}:{sha}"


def already_merged_outcome(pr: int) -> str:
    return _ALREADY_MERGED.format(pr=pr)


def merged_head(record: Record) -> str | None:
    """The PR head SHA this record proves the runner merged; None for any other record.

    A record that answers "already merged" names the SHA the request asked about, not one that merged
    (the merge check runs after that answer), so it proves nothing.
    """
    if record.kind != DONE:
        return None
    key = str(record.fields.get("outside_key", ""))
    parts = key.split(":")
    if len(parts) != 3 or f"{parts[0]}:" != _KEY_PREFIX or not parts[1].isdigit():
        return None
    if str(record.fields.get("outcome", "")) == already_merged_outcome(int(parts[1])):
        return None
    return parts[2]
