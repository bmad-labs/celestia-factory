import stat

from celestia.shared.api.impl.posix_file_permissions_api import PosixFilePermissionsApi


def _modes(folder):
    return {
        path.relative_to(folder).as_posix(): stat.S_IMODE(path.lstat().st_mode)
        for path in folder.rglob("*")
        if not path.is_symlink()
    }


def test_should_clear_every_write_bit_of_files_and_keep_folders_writable_when_made_read_only(tmp_path):
    # Arrange
    (tmp_path / "src").mkdir()
    (tmp_path / "README.md").write_text("x\n")
    (tmp_path / "src/app.py").write_text("x\n")
    (tmp_path / "src/app.py").chmod(0o666)
    (tmp_path / "link").symlink_to(tmp_path / "README.md")
    target = PosixFilePermissionsApi()

    # Act
    target.set_read_only(tmp_path, True)

    # Assert
    assert _modes(tmp_path) == {"README.md": 0o444, "src": 0o755, "src/app.py": 0o444}


def test_should_give_the_owner_write_back_when_made_writable(tmp_path):
    # Arrange
    (tmp_path / "README.md").write_text("x\n")
    (tmp_path / "README.md").chmod(0o444)
    target = PosixFilePermissionsApi()

    # Act
    target.set_read_only(tmp_path, False)

    # Assert
    assert _modes(tmp_path) == {"README.md": 0o644}
