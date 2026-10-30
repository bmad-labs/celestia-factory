import json
import stat

from celestia.shared.files.repositories.file_session_env_repository import FileSessionEnvRepository


def test_should_write_the_env_as_a_json_object_with_mode_0600_when_written(tmp_path):
    # Arrange
    target = FileSessionEnvRepository(lambda session_id: tmp_path / "env" / f"{session_id}.env")

    # Act
    result = target.write("s-1", {"PATH": "/h/bin", "NOTE": "a\nb"})

    # Assert
    assert result == tmp_path / "env" / "s-1.env"
    assert json.loads(result.read_text()) == {"PATH": "/h/bin", "NOTE": "a\nb"}
    assert stat.S_IMODE(result.stat().st_mode) == 0o600
