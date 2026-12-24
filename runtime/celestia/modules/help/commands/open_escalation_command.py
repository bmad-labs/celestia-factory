from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command
from celestia.shared.domain.enums.role import Role


@dataclass(frozen=True)
class OpenEscalationCommand(Command):
    """Ask the User one question as a GitHub issue, then write the `escalation.opened` record.

    The payload is the `agent.escalation.open` call, because the runner opens the same Escalation a
    Role opens through the CLI: `silver-review` carries the PR and the graded SHA.
    """

    agent_id: str
    role: Role
    request_id: str
    escalation_kind: str
    question: str
    context: str
    options: tuple[str, ...]
    recommendation: str
    default: str
    default_safe: bool
    deadline_hours: int | None = None
    story_id: str | None = None
    pr: int | None = None
    sha: str | None = None
    help_id: str | None = None
    issue: int | None = None
    # Every runner text sets these; only an ask repeated from an older record has none.
    work: str | None = None
    steps: tuple[str, ...] = ()
    current_step: int | None = None
    option_effects: tuple[str, ...] = ()
    recommended_option: int | None = None
    details: str | None = None
