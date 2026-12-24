from dataclasses import dataclass


@dataclass(frozen=True)
class ToolRequirement:
    name: str
    minimum_version: str | None
    brew_install_line: str
