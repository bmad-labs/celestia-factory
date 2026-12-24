from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from celestia.shared.domain.types.smoke_check import SmokeResult


@dataclass(frozen=True)
class SmokeReport:
    """One smoke run of one pinned version: every check it reached, the evidence it logged, and where.

    `results` stops at the first failure, so the checks after it did not run.
    """

    pin: str
    results: tuple[SmokeResult, ...]
    evidence: Mapping[str, Any]
    log: str
    scratch: str
    started: datetime

    @property
    def passed(self) -> bool:
        return bool(self.results) and all(result.passed for result in self.results)

    @property
    def failure(self) -> SmokeResult | None:
        return next((result for result in self.results if not result.passed), None)

    def to_data(self) -> dict[str, Any]:
        return {
            "pin": self.pin,
            "passed": self.passed,
            "checks": [
                {"id": result.check.id, "title": result.check.title, "passed": result.passed}
                for result in self.results
            ],
            "failed_check": self.failure.check.id if self.failure is not None else None,
            "evidence": dict(self.evidence),
            "log": self.log,
            "scratch": self.scratch,
            "started": self.started.isoformat(),
        }
