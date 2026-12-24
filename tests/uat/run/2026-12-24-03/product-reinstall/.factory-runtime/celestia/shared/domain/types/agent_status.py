from dataclasses import dataclass


@dataclass(frozen=True)
class AgentStatus:
    """One entry of `claude agents --json`. `pid` is None once the process is gone."""

    session_id: str | None
    name: str | None
    pid: int | None
    status: str | None

    @property
    def is_live(self) -> bool:
        return self.pid is not None
