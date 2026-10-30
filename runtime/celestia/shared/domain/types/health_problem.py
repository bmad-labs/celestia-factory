from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class HealthProblem:
    """One open problem of the runner. `key` names its source, so a repeat updates it instead of adding one."""

    key: str
    message: str
    since: datetime
