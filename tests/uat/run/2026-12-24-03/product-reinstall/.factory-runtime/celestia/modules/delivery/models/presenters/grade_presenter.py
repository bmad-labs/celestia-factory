from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class GradePresenter:
    """`data` of one readiness grade: the tier, the checks that answered no, and the record."""

    grade: str
    failed_checks: tuple[str, ...]
    record_id: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "grade": self.grade,
            "failed_checks": list(self.failed_checks),
        }
