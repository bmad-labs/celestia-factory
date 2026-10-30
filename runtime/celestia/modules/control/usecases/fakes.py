"""Test fakes for the control use cases."""

from celestia.utils.factory_error import FactoryError

PIN = "2.1.308"


class FakeClaude:
    """A Factory-owned install that reports `installed`, or nothing when it is None; `claude agents`
    lists `agents`."""

    def __init__(self, installed=PIN, agents=()):
        self.installed = installed
        self.listed = list(agents)

    def binary(self, pin):
        return f"/tools/claude/{pin}/claude"

    def version(self, pin):
        return self.installed

    def agents(self, pin):
        return self.listed


class FakeConfig:
    """Loads `config`, or raises `error` when it is set."""

    def __init__(self, config=None, error: FactoryError | None = None):
        self.config = config
        self.error = error

    def load(self):
        if self.error is not None:
            raise self.error
        return self.config


class FakeBlueprints:
    """Blueprint folders by path; a path not listed is not a folder."""

    def __init__(self, folders):
        self.folders = folders

    def files(self, blueprint):
        return self.folders.get(blueprint)


class FakeBus:
    """Records each command; `failures` lists errors the next commands raise, None for one that passes.
    A launch answers its agent id as the display name."""

    def __init__(self):
        self.commands = []
        self.failures = []

    def execute(self, command):
        self.commands.append(command)
        failure = self.failures.pop(0) if self.failures else None
        if failure is not None:
            raise failure
        return getattr(command, "agent_id", None)


class FakeRegistry:
    def __init__(self, sessions=()):
        self.registered = list(sessions)

    def sessions(self):
        return self.registered


class FakePermissions:
    """Records each change as (folder, read_only)."""

    def __init__(self):
        self.changes = []

    def set_read_only(self, folder, read_only):
        self.changes.append((folder, read_only))


class FakeLocks:
    def __init__(self, held=()):
        self.held = set(held)

    def is_held(self, session_id):
        return session_id in self.held


class FakeClaudeConfig:
    """Records trusted folder lists; `transcripts` holds the session ids with a transcript."""

    def __init__(self, transcripts=()):
        self.transcripts = set(transcripts)
        self.trusted = []

    def trust(self, folders):
        self.trusted.append(list(folders))

    def has_transcript(self, folder, session_id):
        return session_id in self.transcripts


class FakeCliShim:
    def __init__(self):
        self.installed = 0

    def install(self):
        self.installed += 1
