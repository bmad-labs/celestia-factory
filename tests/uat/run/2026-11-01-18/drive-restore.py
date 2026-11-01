"""Drive the real `CompactSessionUseCase` with a clock the case controls (TC-2.5-09).

The stores, the use case and the health file are the product's own; only the clock and the wake bus are
stand-ins, so the 5-minute restore window is observable in a second. The wake path itself is proven by
TC-2.5-04 on the real runner.

Usage: python3 drive-restore.py <evidence.jsonl> <session id>
"""

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

RUNTIME = "/tmp/cfuat-25/runtime"
sys.path.insert(0, RUNTIME)

from celestia.modules.sessions.models.presenters.wake_presenter import WakePresenter
from celestia.modules.sessions.models.requests.compact_session_request import CompactSessionRequest
from celestia.modules.sessions.usecases.compact_session_usecase import CompactSessionUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.types.awake_duration import AwakeDuration
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.files.repositories.file_meter_repository import FileMeterRepository
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_compaction_state_repository import (
    JsonCompactionStateRepository,
)
from celestia.shared.files.repositories.json_health_problem_repository import (
    JsonHealthProblemRepository,
)
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

HOME = FactoryHome(Path("/tmp/cfuat-25/home"))


class Clock:
    """The product's clock, with the one value a case moves."""

    def __init__(self):
        self.at = datetime.now(UTC)

    def now(self):
        return self.at

    def advance(self, seconds):
        self.at += timedelta(seconds=seconds)

    def awake_since(self, moment):
        return AwakeDuration(max(0.0, (self.at - moment).total_seconds()))


class RecordingBus:
    """The real command, recorded; a landed rung would answer the step it sent."""

    def __init__(self, sink: Path):
        self.sink = sink

    def execute(self, command):
        with self.sink.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"agent_id": command.agent_id, "message": command.message}) + "\n")
        return WakePresenter(command.agent_id, "w-1", "bell")


class NoMessaging:
    def send_line(self, socket_path, line, token=None):
        raise AssertionError("no session has a messaging socket here")


class NoTmux:
    def last_client_activity(self):
        return None

    def pane_in_mode(self, window_id):
        return False

    def prompt_text(self, window_id):
        return "❯ "

    def send_keys(self, window_id, text):
        raise AssertionError("no compaction is typed here")


def main() -> int:
    evidence, session_id = Path(sys.argv[1]), sys.argv[2]
    evidence.parent.mkdir(parents=True, exist_ok=True)
    if evidence.exists():
        evidence.unlink()
    clock = Clock()
    states = JsonCompactionStateRepository(HOME.meter)
    health = JsonHealthProblemRepository(HOME.health_file)
    journal = FileWriteJournal(HOME.write_journal)
    target = CompactSessionUseCase(
        JsonRegistryRepository(HOME.sessions_file),
        FileMeterRepository(HOME.meter),
        states,
        records=JsonlRecordRepository(HOME.factory_root, journal, JsonschemaValidator()),
        snapshots=JsonSnapshotRepository(HOME.factory_root, journal),
        health=health,
        bus=RecordingBus(evidence),
        messaging=NoMessaging(),
        tmux=NoTmux(),
        clock=clock,
    )
    report = []
    for step in (0, 301, 301):
        clock.advance(step)
        target.execute(CompactSessionRequest())
        report.append({"problems": [problem.key for problem in health.problems()]})
    result = {"ticks": report, "state": states.read(session_id).to_document()}
    evidence.with_suffix(".json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
