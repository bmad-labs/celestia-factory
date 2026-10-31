"""Test fakes for the control use cases."""

from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.utils.factory_error import FactoryError

DEPLOYED_SHA = "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978"
NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)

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


class FakePower:
    """Records each hold and release; `battery` answers the source, and `error` is raised instead."""

    def __init__(self, battery: bool = False, error: FactoryError | None = None):
        self.battery = battery
        self.error = error
        self.held = []
        self.released = 0

    def hold_awake(self, pid):
        if self.error is not None:
            raise self.error
        self.held.append(pid)

    def release_awake(self):
        if self.error is not None:
            raise self.error
        self.released += 1

    def on_battery(self):
        if self.error is not None:
            raise self.error
        return self.battery


class FakeSnapshots:
    """Snapshot documents by name; `error` makes `read` raise while it is set."""

    def __init__(self, documents=None, error: Exception | None = None):
        self.documents = dict(documents or {})
        self.error = error
        self.reads = []

    def read(self, name):
        self.reads.append(name)
        if self.error is not None:
            raise self.error
        return self.documents.get(name)

    def replace(self, name, document):
        self.documents[name] = dict(document)


class FakeHealth:
    """The open problems by key, as the health file holds them."""

    def __init__(self):
        self.open = {}
        self.added = []
        self.removed = []

    def problems(self):
        return list(self.open.values())

    def add(self, key, message, now):
        self.added.append(key)
        self.open[key] = HealthProblem(key, message, now)

    def remove(self, key):
        self.removed.append(key)
        self.open.pop(key, None)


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


class FakeDeployRuntime:
    """The deploy a start runs first: `deployed` is its answer, or `error` is raised instead of one."""

    def __init__(self, deployed=None, error: FactoryError | None = None):
        self.deployed = deployed or RuntimeDeploy(DEPLOYED_SHA, "d" * 64, NOW, Path("/rt"))
        self.error = error
        self.executed = 0
        self.started = 0

    def execute(self):
        self.executed += 1
        if self.error is not None:
            raise self.error
        return self.deployed

    def execute_for_start(self):
        self.started += 1
        if self.error is not None:
            raise self.error
        return self.deployed
