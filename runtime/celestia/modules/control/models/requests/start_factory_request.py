from dataclasses import dataclass
from pathlib import Path
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class StartFactoryRequest:
    """`control.start`: the User's Blueprint and, when it sits in the repo, its path below the root.

    The Agents read `work/staging`, so a path outside the repo names a Blueprint they can never read.
    """

    blueprint_path: Path
    blueprint_relative_path: Path | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> StartFactoryRequest:
        unknown = sorted(set(params) - {"blueprint_path", "blueprint_relative_path"})
        if unknown:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"control.start: unknown field {', '.join(unknown)}")
        blueprint_path = params.get("blueprint_path")
        if not isinstance(blueprint_path, str) or not blueprint_path:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "control.start: blueprint_path must be a non-empty string"
            )
        # The runner's working folder is not the User's, so a relative path names nothing.
        if not Path(blueprint_path).is_absolute():
            raise FactoryError(
                ErrorCode.INPUT_INVALID, f"control.start: blueprint_path {blueprint_path} must be absolute"
            )
        relative = params.get("blueprint_relative_path")
        if relative is not None:
            relative = _relative_path(relative)
        return cls(Path(blueprint_path), relative)


def _relative_path(value: Any) -> Path:
    """The Blueprint's path below the repo root; `..` would leave `staging`, so it is refused."""
    if not isinstance(value, str) or not value:
        raise FactoryError(
            ErrorCode.INPUT_INVALID, "control.start: blueprint_relative_path must be a non-empty string"
        )
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise FactoryError(
            ErrorCode.INPUT_INVALID,
            f"control.start: blueprint_relative_path {value} must be a path below the repo root",
        )
    return path
