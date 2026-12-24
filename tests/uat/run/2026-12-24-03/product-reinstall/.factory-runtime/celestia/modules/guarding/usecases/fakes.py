"""Test fakes for the hook guard use cases."""

from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class FakeRunner:
    """Answers `answer` (the response `result`), or raises `error`; records every call."""

    def __init__(self, answer: dict[str, Any] | None = None, error: FactoryError | None = None) -> None:
        self.answer = answer if answer is not None else {"status": "ok", "code": "CF000"}
        self.error = error
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def is_running(self) -> bool:
        return self.error is None

    def call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((method, params))
        if self.error is not None:
            raise self.error
        return self.answer


class FakeSpool:
    def __init__(self, error: OSError | None = None) -> None:
        self.reports: list[dict[str, Any]] = []
        self.error = error

    def append(self, report: dict[str, Any]) -> None:
        if self.error is not None:
            raise self.error
        self.reports.append(report)

    def drain(self) -> list[dict[str, Any]]:
        reports, self.reports = self.reports, []
        return reports


class FakeRegistry:
    def __init__(self, sessions=()) -> None:
        self.registered = list(sessions)

    def sessions(self):
        return self.registered


RUNNER_DOWN = FactoryError(ErrorCode.RUNNER_UNAVAILABLE, "The Factory runner did not answer")
