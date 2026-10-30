from datetime import UTC, datetime

from celestia.shared.files.repositories.rejected_change_file_repository import RejectedChangeFileRepository

NOW = datetime(2026, 11, 2, 9, 0, 0, tzinfo=UTC)


def test_should_move_the_file_under_archive_rejected_when_a_stray_change_is_kept(tmp_path):
    # Arrange
    (tmp_path / ".factory").mkdir()
    (tmp_path / ".factory/control.json").write_text("{}", encoding="utf-8")
    target = RejectedChangeFileRepository(tmp_path)

    # Act
    result = target.keep(".factory/control.json", NOW)

    # Assert
    assert result == ".factory/archive/rejected/20261102T090000000000Z/.factory/control.json"
    assert (tmp_path / result).read_text(encoding="utf-8") == "{}"
    assert not (tmp_path / ".factory/control.json").exists()
