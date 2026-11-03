import stat

from celestia.shared.files.repositories.file_app_env_repository import FileAppEnvRepository


def test_should_write_the_values_mode_0600_when_the_app_env_is_written(tmp_path):
    # Arrange
    path = tmp_path / "secrets" / "app.env"
    target = FileAppEnvRepository(path)
    values = {"DATABASE_URL": "postgres://shop", "REDIS_URL": "redis://localhost:4100/0"}

    # Act
    target.write(values)

    # Assert
    assert path.read_text(encoding="utf-8") == (
        "DATABASE_URL=postgres://shop\nREDIS_URL=redis://localhost:4100/0\n"
    )
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_should_replace_every_earlier_key_when_the_app_env_is_written_again(tmp_path):
    # Arrange
    path = tmp_path / "secrets" / "app.env"
    target = FileAppEnvRepository(path)
    target.write({"DATABASE_URL": "old", "REDIS_URL": "redis"})

    # Act
    target.write({"DATABASE_URL": "new"})

    # Assert
    assert path.read_text(encoding="utf-8") == "DATABASE_URL=new\n"


def test_should_remove_the_file_when_the_app_env_is_cleared(tmp_path):
    # Arrange
    path = tmp_path / "secrets" / "app.env"
    target = FileAppEnvRepository(path)
    target.write({"DATABASE_URL": "postgres://shop"})

    # Act
    target.clear()

    # Assert
    assert path.exists() is False


def test_should_keep_no_file_when_cleared_with_nothing_written(tmp_path):
    # Arrange
    path = tmp_path / "secrets" / "app.env"
    target = FileAppEnvRepository(path)

    # Act
    target.clear()

    # Assert
    assert path.exists() is False
