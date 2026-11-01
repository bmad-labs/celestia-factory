"""Test fakes for the observing use cases."""

from types import SimpleNamespace
from typing import Any

from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.utils.factory_error import FactoryError


class FakeRecords:
    """Keeps every append in memory; `error` makes every append raise it."""

    def __init__(self, error: Exception | None = None) -> None:
        self.appended: list[tuple[str, Any]] = []
        self.error = error
        self.paths: dict[str, list[Any]] = {}

    def append(self, path: str, record):
        if self.error is not None:
            raise self.error
        self.appended.append((path, record))
        self.paths.setdefault(path, []).append(record)
        return record

    def tail(self, path: str, count: int):
        return self.paths.get(path, [])[-count:]

    def records(self, path: str):
        return list(self.paths.get(path, []))

    def find_by_request_id(self, path: str, request_id: str):
        return None


class FakeConfig:
    """A config that loads to `term_set`, or raises `error` instead of loading."""

    def __init__(self, term_set=None, error: FactoryError | None = None) -> None:
        self.term_set = term_set
        self.error = error

    def load(self):
        if self.error is not None:
            raise self.error
        return SimpleNamespace(term_set=self.term_set)


class FakeHealth:
    """The open problems by key, as `registry/health.json` holds them."""

    def __init__(self) -> None:
        self.open: dict[str, HealthProblem] = {}

    def problems(self):
        return list(self.open.values())

    def add(self, key: str, message: str, now) -> None:
        self.open[key] = HealthProblem(key, message, now)

    def remove(self, key: str) -> None:
        self.open.pop(key, None)


class FakeSpool:
    def __init__(self, reports: list[dict[str, Any]] | None = None) -> None:
        self.reports = list(reports or [])
        self.drained = 0

    def append(self, report: dict[str, Any]) -> None:
        self.reports.append(report)

    def drain(self) -> list[dict[str, Any]]:
        self.drained += 1
        reports, self.reports = self.reports, []
        return reports


def alert_params(**changes) -> dict[str, Any]:
    params = {
        "rule": "protected-path",
        "agent_id": "review-lead",
        "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
        "tool": "Write",
        "target": ".github/workflows/ci.yml",
        "request_id": "a" * 32,
    }
    return params | changes
