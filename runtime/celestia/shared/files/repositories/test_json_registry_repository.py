import json

from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository


def test_should_return_no_session_when_registry_file_is_missing(tmp_path):
    # Arrange
    target = JsonRegistryRepository(tmp_path / "sessions.json")

    # Act
    result = target.sessions()

    # Assert
    assert result == []


def test_should_read_fixed_id_role_session_and_pid_when_registry_holds_a_session(tmp_path):
    # Arrange
    sessions_file = tmp_path / "sessions.json"
    entry = {
        "agent_id": "lab-1-dev",
        "role": "dev",
        "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
        "display_name": "Albedo",
        "pid": 48211,
        "status": "busy",
    }
    sessions_file.write_text(json.dumps({"sessions": [entry], "updated_at": "2026-11-02T09:12:00Z"}))
    target = JsonRegistryRepository(sessions_file)

    # Act
    result = target.sessions()

    # Assert
    assert result == [Session("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", 48211)]


def test_should_skip_bad_entry_and_keep_good_ones_when_registry_has_a_broken_entry(tmp_path):
    # Arrange
    sessions_file = tmp_path / "sessions.json"
    good = {"agent_id": "po", "role": "po", "session_id": "s-po", "pid": 300}
    broken = [
        {"agent_id": "x", "role": "king", "session_id": "s", "pid": 1},
        {"agent_id": "y"},
        {**good, "pid": "300"},
    ]
    sessions_file.write_text(json.dumps({"sessions": [*broken, good]}))
    target = JsonRegistryRepository(sessions_file)

    # Act
    result = target.sessions()

    # Assert
    assert result == [Session("po", Role.PO, "s-po", 300)]
