# /// script
# requires-python = ">=3.14"
# dependencies = ["jsonschema==4.26.0"]
# ///
"""`celestia-statusline`: the cost meter every Agent session shows (AD-13, 05-claude-code-integration).

Claude Code runs it every 30 s with the session's status JSON on stdin. It writes
`~/.celestia/<repo>/meter/<session_id>.json` atomically, then prints the visible line. It never
raises: anything it cannot read prints `—` and writes nothing, and a failed write still prints the
line, so a broken meter never breaks the view.
"""

import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import TextIO

# Run as a script, Python puts only apps/ on sys.path; the package root is two levels up.
RUNTIME = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RUNTIME))

from celestia.modules.metering.models.presenters.status_line_presenter import StatusLinePresenter
from celestia.modules.metering.models.requests.write_meter_reading_request import (
    WriteMeterReadingRequest,
)
from celestia.modules.metering.usecases.write_meter_reading_usecase import WriteMeterReadingUseCase
from celestia.shared.api.impl.claude_transcript_api import ClaudeTranscriptApi
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.files.repositories.file_meter_repository import FileMeterRepository
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

# Claude Code sends a small object; a larger line is not a status-line document.
MAX_INPUT_BYTES = 1024 * 1024


def main(
    environment: Mapping[str, str] | None = None,
    source: TextIO | None = None,
    sink: TextIO | None = None,
) -> int:
    environment = os.environ if environment is None else environment
    source = sys.stdin if source is None else source
    sink = sys.stdout if sink is None else sink
    presenter = StatusLinePresenter.blank()
    try:
        presenter = _write_reading(environment, source)
    except Exception:  # noqa: BLE001 -- a status line that raises breaks the User's view
        presenter = StatusLinePresenter.blank()
    print(presenter.line, file=sink)
    return 0


def _write_reading(environment: Mapping[str, str], source: TextIO) -> StatusLinePresenter:
    home = FactoryHome(Path(environment["FACTORY_HOME"]))
    use_case = WriteMeterReadingUseCase(
        FileMeterRepository(home.meter),
        JsonRegistryRepository(home.sessions_file),
        JsonlRecordRepository(home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()),
        ClaudeTranscriptApi(),
    )
    return use_case.execute(WriteMeterReadingRequest.from_text(source.read(MAX_INPUT_BYTES)))


if __name__ == "__main__":
    sys.exit(main())
