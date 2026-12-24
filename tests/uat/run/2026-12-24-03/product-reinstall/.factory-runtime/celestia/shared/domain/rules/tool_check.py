from celestia.shared.domain.types.tool_check_result import ToolCheckResult
from celestia.shared.domain.types.tool_requirement import ToolRequirement
from celestia.shared.domain.types.version import Version


def check_tool(requirement: ToolRequirement, version_output: str | None) -> ToolCheckResult:
    """Judge one tool from its version output; None means the tool is not on PATH."""
    if version_output is None:
        return ToolCheckResult(requirement, found=False, found_version=None, passed=False)
    found_version = Version.parse(version_output)
    if requirement.minimum_version is None:
        passed = True
    else:
        minimum_version = Version.parse(requirement.minimum_version)
        passed = found_version is not None and found_version >= minimum_version
    return ToolCheckResult(requirement, found=True, found_version=found_version, passed=passed)
