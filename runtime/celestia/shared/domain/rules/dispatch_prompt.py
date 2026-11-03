"""AD-6's two Dev Agent dispatch rows as one prompt (Story 4.3).

A first run has no story spec yet, so it names the plan: an Epic Story by id and the `### Story <N>.<M>`
section it lives in, a quick Story by its work unit's plan folder. A later run names the spec BMAD wrote,
found by the `spec-<id>-` prefix after the first run.
"""

from pathlib import PurePosixPath

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.first_prompt import first_prompt

PROJECT_FLOW = "project"
QUICK_FLOW = "quick"
EPICS = ".ai-aftifacts/planning-artifacts/epics.md"
QUICK_UNIT = ".ai-aftifacts/specs/spec-add-login/SPEC.md"
SPEC = ".ai-aftifacts/implementation-artifacts/spec-4-3-dispatch-a-fresh-dev-agent.md"


def dispatch_prompt(flow: str, story_id: str, spec_path: str | None, unit_path: str) -> str:
    """The two lines a Dev Agent session starts with: its Role skill, then what to build."""
    return f"{first_prompt(Role.DEV)}\n{_run_line(flow, story_id, spec_path, unit_path)}"


def _run_line(flow: str, story_id: str, spec_path: str | None, unit_path: str) -> str:
    """The build line: the existing spec on a later run, the plan on a first one."""
    if spec_path is not None:
        return f"Run `bmad-build-auto` on the story spec `{spec_path}`."
    if flow == QUICK_FLOW:
        folder = PurePosixPath(unit_path).parent.as_posix()
        return f"Run `bmad-build-auto` in `{folder}/` for Story `{story_id}`."
    return (
        f"Run `bmad-build-auto` for Story `{story_id}`: read the "
        f"`### Story {story_id.replace('-', '.', 1)}` section of `{unit_path}`."
    )
