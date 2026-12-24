"""Test fakes for the sessions use cases."""

from fnmatch import fnmatch

from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.entities.shutdown import Shutdown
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

    def remove(self, agent_id: str):
        self.registered = [entry for entry in self.registered if entry.agent_id != agent_id]


class FakeStops:
    """`registry/stop.json` in memory; `read` answers the last saved record."""

    def __init__(self, shutdown: Shutdown | None = None):
        self.shutdown = shutdown
        self.saves = []
        self.cleared = 0

    def read(self):
        return self.shutdown

    def save(self, shutdown):
        self.saves.append(shutdown)
        self.shutdown = shutdown

    def clear(self):
        self.cleared += 1
        self.shutdown = None


class FakeProcess:
    """Records each signal and answers `children_of`; `error` is raised instead while it is set.

    `commands` maps a pid to its command line: a pid outside it reads as gone. `ages` maps a pid to
    its elapsed seconds, so a child with no entry answers no age.
    """

    def __init__(self, children_of=None, error: Exception | None = None, commands=None, ages=None):
        self.children_of = children_of or {}
        self.error = error
        self.commands = dict(commands or {})
        self.ages = dict(ages or {})
        self.terminated = []
        self.killed = []

    def pid_alive(self, pid):
        return None if self.error is not None else pid in self.commands

    def rss_mb(self, pid):
        return 128 if pid in self.commands else None

    def command_of(self, pid):
        return self.commands.get(pid)

    def age_seconds(self, pid):
        return None if self.error is not None else self.ages.get(pid)

    def terminate(self, pid):
        if self.error is not None:
            raise self.error
        self.terminated.append(pid)

    def kill(self, pid):
        if self.error is not None:
            raise self.error
        self.killed.append(pid)

    def children(self, pid):
        if self.error is not None:
            raise self.error
        return list(self.children_of.get(pid, ()))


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

    `gone` holds the windows that are already closed, so `kill_window` answers False for them, and
    `kill_error` is raised instead while it is set. `activity`, `mode` and `prompt` hold what the
    `send-keys` gate reads, and `keys` every typed line.
    """

    def __init__(
        self,
        windows=(),
        error: FactoryError | None = None,
        activity=None,
        mode: bool = False,
        prompt: str = "❯ ",
        gone=(),
        kill_error: Exception | None = None,
        tail: str = "Error: the session ended\n",
        placeholder_panes=(),
        print_error: Exception | None = None,
        session_panes=(),
    ):
        self.listed = list(windows)
        self.error = error
        self.calls = 0
        self.killed = []
        self.activity = activity
        self.mode = mode
        self.prompt = prompt
        self.gone = set(gone)
        self.kill_error = kill_error
        self.tail = tail
        self.placeholder_panes = tuple(placeholder_panes)
        self.session_panes = tuple(session_panes)
        self.print_error = print_error
        self.printed: list[tuple[str, str, str]] = []
        self.closed: list[tuple[str, str]] = []
        self.tails: list[str] = []
        self.ended = 0
        self.enters = 0
        self.typed: list[tuple[str, str]] = []
        self.clears = 0
        self.keys_pressed: list[tuple[str, str]] = []

    def windows(self):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return list(self.listed)

    def clear_line(self, window_id):
        self.clears += 1
        self.prompt = "❯ "

    def type_text(self, window_id, text):
        self.typed.append((window_id, text))

    def press_key(self, window_id, key):
        self.keys_pressed.append((window_id, key))

    def press_enter(self, window_id):
        self.enters += 1

    def end_session(self):
        self.ended += 1
        return True

    def kill_window(self, window_id):
        if self.kill_error is not None:
            raise self.kill_error
        self.killed.append(window_id)
        return window_id not in self.gone

    def placeholders(self):
        return self.placeholder_panes

    def panes_with_sessions(self):
        return self.session_panes

    def close_session_pane(self, window_id, session_id, pid=None):
        if self.kill_error is not None:
            raise self.kill_error
        if window_id in self.gone:
            return False
        self.closed.append((window_id, session_id))
        return True

    def print_pane_end(self, window_id, session_id, line, pid=None):
        if self.print_error is not None:
            raise self.print_error
        if window_id in self.gone:
            return False
        self.printed.append((window_id, session_id, line))
        return True

    def last_client_activity(self):
        return self.activity

    def pane_in_mode(self, window_id):
        return self.mode

    def prompt_text(self, window_id):
        return self.prompt

    def pane_tail(self, window_id):
        self.tails.append(window_id)
        return self.tail


class FakeClaudeConfig:
    """`transcripts` holds the session ids whose `--resume` can load a transcript."""

    def __init__(self, transcripts=()):
        self.transcripts = set(transcripts)

    def has_transcript(self, folder, session_id):
        return session_id in self.transcripts


class FakeRecords:
    """`JsonlRecordRepository`'s request-id contract: a repeat with the same fields returns the first
    record, and different fields raise `CF104`."""

    def __init__(self, error: Exception | None = None):
        self.appended = []
        self._first = {}
        self.error = error

    def append(self, path, record):
        if self.error is not None:
            raise self.error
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

    def log_paths(self, pattern):
        return tuple(dict.fromkeys(path for path, _ in self.appended if fnmatch(path, pattern)))

    def find_by_request_id(self, path, request_id):
        return self._first.get((path, request_id))


class FakeEpicRestarts:
    """`registry/epic-restart.json` in memory; `saves` holds each list written, oldest first."""

    def __init__(self, asks=(), error: Exception | None = None):
        self.asks = list(asks)
        self.saves = []
        self.error = error

    def read(self):
        if self.error is not None:
            raise self.error
        return tuple(self.asks)

    def save(self, asks):
        if self.error is not None:
            raise self.error
        self.saves.append(tuple(asks))
        self.asks = list(asks)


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


class FakeCompactionStates:
    """`meter/<session_id>.state.json` in memory; `saves` holds each state written, oldest first."""

    def __init__(self, states=()):
        self.states = {state.session_id: state for state in states}
        self.saves = []

    def read(self, session_id):
        return self.states.get(session_id)

    def save(self, state):
        self.saves.append(state)
        self.states[state.session_id] = state
