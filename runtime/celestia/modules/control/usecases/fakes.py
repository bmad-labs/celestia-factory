"""Test fakes for the control use cases."""

from celestia.utils.factory_error import FactoryError

PIN = "2.1.308"


class FakeClaude:
    """A Factory-owned install that reports `installed`, or nothing when it is None."""

    def __init__(self, installed=PIN):
        self.installed = installed

    def binary(self, pin):
        return f"/tools/claude/{pin}/claude"

    def version(self, pin):
        return self.installed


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
    """Records each command; `failures` lists errors the next commands raise."""

    def __init__(self):
        self.commands = []
        self.failures = []

    def execute(self, command):
        self.commands.append(command)
        if self.failures:
            raise self.failures.pop(0)


class FakePermissions:
    """Records each change as (folder, read_only)."""

    def __init__(self):
        self.changes = []

    def set_read_only(self, folder, read_only):
        self.changes.append((folder, read_only))
