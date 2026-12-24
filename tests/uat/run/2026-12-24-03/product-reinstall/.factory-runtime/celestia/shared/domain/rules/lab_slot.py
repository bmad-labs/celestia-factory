"""Lab slots, names and the Stories a Lab still holds (FR-37, AD-20, D14).

`labs.jsonl` is the whole history of a project's Labs, so these pure rules answer what `lab-create` and
`lab-destroy` refuse on: the next free slot, the limit on live Labs, the port range, a name an earlier
Lab used, and whether a Story still runs in one.
"""

import re
import unicodedata
from collections.abc import Iterable, Sequence

from celestia.shared.domain.constants.timings import LAB_PORT_BASE, LAB_PORT_STEP
from celestia.shared.domain.entities.record import Record

CREATED = "lab.created"
DESTROYED = "lab.destroyed"
STATE_CHANGED = "run.state-changed"
MERGED = "merged"
# AD-20: Lab 1 owns 4100-4199, and each later slot takes the next hundred ports.
LAB_ID = re.compile(r"^lab-[1-9]\d*$")
NAME_FIELDS = ("lab_name", "dev_name", "validator_name")


def live_labs(records: Sequence[Record]) -> tuple[str, ...]:
    """The Lab ids that opened and did not close, in the order they opened."""
    closed = set(_labs_of(records, DESTROYED))
    return tuple(lab for lab in _labs_of(records, CREATED) if lab not in closed)


def closed_labs(records: Sequence[Record]) -> frozenset[str]:
    """The Lab ids that closed; a number is never reused, so a closed Lab stays closed."""
    return frozenset(_labs_of(records, DESTROYED))


def next_lab_id(records: Sequence[Record]) -> str:
    """The next free slot: one past every slot ever opened, because a number is never reused."""
    return f"lab-{max((_number(lab) for lab in _labs_of(records, CREATED)), default=0) + 1}"


def port_base(lab_id: str) -> int:
    """The Lab's first port: `4000 + 100·n`, so `lab-1` starts at 4100 (AD-20)."""
    return LAB_PORT_BASE + LAB_PORT_STEP * _number(lab_id)


def used_names(records: Sequence[Record]) -> tuple[str, ...]:
    """Every name an earlier Lab, Dev Agent or App Validator took, oldest first."""
    names: list[str] = []
    for record in records:
        if record.kind != CREATED:
            continue
        names += [name for field in NAME_FIELDS if isinstance(name := record.fields.get(field), str)]
    return tuple(names)


def lab_name_key(name: str) -> str:
    """A generated name as it compares: NFC, no format character or surrounding space, case-folded.

    A zero-width space or a right-to-left mark draws nothing, so it must not keep two names apart that
    look the same to the User (FR-37).
    """
    visible = "".join(ch for ch in name if unicodedata.category(ch) != "Cf")
    return unicodedata.normalize("NFC", visible).strip().casefold()


def lab_name_free(name: str, used: Iterable[str], reserved: Iterable[str] = ()) -> bool:
    """True when no earlier name or reserved name equals this one (FR-37).

    `reserved` holds what a Lab name must not shadow: the Term Set's display names, the fixed Agent ids
    and the Lab ids (`display_names.py` maps a name to one id, last one wins).
    """
    key = lab_name_key(name)
    return all(key != lab_name_key(other) for other in (*used, *reserved))


def lab_story_held(logs: Iterable[Sequence[Record]], lab_id: str) -> bool:
    """True when a Story's run still names this Lab and has not merged (`CF405`)."""
    return any(_run_lab(records) == lab_id for records in logs)


def _run_lab(records: Sequence[Record]) -> str | None:
    """The Lab a run still holds, or None once it merged.

    `lab_id` comes with `claimed`; the moves after it leave the field out, so the run keeps the last one
    it named.
    """
    lab: str | None = None
    state: str | None = None
    for record in records:
        if record.kind != STATE_CHANGED:
            continue
        state = record.fields.get("to")
        named = record.fields.get("lab_id")
        lab = named if isinstance(named, str) and named else lab
    return None if state == MERGED else lab


def _labs_of(records: Sequence[Record], kind: str) -> tuple[str, ...]:
    return tuple(
        lab for record in records if record.kind == kind and (lab := _lab_of_record(record)) is not None
    )


def _lab_of_record(record: Record) -> str | None:
    lab = record.fields.get("lab_id")
    return lab if isinstance(lab, str) and LAB_ID.fullmatch(lab) else None


def _number(lab_id: str) -> int:
    return int(lab_id.removeprefix("lab-"))
