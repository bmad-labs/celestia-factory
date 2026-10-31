"""Test fakes for the observing use cases."""

from typing import Any


class FakeRecords:
    """Keeps every append in memory; `error` makes every append raise it."""

    def __init__(self, error: Exception | None = None) -> None:
        self.appended: list[tuple[str, Any]] = []
        self.error = error

    def append(self, path: str, record):
        if self.error is not None:
            raise self.error
        self.appended.append((path, record))
        return record

    def tail(self, path: str, count: int):
        return []

    def find_by_request_id(self, path: str, request_id: str):
        return None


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
