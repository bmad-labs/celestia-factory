"""Test fakes for the reading use cases."""

from pathlib import Path


class FakeRecords:
    """A record store in memory: one list of records per path, answered oldest first."""

    def __init__(self, files: dict[str, list] | None = None) -> None:
        self.files = {path: list(records) for path, records in (files or {}).items()}
        self.queried: list[str] = []

    def records(self, path):
        self.queried.append(path)
        return list(self.files.get(path, []))

    def tail(self, path, count):
        self.queried.append(path)
        return self.files.get(path, [])[-count:] if count else []


class FakeTranscripts:
    """Transcripts in memory: one list of kept entries per session id."""

    def __init__(self, files: dict[str, list] | None = None) -> None:
        self.files = {session_id: list(entries) for session_id, entries in (files or {}).items()}
        self.sliced: list[str] = []

    def find(self, session_id):
        return Path(f"{session_id}.jsonl") if session_id in self.files else None

    def slice(self, session_id, windows):
        self.sliced.append(session_id)
        return tuple(self.files.get(session_id, ()))
