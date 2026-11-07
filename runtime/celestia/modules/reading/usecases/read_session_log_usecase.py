import json
from collections.abc import Iterable
from typing import Any

from celestia.modules.reading.models.presenters.transcript_slice_presenter import (
    SliceFile,
    TranscriptSlicePresenter,
)
from celestia.modules.reading.models.requests.session_log_request import SessionLogRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.transcript_repository import TranscriptRepository
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.transcript_slice import (
    WHOLE,
    Window,
    crosses_compaction,
    entry_count,
    run_windows,
)
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SESSIONS = "sessions"
SESSION_ID = "session_id"


class ReadSessionLogUseCase:
    """`agent.session-log`: cut one Agent's transcripts to a Story into slice files (FR-23, AD-5).

    Every session of the Agent gets one file, even when no turn falls inside the Story's windows: the
    Operations Director reads the answer as the complete set of sessions to review. A transcript Claude
    Code already deleted is skipped, because `sessions.jsonl` outlives it; when no session has one left,
    the call is `CF102` rather than an empty answer that looks like a Story with no work.

    Slices land in the runner home, `slices/<story-id>/`, beside `registry/` and `meter/`: never in
    `gate/state` and never in a worktree. The Operations Director may slice the App Validator's
    transcript, and `factory/state` is committed and pushed, so a holdout line in a committed slice would
    reach git history (AD-10).
    """

    def __init__(
        self, records: RecordRepository, transcripts: TranscriptRepository, home: FactoryHome
    ) -> None:
        self._records = records
        self._transcripts = transcripts
        self._home = home

    def execute(self, request: SessionLogRequest) -> TranscriptSlicePresenter:
        sessions = self._sessions(request)
        windows = self._windows(request)
        slices = tuple(
            slice_file
            for index, record in enumerate(sessions)
            if (slice_file := self._write(request, record, index, windows)) is not None
        )
        if not slices:
            raise FactoryError(
                ErrorCode.RECORD_UNKNOWN,
                f"{request.agent_id}: no transcript is kept for that query; Claude Code deletes one "
                "after 30 days and sessions.jsonl keeps only the session's name",
            )
        return TranscriptSlicePresenter(slices)

    def _sessions(self, request: SessionLogRequest) -> list[Record]:
        """The Agent's started sessions, oldest first; a resumed id answers once, at its newest record."""
        latest: dict[str, Record] = {}
        for record in self._session_records(request.agent_id):
            session_id = record.fields.get(SESSION_ID)
            if not isinstance(session_id, str):
                continue
            if request.session_id is not None and session_id != request.session_id:
                continue
            latest.pop(session_id, None)
            latest[session_id] = record
        if not latest:
            named = f" {request.session_id}" if request.session_id else ""
            raise FactoryError(
                ErrorCode.RECORD_UNKNOWN,
                f"{request.agent_id}: no session.started record for{named or ' that Agent'}",
            )
        return list(latest.values())

    def _session_records(self, agent_id: str) -> list[Record]:
        path = record_source(SESSIONS, agent_id=agent_id)
        assert path is not None
        return [record for record in self._records.records(path) if record.kind == "session.started"]

    def _windows(self, request: SessionLogRequest) -> tuple[Window, ...]:
        if request.story_id is None:
            return (WHOLE,)
        records = self._records.records(f"runs/{request.story_id}/state.jsonl")
        windows = run_windows(records)
        if not windows:
            raise FactoryError(
                ErrorCode.RECORD_UNKNOWN,
                f"{request.story_id}: no run-state windows yet, so no session log can be cut to it",
            )
        return windows

    def _write(
        self,
        request: SessionLogRequest,
        record: Record,
        index: int,
        windows: tuple[Window, ...],
    ) -> SliceFile | None:
        session_id = str(record.fields[SESSION_ID])
        if self._transcripts.find(session_id) is None:
            return None
        label = request.story_id or session_id
        folder = self._home.slices / label
        name = f"{request.agent_id}-{label}-{index}.jsonl"
        entries = self._transcripts.slice(session_id, windows)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / name
        path.write_text(_lines(entries), encoding="utf-8")
        return SliceFile(
            session_id=session_id,
            path=str(path),
            entries=entry_count(entries),
            compacted=crosses_compaction(entries),
        )


def _lines(entries: Iterable[dict[str, Any]]) -> str:
    """One JSON object per line; the fields a reader does not know are kept, never dropped."""
    return "".join(json.dumps(entry, separators=(",", ":")) + "\n" for entry in entries)
