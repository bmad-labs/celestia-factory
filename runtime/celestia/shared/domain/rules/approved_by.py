"""The `approved_by:` line: the one field the runner adds to a plan at merge time (AD-11, AD-16 step 5).

The PO writes every other plan line. The merge knows the Decision Record it just checked, so it stamps that
id on the one work unit the record names, and `done_diff_only` proves nothing else moved.
"""

import difflib
import re

FIELD = "approved_by"
_ENTRY = re.compile(r"""^(?P<lead>\s*)-\s+id:\s*["']?(?P<id>[^\s#"']+)""")


def with_approved_by(text: str, work_unit: str, decision_id: str) -> str | None:
    """`text` with `approved_by: <id>` on that unit; `None` when the plan has no such unit.

    Lines are copied byte for byte: a YAML round-trip would drop comments and reorder keys, and then the
    diff check could no longer tell the approval from a rewrite.
    """
    lines = text.split("\n")
    block = entry_block(lines, work_unit)
    if block is None:
        return None
    start, end, indent = block
    line = f"{indent}{FIELD}: {decision_id}"
    replaced = next(
        (index for index in range(start + 1, end) if lines[index].startswith(f"{indent}{FIELD}:")), None
    )
    if replaced is not None:
        lines[replaced] = line
    else:
        lines.insert(start + 1, line)
    return "\n".join(lines)


def done_diff_only(before: str, after: str, work_unit: str) -> bool:
    """True when `after` differs from `before` by that unit's `approved_by:` line alone.

    This is the Plan half of `done_diff_only` (`shared-domain.md`): the Story half, AD-6's status lines,
    arrives with the grading path.
    """
    old = before.split("\n")
    new = after.split("\n")
    block = entry_block(new, work_unit)
    if block is None:
        return False
    start, end, indent = block
    if _address(entry_block(old, work_unit)) != _address(block):
        return False
    changed = [
        opcode
        for opcode in difflib.SequenceMatcher(a=old, b=new, autojunk=False).get_opcodes()
        if opcode[0] != "equal"
    ]
    if len(changed) != 1:
        return False
    tag, old_start, old_end, new_start, new_end = changed[0]
    if tag not in ("insert", "replace") or new_end - new_start != 1:
        return False
    if not start < new_start < end:
        return False
    if not new[new_start].startswith(f"{indent}{FIELD}:"):
        return False
    return all(line.startswith(f"{indent}{FIELD}:") for line in old[old_start:old_end])


def _address(block: tuple[int, int, str] | None) -> tuple[int, str] | None:
    """Where a unit starts and how its keys are indented; the block's end may grow by the new line."""
    return None if block is None else (block[0], block[2])


def entry_block(lines: list[str], entry_id: str) -> tuple[int, int, str] | None:
    """A unit's or Story's entry: where its `- id:` line is, where it ends, and the indent of its keys."""
    for index, line in enumerate(lines):
        match = _ENTRY.match(line)
        if match is None or match.group("id") != entry_id:
            continue
        indent = len(match.group("lead")) + 2
        return index, _end_of_block(lines, index, len(match.group("lead")), indent), " " * indent
    return None


def _end_of_block(lines: list[str], start: int, entry_indent: int, key_indent: int) -> int:
    """The next entry of the list, or the next line that leaves the unit's keys."""
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if not line.strip():
            continue
        lead = len(line) - len(line.lstrip())
        if lead < key_indent:
            return index
        if lead == entry_indent and line.lstrip().startswith("- "):
            return index
    return len(lines)
