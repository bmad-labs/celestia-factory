import json
import stat
from dataclasses import replace
from datetime import UTC, datetime

from celestia.shared.domain.entities.fakes import SHA, make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository

NOW = datetime(2026, 11, 2, 9, 12, tzinfo=UTC)
ENTRY = {
    "agent_id": "lab-1-dev",
    "role": "dev",
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "display_name": "Albedo",
    "pid": 48211,
    "window_id": "@7",
    "marker": "n-7f3a9c",
    "runtime_sha": SHA,
    "started_at": "2026-11-02T09:00:00Z",
    "status": "busy",
    "compactions": 1,
    "compactions_unplanned": 0,
}
SESSION = make_session(
    "lab-1-dev",
    Role.DEV,
    "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    48211,
    display_name="Albedo",
    window_id="@7",
    marker="n-7f3a9c",
    status=SessionStatus.BUSY,
    compactions=1,
)


def test_should_return_no_session_when_registry_file_is_missing(tmp_path):
    # Arrange
    target = JsonRegistryRepository(tmp_path / "sessions.json")

    # Act
    result = target.sessions()

    # Assert
    assert result == []


def test_should_read_every_field_when_registry_holds_a_session(tmp_path):
    # Arrange
    sessions_file = tmp_path / "sessions.json"
    sessions_file.write_text(json.dumps({"sessions": [ENTRY], "updated_at": "2026-11-02T09:12:00Z"}))
    target = JsonRegistryRepository(sessions_file)

    # Act
    result = target.sessions()

    # Assert
    assert result == [SESSION]


def test_should_skip_bad_entry_and_keep_good_ones_when_registry_has_a_broken_entry(tmp_path):
    # Arrange
    sessions_file = tmp_path / "sessions.json"
    broken = [{**ENTRY, "role": "king"}, {"agent_id": "y"}, {**ENTRY, "pid": "300"}, {**ENTRY, "status": "x"}]
    sessions_file.write_text(json.dumps({"sessions": [*broken, ENTRY]}))
    target = JsonRegistryRepository(sessions_file)

    # Act
    result = target.sessions()

    # Assert
    assert result == [SESSION]


def test_should_write_the_schema_entry_with_mode_0600_when_a_session_is_saved_to_no_file(tmp_path):
    # Arrange
    sessions_file = tmp_path / "registry" / "sessions.json"
    target = JsonRegistryRepository(sessions_file, lambda: NOW)

    # Act
    target.save(SESSION)

    # Assert
    assert json.loads(sessions_file.read_text()) == {
        "sessions": [ENTRY],
        "updated_at": "2026-11-02T09:12:00Z",
    }
    assert stat.S_IMODE(sessions_file.stat().st_mode) == 0o600


def test_should_replace_the_agent_entry_and_keep_the_others_as_they_are_when_a_session_is_saved(tmp_path):
    # Arrange
    sessions_file = tmp_path / "sessions.json"
    other = {"agent_id": "po", "future_field": True}
    sessions_file.write_text(json.dumps({"sessions": [ENTRY, other], "updated_at": "2026-11-01T00:00:00Z"}))
    target = JsonRegistryRepository(sessions_file, lambda: NOW)
    resumed = replace(SESSION, pid=50000, status=SessionStatus.STARTING)

    # Act
    target.save(resumed)

    # Assert
    document = json.loads(sessions_file.read_text())
    assert document["sessions"] == [other, {**ENTRY, "pid": 50000, "status": "starting"}]
    assert target.sessions() == [resumed]


def test_should_keep_the_messaging_socket_key_absent_when_a_session_has_none(tmp_path):
    # Arrange
    sessions_file = tmp_path / "sessions.json"
    target = JsonRegistryRepository(sessions_file, lambda: NOW)

    # Act
    target.save(SESSION)

    # Assert
    assert "messaging_socket" not in json.loads(sessions_file.read_text())["sessions"][0]
    assert target.sessions()[0].messaging_socket is None


def test_should_keep_the_messaging_socket_when_a_session_is_saved_and_read_again(tmp_path):
    # Arrange
    sessions_file = tmp_path / "sessions.json"
    target = JsonRegistryRepository(sessions_file, lambda: NOW)
    reported = replace(SESSION, messaging_socket="/private/tmp/claude-501/msg-48211.sock")

    # Act
    target.save(reported)

    # Assert
    stored = json.loads(sessions_file.read_text())["sessions"][0]
    assert stored["messaging_socket"] == "/private/tmp/claude-501/msg-48211.sock"
    assert target.sessions() == [reported]


def test_should_load_an_entry_that_has_no_messaging_socket_key(tmp_path):
    # Arrange
    sessions_file = tmp_path / "sessions.json"
    sessions_file.write_text(json.dumps({"sessions": [ENTRY]}))

    # Act
    [session] = JsonRegistryRepository(sessions_file).sessions()

    # Assert
    assert session.messaging_socket is None


def test_should_forget_one_agent_and_keep_the_others_when_a_session_is_removed(tmp_path):
    # Arrange
    sessions_file = tmp_path / "sessions.json"
    other = {**ENTRY, "agent_id": "po"}
    sessions_file.write_text(json.dumps({"sessions": [ENTRY, other]}))
    target = JsonRegistryRepository(sessions_file, lambda: NOW)

    # Act
    target.remove("lab-1-dev")

    # Assert
    assert [session.agent_id for session in target.sessions()] == ["po"]


def test_should_write_no_session_when_removing_the_only_agent(tmp_path):
    # Arrange
    sessions_file = tmp_path / "sessions.json"
    target = JsonRegistryRepository(sessions_file, lambda: NOW)
    target.save(SESSION)

    # Act
    target.remove("lab-1-dev")

    # Assert
    assert json.loads(sessions_file.read_text())["sessions"] == []
