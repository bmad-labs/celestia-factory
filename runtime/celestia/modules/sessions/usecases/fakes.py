"""Test fakes for the sessions use cases."""

from celestia.shared.domain.entities.session import Session
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class FakeRegistry:
    """Registry entries in memory; `save` replaces the entry of its Agent, as the file store does."""

    def __init__(self, sessions=()):
        self.registered = list(sessions)
        self.saved = []

    def sessions(self):
        return list(self.registered)

    def save(self, session: Session):
        self.saved.append(session)
        self.registered = [entry for entry in self.registered if entry.agent_id != session.agent_id] + [
            session
        ]


class FakeClaudeCli:
    """`agents` lists `listed`, or raises `error` while it is set."""

    def __init__(self, listed=(), error: Exception | None = None):
        self.listed = list(listed)
        self.error = error
        self.calls = 0

    def agents(self, pin):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return list(self.listed)


class FakeTmux:
    """`windows` lists `listed`, or raises `error` while it is set; `killed` collects each killed window.

    `activity`, `mode` and `prompt` hold what the `send-keys` gate reads, and `keys` every typed line.
    """

    def __init__(
        self,
        windows=(),
        error: FactoryError | None = None,
        activity=None,
        mode: bool = False,
        prompt: str = "❯ ",
    ):
        self.listed = list(windows)
        self.error = error
        self.calls = 0
        self.killed = []
        self.activity = activity
        self.mode = mode
        self.prompt = prompt
        self.keys = []

    def windows(self):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return list(self.listed)

    def kill_window(self, window_id):
        self.killed.append(window_id)

    def last_client_activity(self):
        return self.activity

    def pane_in_mode(self, window_id):
        return self.mode

    def prompt_text(self, window_id):
        return self.prompt

    def send_keys(self, window_id, text):
        self.keys.append((window_id, text))


class FakeClaudeConfig:
    """`transcripts` holds the session ids whose `--resume` can load a transcript."""

    def __init__(self, transcripts=()):
        self.transcripts = set(transcripts)

    def has_transcript(self, folder, session_id):
        return session_id in self.transcripts


class FakeRecords:
    """`JsonlRecordRepository`'s request-id contract: a repeat with the same fields returns the first
    record, and different fields raise `CF104`."""

    def __init__(self):
        self.appended = []
        self._first = {}

    def append(self, path, record):
        first = self._first.get((path, record.request_id))
        if first is not None:
            if first.same_content(record):
                return first
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"{path}: request id {record.request_id} was used with different input; use a new request id",
            )
        self._first[(path, record.request_id)] = record
        self.appended.append((path, record))
        return record

    def tail(self, path, count):
        return []

    def records(self, path):
        return [record for saved_path, record in self.appended if saved_path == path]

    def find_by_request_id(self, path, request_id):
        return None


class FakeHealth:
    """`messages` holds the open problems by key."""

    def __init__(self):
        self.messages = {}

    def problems(self):
        return []

    def add(self, key, message, now):
        self.messages[key] = message

    def remove(self, key):
        self.messages.pop(key, None)
