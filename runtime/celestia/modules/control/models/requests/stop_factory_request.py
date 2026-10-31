from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class StopFactoryRequest:
    """`control.stop` takes no field."""

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> StopFactoryRequest:
        if params:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, f"control.stop: unknown field {', '.join(sorted(params))}"
            )
        return cls()
