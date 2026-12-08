from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class ResumeFactoryCommand(Command):
    """Carry on: clear the pause and tell every Agent (AD-1, AD-13).

    `reason` names one open pause reason to release. The pause stays while another reason is open, so a
    plan release never resumes a Factory the User paused. No reason means the User's own resume: every
    reason clears.
    """

    reason: str | None = None
