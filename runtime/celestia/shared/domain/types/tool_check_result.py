from dataclasses import dataclass

from celestia.shared.domain.types.tool_requirement import ToolRequirement
from celestia.shared.domain.types.version import Version


@dataclass(frozen=True)
class ToolCheckResult:
    requirement: ToolRequirement
    found: bool
    found_version: Version | None
    passed: bool
