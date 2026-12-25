"""FR-17, AD-26: the record logs the obligation projection reads, loaded once per caller.

`record_globs` names the files, so the generated catalog stays the one path truth. The sweep and the
turn check read the same twelve families; one copy here keeps them from drifting (D-19-1).
"""

import logging
from collections.abc import Sequence
from pathlib import PurePosixPath

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.health_digest import HEALTH_ITEM
from celestia.shared.domain.rules.inbox import ACKED, ITEM, NOTICE
from celestia.shared.domain.rules.record_files import record_globs
from celestia.utils.factory_error import FactoryError

# Item rows and turn records name their owner's folder; the run rows come from the Story files. The PO's
# `session.started` records open the `plan:` row, so they are read every loop.
AGENT_LOGS = ("inbox", "turns", "sessions")
STORY_LOGS = ("run-state", "holdouts")
FACTORY_LOGS = ("pushes", "escalations", "obligations", "decisions", "labs")
# Read only when some acked item may still wait for an outcome (the sweep's own guard).
OUTCOME_LOGS = ("requests", "help", "channel")

logger = logging.getLogger(__name__)


def read_obligation_logs(records: RecordRepository) -> tuple[dict[str, list[Record]], bool]:
    """Every record the projection reads, by path relative to `.factory/`, and whether every file read.

    A file that does not read is `[]`, so its rows are absent without being settled.
    """
    logs: dict[str, list[Record]] = {}
    read = [_add(records, name, logs) for name in (*AGENT_LOGS, *STORY_LOGS, *FACTORY_LOGS)]
    if _needs_outcomes(logs):
        read += [_add(records, name, logs) for name in OUTCOME_LOGS]
    return logs, all(read)


def _add(records: RecordRepository, name: str, logs: dict[str, list[Record]]) -> bool:
    """Read every file of one log into `logs`; False when a file did not list or read."""
    complete = True
    for pattern in record_globs(name):
        try:
            paths = records.log_paths(pattern)
        except (FactoryError, OSError, KeyError, ValueError) as error:
            logger.warning("%s did not list: %s", pattern, error)
            complete = False
            continue
        for path in paths:
            try:
                logs[path] = records.records(path)
            except (FactoryError, OSError, KeyError, ValueError) as error:
                logger.warning("%s did not read: %s", path, error)
                logs[path] = []
                complete = False
    return complete


def _needs_outcomes(logs: dict[str, Sequence[Record]]) -> bool:
    """True when some item has an ack and may still need an outcome, so the outcome logs are read."""
    for path, records in logs.items():
        if PurePosixPath(path).name != "inbox.jsonl":
            continue
        acked = {
            item_id
            for record in records
            if record.kind == ACKED
            for item_id in record.fields.get("items", ())
            if isinstance(item_id, str)
        }
        for record in records:
            if record.kind != ITEM or record.id not in acked:
                continue
            if record.fields.get("item") not in (NOTICE, HEALTH_ITEM):
                return True
    return False
