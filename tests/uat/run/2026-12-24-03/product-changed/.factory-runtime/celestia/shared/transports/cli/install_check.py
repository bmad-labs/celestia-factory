import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from celestia.shared.domain.apis.claude_install_api import ClaudeInstallApi
from celestia.shared.domain.constants.tools import REQUIRED_TOOLS
from celestia.shared.domain.repositories.skill_repository import SkillRepository
from celestia.shared.domain.rules.skill_check import (
    missing_factory_message,
    missing_skill_message,
    missing_skills,
    resolved_skill,
    skill_lines,
)
from celestia.shared.domain.rules.tool_check import check_tool
from celestia.shared.domain.types.tool_check_result import ToolCheckResult
from celestia.shared.domain.types.tool_requirement import ToolRequirement
from celestia.utils.error_codes import ErrorCode
from celestia.utils.response import Response

# A version command answers in well under 1 s; the probes run one after another, so the
# worst case stays near 50 s.
VERSION_COMMAND_TIMEOUT_SECONDS = 10
# tmux has no --version flag; it prints its version for -V.
_VERSION_ARGUMENTS: dict[str, tuple[str, ...]] = {"tmux": ("-V",)}
_DEFAULT_VERSION_ARGUMENTS = ("--version",)
# The Factory's own Claude Code, not the User's (AD-22). The name carries the path, so a pass is never
# read as the User's install.
CLAUDE_INSTALL_LINE = "run `celestia start`: it installs the pinned Claude Code there"

type VersionProbe = Callable[[str], str | None]
type ClaudeProbe = Callable[[], ToolCheckResult]


def probe_tool_version(name: str) -> str | None:
    """Run the tool's version command; None when it is not on PATH, "" when it does not answer."""
    path = shutil.which(name)
    if path is None:
        return None
    arguments = _VERSION_ARGUMENTS.get(name, _DEFAULT_VERSION_ARGUMENTS)
    try:
        completed = subprocess.run(
            [path, *arguments],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=VERSION_COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except OSError, subprocess.TimeoutExpired:
        return ""
    if completed.returncode != 0:
        return ""
    return completed.stdout + completed.stderr


def claude_requirement(tools: Path, pin: str) -> ToolRequirement:
    """The Factory-owned install of the pin; its path is in the name, so the User's `claude` never passes."""
    return ToolRequirement(f"claude ({tools / pin / 'claude'})", None, CLAUDE_INSTALL_LINE)


def check_claude_install(
    requirement: ToolRequirement, install: ClaudeInstallApi, pin: str
) -> ToolCheckResult:
    """Judge the Factory install from `installed`: a missing binary or another install fails the check."""
    return check_tool(requirement, pin if install.installed(pin) else None)


def run_install_check(
    probe: VersionProbe,
    claude: ClaudeProbe,
    skills: SkillRepository | None = None,
    product: Path | None = None,
    tools_only: bool = False,
) -> tuple[Response, str]:
    """Check every required tool and, unless `tools_only`, every skill a Role skill names.

    `tools_only` is the only bypass; a full check without the repository and the product is a caller
    fault, not a pass.
    """
    if not tools_only and (skills is None or product is None):
        raise ValueError("run_install_check needs the skills repository and the product unless tools_only")
    results = [check_tool(requirement, probe(requirement.name)) for requirement in REQUIRED_TOOLS]
    results.append(claude())
    lines = [_describe(result) for result in results]
    failed = [result for result in results if not result.passed]
    if failed:
        response = Response.failure(ErrorCode.TOOL_CHECK_FAILED, _failure_message(failed))
        lines.append("Nothing was installed. Run the install lines above, then run the check again.")
        return response, "\n".join(lines)
    if tools_only:
        response = Response.ok(
            f"All {len(results)} tools pass",
            {"tools": [_to_data(result) for result in results]},
        )
        lines.append(f"All {len(results)} tools pass.")
        return response, "\n".join(lines)
    try:
        found = skills.read(product)
    except (ValueError, OSError) as error:
        message = f"The Role skills in {product} do not read: {error}"
        lines.append(message)
        lines.append("Nothing was installed. Fix the Role skill, then run the check again.")
        return Response.failure(ErrorCode.SKILL_MISSING, message), "\n".join(lines)
    if not found.roles or not found.needs:
        message = missing_factory_message(product)
        lines.append(message)
        lines.append("Nothing was installed. Install the skills above, then run the check again.")
        return Response.failure(ErrorCode.SKILL_MISSING, message), "\n".join(lines)
    exists = lambda name: skills.exists(product, name)
    missing = missing_skills(found.needs, exists)
    if missing:
        message = missing_skill_message(missing, product)
        lines.append(message)
        lines.append("Nothing was installed. Run the install line above, then run the check again.")
        return Response.failure(ErrorCode.SKILL_MISSING, message), "\n".join(lines)
    skill_summary = skill_lines(found.needs, exists)
    lines.extend(skill_summary)
    response = Response.ok(
        f"All {len(results)} tools and {len(skill_summary)} skills pass",
        {
            "tools": [_to_data(result) for result in results],
            "skills": [
                {"role": need.role, "name": need.name, "resolved": resolved_skill(need, exists)}
                for need in found.needs
            ],
        },
    )
    lines.append(f"All {len(results)} tools and {len(skill_summary)} skills pass.")
    return response, "\n".join(lines)


def _minimum_text(result: ToolCheckResult) -> str:
    return result.requirement.minimum_version or "any"


def _describe(result: ToolCheckResult) -> str:
    name = result.requirement.name
    minimum = _minimum_text(result)
    install = f"Install: {result.requirement.brew_install_line}"
    if not result.found:
        return f"{name}: missing, minimum {minimum}. {install}"
    if result.found_version is None:
        state = f"{name}: found, version unreadable, minimum {minimum}"
        return f"{state}, ok" if result.passed else f"{state}. {install}"
    state = f"{name}: found {result.found_version}, minimum {minimum}"
    return f"{state}, ok" if result.passed else f"{state}, too old. {install}"


def _problem(result: ToolCheckResult) -> str:
    if not result.found:
        found = "missing"
    elif result.found_version is None:
        found = "found, version unreadable"
    else:
        found = f"found {result.found_version}"
    return f"{result.requirement.name} {found} (minimum {_minimum_text(result)})"


def _failure_message(failed: list[ToolCheckResult]) -> str:
    problems = ", ".join(_problem(result) for result in failed)
    install_lines = ", ".join(f"`{result.requirement.brew_install_line}`" for result in failed)
    return f"A required tool is missing or too old: {problems}; run {install_lines} and run the check again"


def _to_data(result: ToolCheckResult) -> dict[str, str | None]:
    return {
        "name": result.requirement.name,
        "found_version": str(result.found_version) if result.found_version else None,
        "minimum_version": result.requirement.minimum_version,
    }
