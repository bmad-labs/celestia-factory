"""Test fakes for the control use cases."""

from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.rules.skill_check import ProductSkills, SkillNeed
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.shared.domain.types.smoke_check import CHECKS, SmokeResult
from celestia.shared.domain.types.smoke_report import SmokeReport
from celestia.utils.error_codes import ErrorCode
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


class FakePrepareClaudeCode:
    """Answers the pin, or raises `error` when the install or the smoke test refused."""

    def __init__(self, pin=PIN, error: FactoryError | None = None):
        self.pin = pin
        self.error = error
        self.calls = 0

    def execute(self, request):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.pin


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
        # A launch answers the display name its sender generated, or the fixed id.
        return getattr(command, "display_name", None) or getattr(command, "agent_id", None)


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
    def __init__(self, held=(), error: Exception | None = None):
        self.held = set(held)
        self.error = error

    def is_held(self, session_id):
        if self.error is not None:
            raise self.error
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

    def __init__(self, remove_error: Exception | None = None):
        self.open = {}
        self.added = []
        self.removed = []
        self.remove_error = remove_error

    def problems(self):
        return list(self.open.values())

    def add(self, key, message, now):
        self.added.append(key)
        since = self.open[key].since if key in self.open else now
        self.open[key] = HealthProblem(key, message, since)

    def remove(self, key):
        if self.remove_error is not None:
            raise self.remove_error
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


class FakeClaudeInstall:
    """Reports the pins it holds as installed; a pin in `failures` fails its npm install."""

    def __init__(self, installed=(PIN,), failures=()):
        self.pins = set(installed)
        self.failures = set(failures)
        self.installs: list[str] = []
        self.pruned: list[str] = []

    def binary(self, pin):
        return f"/tools/claude/{pin}/claude"

    def installed(self, pin):
        return pin in self.pins

    def install(self, pin):
        self.installs.append(pin)
        if pin in self.failures:
            raise FactoryError(ErrorCode.CLAUDE_VERSION_MISMATCH, f"npm did not install Claude Code {pin}")
        self.pins.add(pin)
        return self.binary(pin)

    def prune(self, pin):
        self.pruned.append(pin)


class FakeSmokeTest:
    """Passes every pin in `passed`; `failing` names the one check a run stops at, or None to pass.

    `runs` records each pin it was asked to prove, so a test can pin "a passed pin costs nothing".
    """

    def __init__(self, passed=(), failing=None, detail="no answer"):
        self.passed_pins = set(passed)
        self.failing = failing
        self.detail = detail
        self.runs: list[str] = []

    def passed(self, pin):
        return pin in self.passed_pins

    def run(self, pin):
        self.runs.append(pin)
        results = []
        for check in CHECKS:
            if check is self.failing:
                results.append(SmokeResult(check, False, self.detail))
                break
            results.append(SmokeResult(check, True, "ok"))
        if self.failing is None:
            self.passed_pins.add(pin)
        return SmokeReport(
            pin=pin,
            results=tuple(results),
            evidence={},
            log=f"/tools/claude/{pin}/smoke-test.jsonl",
            scratch="/tmp/celestia-smoke-x",
            started=NOW,
        )


class FakeRecords:
    """A record store in memory: one list of records per path, answered oldest first."""

    def __init__(self, files=None, error: Exception | None = None):
        self.files = {path: list(records) for path, records in (files or {}).items()}
        self.appended = []
        self.error = error

    def records(self, path):
        return list(self.files.get(path, []))

    def append(self, path, record):
        """Write one record; a repeated request id returns the first or raises `CF104` (real contract)."""
        if self.error is not None:
            raise self.error
        first = next(
            (entry for entry in self.files.get(path, []) if entry.request_id == record.request_id), None
        )
        if first is not None:
            if first.same_content(record):
                return first
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"{path}: request id {record.request_id} was used with different input; use a new request id",
            )
        self.files.setdefault(path, []).append(record)
        self.appended.append((path, record))
        return record


class FakeSkills:
    """The Role skills a product holds and the skills it has; `products` records each product read."""

    def __init__(
        self,
        found: ProductSkills | None = None,
        present: Iterable[str] | None = None,
        error: Exception | None = None,
        found_by_product: dict[Path, ProductSkills] | None = None,
        present_by_product: dict[Path, set[str]] | None = None,
    ):
        self.found = (
            found
            if found is not None
            else ProductSkills(("factory-po",), (SkillNeed("factory-po", "bmad-spec"),))
        )
        self.present = set(present) if present is not None else {"bmad-spec"}
        self.error = error
        self.found_by_product = dict(found_by_product or {})
        self.present_by_product = dict(present_by_product or {})
        self.products: list[Path] = []

    def read(self, product):
        self.products.append(product)
        if self.error is not None:
            raise self.error
        return self.found_by_product.get(product, self.found)

    def exists(self, product, name):
        return name in self.present_by_product.get(product, self.present)


class FakeLoadAppEnv:
    """Counts the start's secrets load; raises `error` when a key the keychain lacks refused it."""

    def __init__(self, error: FactoryError | None = None):
        self.error = error
        self.calls = 0

    def execute(self):
        self.calls += 1
        if self.error is not None:
            raise self.error


class FakeKeychain:
    """The keychain items the test gives, by `(service, account)`; `reads` records each pair asked for."""

    def __init__(self, items=None, error: FactoryError | None = None):
        self.items = dict(items or {})
        self.error = error
        self.reads: list[tuple[str, str]] = []

    def read(self, service, account):
        self.reads.append((service, account))
        if self.error is not None:
            raise self.error
        return self.items.get((service, account))


class FakeAppEnv:
    """`secrets/app.env` in memory: the last values written, and how many times it was cleared."""

    def __init__(self):
        self.written: list[dict[str, str]] = []
        self.clears = 0

    def write(self, values):
        self.written.append(dict(values))

    def clear(self):
        self.clears += 1
