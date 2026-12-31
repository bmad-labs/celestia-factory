"""AD-19: write new section hashes into `factory-plan.yaml` without a YAML round-trip.

A round-trip drops comments and reorders keys, so the hash is replaced in the text, inside the entry of
the one Story, and the caller proves that nothing else moved.
"""

import re
from collections.abc import Mapping

from celestia.shared.domain.rules.approved_by import entry_block

HASH = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])")


def with_new_hashes(text: str, story_id: str, hashes: Mapping[str, str]) -> str | None:
    """`text` with each hash that `hashes` names replaced inside that Story's entry; None with no entry."""
    lines = text.split("\n")
    block = entry_block(lines, story_id)
    if block is None:
        return None
    start, end, _ = block
    for index in range(start, end):
        lines[index] = HASH.sub(lambda found: hashes.get(found.group(), found.group()), lines[index])
    return "\n".join(lines)


def same_but_hashes(before: str, after: str) -> bool:
    """Whether the two texts differ in hashes alone."""
    return HASH.sub("", before) == HASH.sub("", after)
