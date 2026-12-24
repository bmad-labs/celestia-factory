from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class ResumeFactoryRequest:
    """`control.resume` takes no field."""

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> ResumeFactoryRequest:
        if params:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, f"control.resume: unknown field {', '.join(sorted(params))}"
            )
        return cls()
