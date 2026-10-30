from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class StartFactoryRequest:
    blueprint_path: str

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> StartFactoryRequest:
        unknown = sorted(set(params) - {"blueprint_path"})
        if unknown:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"control.start: unknown field {', '.join(unknown)}")
        blueprint_path = params.get("blueprint_path")
        if not isinstance(blueprint_path, str) or not blueprint_path:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "control.start: blueprint_path must be a non-empty string"
            )
        return cls(blueprint_path)
