from dataclasses import dataclass

from celestia.shared.domain.enums.role import Role


@dataclass(frozen=True)
class Caller:
    """Who sent a runner call, bound from the socket peer's process tree (AD-2).

    The User has no agent id: a caller outside every registered session.
    """

    agent_id: str | None = None
    role: Role | None = None
    session_id: str | None = None

    @property
    def is_user(self) -> bool:
        return self.agent_id is None
