from dataclasses import dataclass
from pathlib import Path
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class StartFactoryRequest:
    """`control.start`: the User's product checkout and, when the User named one, a Blueprint path.

    The Blueprint path and its path below the repo root replace the `[layout]` planning folder as the base
    of the default part globs, for this start's Blueprint check only. `product_path` is the checkout root;
    without it the root comes from the Blueprint path. The Agents read `work/staging`, so a Blueprint
    path outside the repo names a Blueprint they can never read.
    """

    blueprint_path: Path | None = None
    blueprint_relative_path: Path | None = None
    product_path: Path | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> StartFactoryRequest:
        unknown = sorted(set(params) - {"blueprint_path", "blueprint_relative_path", "product_path"})
        if unknown:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"control.start: unknown field {', '.join(unknown)}")
        blueprint_path = _absolute(params, "blueprint_path")
        product_path = _absolute(params, "product_path")
        if blueprint_path is None and product_path is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "control.start: product_path or blueprint_path is required"
            )
        relative = params.get("blueprint_relative_path")
        if relative is not None and blueprint_path is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "control.start: blueprint_relative_path needs blueprint_path"
            )
        if relative is not None:
            relative = _relative_path(relative)
        return cls(blueprint_path, relative, product_path)


def _absolute(params: dict[str, Any], name: str) -> Path | None:
    """An absolute path field; the runner's working folder is not the User's, so a relative path names
    nothing."""
    value = params.get(name)
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"control.start: {name} must be a non-empty string")
    if not Path(value).is_absolute():
        raise FactoryError(ErrorCode.INPUT_INVALID, f"control.start: {name} {value} must be absolute")
    return Path(value)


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
