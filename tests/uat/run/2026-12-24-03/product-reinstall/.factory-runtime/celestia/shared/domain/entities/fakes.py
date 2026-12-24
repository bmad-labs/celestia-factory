"""Test data for the domain entities."""

from dataclasses import replace
from datetime import UTC, datetime

from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus

SHA = "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978"


def make_session(agent_id: str, role: Role, session_id: str, pid: int, **changes) -> Session:
    """A registry session with typical values for every field the test does not name."""
    session = Session(
        agent_id=agent_id,
        role=role,
        session_id=session_id,
        pid=pid,
        display_name=agent_id,
        window_id="@1",
        marker="n-1",
        runtime_sha=SHA,
        started_at=datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
        status=SessionStatus.STARTING,
        compactions=0,
        compactions_unplanned=0,
    )
    return replace(session, **changes)
